# -*- coding: utf-8 -*-
"""Deep page: C#."""
from diagrams import chain, steps

PAGE = {
 'title': 'C#',
 'standfirst': 'C# is a typed, garbage collected language where the compiler is unusually willing to help: nullability, pattern matching, spans and async all exist to remove a class of bug at compile time. The bugs that remain are the ones the type system cannot see, and this page is mostly about those.',
 'what': {
  'plain': 'C# is the main language of .NET: classes and structs, interfaces and generics, LINQ over collections, async and await for I/O, and a garbage collector that owns the heap. Modern C# (10 and later) adds nullable reference types, records, pattern matching and file scoped namespaces, so the language you meet in a 2026 codebase looks different from the one in a 2015 tutorial.',
  'picture': 'An API endpoint calls an async method and blocks on .Result. Under load the thread pool runs out of threads, requests queue, and latency goes from 40ms to 30 seconds while the CPU sits at 20 percent. Nothing throws. The fix is one await and a rule in review.',
  'aside': 'C# rewards knowing what the runtime does with your code: what allocates, what boxes, what runs synchronously before the first await, and what the GC will not collect because something still references it.',
 },
 'why': {
  'problem': 'C# is the language of a large share of enterprise backends, and of every Unity game you have played. In India it is the language of choice for a lot of product and services work, and the interviews ask about async, LINQ and the GC far more than about syntax. Getting good at it means understanding allocation and asynchrony, not memorising keywords.',
  'before': 'Before async/await, concurrent I/O meant callbacks or threads, and both were easy to get wrong. Before nullable reference types, every reference could be null and every method had to defend against it. Both changes moved a runtime failure into a compiler warning, which is the direction the language has moved for a decade.',
  'aside': 'The trade: a garbage collector and a rich runtime mean you stop managing memory manually, and you take on understanding what allocates, because allocation rate is what decides your GC pauses and your bill.',
 },
 'concepts': [
  {'name': 'Value and reference types: struct, class and what is copied',
   'body': 'A class instance lives on the heap and a variable holds a reference to it, so two variables can point at the same object. A struct is a value: assigning it copies the whole thing, and an array of structs is contiguous memory with no per-element object header. That is why struct is right for small, immutable, short lived data (a point, an id, a money amount) and wrong for anything large or mutable, where the copying becomes the cost. Boxing is the trap in between: putting a struct into an object or a non generic collection allocates a copy on the heap, silently.',
   'lang': 'csharp',
   'code': """public readonly record struct Money(decimal Amount, string Currency);   // value, immutable
public sealed class Order                                                // reference type
{
    public required string Id { get; init; }
    public Money Total { get; init; }
}

var a = new Money(100m, "INR");
var b = a;                       // a copy: changing b cannot touch a
var o1 = new Order { Id = "4471", Total = a };
var o2 = o1;                     // the same object, two references
o2 = o1 with { Id = "4472" };    // records give you a copy with one change

// boxing: an int on the heap, once per call, and you never wrote the word
object boxed = 42;
int unboxed = (int)boxed;

// the collection that boxes every element
var list = new System.Collections.ArrayList();
list.Add(42);                    // boxed
var generic = new List<int>();   // no boxing
generic.Add(42);""",
  },
  {'name': 'Nullable reference types: the compiler as a safety net',
   'body': 'With nullable reference types enabled, string means "not null" and string? means "maybe null", and the compiler warns when you dereference something that might be null or pass a maybe-null into a not-null parameter. It is static analysis, not a runtime check, so it costs nothing at run time and it catches the null reference exception before it happens. The two habits that make it useful: turn the warnings into errors so they cannot be ignored, and stop using the null forgiving operator to silence them, because every ! is a place you told the compiler you know better.',
   'lang': 'csharp',
   'code': """#nullable enable

public string Format(Order? order)               // maybe null: caller must check
{
    if (order is null) return "(none)";
    return $"{order.Id}: {order.Total.Amount}";
}

public string Bad(Order? order) => order!.Id;    // ! silences the warning, not the crash

// the pattern that makes nullability pay: return a result, not a null
public bool TryGetOrder(string id, [NotNullWhen(true)] out Order? order)
{
    order = _repo.Find(id);
    return order is not null;
}

if (TryGetOrder("4471", out var found))
    Console.WriteLine(found.Id);                 // the compiler knows it is not null

// and in the project file, so warnings are not optional
// <Nullable>enable</Nullable>
// <TreatWarningsAsErrors>true</TreatWarningsAsErrors>""",
  },
 ],
}

