# -*- coding: utf-8 -*-
"""Deep page: Java."""

from diagrams import chain, steps

PAGE = {
 "title": "Java",
 "standfirst": "Java is the language banks, ticketing systems and logistics companies still run on. The language is deliberately boring. What bites you in production is the JVM underneath it: heap, GC, thread pools, classpath. This page teaches the language and the runtime together.",
 "what": {
  "plain": "Java is a statically typed, object oriented language that compiles to bytecode and runs on a virtual machine. The JVM manages memory for you, compiles hot code to native instructions while the process runs, and gives you real threads. The language is small enough to learn in a month. The standard library is not: collections, streams, concurrency, JDBC, HTTP, logging, all in the box. Production Java is mostly decisions about that library and about the flags the process starts with.",
  "picture": "An order API runs three pods, 200ms p99, 900 requests a second. Two weeks after a release the pods start being OOMKilled every 40 minutes and the restart hides the problem. A heap dump taken with -XX:+HeapDumpOnOutOfMemoryError shows 1.8 million Order objects retained by a static HashMap keyed by customer id that nothing ever removes. The fix is a bounded cache, and the container was only 1.5Gi the whole time.",
  "aside": "Java forgives sloppy code at compile time and charges for it at 3am. The code that compiles is not the code that survives a month of traffic, and the gap between the two is heap, threads, pools and versions.",
 },
 "why": {
  "problem": "The backend you inherit at your first job is probably Java: a Spring service, a payments integration, an internal tool that has been running since 2016. You cannot read the pull requests, the stack traces or the runbook without the language, and you cannot fix an incident without the runtime.",
  "before": "Java arrived in 1995 with one promise: write once, run anywhere. The JVM gave that promise teeth, and the garbage collector freed a generation from manual memory management. Twenty five years of libraries, a stable standard library and a huge hiring pool made it the default for systems where a rewrite is expensive.",
  "aside": "The trade is unchanged. You get portability, a managed heap and a deep library, and you take on the JVM's flags, its warmup, and the fact that a slow query and a full old generation look identical from the outside.",
 },
 "concepts": [
  {"name": "Compiled once, run anywhere: the JVM",
   "body": "javac reads a .java file and writes bytecode, one .class per type. That bytecode is not machine code: the JVM loads it, verifies it, interprets it, and after a method is called enough times the JIT compiles it to native code for this CPU. Three names get mixed up. The JDK is the compiler plus the runtime plus tools. The JRE is the runtime alone. The JVM is the process that runs the bytecode. You install the JDK, you ship a jar, and the jar runs on any machine with a compatible JVM. Class loading happens on first use, not at startup, which is why a missing class shows up as a ClassNotFoundException on the first request that touches it rather than when the process boots. The classpath is an ordered list, and the first class found wins, so two versions of one library is a silent problem until a method goes missing. Bytecode carries a version number, and a jar compiled for Java 21 refuses to load on a Java 17 JVM with UnsupportedClassVersionError before any of your code runs.",
   "code": r"""# compile and run without a build tool
javac -d out src/com/example/Main.java
java -cp out com.example.Main

# a jar you can hand to someone
jar --create --file app.jar --main-class com.example.Main -C out .
java -jar app.jar

# what you are actually running
java -version
# openjdk version "21.0.4" 2024-07-16 LTS

# heap the JVM picked for this machine, before you set any flag
java -XshowSettings:vm -version
# Max. Heap Size (Estimated): 1.95G

# the error when the jar is newer than the JVM
# java.lang.UnsupportedClassVersionError: Main has been compiled by a more
# recent version of the Java Runtime (class file version 65.0), this version
# of the Java Runtime only recognizes class file versions up to 61.0""",
   "lang": "bash"},
  {"name": "Primitives, wrappers, and equality",
   "body": "Java has eight primitives: byte, short, int, long, float, double, char, boolean. They live on the stack or inside an object and they cost what they say. Wrapper classes (Integer, Long, Boolean) are objects, and Java converts between them automatically, which is convenient and occasionally a trap. The famous one: Integer values from -128 to 127 are cached, so two Integer variables holding 127 are the same object and == returns true, while two holding 128 are different objects and == returns false. == compares references for objects and values for primitives. equals compares content, but only if the class defines it, and Integer does. A null wrapper unboxed into an int throws NullPointerException at the moment of unboxing, which is often inside a comparison you did not think was dangerous. Money is never a double: 0.1 + 0.2 is 0.30000000000000004, and a ledger that drifts by a paisa per row stops reconciling at a million rows. Use BigDecimal with a String constructor, or long cents.",
   "code": r"""Integer a = 127, b = 127;
System.out.println(a == b);        // true, both are the cached object
Integer c = 128, d = 128;
System.out.println(c == d);        // false, two objects, two references
System.out.println(c.equals(d));   // true, same value

Integer total = null;
if (total > 0) { }                 // NullPointerException: unboxing null

System.out.println(0.1 + 0.2);     // 0.30000000000000004
BigDecimal price = new BigDecimal("0.10");
BigDecimal sum = price.add(new BigDecimal("0.20"));
System.out.println(sum);           // 0.30, exact

// enums are objects too: == is correct and equals is redundant
if (status == Status.PAID) { }""",
   "lang": "java"},
  {"name": "Classes, records, and the equals/hashCode contract",
   "body": "A class has fields, constructors and methods, and the fields you mark final cannot be reassigned after construction, which is most of what immutability needs. A record is a shorter way to write a data carrier: record Money(BigDecimal amount, String currency) gives you a constructor, accessors, equals, hashCode and toString, and the compact constructor lets you validate before the fields are set. The contract that matters is between equals and hashCode. Equal objects must have equal hash codes, hashCode must stay stable while the object is in a hash based collection, and equals must be reflexive, symmetric, transitive and consistent. Break it and HashMap does something worse than throw: it silently stops finding your keys, because a lookup hashes to a bucket and compares with equals, and if either half disagrees the entry is in the table but invisible. Records get both correct for free. Hand written classes need both, generated by the IDE, and both must use the same fields. Entities with a database generated id need a decision: id based equality before the id exists is a trap, so compare business keys instead.",
   "code": r"""public record Money(BigDecimal amount, String currency) {
    public Money {                       // compact constructor: validate first
        if (amount.signum() < 0) throw new IllegalArgumentException("negative");
        if (currency.length() != 3) throw new IllegalArgumentException("ISO 4217");
    }
}

// the hand written version, both methods on the same fields
@Override public boolean equals(Object o) {
    if (this == o) return true;
    if (!(o instanceof Customer c)) return false;   // pattern matching, Java 16+
    return Objects.equals(email, c.email);
}
@Override public int hashCode() { return Objects.hash(email); }

// the silent failure: a mutable field in the hash
Map<Customer, Integer> spend = new HashMap<>();
Customer c = new Customer("a@b.com");
spend.put(c, 100);
c.setEmail("new@b.com");       // hashCode changed after insert
spend.get(c);                  // null: the bucket it hashes to is empty now""",
   "lang": "java"},
  {"name": "Collections, and the ones that are thread safe",
   "body": "ArrayList is an array that grows: get is constant time, appending is amortised constant, and memory is one contiguous block, which the CPU likes. LinkedList is almost never the right answer, because a linked list node is a separate allocation that the cache cannot prefetch, and get(i) walks the list. ArrayDeque is the right structure for a stack or a queue. HashMap is an array of buckets: a key hashes to a bucket, and entries in one bucket are a linked list that becomes a red black tree past eight entries. It resizes when the load factor passes 0.75, doubling the array and rehashing everything, which is a latency spike you can avoid by sizing it up front. HashSet is a HashMap with a dummy value. TreeMap keeps keys sorted and costs O(log n). The failures are predictable. Removing from a collection inside a for-each throws ConcurrentModificationException, because the iterator checks a modification count, and the fix is removeIf or iterator.remove. HashMap is not thread safe: concurrent writes lose entries, and two threads resizing at once used to spin forever. ConcurrentHashMap is the shared map you want, and its computeIfAbsent is atomic, unlike the check then put pattern that races.",
   "code": r"""List<String> ids = new ArrayList<>(10_000);   // size it if you know it
Map<String, Integer> counts = new HashMap<>(1 << 12);

// the ConcurrentModificationException everyone meets
for (String s : list) {
    if (s.isBlank()) list.remove(s);   // java.util.ConcurrentModificationException
}
list.removeIf(String::isBlank);        // the fix

// counting without a race
counts.merge(key, 1, Integer::sum);
cache.computeIfAbsent(id, this::load);  // atomic on ConcurrentHashMap

// the check-then-act race that looks fine and is not
if (!map.containsKey(k)) map.put(k, v);   // two threads both get here

// and the exception that names the problem
// Exception in thread "main" java.util.ConcurrentModificationException
//   at java.base/java.util.ArrayList$Itr.checkForComodification""",
   "lang": "java"},
  {"name": "Generics and type erasure",
   "body": "Generics move a ClassCastException from runtime to compile time. List<String> is a promise the compiler enforces at every add and every get, and after compiling, the type argument is gone: the JVM sees List, holding Object. That is erasure, and it explains every generics error message you will meet. You cannot do instanceof List<String>, you cannot create new T[], you cannot overload on List<String> and List<Integer> because both erase to the same signature, and you cannot put primitives in a type parameter, which is why List<Integer> boxes every int. Bounds let you call methods: <T extends Comparable<T>> means T has compareTo. Wildcards express what a method needs from a type you do not name: List<? extends Number> reads numbers, List<? super Integer> accepts integers, and the rule of thumb is producer extends, consumer super. A raw type turns off checking and earns a heap pollution warning, and the ClassCastException then appears at the point of retrieval, far from the insert that caused it.",
   "code": r"""static <T extends Comparable<T>> T max(List<T> xs) {
    T best = xs.get(0);
    for (T x : xs) if (x.compareTo(best) > 0) best = x;
    return best;
}

// PECS: a producer you read from, a consumer you write into
static double sum(List<? extends Number> nums) {
    double s = 0; for (Number n : nums) s += n.doubleValue(); return s;
}
static void fill(List<? super Integer> out, int n) {
    for (int i = 0; i < n; i++) out.add(i);
}

// erasure, demonstrated: the cast succeeds, the assignment fails later
List<Integer> ints = new ArrayList<>(List.of(1, 2, 3));
List<String> lie = (List<String>) (List<?>) ints;   // unchecked, compiles
String s = lie.get(0);   // java.lang.ClassCastException: Integer cannot be cast

// and the error that names erasure
// error: non-static type variable T cannot be referenced from a static context""",
   "lang": "java"},
  {"name": "Exceptions and try-with-resources",
   "body": "Throwable splits into Error, which you do not catch, and Exception. RuntimeException and its subclasses are unchecked: the compiler does not force you to handle them, and most application errors belong here. Checked exceptions force a decision at every call site, which is good for recoverable conditions like a missing file and bad when it pushes throws clauses through twenty layers. The rules that keep exception handling honest are short. Never write an empty catch block, because a swallowed error becomes a silent wrong answer later. Log at the boundary where you handle it, once, and pass the exception object, not only getMessage(), or the stack trace is gone. Wrap library exceptions in your own type when they cross a layer, with the original as the cause. Resources close with try-with-resources, in reverse order of opening, and if both the body and close throw, the close exception is attached to the primary as a suppressed exception rather than replacing it. finally runs even when the block returns, so a return inside finally discards the real return value. A leaked JDBC connection or file handle is the most expensive version of this mistake: it looks fine until the pool is empty and every request blocks.",
   "code": r"""// try-with-resources: closed in reverse order, failures suppressed not lost
try (Connection c = ds.getConnection();
     PreparedStatement ps = c.prepareStatement(SQL)) {
    ps.setLong(1, orderId);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) { /* ... */ }
    }
} catch (SQLException e) {
    throw new OrderLookupException(orderId, e);   // keep the cause
}

// the wrong shape: swallowed, and the log loses the stack
try { charge(); } catch (Exception e) { log.warn("failed: " + e.getMessage()); }

// suppressed exceptions, visible when you print the whole chain
// java.sql.SQLException: connection closed
//   Suppressed: java.io.IOException: stream closed

// and the checked exception that leaks through a lambda
// error: unreported exception java.io.IOException; must be caught or declared""",
   "lang": "java"},
  {"name": "Threads, pools, and virtual threads",
   "body": "A platform thread is a thin wrapper over an operating system thread, with a stack of about a megabyte, so a few hundred is a lot and ten thousand is impossible. Executors give you pools, and the default factory methods hide the two settings that matter. Executors.newFixedThreadPool(200) puts an unbounded LinkedBlockingQueue in front of 200 threads, so under overload the queue grows until the heap does not. A ThreadPoolExecutor with an explicit queue size and a rejection policy tells you the truth instead: with CallerRunsPolicy the submitting thread does the work and the slowdown propagates upstream. Visibility is the other half: without volatile or synchronized, a write in one thread may never be seen by another, and synchronized gives you both mutual exclusion and a happens-before edge. Deadlock needs two locks taken in different orders, and a thread pool deadlocks the same way when a task submits to its own pool and waits, because every thread can end up waiting for a thread that does not exist. Virtual threads, final in Java 21, are scheduled by the JVM and park cheaply on blocking IO, so a million of them is fine, but they still pin a carrier thread inside a synchronized block on older releases, and pooling them defeats the point.",
   "code": r"""// the pool that tells you when it is full
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    32, 32, 0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),            // bounded, not unbounded
    new ThreadPoolExecutor.CallerRunsPolicy()); // backpressure, not OOM

// virtual threads: one per task, no pool
try (var exec = Executors.newVirtualThreadPerTaskExecutor()) {
    for (var id : ids) exec.submit(() -> fetch(id));
}

// deadlock: two threads, two locks, opposite order
// "pool-1-thread-2" waiting to lock monitor 0x00007f (object 0x1a), which is
//   held by "pool-1-thread-1"
// "pool-1-thread-1" waiting to lock monitor 0x00007f (object 0x2b), which is
//   held by "pool-1-thread-2"
// found with: jstack <pid> | grep -A 20 "Found one Java-level deadlock"

// visibility: without volatile this loop may never exit
volatile boolean running = true;
while (running) { work(); }""",
   "lang": "java"},
  {"name": "The heap, the GC, and the OOM that looks like a leak",
   "body": "Objects are allocated on the heap, which is split by age. New objects go to Eden. When Eden fills, a young collection copies the live ones into a survivor space and clears Eden, which is fast because most objects are already garbage. Objects that survive several collections are promoted to the old generation, and collecting that costs more. G1 has been the default collector since Java 9: it divides the heap into regions and collects the ones with the most garbage first, aiming at a pause target you can set. A full collection stops your application for its duration. The four OutOfMemoryError messages mean different things: Java heap space is a live set that does not fit, GC overhead limit exceeded is the JVM spending nearly all its time collecting almost nothing, Metaspace is too many loaded classes, and unable to create native thread is thread count, not memory. Container awareness matters: a JVM in a 1.5Gi pod that is not told about the limit sizes its heap from the host, and gets killed by the kernel instead of throwing. Most real leaks are not leaks: a static collection that only grows, a ThreadLocal in a pooled thread, a listener registered per request, or a cache with no maximum size.",
   "code": r"""# size the heap for the container, not the host
java -XX:MaxRAMPercentage=75 -XX:+HeapDumpOnOutOfMemoryError \
     -XX:HeapDumpPath=/dumps -jar app.jar

# what the heap looks like right now, no restart
jcmd <pid> GC.heap_info
#  garbage-first heap   total 1048576K, used 812341K [0x00000000c0000000]
#   region size 1024K, 611 young (625664K), 3 survivors (3072K)
#  Metaspace  used 89234K, committed 90112K

# the biggest classes retained, from a dump or a live process
jmap -histo:live <pid> | head -5
#  1:  1843256  44238144  [B        (byte arrays: 1.8M of them)
#  2:   901244  21629856  com.example.Order

# the leak that is really a cache
private static final Map<Long, Order> CACHE = new HashMap<>();  // never evicted""",
   "lang": "bash"},
  ],
 "worked": [
  {"title": "The service that is killed every 40 minutes",
   "problem": "A Java API on three pods starts being OOMKilled about 40 minutes after each restart. Traffic is flat. The container limit is 1.5Gi and the startup flag is -Xmx1g. Nothing in the logs says what ran out.",
   "steps": [
    {"text": "Separate a kernel kill from a JVM OutOfMemoryError. These are different failures with different fixes, and the exit code tells you which one you have.",
     "code": r"""kubectl describe pod orders-7d9f | grep -i -E "reason|exit code"
# Last State: Terminated
#   Reason: OOMKilled
#   Exit Code: 137        <- 128+9, the kernel killed it, the JVM never threw

# so the heap plus everything else exceeded 1.5Gi, and the JVM was told 1g
# also confirm what it thinks the limit is
kubectl exec orders-7d9f -- java -XX:+PrintFlagsFinal -version | grep MaxHeapSize""",
     "lang": "bash"},
    {"text": "Reproduce with a dump and GC logging on, so the next kill leaves evidence instead of a restart.",
     "code": r"""java -XX:MaxRAMPercentage=70 -Xlog:gc*:file=/dumps/gc.log:time,uptime \
     -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/dumps \
     -jar app.jar

# gc.log shows the shape: young collections every 4s, old gen climbing
# [12.431s][info][gc] GC(214) Pause Young (Normal) 512M->186M(1024M) 8.2ms
# [41.002s][info][gc] GC(880) Pause Young (Normal) 998M->742M(1024M) 41.7ms""",
     "lang": "bash"},
    {"text": "Read the histogram before opening a dump viewer. The class at the top with millions of instances is usually the answer.",
     "code": r"""jcmd 1 GC.class_histogram | head -8
# num     #instances         #bytes  class name
#   1:       1843256       44238144  [B
#   2:        901244       21629856  com.example.order.Order
#   3:        901241       21629784  java.util.HashMap$Node

# 900k Order objects for 40 minutes of traffic means they are retained,
# not garbage: a live set that grows, not a collection that cannot keep up""",
     "lang": "bash"},
    {"text": "Find the GC root in the dump, which is the object holding them alive. A static field is the usual answer.",
     "code": r"""# with Eclipse MAT: open the dump, run Leak Suspects, then Path to GC Roots
# on one Order, excluding weak references
# com.example.order.OrderCache.CACHE  static java.util.HashMap
#   -> java.util.HashMap$Node[]  (table, 1,048,576 entries)
#     -> com.example.order.Order

# from the command line, the same answer in one line
jcmd 1 GC.heap_dump /dumps/live.hprof
strings /dumps/live.hprof | grep -c com.example.order.OrderCache""",
     "lang": "bash"},
    {"text": "Replace the unbounded map with a cache that has a maximum size and a time to live, so the live set has a ceiling by construction.",
     "code": r"""Cache<Long, Order> cache = Caffeine.newBuilder()
    .maximumSize(10_000)              // a ceiling, not a hope
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build();

// the metric that proves the ceiling works
log.info("cache size={} hitRate={}", cache.estimatedSize(), cache.stats().hitRate());""",
     "lang": "java"},
    {"text": "Verify with the numbers that failed: heap after a full day, and the old generation trend in the same GC log.",
     "code": r"""# before: old gen 186M -> 998M in 30 minutes, kill at 40
# after:  old gen 180M -> 410M and flat for 24h, zero OOMKilled
# cache hit rate 0.94, so the ceiling cost almost nothing""",
     "lang": "bash"}],
   "final": "A kernel kill read as a kernel kill, a live set measured instead of guessed, and a cache that cannot grow past a number you chose."},
  {"title": "The HashMap that forgets keys",
   "problem": "A nightly job loads 40,000 customers into a HashMap keyed by a Customer object, then looks them up by a freshly built Customer with the same email. Roughly a third of lookups return null. Nobody changed the map.",
   "steps": [
    {"text": "Write the failure as a test first. If you cannot reproduce it in a test, you do not yet know what is wrong.",
     "code": r"""Map<Customer, BigDecimal> spend = new HashMap<>();
spend.put(new Customer("a@b.com", "Asha"), new BigDecimal("120"));
BigDecimal v = spend.get(new Customer("a@b.com", "Asha"));
assertNull(v);   // this is the bug, written down""",
     "lang": "java"},
    {"text": "Look at the class. If it defines equals but not hashCode, or hashes a mutable field, the map is doing exactly what the contract says.",
     "code": r"""public class Customer {
    private String email;
    @Override public boolean equals(Object o) { /* compares email */ }
    // no hashCode: identity hash, so two equal customers hash differently
}""",
     "lang": "java"},
    {"text": "Confirm the diagnosis in a debugger or a one line print: equal objects with different hash codes.",
     "code": r"""System.out.println(a.equals(b));              // true
System.out.println(a.hashCode() == b.hashCode());  // false""",
     "lang": "java"},
    {"text": "Fix the key, not the map. Make it immutable and let the compiler generate both methods, so they cannot drift apart.",
     "code": r"""public record CustomerKey(String email) {
    public CustomerKey { Objects.requireNonNull(email); email = email.toLowerCase(); }
}

Map<CustomerKey, BigDecimal> spend = new HashMap<>();
spend.put(new CustomerKey("a@b.com"), new BigDecimal("120"));
spend.get(new CustomerKey("A@B.com"));   // 120, same key by contract""",
     "lang": "java"},
    {"text": "Add the test that would have caught it, including the case that bit you: lookup by an equal but distinct object.",
     "code": r"""@Test void lookupByEqualKey() {
    Map<CustomerKey, Integer> m = new HashMap<>();
    m.put(new CustomerKey("a@b.com"), 1);
    assertEquals(1, m.get(new CustomerKey("a@b.com")));
}""",
     "lang": "java"}],
   "final": "A contract violation found by writing it down as a test, and a key type where equals and hashCode cannot disagree."},
  {"title": "The thread pool that stops answering at 200 users",
   "problem": "An endpoint that renders a report calls three other services in parallel. It is fast in staging and hangs at 200 concurrent users in production: p99 goes from 400ms to 30 seconds, CPU sits at 12 percent, and the health check starts failing.",
   "steps": [
    {"text": "Read the threads before changing anything. A thread dump taken during the incident is worth more than an hour of guessing afterwards.",
     "code": r"""jstack 1 > /tmp/threads.txt
grep -c "http-nio-8080-exec" /tmp/threads.txt      # 200, the Tomcat max
grep -A 3 "http-nio-8080-exec-42" /tmp/threads.txt
# "http-nio-8080-exec-42" waiting on condition
#   java.lang.Thread.State: WAITING (parking)
#   at java.util.concurrent.FutureTask.awaitDone
#   at java.util.concurrent.FutureTask.get""",
     "lang": "bash"},
    {"text": "Name the cause: every request thread is waiting on a Future produced by the same pool those threads came from. The pool cannot grow, so nothing finishes.",
     "code": r"""// the handler runs on the request pool and submits to it, then blocks
Future<A> a = executor.submit(() -> clientA.get(id));
Future<B> b = executor.submit(() -> clientB.get(id));
return a.get() + b.get();   // all 200 threads park here""",
     "lang": "java"},
    {"text": "Give the fan-out its own bounded pool with a queue, and put a timeout on every get so a slow dependency cannot hold a request thread forever.",
     "code": r"""private final ExecutorService fanout = new ThreadPoolExecutor(
    16, 16, 0, TimeUnit.MILLISECONDS, new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.CallerRunsPolicy());

var a = fanout.submit(() -> clientA.get(id));
var b = fanout.submit(() -> clientB.get(id));
return a.get(800, TimeUnit.MILLISECONDS) + b.get(800, TimeUnit.MILLISECONDS);""",
     "lang": "java"},
    {"text": "If the work is IO bound and mostly waiting, use virtual threads instead of a pool, and keep the timeouts.",
     "code": r"""try (var exec = Executors.newVirtualThreadPerTaskExecutor()) {
    var a = exec.submit(() -> clientA.get(id));
    var b = exec.submit(() -> clientB.get(id));
    return a.get(800, TimeUnit.MILLISECONDS) + b.get(800, TimeUnit.MILLISECONDS);
}""",
     "lang": "java"},
    {"text": "Prove it under the load that broke it, and watch the queue depth, which is the metric that would have warned you.",
     "code": r"""# before: 200 users, p99 30s, fanout queue depth 4,800 and rising
# after:  200 users, p99 620ms, queue depth under 20, zero timeouts
# metric to alert on: executor_queued_tasks > 100 for 2 minutes""",
     "lang": "bash"}],
   "final": "A thread dump read instead of a config guessed, and a fan-out that fails fast instead of holding request threads hostage."},
  {"title": "NoSuchMethodError, only in production",
   "problem": "A release adds a call to a Guava method that exists in 32.1.3. It compiles, unit tests pass, and the first request in production throws java.lang.NoSuchMethodError. Rolling back fixes it, and the next release breaks again.",
   "steps": [
    {"text": "Read the error precisely. NoSuchMethodError is a linkage error: the class was found, the method was not, which almost always means two versions of the same library.",
     "code": r"""java.lang.NoSuchMethodError:
  'void com.google.common.base.Preconditions.checkArgument(boolean, java.lang.String, long)'
  at com.example.report.ReportBuilder.build(ReportBuilder.java:41)""",
     "lang": "bash"},
    {"text": "Ask the build which versions are on the classpath, not which one you declared.",
     "code": r"""mvn -q dependency:tree -Dincludes=com.google.guava:guava
# [INFO] +- com.google.guava:guava:jar:32.1.3-jre:compile
# [INFO] \- com.acme:acme-sdk:jar:4.0:compile
#    \- (com.google.guava:guava:jar:31.1-jre:compile - omitted for conflict)
# the second line is the problem: an SDK pulls an older Guava""",
     "lang": "bash"},
    {"text": "Pin the version once, and make the build fail when two versions sneak in again.",
     "code": r"""<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.google.guava</groupId><artifactId>guava</artifactId>
      <version>32.1.3-jre</version>
    </dependency>
  </dependencies>
</dependencyManagement>

<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <executions><execution><id>ban-duplicates</id><goals><goal>enforce</goal></goals>
    <configuration><rules><banDuplicateClasses/></rules></configuration>
  </execution></executions>
</plugin>""",
     "lang": "bash"},
    {"text": "Check the artifact you actually ship, because a shaded fat jar can contain both versions no matter what the dependency tree says.",
     "code": r"""unzip -l target/app.jar | grep -i guava
# 32.1.3-jre.jar and guava-31.1-jre.jar, both inside the fat jar
mvn dependency:tree -Dverbose | grep -B2 guava""",
     "lang": "bash"},
    {"text": "Add a smoke test that calls the method at startup, so a linkage error fails the deploy rather than the first customer.",
     "code": r"""@SpringBootTest
class LinkageSmokeTest {
    @Test void guavaMethodExists() {
        Preconditions.checkArgument(true, "%s", 1L);   // fails on a bad classpath
    }
}""",
     "lang": "java"}],
   "final": "A linkage error traced to a duplicate dependency, the conflict pinned in one place, and the build configured to refuse the next one."},
 ],
 "mistakes": [
  {"title": "Comparing strings with ==",
   "wrong": r"""if (status == "PAID") { ship(order); }        // false, and it compiles
if (user.getName() == "Asha") { greet(); }    // false for a name read from JSON""",
   "right": r"""if ("PAID".equals(status)) { ship(order); }
if (Objects.equals(user.getName(), "Asha")) { greet(); }""",
   "why": "== compares references, and two strings with the same characters are different objects unless both came from the constant pool. The code compiles, most unit tests pass because test literals are interned, and production fails for every value that came from a database, a JSON body or a string builder. You find it as a branch that never runs, or as an enum comparison done with equals when == would have been correct and null safe. Compare with equals, put the constant first so a null cannot throw, use Objects.equals when both sides can be null, and turn on your IDE warning for reference equality on strings so the next one is caught before review."},
  {"title": "Catching Exception and logging only the message",
   "wrong": r"""try { charge(order); }
catch (Exception e) { log.warn("charge failed: " + e.getMessage()); }""",
   "right": r"""try { charge(order); }
catch (PaymentDeclinedException e) { order.markDeclined(e.getCode()); }
catch (Exception e) { log.error("charge failed order={}", order.id(), e); throw e; }""",
   "why": "A swallowed exception turns a failure into a wrong answer: the order stays unpaid, the caller is told everything is fine, and the only trace is one line without a stack. Catching Exception also catches the ones you cannot handle, including programming errors you want to crash on. You find it as a log line with no stack trace, or as a queue that silently drops work. Catch the narrowest type you can act on, log the exception object itself so the trace and cause chain survive, and let everything else propagate to a handler that returns 500 and alerts."},
  {"title": "Sharing one SimpleDateFormat between threads",
   "wrong": r"""private static final SimpleDateFormat FMT = new SimpleDateFormat("yyyy-MM-dd");
String s = FMT.format(date);   // fine alone, corrupt under load""",
   "right": r"""private static final DateTimeFormatter FMT = DateTimeFormatter.ISO_LOCAL_DATE;
String s = FMT.format(LocalDate.now());""",
   "why": "SimpleDateFormat keeps a mutable Calendar inside it, so two threads formatting at once write over each other and produce wrong dates, or throw NumberFormatException or ArrayIndexOutOfBoundsException from deep inside the JDK. It passes every test because tests are single threaded. You find it as dates that are occasionally off by a day under load, in a service that is otherwise correct. DateTimeFormatter is immutable and thread safe, and every date type from java.time is too, so the fix is to stop using the old classes rather than to wrap them in synchronized."},
  {"title": "Building SQL by concatenation",
   "wrong": r"""String sql = "SELECT * FROM orders WHERE email = '" + email + "'";
stmt.executeQuery(sql);   // email = ' OR '1'='1""",
   "right": r"""String sql = "SELECT * FROM orders WHERE email = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) { /* ... */ }
}""",
   "why": "Concatenation makes user input part of the statement, so a quote in a name becomes syntax and a crafted string becomes a query you did not write. It also breaks on names with apostrophes, which is how the bug usually gets noticed first. You find it in a security review, or when a customer named O'Brien cannot check out. Use PreparedStatement with parameters everywhere, including the ORDER BY column, which needs an allowlist rather than a parameter, and never build an IN list by joining strings."},
  {"title": "An unbounded pool with no timeouts",
   "wrong": r"""ExecutorService pool = Executors.newFixedThreadPool(200);
Future<Quote> f = pool.submit(() -> pricing.get(sku));   // no timeout
Quote q = f.get();                                       // waits forever""",
   "right": r"""var pool = new ThreadPoolExecutor(32, 32, 0, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500), new ThreadPoolExecutor.CallerRunsPolicy());
Quote q = pool.submit(() -> pricing.get(sku)).get(800, TimeUnit.MILLISECONDS);""",
   "why": "newFixedThreadPool hides an unbounded queue, so when work arrives faster than 200 threads can finish it, the queue grows until the heap does, and the failure arrives as an OutOfMemoryError far from the cause. Without a timeout, one slow dependency holds request threads until every thread is parked and the service stops answering while CPU looks idle. You find it as latency that climbs with queue depth, then a health check failure, then a restart that clears it. Bound the queue, choose a rejection policy that pushes back, put a timeout on every get, and alert on queue depth rather than on latency."},
 ],
 "interview": [
  {"q": "What is the difference between the JDK, the JRE and the JVM?",
   "a": "The JVM is the process that executes bytecode: it loads classes, manages the heap and compiles hot code. The JRE is the JVM plus the standard library classes needed to run an application. The JDK is the JRE plus the compiler and tools like jcmd, jstack and jar. You develop and build with the JDK, and a container can ship a JRE sized runtime, which is smaller."},
  {"q": "Why is 127 == 127 true for two Integers but 128 == 128 false?",
   "a": "The wrapper classes cache the values -128 to 127, so autoboxing those values returns the same object and reference equality holds. Above that range each autoboxing call creates a new object, so == is false while equals is true. It is the reason == is only correct for primitives and enums, and why comparisons on wrappers use equals or are unboxed first."},
  {"q": "What is the equals and hashCode contract, and what breaks when you violate it?",
   "a": "Equal objects must return equal hash codes, and hashCode must be stable while the object is a key in a hash based collection. HashMap hashes to find a bucket then compares with equals, so if either half disagrees the entry is stored but never found: get returns null, put creates a duplicate, and remove does nothing. Mutable fields in either method cause the same failure after a change. Records and IDE generated methods keep the two on the same fields."},
  {"q": "Why is String immutable, and what does the string pool do?",
   "a": "Immutability makes String safe to share: it can be a HashMap key, it can be passed to untrusted code, and it can be cached without copying. The pool stores one copy of each literal per class loader, so literals with the same characters are the same object, which is why == sometimes appears to work. Immutability also makes substring and concat cheap to reason about, at the cost of allocation, which is why a loop should use StringBuilder."},
  {"q": "When would you use a checked exception and when an unchecked one?",
   "a": "Checked for conditions the caller can recover from and must handle, like a validation failure on input or a missing file at a boundary. Unchecked for programming errors and for failures the caller cannot do anything useful with, like a null argument or a broken invariant. In practice most application code throws unchecked domain exceptions and lets one handler at the edge map them to responses, because checked exceptions push throws clauses through every layer."},
  {"q": "ArrayList, LinkedList or ArrayDeque, and why?",
   "a": "ArrayList for almost everything: constant time get, cheap append, one contiguous allocation the CPU can prefetch. LinkedList only when you are genuinely inserting and removing in the middle while holding an iterator, and even then the cache misses usually make ArrayList competitive. ArrayDeque for stack and queue behaviour: it is faster than LinkedList and faster than a synchronized Stack. TreeMap or a sorted set when you need order."},
  {"q": "What does type erasure stop you from doing?",
   "a": "You cannot check a parameterised type at runtime with instanceof, create a generic array with new T[], overload two methods that differ only in their type arguments, or use a primitive as a type argument. The type argument exists only at compile time, so a cast to List<String> is unchecked and a ClassCastException appears where you read the element, not where you inserted it. Bounds and wildcards are how you express what you need without the runtime type."},
  {"q": "A service's heap grows all day and it is restarted nightly. How do you find the leak?",
   "a": "First prove it is a leak and not just a big live set: log heap after each old collection, and if the floor keeps rising, objects are being retained. Turn on -XX:+HeapDumpOnOutOfMemoryError or take a dump with jcmd GC.heap_dump, then in a dump analyser look at the dominator tree and the path to GC roots, excluding weak references. The usual roots are a static collection, a ThreadLocal in a pooled thread, a listener registered per request, or a cache with no maximum size. Fix the retention, then watch the same metric flatten."},
  {"q": "Why does a thread pool with an unbounded queue fall over, and how do you configure one properly?",
   "a": "An unbounded queue converts overload into memory growth: work arrives faster than it completes, the queue grows, and the failure is an OutOfMemoryError rather than a slow response. A ThreadPoolExecutor with a bounded queue and a rejection policy applies backpressure, and CallerRunsPolicy makes the submitting thread do the work so the slowdown reaches the caller. Add timeouts on every wait, size threads for the work (CPU bound near core count, IO bound higher or virtual threads), and alert on queue depth."},
  {"q": "How would you make an order write idempotent under retries and concurrent requests?",
   "a": "Put the guarantee in the database, not in the application. The client sends an idempotency key, the orders table has a unique index on it, and the insert either succeeds or violates the constraint, which the service translates into returning the existing order. Wrap the order row and the ledger row in one transaction so a partial write cannot happen. For state transitions use a conditional update, update orders set status = paid where id = ? and status = created, and treat zero rows updated as already done. Then retries, duplicate webhooks and double taps all collapse to one row."},
 ],
 "practice": [
  {"task": "Build a small service that writes an order and a ledger row in one transaction, and prove it is idempotent by firing the same request ten times concurrently.",
   "good": "One row in orders and one in the ledger after ten concurrent identical requests, a unique index doing the work rather than an application check, and a note on what the eleventh request returns. A good answer shows the constraint and the transaction boundary, and says what happens when the second request arrives while the first is still open."},
  {"task": "Take a service you have written, run it with -Xlog:gc and a heap dump on OOM, and produce a before and after heap graph under a load test.",
   "good": "GC logs quoted with pause times, a heap that plateaus instead of climbing, and the specific retention path that was fixed. A good answer names the metric that would have caught it earlier and the flag that produced the evidence."},
  {"task": "Write a concurrent test that fails on a shared HashMap and passes on a ConcurrentHashMap, using a latch to start ten threads at the same moment.",
   "good": "A test that fails reliably on the unsafe version, a count that comes out short or an exception that names the race, and the same test green on the concurrent version. A good answer explains why the test is not flaky proof, and adds the invariant it checks, such as every key appearing exactly once."},
 ],
 "next": [
  ("Dev.java, the official Java learning trail", "https://dev.java/learn/"),
  ("Java SE 21 API documentation", "https://docs.oracle.com/en/java/javase/21/docs/api/index.html"),
  ("Java HotSpot G1 tuning guide", "https://docs.oracle.com/en/java/javase/21/gctuning/"),
  ("Jenkov, Java concurrency tutorials", "https://jenkov.com/tutorials/java-concurrency/index.html"),
 ],
}

