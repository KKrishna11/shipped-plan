# -*- coding: utf-8 -*-
"""Deep page: Go."""

from diagrams import chain, steps

PAGE = {
 "title": "Go",
 "standfirst": "Go compiles to a single binary, runs thousands of goroutines on a few threads, and makes errors part of the return value. Those three decisions explain almost every Go bug you will meet and every reason companies run it in production.",
 "what": {
  "plain": "Go is a compiled, statically typed language with a small syntax, a garbage collector, and concurrency built into the language rather than a library. A program is a module of packages; go build produces one binary with no runtime to install. Goroutines are cheap threads scheduled by the Go runtime, and channels are the typed pipes you use to talk between them. Errors are values: functions return them, callers check them, and panic is reserved for states the program cannot continue from.",
  "picture": "An API serves 4,000 requests a second on three pods. A new endpoint starts a goroutine per item in a request, with no limit. Under a batch of 50,000 items it spawns 50,000 goroutines, memory climbs to 3GB, the pod is OOMKilled, and the goroutine profile shows 51,204 goroutines all blocked on a channel nobody is reading.",
  "aside": "Go gives you concurrency that costs almost nothing to start, which is exactly why unbounded concurrency is the most common way a Go service dies. The language makes it easy to spawn and does not make you bound it.",
 },
 "why": {
  "problem": "Go is the language of infrastructure: Docker, Kubernetes, Terraform, Prometheus, most of the tooling you already use. It is also the default choice for a small API that must handle a lot of connections on little hardware, and it is unusually easy to hand to a team because the whole language fits in a week and gofmt ends formatting arguments.",
  "before": "Before Go, a service with thousands of concurrent connections meant threads and the memory they cost, or an event loop and the callback pyramid it produced. Goroutines with a growable stack and a scheduler in user space made that cheap, and a compiled binary with no runtime made deployment a copy.",
  "aside": "The trade: you get fast builds, small binaries and cheap concurrency, and you take on doing manually what other languages do for you, which means checking every error, bounding every fan-out, and cancelling every context.",
 },
 "concepts": [
  {"name": "One binary, one module: how Go builds",
   "body": "A Go program is a module with a name, declared in go.mod, containing packages in directories. go build compiles the packages you import, links them with the runtime and the garbage collector, and writes a single binary that has no external dependencies: no JVM, no interpreter, no shared library. That binary is why Go deploys are a copy and a restart. Dependencies are pinned in go.mod and go.sum, and go mod tidy reconciles them. Cross compilation is a pair of environment variables, GOOS and GOARCH, and a static binary for a scratch container is CGO_ENABLED=0. Two things surprise people. The compiler refuses unused imports and unused local variables, which is a feature that feels like a scolding for a week. And the build cache is content addressed and shared across projects, so a clean build of a small service takes a second and the first build on a new machine takes longer than the rest of the year combined.",
   "code": r"""go mod init example.com/orders        # writes go.mod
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
# ./main.go:14:2: declared and not used: total""",
   "lang": "bash"},
  {"name": "Errors are values, and wrapping is how you add context",
   "body": "A Go function that can fail returns an error as its last value, and the caller decides what to do. There are no exceptions, so there is no invisible control flow, and the cost is that every call site has three lines of if err != nil. That is the design, not an oversight. The part people get wrong is how to add context without losing the original. fmt.Errorf with the %w verb wraps an error, so errors.Is can find a sentinel through the chain and errors.As can extract a typed error, while %v formats the message and throws the chain away. Sentinel errors are package level values compared with errors.Is, custom types implement Error() and Unwrap(), and errors.Join combines several. A handler at the edge inspects the chain once and maps it to a status code. Returning a bare error from a deep function loses the caller's ability to tell a timeout from a validation failure, and logging an error at every level prints the same failure five times, which is why the rule is wrap on the way up and log once at the top.",
   "code": r"""var ErrNotFound = errors.New("not found")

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
fmt.Errorf("order %d: %v", id, err)""",
   "lang": "go"},
  {"name": "Interfaces are satisfied implicitly, including the nil that is not nil",
   "body": "A Go interface is a set of method signatures, and a type satisfies it by having those methods. There is no implements keyword and no declaration: io.Reader is anything with Read([]byte) (int, error), which is why files, network connections, gzip readers and strings all work with the same function. The idiom is to define interfaces where they are consumed, keep them small, and accept the narrowest one you need, which is why the standard library has single method interfaces everywhere. The trap that catches everyone is the nil interface. An interface value is a pair of a type and a value, and it is nil only when both are nil. So a function that returns error and returns a typed nil pointer produces an interface that is not nil, and if err != nil fires even though nothing went wrong. The fix is to return nil explicitly on the success path, or to never return a concrete pointer type from a function declared to return an error.",
   "code": r"""type Reader interface { Read(p []byte) (n int, err error) }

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
}""",
   "lang": "go"},
  {"name": "Slices and maps: the aliasing that bites",
   "body": "A slice is a header of three words: a pointer to an array, a length, and a capacity. Copying a slice copies the header, not the data, so two slices can share one backing array. That is why append is not always safe to ignore: if the capacity allows, append writes into the shared array, so appending to s2 can silently overwrite what s1 sees. The classic bug is a batch builder that appends to a reusable buffer, or a loop that does s = append(s[:0], row...) and hands out slices that all end up holding the last row. The fix is to copy the data when you hand it out, or to use a full slice expression s[i:j:j] to cap the capacity so append must allocate. Maps have their own rules: a nil map can be read but not written, writing panics, so a struct with a map field needs it initialised in the constructor. Iteration order is randomised on purpose, so code that depends on it fails intermittently. And a map is not safe for concurrent writes: the runtime detects it and kills the process with a message you cannot recover from.",
   "code": r"""a := make([]int, 3, 10)      // len 3, cap 10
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
// fix: sync.Mutex, sync.Map, or a sharded map""",
   "lang": "go"},
  {"name": "Goroutines, channels, and the leak you cannot see",
   "body": "go f() starts a goroutine: a few kilobytes of stack that grows as needed, scheduled by the Go runtime onto a small pool of OS threads. That is why ten thousand of them is normal and ten thousand threads is not. Channels are the typed pipe between them: unbuffered sends block until someone receives, buffered sends block when the buffer is full, and close tells every reader that no more values are coming. A select waits on several at once, and a case on a done channel is how cancellation reaches a blocked goroutine. The failure mode is the goroutine leak. A goroutine blocked on a send or receive with nobody on the other end never finishes, and nothing tells you: the process keeps running, memory grows slowly, and the goroutine count climbs. Every goroutine you start should have a way to end, which usually means a context, a closed channel, or a timeout. runtime.NumGoroutine and the pprof goroutine profile are how you see them, and the profile shows you the exact line where each one is parked.",
   "code": r"""func leak() {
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
// #	0x44b2f0	main.worker+0x90	/app/worker.go:42""",
   "lang": "go"},
  {"name": "Bounded concurrency: worker pools, errgroup, and backpressure",
   "body": "Unbounded fan-out is the default mistake: a loop with go inside it turns one request into a thousand goroutines and a thousand open connections, and the database refuses them. The fix is a limit, and Go gives you three ways to write one. A buffered channel as a semaphore is the primitive: send to acquire, receive to release. golang.org/x/sync/errgroup wraps a WaitGroup with the first error and a context that cancels the rest, and SetLimit caps how many run at once. A fixed pool of workers reading from a jobs channel is the version that also gives you a queue and backpressure, because a full channel blocks the producer instead of piling up work in memory. Whichever you pick, the three things to get right are the limit, the cancellation, and the wait: a fan-out with no WaitGroup returns before the work finishes, and a fan-out with no context keeps working after the caller has given up.",
   "code": r"""// semaphore: the smallest bound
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
// 50,000 items -> 50,000 goroutines -> 3GB RSS -> OOMKilled""",
   "lang": "go"},
  {"name": "Context: one deadline that cancels everything",
   "body": "context.Context carries a deadline, a cancellation signal and request scoped values across function calls, and it is the first parameter of almost every function that does IO. A handler creates one from the request, a timeout wraps it, and every database call, HTTP call and goroutine downstream watches ctx.Done(). When the client disconnects, the request context is cancelled, and anything still working on it stops instead of finishing work nobody will read. Three rules keep it honest. Always call the cancel function you are given, with defer, or the timer leaks until it fires. Never store a context in a struct, because it belongs to one call, not to an object's lifetime. And never pass nil: use context.TODO() while you decide, and context.Background() only at the top of a program or a test. The symptom of a missing context is a service that keeps working on requests whose client has gone, and a shutdown that hangs because a query is still running.",
   "code": r"""func (h *Handler) Get(w http.ResponseWriter, r *http.Request) {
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
func (s *Store) Order(ctx context.Context, id int64) (*Order, error)""",
   "lang": "go"},
  {"name": "Testing: table tests, httptest, and the race detector",
   "body": "Go ships its test runner, and the idioms are short. A test file ends in _test.go, a test is func TestX(t *testing.T), and a table of cases run with t.Run gives you subtests with names you can run alone with -run. httptest.NewServer gives you a real HTTP server on a random port for client code, and httptest.NewRecorder gives you a fake response writer for handler code, so no mocking library is needed for most things. The race detector is the tool that changes how you work: go test -race instruments memory access and reports a data race with both stacks, which turns a bug that appears once a week in production into a failing test. Benchmarks are functions starting with Benchmark and are run with -bench, with -benchmem to show allocations, which is how you find the string concatenation in a hot loop. Since Go 1.18, go test -fuzz mutates inputs and looks for a panic, and any input it finds becomes a permanent test case.",
   "code": r"""func TestParseTotal(t *testing.T) {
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
# Previous read at 0x00c0001 by goroutine 8: main.(*Cache).Get()""",
   "lang": "go"},
 ],
 "worked": [
  {"title": "The service that grew to 50,000 goroutines",
   "problem": "A bulk endpoint takes a list of ids, processes each one in its own goroutine, and returns when they are done. At 200 ids it is fast. At 50,000 the pod is OOMKilled, and the logs show no panic, only a restart.",
   "steps": [
    {"text": "Measure the goroutine count before changing code. It is the cheapest signal and it names the problem.",
     "code": r"""log.Printf("goroutines=%d heap=%dMB", runtime.NumGoroutine(), memStats.Alloc/1e6)
// goroutines=1204  heap=90MB      before the request
// goroutines=51204 heap=2980MB    during it""",
     "lang": "go"},
    {"text": "Take the goroutine profile and read where they are parked, not how many there are.",
     "code": r"""import _ "net/http/pprof"
go func() { log.Println(http.ListenAndServe("localhost:6060", nil)) }()
// curl -s localhost:6060/debug/pprof/goroutine?debug=2 | head -30
// 50,000 @ 0x43a1c5
// #  0x44b2f0 main.process+0x90 /app/bulk.go:61
// #  0x44b3a1 main.(*Handler).Bulk.func1+0x31 /app/bulk.go:44""",
     "lang": "go"},
    {"text": "Bound the fan-out with errgroup and a limit, and let the caller's context cancel the rest.",
     "code": r"""g, ctx := errgroup.WithContext(r.Context())
g.SetLimit(16)                       // 16 in flight, not 50,000
for _, id := range ids {
    id := id
    g.Go(func() error { return h.process(ctx, id) })
}
if err := g.Wait(); err != nil { return err }""",
     "lang": "go"},
    {"text": "Give the whole request a deadline so a slow dependency cannot hold the fan-out open.",
     "code": r"""ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
defer cancel()""",
     "lang": "go"},
    {"text": "Verify with the same numbers, and add a test that fails if the count goes unbounded.",
     "code": r"""// after: goroutines=164 at peak, heap=120MB, p99 1.9s (was OOMKilled)
// test: run 1,000 ids through the handler with a fake store that blocks,
// assert runtime.NumGoroutine() stays under 100""",
     "lang": "go"}],
   "final": "A leak measured rather than guessed, the fan-out bounded at the source, and a test that keeps the bound in place."},
  {"title": "The slice that changed after it was stored",
   "problem": "A parser reads lines, appends each parsed record to a buffer, and stores a slice of the buffer in a results slice. Every record in the output ends up identical: the last one parsed. Tests pass because the test data has one line.",
   "steps": [
    {"text": "Reproduce with three records and print the pointers, which shows the sharing immediately.",
     "code": r"""buf := make([]byte, 0, 64)
var out [][]byte
for _, line := range [][]byte{[]byte("a"), []byte("b"), []byte("c")} {
    buf = append(buf[:0], line...)
    out = append(out, buf)
}
fmt.Printf("%p %p %p\n", &out[0][0], &out[1][0], &out[2][0])  // all the same""",
     "lang": "go"},
    {"text": "Name the rule: a slice header shares its array, so reusing the buffer rewrites every slice that points at it.",
     "code": r"""// buf[:0] keeps the capacity, so append writes into the same array""",
     "lang": "go"},
    {"text": "Copy on the way out, which is the version that is obviously correct.",
     "code": r"""out = append(out, append([]byte(nil), buf...))""",
     "lang": "go"},
    {"text": "Or cap the slice so append cannot reuse it, which avoids the copy until it is needed.",
     "code": r"""out = append(out, buf[:len(buf):len(buf)])   // capacity == length: append must allocate""",
     "lang": "go"},
    {"text": "Add the test that would have caught it: three records, distinct values asserted.",
     "code": r"""if !bytes.Equal(out[0], []byte("a")) || !bytes.Equal(out[2], []byte("c")) {
    t.Fatalf("aliased buffer: %q %q %q", out[0], out[1], out[2])
}""",
     "lang": "go"}],
   "final": "A sharing bug shown with three pointers, fixed at the boundary where the data is handed out, and locked in with a test on distinct values."},
  {"title": "The handler that returned an error that was nil",
   "problem": "A handler checks if err != nil and returns 500. A validation function returns *ValidationError, nil on success. Every successful request now returns 500, and the log line says the error is <nil>.",
   "steps": [
    {"text": "Print the type and the value, not the error, and the answer is immediate.",
     "code": r"""err := validate(req)
fmt.Printf("nil=%v type=%T value=%v\n", err == nil, err, err)
// nil=false type=*main.ValidationError value=<nil>""",
     "lang": "go"},
    {"text": "Name the rule: an interface value is nil only when both the type and the value are nil.",
     "code": r"""// var e *ValidationError = nil, returned as error
// the interface holds a type pointer and a nil data pointer, so it is not nil""",
     "lang": "go"},
    {"text": "Fix the return type, so the success path returns a real nil interface.",
     "code": r"""func validate(r Request) error {     // not *ValidationError
    if r.Total <= 0 { return &ValidationError{"total must be positive"} }
    return nil
}""",
     "lang": "go"},
    {"text": "Catch the next one with a vet check and a test on the success path.",
     "code": r"""go vet ./...       # flags some of these, not all
// test: assert that a valid request returns a nil error and a 200
if err := validate(good); err != nil { t.Fatalf("valid request errored: %v", err) }""",
     "lang": "go"},
    {"text": "Verify in production terms: the 500 rate on that endpoint, which should return to zero.",
     "code": r"""// before: 100% 500s on POST /orders, log lines reading error=<nil>
// after:  0% 500s, and the same test now runs in CI""",
     "lang": "go"}],
   "final": "A nil that was not nil, explained by the two word interface, fixed in the signature rather than the call site."},
  {"title": "The cache that only raced under load",
   "problem": "An in memory cache is a map with a mutex on write but not on read. Locally it never fails. Under production load the process dies with fatal error: concurrent map read and map write, roughly twice a week, always on the busiest pod.",
   "steps": [
    {"text": "Run the tests with the race detector, which reports the race before it crashes anything.",
     "code": r"""go test -race ./...
# WARNING: DATA RACE
# Read at 0x00c0000b6018 by goroutine 12:  main.(*Cache).Get()
# Write at 0x00c0000b6018 by goroutine 9:  main.(*Cache).Set()""",
     "lang": "bash"},
    {"text": "Take the lock on the read path too, or move the whole thing to sync.Map if the access pattern fits.",
     "code": r"""type Cache struct { mu sync.RWMutex; m map[string][]byte }

func (c *Cache) Get(k string) ([]byte, bool) {
    c.mu.RLock(); defer c.mu.RUnlock()
    v, ok := c.m[k]; return v, ok
}
func (c *Cache) Set(k string, v []byte) {
    c.mu.Lock(); defer c.mu.Unlock()
    c.m[k] = v
}""",
     "lang": "go"},
    {"text": "Add -race to CI so the next one fails a build instead of a pod.",
     "code": r"""# Makefile
test: ; go test -race -count=1 ./...""",
     "lang": "bash"},
    {"text": "Watch the metric that would have shown it: process restarts on one pod, with a fatal error in the log.",
     "code": r"""// before: 2 restarts/week, "fatal error: concurrent map read and map write"
// after:  0 in 60 days, and one race caught in CI during the same period""",
     "lang": "go"}],
   "final": "A race found by the detector rather than by an outage, the read path made safe, and CI configured to keep it that way."},
 ],
 "mistakes": [
  {"title": "Ignoring the error because the happy path works",
   "wrong": r"""json.Unmarshal(body, &out)      // error dropped
db.Exec(query, id)             // and here""",
   "right": r"""if err := json.Unmarshal(body, &out); err != nil {
    return fmt.Errorf("decode response: %w", err)
}
if _, err := db.ExecContext(ctx, query, id); err != nil {
    return fmt.Errorf("exec: %w", err)
}""",
   "why": "An ignored error turns a failure into a zero value, so the program continues with empty data that looks real: an empty slice instead of a failed query, a zero id instead of a rejected insert. Nothing crashes, so nothing alerts. You find it as a feature that works until the dependency changes, then silently returns blanks. Handle every error you get, wrap it with %w and context, and configure the linter to fail the build on an unchecked error return, because discipline alone does not survive a deadline."},
  {"title": "Starting a goroutine per item with no limit",
   "wrong": r"""for _, id := range ids {
    go process(ctx, id)          // 50,000 goroutines, no wait, no bound
}""",
   "right": r"""g, ctx := errgroup.WithContext(ctx)
g.SetLimit(16)
for _, id := range ids { id := id; g.Go(func() error { return process(ctx, id) }) }
if err := g.Wait(); err != nil { return err }""",
   "why": "Goroutines are cheap, which makes it easy to start a hundred thousand of them and expensive to find out what that does: memory grows with the stack and the in flight work, every one of them opens a connection, and the pod is killed with no panic in the log. You find it as a goroutine count that climbs during a bulk request, then an OOMKill. Bound the fan-out with a semaphore or errgroup.SetLimit, wait for the work, and cancel through the caller's context."},
  {"title": "Using time.After inside a loop or a long lived function",
   "wrong": r"""for {
    select {
    case v := <-ch: handle(v)
    case <-time.After(time.Second): continue     // a new timer every pass
    }
}""",
   "right": r"""t := time.NewTimer(time.Second)
defer t.Stop()
for {
    select {
    case v := <-ch: handle(v)
    case <-t.C: t.Reset(time.Second)
    }
}""",
   "why": "time.After allocates a timer that cannot be garbage collected until it fires, so a select in a loop on a busy connection creates thousands of pending timers that hold memory until each one expires. On a quiet service it is invisible; on a busy one it is a slow leak with no goroutine count change, which sends everyone looking in the wrong place. You find it as memory that grows with request rate. Use a single timer and Reset it, and cancel it with Stop."},
  {"title": "Sharing a map or a slice across goroutines without a lock",
   "wrong": r"""var cache = map[string][]byte{}
go func() { cache[k] = v }()      // and a reader somewhere else""",
   "right": r"""var mu sync.RWMutex
var cache = map[string][]byte{}
mu.Lock(); cache[k] = v; mu.Unlock()""",
   "why": "A Go map is not safe for concurrent writes, and the runtime catches the worst cases by killing the process with fatal error: concurrent map writes, which no recover can catch. The subtler version is a slice being appended from two goroutines, which corrupts the length and loses data with no error at all. You find the fatal case as a restart with one specific log line, and the silent case as missing entries. Guard shared state with a mutex or use channels to pass ownership, and run go test -race in CI so the detector finds them first."},
  {"title": "Deferring inside a loop",
   "wrong": r"""for _, path := range paths {
    f, _ := os.Open(path)
    defer f.Close()             // all files stay open until the function returns
}""",
   "right": r"""for _, path := range paths {
    if err := readOne(path); err != nil { return err }   // defer inside a small function
}""",
   "why": "defer runs when the surrounding function returns, not when the loop iteration ends, so a loop over ten thousand files holds ten thousand open descriptors and fails with too many open files partway through. The same pattern with database rows or response bodies leaks connections until the pool is empty. You find it as an EMFILE error on a job that used to work, or a connection pool that never recovers. Put the work in a small function so the defer fires per item, or close explicitly and check the error."},
 ],
 "interview": [
  {"q": "Why does Go produce a single binary, and what does that change about deployment?",
   "a": "go build links the packages, the runtime and the garbage collector into one executable with no external dependency, so a deploy is a file copy and a restart. That removes the runtime version mismatch class of bug and makes a scratch container possible, at the cost of larger artifacts and the need to rebuild for each platform rather than shipping source."},
  {"q": "How do you add context to an error without losing it?",
   "a": "Wrap it with fmt.Errorf and the %w verb, then inspect the chain with errors.Is for sentinel values and errors.As for a typed error. Using %v formats the message and drops the chain, so a caller can no longer tell a timeout from a validation failure. Wrap on the way up, log once at the top, and map the chain to a status code at the edge."},
  {"q": "What is the nil interface trap?",
   "a": "An interface value holds a type and a value, and it is nil only when both are nil. A function that returns error but returns a typed nil pointer produces an interface with a non nil type, so err != nil is true while the message prints as nil. The fix is to declare the function to return error and return a literal nil on the success path."},
  {"q": "Two slices from the same array: how does that bite?",
   "a": "A slice is a pointer, a length and a capacity, so copying a slice copies the header and shares the array. append writes into the shared array when capacity allows, so appending to one slice can overwrite what another sees. Handing out a slice of a reused buffer is the classic version. Fix it by copying, or by capping the capacity with a full slice expression so append must allocate."},
  {"q": "How do you bound concurrency in Go?",
   "a": "Three ways, all equivalent in effect: a buffered channel used as a semaphore, errgroup with SetLimit, or a fixed pool of workers reading a jobs channel. The pool is the one that also gives backpressure, because a full channel blocks the producer. Whichever I use, I set the limit, wait for the work, and pass a context so a cancelled request stops the rest."},
  {"q": "What does a goroutine leak look like in production?",
   "a": "Memory and goroutine count climb while throughput stays flat, and a profile shows thousands of goroutines parked on a channel send or receive at the same line. It is almost always a goroutine blocked on a channel nobody reads, or one waiting for a context that is never cancelled. The fixes are a buffered channel, a select on ctx.Done, and a rule that every goroutine has an exit path."},
  {"q": "What does context actually carry, and where does it belong?",
   "a": "A deadline, a cancellation signal and request scoped values. It is the first parameter of a function, never a struct field, and every cancel function is deferred. It propagates down through database and HTTP calls so a client disconnect or a timeout stops work everywhere, which is the difference between a slow request and a request that keeps burning resources after the user left."},
  {"q": "How do you test an HTTP handler in Go?",
   "a": "httptest.NewRequest plus httptest.NewRecorder calls the handler directly and gives you the status and body to assert, with no server and no mocking library. For client code, httptest.NewServer gives a real server on a random port. For the database, either a real one in a container or an interface with a fake implementation, and the test asserts behaviour rather than calls."},
  {"q": "What does the race detector do, and what does it not do?",
   "a": "It instruments memory accesses at run time and reports two goroutines touching the same location without synchronisation, with both stacks. It only finds races on code paths the tests actually execute, so a clean run is not proof. That is why it belongs in CI with a workload that exercises concurrency, and why a fatal concurrent map write in production is still possible after a clean -race run."},
  {"q": "Design a service that fetches 100,000 records from an API and writes them to a database.",
   "a": "A bounded pipeline: a producer that pages the API with a context deadline, a fixed number of workers reading from a jobs channel so a slow database creates backpressure rather than memory growth, and batched writes inside a transaction per batch. Errors go through errgroup so the first permanent failure cancels the rest, retries are bounded and only for retryable codes, and progress is a counter that a health endpoint can report. The whole thing runs as a CLI job or a worker with a checkpoint, so a restart resumes rather than starting over."},
 ],
 "practice": [
  {"task": "Write an endpoint that fans out to ten upstream calls, and prove with the goroutine profile that it never exceeds a fixed number in flight.",
   "good": "errgroup with SetLimit, a context deadline that cancels the rest, and a profile showing the bound holding under load. A good answer also shows what the p99 was before the bound and what it is after."},
  {"task": "Take a slice-building function and demonstrate the aliasing bug, then fix it two ways: copy, and a full slice expression.",
   "good": "A test that fails on the buggy version, both fixes passing, and an explanation of when the copy is worth the allocation. A good answer mentions that the bug is invisible in a test with one element."},
  {"task": "Add -race to a project's test target and fix every race it reports, including one in a cache.",
   "good": "The detector output before, a mutex or sync.Map after, and a CI target that runs with -race on every push. A good answer says what the detector cannot see, and names a race it would miss."},
 ],
 "next": [
  ("The Go programming language specification", "https://go.dev/ref/spec"),
  ("Effective Go", "https://go.dev/doc/effective_go"),
  ("Go blog, errors are values", "https://go.dev/blog/errors-are-values"),
  ("golang.org/x/sync, errgroup and semaphore", "https://pkg.go.dev/golang.org/x/sync"),
 ],
}