PAGE['concepts'] += [
  {'name': 'LINQ and deferred execution',
   'body': 'A LINQ query does not run when you write it: it builds an IEnumerable that runs when something enumerates it. That laziness is the feature and the bug. Enumerate it twice and the query runs twice, which for a database means two round trips; enumerate it inside a loop and the cost multiplies; return it from a method and the caller gets a query that runs after your using block closed the connection. IQueryable is the same idea pushed into a provider, so the expression tree becomes SQL, which only works while the provider can translate it: one unsupported method call and EF either throws or silently pulls the whole table into memory.',
   'lang': 'csharp',
   'code': """var query = orders.Where(o => o.Status == Status.Open);   // nothing has run yet

foreach (var o in query) { }        // first execution
foreach (var o in query) { }        // second execution, same work again

var list = query.ToList();          // materialise once, then reuse

// the shape that costs you: a query inside a loop
foreach (var id in ids)
{
    var order = db.Orders.FirstOrDefault(o => o.Id == id);   // one round trip per id
}
var all = db.Orders.Where(o => ids.Contains(o.Id)).ToList(); // one round trip

// IQueryable translates, IEnumerable does not: AsEnumerable() moves the work to memory
var inMemory = db.Orders.AsEnumerable().Where(o => Expensive(o));   // whole table, then filter
var inSql = db.Orders.Where(o => o.Status == Status.Open).ToList();  // filter in the database

// a closure capture bug: every handler sees the last value
for (var i = 0; i < 3; i++)
    actions.Add(() => Console.WriteLine(i));    // 3, 3, 3
for (var i = 0; i < 3; i++)
{
    var captured = i;
    actions.Add(() => Console.WriteLine(captured));   // 0, 1, 2
}""",
  },
  {'name': 'async and await: what the thread pool is doing',
   'body': 'An async method runs synchronously until the first await that has not completed, then returns a Task and gives the thread back. That is the whole trick: no thread waits for the database. The failure modes are all about breaking that. Blocking on a Task with .Result or .Wait ties up a pool thread while another thread does the work, and under load the pool grows slowly, so requests queue behind a pool that is starved. async void cannot be awaited and its exceptions crash the process. And ConfigureAwait(false) in library code avoids capturing a context you do not need.',
   'lang': 'csharp',
   'code': """public async Task<Order> GetAsync(string id, CancellationToken ct)
{
    var order = await _db.Orders.FindAsync(new[] { id }, ct);   // thread released here
    if (order is null) throw new NotFoundException(id);
    return order;
}

// the deadlock: blocking on async, and the thread pool starves under load
var order = GetAsync("4471").Result;                 // do not

// the shape that scales: async all the way up
app.MapGet("/orders/{id}", async (string id, IOrderService svc, CancellationToken ct) =>
    await svc.GetAsync(id, ct));

// fire several at once, then wait for all of them
var tasks = ids.Select(id => GetAsync(id, ct));
var orders = await Task.WhenAll(tasks);

// async void: no way to await it, and an exception here takes the process down
async void FireAndForget() { await Task.Delay(100); throw new Exception("lost"); }

// in library code, do not capture a context
await _db.SaveAsync(ct).ConfigureAwait(false);""",
  },
  {'name': 'Exceptions, disposal and using',
   'body': 'Exceptions in C# are for exceptional conditions, and they are expensive because they capture a stack trace. throw; preserves the stack and throw ex; resets it, which is why rethrowing badly makes production unreadable. Disposal is separate: anything holding a file handle, a connection or a timer implements IDisposable, and using guarantees the dispose runs even when an exception is thrown. IAsyncDisposable and await using are the same contract for async cleanup. Exception filters (when) let you catch only what you can handle without unwinding first.',
   'lang': 'csharp',
   'code': """public sealed class OrderReader : IDisposable
{
    private readonly FileStream _stream;
    public OrderReader(string path) => _stream = File.OpenRead(path);
    public void Dispose() => _stream.Dispose();
}

using (var reader = new OrderReader("orders.csv")) { /* disposed even on throw */ }
using var reader2 = new OrderReader("orders.csv");     // same, scoped to the block

// async cleanup
await using var conn = new SqlConnection(cs);

try
{
    await ProcessAsync(order);
}
catch (HttpRequestException ex) when (ex.StatusCode == HttpStatusCode.TooManyRequests)
{
    await Task.Delay(TimeSpan.FromSeconds(2));
    throw;                                   // keeps the original stack
}
catch (Exception ex)
{
    _log.LogError(ex, "processing failed for {OrderId}", order.Id);
    throw;                                   // never throw ex;
}""",
  },
  {'name': 'Generics, interfaces and dependency injection',
   'body': 'Generics give you compile time type safety without casting, and constraints (where T : class, new(), IComparable<T>) are what let the compiler call members on T. Interfaces are the seam that makes code testable, and in .NET the DI container is how the seam gets wired: services are registered with a lifetime, and the lifetime is where the bugs live. A singleton that takes a scoped dependency is a captive dependency: it holds one DbContext for the life of the process, which is both a memory leak and a concurrency bug.',
   'lang': 'csharp',
   'code': """public interface IOrderRepository
{
    Task<Order?> FindAsync(string id, CancellationToken ct);
}

public sealed class OrderRepository(AppDbContext db) : IOrderRepository
{
    public Task<Order?> FindAsync(string id, CancellationToken ct) =>
        db.Orders.FirstOrDefaultAsync(o => o.Id == id, ct);
}

// registration: the lifetime is a decision, not a default
builder.Services.AddScoped<IOrderRepository, OrderRepository>();
builder.Services.AddSingleton<IClock, SystemClock>();
builder.Services.AddHttpClient<IPricingClient, PricingClient>();   // pooled handler

// the captive dependency: a singleton holding a scoped service
public sealed class BadCache(AppDbContext db)   // registered as Singleton
{
    // one DbContext for the process: not thread safe, and never disposed
}

// generics with a constraint, so the compiler can use T
public static T Max<T>(IEnumerable<T> items) where T : IComparable<T>
    => items.Aggregate((a, b) => a.CompareTo(b) >= 0 ? a : b);""",
  },
  {'name': 'The garbage collector, and what it will not collect',
   'body': 'The GC is generational: new objects go in gen 0, survivors are promoted to gen 1 and gen 2, and a gen 2 collection is the expensive one. It is tracing, not reference counting, so a cycle is collected as long as nothing outside the cycle points at it, which is the good news. The bad news is anything that keeps a reference alive: a static event handler, a cache with no eviction, a timer that is never disposed, a lambda subscribed to an event and never unsubscribed. Those are the leaks in managed code, and they look exactly like a leak in unmanaged code.',
   'lang': 'csharp',
   'code': """// a leak the GC cannot fix: the event holds the subscriber alive
public sealed class PriceFeed
{
    public event EventHandler<decimal>? Updated;
    public void Publish(decimal p) => Updated?.Invoke(this, p);
}

var feed = new PriceFeed();                 // long lived
var page = new PricePage(feed);             // short lived, subscribes
feed.Updated += page.OnPrice;               // feed now references page forever
feed.Updated -= page.OnPrice;               // the line everyone forgets

// the same shape with a lambda: you cannot unsubscribe what you cannot name
feed.Updated += (_, p) => page.Render(p);   // page is pinned for the process lifetime

// a cache with no bound is a leak with a friendly name
private static readonly Dictionary<string, byte[]> _cache = new();   // grows forever

// measure it instead of guessing
GC.Collect();
Console.WriteLine(GC.GetTotalMemory(forceFullCollection: true));
Console.WriteLine($"{GC.CollectionCount(0)} {GC.CollectionCount(1)} {GC.CollectionCount(2)}");""",
  },
]