COMPANY = [{
 "title": "An order service in a container platform",
 "context": "A team of eight runs the order service for a mid-sized store: Spring Boot, three pods behind a load balancer, Postgres, a payment gateway, a broker for the events. The Java code is ordinary. What decides whether the service is healthy is everything around it: how the jar is built, which flags the JVM starts with, how the pool is sized, and what the process does when it gets a termination signal. This is the layer a tutorial skips and an on-call rotation teaches.",
 "flow": [
  {"step": "Build: one jar, one image, the same artifact everywhere",
   "code": r"""./gradlew clean build          # compiles, runs tests, writes build/libs/orders.jar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/orders.jar app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

# the image holds a JRE, not a JDK: smaller, and no compiler in production"""},
  {"step": "Start: flags that match the container, and evidence for the next failure",
   "code": r"""java -XX:MaxRAMPercentage=70 -XX:+UseG1GC \
     -Xlog:gc*:file=/var/log/gc.log:time,uptime:filecount=5,filesize=20M \
     -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/dumps \
     -XX:+ExitOnOutOfMemoryError \
     -jar /app/app.jar

# 70 percent leaves room for Metaspace, thread stacks, direct buffers and the OS"""},
  {"step": "Probe: readiness checks the database, liveness does not",
   "code": r"""management.endpoint.health.probes.enabled=true
management.endpoint.health.show-details=when-authorized
management.health.livenessstate.enabled=true

# liveness: is the JVM alive and not deadlocked, nothing else
# readiness: can it serve, which includes a one row query on the pool"""},
  {"step": "Serve: a connection pool sized to the database, timeouts on everything",
   "code": r"""spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.connection-timeout=2000
spring.datasource.hikari.leak-detection-threshold=20000

# 3 pods x 10 connections = 30, against a Postgres max_connections of 100
# a pool bigger than the database can serve is a queue in the wrong place"""},
  {"step": "Stop: drain instead of dropping connections",
   "code": r"""server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=25s

# kubernetes side: a preStop sleep so the load balancer stops routing first
lifecycle: {preStop: {exec: {command: ["sleep", "5"]}}}
terminationGracePeriodSeconds: 40"""},
  {"step": "Operate: dumps and recordings you can take from a running pod",
   "code": r"""jcmd 1 GC.heap_info
jcmd 1 Thread.print > /tmp/threads.txt
jcmd 1 JFR.start duration=120s filename=/dumps/rec.jfr settings=profile
kubectl cp orders-7d9f:/dumps/live.hprof ./live.hprof"""},
 ],
 "failures": [
  {"what": "The pod is OOMKilled at 1.5Gi while the JVM is told -Xmx1g, and the process never throws",
   "why": "The heap is not the process. Metaspace, thread stacks, direct byte buffers and the JVM's own structures sit outside -Xmx, so a 1g heap in a 1.5Gi container has 500MB for everything else and no margin. The kernel kills the process, so there is no OutOfMemoryError and no dump, and the restart makes the service look healthy again.",
   "fix": "Size from the limit with -XX:MaxRAMPercentage rather than a fixed -Xmx, leave 25 to 30 percent outside the heap, add -XX:+ExitOnOutOfMemoryError so the JVM dies on its own terms, and alert on the container working set rather than only on restarts."},
  {"what": "Requests queue and time out for ten minutes after one downstream slows, while CPU stays near idle",
   "why": "Every request thread was parked waiting on an HTTP client call with no timeout. The pool of 200 threads filled with waiters, so new requests queued behind them, and the health check, which shares the same pool, failed too. CPU was low because nothing was computing.",
   "fix": "A timeout on every outbound call, a separate pool or virtual threads for fan-out so one dependency cannot take the request pool, and a bulkhead that rejects above a concurrency limit. Alert on the pool's active and queued counts, not on average latency."},
  {"what": "A release throws NoSuchMethodError on the first request, and the same jar passed its tests",
   "why": "The fat jar contained two versions of a shared library because a transitive dependency pulled an older one. Compilation used the newer version, so the call compiled, and at runtime the class loader found the older jar first. Tests never touched that path with the shipped classpath.",
   "fix": "One version pinned in dependencyManagement, maven-enforcer-plugin failing the build on duplicate classes, and a startup smoke test that calls the method so the deploy fails instead of the customer."},
 ],
 "question": "Walk me through everything that happens between the jar being built and the first request being served, and tell me which of those steps you would check first if p99 doubled overnight with no code change.",
}, {
  "title": "A bank's batch job that must finish before the branch opens",
  "context": "A nightly interest calculation over 40 million accounts, written in Java and run as a jar by a scheduler at 01:00, with a hard deadline of 05:00. It reads from a ledger database, writes accruals, and produces a settlement file the core banking system picks up. Nothing about it is web facing, which is why the failures are about memory, restarts and idempotency rather than latency.",
  "flow": [
   {"step": "Schedule: the jar is started by cron with a fixed heap and a log file",
    "code": r"""0 1 * * * /usr/lib/jvm/temurin-21/bin/java -Xmx8g -XX:+ExitOnOutOfMemoryError \
   -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/var/dumps \
   -jar /opt/batch/interest.jar --business-date=$(date +\%F)"""},
   {"step": "Read: stream accounts in pages, never load the book into memory",
    "code": r"""try (var ps = conn.prepareStatement(
         "select id, balance, rate from accounts where id > ? order by id limit 5000")) {
     long last = 0;
     while (true) { ps.setLong(1, last); var rs = ps.executeQuery();
         int n = 0; while (rs.next()) { last = rs.getLong(1); accrue(rs); n++; }
         if (n == 0) break; commit(); }
 }"""},
   {"step": "Write: one row per account per day, with the key that makes a rerun safe",
    "code": r"""insert into accruals (account_id, business_date, amount)
 values (?, ?, ?) on conflict (account_id, business_date) do nothing;"""},
   {"step": "Checkpoint: record the last processed id so a crash resumes instead of restarting",
    "code": r"""update batch_runs set last_account_id = ?, updated_at = now() where id = ?;"""},
   {"step": "Produce: write the settlement file to a temp name, then rename it atomically",
    "code": r"""Files.move(tmp, target, StandardCopyOption.ATOMIC_MOVE);"""},
  ],
  "failures": [
   {"what": "The job dies at 03:40 with OutOfMemoryError: Java heap space, after running fine for months",
    "why": "An earlier step collected all 40 million accruals into an ArrayList before writing them, so the live set grew with the account count. The heap was sized for last year's book, and a 20 percent growth in accounts was enough to cross it.",
    "fix": "Stream and page: process 5,000 rows per query, write per page, and never hold a collection that scales with the book. Add a heap ceiling alert at 70 percent and a load test on a copy of production data."},
   {"what": "The job is restarted at 04:10 and the settlement file comes out with every amount doubled",
    "why": "The accrual write used a plain insert and the rerun started from zero, so every account got a second accrual row for the same business date.",
    "fix": "A unique key on (account_id, business_date) with an upsert, plus a checkpoint row so a restart resumes at the last committed id instead of reprocessing the book."},
   {"what": "The settlement file is missing at 05:00 and nobody knows whether the job ran",
    "why": "The job wrote the file under its final name while still streaming, so a downstream process picked up a partial file, and there was no run record to say what happened.",
    "fix": "Write to a temporary name and rename atomically at the end, insert a row in batch_runs with status and row counts, and alert if the run has not reached done by 04:45."},
  ],
  "question": "Your batch job must be safe to rerun at 04:00 after a crash at 03:40. What makes the second run produce the same file as the first, and where does that guarantee actually live?",
 }
]