COMPANY = [
 {
  "title": "A payments API in Go on Kubernetes",
  "context": "A fintech runs its payment authorisation API in Go: three deployments behind a load balancer, a Postgres primary, Redis for idempotency keys, and a gateway client that times out more often than anyone would like. Each pod is a single static binary in a distroless image, 40MB, with a pprof endpoint bound to localhost only. The code is small and the failure modes are the runtime's.",
  "flow": [
   {"step": "Build: one static binary, reproducible, with the version baked in",
    "code": r"""CGO_ENABLED=0 GOOS=linux go build -trimpath \
  -ldflags "-s -w -X main.version=$(git rev-parse --short HEAD)" \
  -o bin/api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY bin/api /api
ENTRYPOINT ["/api"]"""},
   {"step": "Serve: a server with timeouts, because the defaults are infinite",
    "code": r"""srv := &http.Server{
    Addr: ":8080", Handler: mux,
    ReadHeaderTimeout: 5 * time.Second,
    ReadTimeout:       10 * time.Second,
    WriteTimeout:      15 * time.Second,
    IdleTimeout:       60 * time.Second,
}"""},
   {"step": "Bound every fan-out and give every request a deadline",
    "code": r"""ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
defer cancel()
g, ctx := errgroup.WithContext(ctx)
g.SetLimit(8)          // gateway calls in flight per request"""},
   {"step": "Shut down on a signal: stop accepting, drain, close the pool",
    "code": r"""ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
defer stop()
<-ctx.Done()
shutCtx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
defer cancel()
srv.Shutdown(shutCtx)
db.Close()"""},
   {"step": "Observe: pprof on localhost, expvar or Prometheus metrics, one structured log line per request",
    "code": r"""go func() { log.Println(http.ListenAndServe("127.0.0.1:6060", nil)) }()  // pprof
// curl -s localhost:6060/debug/pprof/goroutine?debug=1
// curl -s localhost:6060/debug/pprof/heap?debug=1"""},
  ],
  "failures": [
   {"what": "One pod is OOMKilled every few days under normal traffic, with no panic in the log",
    "why": "A background goroutine was started per webhook delivery attempt and blocked on an unbuffered channel when the consumer fell behind. Nothing failed, nothing logged, and the goroutines accumulated until memory crossed the limit.",
    "fix": "A buffered channel with a bounded worker pool, a select on ctx.Done in every goroutine, and an alert on runtime.NumGoroutine against a baseline rather than on memory alone."},
   {"what": "Requests hang for 30 seconds during a gateway slowdown and the whole pod stops answering",
    "why": "The gateway client had no timeout on its http.Client, so each request waited forever on a socket, and with no deadline the goroutines piled up holding connections until the pod hit its connection limit.",
    "fix": "A client with an explicit Timeout, a context deadline per request, and a bounded errgroup so one slow dependency cannot consume every goroutine in the process."},
   {"what": "A deploy drops about 200 requests and the error budget notices",
    "why": "The pod received SIGTERM and the process exited immediately, so in flight requests were cut and the load balancer had not yet stopped routing to it.",
    "fix": "signal.NotifyContext plus srv.Shutdown with a drain timeout, a preStop sleep in the pod spec so the endpoint is removed first, and a load test during a deploy to prove zero 5xx."},
  ],
  "question": "A pod restarts every few days with no panic and no error log, and memory climbs in between. Walk me through what you look at in the first ten minutes, and what you would add so the next one is obvious before it kills the pod.",
 },
 {
  "title": "A log shipping agent on every node",
  "context": "A platform team runs a Go agent as a DaemonSet on 300 nodes. It tails container log files, batches lines, and posts them to a collector. It must never lose a line it has read, never grow without bound when the collector is down, and never block the node's disk. This is a queue with backpressure wearing a different hat.",
  "flow": [
   {"step": "Tail: follow the files, and handle rotation without losing the tail",
    "code": r"""t := tail.TailFile(path, tail.Config{Follow: true, ReOpen: true, MustExist: true})
for line := range t.Lines { batch.Add(line.Text) }"""},
   {"step": "Batch: flush on size or time, whichever comes first",
    "code": r"""const maxBatch = 500
ticker := time.NewTicker(2 * time.Second)
select {
case <-ticker.C:  flush(ctx)
case b := <-full:  flush(ctx)
}"""},
   {"step": "Bound the buffer: block the reader when the collector is down, do not grow",
    "code": r"""lines := make(chan string, 10000)   // bounded: the tailer blocks, the disk holds the rest
// the file is the buffer, and its rotation is the retention policy"""},
   {"step": "Retry with backoff, and give up into a dead letter file rather than into memory",
    "code": r"""for attempt := 0; attempt < 5; attempt++ {
    if err := post(ctx, batch); err == nil { return nil }
    time.Sleep(time.Duration(1<<attempt) * time.Second)
}
return writeDeadLetter(batch)"""},
   {"step": "Shut down cleanly: flush what is buffered before exiting",
    "code": r"""<-ctx.Done()
flush(context.WithTimeout(context.Background(), 10*time.Second))"""},
  ],
  "failures": [
   {"what": "During a collector outage, every agent on every node grows until the node's kubelet evicts it",
    "why": "The in memory buffer was an unbounded slice, so the agent kept reading files and appending while the collector was unreachable. Memory grew with the backlog instead of the backlog staying on disk.",
    "fix": "A bounded channel between the reader and the sender, so a full buffer blocks the reader and the log file becomes the buffer, plus a metric on queue depth and a dead letter file for what cannot be delivered."},
   {"what": "A restart loses the last few hundred lines of every file",
    "why": "The tailer tracked its position in memory only, and the shutdown path exited without flushing the current batch, so a rolling restart dropped whatever was buffered.",
    "fix": "Persist the read offset per file, flush on SIGTERM with a timeout, and make the collector deduplicate on a batch id so a re-sent batch is harmless."},
   {"what": "The agent pegs a core on nodes with a chatty pod and the collector throttles everyone",
    "why": "One pod's log volume fed the shared batch queue without any per source limit, so a single noisy container starved the rest and the collector applied a global rate limit that hit every node.",
    "fix": "Per source rate limits with a small drop counter that is itself logged, separate queues for high and low volume sources, and a collector limit that is per agent rather than global."},
  ],
  "question": "The collector is down for 20 minutes. What should happen to the logs on 300 nodes, what should happen to memory, and how would you prove afterwards that nothing was lost?",
 },
]

