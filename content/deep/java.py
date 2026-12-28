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
        while (rs.next()) { last = rs.getLong(1); accrue(rs); }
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
   {"name": "String, StringBuilder, and the string pool",
   "body": "A String is immutable: every method that looks like a change returns a new one, which is why a string is safe to share across threads and safe to use as a map key. Literals live in the pool, so two literals with the same characters are the same object, while new String(...) is always a fresh object on the heap; that is the whole reason == sometimes works for strings and never reliably does. Concatenation in a loop allocates a new object and copies the characters every iteration, so a StringBuilder or a join is the fix once the count is not known in advance. The compiler turns a single concatenation expression into a builder, which is why one line is fine and a loop is not.",
   "code": r"""public class Strings {
    public static void main(String[] args) {
        String a = "tea";
        String b = "tea";
        String c = new String("tea");

        System.out.println(a == b);            // true: the same pooled literal
        System.out.println(a == c);            // false: a new object
        System.out.println(a.equals(c));       // true: the characters match

        System.out.println(a.toUpperCase());   // TEA
        System.out.println(a);                 // tea: the original never changed

        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 3; i++) {
            sb.append("row-").append(i).append(';');
        }
        System.out.println(sb);                // row-0;row-1;row-2;

        System.out.println(String.join(",", java.util.List.of("a", "b", "c")));  // a,b,c
        System.out.println("STRASSE".equalsIgnoreCase("strasse"));                 // true
    }
}""",
   "lang": "java"},
  {"name": "Interfaces, abstract classes, and default methods",
   "body": "An interface is a contract: method signatures, constants, and since Java 8 default and static methods with bodies. An abstract class is a partial implementation with state, and a class can extend only one of them while it can implement many interfaces. The rule that survives contact with real code is to program to the interface and use an abstract class only when subclasses genuinely share state and a template. A default method lets an interface gain a method without breaking every implementor, which is how the collection interfaces grew; the cost is behaviour a class inherits silently and can forget exists. When two interfaces supply the same default method, the class must override it, because the compiler refuses to guess.",
   "code": r"""interface Pricing {
    long priceOf(String sku);

    default long priceWithTax(String sku) { return Math.round(priceOf(sku) * 1.18); }

    static Pricing fixed(long price) { return sku -> price; }
}

abstract class BasePricing implements Pricing {
    protected final java.util.Map<String, Long> prices;

    BasePricing(java.util.Map<String, Long> prices) { this.prices = java.util.Map.copyOf(prices); }

    @Override public long priceOf(String sku) {
        Long p = prices.get(sku);
        if (p == null) throw new IllegalArgumentException("unknown sku: " + sku);
        return p;
    }
}

class CatalogPricing extends BasePricing {
    CatalogPricing() { super(java.util.Map.of("TEA-01", 250L, "MUG-02", 400L)); }
}

public class Interfaces {
    public static void main(String[] args) {
        Pricing pricing = new CatalogPricing();
        System.out.println(pricing.priceWithTax("TEA-01"));    // 295
        System.out.println(Pricing.fixed(100).priceOf("any"));  // 100
    }
}""",
   "lang": "java"},
  {"name": "Enums, sealed types and pattern matching",
   "body": "An enum is a class with a fixed set of instances: it can carry fields, methods and a constructor, and a switch over it is exhaustive. That makes it the right type for a status, a kind or a mode, because the compiler can tell you when a new constant needs handling. A sealed interface goes further: it names which classes may implement it, so a switch over the permitted types is exhaustive too and the compiler refuses a branch that misses one. Records fit the same shape, since each case is a small immutable carrier. The older alternative, an int constant and a comment, loses all of it: nothing validates the value and nothing tells the next person which cases exist.",
   "code": r"""enum Status {
    NEW, PAID, SHIPPED;

    boolean isOpen() { return this == NEW || this == PAID; }
}

sealed interface Event permits Created, Paid, Cancelled {}
record Created(String id) implements Event {}
record Paid(String id, long amount) implements Event {}
record Cancelled(String id, String reason) implements Event {}

public class Shapes {
    static String describe(Event e) {
        return switch (e) {
            case Created c -> "created " + c.id();
            case Paid p -> "paid " + p.amount();
            case Cancelled c -> "cancelled: " + c.reason();
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(new Paid("ord_1", 1250)));   // paid 1250
        System.out.println(Status.PAID.isOpen());                 // true
        System.out.println(Status.valueOf("SHIPPED"));            // SHIPPED
    }
}""",
   "lang": "java"},
  {"name": "Lambdas, functional interfaces and method references",
   "body": "A lambda is an implementation of a functional interface, which is an interface with exactly one abstract method: Function, Supplier, Consumer, Predicate, Runnable and the rest of java.util.function. The compiler infers the target type from the context, so the same lambda body can mean different types in different places. A method reference is the same thing when the lambda only forwards its arguments. Two things bite. A lambda captures locals by value, so it can read only a local that is effectively final, which is why a counter inside a forEach does not compile. And an anonymous lambda has no useful name in a stack trace, so a long chain of them is harder to debug than a named method.",
   "code": r"""import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

public class Lambdas {
    static int parse(String s) { return Integer.parseInt(s); }

    public static void main(String[] args) {
        Function<String, Integer> length = String::length;   // method reference
        Predicate<String> blank = String::isBlank;

        System.out.println(length.apply("tea"));              // 3
        System.out.println(blank.test("  "));                 // true

        List<String> skus = List.of("TEA-01", "MUG-02");
        skus.forEach(sku -> System.out.println(sku));         // a Consumer

        int factor = 2;                                       // never reassigned, so capturable
        Function<Integer, Integer> twice = n -> n * factor;
        System.out.println(twice.apply(21));                  // 42

        Function<String, Integer> parseInt = Lambdas::parse;
        System.out.println(parseInt.apply("7"));              // 7
    }
}""",
   "lang": "java"},
  {"name": "The Streams API, and when a loop is clearer",
   "body": "A stream is a pipeline: a source, zero or more intermediate operations, and one terminal operation. Nothing runs until the terminal operation, which is why filter followed by findFirst can stop early while filter followed by collect cannot. Collectors cover the common reductions, and groupingBy and toMap are the two that appear in every codebase. Use a stream when the intent is a transformation or a query, and a loop when the body has side effects, needs to break in the middle, or throws a checked exception, because a lambda cannot throw one without wrapping it. A parallel stream is not a performance switch: it shares the common fork join pool, it helps only when the work is CPU bound and splits well, and it is a bug in anything that touches a database.",
   "code": r"""import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Line(String sku, int qty, long price) {}

public class Streams {
    public static void main(String[] args) {
        List<Line> lines = List.of(
            new Line("TEA-01", 2, 250),
            new Line("MUG-02", 1, 400),
            new Line("TEA-01", 1, 250));

        long total = lines.stream().mapToLong(l -> l.qty() * l.price()).sum();
        System.out.println(total);                                     // 1150

        Map<String, Integer> qtyBySku = lines.stream()
            .collect(Collectors.groupingBy(Line::sku, Collectors.summingInt(Line::qty)));
        System.out.println(qtyBySku);                                  // {MUG-02=1, TEA-01=3}

        List<String> expensive = lines.stream()
            .filter(l -> l.price() > 300)
            .map(Line::sku)
            .distinct()
            .toList();
        System.out.println(expensive);                                 // [MUG-02]

        String firstBulk = lines.stream()
            .filter(l -> l.qty() > 1)
            .map(Line::sku)
            .findFirst()
            .orElse("none");
        System.out.println(firstBulk);                                 // TEA-01
    }
}""",
   "lang": "java"},
  {"name": "Optional, and the discipline it is meant to enforce",
   "body": "Optional is a return type that says a method may produce nothing, and it is worth using for a lookup that can miss. It is not a field type, not a parameter type, and not a replacement for validation: an Optional field makes the object harder to serialise and adds an allocation to something that could simply be null. The useful methods are map, flatMap, filter, orElse, orElseGet and orElseThrow, and the difference between orElse and orElseGet is that orElse builds its argument even when the value is present. Calling get without a check is dereferencing null with more ceremony, so the discipline is to end a chain with a default or a throw that names the missing thing.",
   "code": r"""import java.util.List;
import java.util.Optional;

public class Optionals {
    static Optional<String> find(List<String> skus, String wanted) {
        return skus.stream().filter(wanted::equals).findFirst();
    }

    static String expensiveDefault() { return "built"; }

    public static void main(String[] args) {
        List<String> skus = List.of("TEA-01", "MUG-02");

        System.out.println(find(skus, "MUG-02").map(String::toLowerCase).orElse("none"));  // mug-02
        System.out.println(find(skus, "XXX").orElse("none"));                             // none

        String a = find(skus, "TEA-01").orElseGet(Optionals::expensiveDefault);
        System.out.println(a);                                                             // TEA-01

        try {
            String b = find(skus, "XXX").orElseThrow(() -> new IllegalStateException("missing sku"));
            System.out.println(b);
        } catch (IllegalStateException e) {
            System.out.println("caught: " + e.getMessage());                                // caught: missing sku
        }
    }
}""",
   "lang": "java"},
  {"name": "HashMap internals: hashing, resizing and mutable keys",
   "body": "A HashMap is an array of buckets. A key hashCode picks the bucket, equals finds the entry inside it, and a bucket that grows past a threshold is reorganised into a tree so a bad hash does not degrade every lookup into a list walk. When the map passes its load factor the array doubles and every key is redistributed, which is why a map sized for a million entries is created with that capacity rather than grown into. The contract that makes it work is that equal objects have equal hash codes, and that a key does not change while it is in the map: mutate a field the hash uses and the entry stays in the old bucket, visible to iteration and invisible to get. Concurrent writes during a resize are the other classic failure, which is what ConcurrentHashMap exists for.",
   "code": r"""import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class Maps {
    static final class Key {
        final String id;
        Key(String id) { this.id = id; }
        @Override public boolean equals(Object o) {
            return o instanceof Key k && Objects.equals(id, k.id);
        }
        @Override public int hashCode() { return Objects.hash(id); }
        @Override public String toString() { return "Key(" + id + ")"; }
    }

    public static void main(String[] args) {
        Map<Key, String> m = new HashMap<>();
        m.put(new Key("ord_1"), "first");

        System.out.println(m.get(new Key("ord_1")));    // first: equals and hashCode agree
        System.out.println(m.get("ord_1"));             // null: a String is not a Key

        // capacity, not entry count: entries / 0.75 leaves room before the first resize
        Map<String, Integer> sized = new HashMap<>(2_000_000);
        sized.put("a", 1);
        System.out.println(sized.size());               // 1

        Map<String, Integer> counts = new HashMap<>();
        for (String sku : new String[]{"a", "b", "a"}) {
            counts.merge(sku, 1, Integer::sum);
        }
        System.out.println(counts);                     // {a=2, b=1}
    }
}""",
   "lang": "java"},
  {"name": "The memory model: synchronized, volatile and atomics",
   "body": "Two threads sharing a variable need two guarantees: mutual exclusion, so a read-modify-write is atomic, and visibility, so a write in one thread is seen by another. synchronized gives both around a block, and releasing and acquiring the same monitor creates a happens-before edge. volatile gives visibility and ordering for a single read or write but not atomicity, so a volatile counter incremented with counter++ is still a lost update. AtomicInteger, AtomicLong and the LongAdder family give the atomic version without a lock, which is what a counter wants. ConcurrentHashMap locks per bucket, which is why it is the default shared map and a synchronized wrapper is the fallback for a class you did not write.",
   "code": r"""import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public class Shared {
    private int unsafe = 0;
    private int locked = 0;
    private volatile boolean ready = false;
    private final AtomicInteger atomic = new AtomicInteger();
    private final LongAdder adder = new LongAdder();

    synchronized void incrementLocked() { locked++; }

    void work() {
        unsafe++;                  // lost updates under contention
        incrementLocked();         // correct, and the monitor publishes the write
        atomic.incrementAndGet();  // correct without a lock
        adder.increment();         // correct, and cheaper when contention is high
        ready = true;              // visible to a reader, but not atomic with anything else
    }

    public static void main(String[] args) throws InterruptedException {
        Shared s = new Shared();
        Thread[] threads = new Thread[8];
        for (int i = 0; i < threads.length; i++) {
            threads[i] = new Thread(() -> { for (int j = 0; j < 10_000; j++) s.work(); });
            threads[i].start();
        }
        for (Thread t : threads) t.join();

        System.out.println("locked " + s.locked);        // 80000 on every run
        System.out.println("atomic " + s.atomic.get());  // 80000 on every run
        System.out.println("adder " + s.adder.sum());    // 80000 on every run
        System.out.println("unsafe " + s.unsafe);        // usually less than 80000
        System.out.println("ready " + s.ready);          // true
    }
}""",
   "lang": "java"},
  {"name": "CompletableFuture: composing async work with a timeout",
   "body": "A CompletableFuture is a promise you can compose: thenApply transforms a result, thenCompose chains another async call, thenCombine joins two independent ones, and exceptionally or handle deals with a failure. The first trap is the executor. A future created with supplyAsync and no executor runs on the common fork join pool, which parallel streams also use, so one blocking call there starves both. The second trap is that a chain nobody joins loses its exception: a fire-and-forget pipeline fails silently. Timeouts belong in the design rather than the incident review, because orTimeout turns a hang into a failure with a handler.",
   "code": r"""import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class Futures {
    static long price(String sku) { sleep(100); return sku.equals("TEA-01") ? 250 : 400; }
    static long tax(long amount) { return Math.round(amount * 0.18); }

    static void sleep(long ms) {
        try { Thread.sleep(ms); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        CompletableFuture<Long> a = CompletableFuture.supplyAsync(() -> price("TEA-01"), pool);
        CompletableFuture<Long> b = CompletableFuture.supplyAsync(() -> price("MUG-02"), pool);

        CompletableFuture<Long> total = a.thenCombine(b, Long::sum)
            .thenApply(Futures::tax)
            .orTimeout(2, TimeUnit.SECONDS)
            .exceptionally(e -> -1L);

        System.out.println(total.join());   // 117: (250 + 400) * 0.18, rounded

        pool.shutdown();
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) pool.shutdownNow();
    }
}""",
   "lang": "java"},
  {"name": "java.time: which type means what",
   "body": "java.time replaced Date and Calendar with immutable, thread-safe types, and the thing to get right is which type means what. Instant is a point on the timeline in UTC. LocalDate is a date with no zone, for a birthday or a billing day. LocalDateTime is a date and a time with no zone, which is almost never right for a business event, because two machines in different zones disagree about when it happened. ZonedDateTime is an instant in a named zone, which is what a schedule that must respect daylight saving needs. Duration is a length in seconds and nanos, Period is a length in calendar units, and mixing them is how a month becomes thirty days.",
   "code": r"""import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;

public class Times {
    public static void main(String[] args) {
        Instant start = Instant.parse("2026-01-31T23:59:00Z");
        Instant end = start.plus(Duration.ofMinutes(90));
        System.out.println(Duration.between(start, end).toMinutes());   // 90

        ZonedDateTime mumbai = end.atZone(ZoneId.of("Asia/Kolkata"));
        System.out.println(mumbai.toLocalDate());                        // 2026-02-01
        System.out.println(mumbai.format(DateTimeFormatter.ISO_OFFSET_DATE_TIME));

        LocalDate billingDay = LocalDate.parse("2026-02-01");
        System.out.println(billingDay.plusMonths(1).lengthOfMonth());    // 28

        Instant now = Instant.parse("2026-01-01T20:00:00Z");
        System.out.println(now.atZone(ZoneId.of("Asia/Kolkata")).toLocalDate());         // 2026-01-02
        System.out.println(now.atZone(ZoneId.of("America/Los_Angeles")).toLocalDate());  // 2026-01-01
    }
}""",
   "lang": "java"},
  {"name": "Money: BigDecimal, scale and rounding",
   "body": "A double cannot represent 0.1 exactly, so a total built from doubles drifts and a comparison against a literal fails. For money use BigDecimal built from a String, or a long of minor units such as paise; never new BigDecimal(0.1), which copies the binary error into the decimal. Scale and rounding mode are part of the answer rather than details: setScale(2, RoundingMode.HALF_UP) for display, and decide once, in one place, whether you round per line or on the total, because the two give different answers. equals on BigDecimal compares scale as well as value, so 1.0 is not equal to 1.00, and compareTo is the method for a numeric comparison. BigDecimal is immutable, which is why it is safe to share.",
   "code": r"""import java.math.BigDecimal;
import java.math.RoundingMode;

public class Money {
    public static void main(String[] args) {
        System.out.println(0.1 + 0.2);                                   // 0.30000000000000004

        BigDecimal price = new BigDecimal("250.00");
        BigDecimal qty = new BigDecimal("3");
        BigDecimal total = price.multiply(qty);

        System.out.println(total);                                       // 750.00
        System.out.println(total.setScale(1, RoundingMode.HALF_UP));      // 750.0

        BigDecimal gst = total.multiply(new BigDecimal("0.18"));
        System.out.println(gst);                                         // 135.0000
        System.out.println(gst.setScale(2, RoundingMode.HALF_UP));        // 135.00

        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");
        System.out.println(a.equals(b));       // false: scale is part of equals
        System.out.println(a.compareTo(b));    // 0: the same number

        System.out.println(new BigDecimal(0.1));
        // 0.1000000000000000055511151231257827021181583404541015625
    }
}""",
   "lang": "java"},
  {"name": "JDBC, connection pools and transactions",
   "body": "JDBC is a small API: a DataSource gives a Connection, a PreparedStatement binds parameters, and a ResultSet walks rows. Always bind parameters rather than concatenating, because a bound parameter cannot become SQL and a concatenated one can. A connection is expensive and pooled, so the pool size is a hard limit on concurrency, and a connection held across a network call is one nobody else can use. Autocommit is on by default, which makes every statement its own transaction; an operation that writes two tables needs autocommit off, one commit at the end, and a rollback on the way out. Isolation level decides which anomalies you can see, and it is a property of the connection, so it is set before the transaction begins.",
   "code": r"""import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class Orders {
    private final DataSource ds;

    public Orders(DataSource ds) { this.ds = ds; }

    long totalFor(String orderId) throws SQLException {
        String sql = "select sum(qty * price) from order_line where order_id = ?";
        try (Connection c = ds.getConnection();
             PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setString(1, orderId);                  // bound, never concatenated
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getLong(1) : 0L;
            }
        }
    }

    void place(String orderId, String sku, int qty, long price) throws SQLException {
        try (Connection c = ds.getConnection()) {
            boolean auto = c.getAutoCommit();
            c.setAutoCommit(false);
            try (PreparedStatement head = c.prepareStatement(
                     "insert into orders (id, status) values (?, 'NEW')");
                 PreparedStatement line = c.prepareStatement(
                     "insert into order_line (order_id, sku, qty, price) values (?, ?, ?, ?)")) {
                head.setString(1, orderId);
                head.executeUpdate();
                line.setString(1, orderId);
                line.setString(2, sku);
                line.setInt(3, qty);
                line.setLong(4, price);
                line.executeUpdate();
                c.commit();
            } catch (SQLException e) {
                c.rollback();
                throw e;
            } finally {
                c.setAutoCommit(auto);
            }
        }
    }
}""",
   "lang": "java"},
  {"name": "Immutability, defensive copies and unmodifiable views",
   "body": "An immutable object is one whose state cannot change after construction, and it is the cheapest thread safety there is: no locks, no visibility rules, safe to share and safe to cache. Getting there takes more than final fields. A final field holding a list still lets the caller mutate the list, so the constructor copies it in and the getter copies it out, or the field holds an unmodifiable copy nobody else has. A final field holding a mutable object has the same problem one level down. A record gives the fields and the accessors, and its compact constructor is where the copies belong. The rule worth keeping is that an object shared between threads with no synchronisation is either immutable or a bug waiting for a load spike.",
   "code": r"""import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public record Order(String id, List<String> lines, Map<String, Long> prices) {
    public Order {
        lines = List.copyOf(lines);        // copy in, and copyOf is unmodifiable
        prices = Map.copyOf(prices);
        if (id == null || id.isBlank()) throw new IllegalArgumentException("id is required");
    }

    public static void main(String[] args) {
        List<String> mutable = new ArrayList<>();
        mutable.add("TEA-01");

        Order o = new Order("ord_1", mutable, Map.of("TEA-01", 250L));
        mutable.add("MUG-02");             // does not affect the order

        System.out.println(o.lines());     // [TEA-01]
        try {
            o.lines().add("MUG-02");
        } catch (UnsupportedOperationException e) {
            System.out.println("unmodifiable");
        }
        System.out.println(o.equals(new Order("ord_1", List.of("TEA-01"), Map.of("TEA-01", 250L))));  // true
    }
}""",
   "lang": "java"},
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
  {"title": "Doing money in a double",
   "wrong": """double total = price * qty;  // 0.1 + 0.2 is not 0.3""",
   "right": """BigDecimal total = price.multiply(qty).setScale(2, RoundingMode.HALF_UP);""",
   "why": "A double cannot represent most decimal fractions, so the error is small, systematic and grows with the number of rows, and a comparison against a literal fails. You catch it as an invoice one paisa off, and the fix is BigDecimal from a String or a long of minor units, with the rounding mode written down."},
  {"title": "Returning the internal list from a getter",
   "wrong": """public List<String> lines() { return this.lines; }""",
   "right": """public List<String> lines() { return List.copyOf(this.lines); }""",
   "why": "The caller mutates the object state and every other reader sees it, which turns an immutable class into a shared mutable one with extra steps. You catch it with a test that adds to the returned list and asserts the object did not change."},
  {"title": "Building a string with += inside a loop",
   "wrong": """for (String s : rows) out += s + ",";""",
   "right": """StringBuilder sb = new StringBuilder(); for (String s : rows) sb.append(s).append(',');""",
   "why": "Each iteration allocates a new string and copies every character so far, which is quadratic work hiding behind one character of syntax. You catch it in a profile where a formatting method is hot, and the fix is a builder or a join."},
  {"title": "Swallowing InterruptedException",
   "wrong": """try { Thread.sleep(100); } catch (InterruptedException e) { }""",
   "right": """catch (InterruptedException e) { Thread.currentThread().interrupt(); return; }""",
   "why": "The interrupt is a request to stop, and clearing it without restoring the flag means the caller can no longer see it and shutdown hangs. You catch it in review, because the code compiles, the tests pass and the process only fails to stop in production."},
  {"title": "Calling Optional.get without a check",
   "wrong": """String sku = find(id).get();""",
   "right": """String sku = find(id).orElseThrow(() -> new NoSuchElementException("sku " + id));""",
   "why": "A NoSuchElementException with no context is the same as a NullPointerException, so the Optional added ceremony without adding information. You catch it by ending every chain with a default or a throw that names the missing value."},
  {"title": "Building a result with forEach instead of collect",
   "wrong": """List<String> out = new ArrayList<>(); stream.forEach(s -> out.add(s));""",
   "right": """List<String> out = stream.toList();""",
   "why": "It mutates shared state from inside a pipeline, which breaks the moment the stream is parallel and reads as a loop wearing a stream costume. You catch it by treating a lambda that writes to something outside it as a signal to use collect or a plain loop."},
  {"title": "Using a parallel stream for IO",
   "wrong": """list.parallelStream().map(this::fetchFromApi).toList();""",
   "right": """a bounded executor with explicit pool size, timeouts and backpressure""",
   "why": "Parallel streams run on the common fork join pool, so blocking calls there starve every other parallel stream in the process. You catch it as unrelated CPU work slowing down under load, and the fix is a pool sized for the dependency rather than the CPU count."},
  {"title": "Using a mutable object as a HashMap key",
   "wrong": """map.put(order, total); order.setId(\"ord_2\");""",
   "right": """an immutable key, or a String id as the key""",
   "why": "The hash changes after insertion, so the entry sits in a bucket that get no longer looks in and only iteration finds it. You catch it as a map that grows while lookups miss, and the fix is a key whose fields are final."},
  {"title": "A volatile counter",
   "wrong": """volatile int n; n++;""",
   "right": """AtomicInteger n; n.incrementAndGet();""",
   "why": "volatile gives visibility but increment is a read, an add and a write, so two threads lose each other's update. You catch it with a test that starts eight threads and asserts the final count, which is the only way the bug shows up before production."},
  {"title": "Storing LocalDateTime for an event that happened",
   "wrong": """LocalDateTime createdAt = LocalDateTime.now();""",
   "right": """Instant createdAt = Instant.now();""",
   "why": "A LocalDateTime has no zone, so the same value means different instants to a server and a reader, and the ordering breaks across regions. You catch it when two events sort in the wrong order, and the fix is Instant for a moment and ZonedDateTime for a schedule."},
  {"title": "Holding a connection across a network call",
   "wrong": """try (Connection c = ds.getConnection()) { callPaymentApi(); write(c); }""",
   "right": """call the API first, then take a connection for the write""",
   "why": "The pool has a fixed size, so every request waiting on the remote service holds a connection and the pool empties for work that needs no database at all. You catch it as latency that collapses at a concurrency the pool size explains, and the fix is to shorten the window a connection is held."},
  {"title": "Autocommit on for a two-table write",
   "wrong": """insert the order, then insert the lines, with autocommit on""",
   "right": """autocommit off, both statements, one commit, rollback on failure""",
   "why": "A failure between the two leaves an order with no lines that every downstream job has to tolerate. You catch it by killing the process between the statements in a test, and the fix is a transaction whose boundary is the business operation."},
  {"title": "A fire-and-forget CompletableFuture",
   "wrong": """CompletableFuture.runAsync(() -> charge(order));  // nobody joins, nobody handles""",
   "right": """keep the future, join it with a timeout, and handle the exception""",
   "why": "The failure goes to a completion exception nobody reads, so a charge that never happened looks like a charge that did. You catch it by giving every async pipeline an owner that joins it or an exceptionally block that records the failure."},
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
  {"q": "String, StringBuilder or StringBuffer: what is the difference and when does it matter?",
   "a": "String is immutable, so concatenation allocates a new object and copies the characters. StringBuilder is a mutable buffer and is the right tool for a loop. StringBuffer is the same API with synchronized methods, which costs throughput and is rarely needed now that a builder can be local to a method. The compiler already turns a single concatenation expression into a builder, so the only case that matters is a loop."},
  {"q": "When is an abstract class the right choice over an interface?",
   "a": "When subclasses genuinely share state and a template method, such as a base pricing class holding a validated map. An interface is the default because a class can implement many and a consumer can depend on the contract. A default method is the middle ground for behaviour that can be derived, and its cost is behaviour a class inherits without noticing."},
  {"q": "What does a sealed interface buy you?",
   "a": "A closed set of implementations that the compiler knows about, so a switch over them is exhaustive and a new case becomes a compile error rather than a runtime surprise. It is how a domain event hierarchy stays honest across modules, and it pairs with records so each case is a small immutable carrier."},
  {"q": "What is the difference between map and flatMap on a stream?",
   "a": "map transforms one value into one value, so a function returning a list gives a stream of lists. flatMap transforms one value into a stream and flattens the result, which is what you want when each element expands into several. On Optional the same distinction applies, and flatMap is how you avoid an Optional of an Optional."},
  {"q": "When would you not use a parallel stream?",
   "a": "When the work is IO bound, when the source splits badly, when the operation mutates shared state, or when it runs inside a request that already uses the common pool. It shares that pool with everything else in the process, so blocking calls there starve unrelated work. For IO I use a bounded executor with timeouts instead."},
  {"q": "What is Optional for, and where does it not belong?",
   "a": "It is a return type for a lookup that can legitimately find nothing, and it forces the caller to decide what happens. It does not belong in fields, parameters or collections, where it adds allocation and serialisation problems. A chain should end in orElse, orElseGet or orElseThrow, and get without a check is just null with a longer name."},
  {"q": "How does a HashMap find a key, and what breaks if hashCode changes?",
   "a": "hashCode picks a bucket, equals finds the entry in it, and a long bucket is reorganised into a tree so a poor hash degrades less. If a key changes a field its hash depends on after insertion, the entry stays in the old bucket, so get misses and only iteration finds it. Equal objects must have equal hash codes, and keys must be immutable in the fields that matter."},
  {"q": "What does volatile guarantee, and what does it not?",
   "a": "Visibility and ordering for a single read or write: a write is seen by the next read, and surrounding operations are not reordered across it. It does not make a compound operation atomic, so incrementing a volatile int loses updates. For a counter I use AtomicInteger or LongAdder, and for a block of related writes I use synchronized."},
  {"q": "What is a happens-before relationship?",
   "a": "A guarantee that everything a thread did before one action is visible to a thread after the corresponding action. Releasing and acquiring the same monitor creates it, a volatile write and a later read of that field creates it, and starting or joining a thread creates it. Without one, a thread may see a stale value indefinitely, which is why unsynchronised sharing is a bug even when it usually works."},
  {"q": "How do you run two calls in parallel and combine them, with a timeout?",
   "a": "Two supplyAsync calls on a bounded executor, thenCombine to join the results, thenApply to transform, and orTimeout with an exceptionally handler so a hang becomes a value or an error the caller can act on. The executor matters: without one the work lands on the common pool and competes with parallel streams."},
  {"q": "Instant, LocalDateTime or ZonedDateTime: which do you store for an event?",
   "a": "Instant, because an event happened at a point in time and the zone is a presentation concern. LocalDate is for a date without a time, such as a billing day. LocalDateTime has neither a zone nor an instant, so storing one for an event means two readers can disagree about when it happened."},
  {"q": "How do you represent money, and where do you round?",
   "a": "BigDecimal built from a String, or a long of minor units such as paise. Scale and rounding mode are explicit, and the decision about rounding per line versus on the total is made once and written down, because they give different answers. I never build a BigDecimal from a double, since that copies the binary error in."},
  {"q": "What does a connection pool size limit, and why is holding a connection during a network call bad?",
   "a": "It limits concurrent database work, so it is a throughput decision rather than a tuning detail. A connection held while waiting on a remote service is unavailable to requests that only need the database, so latency collapses at a concurrency the pool size explains. I shorten the window a connection is held rather than growing the pool."},
  {"q": "What makes an object immutable in Java, and why does it matter for threads?",
   "a": "Final fields, no setters, defensive copies of mutable inputs and outputs, and no leaking of internal references. It matters because an immutable object is safely shareable with no synchronisation, which removes a whole class of visibility bugs. A record gets you the fields, and the compact constructor is where the copies go."},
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
 "practical", "system design", "practical", "practical", "practical",
 "fundamentals", "debugging", "debugging", "practical", "practical",
 "practical", "system design", "fundamentals", "practical",
]