PAGE['concepts'] += [
  {'name': 'Pattern matching and switch expressions',
   'body': 'Pattern matching turns a type test and a cast into one expression: `if (shape is Circle c)` binds c when the test passes. Switch expressions add ordering and exhaustiveness, property patterns match on members without naming them, and relational patterns (>= 1000) remove a layer of ifs. The practical value is that the compiler warns when a switch over an enum misses a case, so adding a case becomes a compile error at every call site instead of a silent default. List patterns (C# 11) match the shape of an array, which is how you write parsers without index arithmetic.',
   'lang': 'csharp',
   'code': """public abstract record Shape;
public sealed record Circle(double Radius) : Shape;
public sealed record Rect(double W, double H) : Shape;

public static double Area(Shape shape) => shape switch
{
    Circle { Radius: <= 0 } => throw new ArgumentException("bad radius"),
    Circle c                => Math.PI * c.Radius * c.Radius,
    Rect { W: var w, H: var h } => w * h,
    _                       => throw new ArgumentOutOfRangeException(nameof(shape))
};

// relational and logical patterns, instead of nested ifs
public static string Band(decimal total) => total switch
{
    < 0 => "invalid",
    < 1_000 => "small",
    < 100_000 => "medium",
    _ => "large"
};

// list patterns: first, middle, last, without index arithmetic
public static bool IsCsvHeader(string[] row) => row is ["id", "amount", ..];

// exhaustiveness: an enum switch with no default warns when a case is added
public static decimal Fee(PaymentMethod m) => m switch
{
    PaymentMethod.Upi => 0m,
    PaymentMethod.Card => 1.9m,
    PaymentMethod.Neft => 2.5m
};""",
  },
]

PAGE['worked'] = [
  {'title': 'The API that froze at 200 requests per second',
   'problem': 'An ASP.NET Core service handled 40ms requests at 5 percent CPU. At 200 requests a second, latency went to 30 seconds, the CPU stayed low, and no exception was logged. It recovered the moment traffic dropped. The team added instances, which raised the ceiling a little and did not fix the shape.',
   'steps': [
    {'text': 'Look at thread pool numbers instead of CPU, because the CPU is idle while requests wait.',
     'code': """ThreadPool.ThreadCount            // pinned near the minimum
ThreadPool.PendingWorkItemCount   // thousands and climbing"""},
    {'text': 'Find the blocking call: an async method awaited with .Result in a handler.',
     'code': """public IActionResult Get(string id)
{
    var order = _svc.GetAsync(id).Result;   // blocks a pool thread, then waits for another
    return Ok(order);
}"""},
    {'text': 'Make it async all the way up, so no thread waits for I/O.',
     'code': """public async Task<IActionResult> Get(string id, CancellationToken ct)
{
    var order = await _svc.GetAsync(id, ct);
    return Ok(order);
}"""},
    {'text': 'Add the guard that keeps it from coming back: a test that asserts no synchronous wait in the request path.',
     'code': """// a Roslyn analyzer or a grep in CI for .Result, .Wait(), .GetAwaiter().GetResult()"""},
    {'text': 'Re-measure under the same load, watching pending work items, which is the number that was on fire.',
     'code': """// before: 200 rps, p99 30s, pending 4,000, CPU 5%
// after:  2,000 rps, p99 55ms, pending 0, CPU 40%"""}],
   'final': 'A fully async request path, a CI check that blocks the sync-over-async pattern, and a dashboard panel on pending work items rather than CPU alone.'},
  {'title': 'The page that made 400 database queries',
   'problem': 'An order list page took 2.4 seconds and the database showed 401 queries for one page load. Every query was indexed and fast. The page showed 20 orders, each with a customer name, and the code read them one at a time.',
   'steps': [
    {'text': 'Count the queries before reading the code: the number itself names the bug.',
     'code': """-- 401 statements for one page view, 20 of them the same shape
SELECT count(*) FROM pg_stat_statements WHERE query LIKE '%FROM orders%';"""},
    {'text': 'Find the loop: a navigation property loaded lazily inside a foreach.',
     'code': """foreach (var o in orders)                     // 20 orders
    rows.Add(new { o.Id, Customer = o.Customer.Name });   // one query each"""},
    {'text': 'Load what the page needs in one query, projected, so the database does the join.',
     'code': """var rows = await db.Orders
    .Where(o => o.Status == Status.Open)
    .OrderByDescending(o => o.CreatedAt)
    .Take(20)
    .Select(o => new { o.Id, Customer = o.Customer.Name })   // one SQL statement
    .ToListAsync(ct);"""},
    {'text': 'Turn off lazy loading, so the next person cannot reintroduce it silently.',
     'code': """optionsBuilder.UseLazyLoadingProxies(false);   // the default, and keep it"""},
    {'text': 'Re-measure the page and the query count.',
     'code': """// before: 401 queries, 2.4s
// after:  2 queries (list + count), 90ms"""}],
   'final': 'A projection that lets the database join, lazy loading off, and a test that fails if a page issues more than five queries.'},
]