PROJECTS = [
 {"title": "A URL shortener with graceful shutdown",
  "brief": "A small HTTP API that creates and resolves short links, backed by Postgres, with a readiness check, request timeouts, structured logs, and a shutdown path that drops zero requests during a deploy.",
  "time": "A weekend",
  "stack": "Go 1.22 or later, net/http, Postgres with database/sql, Docker",
  "steps": [
   {"text": "Layout the module the way the tooling expects, with the binary in cmd and the logic in internal.",
    "code": r"""go mod init example.com/shortener
# cmd/api/main.go, internal/link/store.go, internal/link/handler.go"""},
   {"text": "Set server timeouts explicitly, because the zero value means never.",
    "code": r"""srv := &http.Server{Addr: ":8080", Handler: mux,
    ReadHeaderTimeout: 5 * time.Second, WriteTimeout: 10 * time.Second, IdleTimeout: 60 * time.Second}"""},
   {"text": "Give every request a context with a deadline, and pass it to the query.",
    "code": r"""ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
defer cancel()
link, err := store.Get(ctx, code)"""},
   {"text": "Handle SIGTERM: stop accepting, drain with a timeout, then close the database.",
    "code": r"""<-ctx.Done()
shutCtx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
defer cancel()
_ = srv.Shutdown(shutCtx)
_ = db.Close()"""},
   {"text": "Test the handler with httptest and the store with a real database in a container.",
    "code": r"""go test -race ./...
# 200 on a known code, 404 on an unknown one, 500 on a cancelled context"""}],
  "done": ["A deploy under load produces zero 5xx and zero dropped connections.",
           "Every request has a deadline and a log line with its status and duration.",
           "/readyz fails when the database is unreachable, and /livez does not.",
           "go test -race passes, including a test that cancels the request mid query."],
  "learn": "That a Go service is mostly four decisions: timeouts on the server, a context on every call, a shutdown that drains, and tests that run under the race detector. The language gets out of the way, so those decisions are the whole job."},
 {"title": "A bounded crawler with errgroup and context",
  "brief": "Fetch 5,000 URLs with at most 16 in flight, a global deadline, per host politeness, and a report of what failed and why. It must not open 5,000 sockets, and it must stop within a second of being cancelled.",
  "time": "A weekend",
  "stack": "Go, net/http, golang.org/x/sync/errgroup and semaphore",
  "steps": [
   {"text": "Start with a client that has a timeout and a transport with sane limits.",
    "code": r"""client := &http.Client{Timeout: 10 * time.Second,
    Transport: &http.Transport{MaxIdleConnsPerHost: 4, MaxConnsPerHost: 8}}"""},
   {"text": "Bound the whole crawl with errgroup, and the per host rate with a semaphore map.",
    "code": r"""g, ctx := errgroup.WithContext(ctx)
g.SetLimit(16)
hostSem := map[string]chan struct{}{}   // one buffered channel per host, size 2
for _, u := range urls { u := u; g.Go(func() error { return fetch(ctx, client, u, hostSem) }) }"""},
   {"text": "Cancel on the first permanent failure, and collect the retryable ones instead of failing the run.",
    "code": r"""if resp.StatusCode >= 500 { return fmt.Errorf("retryable %s: %w", u, errRetry) }
// classify in the caller, so one dead link does not cancel 4,999 good fetches"""},
   {"text": "Prove the bound with a counter and the goroutine count, and prove the cancellation with a context you cancel after 100ms.",
    "code": r"""// in flight counter never exceeds 16
// cancel at 100ms: run returns context.Canceled within 1s"""},
   {"text": "Report what happened: counts by status, the slowest hosts, and the errors grouped by kind.",
    "code": r"""fmt.Printf("ok=%d retryable=%d permanent=%d slowest=%s\n", ok, retry, perm, slowestHost)"""}],
  "done": ["At most 16 requests in flight at any moment, measured rather than assumed.",
           "Cancelling the context stops the run within a second.",
           "A single 404 does not fail the run; a cancelled context does.",
           "The report names the slowest host and the count of each error kind."],
  "learn": "That bounded concurrency is three things at once: a limit, a cancellation path, and a way to wait. Leave out any one and the program either explodes or returns before the work is done."},
 {"title": "A log shipper that never drops and never grows",
  "brief": "Tail a directory of log files, batch lines, POST them to an endpoint that fails half the time, and prove that memory stays flat, the offset survives a restart, and nothing is lost when the endpoint is down for five minutes.",
  "time": "Two weekends",
  "stack": "Go, a file tailer, an httptest server that fails on purpose",
  "steps": [
   {"text": "Bound the queue between reader and sender, and let a full queue block the reader.",
    "code": r"""lines := make(chan string, 10000)   // the file is the real buffer"""},
   {"text": "Batch on size or time, and give each batch an id the receiver can deduplicate on.",
    "code": r"""type Batch struct { ID string; Lines []string }
// ID = hash of first line + count, stable across retries"""},
   {"text": "Retry with exponential backoff, then write to a dead letter file rather than dropping.",
    "code": r"""for i := 0; i < 5; i++ { if err := post(ctx, b); err == nil { return nil }; time.Sleep(time.Duration(1<<i) * time.Second) }
return appendToFile("dead-letter.log", b)"""},
   {"text": "Persist the read offset per file, and flush on SIGTERM.",
    "code": r"""offsets[path] = n   // written after each successful batch
defer flush(context.WithTimeout(context.Background(), 10*time.Second))"""},
   {"text": "Test the failures: kill the receiver for five minutes, restart the shipper, count lines at the end.",
    "code": r"""# lines written: 100,000 | lines received: 100,000 | duplicates: 0 | RSS: 40MB flat"""}],
  "done": ["The receiver down for five minutes loses zero lines and the shipper's memory stays flat.",
           "A restart resumes from the stored offset, not from the start of the file.",
           "The receiver can deduplicate a resent batch by id.",
           "Shutdown flushes the current batch before exiting."],
  "learn": "That a queue with backpressure and a durable offset is the difference between an agent that survives an outage and one that takes the node down with it."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "debugging", "system design",
 "debugging", "fundamentals", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "One binary, one module: how Go builds": {
  "svg": chain([
   {"t": "go.mod and packages", "s": "declare the module and what it imports", "f": "fails here: go cannot find main module when you build outside the module root"},
   {"t": "Compiler", "s": "type checks every package, refuses unused imports and variables", "f": "fails here: declared and not used, or imported and not used, and the build stops"},
   {"t": "Linker", "s": "pulls in the runtime and the collector, writes one executable", "f": "fails here: cgo pulled in a dynamic library and the binary is no longer static"},
   {"t": "The binary", "s": "one file with no external dependencies", "f": "fails here: built for the wrong GOARCH and the container exits with exec format error"},
   {"t": "Container", "s": "a copy into a distroless or scratch image", "f": "fails here: no shell and no CA certificates, so TLS calls fail with x509 unknown authority"},
   {"t": "Process", "s": "starts in milliseconds and serves", "f": "fails here: no readiness check, so traffic arrives before the database pool is warm"},
  ]),
  "caption": "Six steps from a module to a running process, and what each one fails with.",
  "steps": steps(
   ("go.mod and packages", "name the module and record the exact dependency versions", "a build list resolved from go.mod and go.sum", "building outside the module root gives cannot find main module, and a missing go.sum entry stops the build rather than downloading silently"),
   ("Compiler", "type checks each package independently and refuses unused imports and local variables", "object files and type information per package", "an unused variable is a build failure in Go, which feels harsh for a week and then removes a whole class of dead code"),
   ("Linker", "combines packages with the runtime and the garbage collector into one executable", "a single binary with an entry point", "enabling cgo makes the binary depend on libc, so a scratch image no longer runs it and the fix is CGO_ENABLED=0"),
   ("The binary", "is the whole program, with no interpreter to install", "a file you copy", "cross compiling without setting GOARCH correctly produces a binary the container refuses to exec, and the log line says exec format error"),
   ("Container", "carries the binary and nothing else", "an image measured in tens of megabytes", "a distroless image has no CA bundle by default, so every HTTPS call fails with x509 certificate signed by unknown authority"),
   ("Process", "starts in milliseconds, opens its listeners and pools, and serves", "responses", "without a readiness probe the load balancer sends traffic before the pool is connected, and the first requests fail on a cold connection"),
  ),
 },
 "Goroutines, channels, and the leak you cannot see": {
  "svg": chain([
   {"t": "go f()", "s": "allocates a small stack and hands the goroutine to the scheduler", "f": "fails here: the function captures a loop variable and every goroutine sees the last value"},
   {"t": "Scheduler", "s": "runs goroutines on a small pool of OS threads, preempting at safe points", "f": "fails here: a tight loop with no function call used to starve others, fixed by async preemption but still a latency risk"},
   {"t": "Channel send or receive", "s": "blocks until a peer is ready, or until the buffer has room", "f": "fails here: nobody ever receives, so the goroutine parks forever and leaks"},
   {"t": "select on ctx.Done", "s": "gives the goroutine an exit when the caller gives up", "f": "fails here: no done case, so cancellation never reaches the blocked goroutine"},
   {"t": "Return and release", "s": "the stack is freed and the count goes down", "f": "fails here: a defer that closes over a large buffer keeps it alive until the function returns"},
   {"t": "The process", "s": "keeps running with a count that only goes up", "f": "fails here: memory crosses the container limit and the pod is OOMKilled with no panic in the log"},
  ]),
  "caption": "A goroutine's life, and the six places it stops living.",
  "steps": steps(
   ("go f()", "starts a goroutine with its own small stack and a closure over the variables it uses", "a runnable goroutine in the scheduler's queue", "capturing a loop variable by reference gives every goroutine the final value, which is why the loop body now shadows it with id := id"),
   ("Scheduler", "multiplexes goroutines onto a bounded number of OS threads and preempts at safe points", "running goroutines, and parked ones waiting for IO", "a goroutine in a long computation without function calls delays everything else on that thread, which shows up as latency in unrelated handlers"),
   ("Channel operation", "blocks the goroutine until a peer is ready or the buffer has space", "a value, or a parked goroutine", "a send on an unbuffered channel with no reader parks forever: the goroutine is alive, costs memory, and never runs again"),
   ("select on ctx.Done", "adds an exit path so cancellation actually ends the goroutine", "a return, and a released stack", "without it, a request that the client abandoned leaves work running and goroutines accumulating, one per abandoned request"),
   ("Return", "frees the stack and decrements the count", "memory back to the runtime", "a defer holding a reference to a large slice keeps the whole allocation alive until the function returns, which is a leak that looks like a cache"),
   ("The process", "continues with a goroutine count that only rises", "nothing: no error, no log", "the only signal is the count and the heap, which is why runtime.NumGoroutine belongs in your metrics next to latency"),
  ),
 },
}}

