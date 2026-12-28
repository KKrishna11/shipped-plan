# -*- coding: utf-8 -*-
"""Deep page: PHP mechanics."""

PAGE = {
 "title": "PHP mechanics",
 "standfirst": "Twelve things PHP does quietly and interviews ask about: strict types, copy semantics, references, closures, generators, iterators, magic methods, late static binding, traits, enums, the isset family and the sort functions, each with a sample and the question it turns into.",
 "what": {
  "plain": "The PHP page covers the request lifecycle, types, arrays, escaping, Composer, errors, sessions and PDO. This page covers the language mechanics those sit on: what a copy actually copies, what a reference does to a loop, what `foreach` calls on an object, what `static::` resolves to, and why a filtered array turns into a JSON object. These are the questions a mid-level interview asks after the framework questions, because each one is a bug someone has already had.",
  "picture": "An order export is 60MB in memory and the box kills the request at the 128MB limit. The array of rows was built first, then mapped, then encoded. Rewritten as a generator that reads one line, transforms it and writes it out, the same export peaks at a few kilobytes, and the only thing that changed was when the rows exist.",
  "aside": "The samples are written for PHP 8.3 and traced by hand, statement by statement. Where PHP 8 changed behaviour, the comment says so, because most PHP tutorials you will find online were written for a version where the answer was different.",
 },
 "why": {
  "problem": "PHP hides its mechanics behind convenient syntax, and the hiding is where the bugs are. An array looks like a value and behaves like one until it is inside an object; an object looks like a value and is a handle; a `foreach` looks like it copies and can silently leave a reference behind; `empty()` reads like a question about existence and answers a question about truthiness. None of it throws. All of it produces a wrong row, a wrong total or a memory error at the worst moment.",
  "before": "PHP 5 had no scalar type declarations, no strict mode, no return types, no generators until 5.5, and objects were copied by value by default until 5.0 changed that. Most of the 'PHP is inconsistent' reputation comes from those versions, and the language that runs today has fixed the parts that mattered: real type errors, `Throwable`, enums, readonly properties and stable sorting.",
  "aside": "The trap is that the fixes are opt in. `strict_types` is per file, enums are only enforced where they are used as types, and a `foreach` by reference is still perfectly legal. The language will not save you from a decision you did not make.",
 },
 "concepts": [
  {"name": "declare(strict_types=1), and where coercion still happens",
   "body": "PHP coerces by default: pass the string \'1\' to a parameter declared `int` and it becomes 1. `declare(strict_types=1)` turns that off for calls written in that file, so a string argument to an `int` parameter throws a `TypeError` instead. It is per file and it applies at the call site, which surprises people: a strict file calling a function defined in a non-strict file still gets strict checks, because the check is made where the call is written. It also does not touch internal functions, so `strlen(12345)` still returns 5, and it does not validate the contents of a string, only its type. Put it at the top of every file, because a codebase with it in half the files has the worst of both: bugs that surface in one path and not another.",
   "lang": "php",
   "code": """<?php
declare(strict_types=1);

function add(int $a, int $b): int
{
    return $a + $b;
}

var_dump(add(1, 2));        // int(3)

try {
    add("1", 2);
} catch (TypeError $e) {
    echo $e->getMessage(), PHP_EOL;
    // add(): Argument #1 ($a) must be of type int, string given, called in ...
}

// internal functions are not affected by the declare
var_dump(strlen(12345));    // int(5)

// and the return type is enforced too
function half(int $n): int
{
    return $n / 2;
}

try {
    half(5);
} catch (TypeError $e) {
    echo $e->getMessage(), PHP_EOL;
    // half(): Return value must be of type int, float returned
}"""},
  {"name": "Copy semantics: arrays copy, objects are handles",
   "body": "An array is a value. `$b = $a` gives you a second array, and PHP only duplicates the storage when one of them is written to, which is copy on write: cheap until it is not, and invisible either way. An object is a handle. `$b = $a` gives you a second name for the same instance, so a change through either is visible through both, and that is true for objects passed to functions as well. `clone` makes a new instance with the same property values, but it is shallow: a property that holds another object is still shared, which is what `__clone` exists to fix. Inside a cloned object, an array property is a separate array, because arrays are values.",
   "lang": "php",
   "code": """<?php
$order = ['id' => 7, 'items' => ['pen']];
$copy = $order;
$copy['items'][] = 'book';
print_r($order['items']);     // Array ( [0] => pen )
print_r($copy['items']);      // Array ( [0] => pen [1] => book )

class Cart
{
    public array $items = [];
    public ?Customer $customer = null;
}

class Customer
{
    public function __construct(public string $name) {}
}

$a = new Cart();
$b = $a;                      // the same object, two names
$b->items[] = 'pen';
print_r($a->items);           // Array ( [0] => pen )

$a->customer = new Customer('Asha');
$c = clone $a;                // shallow: the customer is shared
$c->customer->name = 'Ravi';
echo $a->customer->name, PHP_EOL;    // Ravi

class DeepCart extends Cart
{
    public function __clone()
    {
        $this->customer = $this->customer ? clone $this->customer : null;
    }
}

$d = clone $a;
$d->customer = new Customer('Meera');
echo $a->customer->name, PHP_EOL;    // Ravi, unchanged"""},
  {"name": "References, and the foreach that leaves one behind",
   "body": "A reference is a second name for the same variable slot. `$b = &$a` makes them the same slot, so writing through either changes both, and an array full of references is not the array you think it is when you copy it. The trap that catches almost everyone is `foreach ($rows as &$row)`: after the loop, `$row` is still a reference to the last element, so the next loop that reuses `$row` writes into the array. The fix is one line, `unset($row)` after the loop, or avoid the reference entirely and build a new array. This is a debugging question because the output looks almost right: the last row is duplicated and the others are fine.",
   "lang": "php",
   "code": """<?php
$items = ['pen', 'book', 'bag'];

foreach ($items as &$item) {
    $item = strtoupper($item);
}
unset($item);                 // without this, $item still points at $items[2]
print_r($items);              // Array ( [0] => PEN [1] => BOOK [2] => BAG )

$nums = [1, 2, 3];
foreach ($nums as &$n) {
    // first loop leaves $n referencing $nums[2]
}
foreach ($nums as $n) {
    // every assignment writes into $nums[2]
}
print_r($nums);               // Array ( [0] => 1 [1] => 2 [2] => 2 )

// the same work without a reference
$clean = array_map('strtoupper', ['pen', 'book', 'bag']);
print_r($clean);              // Array ( [0] => PEN [1] => BOOK [2] => BAG )

// a reference is not a copy, so this changes the original
function bump(array &$row): void
{
    $row['qty']++;
}
$row = ['qty' => 1];
bump($row);
echo $row['qty'], PHP_EOL;    // 2"""},
  {"name": "Closures, use, and arrow functions",
   "body": "A closure captures nothing by default. `use ($x)` copies the value at the moment the closure is created, and the copy lives inside the closure, so changing it inside persists across calls of that closure while the outer variable stays as it was. `use (&$x)` captures the slot, so the outer variable changes. Arrow functions, `fn() => ...`, capture by value automatically, are one expression only, and return that expression, which makes them the right shape for a `usort` comparator or an `array_map` callback. A closure is an object, so it can be passed, stored and typed with `Closure` or `callable`, and since PHP 8.1 any function name can be turned into one with the first-class callable syntax, `strlen(...)`.",
   "lang": "php",
   "code": """<?php
$count = 0;

$inc = function () use ($count): int {
    return ++$count;          // a copy, made when the closure was created
};

echo $inc(), PHP_EOL;         // 1
echo $inc(), PHP_EOL;         // 2, the copy persists inside the closure
echo $count, PHP_EOL;         // 0, the outer variable never changed

$incRef = function () use (&$count): int {
    return ++$count;
};
echo $incRef(), PHP_EOL;      // 1
echo $count, PHP_EOL;         // 1, this one captured the slot

$rate = 0.18;
$withTax = fn(int $amount): float => $amount * (1 + $rate);
echo number_format($withTax(1000), 2, '.', ''), PHP_EOL;    // 1180.00

$len = strlen(...);           // first-class callable, PHP 8.1
echo $len('hello'), PHP_EOL;  // 5
echo implode(',', array_map(strtoupper(...), ['a', 'b'])), PHP_EOL;   // A,B"""},
  {"name": "Generators",
   "body": "A function with a `yield` returns a `Generator` instead of running, and the body runs only as far as the next yield each time a value is asked for. That is the difference between an export that builds 400,000 rows in memory and one that peaks at a single row, and it costs nothing in syntax. `yield $key => $value` sets the key, `yield from` delegates to another generator or array and passes keys through, and `send()` resumes the generator with a value that becomes the result of the `yield` expression. A `finally` block in a generator runs when the generator is destroyed or completed, which is where a file handle belongs. The catch is that a generator is single use: once it is exhausted, iterating it again gives nothing.",
   "lang": "php",
   "code": """<?php
function rows(string $path): Generator
{
    $fh = fopen($path, 'r');
    try {
        while (($line = fgets($fh)) !== false) {
            yield rtrim($line, "\\n");
        }
    } finally {
        fclose($fh);
    }
}

file_put_contents('/tmp/orders.csv', "1,paid\\n2,new\\n");

foreach (rows('/tmp/orders.csv') as $i => $line) {
    echo $i, ': ', $line, PHP_EOL;
}
// 0: 1,paid
// 1: 2,new

function inner(): Generator
{
    yield 'a' => 1;
    yield 'b' => 2;
}

function outer(): Generator
{
    yield 'first' => 0;
    yield from inner();
}

print_r(iterator_to_array(outer()));
// Array ( [first] => 0 [a] => 1 [b] => 2 )

$doubler = (function (): Generator {
    $sent = yield;
    while (true) {
        $sent = yield $sent * 2;
    }
})();

$doubler->current();          // run to the first yield
echo $doubler->send(5), PHP_EOL;    // 10

$used = rows('/tmp/orders.csv');
iterator_to_array($used);
print_r(iterator_to_array($used));  // Array ( ), exhausted"""},
  {"name": "Iterators, and what foreach actually calls",
   "body": "`foreach` works on arrays and on anything `Traversable`. An object gets there one of two ways. `Iterator` means you implement five methods yourself: `rewind`, `valid`, `current`, `key`, `next`. `IteratorAggregate` means you implement one, `getIterator`, and return something that is already traversable, usually a generator, which is almost always the better choice because the state stays in a closure instead of in properties you have to reset. A generator implements `Iterator` for free. The detail that bites is `rewind`: `foreach` calls it at the start, and a generator that has already run cannot rewind, which is why iterating an exhausted generator throws.",
   "lang": "php",
   "code": """<?php
class Numbers implements IteratorAggregate
{
    public function __construct(private int $from, private int $to) {}

    public function getIterator(): Generator
    {
        for ($i = $this->from; $i <= $this->to; $i++) {
            yield $i;
        }
    }
}

echo implode(',', iterator_to_array(new Numbers(1, 3))), PHP_EOL;   // 1,2,3

class Counter implements Iterator
{
    private int $i = 0;

    public function __construct(private int $limit) {}

    public function current(): int { return $this->i; }
    public function key(): int { return $this->i; }
    public function next(): void { $this->i++; }
    public function rewind(): void { $this->i = 0; }
    public function valid(): bool { return $this->i < $this->limit; }
}

foreach (new Counter(3) as $n) {
    echo $n;
}
echo PHP_EOL;                                  // 012

$gen = (function (): Generator { yield 1; yield 2; })();
iterator_to_array($gen);
try {
    foreach ($gen as $v) {
        echo $v;
    }
} catch (Exception $e) {
    echo get_class($e), PHP_EOL;               // Exception: Cannot traverse an already closed generator
}"""},
  {"name": "Magic methods, and the ones that do not fire",
   "body": "`__get` and `__set` fire only when the property is inaccessible from the calling scope: undefined, private, or protected. That is why a class with `__get` and one public property looks inconsistent, and why an object with no declared properties suddenly accepts anything. `__isset` is called by `isset()` and `empty()` on an inaccessible property, and if you forget it, `isset($obj->missing)` returns false even when `__get` would have returned a value. `__call` handles undefined method calls, `__invoke` makes the object callable, `__toString` lets it be echoed, and `__clone` runs on the new copy after cloning. These are powerful and they hide work: a codebase where every read is a magic method has no grep, no static analysis and no stack trace that names the property.",
   "lang": "php",
   "code": """<?php
class Config
{
    private array $data = ['retries' => 3];

    public function __get(string $name): mixed
    {
        if (!array_key_exists($name, $this->data)) {
            throw new OutOfBoundsException("no setting: {$name}");
        }
        return $this->data[$name];
    }

    public function __set(string $name, mixed $value): void
    {
        $this->data[$name] = $value;
    }

    public function __isset(string $name): bool
    {
        return isset($this->data[$name]);
    }

    public function __call(string $name, array $args): string
    {
        return "called {$name} with " . implode(',', $args);
    }

    public function __toString(): string
    {
        return json_encode($this->data);
    }
}

$c = new Config();
echo $c->retries, PHP_EOL;                  // 3
$c->timeout = 30;
echo $c->timeout, PHP_EOL;                  // 30
var_dump(isset($c->retries), isset($c->missing));    // bool(true) bool(false)
echo $c->flush('a', 'b'), PHP_EOL;          // called flush with a,b
echo $c, PHP_EOL;                           // {"retries":3,"timeout":30}

try {
    echo $c->absent, PHP_EOL;
} catch (OutOfBoundsException $e) {
    echo $e->getMessage(), PHP_EOL;         // no setting: absent
}"""},
  {"name": "Late static binding: self:: versus static::",
   "body": "`self::` is resolved when the code is compiled, to the class the method was written in. `static::` is resolved at call time, to the class that was actually called. That is the whole difference, and it decides whether a factory returns the class you asked for or the base class. In a static method, `static::class` gives the called class and `self::class` gives the defining one; `get_called_class()` is the same answer in function form. This is what makes an inherited `create()` return the child type, and it is why a trait's `static::class` prints the class that used the trait rather than the trait.",
   "lang": "php",
   "code": """<?php
class Model
{
    public static function create(): static
    {
        return new static();
    }

    public static function called(): string
    {
        return static::class;
    }

    public static function defined(): string
    {
        return self::class;
    }
}

class Order extends Model {}

echo Order::called(), PHP_EOL;               // Order
echo Order::defined(), PHP_EOL;              // Model
echo get_class(Order::create()), PHP_EOL;    // Order

trait Named
{
    public static function whoAmI(): string
    {
        return static::class;
    }
}

class Invoice
{
    use Named;
}

echo Invoice::whoAmI(), PHP_EOL;             // Invoice"""},
  {"name": "Traits, interfaces and abstract classes",
   "body": "An interface is a contract with no code: a class that implements it promises the methods, and type hints can then require it. An abstract class is a partial implementation: it can hold state, it can define some methods and leave others abstract, and a class extends only one of them. A trait is code that gets copied into the class that uses it, which is the answer to 'I need this method in six unrelated classes': no inheritance, no contract, and `$this` still refers to the using class. The cost is that a trait can collide: two traits with the same method name are a fatal error unless the class resolves it with `insteadof` and `as`. Use an interface to describe, an abstract class to share state, a trait to share a method.",
   "lang": "php",
   "code": """<?php
interface HasTotal
{
    public function total(): int;
}

abstract class Document implements HasTotal
{
    public function __construct(protected array $lines = []) {}

    public function total(): int
    {
        return array_sum($this->lines);
    }

    abstract public function label(): string;
}

trait Loggable
{
    public function log(string $message): void
    {
        echo static::class, ': ', $message, PHP_EOL;
    }
}

class Invoice extends Document
{
    use Loggable;

    public function label(): string
    {
        return 'invoice';
    }
}

$invoice = new Invoice([100, 250]);
echo $invoice->label(), ' ', $invoice->total(), PHP_EOL;   // invoice 350
$invoice->log('created');                                  // Invoice: created

trait A { public function name(): string { return 'A'; } }
trait B { public function name(): string { return 'B'; } }

class Both
{
    use A, B {
        A::name insteadof B;
        B::name as bName;
    }
}

$both = new Both();
echo $both->name(), ' ', $both->bName(), PHP_EOL;          // A B"""},
  {"name": "Enums, readonly properties and constructor promotion",
   "body": "An enum is a type with a fixed set of cases, so a status is not a string that anyone can misspell. A backed enum has a scalar value and `from()` and `tryFrom()` to convert, and both throw or return null respectively on an unknown value. A pure enum has no value, only identity. Enums can have methods and constants, and they cannot be instantiated or extended. `readonly` on a property means it can be written once, in the constructor, and never again, which is how a value object stays a value object. Constructor promotion puts the declaration and the assignment on the same line, and combined with `readonly` it removes the four lines of boilerplate that used to invite a typo.",
   "lang": "php",
   "code": """<?php
enum Status: string
{
    case New = 'new';
    case Paid = 'paid';

    public function label(): string
    {
        return match ($this) {
            Status::New => 'Awaiting payment',
            Status::Paid => 'Paid',
        };
    }
}

echo Status::Paid->label(), PHP_EOL;         // Paid
echo Status::from('new')->name, PHP_EOL;     // New
var_dump(Status::tryFrom('void'));           // NULL

final class Order
{
    public function __construct(
        public readonly int $id,
        public Status $status = Status::New,
    ) {}
}

$order = new Order(7);
echo $order->id, ' ', $order->status->value, PHP_EOL;   // 7 new

try {
    $order->id = 8;
} catch (Error $e) {
    echo get_class($e), PHP_EOL;             // Error
}

// an enum in a match is exhaustive, so a new case is a caught error, not a silent default
echo match ($order->status) {
    Status::New => 'needs payment',
    Status::Paid => 'done'
}, PHP_EOL;                                  // needs payment"""},
  {"name": "isset, empty, array_key_exists and the null coalescing operator",
   "body": "Three functions answer three different questions. `isset($row['k'])` is false when the key is missing and false when its value is null, which is not the same thing. `array_key_exists` is true for a key whose value is null. `empty()` is true for a missing key and for `0`, `\'0\'`, `\'\'`, `[]`, `false` and `null`, which is why using it to check for a submitted value loses every zero. `??` is the operator for a default: it returns the right side when the left is missing or null, and it does not raise a warning on a missing key. The rule that keeps this straight: use `array_key_exists` when null is a real value, `??` when you want a default, and never use `empty` for anything a user typed.",
   "lang": "php",
   "code": """<?php
$row = ['id' => 0, 'name' => '', 'note' => null];

var_dump(isset($row['id']));                 // bool(true)
var_dump(empty($row['id']));                 // bool(true), 0 is empty
var_dump(isset($row['note']));               // bool(false), null is not set
var_dump(array_key_exists('note', $row));    // bool(true)

var_dump($row['id'] ?? 'default');           // int(0)
var_dump($row['note'] ?? 'default');         // string(7) "default"
var_dump($row['missing'] ?? 'default');      // string(7) "default"

// the bug: a quantity of 0 is a real answer, and empty() throws it away
$qty = $row['id'];
if (empty($qty)) {
    echo "no quantity", PHP_EOL;             // no quantity
}
if (($row['id'] ?? null) === null) {
    echo "missing", PHP_EOL;                 // never printed, 0 is present
}"""},
  {"name": "Sorting, keys and what array_filter does to a list",
   "body": "`sort` sorts by value and reindexes, `asort` keeps the keys, `ksort` sorts by key, `usort` takes a comparator and reindexes, `uasort` takes a comparator and keeps the keys. Since PHP 8.0 all of them are stable, so equal elements keep their original order, which is what makes a two-pass sort possible. A comparator returns a negative number, zero or a positive number, and the spaceship operator `<=>` gives exactly that, so a two-field sort is one expression with `?:` between the fields. `array_filter` keeps the keys it did not remove, which means a filtered list is no longer a list: `json_encode` turns it into an object with string keys, and the front end that expected an array breaks. `array_values` is the fix.",
   "lang": "php",
   "code": """<?php
$rows = [
    ['name' => 'pen', 'qty' => 2],
    ['name' => 'book', 'qty' => 1],
    ['name' => 'bag', 'qty' => 2],
];

usort($rows, fn(array $a, array $b): int => ($b['qty'] <=> $a['qty']) ?: ($a['name'] <=> $b['name']));
echo implode(',', array_column($rows, 'name')), PHP_EOL;    // bag,pen,book

$nums = [10, 15, 20];
$big = array_filter($nums, fn(int $n): bool => $n > 10);
print_r($big);                          // Array ( [1] => 15 [2] => 20 )
echo implode(',', $big), PHP_EOL;       // 15,20
echo json_encode($big), PHP_EOL;        // {"1":15,"2":20}
echo json_encode(array_values($big)), PHP_EOL;   // [15,20]

$byName = ['b' => 1, 'a' => 2];
asort($byName);                         // by value, keys kept
print_r($byName);                       // Array ( [b] => 1 [a] => 2 )
ksort($byName);                         // by key
print_r($byName);                       // Array ( [a] => 2 [b] => 1 )

// stability since PHP 8.0: equal keys keep their input order
$people = [['n' => 'a', 'age' => 30], ['n' => 'b', 'age' => 30], ['n' => 'c', 'age' => 20]];
usort($people, fn($x, $y) => $x['age'] <=> $y['age']);
echo implode(',', array_column($people, 'n')), PHP_EOL;     // c,a,b"""},
 ],
 "worked": [
  {"title": "A cart that changes when someone else changes theirs",
   "problem": "Two carts share one array of items. Adding to the second shows up in the first, and the bug only appears when a request handles two carts, which never happens in the test that creates one. You need to know which of the two assignments copied and which one did not.",
   "steps": [
    {"text": "Reproduce it with the smallest possible code: an object property holding an array, two variables, one write.",
     "code": """<?php
class Cart
{
    public array $items = [];
}

$first = new Cart();
$second = $first;             // the same object, not a copy
$second->items[] = 'pen';
print_r($first->items);       // Array ( [0] => pen )""" },
    {"text": "Copy the object properly, and check that the array inside it came along as a value.",
     "code": """<?php
$first = new Cart();
$first->items[] = 'pen';
$second = clone $first;
$second->items[] = 'book';
print_r($first->items);       // Array ( [0] => pen )
print_r($second->items);      // Array ( [0] => pen [1] => book )""" },
    {"text": "Now the case clone does not fix: a property that holds another object is still shared, so a change through one cart changes both.",
     "code": """<?php
class Customer
{
    public function __construct(public string $name) {}
}

class OwnedCart
{
    public array $items = [];
    public ?Customer $customer = null;
}

$original = new OwnedCart();
$original->customer = new Customer('Asha');
$copy = clone $original;
$copy->customer->name = 'Ravi';
echo $original->customer->name, PHP_EOL;    // Ravi, the customer was shared""" },
    {"text": "Fix it in `__clone`, so every clone is deep by definition and no caller has to remember.",
     "code": """<?php
class DeepCart extends OwnedCart
{
    public function __clone()
    {
        $this->customer = $this->customer ? clone $this->customer : null;
    }
}

$original = new DeepCart();
$original->customer = new Customer('Asha');
$copy = clone $original;
$copy->customer->name = 'Ravi';
echo $original->customer->name, PHP_EOL;    // Asha""" }],
   "final": "A cart that can be copied without sharing state, a `__clone` that makes the copy deep by default, and the knowledge of which of the two assignments in the original code was the copy."},
  {"title": "A CSV export that runs out of memory",
   "problem": "The export reads 400,000 rows into an array, maps them, filters them, then encodes the result. At 60MB of rows the request dies on the memory limit, and raising the limit moves the failure to the next busy day. You need the peak to be one row.",
   "steps": [
    {"text": "Read with a generator, so a row exists only while it is being handled, and close the file in a `finally`.",
     "code": """<?php
function readCsv(string $path): Generator
{
    $fh = fopen($path, 'r');
    try {
        $header = fgetcsv($fh);
        while (($values = fgetcsv($fh)) !== false) {
            yield array_combine($header, $values);
        }
    } finally {
        fclose($fh);
    }
}""" },
    {"text": "Chain the transform as a generator too, so nothing accumulates between the reader and the writer.",
     "code": """<?php
function paidOnly(iterable $rows): Generator
{
    foreach ($rows as $row) {
        if ($row['status'] === 'paid') {
            yield $row;
        }
    }
}

function withTotal(iterable $rows): Generator
{
    foreach ($rows as $row) {
        $row['total'] = (int) $row['qty'] * (int) $row['price'];
        yield $row;
    }
}""" },
    {"text": "Write as you go, and stream the response instead of building a string.",
     "code": """<?php
file_put_contents('/tmp/orders.csv', "id,status,qty,price\\n1,paid,2,500\\n2,new,1,900\\n3,paid,1,1200\\n");

$out = fopen('/tmp/paid.csv', 'w');
fputcsv($out, ['id', 'total']);
foreach (withTotal(paidOnly(readCsv('/tmp/orders.csv'))) as $row) {
    fputcsv($out, [$row['id'], $row['total']]);
}
fclose($out);

echo file_get_contents('/tmp/paid.csv');
// id,total
// 1,1000
// 3,1200""" },
    {"text": "Prove the peak, because 'it uses less memory' is not a measurement.",
     "code": """<?php
$before = memory_get_peak_usage(true);
$count = 0;
foreach (withTotal(paidOnly(readCsv('/tmp/orders.csv'))) as $row) {
    $count++;
}
$after = memory_get_peak_usage(true);
echo $count, " rows, peak grew by ", $after - $before, " bytes", PHP_EOL;""" }],
   "final": "An export whose memory is a function of the row size rather than the row count, a file handle that closes on any failure, and a peak measurement instead of a claim."},
  {"title": "A settings object that accepts any typo",
   "problem": "Settings are read from an array, and a typo in a key returns null and is treated as false, so a feature silently turns off. You want a read of an unknown setting to fail loudly, a default that is a real value rather than a missing one, and `isset` to agree with what `__get` would return.",
   "steps": [
    {"text": "Start with the array, so the failure is visible: the typo is a null, and nothing complains.",
     "code": """<?php
$raw = ['retries' => 3, 'timeout' => 30];
$retries = $raw['retires'] ?? null;
var_dump($retries);          // NULL
if (!$retries) {
    echo "retries off", PHP_EOL;   // retries off, because of a typo""" },
    {"text": "Wrap it in an object with `__get` that throws for a key it does not have, and `__isset` so `isset()` agrees.",
     "code": """<?php
final class Settings
{
    public function __construct(private array $data) {}

    public function __get(string $name): mixed
    {
        if (!array_key_exists($name, $this->data)) {
            throw new OutOfBoundsException("unknown setting: {$name}");
        }
        return $this->data[$name];
    }

    public function __isset(string $name): bool
    {
        return isset($this->data[$name]);
    }
}

$settings = new Settings(['retries' => 3, 'timeout' => 30]);
echo $settings->retries, PHP_EOL;            // 3
var_dump(isset($settings->retries));         // bool(true)
var_dump(isset($settings->missing));         // bool(false)""" },
    {"text": "Make the shape explicit with a readonly value object, so the names are a type and the editor completes them.",
     "code": """<?php
final class Config
{
    public function __construct(
        public readonly int $retries = 3,
        public readonly int $timeout = 30,
    ) {}
}

$config = new Config(retries: 5);
echo $config->retries, ' ', $config->timeout, PHP_EOL;    // 5 30""" },
    {"text": "Keep the loud version only where the values come from outside, and test the typo case, because that is the one that fails silently.",
     "code": """<?php
function loadSettings(array $row): Settings
{
    return new Settings($row);
}

try {
    $s = loadSettings(['retires' => 3]);
    echo $s->retries, PHP_EOL;
} catch (OutOfBoundsException $e) {
    echo $e->getMessage(), PHP_EOL;          // unknown setting: retries
}""" }],
   "final": "A settings read that fails on a typo instead of returning null, an `isset` that answers the same question, and a typed object for the values that are known at build time."}],
 "mistakes": [
  {"title": "Foreach by reference without unset",
   "wrong": """foreach ($rows as &$row) {
    $row['total'] = $row['qty'] * $row['price'];
}
foreach ($rows as $row) {
    echo $row['id'];
}""",
   "right": """foreach ($rows as &$row) {
    $row['total'] = $row['qty'] * $row['price'];
}
unset($row);""",
   "why": "The first loop leaves `$row` bound to the last element. The second loop assigns into `$row` on every iteration, which writes into that last element, so the last row ends up with its own values repeated and every other row is fine. You find it as a duplicate in a report, or a total that is exactly one row too large. Add `unset($row)` after any by-reference loop, or avoid the reference and build a new array with `array_map`."},
  {"title": "Assuming an object assignment copies",
   "wrong": """$copy = $cart;
$copy->items[] = 'pen';       // the original changed too""",
   "right": """$copy = clone $cart;          // and a __clone if it holds objects""",
   "why": "Objects are handles, so `$copy = $cart` gives two names for one instance, and the same is true when an object is passed to a function. Arrays are values and copy, which is why the same code behaves differently depending on what the property holds. You find it when two users see each other's cart, or when a test that creates one object passes and a request that reuses one fails. Clone, and write `__clone` for any property that is itself an object."},
  {"title": "Using empty() to check for a submitted value",
   "wrong": """if (empty($_POST['qty'])) {
    $errors[] = 'quantity is required';
}""",
   "right": """if (!isset($_POST['qty']) || $_POST['qty'] === '') {
    $errors[] = 'quantity is required';
}""",
   "why": "`empty()` is true for `0`, `\"0\"`, `false` and `[]`, so a quantity of zero is reported as missing, and a discount of zero cannot be submitted. It also cannot tell a missing field from an empty one. You find it as a form that refuses a valid answer, usually the one case a customer needs. Check existence with `isset` and emptiness with a strict comparison, and use `array_key_exists` when null is a real value."},
  {"title": "Comparing hashes with ==",
   "wrong": """if ($storedHash == $submittedHash) {
    grantAccess();
}""",
   "right": """if (hash_equals($storedHash, $submittedHash)) {
    grantAccess();
}""",
   "why": "Two strings that look numeric are compared as numbers, so a hash like `0e12345` equals `0e67890` because both are zero, and an attacker who can choose the submitted value gets a match. `==` is also not constant time, which leaks how much of a value is right. You find it in a security review, never in a test. Use `hash_equals` for any secret comparison, and `===` for every other string."},
  {"title": "Sending a filtered array as JSON",
   "wrong": """$ids = array_filter($ids, fn($id) => $id !== null);
echo json_encode($ids);        // {"2":15,"5":20}""",
   "right": """echo json_encode(array_values($ids));   // [15,20]""",
   "why": "`array_filter` keeps the keys of the elements it keeps, so the result is no longer a list with keys 0 to n-1, and `json_encode` turns an array with gaps into an object with string keys. The front end then receives an object where it expected an array and either crashes or silently iterates the wrong thing. You find it as `map is not a function` in the browser. Wrap filtered results in `array_values` whenever the output leaves PHP as JSON."}],
 "interview": [
  {"q": "What does `declare(strict_types=1)` actually change?",
   "a": "It turns off implicit scalar coercion for calls written in that file, so passing a string to an `int` parameter throws a `TypeError` instead of converting. It is per file and it applies where the call is written, not where the function is defined. It does not affect internal functions, so `strlen(123)` still works, and it does not validate a string's contents. Return types are enforced under it too, which is how a function declared `int` that returns a float fails loudly."},
  {"q": "An array and an object are both assigned with `=`. What is copied?",
   "a": "The array is copied, lazily: PHP duplicates the storage when one of the two is written to. The object is not copied, the assignment copies the handle, so both names point at one instance, and that is also what happens when an object is passed to a function. `clone` makes a new instance with the same property values, and it is shallow, so a property holding another object is still shared until `__clone` clones it."},
  {"q": "Why does `foreach` by reference need an `unset` afterwards?",
   "a": "Because the loop variable stays bound to the last element after the loop ends, so a later loop that reuses the same name writes into the array instead of reading from it. The symptom is the last row duplicated and the rest correct, which looks like a data problem rather than a reference problem. I either `unset($row)` immediately after the loop or avoid the reference and build a new array, which is easier to read and has no trap."},
  {"q": "What is the difference between `use ($x)` and `use (&$x)` in a closure?",
   "a": "`use ($x)` copies the value at the moment the closure is created, and the copy lives in the closure, so changes inside it persist across calls but the outer variable never changes. `use (&$x)` captures the variable slot, so the closure and the outer scope see the same value. Arrow functions capture by value automatically and cannot capture by reference."},
  {"q": "When would you use a generator instead of building an array?",
   "a": "When the data is larger than the memory I want to spend, or when the first result is useful before the last one exists: a CSV export, a log reader, a paginated API crawl. The generator holds one item at a time, and `finally` closes the resource when it finishes or is destroyed. I would not use one where the caller needs to iterate twice, because a generator is single use, or where the collection is small enough that an array is simpler to debug."},
  {"q": "`Iterator` or `IteratorAggregate`?",
   "a": "`IteratorAggregate` almost always, with `getIterator()` returning a generator. It is one method, the state lives in the generator rather than in object properties that must be reset, and it is much harder to get wrong. `Iterator` is for the case where the iteration state has to be inspected or manipulated from outside, and then I implement all five methods and test `rewind` carefully, because `foreach` calls it first."},
  {"q": "When is `__get` called, and when is it not?",
   "a": "It is called when the property is inaccessible from the calling scope: undefined, private or protected. A public property never triggers it, which is why a class with one public property and a `__get` behaves inconsistently. `isset()` and `empty()` call `__isset` instead, so a class with `__get` and no `__isset` reports every dynamic property as not set, which is a bug that hides in plain sight."},
  {"q": "What is the difference between `self::` and `static::`?",
   "a": "`self::` is bound at compile time to the class the code is written in. `static::` is bound at call time to the class that was actually called, which is late static binding. That is why an inherited `create()` that returns `new static()` returns the child class, and why a trait's `static::class` names the class that used the trait rather than the trait itself."},
  {"q": "Trait, interface or abstract class?",
   "a": "An interface describes a contract with no implementation, and it is what type hints should require. An abstract class shares state and partial implementation, and a class can extend only one. A trait copies methods into the class that uses it, which is the answer when several unrelated classes need the same behaviour, at the cost that two traits with the same method collide until the class resolves it with `insteadof` and `as`."},
  {"q": "How do you sort by two fields, and what changed in PHP 8?",
   "a": "`usort` with a comparator that returns the spaceship of the first field and falls back with `?:` to the second, for example `($b['qty'] <=> $a['qty']) ?: ($a['name'] <=> $b['name'])` for quantity descending then name ascending. PHP 8.0 made the sort functions stable, so equal elements keep their input order and a two-pass sort works, which it did not before."},
  {"q": "Why did `json_encode` return an object instead of an array?",
   "a": "Because the array's keys are not a sequence from zero. `array_filter` keeps the keys of the elements it keeps, and `json_encode` encodes an array with gaps as an object with string keys. The fix is `array_values` before encoding. The same thing happens after `unset($list[0])`, which is the other way people create the gap."},
  {"q": "How do you tell a missing field from an empty one in a form?",
   "a": "`isset` tells me the key exists and is not null, `array_key_exists` tells me it exists even when the value is null, and `empty` tells me the value is falsy, which conflates `0`, `\"0\"`, `\"\"` and null. For a form I check `isset` first, then compare the value strictly, so a quantity of zero is accepted and a missing field is rejected. `empty` never appears in that code."}],
 "practice": [
  {"task": "Write a generator that streams a CSV, a `usort` that sorts by two fields, and a class with `__get`/`__isset` that throws on an unknown key. Then break each one deliberately.",
   "good": "The generator's file handle closes in `finally`, the sort is stable and reads in one line, and the magic pair agree with each other. A good answer shows the failure of each version without the fix, because that is what makes the fix memorable."},
  {"task": "Take a `foreach` by reference that mutates rows, remove the reference without changing the output, and prove it with the same data.",
   "good": "The same output array from a version that builds new rows, and an explanation of why the reference version needed `unset`. A good answer also says which one is easier to review, since that is the real reason to change it."},
  {"task": "Build a small settings object twice: once with an array and `??`, once with an enum and readonly properties, and compare what a typo does in each.",
   "good": "The array version returns null and the feature silently disables; the typed version fails at construction. A good answer names which one belongs at the boundary where the data comes from outside, and which one belongs inside the application."}],
 "next": [
  ("PHP manual, language reference", "https://www.php.net/manual/en/langref.php"),
  ("PHP manual, generators", "https://www.php.net/manual/en/language.generators.php"),
  ("PHP manual, references explained", "https://www.php.net/manual/en/language.references.php"),
  ("PHP: The Right Way", "https://phptherightway.com/"),
 ],
}

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "debugging", "fundamentals", "practical",
                   "fundamentals", "debugging", "fundamentals", "fundamentals", "practical",
                   "debugging", "practical"]