PAGE['worked'] += [
  {'title': 'The memory that grew because of one event subscription',
   'problem': 'A WPF-era reporting service grew by 60MB an hour and was restarted nightly. The heap dump showed thousands of report view models alive, all of them finished work. Nothing in the code kept a list of them.',
   'steps': [
    {'text': 'Take two snapshots an hour apart and compare object counts by type, not total size.',
     'code': """dotnet-counters monitor --process-id 1234 System.Runtime
dotnet-gcdump collect --process-id 1234 -o snap1.gcdump"""},
    {'text': 'Find the root: something long lived references the view models, and the path goes through an event.',
     'code': """// the service is a singleton; the view model subscribed and never left
_service.ReportCompleted += OnReportCompleted;"""},
    {'text': 'Fix the subscription with a matching unsubscribe in Dispose, and prefer weak events for listeners that live shorter than the publisher.',
     'code': """public void Dispose() => _service.ReportCompleted -= OnReportCompleted;"""},
    {'text': 'Add the check: assert the handler count returns to baseline after a run.',
     'code': """// reflection over the event's invocation list in a test, or a counter incremented on subscribe"""},
    {'text': 'Watch the metric that revealed it, so the next leak is visible in hours, not weeks.',
     'code': """// before: +60MB/hour, gen2 collections every 40s
// after:  flat at 320MB for 72 hours, gen2 every 8 minutes"""}],
   'final': 'A matching unsubscribe, a weak event where the lifetimes differ, and a test on the handler count so the same leak cannot return quietly.'},
  {'title': 'The nullable warning that was a production null',
   'problem': 'A service threw NullReferenceException on about 0.3 percent of requests, always for one customer. Nullable reference types were enabled, and the build was clean, because a single ! had silenced the only warning that pointed at the bug.',
   'steps': [
    {'text': 'Read the stack trace for the member, then look at whether the compiler was told to ignore it.',
     'code': """System.NullReferenceException: Object reference not set to an instance of an object.
   at Billing.Invoice.For(Order order) in Invoice.cs:line 41"""},
    {'text': 'Find the suppression, which is the whole bug in one character.',
     'code': """public static Invoice For(Order order) => new(order.Customer!.Address!.Line1);"""},
    {'text': 'Replace the suppression with a decision: throw a typed exception at the boundary, or handle the missing data.',
     'code': """if (order.Customer?.Address is null)
    throw new InvalidOrderException(order.Id, "missing billing address");
return new Invoice(order.Customer.Address.Line1);"""},
    {'text': 'Make the compiler enforce it: warnings as errors, and no new suppressions without a comment.',
     'code': """<TreatWarningsAsErrors>true</TreatWarningsAsErrors>
<!-- a ! in a diff needs a reason in the pull request -->"""},
    {'text': 'Add the test with the data shape that broke it.',
     'code': """[Fact] public void Missing_address_throws_typed_error() { ... }"""}],
   'final': 'No suppression on the path, a typed exception at the boundary, warnings as errors in the build, and a test built from the customer record that broke it.'},
]

PAGE['mistakes'] = [
  {'title': 'Blocking on async code with .Result or .Wait()',
   'wrong': 'var order = _service.GetAsync(id).Result;',
   'right': 'await it, and make the whole call path async',
   'why': 'A blocked pool thread cannot serve other requests, so the pool grows slowly and requests queue behind it: latency explodes while CPU stays idle. You find it as ThreadPool.PendingWorkItemCount climbing with flat CPU, and as latency that recovers the moment traffic drops. Make the path async all the way up, and put a CI check on .Result, .Wait() and .GetAwaiter().GetResult() in the request path.'},
  {'title': 'Subscribing to events and never unsubscribing',
   'wrong': 'service.Updated += (_, e) => _view.Render(e);',
   'right': 'a named handler with a matching -= in Dispose, or a weak event',
   'why': 'The publisher holds a reference to the subscriber, so a short lived object is kept alive for as long as the publisher lives, and the GC cannot help because the object is still reachable. You find it as a heap that grows with completed work, and a gcdump showing thousands of finished view models. Unsubscribe in Dispose, and use a weak event when the lifetimes genuinely differ.'},
  {'title': 'Enumerating a LINQ query more than once',
   'wrong': 'var q = db.Orders.Where(o => o.Open);\nif (q.Any()) return q.ToList();',
   'right': 'materialise once, then work with the list',
   'why': 'Deferred execution means every enumeration runs the query again, so a page that checks Any then Count then ToList hits the database three times, and inside a loop it multiplies. You find it in the query count per request, or in a log where the same statement repeats with the same parameters. Call ToList once at the boundary and pass the list around.'},
  {'title': 'Catching Exception and rethrowing with throw ex',
   'wrong': 'catch (Exception ex) { _log.Error(ex); throw ex; }',
   'right': 'catch, log with the exception object, and throw; to preserve the stack',
   'why': 'throw ex; resets the stack trace to the rethrow point, so production logs point at your catch block instead of the line that failed, and every investigation starts over. You find it as stack traces that all begin in the same handler. Use throw; or an exception filter, and log the exception object rather than ex.Message.'},
  {'title': 'Registering a singleton that depends on a scoped service',
   'wrong': 'services.AddSingleton<ReportCache>();   // takes AppDbContext',
   'right': 'match the lifetime, or inject IServiceScopeFactory and create a scope',
   'why': 'The singleton captures one scoped instance for the life of the process, which is not thread safe and never disposed, so you get intermittent EF errors about concurrent operations and a connection that is never released. You find it as InvalidOperationException: a second operation was started on this context, under load only. Match the lifetime, or resolve a scope explicitly inside the singleton.'},
]