VIDEOS = {
 "One binary, one module: how Go builds": {
  "id": "yyUHQIec83I", "title": "Golang Tutorial for Beginners | Full Go Course",
  "channel": "TechWorld with Nana", "length": "3:24:59", "views": "2.5M",
  "why": "Three and a half hours from installation to a working program, and it is the most watched Go course on YouTube at 2.5M views. Long, and the sections on packages and modules are the clearest free walkthrough of how a Go project is laid out.",
 },
 "Errors are values, and wrapping is how you add context": {
  "id": "CxcxRgwWtAk", "title": "Handling errors LIKE a 10x ENGINEER in Golang - Golang Service Pattern",
  "channel": "samvcodes", "length": "7:43", "views": "62K",
  "why": "Eight minutes on wrapping, sentinel errors and mapping them to responses at the edge, in the shape a service actually uses. The higher viewed alternatives debate style; this one writes the code.",
 },
 "Interfaces are satisfied implicitly, including the nil that is not nil": {
  "id": "SX1gT5A9H-U", "title": "Golang: The Last Interface Explanation You'll Ever Need",
  "channel": "Flo Woelki", "length": "17:58", "views": "116K",
  "why": "Eighteen minutes that go from a method set to the nil interface trap with the two word value drawn out, which is the part every other video skips. 116K views and still the best explanation of why err != nil when the error prints as nil.",
 },
 "Slices and maps: the aliasing that bites": {
  "id": "zHBcLf7QY4s", "title": "Understand how to append slices in Golang",
  "channel": "Ardan Labs", "length": "3:58", "views": "2.4K",
  "why": "Four minutes from the people who wrote the training material most Go teams use, showing the header and the shared array rather than describing them. Only 2.4K views, and it is the clearest demonstration of the aliasing bug on the platform.",
 },
 "Goroutines, channels, and the leak you cannot see": {
  "id": "B9uR2gLM80E", "title": "Go Concurrency Explained: Go Routines and Channels",
  "channel": "Melkey", "length": "7:50", "views": "191K",
  "why": "Eight minutes building goroutines and channels from a sequential program, so you see what the concurrency actually buys. 191K views, and it ends on the blocked goroutine that leaks.",
 },
 "Bounded concurrency: worker pools, errgroup, and backpressure": {
  "id": "qyM8Pi1KiiM", "title": "Master Go Programming With These Concurrency Patterns (in 40 minutes)",
  "channel": "Kantan Coding", "length": "46:15", "views": "346K",
  "why": "Forty minutes of patterns with the code running: worker pools, fan-out with a limit, and pipelines with backpressure. The most watched patterns video at 346K, and the pool section is exactly the fix for an unbounded fan-out.",
 },
 "Context: one deadline that cancels everything": {
  "id": "uiUCIz-3CWM", "title": "This is the BEST Golang Context Package Tutorial",
  "channel": "Melkey", "length": "12:18", "views": "61K",
  "why": "Twelve minutes on WithTimeout, Done and the defer cancel that people forget, with a server that shuts down properly. 61K views, and it is the only one here that shows cancellation reaching a database call.",
 },
 "Testing: table tests, httptest, and the race detector": {
  "id": "ISSa30nDgIw", "title": "Testing in Go Is Easier Than You Think | Golang for Devs",
  "channel": "Chris Elder", "length": "16:41", "views": "2.4K",
  "why": "Sixteen minutes covering table tests, subtests and httptest without a mocking framework, which is the whole testing story in Go. A small channel at 2.4K views, and the -race section alone is worth the watch.",
 },
}
