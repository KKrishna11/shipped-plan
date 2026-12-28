# -*- coding: utf-8 -*-
"""Deep page: Java mechanics."""

PAGE = {
 "title": "Java mechanics",
 "standfirst": "Twelve mechanics a mid-level Java interview keeps coming back to: the string pool, autoboxing, default methods, lambdas, streams, Optional, comparator contracts, initialisation order, defensive copies, HashMap internals, visibility and records, each with a sample and the question behind it.",
 "what": {
  "plain": "The Java page covers the JVM, primitives, classes and records, collections, generics, exceptions, threads and the heap. This page goes one level down into the mechanics that decide whether code is correct: what `==` does to a boxed value, when a lambda can capture a variable, what a stream does before a terminal operation, why a comparator can throw at runtime on one machine and not another, and why a `final` field is not the same as an immutable object.",
  "picture": "A report sorts fine on a developer's laptop and throws `IllegalArgumentException: Comparison method violates its general contract!` on the production data set. The comparator subtracts two integers that overflow, and the sort algorithm only notices when the list is large enough to take the merge path that checks.",
  "aside": "The samples are written for Java 17 and traced by hand. Records and `instanceof` patterns are standard from 16, sealed types from 17, and pattern matching in `switch` is still a preview feature in 17, so it does not appear here.",
 },
 "why": {
  "problem": "Java is verbose enough that most of it is explicit, and the parts that are not are where interviews live. Autoboxing hides an object allocation and a null pointer. A lambda hides a captured value. A stream hides when the work runs. `final` hides a mutable list. Each of these is a bug you cannot explain without the mechanism, and each one appears in code review as a comment someone has learned by being burned.",
  "before": "Before Java 8 there were no lambdas, no streams and no default methods, so an interface change broke every implementor and every callback was an anonymous class. Before records, a value type was forty lines of getters, `equals`, `hashCode` and `toString` that someone always got slightly wrong. The mechanics did not change; the syntax got shorter, which is exactly why the mechanics are worth knowing now.",
  "aside": "The trap is that the compiler accepts almost all of it. `==` on two strings compiles, a mutable key compiles, a stream with no terminal operation compiles and does nothing. The language gives you a type system, not a correctness system.",
 },
 "concepts": [
  {"name": "Strings, the pool and StringBuilder",
   "body": "A string literal lives in the constant pool, so two identical literals are the same object. `new String(\"x\")` always makes a new one, and `intern()` looks the value up in the pool and returns the pooled instance. A string is immutable, so every `+` builds a new object: fine for one line, quadratic for a loop, because each iteration copies everything so far. `StringBuilder` appends into one growable array, and the compiler turns a single concatenation expression into one `StringBuilder` already, which is why the loop is the case that matters. The pool is also why `==` on strings is a bug: it compares identity, and identity depends on how the string was made.",
   "lang": "java",
   "code": """public class Strings {
    public static void main(String[] args) {
        String a = "hello";
        String b = "hello";
        String c = new String("hello");

        System.out.println(a == b);          // true, both from the pool
        System.out.println(a == c);          // false, a new object
        System.out.println(a.equals(c));     // true, same characters
        System.out.println(a == c.intern()); // true, intern returns the pooled instance

        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 3; i++) {
            sb.append(i).append(',');
        }
        System.out.println(sb);              // 0,1,2,

        String joined = String.join("-", "a", "b", "c");
        System.out.println(joined);          // a-b-c

        System.out.println("  pad  ".strip());      // pad
        System.out.println("a,b,,c".split(",").length);  // 4, trailing empties dropped
        System.out.println("a,b,,c".split(",", -1).length); // 5, keep them
    }
}"""},
  {"name": "Autoboxing, the cache and the unboxing null",
   "body": "An `int` and an `Integer` are different things and Java converts between them without asking. Boxing allocates an object, and the language caches the ones from -128 to 127, so two boxed 100s are the same object while two boxed 1000s are not. That makes `==` on boxed values pass in a test with small numbers and fail with real ones, and it makes `==` on boxed values a code review comment every time. Unboxing has a worse failure: an `Integer` that is null becomes an `int` and throws a `NullPointerException` at the point of the conversion, which is often a line that does not mention null at all. Use `Integer` only where null has meaning, compare with `equals` or by unboxing both sides, and prefer primitives inside a method.",
   "lang": "java",
   "code": """public class Boxing {
    public static void main(String[] args) {
        Integer small1 = 127;
        Integer small2 = 127;
        System.out.println(small1 == small2);      // true, cached

        Integer big1 = 1000;
        Integer big2 = 1000;
        System.out.println(big1 == big2);          // false, two objects
        System.out.println(big1.equals(big2));     // true

        Integer missing = null;
        try {
            int value = missing;                   // unboxing a null
            System.out.println(value);
        } catch (NullPointerException e) {
            System.out.println("NullPointerException on unboxing");
        }

        Integer total = 0;
        for (Integer n : new Integer[] {1, 2, 3}) {
            total += n;                            // unbox, add, box again
        }
        System.out.println(total);                 // 6
    }
}"""},
  {"name": "Interfaces with default and static methods",
   "body": "An interface can now carry method bodies: `default` methods are inherited by every implementor, and `static` methods belong to the interface itself and are called on it, not on an instance. That is what let Java 8 add `stream()` and `forEach()` to `Collection` without breaking every class that implements it. Two interfaces with the same default method are a compile error in the class that implements both, and the class has to override it and say which one it means with `Interface.super.method()`. Private methods in an interface (Java 9) exist so two defaults can share code without making that code part of the API.",
   "lang": "java",
   "code": """interface Shape {
    double area();

    default String describe() {
        return getClass().getSimpleName() + " with area " + String.format("%.2f", area());
    }

    static Shape unitSquare() {
        return () -> 1.0;
    }

    private String tag() {
        return "[" + getClass().getSimpleName() + "]";
    }

    default String tagged() {
        return tag() + " " + describe();
    }
}

interface Named {
    default String describe() {
        return "named";
    }
}

class Square implements Shape {
    private final double side;

    Square(double side) {
        this.side = side;
    }

    public double area() {
        return side * side;
    }
}

class Both implements Shape, Named {
    public double area() {
        return 0;
    }

    public String describe() {
        return Shape.super.describe() + " / " + Named.super.describe();
    }
}

public class Interfaces {
    public static void main(String[] args) {
        Square s = new Square(3);
        System.out.println(s.describe());          // Square with area 9.00
        System.out.println(s.tagged());            // [Square] Square with area 9.00
        System.out.println(Shape.unitSquare().area());  // 1.0
        System.out.println(new Both().describe()); // Both with area 0.00 / named
    }
}"""},
  {"name": "Lambdas, effectively final and method references",
   "body": "A lambda is an implementation of a functional interface, a single abstract method, and it compiles to an invokedynamic call site rather than an anonymous class file. It can read a local variable only if that variable is effectively final, because the lambda may run long after the method returned and the language refuses to guess what the value should be. A field has no such rule, which is why a counter in a lambda is usually a field or an `AtomicInteger`. A method reference is the same thing written shorter: `String::toUpperCase` for a function, `System.out::println` for a consumer, `String::new` for a constructor. The three shapes that matter are `Function`, `Consumer` and `Supplier`, and a lambda that needs a `throws` has to use an interface that declares it.",
   "lang": "java",
   "code": """import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.Supplier;

public class Lambdas {
    public static void main(String[] args) {
        int base = 10;                       // effectively final, so it can be captured
        Function<Integer, Integer> add = n -> n + base;
        System.out.println(add.apply(5));    // 15

        Consumer<String> print = System.out::println;
        print.accept("hello");               // hello

        Supplier<List<String>> factory = ArrayList::new;
        List<String> list = factory.get();
        list.add("a");
        System.out.println(list);            // [a]

        List<String> names = List.of("asha", "ravi");
        names.stream().map(String::toUpperCase).forEach(print);   // ASHA, RAVI

        int[] counter = {0};                 // an array is a mutable holder
        Runnable r = () -> counter[0]++;
        r.run();
        r.run();
        System.out.println(counter[0]);      // 2
    }
}"""},
  {"name": "Streams: laziness, terminals and collectors",
   "body": "A stream pipeline does nothing until a terminal operation runs. `filter`, `map`, `sorted` and `peek` are intermediate and return a new stream; `collect`, `forEach`, `count`, `reduce` and `findFirst` are terminal and pull the elements through. That is why a `peek` with no terminal after it prints nothing, and why a `map` that throws only throws when the pipeline is consumed. A stream is single use: storing one in a field and running two terminals on it throws `IllegalStateException`. `Collectors` is where the useful work is: `toList`, `groupingBy` with a counting or mapping downstream, `joining`, `partitioningBy`. A parallel stream splits the work across the common pool and only pays when the per-element work is substantial and the source splits cheaply.",
   "lang": "java",
   "code": """import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class Streams {
    record Order(String customer, int total) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("asha", 900),
                new Order("ravi", 400),
                new Order("asha", 1200));

        long big = orders.stream()
                .filter(o -> o.total() > 500)
                .count();
        System.out.println(big);                       // 2

        int sum = orders.stream()
                .mapToInt(Order::total)
                .sum();
        System.out.println(sum);                       // 2500

        Map<String, Integer> byCustomer = orders.stream()
                .collect(Collectors.groupingBy(Order::customer, Collectors.summingInt(Order::total)));
        System.out.println(byCustomer.get("asha"));    // 2100
        System.out.println(byCustomer.get("ravi"));    // 400

        String names = orders.stream()
                .map(Order::customer)
                .distinct()
                .sorted()
                .collect(Collectors.joining(", "));
        System.out.println(names);                     // asha, ravi

        var stream = orders.stream().filter(o -> o.total() > 0);
        System.out.println(stream.count());            // 3
        try {
            stream.count();
        } catch (IllegalStateException e) {
            System.out.println("stream already consumed");
        }
    }
}"""},
  {"name": "Optional, and the three ways it is misused",
   "body": "`Optional` is a return type that says a value may be absent, so the caller has to decide what to do about it. It is not a field type, not a parameter type and not a replacement for null everywhere, because it is an object with a value inside and it allocates. The three misuses are `get()` without a check, which throws `NoSuchElementException` and is exactly the null problem with a different name; `Optional.of(null)`, which throws immediately, where `ofNullable` was meant; and `ifPresent` where a value is needed, which forces a side effect and a mutable holder. `map`, `filter`, `orElse`, `orElseGet` and `orElseThrow` are the methods that make it worth the type: `orElseGet` takes a supplier and only runs it when the value is absent, which matters when the default is expensive.",
   "lang": "java",
   "code": """import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;

public class Optionals {
    static Optional<String> find(List<String> names, String target) {
        return names.stream().filter(target::equals).findFirst();
    }

    public static void main(String[] args) {
        List<String> names = List.of("asha", "ravi");

        System.out.println(find(names, "asha").map(String::length).orElse(0));   // 4
        System.out.println(find(names, "meera").map(String::length).orElse(0));  // 0
        System.out.println(find(names, "meera").orElse("nobody"));               // nobody
        System.out.println(find(names, "meera").isPresent());                    // false

        try {
            find(names, "meera").get();
        } catch (NoSuchElementException e) {
            System.out.println("NoSuchElementException from get()");
        }

        try {
            Optional.of(null);
        } catch (NullPointerException e) {
            System.out.println("of(null) throws, ofNullable does not");
        }
        System.out.println(Optional.ofNullable(null).isEmpty());                 // true

        System.out.println(find(names, "meera").orElseGet(() -> expensive()));   // computed
        System.out.println(find(names, "asha").orElseGet(() -> expensive()));    // asha, supplier never runs
    }

    static String expensive() {
        System.out.println("computed");
        return "fallback";
    }
}"""},
  {"name": "Comparable, Comparator and the sort contract",
   "body": "`Comparable` is the natural order a type carries, `compareTo`, and `Comparator` is an order imposed from outside. `Comparator.comparing`, `thenComparing`, `reversed` and `nullsFirst` compose them, which replaced most hand-written comparator classes. The contract is a total order: if `a < b` and `b < c` then `a < c`, and `compare(a, b) == -compare(b, a)`. Break it and `Collections.sort` throws `IllegalArgumentException: Comparison method violates its general contract`, but only on lists big enough to take the merge path that checks, which is why it passes in a unit test. The other classic is `(a, b) -> a - b` on ints, which overflows for large values and silently inverts the order, and `Integer.compare` is the fix.",
   "lang": "java",
   "code": """import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class Sorting {
    record Row(String name, int qty) {}

    public static void main(String[] args) {
        List<Row> rows = new ArrayList<>(List.of(
                new Row("pen", 2), new Row("book", 1), new Row("bag", 2)));

        rows.sort(Comparator.comparingInt(Row::qty).thenComparing(Row::name));
        System.out.println(rows);        // [Row[name=book, qty=1], Row[name=bag, qty=2], Row[name=pen, qty=2]]

        rows.sort(Comparator.comparingInt(Row::qty).reversed().thenComparing(Row::name));
        System.out.println(rows);        // [Row[name=bag, qty=2], Row[name=pen, qty=2], Row[name=book, qty=1]]

        int big = Integer.MAX_VALUE;
        int small = -1;
        System.out.println(big - small);                 // -2147483648, overflow
        System.out.println(Integer.compare(big, small)); // 1, the correct answer

        List<Integer> nums = new ArrayList<>(List.of(3, 1, 2));
        nums.sort(Comparator.naturalOrder());
        System.out.println(nums);        // [1, 2, 3]
        nums.sort(Comparator.reverseOrder());
        System.out.println(nums);        // [3, 2, 1]
    }
}"""},
  {"name": "Initialisation order",
   "body": "Static initialisers run once, when the class is first used, and a subclass is initialised only after its superclass. Instance initialisers and field initialisers run in the order they appear, before the constructor body, and after the superclass constructor returns. So the order for `new Child()` is: parent static block, child static block, parent field and instance initialisers, parent constructor, child field and instance initialisers, child constructor. The detail that produces bugs is that a parent constructor runs before the child's fields are initialised, so a method called from the parent constructor can see null or zero in the child. This is why a constructor should not call an overridable method.",
   "lang": "java",
   "code": """class Parent {
    static { System.out.println("1 parent static"); }
    { System.out.println("3 parent instance"); }
    Parent() { System.out.println("4 parent constructor"); }
}

class Child extends Parent {
    static { System.out.println("2 child static"); }
    { System.out.println("5 child instance"); }
    Child() { System.out.println("6 child constructor"); }
}

public class InitOrder {
    public static void main(String[] args) {
        System.out.println("before new");
        new Child();
        System.out.println("after new");
    }
}
// before new
// 1 parent static
// 2 child static
// 3 parent instance
// 4 parent constructor
// 5 child instance
// 6 child constructor
// after new"""},
  {"name": "Immutability and defensive copies",
   "body": "A `final` field cannot be reassigned, which is not the same as an immutable object: a final `List` field can still be added to. Real immutability means no way to change the state after construction, which takes three things: final fields, no setters, and a copy on the way in and on the way out. `List.copyOf` returns an unmodifiable copy, so a caller's later change to the original list cannot reach the object. `Collections.unmodifiableList` returns a view over the same list, so a change through the original is still visible, which is the difference that matters. A getter that returns the internal list undoes all of it, which is why the getter is the line reviewers look at.",
   "lang": "java",
   "code": """import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class Basket {
    private final long paise;
    private final List<String> items;

    Basket(long paise, List<String> items) {
        this.paise = paise;
        this.items = List.copyOf(items);        // copy, and unmodifiable
    }

    long paise() { return paise; }
    List<String> items() { return items; }      // safe, because it cannot be changed
}

public class Immutability {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("pen"));
        Basket basket = new Basket(2000, source);
        source.add("book");
        System.out.println(basket.items());     // [pen], the copy was taken at construction

        try {
            basket.items().add("bag");
        } catch (UnsupportedOperationException e) {
            System.out.println("unmodifiable");
        }

        List<String> live = new ArrayList<>(List.of("pen"));
        List<String> view = Collections.unmodifiableList(live);
        live.add("book");
        System.out.println(view);               // [pen, book], a view, not a copy
    }
}"""},
  {"name": "HashMap internals and mutable keys",
   "body": "A `HashMap` is an array of buckets. A key's `hashCode` picks a bucket, `equals` finds the entry inside it, and the table doubles when the load factor of 0.75 is passed. Since Java 8 a bucket with more than eight entries and a table of at least 64 converts to a red-black tree, which turns the pathological case from linear to logarithmic. The consequence that bites is that the key must not change while it is in the map: the entry stays in the bucket its old hash chose, and a lookup with the new hash goes to a different bucket and finds nothing. That is why keys are strings, numbers, enums or records, and why a key with a setter is a bug waiting for a code review.",
   "lang": "java",
   "code": """import java.util.HashMap;
import java.util.Map;

public class HashMaps {
    static final class MutableKey {
        String id;

        MutableKey(String id) { this.id = id; }

        @Override public boolean equals(Object o) {
            return o instanceof MutableKey k && k.id.equals(id);
        }

        @Override public int hashCode() { return id.hashCode(); }
    }

    record RecordKey(String id) {}

    public static void main(String[] args) {
        Map<MutableKey, String> map = new HashMap<>();
        MutableKey key = new MutableKey("a");
        map.put(key, "value");
        key.id = "b";                                  // the hash changed after the put
        System.out.println(map.get(key));               // null
        System.out.println(map.get(new MutableKey("a"))); // value, still in the old bucket
        System.out.println(map.size());                 // 1, the entry is still there

        Map<RecordKey, String> safe = new HashMap<>();
        RecordKey rk = new RecordKey("a");
        safe.put(rk, "value");
        System.out.println(safe.get(new RecordKey("a")));  // value, equals and hashCode from the record
    }
}"""},
  {"name": "Visibility and atomicity",
   "body": "Two threads and one variable is two problems. Visibility: without a happens-before edge, one thread may keep reading a cached copy of a field another thread changed, which is what `volatile` fixes for a single field. Atomicity: `count++` is a read, an add and a write, so two threads can both read 5 and both write 6, which is what `AtomicInteger` or a `synchronized` block fixes. `volatile` does not make `count++` safe, and `synchronized` does both jobs at the cost of a lock. The rule that keeps it straight is that `synchronized` on the same monitor creates a happens-before edge for everything inside it, and anything shared without one of those two is a bug that shows up under load and never in a test.",
   "lang": "java",
   "code": """import java.util.concurrent.atomic.AtomicInteger;

public class Visibility {
    static class Counter {
        private int plain;
        private final AtomicInteger atomic = new AtomicInteger();
        private int synced;

        void incPlain() { plain++; }
        void incAtomic() { atomic.incrementAndGet(); }
        synchronized void incSynced() { synced++; }
    }

    static class Flag {
        private volatile boolean stop;      // visible to other threads
        void stop() { stop = true; }
        boolean stopped() { return stop; }
    }

    public static void main(String[] args) throws InterruptedException {
        Counter c = new Counter();
        Runnable work = () -> {
            for (int i = 0; i < 100_000; i++) {
                c.incPlain();
                c.incAtomic();
                c.incSynced();
            }
        };
        Thread t1 = new Thread(work);
        Thread t2 = new Thread(work);
        t1.start(); t2.start();
        t1.join(); t2.join();

        System.out.println("plain  " + c.plain);      // often below 200000, a lost update
        System.out.println("atomic " + c.atomic.get());  // 200000
        System.out.println("synced " + c.synced);     // 200000

        Flag flag = new Flag();
        new Thread(() -> flag.stop()).start();
        System.out.println(flag.stopped());           // true, eventually, and always visible
    }
}"""},
  {"name": "Records, sealed types and instanceof patterns",
   "body": "A record declares data: the components are private final fields, with an accessor, a canonical constructor, `equals`, `hashCode` and `toString` generated from them. A compact constructor lets you validate or normalise without repeating the assignments. A record cannot extend another class and its components are final, so it is a value by construction, and the one thing it does not give you is a defensive copy of a mutable component. A sealed interface names the types allowed to implement it, so the compiler knows the complete set, which is what makes an exhaustive `instanceof` chain or a pattern switch checkable. `instanceof Circle c` binds the cast in the same expression, which removed the cast-then-test pattern that used to be wrong half the time.",
   "lang": "java",
   "code": """sealed interface Shape permits Circle, Square {}

record Circle(double radius) implements Shape {
    Circle {
        if (radius <= 0) {
            throw new IllegalArgumentException("radius must be positive");
        }
    }
}

record Square(double side) implements Shape {}

public class Shapes {
    static double area(Shape shape) {
        if (shape instanceof Circle c) {
            return Math.PI * c.radius() * c.radius();
        }
        if (shape instanceof Square s) {
            return s.side() * s.side();
        }
        throw new IllegalArgumentException("unknown shape: " + shape);
    }

    public static void main(String[] args) {
        System.out.println(area(new Square(3)));          // 9.0
        System.out.printf("%.2f%n", area(new Circle(1))); // 3.14
        System.out.println(new Circle(2));                // Circle[radius=2.0]
        System.out.println(new Circle(2).equals(new Circle(2)));  // true
        try {
            new Circle(0);
        } catch (IllegalArgumentException e) {
            System.out.println(e.getMessage());           // radius must be positive
        }
    }
}"""},
 ],
 "worked": [
  {"title": "A sort that works on a laptop and fails on production data",
   "problem": "A report throws `IllegalArgumentException: Comparison method violates its general contract!` on the full data set and sorts correctly on the ten-row fixture. The comparator subtracts two totals, and two of the totals are large enough to overflow. You need an order that is a total order and a test that catches it.",
   "steps": [
    {"text": "Reproduce the overflow first, because it is arithmetic and not a sorting problem.",
     "code": """public class Overflow {
    public static void main(String[] args) {
        int a = Integer.MAX_VALUE;
        int b = -1;
        System.out.println(a - b);                  // -2147483648, wrapped around
        System.out.println(Integer.compare(a, b));  // 1, correct
    }
}""" },
    {"text": "Write the comparator with `Comparator.comparing`, which never subtracts, and compose the second field.",
     "code": """import java.util.Comparator;

record Row(String name, int total) {}

Comparator<Row> byTotal = Comparator.comparingInt(Row::total).thenComparing(Row::name);""" },
    {"text": "Test it with the values that break a subtraction, because a fixture of small numbers cannot fail.",
     "code": """import java.util.ArrayList;
import java.util.List;

List<Row> rows = new ArrayList<>(List.of(
        new Row("a", Integer.MAX_VALUE),
        new Row("b", -1),
        new Row("c", 0)));
rows.sort(byTotal);
System.out.println(rows);     // [Row[name=b, total=-1], Row[name=c, total=0], Row[name=a, total=2147483647]]""" },
    {"text": "Check the contract deliberately: an order that says a before b and b before a is the one the sort algorithm refuses.",
     "code": """Comparator<Integer> broken = (x, y) -> 1;     // never returns 0, not antisymmetric
List<Integer> nums = new ArrayList<>();
for (int i = 0; i < 64; i++) {               // TimSort only checks on lists of 32 or more
    nums.add(64 - i);
}
try {
    nums.sort(broken);
} catch (IllegalArgumentException e) {
    System.out.println(e.getMessage());         // Comparison method violates its general contract!
}""" }],
   "final": "A comparator built from `comparing` and `thenComparing`, a fixture that includes the overflow values, and a test that proves the old comparator was the problem rather than the data."},
  {"title": "A cache whose keys stopped matching",
   "problem": "A cache keyed by a small class returns null for entries that are definitely in it. The class has a setter, and the id is updated after the key is inserted, so the entry sits in a bucket nothing looks in. You need keys that cannot change and a way to see the difference.",
   "steps": [
    {"text": "Reproduce it with a key that mutates after the insert.",
     "code": """import java.util.HashMap;
import java.util.Map;

class Key {
    String id;
    Key(String id) { this.id = id; }
    public boolean equals(Object o) { return o instanceof Key k && k.id.equals(id); }
    public int hashCode() { return id.hashCode(); }
}

Map<Key, String> cache = new HashMap<>();
Key key = new Key("order-1");
cache.put(key, "cached");
key.id = "order-2";
System.out.println(cache.get(key));               // null
System.out.println(cache.size());                 // 1""" },
    {"text": "Replace the class with a record, so the components are final and `equals` and `hashCode` are generated from them.",
     "code": """record CacheKey(String id) {}

Map<CacheKey, String> safe = new HashMap<>();
CacheKey k = new CacheKey("order-1");
safe.put(k, "cached");
System.out.println(safe.get(new CacheKey("order-1")));   // cached""" },
    {"text": "If the key must be built from mutable input, copy the fields into the key at construction and never expose a setter.",
     "code": """final class OrderKey {
    private final String id;
    private final int version;

    OrderKey(String id, int version) {
        this.id = id;
        this.version = version;
    }

    public boolean equals(Object o) {
        return o instanceof OrderKey k && k.id.equals(id) && k.version == version;
    }

    public int hashCode() {
        return 31 * id.hashCode() + version;
    }
}""" },
    {"text": "Prove the fix with the same sequence: insert, then try to change what the key was built from.",
     "code": """Map<OrderKey, String> map = new HashMap<>();
OrderKey ok = new OrderKey("order-1", 1);
map.put(ok, "cached");
System.out.println(map.get(new OrderKey("order-1", 1)));   // cached
System.out.println(map.get(new OrderKey("order-1", 2)));   // null, a different key""" }],
   "final": "A key type that cannot change, `equals` and `hashCode` built from the same fields, and a lookup that works with a freshly constructed equal key."},
  {"title": "A counter that loses updates under load",
   "problem": "A metrics counter is a plain `int` incremented from several threads. It reports 187,432 when 200,000 events were processed, and the loss grows with traffic. You need to know whether the problem is visibility or atomicity, and which fix is enough.",
   "steps": [
    {"text": "Write the failing test first, because a lost update needs concurrency to appear.",
     "code": """class Plain {
    int count;
    void inc() { count++; }
}

Plain plain = new Plain();
Runnable work = () -> {
    for (int i = 0; i < 100_000; i++) plain.inc();
};
Thread a = new Thread(work);
Thread b = new Thread(work);
a.start(); b.start(); a.join(); b.join();
System.out.println(plain.count);     // usually below 200000""" },
    {"text": "Name the cause: `count++` is three operations, so two threads can read the same value and both write the same result.",
     "code": """// thread A: read 5 -> add 1 -> write 6
// thread B: read 5 -> add 1 -> write 6
// one increment is lost, and no exception is thrown""" },
    {"text": "Fix it with `AtomicInteger` for a single counter, and say why `volatile` would not be enough.",
     "code": """import java.util.concurrent.atomic.AtomicInteger;

class Atomic {
    final AtomicInteger count = new AtomicInteger();
    void inc() { count.incrementAndGet(); }
}

Atomic atomic = new Atomic();
Runnable work2 = () -> {
    for (int i = 0; i < 100_000; i++) atomic.inc();
};
Thread c = new Thread(work2);
Thread d = new Thread(work2);
c.start(); d.start(); c.join(); d.join();
System.out.println(atomic.count.get());   // 200000""" },
    {"text": "For a hot counter that only needs the total later, `LongAdder` trades a readable value for throughput, and a `synchronized` method is the version to reach for when more than one field must change together.",
     "code": """import java.util.concurrent.atomic.LongAdder;

class Sums {
    private final LongAdder total = new LongAdder();
    private long other;

    void add(long n) { total.add(n); }

    synchronized void addBoth(long n) {
        other += n;
    }

    long total() { return total.sum(); }
}""" }],
   "final": "A counter that adds up under concurrency, the vocabulary to say whether it was visibility or atomicity, and a rule for when the fix is an atomic, a lock or a different structure."}],
 "mistakes": [
  {"title": "Comparing strings and boxed values with ==",
   "wrong": """if (status == "paid") { ship(); }
if (count == expected) { done(); }""",
   "right": """if ("paid".equals(status)) { ship(); }
if (count.equals(expected)) { done(); }""",
   "why": "`==` compares references for objects. Two strings are the same reference only when they came from the pool, so a string built at runtime fails the check, and a null on the left of `.equals` throws, which is why the literal goes first. Boxed numbers are worse: the cache makes `==` true for values up to 127 and false above it, so the bug depends on the data. Use `equals` for objects, `Objects.equals` when either side may be null, and unbox to primitives when you want a numeric comparison."},
  {"title": "Removing from a List<Integer> by value",
   "wrong": """List<Integer> ids = new ArrayList<>(List.of(10, 20, 30));
ids.remove(20);            // removes the element at index 20, and throws""",
   "right": """ids.remove(Integer.valueOf(20));""",
   "why": "`List` has two `remove` overloads, one taking an index and one taking an object, and an `int` argument picks the index. With a list of 20 or fewer elements you get an `IndexOutOfBoundsException`; with a longer list you silently delete the wrong element, which is worse. You find it as a row that disappeared from a report. Pass `Integer.valueOf(x)` to remove by value, or use `removeIf` for a condition."},
  {"title": "Modifying a collection while iterating it",
   "wrong": """for (String name : names) {
    if (name.isBlank()) names.remove(name);
}""",
   "right": """names.removeIf(String::isBlank);""",
   "why": "A for-each loop over a collection uses an iterator, and the iterator checks a modification count on every `next()`. Removing through the list changes that count, so the next call throws `ConcurrentModificationException`, unless the removal happens to be the last element, which is why it sometimes passes. Use `removeIf`, or call `iterator.remove()` while iterating. The same rule applies to adding to a map while looping over its key set."},
  {"title": "Returning the internal list from a getter",
   "wrong": """public List<String> items() { return items; }""",
   "right": """public List<String> items() { return List.copyOf(items); }""",
   "why": "A `final` field holding a mutable list is not immutable. Any caller can add to it, remove from it, or clear it, and the object's invariants go with it, silently, from a line of code that never mentions the class. You find it when a total stops matching its lines, or when a test fails only when another test ran first. Copy on the way in and on the way out, and use `List.copyOf` rather than `Collections.unmodifiableList`, which is a view over the same data."},
  {"title": "Building a string with += in a loop",
   "wrong": """String csv = "";
for (Row row : rows) {
    csv += row.id() + "," + row.total() + "\\n";
}""",
   "right": """StringBuilder csv = new StringBuilder();
for (Row row : rows) {
    csv.append(row.id()).append(',').append(row.total()).append('\\n');
}""",
   "why": "A string is immutable, so each `+=` allocates a new one and copies everything written so far, which makes the loop quadratic in the output size and produces a lot of garbage for the collector. It is invisible at a hundred rows and obvious at a hundred thousand, where the export takes seconds and the heap graph shows the copies. Use `StringBuilder` for a loop, `String.join` for a fixed set of values, and trust the compiler for a single expression."}],
 "interview": [
  {"q": "Why is `==` wrong for strings, and what makes it pass anyway?",
   "a": "`==` compares references, and two strings are the same object only when both come from the string pool, which literals do and runtime-built strings do not. So `==` passes in a test with literals and fails on a value read from a request. `equals` compares characters and is the correct check, with the literal first so a null cannot throw. `intern()` puts a string in the pool, which makes `==` work and is almost never what you want."},
  {"q": "Explain autoboxing and the Integer cache.",
   "a": "Java converts between `int` and `Integer` automatically, and boxing allocates. The values -128 to 127 are cached, so two boxed 100s are the same object and two boxed 1000s are not, which makes `==` on boxed values depend on the data. Unboxing a null `Integer` throws a `NullPointerException` at the conversion, on a line that may not mention null. I compare with `equals`, unbox deliberately, and keep primitives inside methods."},
  {"q": "What can a lambda capture?",
   "a": "A local variable that is effectively final, meaning it is never reassigned, because the lambda may outlive the method and the language will not guess which value it should see. Fields and array elements can change, which is why a counter inside a lambda is usually a field or an `AtomicInteger`. A lambda compiles to an invokedynamic call site, not to an anonymous class file."},
  {"q": "When does a stream actually do the work?",
   "a": "Only when a terminal operation runs. `filter`, `map` and `sorted` are lazy and just build the pipeline, so a `peek` with no terminal prints nothing and a `map` that throws only throws at the terminal. A stream is single use: running a second terminal on the same stream throws `IllegalStateException`. That is why a stream should be built where it is consumed, not stored in a field."},
  {"q": "What is Optional for, and when should you not use it?",
   "a": "It is a return type that makes absence explicit, so the caller has to handle it with `orElse`, `orElseThrow` or `map`. It is not for fields, parameters or collections of optionals, and `get()` without a check is the null problem renamed. `orElseGet` takes a supplier and only computes the default when the value is missing, which is the version to use when the default is expensive."},
  {"q": "Why can a comparator throw `Comparison method violates its general contract`?",
   "a": "Because the comparator is not a total order: it is inconsistent, or it is not antisymmetric, or it does not return zero for equal elements. The classic cause is `(a, b) -> a - b` on ints, which overflows and inverts the order for large values. The sort only detects it on lists large enough to take the merge path that validates, which is why it passes in a small test and fails in production. `Comparator.comparingInt` and `Integer.compare` never overflow."},
  {"q": "Walk me through initialisation order for a subclass.",
   "a": "When the class is first used, the superclass is initialised first, so its static initialisers run, then the subclass's. Then for each instance, the superclass's field initialisers and instance initialisers run, then the superclass constructor, then the subclass's field initialisers and instance initialisers, then the subclass constructor. The consequence is that a method called from a superclass constructor can see uninitialised subclass fields, which is why a constructor should not call an overridable method."},
  {"q": "What makes an object immutable in Java?",
   "a": "Final fields, no setters, no way to change the state after construction, and defensive copies of anything mutable that comes in or goes out. `final` alone is not enough, because a final reference to a list still lets the list change. `List.copyOf` on the way in makes a real copy; `Collections.unmodifiableList` makes a view, so the original list is still a way in. The getter is the line that decides whether the class is immutable in practice."},
  {"q": "How does a HashMap find a key?",
   "a": "It takes `hashCode`, spreads the bits, and uses the result to pick a bucket in an array. Inside the bucket it compares hash and then `equals`. It resizes by doubling when the load factor passes 0.75, and since Java 8 a bucket with more than eight entries in a table of at least 64 becomes a red-black tree. That is why a key's hash must not change after insertion: the entry stays where the old hash put it and a lookup with the new hash never looks there."},
  {"q": "What is the difference between volatile and synchronized?",
   "a": "`volatile` gives visibility and ordering for one field: a write is seen by the next read, and it cannot be reordered across, but it does not make a read-modify-write atomic. `synchronized` gives mutual exclusion and visibility for everything inside the block, on one monitor. `count++` needs the second or an atomic, not the first. If several fields must change together, it is a lock, not a volatile."},
  {"q": "What does a record give you, and what does it not?",
   "a": "A record gives final components, accessors, a canonical constructor, and `equals`, `hashCode` and `toString` derived from the components, which makes it a value type with almost no code. A compact constructor lets it validate. It does not give inheritance, its components are final so it is shallowly immutable, and a mutable component is still mutable, so a defensive copy is still your job. It also makes an excellent map key, which is the reason to prefer it over a small class with setters."},
  {"q": "A count is short under load. How do you find out why?",
   "a": "First I decide whether it is visibility or atomicity: if the value is stale but never wrong, it is visibility and a volatile fixes it; if increments are lost, it is atomicity and it needs an atomic or a lock. I reproduce it with two threads and a hundred thousand iterations each, because a single-threaded test cannot fail. Then I fix it with `AtomicInteger`, `LongAdder` for a hot counter, or a `synchronized` block when more than one field must change together, and I run the same test to prove the number is exact."}],
 "practice": [
  {"task": "Write a comparator for a record with two fields, including the case that overflows a subtraction, and prove it with a list that contains `Integer.MAX_VALUE` and a negative number.",
   "good": "A comparator built from `comparingInt` and `thenComparing`, a test that fails on `a - b`, and an explanation of why the sort only complains on a large list. A good answer also mentions that equal elements must compare as zero for stability to mean anything."},
  {"task": "Take a class with a public getter that returns an internal `ArrayList`, make it immutable, and write a test that fails on the old version.",
   "good": "A copy on the way in and on the way out, a test that mutates the returned list and asserts the object did not change, and a note on why `Collections.unmodifiableList` alone would not pass the test."},
  {"task": "Build a counter three ways, plain, atomic and synchronized, run them under two threads, and explain the numbers you get.",
   "good": "A plain count that comes out short, exact numbers for the other two, and an explanation that separates visibility from atomicity. A good answer says what would change if the counter were a `LongAdder`, and when the extra complexity is worth it."}],
 "next": [
  ("dev.java, the Java tutorials", "https://dev.java/learn/"),
  ("Java language specification", "https://docs.oracle.com/javase/specs/jls/se17/html/index.html"),
  ("Java API documentation", "https://docs.oracle.com/en/java/javase/17/docs/api/"),
  ("Baeldung, Java guides", "https://www.baeldung.com/"),
 ],
}

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "fundamentals", "practical",
                   "fundamentals", "debugging", "fundamentals", "fundamentals", "debugging",
                   "fundamentals", "debugging"]