PAGE['interview'] = [
  {'q': 'When would you use a struct instead of a class?',
   'a': 'For small, immutable values that are created often and do not need identity: an id, an amount with a currency, a point. The copy cost is bounded and the memory layout is better. Not for anything large, mutable, or passed around by reference, because the copying becomes the cost and the semantics surprise people.'},
  {'q': 'What do nullable reference types actually give you?',
   'a': 'Static analysis, not runtime checks: the compiler tracks which references may be null and warns when you dereference one or pass it where a non-null is expected. It costs nothing at run time and removes a whole class of NullReferenceException, as long as warnings are errors and the null forgiving operator is rare.'},
  {'q': 'Why is a LINQ query dangerous if you enumerate it twice?',
   'a': 'Because the query is deferred: each enumeration re-runs it. Against a database that is another round trip, inside a loop it is an N+1, and if the source is a disposed context it throws. I materialise once with ToList at the boundary and pass the list.'},
  {'q': 'What is the difference between IQueryable and IEnumerable?',
   'a': 'IEnumerable runs in memory with delegates; IQueryable carries an expression tree that a provider translates, for EF that means SQL. AsEnumerable() or ToList() moves the boundary, so filtering after it happens in memory on everything the query returned, which is how a page loads a whole table to filter 20 rows.'},
  {'q': 'Explain what happens when an async method hits an await.',
   'a': 'It runs synchronously until the awaited task is incomplete, then returns to its caller with a Task that represents the rest. The thread is released and the continuation runs when the task completes. That is why awaiting I/O does not consume a thread, and why blocking on the Task consumes two.'},
  {'q': 'Why is async void a bug in almost every case?',
   'a': 'It cannot be awaited, so the caller cannot know when it finished or catch its exceptions, and an unhandled exception from it terminates the process. It exists for event handlers. Everything else returns Task or ValueTask.'},
  {'q': 'How does the garbage collector decide what to collect?',
   'a': 'It traces from roots (stack, statics, GC handles) and anything unreachable is collectable, so cycles are fine. It is generational: gen 0 is small and frequent, gen 2 is expensive. What it cannot collect is anything still referenced, which is why an event subscription or an unbounded cache looks exactly like a leak.'},
  {'q': 'What is a captive dependency?',
   'a': 'A longer lived service holding a shorter lived one: a singleton that takes a scoped DbContext. The scoped instance becomes effectively a singleton, which is not thread safe and never disposed. It shows up as concurrent-operation errors on the context under load. The fix is to match lifetimes, or inject IServiceScopeFactory and create a scope per operation.'},
  {'q': 'How would you reduce allocations in a hot path?',
   'a': 'Measure first with dotnet-counters and an allocation profiler, then attack the obvious ones: string concatenation in loops becomes a StringBuilder, substring work becomes Span<T> or ReadOnlySpan<T> over the original, LINQ in a tight loop becomes a for loop, and small immutable values become structs. I avoid premature structs and spans, because they make code harder to read for a gain nobody measured.'},
  {'q': 'How do you decide between exceptions and return values for expected failures?',
   'a': 'Exceptions for the unexpected, and for anything the caller cannot reasonably ignore; return values, or a result type, for expected outcomes like "not found" or "validation failed", because those are part of the contract and throwing them makes the happy path unreadable. Throwing is also expensive: a stack capture per failure adds up at high volume.'},
]

PAGE['practice'] = [
  {'task': 'Write an async HTTP client wrapper with a CancellationToken on every call, a timeout, retries for 429 and 5xx only, and no .Result anywhere. Then prove it under 500 concurrent requests without thread pool growth.',
   'good': 'Pending work items flat under load, a cancellation that actually stops the request, and tests for the retry and no-retry paths. A good answer explains why blocking on the task would have starved the pool.'},
  {'task': 'Take a page that loads a list with a navigation property and cut the query count to a constant. Measure queries per request before and after.',
   'good': 'A projection that produces one or two statements, lazy loading off, and a test that fails above a query budget. A good answer says what happens to the query count when the page size doubles.'},
  {'task': 'Find and fix a memory leak in a small app: subscribe to an event from a long lived object, create and drop a thousand subscribers, and show the heap before and after the unsubscribe.',
   'good': 'A gcdump comparison, the exact line that kept the object alive, and a test that asserts the handler count returns to zero. A good answer explains why the GC could not collect the object.'},
]

PAGE['next'] = [
  ('C# language reference', 'https://learn.microsoft.com/en-us/dotnet/csharp/'),
  ('C#, asynchronous programming', 'https://learn.microsoft.com/en-us/dotnet/csharp/asynchronous-programming/'),
  ('C#, nullable reference types', 'https://learn.microsoft.com/en-us/dotnet/csharp/nullable-references'),
  ('.NET, garbage collection fundamentals', 'https://learn.microsoft.com/en-us/dotnet/standard/garbage-collection/fundamentals'),
]

