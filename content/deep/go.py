# -*- coding: utf-8 -*-
"""Deep page."""

PAGE = {
    'title': 'Go',
    'standfirst': 'Go compiles to a single binary, runs thousands of goroutines on a few threads, and makes errors part of the return value. Those three decisions explain almost every Go bug you will meet and every reason companies run it in production.',
    'what': {
     'plain': 'Go is a compiled, statically typed language with a small syntax, a garbage collector, and concurrency built into the language rather than a library. A program is a module of packages; go build produces one binary with no runtime to install. Goroutines are cheap threads scheduled by the Go runtime, and channels are the typed pipes you use to talk between them. Errors are values: functions return them, callers check them, and panic is reserved for states the program cannot continue from.',
     'picture': 'An API serves 4,000 requests a second on three pods. A new endpoint starts a goroutine per item in a request, with no limit. Under a batch of 50,000 items it spawns 50,000 goroutines, memory climbs to 3GB, the pod is OOMKilled, and the goroutine profile shows 51,204 goroutines all blocked on a channel nobody is reading.',
     'aside': 'Go gives you concurrency that costs almost nothing to start, which is exactly why unbounded concurrency is the most common way a Go service dies. The language makes it easy to spawn and does not make you bound it.',
    },
    'why': {
     'problem': 'Go is the language of infrastructure: Docker, Kubernetes, Terraform, Prometheus, most of the tooling you already use. It is also the default choice for a small API that must handle a lot of connections on little hardware, and it is unusually easy to hand to a team because the whole language fits in a week and gofmt ends formatting arguments.',
     'before': 'Before Go, a service with thousands of concurrent connections meant threads and the memory they cost, or an event loop and the callback pyramid it produced. Goroutines with a growable stack and a scheduler in user space made that cheap, and a compiled binary with no runtime made deployment a copy.',
     'aside': 'The trade: you get fast builds, small binaries and cheap concurrency, and you take on doing manually what other languages do for you, which means checking every error, bounding every fan-out, and cancelling every context.',
    },
    'concepts': [
     {
      'name': 'One binary, one module: how Go builds',
      'body': 'A Go program is a module with a name, declared in go.mod, containing packages in directories. go build compiles the packages you import, links them with the runtime and the garbage collector, and writes a single binary that has no external dependencies: no JVM, no interpreter, no shared library. That binary is why Go deploys are a copy and a restart. Dependencies are pinned in go.mod and go.sum, and go mod tidy reconciles them. Cross compilation is a pair of environment variables, GOOS and GOARCH, and a static binary for a scratch container is CGO_ENABLED=0. Two things surprise people. The compiler refuses unused imports and unused local variables, which is a feature that feels like a scolding for a week. And the build cache is content addressed and shared across projects, so a clean build of a small service takes a second and the first build on a new machine takes longer than the rest of the year combined.',
      'code': '''go mod init example.com/orders        # writes go.mod
go mod tidy                          # add missing, drop unused
go build -o bin/api ./cmd/api        # one binary, no runtime needed
go run ./cmd/api                     # compile and run, for development
go vet ./...                         # the checks the compiler does not do

# a static binary for a container with nothing in it
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -o bin/api ./cmd/api

# cross compile for a laptop from CI
GOOS=darwin GOARCH=arm64 go build -o bin/api-darwin ./cmd/api

# the errors you will meet on day one
# go: cannot find main module; see 'go help modules'
# ./main.go:9:2: "fmt" imported and not used
# ./main.go:14:2: declared and not used: total''',
      'lang': 'bash',
     },
     {
      'name': 'Errors are values, and wrapping is how you add context',
      'body': "A Go function that can fail returns an error as its last value, and the caller decides what to do. There are no exceptions, so there is no invisible control flow, and the cost is that every call site has three lines of if err != nil. That is the design, not an oversight. The part people get wrong is how to add context without losing the original. fmt.Errorf with the %w verb wraps an error, so errors.Is can find a sentinel through the chain and errors.As can extract a typed error, while %v formats the message and throws the chain away. Sentinel errors are package level values compared with errors.Is, custom types implement Error() and Unwrap(), and errors.Join combines several. A handler at the edge inspects the chain once and maps it to a status code. Returning a bare error from a deep function loses the caller's ability to tell a timeout from a validation failure, and logging an error at every level prints the same failure five times, which is why the rule is wrap on the way up and log once at the top.",
      'code': '''var ErrNotFound = errors.New("not found")

func (s *Store) Order(ctx context.Context, id int64) (*Order, error) {
    row := s.db.QueryRowContext(ctx, "select id, total from orders where id = $1", id)
    var o Order
    if err := row.Scan(&o.ID, &o.Total); err != nil {
        if errors.Is(err, sql.ErrNoRows) {
            return nil, fmt.Errorf("order %d: %w", id, ErrNotFound)   // wrap, keep the cause
        }
        return nil, fmt.Errorf("order %d: %w", id, err)
    }
    return &o, nil
}

// the edge: inspect once, answer once
if errors.Is(err, ErrNotFound) { http.Error(w, "not found", 404); return }
var vErr *ValidationError
if errors.As(err, &vErr) { http.Error(w, vErr.Error(), 400); return }
http.Error(w, "internal", 500)

// %v formats and destroys the chain: errors.Is cannot see through it
fmt.Errorf("order %d: %v", id, err)''',
      'lang': 'go',
     },
     {
      'name': 'Interfaces are satisfied implicitly, including the nil that is not nil',
      'body': 'A Go interface is a set of method signatures, and a type satisfies it by having those methods. There is no implements keyword and no declaration: io.Reader is anything with Read([]byte) (int, error), which is why files, network connections, gzip readers and strings all work with the same function. The idiom is to define interfaces where they are consumed, keep them small, and accept the narrowest one you need, which is why the standard library has single method interfaces everywhere. The trap that catches everyone is the nil interface. An interface value is a pair of a type and a value, and it is nil only when both are nil. So a function that returns error and returns a typed nil pointer produces an interface that is not nil, and if err != nil fires even though nothing went wrong. The fix is to return nil explicitly on the success path, or to never return a concrete pointer type from a function declared to return an error.',
      'code': '''type Reader interface { Read(p []byte) (n int, err error) }

// satisfied by anything with that method, no declaration needed
func count(r io.Reader) (int64, error) { return io.Copy(io.Discard, r) }

// the nil interface trap: this returns a non nil error
type MyError struct{ msg string }
func (e *MyError) Error() string { return e.msg }

func do() error {
    var e *MyError = nil
    return e                  // error interface holds (type=*MyError, value=nil)
}
fmt.Println(do() == nil)      // false
fmt.Println(do())             // <nil>   <- prints nil, but is not nil

// the fix: return the interface's zero value explicitly
func doFixed() error {
    var e *MyError
    if e == nil { return nil }
    return e
}''',
      'lang': 'go',
     },
     {
      'name': 'Slices and maps: the aliasing that bites',
      'body': 'A slice is a header of three words: a pointer to an array, a length, and a capacity. Copying a slice copies the header, not the data, so two slices can share one backing array. That is why append is not always safe to ignore: if the capacity allows, append writes into the shared array, so appending to s2 can silently overwrite what s1 sees. The classic bug is a batch builder that appends to a reusable buffer, or a loop that does s = append(s[:0], row...) and hands out slices that all end up holding the last row. The fix is to copy the data when you hand it out, or to use a full slice expression s[i:j:j] to cap the capacity so append must allocate. Maps have their own rules: a nil map can be read but not written, writing panics, so a struct with a map field needs it initialised in the constructor. Iteration order is randomised on purpose, so code that depends on it fails intermittently. And a map is not safe for concurrent writes: the runtime detects it and kills the process with a message you cannot recover from.',
      'code': '''a := make([]int, 3, 10)      // len 3, cap 10
b := append(a, 99)           // writes into a's array: a[:4] now ends with 99

rows := make([][]byte, 0, 3)
buf := make([]byte, 0, 64)
for _, r := range data {
    buf = append(buf[:0], r...)     // reuse the buffer
    rows = append(rows, buf)        // every entry points at the same array
}
// fix: copy, or hand out a capped slice
rows = append(rows, append([]byte(nil), r...))

// nil map: reads are fine, writes panic
var m map[string]int
_ = m["x"]          // ok, zero value
m["x"] = 1          // panic: assignment to entry in nil map

// the concurrent write, which is fatal and not recoverable
// fatal error: concurrent map writes
// fix: sync.Mutex, sync.Map, or a sharded map''',
      'lang': 'go',
     },
     {
      'name': 'Goroutines, channels, and the leak you cannot see',
      'body': 'go f() starts a goroutine: a few kilobytes of stack that grows as needed, scheduled by the Go runtime onto a small pool of OS threads. That is why ten thousand of them is normal and ten thousand threads is not. Channels are the typed pipe between them: unbuffered sends block until someone receives, buffered sends block when the buffer is full, and close tells every reader that no more values are coming. A select waits on several at once, and a case on a done channel is how cancellation reaches a blocked goroutine. The failure mode is the goroutine leak. A goroutine blocked on a send or receive with nobody on the other end never finishes, and nothing tells you: the process keeps running, memory grows slowly, and the goroutine count climbs. Every goroutine you start should have a way to end, which usually means a context, a closed channel, or a timeout. runtime.NumGoroutine and the pprof goroutine profile are how you see them, and the profile shows you the exact line where each one is parked.',
      'code': '''func leak() {
    ch := make(chan int)          // unbuffered
    go func() { ch <- 1 }()       // blocks forever: nobody receives
    // function returns, goroutine and channel are stuck
}

func fixed(ctx context.Context) (int, error) {
    ch := make(chan int, 1)       // buffered: the send cannot block
    go func() { ch <- compute() }()
    select {
    case v := <-ch:
        return v, nil
    case <-ctx.Done():
        return 0, ctx.Err()       // caller's deadline wins
    }
}

// see them: count, then the profile that names the line
log.Printf("goroutines=%d", runtime.NumGoroutine())
// http://localhost:6060/debug/pprof/goroutine?debug=2
// 51,204 @ 0x43a1c5 0x44b2f1
// #	0x44b2f0	main.worker+0x90	/app/worker.go:42''',
      'lang': 'go',
     },
     {
      'name': 'Bounded concurrency: worker pools, errgroup, and backpressure',
      'body': 'Unbounded fan-out is the default mistake: a loop with go inside it turns one request into a thousand goroutines and a thousand open connections, and the database refuses them. The fix is a limit, and Go gives you three ways to write one. A buffered channel as a semaphore is the primitive: send to acquire, receive to release. golang.org/x/sync/errgroup wraps a WaitGroup with the first error and a context that cancels the rest, and SetLimit caps how many run at once. A fixed pool of workers reading from a jobs channel is the version that also gives you a queue and backpressure, because a full channel blocks the producer instead of piling up work in memory. Whichever you pick, the three things to get right are the limit, the cancellation, and the wait: a fan-out with no WaitGroup returns before the work finishes, and a fan-out with no context keeps working after the caller has given up.',
      'code': '''// semaphore: the smallest bound
sem := make(chan struct{}, 8)
var wg sync.WaitGroup
for _, id := range ids {
    wg.Add(1)
    sem <- struct{}{}                 // blocks when 8 are in flight
    go func(id int64) {
        defer wg.Done()
        defer func() { <-sem }()
        process(ctx, id)
    }(id)
}
wg.Wait()

// errgroup: the first error cancels the rest, and the limit is one line
g, ctx := errgroup.WithContext(ctx)
g.SetLimit(8)
for _, id := range ids {
    id := id
    g.Go(func() error { return process(ctx, id) })
}
if err := g.Wait(); err != nil { return fmt.Errorf("fan-out: %w", err) }

// the leak that follows an unbounded fan-out
// 50,000 items -> 50,000 goroutines -> 3GB RSS -> OOMKilled''',
      'lang': 'go',
     },
     {
      'name': 'Context: one deadline that cancels everything',
      'body': "context.Context carries a deadline, a cancellation signal and request scoped values across function calls, and it is the first parameter of almost every function that does IO. A handler creates one from the request, a timeout wraps it, and every database call, HTTP call and goroutine downstream watches ctx.Done(). When the client disconnects, the request context is cancelled, and anything still working on it stops instead of finishing work nobody will read. Three rules keep it honest. Always call the cancel function you are given, with defer, or the timer leaks until it fires. Never store a context in a struct, because it belongs to one call, not to an object's lifetime. And never pass nil: use context.TODO() while you decide, and context.Background() only at the top of a program or a test. The symptom of a missing context is a service that keeps working on requests whose client has gone, and a shutdown that hangs because a query is still running.",
      'code': '''func (h *Handler) Get(w http.ResponseWriter, r *http.Request) {
    ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
    defer cancel()                       // releases the timer, always

    order, err := h.store.Order(ctx, id)
    if errors.Is(err, context.DeadlineExceeded) {
        http.Error(w, "upstream too slow", 504)
        return
    }
    ...
}

// outbound calls inherit the same deadline
req, _ := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
resp, err := h.client.Do(req)

// the errors that mean the context ended, not that the code is wrong
// context deadline exceeded
// context canceled

// and the rule that keeps it simple: ctx is the first argument, never a field
func (s *Store) Order(ctx context.Context, id int64) (*Order, error)''',
      'lang': 'go',
     },
     {
      'name': 'Testing: table tests, httptest, and the race detector',
      'body': 'Go ships its test runner, and the idioms are short. A test file ends in _test.go, a test is func TestX(t *testing.T), and a table of cases run with t.Run gives you subtests with names you can run alone with -run. httptest.NewServer gives you a real HTTP server on a random port for client code, and httptest.NewRecorder gives you a fake response writer for handler code, so no mocking library is needed for most things. The race detector is the tool that changes how you work: go test -race instruments memory access and reports a data race with both stacks, which turns a bug that appears once a week in production into a failing test. Benchmarks are functions starting with Benchmark and are run with -bench, with -benchmem to show allocations, which is how you find the string concatenation in a hot loop. Since Go 1.18, go test -fuzz mutates inputs and looks for a panic, and any input it finds becomes a permanent test case.',
      'code': '''func TestParseTotal(t *testing.T) {
    tests := []struct{ name, in string; want int; wantErr bool }{
        {"plain", "100", 100, false},
        {"with decimals", "100.50", 100, false},
        {"empty", "", 0, true},
        {"garbage", "abc", 0, true},
    }
    for _, tc := range tests {
        tc := tc
        t.Run(tc.name, func(t *testing.T) {
            t.Parallel()
            got, err := ParseTotal(tc.in)
            if (err != nil) != tc.wantErr { t.Fatalf("err=%v wantErr=%v", err, tc.wantErr) }
            if got != tc.want { t.Errorf("got %d want %d", got, tc.want) }
        })
    }
}

// a handler, with a real request and a recorded response
req := httptest.NewRequest("GET", "/orders/7", nil)
rec := httptest.NewRecorder()
h.Get(rec, req)
if rec.Code != 200 { t.Fatalf("code=%d body=%s", rec.Code, rec.Body) }

# the command that finds the bug your tests cannot see
go test -race ./...
# WARNING: DATA RACE
# Write at 0x00c0001 by goroutine 7:  main.(*Cache).Set()
# Previous read at 0x00c0001 by goroutine 8: main.(*Cache).Get()''',
      'lang': 'go',
     },
     {
      'name': 'Generics: type parameters, constraints and when not to',
      'body': 'Go 1.18 added type parameters, and the honest summary is that they remove a specific kind of duplication rather than changing how the language is written. A generic function declares type parameters with a constraint, the constraint is an interface that describes what the code may do with the type, and `any` means it may do nothing but store and pass it. The two useful constraints are `comparable` for a map key or an equality check, and a union such as `int | int64 | float64` for a numeric helper. Where it pays: a data structure, a `Map`/`Filter` helper, a generic cache, a typed result type. Where it does not: business logic, which reads worse with type parameters and gains nothing, and anything that would need a constraint listing every method, because an interface is then the clearer tool. The mistakes are a constraint with no methods and no union, which is `any` with extra steps, and reaching for generics before there are two call sites to prove the duplication is real.',
      'code': '''package main

import (
    "cmp"
    "fmt"
)

// a constraint that describes what the code may do with T
type Number interface {
    ~int | ~int64 | ~float64
}

// generic over the element type, with an explicit constraint
func Sum[T Number](values []T) T {
    var total T
    for _, v := range values {
        total += v
    }
    return total
}

// comparable is what a map key or an equality check needs
func Keys[K comparable, V any](m map[K]V) []K {
    out := make([]K, 0, len(m))
    for k := range m {
        out = append(out, k)
    }
    return out
}

// cmp.Ordered (Go 1.21+) covers the ordered built-in types
func Max[T cmp.Ordered](a, b T) T {
    if a > b {
        return a
    }
    return b
}

func main() {
    fmt.Println(Sum([]int{1, 2, 3}))          // 6
    fmt.Println(Sum([]float64{1.5, 2.5}))     // 4
    fmt.Println(Keys(map[string]int{"a": 1})) // [a]
    fmt.Println(Max(3, 7))                    // 7
}

// where not to use them: business logic, and anything that would need a
// constraint listing every method, where an interface reads better.
// a constraint with no methods and no union is `any` with extra steps.''',
      'lang': 'go',
     },
     {
      'name': 'Memory and the garbage collector',
      'body': "Go's collector is concurrent and non-generational, and the number that governs it is `GOGC`: the heap is allowed to grow to that percentage above the live heap before a collection starts, so `GOGC=100` means a collection when the heap doubles. A soft memory limit (`GOMEMLIMIT`, Go 1.19+) caps the total and lets the collector work harder as it approaches, which is the setting that stops a container being OOM-killed. What actually costs you is allocation rather than collection: every value that escapes to the heap is work for the collector, and the way to see it is `go build -gcflags=-m` for escape analysis and `GODEBUG=gctrace=1` or a heap profile for the shape of the heap. The patterns that matter: reuse buffers with `sync.Pool` on a hot path, size slices with a capacity so growth does not copy, and keep structs small enough to stay on the stack. The mistake is tuning `GOGC` to fix a latency problem caused by allocation in a loop, and the related one is a goroutine that holds a large slice alive long after it needed it.",
      'code': '''package main

import (
    "fmt"
    "runtime"
    "sync"
)

var bufPool = sync.Pool{
    New: func() any { return make([]byte, 0, 32*1024) },
}

func withPool(n int) {
    b := bufPool.Get().([]byte)
    defer bufPool.Put(b[:0])          // reset the length, keep the capacity
    for i := 0; i < n; i++ {
        b = append(b, 'x')
    }
}

func withoutPool(n int) {
    b := make([]byte, 0, 32*1024)     // a fresh 32 KB allocation every call
    for i := 0; i < n; i++ {
        b = append(b, 'x')
    }
}

func main() {
    var m runtime.MemStats

    for i := 0; i < 10000; i++ {
        withoutPool(1024)
    }
    runtime.ReadMemStats(&m)
    fmt.Println("without pool, total allocated MB:", m.TotalAlloc/1024/1024)

    for i := 0; i < 10000; i++ {
        withPool(1024)
    }
    runtime.ReadMemStats(&m)
    fmt.Println("with pool, total allocated MB:", m.TotalAlloc/1024/1024)

    // the knobs: GOGC=100 means collect when the heap doubles;
    // GOMEMLIMIT is a soft cap that stops a container being OOM-killed.
    fmt.Println("GOGC:", 100)
}

// to see what escapes: go build -gcflags=-m ./...
// to see collections: GODEBUG=gctrace=1 ./app
// the mistake: tuning GOGC for a latency problem caused by allocating in a loop.''',
      'lang': 'go',
     },
     {
      'name': 'Project layout: what a Go repository looks like',
      'body': 'Go has an opinionated layout that is mostly enforced by the toolchain rather than by a document. One module per repository, declared in `go.mod`, with `go.sum` pinning the hashes of every dependency; `main` packages under `cmd/<binary>` so a repository can build several binaries; the importable code under `internal/` when it must not be imported by anyone outside the module, which the compiler enforces; and the rest at the top level by domain rather than by layer, so `orders/` holds its handler, its store and its types instead of three directories called handlers, services and models. Tests live beside the code as `_test.go`, and test data in `testdata/`, which the toolchain ignores. The conventions that prevent pain: never a `src/` directory (that is the GOPATH era), a package name that says what it provides rather than what it is (`orders`, not `models`), and a small number of exported identifiers per package, because the exported surface is the API you have to keep. The mistake is copying a Java-style layered tree, which in Go produces import cycles and packages named `utils`.',
      'code': '''# a layout that the toolchain and the community both expect
orders-service/
  go.mod                     module example.com/orders-service
  go.sum                     dependency hashes, committed
  cmd/
    api/
      main.go                package main: flags, wiring, no business logic
    worker/
      main.go                a second binary from the same module
  internal/
    orders/
      service.go             the domain logic
      store.go               the database access
      service_test.go        tests beside the code
      testdata/
        orders.json          fixtures, ignored by the toolchain
    platform/
      config/                shared plumbing
      httpserver/
  api/
    openapi.yaml             the contract, if you publish one
  Makefile

# go.mod
#   module example.com/orders-service
#   go 1.22
#   require github.com/jackc/pgx/v5 v5.6.0
#
# the rules that prevent pain:
#   internal/ is enforced by the compiler: outside the module, the import fails
#   package names say what they provide (orders, not models; not utils)
#   domain directories, not layers: handlers/services/models at the top level
#   is the Java tree that produces import cycles here
#   no src/ directory, which is the GOPATH era
#
# build and check:
#   go build ./... && go vet ./... && go test -race ./...''',
      'lang': 'bash',
     },
    ],
    'worked': [
     {
      'title': 'The service that grew to 50,000 goroutines',
      'problem': 'A bulk endpoint takes a list of ids, processes each one in its own goroutine, and returns when they are done. At 200 ids it is fast. At 50,000 the pod is OOMKilled, and the logs show no panic, only a restart.',
      'steps': [
       {
        'text': 'Measure the goroutine count before changing code. It is the cheapest signal and it names the problem.',
        'code': '''log.Printf("goroutines=%d heap=%dMB", runtime.NumGoroutine(), memStats.Alloc/1e6)
// goroutines=1204  heap=90MB      before the request
// goroutines=51204 heap=2980MB    during it''',
        'lang': 'go',
       },
       {
        'text': 'Take the goroutine profile and read where they are parked, not how many there are.',
        'code': '''import _ "net/http/pprof"
go func() { log.Println(http.ListenAndServe("localhost:6060", nil)) }()
// curl -s localhost:6060/debug/pprof/goroutine?debug=2 | head -30
// 50,000 @ 0x43a1c5
// #  0x44b2f0 main.process+0x90 /app/bulk.go:61
// #  0x44b3a1 main.(*Handler).Bulk.func1+0x31 /app/bulk.go:44''',
        'lang': 'go',
       },
       {
        'text': "Bound the fan-out with errgroup and a limit, and let the caller's context cancel the rest.",
        'code': '''g, ctx := errgroup.WithContext(r.Context())
g.SetLimit(16)                       // 16 in flight, not 50,000
for _, id := range ids {
    id := id
    g.Go(func() error { return h.process(ctx, id) })
}
if err := g.Wait(); err != nil { return err }''',
        'lang': 'go',
       },
       {
        'text': 'Give the whole request a deadline so a slow dependency cannot hold the fan-out open.',
        'code': '''ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
defer cancel()''',
        'lang': 'go',
       },
       {
        'text': 'Verify with the same numbers, and add a test that fails if the count goes unbounded.',
        'code': '''// after: goroutines=164 at peak, heap=120MB, p99 1.9s (was OOMKilled)
// test: run 1,000 ids through the handler with a fake store that blocks,
// assert runtime.NumGoroutine() stays under 100''',
        'lang': 'go',
       },
      ],
      'final': 'A leak measured rather than guessed, the fan-out bounded at the source, and a test that keeps the bound in place.',
     },
     {
      'title': 'The slice that changed after it was stored',
      'problem': 'A parser reads lines, appends each parsed record to a buffer, and stores a slice of the buffer in a results slice. Every record in the output ends up identical: the last one parsed. Tests pass because the test data has one line.',
      'steps': [
       {
        'text': 'Reproduce with three records and print the pointers, which shows the sharing immediately.',
        'code': r'''buf := make([]byte, 0, 64)
var out [][]byte
for _, line := range [][]byte{[]byte("a"), []byte("b"), []byte("c")} {
    buf = append(buf[:0], line...)
    out = append(out, buf)
}
fmt.Printf("%p %p %p\n", &out[0][0], &out[1][0], &out[2][0])  // all the same''',
        'lang': 'go',
       },
       {
        'text': 'Name the rule: a slice header shares its array, so reusing the buffer rewrites every slice that points at it.',
        'code': '// buf[:0] keeps the capacity, so append writes into the same array',
        'lang': 'go',
       },
       {
        'text': 'Copy on the way out, which is the version that is obviously correct.',
        'code': 'out = append(out, append([]byte(nil), buf...))',
        'lang': 'go',
       },
       {
        'text': 'Or cap the slice so append cannot reuse it, which avoids the copy until it is needed.',
        'code': 'out = append(out, buf[:len(buf):len(buf)])   // capacity == length: append must allocate',
        'lang': 'go',
       },
       {
        'text': 'Add the test that would have caught it: three records, distinct values asserted.',
        'code': '''if !bytes.Equal(out[0], []byte("a")) || !bytes.Equal(out[2], []byte("c")) {
    t.Fatalf("aliased buffer: %q %q %q", out[0], out[1], out[2])
}''',
        'lang': 'go',
       },
      ],
      'final': 'A sharing bug shown with three pointers, fixed at the boundary where the data is handed out, and locked in with a test on distinct values.',
     },
     {
      'title': 'The handler that returned an error that was nil',
      'problem': 'A handler checks if err != nil and returns 500. A validation function returns *ValidationError, nil on success. Every successful request now returns 500, and the log line says the error is <nil>.',
      'steps': [
       {
        'text': 'Print the type and the value, not the error, and the answer is immediate.',
        'code': r'''err := validate(req)
fmt.Printf("nil=%v type=%T value=%v\n", err == nil, err, err)
// nil=false type=*main.ValidationError value=<nil>''',
        'lang': 'go',
       },
       {
        'text': 'Name the rule: an interface value is nil only when both the type and the value are nil.',
        'code': '''// var e *ValidationError = nil, returned as error
// the interface holds a type pointer and a nil data pointer, so it is not nil''',
        'lang': 'go',
       },
       {
        'text': 'Fix the return type, so the success path returns a real nil interface.',
        'code': '''func validate(r Request) error {     // not *ValidationError
    if r.Total <= 0 { return &ValidationError{"total must be positive"} }
    return nil
}''',
        'lang': 'go',
       },
       {
        'text': 'Catch the next one with a vet check and a test on the success path.',
        'code': '''go vet ./...       # flags some of these, not all
// test: assert that a valid request returns a nil error and a 200
if err := validate(good); err != nil { t.Fatalf("valid request errored: %v", err) }''',
        'lang': 'go',
       },
       {
        'text': 'Verify in production terms: the 500 rate on that endpoint, which should return to zero.',
        'code': '''// before: 100% 500s on POST /orders, log lines reading error=<nil>
// after:  0% 500s, and the same test now runs in CI''',
        'lang': 'go',
       },
      ],
      'final': 'A nil that was not nil, explained by the two word interface, fixed in the signature rather than the call site.',
     },
     {
      'title': 'The cache that only raced under load',
      'problem': 'An in memory cache is a map with a mutex on write but not on read. Locally it never fails. Under production load the process dies with fatal error: concurrent map read and map write, roughly twice a week, always on the busiest pod.',
      'steps': [
       {
        'text': 'Run the tests with the race detector, which reports the race before it crashes anything.',
        'code': '''go test -race ./...
# WARNING: DATA RACE
# Read at 0x00c0000b6018 by goroutine 12:  main.(*Cache).Get()
# Write at 0x00c0000b6018 by goroutine 9:  main.(*Cache).Set()''',
        'lang': 'bash',
       },
       {
        'text': 'Take the lock on the read path too, or move the whole thing to sync.Map if the access pattern fits.',
        'code': '''type Cache struct { mu sync.RWMutex; m map[string][]byte }

func (c *Cache) Get(k string) ([]byte, bool) {
    c.mu.RLock(); defer c.mu.RUnlock()
    v, ok := c.m[k]; return v, ok
}
func (c *Cache) Set(k string, v []byte) {
    c.mu.Lock(); defer c.mu.Unlock()
    c.m[k] = v
}''',
        'lang': 'go',
       },
       {
        'text': 'Add -race to CI so the next one fails a build instead of a pod.',
        'code': '''# Makefile
test: ; go test -race -count=1 ./...''',
        'lang': 'bash',
       },
       {
        'text': 'Watch the metric that would have shown it: process restarts on one pod, with a fatal error in the log.',
        'code': '''// before: 2 restarts/week, "fatal error: concurrent map read and map write"
// after:  0 in 60 days, and one race caught in CI during the same period''',
        'lang': 'go',
       },
      ],
      'final': 'A race found by the detector rather than by an outage, the read path made safe, and CI configured to keep it that way.',
     },
    ],
    'mistakes': [
     {
      'title': 'Ignoring the error because the happy path works',
      'wrong': '''json.Unmarshal(body, &out)      // error dropped
db.Exec(query, id)             // and here''',
      'right': '''if err := json.Unmarshal(body, &out); err != nil {
    return fmt.Errorf("decode response: %w", err)
}
if _, err := db.ExecContext(ctx, query, id); err != nil {
    return fmt.Errorf("exec: %w", err)
}''',
      'why': 'An ignored error turns a failure into a zero value, so the program continues with empty data that looks real: an empty slice instead of a failed query, a zero id instead of a rejected insert. Nothing crashes, so nothing alerts. You find it as a feature that works until the dependency changes, then silently returns blanks. Handle every error you get, wrap it with %w and context, and configure the linter to fail the build on an unchecked error return, because discipline alone does not survive a deadline.',
     },
     {
      'title': 'Starting a goroutine per item with no limit',
      'wrong': '''for _, id := range ids {
    go process(ctx, id)          // 50,000 goroutines, no wait, no bound
}''',
      'right': '''g, ctx := errgroup.WithContext(ctx)
g.SetLimit(16)
for _, id := range ids { id := id; g.Go(func() error { return process(ctx, id) }) }
if err := g.Wait(); err != nil { return err }''',
      'why': "Goroutines are cheap, which makes it easy to start a hundred thousand of them and expensive to find out what that does: memory grows with the stack and the in flight work, every one of them opens a connection, and the pod is killed with no panic in the log. You find it as a goroutine count that climbs during a bulk request, then an OOMKill. Bound the fan-out with a semaphore or errgroup.SetLimit, wait for the work, and cancel through the caller's context.",
     },
     {
      'title': 'Using time.After inside a loop or a long lived function',
      'wrong': '''for {
    select {
    case v := <-ch: handle(v)
    case <-time.After(time.Second): continue     // a new timer every pass
    }
}''',
      'right': '''t := time.NewTimer(time.Second)
defer t.Stop()
for {
    select {
    case v := <-ch: handle(v)
    case <-t.C: t.Reset(time.Second)
    }
}''',
      'why': 'time.After allocates a timer that cannot be garbage collected until it fires, so a select in a loop on a busy connection creates thousands of pending timers that hold memory until each one expires. On a quiet service it is invisible; on a busy one it is a slow leak with no goroutine count change, which sends everyone looking in the wrong place. You find it as memory that grows with request rate. Use a single timer and Reset it, and cancel it with Stop.',
     },
     {
      'title': 'Sharing a map or a slice across goroutines without a lock',
      'wrong': '''var cache = map[string][]byte{}
go func() { cache[k] = v }()      // and a reader somewhere else''',
      'right': '''var mu sync.RWMutex
var cache = map[string][]byte{}
mu.Lock(); cache[k] = v; mu.Unlock()''',
      'why': 'A Go map is not safe for concurrent writes, and the runtime catches the worst cases by killing the process with fatal error: concurrent map writes, which no recover can catch. The subtler version is a slice being appended from two goroutines, which corrupts the length and loses data with no error at all. You find the fatal case as a restart with one specific log line, and the silent case as missing entries. Guard shared state with a mutex or use channels to pass ownership, and run go test -race in CI so the detector finds them first.',
     },
     {
      'title': 'Deferring inside a loop',
      'wrong': '''for _, path := range paths {
    f, _ := os.Open(path)
    defer f.Close()             // all files stay open until the function returns
}''',
      'right': '''for _, path := range paths {
    if err := readOne(path); err != nil { return err }   // defer inside a small function
}''',
      'why': 'defer runs when the surrounding function returns, not when the loop iteration ends, so a loop over ten thousand files holds ten thousand open descriptors and fails with too many open files partway through. The same pattern with database rows or response bodies leaks connections until the pool is empty. You find it as an EMFILE error on a job that used to work, or a connection pool that never recovers. Put the work in a small function so the defer fires per item, or close explicitly and check the error.',
     },
    ],
    'interview': [
     {
      'q': 'Why does Go produce a single binary, and what does that change about deployment?',
      'a': 'go build links the packages, the runtime and the garbage collector into one executable with no external dependency, so a deploy is a file copy and a restart. That removes the runtime version mismatch class of bug and makes a scratch container possible, at the cost of larger artifacts and the need to rebuild for each platform rather than shipping source.',
     },
     {
      'q': 'How do you add context to an error without losing it?',
      'a': 'Wrap it with fmt.Errorf and the %w verb, then inspect the chain with errors.Is for sentinel values and errors.As for a typed error. Using %v formats the message and drops the chain, so a caller can no longer tell a timeout from a validation failure. Wrap on the way up, log once at the top, and map the chain to a status code at the edge.',
     },
     {
      'q': 'What is the nil interface trap?',
      'a': 'An interface value holds a type and a value, and it is nil only when both are nil. A function that returns error but returns a typed nil pointer produces an interface with a non nil type, so err != nil is true while the message prints as nil. The fix is to declare the function to return error and return a literal nil on the success path.',
     },
     {
      'q': 'Two slices from the same array: how does that bite?',
      'a': 'A slice is a pointer, a length and a capacity, so copying a slice copies the header and shares the array. append writes into the shared array when capacity allows, so appending to one slice can overwrite what another sees. Handing out a slice of a reused buffer is the classic version. Fix it by copying, or by capping the capacity with a full slice expression so append must allocate.',
     },
     {
      'q': 'How do you bound concurrency in Go?',
      'a': 'Three ways, all equivalent in effect: a buffered channel used as a semaphore, errgroup with SetLimit, or a fixed pool of workers reading a jobs channel. The pool is the one that also gives backpressure, because a full channel blocks the producer. Whichever I use, I set the limit, wait for the work, and pass a context so a cancelled request stops the rest.',
     },
     {
      'q': 'What does a goroutine leak look like in production?',
      'a': 'Memory and goroutine count climb while throughput stays flat, and a profile shows thousands of goroutines parked on a channel send or receive at the same line. It is almost always a goroutine blocked on a channel nobody reads, or one waiting for a context that is never cancelled. The fixes are a buffered channel, a select on ctx.Done, and a rule that every goroutine has an exit path.',
     },
     {
      'q': 'What does context actually carry, and where does it belong?',
      'a': 'A deadline, a cancellation signal and request scoped values. It is the first parameter of a function, never a struct field, and every cancel function is deferred. It propagates down through database and HTTP calls so a client disconnect or a timeout stops work everywhere, which is the difference between a slow request and a request that keeps burning resources after the user left.',
     },
     {
      'q': 'How do you test an HTTP handler in Go?',
      'a': 'httptest.NewRequest plus httptest.NewRecorder calls the handler directly and gives you the status and body to assert, with no server and no mocking library. For client code, httptest.NewServer gives a real server on a random port. For the database, either a real one in a container or an interface with a fake implementation, and the test asserts behaviour rather than calls.',
     },
     {
      'q': 'What does the race detector do, and what does it not do?',
      'a': 'It instruments memory accesses at run time and reports two goroutines touching the same location without synchronisation, with both stacks. It only finds races on code paths the tests actually execute, so a clean run is not proof. That is why it belongs in CI with a workload that exercises concurrency, and why a fatal concurrent map write in production is still possible after a clean -race run.',
     },
     {
      'q': 'Design a service that fetches 100,000 records from an API and writes them to a database.',
      'a': 'A bounded pipeline: a producer that pages the API with a context deadline, a fixed number of workers reading from a jobs channel so a slow database creates backpressure rather than memory growth, and batched writes inside a transaction per batch. Errors go through errgroup so the first permanent failure cancels the rest, retries are bounded and only for retryable codes, and progress is a counter that a health endpoint can report. The whole thing runs as a CLI job or a worker with a checkpoint, so a restart resumes rather than starting over.',
     },
     {
      'q': 'When is a Go generic worth it, and when is an interface better?',
      'a': 'A generic pays for a data structure, a Map or Filter helper, a typed cache or a result type, where the same code would otherwise be copied per type. An interface is better for behaviour, and anything that would need a constraint listing every method is clearer as an interface. A constraint with no methods and no union is just any.',
     },
     {
      'q': 'What does GOGC control, and what does GOMEMLIMIT add?',
      'a': 'GOGC is the percentage above the live heap at which a collection starts, so 100 means collect when the heap doubles. GOMEMLIMIT is a soft cap on total memory that makes the collector work harder as it approaches, which is what stops a container being OOM-killed. Neither fixes allocation, which is usually the real cost.',
     },
     {
      'q': 'Why internal/ and cmd/ rather than src/?',
      'a': 'internal/ is enforced by the compiler, so a package there cannot be imported from outside the module. cmd/<binary> lets one module build several binaries with the wiring in main and the logic elsewhere. src/ is the GOPATH era and buys nothing, and layering by handlers/services/models at the top level tends to produce import cycles.',
     },
    ],
    'practice': [
     {
      'task': 'Write an endpoint that fans out to ten upstream calls, and prove with the goroutine profile that it never exceeds a fixed number in flight.',
      'good': 'errgroup with SetLimit, a context deadline that cancels the rest, and a profile showing the bound holding under load. A good answer also shows what the p99 was before the bound and what it is after.',
     },
     {
      'task': 'Take a slice-building function and demonstrate the aliasing bug, then fix it two ways: copy, and a full slice expression.',
      'good': 'A test that fails on the buggy version, both fixes passing, and an explanation of when the copy is worth the allocation. A good answer mentions that the bug is invisible in a test with one element.',
     },
     {
      'task': "Add -race to a project's test target and fix every race it reports, including one in a cache.",
      'good': 'The detector output before, a mutex or sync.Map after, and a CI target that runs with -race on every push. A good answer says what the detector cannot see, and names a race it would miss.',
     },
    ],
    'next': [
     ('The Go programming language specification', 'https://go.dev/ref/spec'),
     ('Effective Go', 'https://go.dev/doc/effective_go'),
     ('Go blog, errors are values', 'https://go.dev/blog/errors-are-values'),
     ('golang.org/x/sync, errgroup and semaphore', 'https://pkg.go.dev/golang.org/x/sync'),
    ],
}