DIAGRAMS = {
 "concept": {
  'Compiled once, run anywhere: the JVM': {
   "svg": chain([{'t': 'src/Main.java', 's': 'the only file a human writes; plain text, no runtime', 'f': "fails here: a stale build directory means you run yesterday's class and debug code you no longer have"}, {'t': 'javac, from the JDK', 's': 'type checks the whole file and writes one .class per type', 'f': 'fails here: a compile error, or class file version 65 that a Java 17 JVM refuses to load'}, {'t': 'app.jar and the classpath', 's': 'a zip of classes plus a Main-Class entry, resolved in order', 'f': 'fails here: two versions of one library, and the first on the classpath wins silently'}, {'t': 'Class loader', 's': 'finds, verifies and links each class the first time it is used', 'f': 'fails here: ClassNotFoundException on the first request that needs it, not at startup'}, {'t': 'Interpreter, then JIT', 's': 'runs bytecode, compiles hot methods to native code for this CPU', 'f': 'fails here: the first ten thousand calls are slow, so a cold pod looks like a slow pod'}, {'t': 'The process', 's': 'owns the heap, the threads, the file descriptors and the flags', 'f': 'fails here: flags sized for the host, in a container with half the memory'}]),
   "caption": 'Six boxes between a text file and a running service, and the failure each one produces.',
   "steps": steps(('src/Main.java', 'holds the source you edit, and nothing else: it is not what runs', 'text, read once by the compiler', 'a build that skips a directory leaves an old class in place, so the bug you are reading about was fixed an hour ago'), ('javac', 'checks types across the whole compilation unit and emits bytecode with a version number', 'one .class file per type, inside a directory tree that mirrors the package', 'a jar built with a newer JDK than the runtime gives UnsupportedClassVersionError before main runs, and the fix is the toolchain, not the code'), ('The jar and classpath', 'package the classes and name the entry point, in an order that decides conflicts', 'a flat namespace where the first match wins', 'a duplicate library means the wrong method signature at runtime, which is NoSuchMethodError, and it depends on packaging order so it can appear in one environment only'), ('Class loader', 'loads lazily, verifies bytecode, and links references on first use', 'a Class object, then static initialisers', 'a missing class fails at the first request that touches it, so a broken deploy looks healthy until traffic arrives'), ('Interpreter and JIT', 'interpret the cold path, then compile hot methods with tiered compilation', 'native code, with deoptimisation when assumptions break', 'warmup means the first minute of a new pod is slow: autoscaling on p99 without a warmup or a readiness delay causes a restart loop'), ('The process', 'allocates a heap, starts GC threads, opens sockets, honours its flags', 'nothing further: this is where it either serves or dies', 'a heap flag larger than the container limit means the kernel kills it with exit code 137 and no dump, which reads as a random restart')),
  },
  'The heap, the GC, and the OOM that looks like a leak': {
   "svg": chain([{'t': 'Allocation', 's': 'new objects go to Eden, a pointer bump, almost free', 'f': 'fails here: a high allocation rate fills Eden every few seconds and GC runs constantly'}, {'t': 'Young collection', 's': 'live objects are copied to a survivor space, Eden is cleared', 'f': 'fails here: large short-lived buffers promote early and skip the cheap path'}, {'t': 'Survivor spaces', 's': 'objects that survive a set number of collections are promoted', 'f': 'fails here: request scoped caches survive long enough to be promoted on every cycle'}, {'t': 'Old generation', 's': 'G1 collects the regions with the most garbage first, aiming at a pause target', 'f': 'fails here: old gen fills and mixed collections get longer and more frequent'}, {'t': 'Full collection', 's': 'stop the world, compact, then try to continue', 'f': 'fails here: the live set does not shrink, so the next allocation throws OutOfMemoryError'}, {'t': 'Exit or dump', 's': 'with the dump flags on, the heap is written before the process ends', 'f': 'fails here: the dump path is inside the container, and the pod is deleted before anyone copies it'}]),
   "caption": 'Where an object goes, and the six points where a service that looks fine runs out of memory.',
   "steps": steps(('Allocation', 'reserves space in Eden for every new object and array, and does nothing else', 'a reference, and an occupied slot in Eden', 'allocating a 200MB array per request fills Eden immediately, so the collector runs on every request and throughput collapses'), ('Young collection', 'copies the live minority out of Eden and clears the rest, which is why young pauses are short', 'surviving objects into a survivor space, plus updated references', 'a high promotion rate turns cheap young collections into expensive old ones, and the GC log shows it as old gen growth'), ('Survivor spaces', 'age survivors and decide promotion, with a tenuring threshold you can tune', 'objects moved to the old generation', 'a per-request cache that lives for a few seconds is still long enough to be promoted, so garbage ends up in the expensive region'), ('Old generation', 'collects garbage-first regions to hit the pause target, which is a goal rather than a guarantee', 'freed regions, returned to the free list', 'when the allocation rate outpaces collection, mixed collections run back to back and the pause target is missed for minutes'), ('Full collection', 'compacts the heap and gives the application one more chance to run', 'a heap with room, or an immediate failure', 'a leak means the live set is unchanged after a full collection, so the next allocation throws and the stack trace names an allocation site, not the cause'), ('Exit or dump', 'writes a heap dump if configured, then terminates with a non-zero code', 'an hprof file on disk, which is the only evidence of what was retained', 'a dump written to the container filesystem disappears with the pod, so the path must be a mounted volume and the flag must be set before the incident')),
  },
 },
 "company": {},
}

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