COMPANY = [
 {'title': 'The import that ran out of memory on a 2GB file',
  'context': 'A nightly job imported a partner catalogue: a 2GB XML file, parsed with XDocument.Load, then mapped into objects and saved. It worked until the catalogue doubled. Then the process died with OutOfMemoryException on a 16GB machine, and the retry died the same way three times before anyone changed anything.',
  'flow': [
   {'step': 'The whole document was materialised before any work happened, so peak memory was several times the file size.',
    'code': """var doc = XDocument.Load(path);                 // 2GB file, ~6GB of objects
foreach (var el in doc.Descendants("product")) { ... }"""},
   {'step': 'The first fix raised the memory limit on the container, which moved the wall and cost more per run.',
    'code': """# before: 8GB, OOM. after: 24GB, survived, and the next doubling would not"""},
   {'step': 'The real fix streamed the document and processed it in batches, so peak memory stopped depending on file size.',
    'code': """using var reader = XmlReader.Create(path, new XmlReaderSettings { Async = true });
var batch = new List<Product>(5_000);
while (await reader.ReadAsync())
{
    if (reader.NodeType == XmlNodeType.Element && reader.Name == "product")
    {
        batch.Add(Parse(XElement.ReadFrom(reader)));
        if (batch.Count == 5_000) { await SaveAsync(batch); batch.Clear(); }
    }
}"""},
   {'step': 'The batch size became a measured number rather than a guess, and the job reported peak memory per run.',
    'code': """// peak RSS 1.9GB for a 2GB file, flat as the file grows
// 5,000 rows per batch: 640 batches, 41 minutes"""}],
  'failures': [
   {'what': 'The container memory limit was raised as the fix.',
    'why': 'Peak memory scaled with the input, so any limit is a date, not a solution: the next data growth crosses it and the failure returns with a bigger bill attached.',
    'fix': 'Make peak memory independent of input size by streaming and batching, then measure it to prove the independence.'},
   {'what': 'The retry ran the same job three times.',
    'why': 'An out of memory failure is deterministic for a given input, so retrying spends three times the time to reach the same exception and holds the batch window for hours.',
    'fix': 'Classify failures: retry timeouts and transient network errors, never deterministic resource failures. Alert on the second occurrence instead.'},
   {'what': 'Nobody had measured the job memory profile before the incident.',
    'why': 'The job had run for two years and its peak memory had been climbing with the data the whole time, invisibly, because nothing recorded it.',
    'fix': 'Emit peak memory and rows processed per run, and alert on the trend rather than on the crash.'}],
  'question': 'Which of your jobs loads an entire input into memory, and what would happen if that input doubled tonight?'},
 {'title': 'The pricing client that stopped working after two minutes',
  'context': 'A service called a partner pricing API through a static HttpClient with a two minute timeout. It worked in every test. In production, after a couple of minutes of traffic, every call failed with a timeout until the process restarted. The partner said they were receiving nothing from that service.',
  'flow': [
   {'step': 'The client was a static with a timeout set on the instance, and the handler had already been captured.',
    'code': """static readonly HttpClient Client = new HttpClient { Timeout = TimeSpan.FromMinutes(2) };"""},
   {'step': 'The underlying connection was pooled per handler, and DNS was resolved once, so a partner failover left the process talking to a dead IP.',
    'code': """// the handler lives as long as the static client: new IPs are never picked up"""},
   {'step': 'The fix was a typed client from the factory, with a shorter timeout and a retry policy per request.',
    'code': """builder.Services.AddHttpClient<IPricingClient, PricingClient>(c =>
{
    c.BaseAddress = new Uri(cfg.PricingBaseUrl);
    c.Timeout = TimeSpan.FromSeconds(5);
}).AddStandardResilienceHandler();"""},
   {'step': 'The timeout went to five seconds and a cancellation token went on every call, so a slow partner could not hold requests open.',
    'code': """var res = await _http.GetAsync($"/price/{sku}", ct);"""}],
  'failures': [
   {'what': 'The timeout was raised to ten minutes.',
    'why': 'A longer timeout turns a slow partner into a queue of waiting requests, and the failure mode changes from fast errors to exhausted sockets, which is worse to debug.',
    'fix': 'Keep timeouts short, add a retry with backoff for transient failures, and let the caller decide what to do when the budget is gone.'},
   {'what': 'The static client was kept because "HttpClient is designed to be reused".',
    'why': 'Reuse is right for the client, wrong for the handler: a handler that lives forever pins one DNS answer and one connection pool, which is the opposite of resilient.',
    'fix': 'Use IHttpClientFactory, which pools handlers with a bounded lifetime and rotates them, and still reuses connections within that window.'},
   {'what': 'Nothing measured the dependency separately from the endpoint.',
    'why': 'The endpoint latency included the partner call, so a partner problem looked like an application problem and the first day was spent on the wrong service.',
    'fix': 'Instrument outbound calls as their own span with their own error rate, so a dependency failure is visible as a dependency failure.'}],
  'question': 'Which of your outbound clients lives longer than the infrastructure it talks to?'},
]

