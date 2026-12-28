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
   'body': "A class variable holds a reference, so assigning it copies the reference and both names see the same object. A struct variable holds the value itself, so assigning it copies every field and the two are independent from that moment. That single difference explains most of the surprises. Passing a class to a method lets the method change what the caller sees; passing a struct gives the method a copy, so a method that mutates its parameter changes nothing. A struct inside a list is stored inline, which is fast and cache-friendly for small types, and expensive for large ones because every copy moves the whole thing. The guidance that holds up is a struct for something small, immutable and value-like, a point, a money amount, an id, and a class for everything with identity or behaviour. And watch for boxing: putting a struct into an object, an interface reference or a non-generic collection allocates a heap copy, which is the hidden cost in code that looks allocation-free.",
   'code': r'''using System;

public readonly struct Money : IEquatable<Money>
{
    public decimal Amount { get; }
    public string Currency { get; }

    public Money(decimal amount, string currency) => (Amount, Currency) = (amount, currency);

    public Money Add(Money other) =>
        other.Currency == Currency
            ? new Money(Amount + other.Amount, Currency)
            : throw new InvalidOperationException("currency mismatch");

    public bool Equals(Money other) => Amount == other.Amount && Currency == other.Currency;
    public override bool Equals(object? o) => o is Money m && Equals(m);
    public override int GetHashCode() => HashCode.Combine(Amount, Currency);
}

public class Account                    // identity and behaviour: a class
{
    public string Id { get; }
    public Money Balance { get; private set; }
    public Account(string id, Money opening) => (Id, Balance) = (id, opening);
    public void Deposit(Money m) => Balance = Balance.Add(m);
}

class Program
{
    static void Main()
    {
        var a = new Money(10m, "INR");
        var b = a;                       // a copy: changing b would not touch a
        var acc = new Account("acc_1", a);
        var same = acc;                  // the same object
        same.Deposit(new Money(5m, "INR"));
        Console.WriteLine(acc.Balance.Amount);   // 15: one object, two names

        object boxed = a;                // boxing: a heap copy of the struct
        Console.WriteLine(boxed);        // Money { Amount = 10, Currency = INR }
    }
}''',
   'lang': 'csharp'},
  {'name': 'Nullable reference types: the compiler as a safety net',
   'body': "With nullable reference types enabled, string means a string that is not null and string? means one that may be, and the compiler tracks which is which through every assignment, argument and return. That turns the most common runtime exception in C# into a warning at build time, which is only useful if the warnings are treated as errors in CI. Three habits make it work in a real codebase. Enable it per project and fix the warnings file by file rather than switching it on and suppressing everything. Use the null-forgiving operator sparingly, because a single ! is a promise the compiler stops checking and the promise is usually wrong somewhere. And validate at the boundary: a nullable field on a DTO becomes a non-nullable one after a check, and the check is where the error message lives. The feature is compile-time only, so reflection, JSON deserialisation and a badly written library can still hand you a null in a non-nullable variable, which is why boundary validation is not optional.",
   'code': r'''#nullable enable
using System;
using System.Text.Json;

public sealed record OrderDto(string? Id, decimal? TotalMinor);

public sealed record Order(string Id, decimal TotalMinor);

public static class OrderMapper
{
    public static Order Map(OrderDto dto)
    {
        // the boundary is where a null becomes a clear error instead of a NullReferenceException later
        if (string.IsNullOrWhiteSpace(dto.Id))
            throw new ArgumentException("order id is required", nameof(dto));
        if (dto.TotalMinor is null)
            throw new ArgumentException("total is required", nameof(dto));

        return new Order(dto.Id, dto.TotalMinor.Value);
    }
}

class Program
{
    static void Main()
    {
        var json = """{"Id": "ord_1", "TotalMinor": 129900}""";
        var dto = JsonSerializer.Deserialize<OrderDto>(json);
        if (dto is null) throw new InvalidOperationException("empty payload");

        var order = OrderMapper.Map(dto);
        Console.WriteLine($"{order.Id} {order.TotalMinor}");

        OrderDto bad = new(null, 100m);
        try { OrderMapper.Map(bad); }
        catch (ArgumentException e) { Console.WriteLine(e.Message); }
    }
}''',
   'lang': 'csharp'},
  {'name': 'LINQ and deferred execution',
   'body': "A LINQ query over an IEnumerable does not run when it is written, it runs when it is enumerated, and that is the source of both its power and its bugs. The query is a description that gets re-executed every time something iterates it, so a query built once and enumerated twice hits the database twice, and a query that captures a variable sees the variable's value at enumeration time rather than at definition. The fix is to materialise deliberately: ToList or ToArray at the point where you mean this is the data. Over an IQueryable the same syntax becomes SQL, and the boundary between the two is where the surprises live, since a method the provider cannot translate either throws or silently pulls the whole table into memory and filters it in the client. Read the generated SQL at least once per query, keep the filter before the projection so the database does the work, and prefer Any() over Count() > 0 for existence.",
   'code': r'''using System;
using System.Collections.Generic;
using System.Linq;

record Order(string Id, string CustomerId, decimal Total, bool Cancelled);

class Program
{
    static IEnumerable<Order> Load()
    {
        Console.WriteLine("  (loading)");
        yield return new Order("o1", "c1", 1200m, false);
        yield return new Order("o2", "c1", 400m, true);
        yield return new Order("o3", "c2", 900m, false);
    }

    static void Main()
    {
        var min = 500m;
        var query = Load().Where(o => !o.Cancelled && o.Total >= min);   // nothing runs yet

        Console.WriteLine("defined the query");
        Console.WriteLine("count: " + query.Count());     // runs, prints (loading) once
        Console.WriteLine("first: " + query.First().Id);   // runs again: deferred, not cached

        var materialised = query.ToList();                 // runs once, now it is data
        min = 1000m;                                       // too late: materialised is fixed
        Console.WriteLine("materialised: " + materialised.Count);

        var byCustomer = materialised
            .GroupBy(o => o.CustomerId)
            .Select(g => new { Customer = g.Key, Total = g.Sum(o => o.Total) })
            .OrderByDescending(x => x.Total);

        foreach (var row in byCustomer)
            Console.WriteLine($"{row.Customer}: {row.Total}");

        Console.WriteLine("any cancelled? " + materialised.Any(o => o.Cancelled));
    }
}''',
   'lang': 'csharp'},
  {'name': 'async and await: what the thread pool is doing',
   'body': "An async method is a state machine. When it awaits something that has not completed, it returns to its caller and frees the thread; when the operation completes, a continuation resumes the rest of the method, on a thread pool thread or on the captured context. That is the whole model, and it explains the rules. Async does not make work faster, it makes waiting cheaper, so an async method over CPU-bound work just adds a state machine. Do not block on async code with .Result or .Wait(), because in a context with a single thread, a UI thread or an older ASP.NET request context, the continuation needs the thread that is blocked and the call deadlocks. Use async all the way up, return Task rather than void except in an event handler, and pass a CancellationToken through anything that can take one. ConfigureAwait(false) matters in library code, where capturing the caller's context is pointless and occasionally fatal.",
   'code': r'''using System;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

class Client
{
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(10) };

    // async all the way, with a token that can cancel the request
    public static async Task<string> FetchAsync(string url, CancellationToken ct = default)
    {
        using var response = await Http.GetAsync(url, ct).ConfigureAwait(false);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
    }

    public static async Task Main()
    {
        using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            var body = await FetchAsync("https://example.com", cts.Token);
            Console.WriteLine($"got {body.Length} chars");
        }
        catch (OperationCanceledException)
        {
            Console.WriteLine("timed out, the thread was never blocked");
        }
        catch (HttpRequestException e)
        {
            Console.WriteLine($"request failed: {e.Message}");
        }
    }
}''',
   'lang': 'csharp'},
  {'name': 'Exceptions, disposal and using',
   'body': "An exception is for the exceptional: a broken invariant, a failed dependency, a caller that passed something impossible. Using one for control flow, a lookup that misses or a validation that fails, costs a stack unwind and makes the code harder to read, so a Try method or a result type is the better shape for an expected failure. When you do throw, throw the most specific type and include the data a responder needs, and never swallow an exception with an empty catch. Disposal is the other half. Anything holding an unmanaged resource implements IDisposable, and using, or a using declaration, guarantees Dispose runs even when an exception is thrown. The subtle part is the ordering: resources are disposed in reverse order of acquisition, so the dependency must be created after what it depends on. Finalizers are a safety net for a class that owns an unmanaged handle directly, and a class with a finalizer needs GC.SuppressFinalize in Dispose, or the object survives an extra collection for nothing.",
   'code': r'''using System;
using System.IO;

public sealed class ReportWriter : IDisposable, IAsyncDisposable
{
    private readonly StreamWriter _writer;
    private bool _disposed;

    public ReportWriter(string path) => _writer = new StreamWriter(path);

    public void Write(string line)
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        _writer.WriteLine(line);
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        _writer.Dispose();          // flush and close, even on the exception path
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed) return;
        _disposed = true;
        await _writer.DisposeAsync().ConfigureAwait(false);
    }
}

class Program
{
    static void Main()
    {
        // declared, not nested: disposed at the end of the scope, in reverse order
        using var writer = new ReportWriter("report.txt");
        writer.Write("first");
        try
        {
            writer.Write("second");
            throw new InvalidOperationException("something upstream failed");
        }
        catch (InvalidOperationException e)
        {
            Console.Error.WriteLine($"handled: {e.Message}");
        }
        // writer is flushed here even though the try threw
        Console.WriteLine(File.ReadAllText("report.txt"));
    }
}''',
   'lang': 'csharp'},
  {'name': 'Generics, interfaces and dependency injection',
   'body': "Generics move a type check from run time to compile time and remove the boxing that a collection of object would pay. A constraint such as where T : class, new() or where T : IComparable<T> tells the compiler what it may do with T, and the JIT produces specialised code for the value types, which is why List<int> does not box. Interfaces are the seam that dependency injection plugs into, and the container's job is to build the graph and own the lifetime. Three lifetimes and one rule: singleton for stateless shared services, scoped for anything per request that holds state, transient for cheap stateless objects, and never a scoped service captured by a singleton, because that turns a per-request object into a shared one and the bug appears as data from another request. Register against the interface, keep constructors honest about what a class needs, and prefer a small number of dependencies as a design signal rather than hiding them behind a service locator.",
   'code': r'''using System;
using System.Collections.Generic;
using Microsoft.Extensions.DependencyInjection;

public interface IClock { DateTimeOffset UtcNow { get; } }
public interface IOrderRepository { IReadOnlyList<string> Recent(int take); }

public sealed class SystemClock : IClock
{
    public DateTimeOffset UtcNow => DateTimeOffset.UtcNow;
}

public sealed class OrderRepository : IOrderRepository
{
    public IReadOnlyList<string> Recent(int take) => new[] { "o1", "o2", "o3" }[..take];
}

public sealed class OrderReport
{
    private readonly IClock _clock;
    private readonly IOrderRepository _repo;

    public OrderReport(IClock clock, IOrderRepository repo) => (_clock, _repo) = (clock, repo);

    public string Render() => $"as of {_clock.UtcNow:O}: {string.Join(", ", _repo.Recent(2))}";
}

// a generic helper with a constraint, so the compiler knows what T can do
public static class Cache<T> where T : class
{
    private static readonly Dictionary<string, T> Items = new();
    public static void Put(string key, T value) => Items[key] = value;
    public static T? Get(string key) => Items.TryGetValue(key, out var v) ? v : null;
}

class Program
{
    static void Main()
    {
        var services = new ServiceCollection();
        services.AddSingleton<IClock, SystemClock>();          // stateless: one instance
        services.AddScoped<IOrderRepository, OrderRepository>(); // per request in a web app
        services.AddTransient<OrderReport>();

        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();
        Console.WriteLine(scope.ServiceProvider.GetRequiredService<OrderReport>().Render());
    }
}''',
   'lang': 'csharp'},
  {'name': 'The garbage collector, and what it will not collect',
   'body': "The .NET collector is generational: new objects go to gen 0, survivors are promoted to gen 1 and then gen 2, and a gen 0 collection is cheap because most objects die young. Large objects, arrays over about eighty-five kilobytes, go to the large object heap and are collected with gen 2, which is why a request that allocates a big buffer per call is expensive in a way the same number of small allocations is not. What the collector will not do is release an object something still references, which is why a static event handler, a cached delegate, a static dictionary used as a cache with no eviction, or a captured variable in a long-lived closure keeps its whole object graph alive. That is a memory leak in a managed language, and it looks exactly like one. The tools are the same as anywhere: measure allocations, look at the object graph with a memory profiler, and check statics first.",
   'code': r'''using System;
using System.Collections.Concurrent;
using System.Runtime.CompilerServices;

class Program
{
    // a static cache with no bound is the classic managed leak: every entry lives forever
    private static readonly ConcurrentDictionary<string, byte[]> Leaky = new();

    // a bounded cache with eviction is the fix
    private static readonly ConcurrentDictionary<string, byte[]> Bounded = new();
    private const int MaxEntries = 1_000;

    static void Cache(string key, byte[] value)
    {
        if (Bounded.Count >= MaxEntries)
        {
            foreach (var k in Bounded.Keys) { Bounded.TryRemove(k, out _); break; }
        }
        Bounded[key] = value;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static long MeasureAllocations()
    {
        var before = GC.GetAllocatedBytesForCurrentThread();
        var buffer = new byte[1024];
        for (var i = 0; i < 100; i++) buffer[i] = (byte)i;
        return GC.GetAllocatedBytesForCurrentThread() - before;
    }

    static void Main()
    {
        Console.WriteLine($"allocated: {MeasureAllocations()} bytes for a 1 KB buffer");
        Console.WriteLine($"gen0 collections: {GC.CollectionCount(0)}");
        Cache("k1", new byte[2048]);
        Console.WriteLine($"cached: {Bounded.Count}, heap: {GC.GetTotalMemory(false) / 1024} KB");
        Leaky.Clear();      // static state outlives everything: clear it deliberately
    }
}''',
   'lang': 'csharp'},
  {'name': 'Pattern matching and switch expressions',
   'body': "Pattern matching lets a conditional express shape rather than a chain of casts. A type pattern with a designation, a property pattern, a relational pattern, a list pattern and a constant pattern all compose, and a switch expression turns them into a value rather than a statement, which is shorter and exhaustively checked when the compiler can prove it. The feature earns its place where the alternative is a chain of if statements each casting the same object, which is the shape of a command handler, a pricing rule or a parser. Two details matter. Order is significant in a switch expression, since the first matching arm wins, so put the specific patterns before the general ones. And a discard arm that throws is how you express this should be impossible, which turns a silent fall-through into a clear failure at the point where an assumption broke.",
   'code': r'''using System;

public abstract record Payment;
public sealed record Card(string Last4, decimal Amount) : Payment;
public sealed record Upi(string Handle, decimal Amount) : Payment;
public sealed record Wallet(string Provider, decimal Amount) : Payment;
public sealed record Cash(decimal Amount) : Payment;

public static class Fees
{
    // a switch expression over shapes: order matters, specific before general
    public static decimal FeeFor(Payment p) => p switch
    {
        Card { Amount: < 500m }                 => 0m,
        Card                                    => Math.Round(p.Amount * 0.019m, 2),
        Upi                                     => 0m,
        Wallet { Provider: "acme-pay" }         => 0m,
        Wallet                                  => Math.Round(p.Amount * 0.025m, 2),
        Cash                                    => 10m,
        _ => throw new ArgumentOutOfRangeException(nameof(p), p, "unknown payment type"),
    };

    public static string Describe(object value) => value switch
    {
        int n when n < 0                       => "negative int",
        int n                                  => $"int {n}",
        string { Length: 0 }                   => "empty string",
        string s                               => $"string of {s.Length}",
        decimal d                              => $"money {d:0.00}",
        null                                   => "nothing",
        _                                      => $"other {value.GetType().Name}",
    };
}

class Program
{
    static void Main()
    {
        Payment[] payments = { new Card("4242", 400m), new Card("4242", 2000m), new Upi("a@b", 900m),
                               new Wallet("acme-pay", 300m), new Cash(150m) };
        foreach (var p in payments)
            Console.WriteLine($"{p.GetType().Name,-6} {p.Amount,7} fee {Fees.FeeFor(p)}");

        Console.WriteLine(Fees.Describe(42));
        Console.WriteLine(Fees.Describe(""));
    }
}''',
   'lang': 'csharp'},
  {'name': 'Reflection and attributes',
   'body': "Reflection inspects and invokes types at run time: typeof and GetType give you a Type, and from it you can read properties, find attributes, create instances and call methods by name. Attributes are the declarative half, metadata attached to a type, member or parameter that something reads later, which is how serialisers, test runners, dependency injection and validators work without knowing your classes in advance. The cost is real. A reflective call is hundreds of times slower than a direct one, it defeats trimming and ahead-of-time compilation, and it turns a compile-time error into a run-time one. The pattern that holds up is to use reflection at startup, build and cache delegates or expressions once, and call those on the hot path. For anything performance-sensitive or trimmed, a source generator that emits the code at compile time gives the same convenience with none of the run-time cost.",
   'code': r'''using System;
using System.Linq;
using System.Reflection;

[AttributeUsage(AttributeTargets.Property)]
public sealed class ColumnAttribute : Attribute
{
    public string Name { get; }
    public ColumnAttribute(string name) => Name = name;
}

public sealed class OrderRow
{
    [Column("order_id")] public string Id { get; init; } = "";
    [Column("total_minor")] public long TotalMinor { get; init; }
    public string Internal { get; init; } = "not a column";
}

public static class MiniMapper
{
    public static string ToInsertSql<T>() where T : new()
    {
        var cols = typeof(T).GetProperties()
            .Select(p => (Prop: p, Attr: p.GetCustomAttribute<ColumnAttribute>()))
            .Where(x => x.Attr is not null)
            .ToArray();

        var names = string.Join(", ", cols.Select(c => c.Attr!.Name));
        var values = string.Join(", ", cols.Select(c => "@" + c.Prop.Name));
        return $"INSERT INTO {typeof(T).Name.ToLowerInvariant()} ({names}) VALUES ({values})";
    }
}

class Program
{
    static void Main()
    {
        Console.WriteLine(MiniMapper.ToInsertSql<OrderRow>());

        // reflection at startup, cached: never on a hot path
        var type = typeof(OrderRow);
        var setter = type.GetProperty(nameof(OrderRow.Id))!;
        var instance = Activator.CreateInstance<OrderRow>();
        setter.SetValue(instance, "ord_1");
        Console.WriteLine($"set by reflection: {instance.Id}, attributes on the type: {type.GetProperties().Length}");
    }
}''',
   'lang': 'csharp'},
  {'name': 'Async streams and IAsyncEnumerable',
   'body': "IAsyncEnumerable<T> is a sequence that arrives asynchronously: await foreach consumes it, and an async iterator produces it with yield return inside an async method. It is the right shape for a paged API, a database reader or a file parsed line by line, because it streams instead of buffering, so memory stays flat no matter how many items the source has. Three details make it usable in production. Pass a CancellationToken and mark the parameter with EnumeratorCancellation so a caller's token reaches the iterator. Dispose is asynchronous too, which is why await foreach calls DisposeAsync, and that is what closes the reader or the response. And do not mix it with a Task that returns a list, because awaiting a list defeats the point: the caller gets everything at once and the streaming benefit disappears. Over an HTTP boundary it needs a streaming response or a gRPC stream, since a JSON array serialises to one document.",
   'code': r'''using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;

public static class Streams
{
    // an async iterator: one line at a time, constant memory
    public static async IAsyncEnumerable<string> ReadLinesAsync(
        string path, [EnumeratorCancellation] CancellationToken ct = default)
    {
        using var reader = new StreamReader(path);
        while (!reader.EndOfStream)
        {
            ct.ThrowIfCancellationRequested();
            var line = await reader.ReadLineAsync(ct);
            if (line is not null) yield return line;
        }
    }

    // paging over an API, yielding as pages arrive instead of buffering all of them
    public static async IAsyncEnumerable<int> PagesAsync(int pages, [EnumeratorCancellation] CancellationToken ct = default)
    {
        for (var page = 1; page <= pages; page++)
        {
            await Task.Delay(50, ct);              // stands in for the HTTP call
            yield return page;
        }
    }
}

class Program
{
    static async Task Main()
    {
        using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(10));
        var total = 0;

        await foreach (var page in Streams.PagesAsync(3, cts.Token))
        {
            total += page;
            Console.WriteLine($"page {page}");
        }
        Console.WriteLine($"sum {total}");
    }
}''',
   'lang': 'csharp'},
  {'name': 'Performance profiling',
   'body': "Profiling is a measurement discipline, and the first rule is to measure the build you ship: a Debug build has no optimisations and its timings mean nothing. Start with the cheapest instruments, counters for CPU, allocation rate, exception rate and garbage collections, because most slow services are allocation-bound rather than CPU-bound and the fix is a cache or a buffer rather than an algorithm. Then a trace, which shows which method is hot and, crucially, which caller made it hot. Only then a benchmark, with a tool designed for it, because a Stopwatch around a method in a console app measures the JIT and the first-call cost as much as the work. And be careful with micro-optimisation: a ten percent improvement in a method that is two percent of the request is worth nothing, while a synchronous HTTP call inside a loop is worth everything. Write the number down before and after, in the same environment.",
   'code': r'''// dotnet tooling first, code second
// dotnet-counters monitor -p <pid> System.Runtime
// dotnet-trace collect -p <pid> --duration 00:00:20
// dotnet-counters: cpu-usage, alloc-rate, exception-count, gen-2-gc-count

using System;
using System.Collections.Generic;
using System.Diagnostics;

class Program
{
    static readonly List<int> Numbers = new();

    // the fix that a profile usually points at: stop allocating per call
    static long SumAllocating(int n)
    {
        long total = 0;
        for (var i = 0; i < n; i++)
        {
            var row = new int[] { i, i * 2, i * 3 };     // a heap allocation per iteration
            total += row[0] + row[1] + row[2];
        }
        return total;
    }

    static long SumStackAlloc(int n)
    {
        long total = 0;
        Span<int> row = stackalloc int[3];               // no heap allocation at all
        for (var i = 0; i < n; i++)
        {
            row[0] = i; row[1] = i * 2; row[2] = i * 3;
            total += row[0] + row[1] + row[2];
        }
        return total;
    }

    static void Main()
    {
        const int n = 1_000_000;
        SumAllocating(1_000); SumStackAlloc(1_000);      // warm up the JIT before timing

        var before = GC.GetAllocatedBytesForCurrentThread();
        var sw = Stopwatch.StartNew();
        var a = SumAllocating(n);
        sw.Stop();
        Console.WriteLine($"allocating: {a} in {sw.ElapsedMilliseconds} ms, " +
                          $"{GC.GetAllocatedBytesForCurrentThread() - before:N0} bytes");

        before = GC.GetAllocatedBytesForCurrentThread();
        sw.Restart();
        var b = SumStackAlloc(n);
        sw.Stop();
        Console.WriteLine($"stackalloc: {b} in {sw.ElapsedMilliseconds} ms, " +
                          $"{GC.GetAllocatedBytesForCurrentThread() - before:N0} bytes");
    }
}''',
   'lang': 'csharp'},
 ],
}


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