PROJECTS = [
 {"title": "An orders API that survives a double tap",
  "brief": "One endpoint that creates an order and calls a payment gateway, built so that ten identical requests in the same second produce one order and one charge. Postgres, no framework magic, a real constraint doing the work.",
  "time": "A weekend",
  "stack": "Java 21, Maven, Spring Boot or plain Javalin, Postgres via JDBC, JUnit 5",
  "steps": [
   {"text": "Create the schema with the constraints that make duplicates impossible, before writing a line of service code.",
    "code": r"""CREATE TABLE orders (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  idempotency_key text NOT NULL,
  status text NOT NULL CHECK (status IN ('created','paid','failed')),
  amount numeric(12,2) NOT NULL CHECK (amount > 0),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX orders_idem ON orders (idempotency_key);"""},
   {"text": "Write the create path so the insert is the check: catch the unique violation and return the existing row.",
    "code": r"""try (var ps = c.prepareStatement(
        "insert into orders (idempotency_key, status, amount) values (?,?,?) returning id")) {
    ps.setString(1, key); ps.setString(2, "created"); ps.setBigDecimal(3, amount);
    try (var rs = ps.executeQuery()) { rs.next(); return rs.getLong(1); }
} catch (SQLException e) {
    if ("23505".equals(e.getSQLState())) return findByKey(c, key);  // duplicate
    throw e;
}"""},
   {"text": "Make the state change conditional, so a replayed webhook cannot pay an order twice.",
    "code": r"""int updated = ps.executeUpdate(
  "update orders set status='paid' where id=? and status='created'");
if (updated == 0) log.info("already paid order={}", id);"""},
   {"text": "Write the concurrency test with a latch, ten threads, the same key.",
    "code": r"""var latch = new CountDownLatch(1);
var ids = IntStream.range(0, 10).mapToObj(i -> executor.submit(() -> {
    latch.await(); return api.create(key, amount);
})).toList();
latch.countDown();
assertEquals(1, ids.stream().map(f -> f.get()).distinct().count());"""},
   {"text": "Run it against a real Postgres in a container, not an in-memory substitute.",
    "code": r"""docker run -e POSTGRES_PASSWORD=dev -p 5432:5432 postgres:16
mvn test -Dtest=IdempotencyTest        # 10 threads, 1 order"""}],
  "done": ["Ten concurrent identical requests create one order and one gateway charge.",
           "Replaying the payment webhook three times leaves the status paid and the ledger with one row.",
           "A request with a new key creates a new order, and the test says so explicitly.",
           "The unique index is visible in \\d orders, so the guarantee lives in the schema."],
  "learn": "That idempotency is a database constraint plus a conditional update, not a check in application code. Every payment bug you will meet at work is a variation of this, and the interview answer is this schema."},
 {"title": "A CSV importer that is safe to kill",
  "brief": "Import a million row product CSV into Postgres. Kill the process at any point and restart it: the table must end with exactly one row per SKU and no duplicates, and the second run must resume rather than start over.",
  "time": "Two weekends",
  "stack": "Java 21, JDBC with batch inserts, Postgres, a generated 1M row CSV",
  "steps": [
   {"text": "Make the target table idempotent by construction: a natural key and an upsert.",
    "code": r"""CREATE TABLE products (
  sku text PRIMARY KEY, name text NOT NULL, price numeric(10,2) NOT NULL);
-- insert ... on conflict (sku) do update set name=excluded.name, price=excluded.price"""},
   {"text": "Stream the file instead of reading it into memory, with a bounded buffer.",
    "code": r"""try (var reader = Files.newBufferedReader(Path.of(path), UTF_8)) {
    String line; long n = 0;
    while ((line = reader.readLine()) != null) { batch.add(parse(line)); if (++n % 1000 == 0) flush(); }
}"""},
   {"text": "Batch the writes and commit per batch, so a kill loses at most one batch.",
    "code": r"""ps = c.prepareStatement("insert into products (sku,name,price) values (?,?,?) " +
     "on conflict (sku) do update set name=excluded.name, price=excluded.price");
for (var p : batch) { ps.setString(1, p.sku()); ps.setString(2, p.name()); ps.setBigDecimal(3, p.price()); ps.addBatch(); }
ps.executeBatch(); c.commit();"""},
   {"text": "Record progress so a restart resumes, and measure the rate instead of guessing.",
    "code": r"""update import_runs set last_line = ? where id = ?;
// 1M rows, 1000 per batch: 1,000 commits, 41s on a laptop, 9s with a local Postgres
// memory flat at 60MB RSS because nothing accumulates"""},
   {"text": "Kill it on purpose at row 500,000 and run it again, then check the counts.",
    "code": r"""select count(*), count(distinct sku) from products;   -- must be equal
kill -9 <pid>   # mid-batch, then rerun: same counts, no duplicates"""}],
  "done": ["count(*) equals count(distinct sku) after a kill at any point.",
           "A second run resumes from the recorded line rather than re-reading from zero.",
           "Resident memory stays flat across a million rows.",
           "A malformed row is reported with its line number and does not abort the batch."],
  "learn": "That a batch job is a distributed system with one node: checkpoints, idempotent writes and a bounded buffer are what make a restart boring instead of an incident."},
 {"title": "A rate limiter you can prove correct",
  "brief": "A token bucket limiter that allows exactly N requests per window per API key, shared across threads. Write the test that proves the bound under 100 concurrent callers, then run it under a wrong implementation and watch it fail.",
  "time": "A weekend",
  "stack": "Java 21, JUnit 5, a small HTTP endpoint or a plain main method",
  "steps": [
   {"text": "Write the naive version first and let it fail: check then act on a plain long.",
    "code": r"""long tokens = 10;
boolean allow() { if (tokens > 0) { tokens--; return true; } return false; }
// 100 threads, 10 tokens: allowed count comes out between 11 and 40"""},
   {"text": "Make the decision atomic with a compare and set loop, which is correct without a lock.",
    "code": r"""AtomicLong tokens = new AtomicLong(10);
boolean allow() {
    while (true) {
        long cur = tokens.get();
        if (cur <= 0) return false;
        if (tokens.compareAndSet(cur, cur - 1)) return true;
    }
}"""},
   {"text": "Add refill with a clock you can control, so the test does not sleep.",
    "code": r"""class Bucket { final long capacity; double tokens; long lastNanos; final double perSecond; }
// refill = (now - lastNanos) / 1e9 * perSecond, capped at capacity
// inject a Clock so tests advance time instead of waiting"""},
   {"text": "Prove the bound with a latch, 100 threads and a countdown, and assert exactly N.",
    "code": r"""var allowed = new AtomicInteger(); var start = new CountDownLatch(1);
for (int i = 0; i < 100; i++) pool.submit(() -> { start.await(); if (limiter.allow(k)) allowed.incrementAndGet(); });
start.countDown(); pool.shutdown(); pool.awaitTermination(5, SECONDS);
assertEquals(10, allowed.get());"""},
   {"text": "Run the same test against the naive version and keep both, so the test is shown to be capable of failing.",
    "code": r"""// NaiveLimiterTest: allowed=23, expected 10 -> red
// AtomicLimiterTest: allowed=10 -> green
// a test that has never failed is not evidence"""}],
  "done": ["Exactly 10 of 100 concurrent requests are allowed, on every run, twenty times in a row.",
           "The refill behaviour is tested with a fake clock, with no Thread.sleep in the suite.",
           "The naive implementation fails the same test, and that failure is kept in the repo.",
           "The limiter is shared across threads without a global lock."],
  "learn": "That concurrency bugs are proved with tests that can fail, and that compare and set is a tool you reach for before synchronized. This is also the cleanest story you can tell in an interview about visibility and atomicity."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "fundamentals", "practical",
 "practical", "practical", "debugging", "debugging", "system design",
]

DIAGRAMS = {"concept": {
 "Compiled once, run anywhere: the JVM": {
  "svg": chain([
   {"t": "src/Main.java", "s": "the only file a human writes; plain text, no runtime", "f": "fails here: a stale build directory means you run yesterday's class and debug code you no longer have"},
   {"t": "javac, from the JDK", "s": "type checks the whole file and writes one .class per type", "f": "fails here: a compile error, or class file version 65 that a Java 17 JVM refuses to load"},
   {"t": "app.jar and the classpath", "s": "a zip of classes plus a Main-Class entry, resolved in order", "f": "fails here: two versions of one library, and the first on the classpath wins silently"},
   {"t": "Class loader", "s": "finds, verifies and links each class the first time it is used", "f": "fails here: ClassNotFoundException on the first request that needs it, not at startup"},
   {"t": "Interpreter, then JIT", "s": "runs bytecode, compiles hot methods to native code for this CPU", "f": "fails here: the first ten thousand calls are slow, so a cold pod looks like a slow pod"},
   {"t": "The process", "s": "owns the heap, the threads, the file descriptors and the flags", "f": "fails here: flags sized for the host, in a container with half the memory"},
  ]),
  "caption": "Six boxes between a text file and a running service, and the failure each one produces.",
  "steps": steps(
   ("src/Main.java", "holds the source you edit, and nothing else: it is not what runs", "text, read once by the compiler", "a build that skips a directory leaves an old class in place, so the bug you are reading about was fixed an hour ago"),
   ("javac", "checks types across the whole compilation unit and emits bytecode with a version number", "one .class file per type, inside a directory tree that mirrors the package", "a jar built with a newer JDK than the runtime gives UnsupportedClassVersionError before main runs, and the fix is the toolchain, not the code"),
   ("The jar and classpath", "package the classes and name the entry point, in an order that decides conflicts", "a flat namespace where the first match wins", "a duplicate library means the wrong method signature at runtime, which is NoSuchMethodError, and it depends on packaging order so it can appear in one environment only"),
   ("Class loader", "loads lazily, verifies bytecode, and links references on first use", "a Class object, then static initialisers", "a missing class fails at the first request that touches it, so a broken deploy looks healthy until traffic arrives"),
   ("Interpreter and JIT", "interpret the cold path, then compile hot methods with tiered compilation", "native code, with deoptimisation when assumptions break", "warmup means the first minute of a new pod is slow: autoscaling on p99 without a warmup or a readiness delay causes a restart loop"),
   ("The process", "allocates a heap, starts GC threads, opens sockets, honours its flags", "nothing further: this is where it either serves or dies", "a heap flag larger than the container limit means the kernel kills it with exit code 137 and no dump, which reads as a random restart"),
  ),
 },
 "The heap, the GC, and the OOM that looks like a leak": {
  "svg": chain([
   {"t": "Allocation", "s": "new objects go to Eden, a pointer bump, almost free", "f": "fails here: a high allocation rate fills Eden every few seconds and GC runs constantly"},
   {"t": "Young collection", "s": "live objects are copied to a survivor space, Eden is cleared", "f": "fails here: large short-lived buffers promote early and skip the cheap path"},
   {"t": "Survivor spaces", "s": "objects that survive a set number of collections are promoted", "f": "fails here: request scoped caches survive long enough to be promoted on every cycle"},
   {"t": "Old generation", "s": "G1 collects the regions with the most garbage first, aiming at a pause target", "f": "fails here: old gen fills and mixed collections get longer and more frequent"},
   {"t": "Full collection", "s": "stop the world, compact, then try to continue", "f": "fails here: the live set does not shrink, so the next allocation throws OutOfMemoryError"},
   {"t": "Exit or dump", "s": "with the dump flags on, the heap is written before the process ends", "f": "fails here: the dump path is inside the container, and the pod is deleted before anyone copies it"},
  ]),
  "caption": "Where an object goes, and the six points where a service that looks fine runs out of memory.",
  "steps": steps(
   ("Allocation", "reserves space in Eden for every new object and array, and does nothing else", "a reference, and an occupied slot in Eden", "allocating a 200MB array per request fills Eden immediately, so the collector runs on every request and throughput collapses"),
   ("Young collection", "copies the live minority out of Eden and clears the rest, which is why young pauses are short", "surviving objects into a survivor space, plus updated references", "a high promotion rate turns cheap young collections into expensive old ones, and the GC log shows it as old gen growth"),
   ("Survivor spaces", "age survivors and decide promotion, with a tenuring threshold you can tune", "objects moved to the old generation", "a per-request cache that lives for a few seconds is still long enough to be promoted, so garbage ends up in the expensive region"),
   ("Old generation", "collects garbage-first regions to hit the pause target, which is a goal rather than a guarantee", "freed regions, returned to the free list", "when the allocation rate outpaces collection, mixed collections run back to back and the pause target is missed for minutes"),
   ("Full collection", "compacts the heap and gives the application one more chance to run", "a heap with room, or an immediate failure", "a leak means the live set is unchanged after a full collection, so the next allocation throws and the stack trace names an allocation site, not the cause"),
   ("Exit or dump", "writes a heap dump if configured, then terminates with a non-zero code", "an hprof file on disk, which is the only evidence of what was retained", "a dump written to the container filesystem disappears with the pod, so the path must be a mounted volume and the flag must be set before the incident"),
  ),
 },
}}

VIDEOS = {
 "Compiled once, run anywhere: the JVM": {
  "id": "bF28LFPjFsI", "title": "How the JVM Actually Works",
  "channel": "ByteByteGo", "length": "6:43", "views": "89K",
  "why": "Six minutes with the class loader, the memory areas and the JIT drawn on one screen, which is the fastest way to see what java -jar actually starts. It is recent and modest at 89K views, but the diagrams do more than the hour long lectures that outrank it.",
 },
 "Primitives, wrappers, and equality": {
  "id": "AoUVdLWLFQw", "title": ".equals() vs. == in Java - The Real Difference",
  "channel": "Coding with John", "length": "8:48", "views": "237K",
  "why": "He runs the 127 and 128 example live and shows the string pool behind it, so the rule stops being trivia. The higher viewed alternatives are 12 years old and recorded off a screen.",
 },
 "Classes, records, and the equals/hashCode contract": {
  "id": "4X5Kgi2VltI", "title": "Equals and Hashcode Contract in Java [Important Java Interview Question]",
  "channel": "Code Decode", "length": "13:01", "views": "214K",
  "why": "Thirteen minutes on the contract with the HashMap lookup failure demonstrated, which is exactly the bug this page opens with. It is interview framed, but the code is real.",
 },
 "Collections, and the ones that are thread safe": {
  "id": "rzA7UJ-hQn4", "title": "Complete Java Collections Framework in 1 Video",
  "channel": "Anuj Kumar Sharma", "length": "1:16:09", "views": "1.3M",
  "why": "One sitting through ArrayList, HashSet, HashMap and the rest, with the internal arrays drawn rather than listed. Long, and the reason it has 1.3M views: nothing is skipped.",
 },
 "Generics and type erasure": {
  "id": "K1iu1kXkVoA", "title": "Generics In Java - Full Simple Tutorial",
  "channel": "Coding with John", "length": "17:34", "views": "1.5M",
  "why": "Builds from three duplicated classes to one generic class, then bounds and wildcards, so erasure lands as a consequence instead of a definition. The most viewed generics tutorial, and it earns it.",
 },
 "Exceptions and try-with-resources": {
  "id": "IZu5rZTN7PI", "title": "Master Exceptions in Java: Try, Catch, Finally, Throw, Throws, try-with-resources and Custom Exception",
  "channel": "Engineering Digest", "length": "52:21", "views": "251K",
  "why": "Covers the whole exception surface in one pass, including suppressed exceptions, which most videos skip. Long, but it is the only one here that shows try-with-resources closing two resources in the right order.",
 },
 "Threads, pools, and virtual threads": {
  "id": "0NtIcbSsjBc", "title": "Java Threads vs Virtual Threads | Why This Changes Everything",
  "channel": "ByteMonk", "length": "8:02", "views": "94K",
  "why": "Eight minutes comparing a platform thread per request with a virtual thread per request, with the carrier thread model drawn. Under 100K views, and still the clearest explanation of why pooling virtual threads is wrong.",
 },
 "The heap, the GC, and the OOM that looks like a leak": {
  "id": "UnaNQgzw4zY", "title": "Garbage collection in Java, with Animation and discussion of G1 GC",
  "channel": "Ranjith ramachandran", "length": "44:20", "views": "524K",
  "why": "The animation of Eden, survivors and promotion is still the best visual on the internet, and it is why this old video has half a million views. It predates ZGC, so pair it with the JDK 21 tuning guide for the current collectors.",
 },
}