PROJECTS = [
 {'title': 'An async service with a query budget',
  'brief': 'Build a small API with two endpoints: one that issues one query per row, and one that issues a constant number. Add a query counter, a pending work item metric, and a load test that shows the difference.',
  'time': 'A weekend',
  'stack': 'ASP.NET Core, EF Core, SQLite or Postgres, k6 or NBomber',
  'steps': [
   {'text': 'Instrument the DbContext to count commands per request.',
    'code': """optionsBuilder.LogTo(Console.WriteLine, new[] { RelationalEventId.CommandExecuted });"""},
   {'text': 'Write the N+1 endpoint first, so the bad shape is measurable.',
    'code': """foreach (var o in orders) rows.Add(new { o.Id, o.Customer.Name });"""},
   {'text': 'Replace it with a projection that joins in SQL, and assert the count drops.',
    'code': """var rows = await db.Orders.Select(o => new { o.Id, o.Customer.Name }).ToListAsync();"""},
   {'text': 'Load test both with 200 concurrent users and record p99 and queries per request.',
    'code': """// N+1: 401 queries, p99 2.4s. Projection: 2 queries, p99 90ms"""}],
  'done': ['A query count per endpoint, printed in the response headers.', 'A load test result for both shapes.', 'A test that fails if any endpoint exceeds a query budget.'],
  'learn': 'The number of queries per request is a design property, and it is measurable in a test.'},
 {'title': 'A leak hunt with three suspects',
  'brief': 'Build a small service with three deliberate leaks: an event subscription, an unbounded cache and a timer that is never disposed. Use dotnet-gcdump and dotnet-counters to find each one, then fix them and prove the heap is flat.',
  'time': 'An evening',
  'stack': '.NET, dotnet-counters, dotnet-gcdump',
  'steps': [
   {'text': 'Reproduce with load: create and drop a thousand subscribers per minute.',
    'code': """for (var i = 0; i < 1000; i++) new Page(feed);"""},
   {'text': 'Take two gcdumps ten minutes apart and compare the object counts by type.',
    'code': """dotnet-gcdump collect -p $PID -o snap1.gcdump"""},
   {'text': 'Fix each leak with the smallest change: -= in Dispose, a bounded cache with eviction, a disposed timer.',
    'code': """feed.Updated -= OnPrice;   // and IDisposable on Page"""},
   {'text': 'Re-run the same load and show the heap flat.',
    'code': """// before: +60MB/hour, 12k Page instances alive
// after:  flat, 3 Page instances alive at any moment"""}],
  'done': ['A gcdump comparison naming the retaining path for each leak.', 'Three fixes, each with the one line that caused it.', 'A flat heap graph under the same load.'],
  'learn': 'In managed code a leak is a reference you did not mean to keep, and the dump tells you which one.'},
 {'title': 'A nullable clean domain model',
  'brief': 'Model orders with records, pattern matching and nullable reference types, so invalid states cannot be constructed. Turn warnings into errors and prove the compiler rejects the bad cases.',
  'time': 'A weekend',
  'stack': '.NET, C#, xUnit',
  'steps': [
   {'text': 'Make the illegal states unrepresentable: separate types for draft and placed orders.',
    'code': """public abstract record Order; public sealed record Draft(Guid Id, string? Note) : Order; public sealed record Placed(Guid Id, DateTimeOffset At, Money Total) : Order;"""},
   {'text': 'Enable nullable reference types and warnings as errors.',
    'code': """<Nullable>enable</Nullable><TreatWarningsAsErrors>true</TreatWarningsAsErrors>"""},
   {'text': 'Write a switch that must handle every case, and add a case to see the compiler complain.',
    'code': """order switch { Draft d => "draft", Placed p => "placed" };"""},
   {'text': 'Document the one place a ! is allowed, and why.',
    'code': """// ! only at the JSON boundary, immediately followed by validation"""}],
  'done': ['A model where the compiler refuses to build an invalid state.', 'A switch that fails to compile when a case is added.', 'Zero null forgiving operators outside the deserialization boundary.'],
  'learn': 'Types are the cheapest tests you will ever write, because they run at compile time on every build.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "debugging", "fundamentals", "fundamentals",
                   "debugging", "debugging", "debugging", "practical", "system design"]

DIAGRAMS = {"concept": {
  'async and await: what the thread pool is doing': {
    'svg': chain([
      {'t': 'Request arrives', 's': 'a pool thread picks it up', 'f': 'fails here: the pool grows slowly, so a burst queues before it scales'},
      {'t': 'Runs to the first await', 's': 'synchronous work, thread still held', 'f': 'fails here: 50ms of CPU before the first await is 50ms of a pool thread'},
      {'t': 'await returns the thread', 's': 'the task waits on I/O, not on a thread', 'f': 'fails here: .Result takes a second thread to wait for the first'},
      {'t': 'I/O completes', 's': 'a continuation is scheduled', 'f': 'fails here: a captured context can deadlock the caller'},
      {'t': 'Response written', 's': 'the request finishes on some thread', 'f': 'fails here: an exception in async void never reaches a caller'},
    ]),
    'caption': 'One awaited call, and the five places a thread gets stuck.',
    'steps': steps(
      ('Request arrives', 'is served by a thread pool thread', 'a thread, and a request context', 'the pool starts with a small number of threads and adds them slowly, so a sudden burst queues even though the machine is idle: watch pending work items, not CPU'),
      ('Runs to the first await', 'does the synchronous part on that thread', 'a task that represents the rest', 'work before the first await is not async at all: move CPU work out of the request path, or it blocks a thread exactly like synchronous code'),
      ('await returns the thread', 'frees the thread while I/O is in flight', 'an incomplete task, and a continuation', 'blocking on that task with .Result holds a thread while another is needed to finish the work: under load this is thread pool starvation, not a slow dependency'),
      ('I/O completes', 'schedules the continuation', 'the rest of the method, on a pool thread', 'capturing a synchronization context can deadlock when the caller blocks: ConfigureAwait(false) in library code, and never block in the first place'),
      ('Response written', 'completes the task the caller awaited', 'a result, or an exception on the task', 'async void has no task, so its exception goes to the process, not the caller: return Task everywhere except event handlers')),
  },
  'The garbage collector, and what it will not collect': {
    'svg': chain([
      {'t': 'Allocate', 's': 'gen 0, a pointer bump', 'f': 'fails here: a high allocation rate means gen 0 collections all day'},
      {'t': 'Gen 0 fills', 's': 'survivors are promoted to gen 1', 'f': 'fails here: objects that live slightly too long get promoted and cost more every time'},
      {'t': 'Gen 2 collection', 's': 'trace from roots, then compact', 'f': 'fails here: a large gen 2 heap means long pauses and a bigger bill'},
      {'t': 'Roots are scanned', 's': 'statics, stacks and GC handles', 'f': 'fails here: a static event keeps every subscriber alive forever'},
      {'t': 'Large object heap', 's': 'anything over 85KB goes here', 'f': 'fails here: big arrays fragment it and only free on a gen 2 collection'},
    ]),
    'caption': 'Where an object goes, and the five reasons it never comes back.',
    'steps': steps(
      ('Allocate', 'is cheap: a bump of a pointer in gen 0', 'an object reference', 'allocation rate, not heap size, decides how often the GC runs: a hot path that allocates per request turns into constant gen 0 collections'),
      ('Gen 0 fills', 'triggers a small, fast collection', 'survivors promoted to gen 1', 'a cache entry or a session object that lives for minutes gets promoted twice and then costs a gen 2 collection to remove: bound the lifetime, or use a pool'),
      ('Gen 2 collection', 'traces the whole graph and compacts', 'freed memory, and a pause', 'a large gen 2 heap means longer pauses: if the process holds a cache, that cache is part of your GC cost'),
      ('Roots are scanned', 'are what keeps an object reachable', 'the set of live objects', 'an event subscription is a root path from the publisher to the subscriber: the GC is doing its job, the reference is the bug'),
      ('Large object heap', 'holds arrays and buffers over 85KB', 'memory that is rarely compacted', 'repeatedly allocating large buffers fragments it: pool them with ArrayPool, or use a stream instead of a full buffer')),
  },
}}

VIDEOS = {
 'Value and reference types: struct, class and what is copied': {
  'id': 'HAybBV-A1Gg',
  'title': 'C#: Class, Struct or Record - Which Should You Choose?', 'channel': 'Bald. Bearded. Builder.', 'length': '7:53', 'views': '72K',
  'why': 'The decision this concept is about, made explicitly: when a value type is right, when a record is right, and what the copying costs. Eight minutes, and it uses C# rather than C++ examples like most results do.'},
 'Nullable reference types: the compiler as a safety net': {
  'id': '51nQFiX0dbw',
  'title': 'Nullable reference types in C# 8', 'channel': 'DotNet Core Central', 'length': '14:24', 'views': '2.3K',
  'why': 'A small channel, and the only video found that covers nullable reference types rather than the older nullable value types (int?). That distinction is the whole point, so it is worth the low view count.'},
 'LINQ and deferred execution': {
  'id': '5l2qA3Pc83M',
  'title': 'Advanced C# – LINQ Tutorial', 'channel': 'freeCodeCamp.org', 'length': '3:07:24', 'views': '222K',
  'why': 'A three hour course, and the reference for the topic rather than a quick watch: operators, deferred execution and query syntax built up in order. Use the first hour for this concept and come back for the rest.'},
 'async and await: what the thread pool is doing': {
  'id': 'il9gl8MH17s',
  'title': 'C# Async/Await/Task Explained (Deep Dive)', 'channel': 'Raw Coding', 'length': '24:22', 'views': '514,075',
  'why': 'The best watched deep dive on the mechanics: what the state machine does, where the thread goes, and why blocking hurts. Watch it once end to end, then read the starvation example on this page.'},
 'Exceptions, disposal and using': {
  'id': 'C4qzrFeYHgs',
  'title': 'How IDisposable and Using Statements Work Together in C#', 'channel': 'IAmTimCorey', 'length': '10:01', 'views': '43K',
  'why': 'Explains the contract rather than the syntax: what Dispose is for, what using guarantees, and what leaks when you skip it. Ten minutes, and it covers the async disposal case at the end.'},
 'Generics, interfaces and dependency injection': {
  'id': 'wwzhReyKV2Y',
  'title': 'Learn Dependency Injection in less than 20 minutes! - C# DI', 'channel': 'tutorialsEU', 'length': '21:24', 'views': '131K',
  'why': 'Builds a container from registrations to resolution, which is what makes lifetimes make sense. It does not dwell on the captive dependency bug, so take that from this page.'},
 'The garbage collector, and what it will not collect': {
  'id': 'oD63kPXM9ow',
  'title': 'Garbage Collection in C#', 'channel': 'IAmTimCorey', 'length': '26:42', 'views': '22K',
  'why': 'Generations, the large object heap and what actually keeps an object alive, explained with diagrams rather than assertions. The second half is where the leak patterns on this page come from.'},
 'Pattern matching and switch expressions': {
  'id': '4R4kFtTIkD8',
  'title': 'Modern C# Switch Expressions & Pattern Matching', 'channel': 'Game Dev Box', 'length': '2:19', 'views': '239',
  'why': 'A very small channel, 239 views, and a two minute demonstration of switch expressions with property patterns, which is exactly the syntax this concept teaches. Short enough to watch twice.'},
}
