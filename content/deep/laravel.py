# -*- coding: utf-8 -*-
"""Deep page: Laravel."""

from diagrams import chain, steps

PAGE = {
 "title": "Laravel",
 "standfirst": "Laravel is the framework that makes a PHP product possible in a weekend and makes it slow in six months. The difference is knowing what it does for you: the container, Eloquent, queues, and the deploy commands nobody mentions.",
 "what": {
  "plain": "Laravel is a full stack PHP framework: routing, an ORM called Eloquent, migrations, validation, authorization, queues, caching, mail, and a command line tool that generates most of the files. It is opinionated, which is why a new project has an answer for every common problem on day one, and why the answers are invisible until you read the framework. Laravel 11 and 12 slimmed the skeleton down: one bootstrap file, no HTTP kernel class, middleware configured in code.",
  "picture": "A team ships an admin dashboard in three weeks. At 200 orders it loads in 300ms. At 40,000 it takes nine seconds, because a Blade loop calls $order->customer->name for every row: 40,001 queries for one page. Adding with('customer') takes it to 4 queries and 180ms, and turning on preventLazyLoading makes the next one fail in development instead of in production.",
  "aside": "Laravel is not magic, it is a container plus conventions. Every error that looks mysterious, a class not found, env returning null, a 419, a job that runs twice, is one convention being broken in a place you did not know existed.",
 },
 "why": {
  "problem": "Laravel is the fastest way to a working PHP product with auth, payments and a queue, and it is what a large share of agencies and startups in India and Europe build on. It is also the framework most likely to be handed to you as an existing codebase, with a deploy script that half works and a queue that silently stopped.",
  "before": "Before frameworks, a PHP app was a folder of scripts with a database connection at the top of each one. Laravel brought structure that Symfony had proved: one entry point, a router, dependency injection, migrations as code. That structure is why a Laravel codebase can be read by someone who has never seen it.",
  "aside": "The trade: you get speed and convention, and you take on a framework that will do the wrong thing efficiently if you do not know which method is lazy, which command caches, and which job runs twice.",
 },
 "concepts": [
  {"name": "One request, one kernel: the lifecycle and the container",
   "body": "Every request enters through public/index.php, boots the application, and is handed to the HTTP kernel, which runs a stack of global middleware, resolves the route, runs route middleware, calls the controller, and turns the result into a response. In Laravel 11 and later the kernel is configured in bootstrap/app.php rather than a class you can read, which is why so many tutorials look out of date. The container is the part worth understanding: it is a registry that builds classes for you, resolving constructor type hints recursively, and it holds bindings for interfaces so a controller can ask for a PaymentGateway and receive StripeGateway in production and FakeGateway in tests. Facades like Cache and DB are shortcuts into that container, not static classes. Two consequences matter in practice. First, a class with a heavy constructor is built on every request that resolves it, so work belongs in the method, not the constructor. Second, when a binding is missing you get a clear error naming the class, and when a config value is read at boot instead of at use, it freezes for the life of the process, which is exactly what config:cache does on purpose.",
   "code": r"""// routes/web.php
Route::get('/orders/{order}', [OrderController::class, 'show'])
    ->middleware(['auth', 'can:view,order']);

// app/Http/Controllers/OrderController.php
final class OrderController
{
    public function __construct(private readonly OrderRepository $orders) {}

    public function show(Order $order): View
    {
        return view('orders.show', ['order' => $this->orders->withLines($order)]);
    }
}

// app/Providers/AppServiceProvider.php: one place that decides the concrete class
public function register(): void
{
    $this->app->bind(OrderRepository::class, EloquentOrderRepository::class);
}

// the error that means the container could not build it
// Target [App\Repositories\OrderRepository] is not instantiable.""",
   "lang": "php"},
  {"name": "Eloquent, relationships, and the N+1 that hides in a Blade loop",
   "body": "An Eloquent model is a class per table with relationships declared as methods: hasMany, belongsTo, belongsToMany, hasOne. Reading a relationship property triggers a query the first time it is touched, which is convenient in a controller and fatal in a loop. That is the N+1: one query for the list, then one per row for the relation, so a page with 200 rows issues 201 queries and each one costs a network round trip. The fix is eager loading with with() on the query, or load() after the fact, which turns 201 queries into 2. Laravel gives you a way to make this a development error instead of a production surprise: Model::preventLazyLoading() in a service provider, so any lazy load throws while you are building the feature. Eloquent also hides memory: get() loads every row into models, which for a report over 200,000 rows exhausts memory, so use chunkById or cursor for anything unbounded. And every model is a query builder, so a where on a relationship is a join or a subquery you should read with toSql() before you trust it.",
      'code': r"""// the N+1: 1 query for orders, then one per order for the customer
$orders = Order::where('status', 'paid')->get();          // 1
foreach ($orders as $order) { echo $order->customer->name; } // 1,200 more

// the fix: 2 queries, one for each table
$orders = Order::with('customer:id,name')->where('status', 'paid')->get();

// nested and counted, without loading the rows
$orders = Order::withCount('lines')->with('customer')->paginate(50);

// make it an error in development, not an incident in production
// AppServiceProvider::boot()
Model::preventLazyLoading(! app()->isProduction());

// unbounded reports: never get() 200k models
$handle = fopen('php://temp', 'w');
Order::where('status', 'paid')->chunkById(500, function ($orders) use ($handle) {
    foreach ($orders as $order) { fputcsv($handle, [$order->id, $order->total]); }
});""",
   "lang": "php"},
  {"name": "Migrations, and the deploy that runs them",
   "body": "A migration is a PHP file with an up() and a down(), and the migrations table records which have run. That gives you a schema history in git, which is the point. The rules that keep it safe are learned from one bad deploy. Never edit a migration that has already run anywhere, because the database will not re-run it and the two environments silently diverge. Always write down(): a rollback you cannot perform is not a rollback. Test the migration against a copy of production data, not an empty database, because an empty table accepts a NOT NULL column instantly and forty million rows do not. In MySQL a schema change is not transactional, so a migration that fails halfway leaves the earlier statements applied, which is why migrations belong in their own deploy step with a backup and a plan, not in a request. For a large table, add the column nullable, backfill in batches from a command or a job, then add the constraint in a later migration, and run the whole thing when traffic is low.",
   "code": r"""// database/migrations/2026_12_28_000000_add_courier_to_orders.php
return new class extends Migration {
    public function up(): void
    {
        Schema::table('orders', function (Blueprint $t) {
            $t->foreignId('courier_id')->nullable()->after('status');   // no rewrite
        });
    }
    public function down(): void
    {
        Schema::table('orders', function (Blueprint $t) { $t->dropColumn('courier_id'); });
    }
};

# the deploy steps, in order
php artisan down --render="errors::503"     # optional maintenance page
php artisan migrate --force                 # --force is required in production
php artisan optimize                        # config, routes, views, events
php artisan up

# and the checks before any of that
php artisan migrate --pretend               # the SQL it will run
php artisan migrate:status                  # what has and has not run""",
   "lang": "bash"},
  {"name": "Validation, Form Requests, and where it belongs",
   "body": r"""Validation in Laravel is a set of rules applied to the request before your code sees it. The quick version is a validate() call in the controller with an array of rules, which returns the validated data and redirects back with errors on failure. The version that scales is a FormRequest: a class with rules(), authorize(), messages() and prepareForValidation(), which keeps a controller down to three lines and makes the rules testable on their own.

Rules worth knowing by heart: required, nullable, string, max, email, exists and unique with the table and column named, confirmed for password fields, in for a fixed set, and Rule::enum for PHP enums. unique:users,email quietly ignores soft deleted rows unless you add the ignore clause, which is the classic duplicate email bug. prepareForValidation is where you normalise, lowercasing an email or trimming a phone number, before the rules run, which is better than validating something you then transform.

And validation is not authorization: a valid payload from the wrong user is still the wrong payload, which is why authorize() exists on the same class and why a FormRequest that returns true from authorize() by habit is a hole. The mistake this prevents: rules that live in a controller and are copied into the next controller, where one copy loses the unique constraint and the duplicate slips through.""",
   "code": r"""final class StoreOrderRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('create', Order::class);   // not a validation rule
    }

    protected function prepareForValidation(): void
    {
        $this->merge(['email' => strtolower(trim((string) $this->email))]);
    }

    public function rules(): array
    {
        return [
            'email'      => ['required', 'email', 'max:255',
                             Rule::unique('users', 'email')->ignore($this->user()?->id)],
            'items'      => ['required', 'array', 'min:1', 'max:50'],
            'items.*.sku'   => ['required', 'string', Rule::exists('products', 'sku')],
            'items.*.qty'   => ['required', 'integer', 'min:1', 'max:99'],
            'coupon'     => ['nullable', 'string', 'max:32'],
        ];
    }
}

// the controller stays boring
public function store(StoreOrderRequest $request) { return Order::create($request->validated()); }""",
   "lang": "php"},
  {"name": "Middleware, gates, policies: authorization that denies by default",
   "body": "Middleware wraps the request before and after the controller: authentication, CSRF, rate limiting, and your own checks. Authorization is a separate layer with two shapes. A gate is a closure that answers a question about a model or nothing at all: Gate::define('update-post', fn($user, $post) => $user->id === $post->user_id). A policy is a class per model with methods named after abilities: viewAny, view, create, update, delete, restore. Laravel resolves the policy by convention from the model name, so App\\Models\\Order gets App\\Policies\\OrderPolicy with no registration. The important design decision is to deny by default: put the check in the route with ->can('update', 'order'), or in the controller with $this->authorize('update', $order), so a new endpoint cannot exist without a decision. The failure mode is a controller that checks authorization inside an if for the update method but not for the destroy method next to it. The other is checking ownership in the query, which works until a second endpoint forgets the where clause.",
   "code": r"""// app/Policies/OrderPolicy.php: discovered automatically
final class OrderPolicy
{
    public function view(User $user, Order $order): bool
    {
        return $user->id === $order->user_id || $user->isAdmin();
    }
    public function update(User $user, Order $order): bool
    {
        return $user->id === $order->user_id && $order->status === 'created';
    }
}

// route level: the check cannot be forgotten in a controller
Route::put('/orders/{order}', [OrderController::class, 'update'])
    ->middleware(['auth', 'can:update,order']);

// controller level, same thing in code
$this->authorize('update', $order);

// blade: renders nothing when false, which is why the server check still matters
@can('update', $order) <a href="{{ route('orders.edit', $order) }}">Edit</a> @endcan

// the error when a policy method is missing
// Call to undefined method App\Policies\OrderPolicy::delete()""",
   "lang": "php"},
  {"name": "Queues, jobs, retries, and idempotency",
   "body": "A job is a class with a handle method that implements ShouldQueue, dispatched with dispatch() and run by a worker process, not by the request. That moves the slow part out of the user's wait: sending mail, calling a payment provider, generating a PDF. The settings that matter are on the job: tries is how many attempts before it lands in the failed_jobs table, backoff is the delay between them (exponential for anything that talks to another service), timeout is the wall clock limit per attempt, and retryUntil is an absolute deadline. The worker needs --tries and --timeout too, and the timeout must be shorter than the worker's, or the worker kills the process mid job and the job runs again from the start. That is why every job must be idempotent: a retry is normal, not exceptional. Write the write so a second run changes nothing, with a unique constraint, an upsert, or a status guard. After a deploy, queue:restart is required, because a worker loads your code once at boot and keeps running the old version for days, which is how a fixed bug keeps happening in production.",
   "code": r"""final class SendOrderConfirmation implements ShouldQueue
{
    use Queueable;
    public int $tries = 5;
    public array $backoff = [10, 60, 300];      // seconds between attempts
    public int $timeout = 20;
    public bool $deleteWhenMissingModels = true;

    public function __construct(public readonly int $orderId) {}

    public function handle(Mailer $mailer): void
    {
        $order = Order::find($this->orderId);
        if (! $order || $order->confirmation_sent_at) return;   // idempotent
        $mailer->send($order);
        $order->forceFill(['confirmation_sent_at' => now()])->save();
    }
}

// dispatch after the transaction commits, or the worker may not see the row
DB::afterCommit(fn() => SendOrderConfirmation::dispatch($order->id));

# the worker, supervised, with limits that match the job
php artisan queue:work --tries=5 --timeout=20 --max-time=3600

# after every deploy
php artisan queue:restart

# and the two commands that matter at 2am
php artisan queue:failed
php artisan queue:retry all""",
   "lang": "php"},
  {"name": "Caching, and the deploy commands that make or break it",
   "body": "Laravel caches at three levels. The application cache is Cache::remember('key', $ttl, fn() => $value), backed by file, database, Redis or Memcached, and it is the one you use for expensive queries. The framework caches are config, routes, views and events, written by php artisan optimize (or config:cache, route:cache, view:cache individually), and they are not optional in production: cached config and routes are the difference between 40ms and 8ms of boot time on a small app. The trap is that config:cache reads every config file once and freezes it, so a call to env() anywhere outside a config file returns null afterwards. That single fact explains a whole class of bug where a feature works locally and silently does nothing in production. Cache invalidation is the other half: Cache::forget on write, or a version prefix, and remember that file and database drivers do not support tags, so a tagged cache written on Redis fails on a box configured with file. Every deploy should end with optimize, and every rollback should end with optimize too, or the old cached routes point at new code.",
   "code": r"""// the pattern that pays for itself: one query per hour, not per request
$stats = Cache::remember("stats:{$userId}", now()->addMinutes(10), fn() =>
    Order::where('user_id', $userId)->selectRaw('count(*) c, sum(total) t')->first()
);

// invalidate on write, in the same place that writes
Cache::forget("stats:{$userId}");

// config caching: env() is only valid inside config files
// config/services.php
'stripe' => ['key' => env('STRIPE_KEY')],

// app code reads the config, never the env
$key = config('services.stripe.key');

# the deploy tail
php artisan optimize        # config, routes, views, events
php artisan queue:restart   # workers pick up the new code
# and the symptom when you forget the first one
# Call to a member function on null, on a line that reads env('STRIPE_KEY')""",
   "lang": "bash"},
  {"name": "Testing: feature tests, factories, and RefreshDatabase",
   "body": "Laravel's test suite is the part of the framework that pays back fastest, because a feature test can hit a real route with a real database and assert on the response and the rows. Three tools do most of the work. RefreshDatabase migrates a test database once and wraps each test in a transaction, so tests are isolated and fast. Factories build models with sensible defaults and states, so a test says Order::factory()->paid()->create() instead of twenty lines of setup. Fakes replace the outside world: Http::fake for an API, Bus::fake to assert a job was dispatched without running it, Event::fake, Mail::fake, Queue::fake. The assertions that catch real bugs are the boring ones: assertDatabaseHas after a post, assertForbidden for the user who should not pass a policy, and a query count assertion on a list page, which is how an N+1 gets caught before a customer finds it. Run the suite in CI on every push, against the same PHP version and database engine as production, because SQLite accepts queries MySQL rejects.",
   "code": r"""it('forbids a user from updating another users order', function () {
    $order = Order::factory()->create();
    $stranger = User::factory()->create();

    $this->actingAs($stranger)
        ->put("/orders/{$order->id}", ['status' => 'paid'])
        ->assertForbidden();
});

it('lists orders with a fixed number of queries', function () {
    Order::factory()->count(30)->has(Customer::factory())->create();
    DB::enableQueryLog();

    $this->actingAs(User::factory()->create())->get('/orders')->assertOk();

    expect(count(DB::getQueryLog()))->toBeLessThan(6);   // catches an N+1
});

it('dispatches the confirmation once', function () {
    Queue::fake();
    $this->post('/orders', ['items' => [['sku' => 'A1', 'qty' => 1]]]);
    Queue::assertPushed(SendOrderConfirmation::class, 1);
});""",
   "lang": "php"},
    {
      'name': "Routing and route model binding",
      'body': r"""A route maps a method and a URI to an action, and the two files that hold them are not interchangeable: routes/web.php gets the session, CSRF protection and cookie encryption, while routes/api.php is stateless and prefixed. A parameter in braces is passed to the action, and a type-hinted model with the same name as the parameter is resolved for you: {order} plus Order $order means Laravel queries the row and returns a 404 when it does not exist, before your code runs.

That binding is where most of the value sits. The default key is the primary key, and getRouteKeyName() changes it to something like an order number without changing the URL shape. A nested resource adds scope: /orders/{order}/lines/{line} with ->scopeBindings() resolves the line through the order, so a line that belongs to a different order is a 404 rather than a row you now have to remember to check. Route caching is the production step, and it only works when every route is a controller action, because a closure cannot be serialised.

A worked case: the nested route with scoped bindings, an order number as the key, and a constraint that keeps a non-numeric segment out of the controller. The mistake this prevents: binding the order and then querying the line by the id from the URL. The URL then accepts any line id in the database, which is an insecure direct object reference, and it is the kind of bug that survives review because the code looks like it is using the framework properly.""",
      'code': r"""// routes/web.php
use App\Models\Order;

Route::get('/orders/{order}', [OrderController::class, 'show'])->name('orders.show');

Route::get('/orders/{order}/lines/{line}', [LineController::class, 'show'])
    ->scopeBindings();            // a line from another order is a 404, not a row

// a different key without changing the URL
class Order extends Model
{
    public function getRouteKeyName(): string { return 'number'; }   // /orders/ORD-1042
}

// constraints, a fallback, and the commands that prove the table
Route::get('/orders/{number}', [OrderController::class, 'byNumber'])->whereNumber('number');
Route::fallback(fn () => response()->view('errors.404', [], 404));

// php artisan route:list --path=orders
// php artisan route:cache          (fails if any route is a closure)""",
      'lang': "php",
    },
    {
      'name': "Scheduling",
      'body': r"""Laravel's scheduler is one cron entry and a schedule defined in code: the cron line runs schedule:run every minute, and the schedule decides which tasks are due at that minute. In current versions the definition lives in routes/console.php with the Schedule facade; earlier versions put it in the console kernel's schedule() method. Tasks are closures or artisan commands, with frequency methods such as everyFifteenMinutes, hourlyAt and dailyAt, a timezone, and guards that matter more than the frequency.

The guards are what keep a schedule from becoming an incident. withoutOverlapping() takes a lock so a run that is still going is not started again, onOneServer() ensures a single host runs the task when the app is deployed to several, and runInBackground() stops a long task from delaying the rest of the minute's work. Both locks need a shared cache store, so a schedule that behaves on one box can double-run on three. A worked case: a nightly invoice run at 02:00 in the business timezone, guarded by both locks, with its output appended to a log file, and a separate queue job for the part that takes forty minutes.

The mistake this prevents: a task that takes forty minutes scheduled every fifteen. Nothing overlaps in testing because the task is fast there, and in production four copies run at once, each writing the same rows. The frequency was never the problem; the missing lock was.""",
      'code': r"""// routes/console.php   (Laravel 11+; earlier: app/Console/Kernel.php -> schedule())
use Illuminate\Support\Facades\Schedule;

Schedule::command('invoices:generate --day=today')
    ->dailyAt('02:00')
    ->timezone('Asia/Kolkata')
    ->withoutOverlapping(30)          // the lock expires after 30 minutes
    ->onOneServer()                   // one host only; needs a shared cache store
    ->appendOutputTo(storage_path('logs/invoices.log'));

Schedule::command('reports:warm')
    ->everyFifteenMinutes()
    ->when(fn () => now()->hour < 6)
    ->runInBackground();

// the only cron entry, on every app host - the guards are in the schedule
// * * * * * cd /var/www/app && php artisan schedule:run >> /dev/null 2>&1

// php artisan schedule:list""",
      'lang': "php",
    },
    {
      'name': "Octane and performance",
      'body': r"""Octane keeps the application booted in memory and serves requests from a pool of workers through Swoole or RoadRunner, so the framework bootstrap, the service providers and the container are built once per worker instead of once per request. On a small app that is the difference between tens of milliseconds and single digits, and it is the cheapest large win available without changing application code.

The price is that everything you put in the container now lives longer than a request. A singleton that caches the current user's permissions, a static property that accumulates ids, a service that stores the request in a constructor: all of these are fine under the classic lifecycle and become cross-request state under Octane, which is how one user's data appears in another user's response. Configuration is read once at boot, so env() behaves as it does under config:cache, and a deploy needs octane:reload because the workers are still running the old code. Workers also need recycling: a max-requests limit caps the memory a slow leak can consume.

A worked case: a permission cache bound as a singleton that memoises by user id, correct before Octane and a data leak after it, fixed by scoping the binding to the request or clearing it in a terminating callback. The mistake this prevents: turning on Octane to fix a slow page without auditing singletons and static state first, then chasing an intermittent bug that looks like a caching problem in the database.""",
      'code': r"""# .env
OCTANE_SERVER=roadrunner        # or swoole
OCTANE_WORKERS=8
OCTANE_MAX_REQUESTS=500         # recycle a worker after 500 requests

# php artisan octane:start --workers=8 --max-requests=500
# php artisan octane:reload        <- after every deploy, or the old code keeps serving

// the bug Octane exposes: a singleton that remembers the first user it saw
class PermissionCache
{
    private array $cache = [];                     // lives as long as the worker

    public function for(User $user): array
    {
        return $this->cache[$user->id] ??= $user->load('roles')->roles->pluck('name')->all();
    }
}

// the fix: bind it per request instead of as a singleton
$this->app->scoped(PermissionCache::class);        // a fresh instance per request""",
      'lang': "php",
    },
 ],
 "worked": [
  {"title": "The dashboard that made 412 queries",
   "problem": "An admin order list loads in 300ms with 200 rows and 9 seconds with 40,000. The database is healthy, the query log shows one slow page rather than one slow query, and nobody can reproduce it locally because the seed data has twelve orders.",
   "steps": [
    {"text": "Count the queries before optimising anything. The number is the diagnosis.",
     "code": r"""DB::listen(fn($q) => logger($q->sql, ['ms' => $q->time, 'bindings' => $q->bindings]));
// or in a test
DB::enableQueryLog(); $this->get('/admin/orders'); count(DB::getQueryLog());  // 412""",
     "lang": "php"},
    {"text": "Find the loop. It is almost always a Blade template reading a relationship inside @foreach.",
     "code": r"""@foreach ($orders as $order)
  <tr><td>{{ $order->customer->name }}</td><td>{{ $order->lines->count() }}</td></tr>
@endforeach
{{-- 1 query for the page, then 2 per row: 411 more --}}""",
     "lang": "php"},
    {"text": "Eager load exactly what the view reads, with column lists so the join does not pull whole rows.",
     "code": r"""$orders = Order::query()
    ->with('customer:id,name')
    ->withCount('lines')
    ->orderByDesc('created_at')
    ->paginate(50);""",
     "lang": "php"},
    {"text": "Make the next one fail in development instead of in production.",
     "code": r"""// AppServiceProvider::boot()
Model::preventLazyLoading(! app()->isProduction());
// LazyLoadingViolationException: Attempted to lazy load [customer] on model [App\Models\Order]""",
     "lang": "php"},
    {"text": "Assert the query count in a test, so the regression is caught by CI rather than by a customer.",
     "code": r"""it('loads the admin list in a fixed number of queries', function () {
    Order::factory()->count(30)->has(Customer::factory())->create();
    DB::enableQueryLog();
    $this->actingAs(User::factory()->admin()->create())->get('/admin/orders')->assertOk();
    expect(count(DB::getQueryLog()))->toBeLessThan(6);
});""",
     "lang": "php"}],
   "final": "A query count used as the measurement, the loop found in the template, and a test that makes the next N+1 a red build."},
  {"title": "The job that charged the customer twice",
   "problem": "A payment job times out at 30 seconds, the queue retries it, and a handful of customers are charged twice. The logs show two successful charges for one order and nobody can reproduce it on demand.",
   "steps": [
    {"text": "Reproduce the retry deliberately, which is the only reliable way to see it.",
     "code": r"""// a test that runs the job twice, exactly as the queue would after a timeout
$job = new ChargeOrder($order->id);
$job->handle($gateway);
$job->handle($gateway);
$this->assertSame(1, Payment::where('order_id', $order->id)->count());   // fails""",
     "lang": "php"},
    {"text": "Make the charge idempotent with a key the gateway understands, not with a flag in memory.",
     "code": r"""$payment = Payment::firstOrCreate(
    ['order_id' => $this->orderId],
    ['status' => 'pending', 'amount' => $order->total]
);
if ($payment->status === 'succeeded') return;          // already done

$result = $gateway->charge($order->total, [
    'idempotency_key' => "order-{$this->orderId}",      // the gateway dedupes
]);
$payment->update(['status' => $result->status, 'reference' => $result->id]);""",
     "lang": "php"},
    {"text": "Set the timeouts so the worker and the job agree, and give the job a deadline rather than infinite retries.",
     "code": r"""public int $tries = 3;
public int $timeout = 25;          // less than the worker's 30
public array $backoff = [30, 120];
public function retryUntil(): DateTime { return now()->addHours(2); }

# php artisan queue:work --timeout=30 --tries=3""",
     "lang": "bash"},
    {"text": "Constrain it in the database too, so a bug in the code cannot produce two rows.",
     "code": r"""Schema::table('payments', function (Blueprint $t) {
    $t->unique('order_id');        // one payment row per order, full stop
});""",
     "lang": "php"},
    {"text": "Check the evidence after a week: duplicate charges, failed jobs, and retries per job.",
     "code": r"""select order_id, count(*) from payments group by order_id having count(*) > 1;  -- 0
php artisan queue:failed   -- empty
# retries: 1,204 jobs, 3 retried, 0 duplicated""",
     "lang": "bash"}],
   "final": "A retry reproduced in a test, an idempotency key at the gateway, a deadline on the job, and a unique index that makes a double charge impossible."},
  {"title": "The deploy where env() stopped working",
   "problem": "A feature reads env('FEATURE_FLAGS_URL') in a service class. It works on every developer machine and on staging. In production the flag silently returns null and the feature turns itself off, with no error in the log.",
   "steps": [
    {"text": "Confirm the difference between the environments: production is the only one that runs the optimise step.",
     "code": r"""grep -n "optimize\|config:cache" deploy.sh
# php artisan optimize     <- present in production only
php artisan about | grep -i cache""",
     "lang": "bash"},
    {"text": "Reproduce locally in one command, which turns a mystery into a rule.",
     "code": r"""php artisan config:cache
php artisan tinker --execute="dump(env('FEATURE_FLAGS_URL'));"   // null
php artisan tinker --execute="dump(config('services.flags.url'));" // the value""",
     "lang": "bash"},
    {"text": "Move the value into a config file, which is the only place env() is meant to be called.",
     "code": r"""// config/services.php
'flags' => [
    'url' => env('FEATURE_FLAGS_URL', 'https://flags.internal'),
],

// the service reads config, never env
final class FlagClient { public function __construct(private readonly string $url) {} }""",
     "lang": "php"},
    {"text": "Bind the config value in the container so the dependency is explicit and testable.",
     "code": r"""// AppServiceProvider::register()
$this->app->singleton(FlagClient::class, fn() => new FlagClient(config('services.flags.url')));""",
     "lang": "php"},
    {"text": "Add the check to CI, so the class of bug cannot come back.",
     "code": r"""# tests/Feature/ConfigCacheTest.php
public function test_no_env_calls_outside_config(): void {
    $files = File::allFiles(app_path());
    foreach ($files as $file) {
        $this->assertStringNotContainsString('env(', $file->getContents(), $file->getRelativePathname());
    }
}""",
     "lang": "php"}],
   "final": "A production-only failure reproduced with one command, the value moved to where the framework reads it, and a test that enforces the rule."},
  {"title": "The migration that broke the site for eleven minutes",
   "problem": "A deploy adds a NOT NULL column with a default to a 40 million row orders table. The migration runs, the table locks, every request that touches orders queues behind it, and the health check fails for eleven minutes.",
   "steps": [
    {"text": "Read what the migration will actually do before it runs, with the SQL in front of you.",
     "code": r"""php artisan migrate --pretend
# alter table `orders` add `courier_id` bigint not null default 0
# on MySQL 8 this is an instant add, on 5.7 with a default it rebuilds the table""",
     "lang": "bash"},
    {"text": "Split it into the three safe steps: add nullable, backfill in batches, then constrain.",
     "code": r"""// migration 1: nullable, no default, instant
$t->foreignId('courier_id')->nullable();
// a command, not a migration: backfill 5,000 rows per batch
Order::whereNull('courier_id')->chunkById(5000, fn($rows) => /* update */);
// migration 2: the constraint, after the data is there
$t->foreignId('courier_id')->nullable(false)->change();""",
     "lang": "php"},
    {"text": "Take the deploy out of the request path: run migrations as their own step, with the app in maintenance mode and a backup taken first.",
     "code": r"""pg_dump -Fc app > /backups/app-$(date +%F-%H%M).dump
php artisan down
php artisan migrate --force
php artisan optimize && php artisan queue:restart
php artisan up""",
     "lang": "bash"},
    {"text": "Watch the lock while it runs, so you know within seconds instead of from a customer.",
     "code": r"""-- MySQL
select * from performance_schema.metadata_locks where lock_status = 'PENDING';
select id, time, state, info from information_schema.processlist where command != 'Sleep';""",
     "lang": "bash"},
    {"text": "Verify with the numbers that failed: deploy duration, lock waits, and 5xx during the window.",
     "code": r"""# before: 11m 20s of lock waits, 4,812 x 503
# after:  migration 0.4s, backfill 6m in the background, 0 x 5xx""",
     "lang": "bash"}],
   "final": "A migration read before it ran, split into steps that never hold a lock, and a deploy that can be measured instead of hoped for."},
 ],
 "mistakes": [
  {"title": "Calling env() outside a config file",
   "wrong": r"""// in a controller or a service
$key = env('STRIPE_SECRET');
$url = env('FEATURE_FLAGS_URL', 'https://flags.internal');""",
   "right": r"""// config/services.php
'stripe' => ['secret' => env('STRIPE_SECRET')],
// and in code
$key = config('services.stripe.secret');""",
   "why": "php artisan config:cache, which every production deploy runs, reads the config files once and freezes them, and from that point env() returns null outside a config file. The value is present in .env, present on staging where the cache is not built, and null in production with no error. You find it as a feature that is silently off, or a payment key that is empty on one environment only. Call env() only inside config files, read config() everywhere else, and add a test that greps app code for env( so it cannot come back."},
  {"title": "Reading a relationship inside a loop",
   "wrong": r"""$orders = Order::where('status', 'paid')->get();
foreach ($orders as $order) { echo $order->customer->name; }   // one query per row""",
   "right": r"""$orders = Order::with('customer:id,name')->where('status', 'paid')->get();""",
   "why": "A relationship is lazy by default, so the first access issues a query and a loop issues one per row. With 200 rows the page works and feels slow, with 40,000 it times out, and the database looks healthy because every individual query is fast. You find it as a page whose time scales with row count while query time stays flat. Eager load with with(), enable preventLazyLoading outside production so it throws while you build, and assert a query count in a test on any list page."},
  {"title": "Passing the whole request into a model",
   "wrong": r"""Order::create($request->all());          // every field the client sends
$user->update($request->all());""",
   "right": r"""Order::create($request->validated());   // only the rules you wrote""",
   "why": "all() includes anything the client chooses to send, so a hidden field like is_admin or total becomes writable unless fillable or guarded blocks it, and the bug is invisible in a form that never shows the field. You find it in a security review, or when a customer's total does not match the cart. Validate with a FormRequest and use validated(), keep fillable to an explicit list, and never bind a request array to a model without a rule for each key."},
  {"title": "Checking authorization in one action and forgetting the next",
   "wrong": r"""public function update(Order $order) {
    abort_unless($order->user_id === auth()->id(), 403);
    // ...
}
public function destroy(Order $order) { $order->delete(); }   // no check at all""",
   "right": r"""Route::delete('/orders/{order}', [OrderController::class, 'destroy'])
    ->middleware(['auth', 'can:delete,order']);""",
   "why": "Authorization written by hand inside each method is forgotten exactly once, and that once is a customer deleting another customer's order. It also drifts: the check on update and the check on destroy slowly disagree. You find it in a pen test, or in a support ticket that makes no sense. Put the check in the route or in a policy method, so a new endpoint has to make a decision, and test the forbidden case explicitly with assertForbidden."},
  {"title": "Running a queue worker with no limits and no restart",
   "wrong": r"""php artisan queue:work        # no --tries, no --timeout, started once in 2024""",
   "right": r"""php artisan queue:work --tries=3 --timeout=30 --max-time=3600
php artisan queue:restart     # part of every deploy""",
   "why": "Without limits a failing job retries until the queue gives up in a way nobody watches, and a job that hangs holds a worker forever, so the queue silently stops draining. Without a restart after deploy the worker keeps running the code it booted with, so a fix never takes effect and the same failure repeats for days. You find it as a queue depth that only grows, or a bug that is fixed in git and still happening. Set tries, timeout and backoff per job, supervise the worker so it restarts, run queue:restart in the deploy, and alert on failed_jobs and queue depth."},
 ],
 "interview": [
  {"q": "Walk me through what happens to a request in Laravel.",
   "a": "It enters public/index.php, the application boots and loads the service providers, and the HTTP kernel runs the global middleware. The router matches the path, runs route middleware such as auth and can, resolves the controller through the container, calls the action, and the returned response passes back out through the middleware. In Laravel 11 and later the kernel and middleware are configured in bootstrap/app.php instead of a Kernel class."},
  {"q": "What does the service container do, and what is a facade?",
   "a": "The container builds objects for you, resolving constructor type hints recursively and holding bindings so an interface maps to a concrete class. That is how a controller can ask for a repository and get the real one in production and a fake in tests. A facade is a static looking proxy that resolves a binding from the container, so Cache::get is really app('cache')->get, which is why facades are testable and why they can be swapped."},
  {"q": "A list page takes nine seconds at 40,000 rows. How do you find out why?",
   "a": "Count queries, not seconds: DB::listen or a query log in a test. If the count scales with the rows, it is an N+1 from a relationship read in a loop, and the fix is with() on the query. If the count is constant, the query itself is slow and needs an index or a smaller select. Then make it stay fixed with preventLazyLoading outside production and a query count assertion in the test suite."},
  {"q": "What is the difference between hasMany and belongsToMany?",
   "a": "hasMany is a one to many where the foreign key lives on the other table: a user has many orders, orders.user_id points back. belongsToMany is many to many through a pivot table: a product belongs to many categories and a category has many products, with a product_category table holding both keys. belongsTo is the inverse of hasMany and is what you call from the child side."},
  {"q": "Why does env() return null after config:cache?",
   "a": "config:cache compiles every config file into one PHP array and stops loading .env at runtime, so env() has no source to read outside a config file. It is a deliberate speed trade: one array read instead of parsing a file. The rule is that env() is only called inside config files, and application code reads config(), which is why a key that works on a laptop can be null in production."},
  {"q": "How do you make a queued job safe to retry?",
   "a": "Make the effect idempotent and give the job a bound. Idempotent means a second run changes nothing: a unique constraint, an upsert, a status guard, or an idempotency key passed to the external service. The bound means tries, backoff, a timeout shorter than the worker's, and retryUntil for a deadline. Then the retry is a normal event rather than a duplicate charge."},
  {"q": "Where does authorization belong in Laravel?",
   "a": "In a policy or a gate, enforced at the route with the can middleware or in the controller with authorize, and mirrored in the UI with @can. The point is deny by default: a new endpoint cannot exist without a decision, and the rule lives in one class per model instead of scattered if statements. Validation is separate: a valid payload from the wrong user is still the wrong payload."},
  {"q": "How do you write a migration that is safe on a large table?",
   "a": "Read the SQL first with migrate --pretend, then split it: add the column nullable with no default, backfill in batches from a command, and add the constraint in a later migration. Run migrations as their own deploy step with a backup and the app in maintenance mode, never inside a request, and check metadata locks while it runs. Test it against a copy of production, because an empty table accepts anything instantly."},
  {"q": "How do you test that a controller dispatches a job?",
   "a": "Queue::fake before the request, then Queue::assertPushed with the class and a closure on the payload. That asserts the intent without running the job, which belongs in its own test that calls handle directly with a fake gateway. The pair catches both the missing dispatch and the job that does the wrong thing."},
  {"q": "Design the checkout for a store: charge a card, create the order, send email.",
   "a": "The request validates, writes the order in a transaction with a status of pending, and dispatches a job after commit. The job charges the gateway with an idempotency key derived from the order id, writes a payment row with a unique constraint on order id, and updates the status. A second job sends the email, also idempotent, guarded by a sent timestamp. The webhook from the gateway is the authority on payment state, so it updates the same rows through the same guard, and retries collapse instead of duplicating."},
 ],
 "practice": [
  {"task": "Build a small orders API with policies, form requests and feature tests, and prove the authorization with a test that expects 403.",
   "good": "A stranger gets 403 on update and delete, the owner gets 200, and the check lives in a policy rather than in the controller. A good answer also shows the test for a validation failure and the query count on the list endpoint."},
  {"task": "Take a list page that issues more than a hundred queries and get it under six, then lock the number with a test.",
   "good": "Query count before and after, the specific with() calls, and a CI test that fails on a regression. A good answer mentions preventLazyLoading and why it is off in production."},
  {"task": "Write a queued job that charges a payment provider, then run it twice in a test and assert one payment row.",
   "good": "An idempotency key sent to the provider, a unique constraint on the row, tries and timeout set on the job, and a test that calls handle twice. A good answer explains what the worker does when the job exceeds its timeout mid charge."},
 ],
 "next": [
  ("Laravel documentation, the basics", "https://laravel.com/docs/12.x"),
  ("Laravel Eloquent relationships", "https://laravel.com/docs/12.x/eloquent-relationships"),
  ("Laravel queues", "https://laravel.com/docs/12.x/queues"),
  ("Laravel deployment and optimisation", "https://laravel.com/docs/12.x/deployment"),
 ],
}

COMPANY = [{
 "title": "A Laravel product on managed hosting",
 "context": "A small SaaS built on Laravel 12, deployed from GitHub to a managed PHP host: a web process running nginx and PHP-FPM, a queue worker process, a scheduler, MySQL, Redis for cache and sessions. The deploy is a pipeline rather than an upload, and every step in it exists because something broke without it. This is the shape most Laravel products actually have in 2026, and the failures below are the three that show up in the first year.",
 "flow": [
  {"step": "Build: dependencies from the lock file, assets built once",
   "code": r"""composer install --no-dev --optimize-autoloader --no-interaction
npm ci && npm run build

# vendor/ and node_modules/ are never in git, and composer.lock always is"""},
  {"step": "Migrate: a separate step, with the app paused",
   "code": r"""php artisan down --retry=30
php artisan migrate --force
php artisan up

# a migration that fails inside a request leaves the app half deployed"""},
  {"step": "Optimise: the step that decides whether the deploy took effect",
   "code": r"""php artisan optimize           # config, routes, views, events
php artisan queue:restart      # workers boot the old code until they restart
php artisan about | grep -i "cache"""},
  {"step": "Serve: a pool sized to memory, with the framework cache warm",
   "code": r"""pm.max_children = 30          # 2GB box, 50MB per worker
opcache.validate_timestamps=0  # reload FPM as part of the deploy
opcache.memory_consumption=256"""},
  {"step": "Queue: supervised workers with limits, and Horizon for visibility",
   "code": r"""php artisan horizon             # or queue:work under supervisor
# config/horizon.php: tries=3, timeout=60, balance=auto
# alert on: waiting > 100 for 5 minutes, failed jobs > 0"""},
  {"step": "Observe: logs, a health endpoint, and the version that is live",
   "code": r"""// routes/web.php
Route::get('/healthz', fn() => response()->json([
    'ok' => DB::select('select 1') !== null,
    'commit' => trim(file_get_contents(base_path('REVISION'))),
]));"""},
 ],
 "failures": [
  {"what": "A feature flag reads as null in production and the feature turns itself off, with no error logged",
   "why": "The code calls env() in a service class. config:cache runs on every deploy, and after that env() returns null outside config files because .env is no longer loaded. Staging never built the cache, so it worked there.",
   "fix": "Move every env() call into a config file, read config() in application code, and add a test that greps app code for env( so the pattern cannot return."},
  {"what": "A bug fixed in git keeps happening in production for days, and only for queued work",
   "why": "The queue worker loads the code once at boot and keeps running that version. The deploy restarted PHP-FPM but not the worker, so the web requests ran new code and the jobs ran old code, which is the worst possible split.",
   "fix": "php artisan queue:restart at the end of every deploy, Horizon or supervisor configured to restart the process, and a REVISION value written by the pipeline so /healthz can prove which code the web and the worker are running."},
  {"what": "The admin dashboard slows from 300ms to nine seconds as the customer count grows, and the database looks healthy",
   "why": "A Blade loop reads $order->customer->name and $order->lines->count() for every row, so the page issues one query per row. Each query is fast and the page is not, which is why database monitoring shows nothing wrong.",
   "fix": "Eager load with with() and withCount(), enable preventLazyLoading outside production so the next one throws during development, and assert a query count on list pages in the test suite."},
 ],
 "question": "A deploy goes out and a queued job keeps failing with the old error while the web app is fine. What are the first three things you check, and how would you have known before a customer told you?",
},
 {
  "title": "A Laravel API behind a mobile app, on separate worker and web fleets",
  "context": "A marketplace app: the mobile client talks to a Laravel API, a separate fleet of queue workers handles payouts and notifications, and the scheduler runs every minute. MySQL with one read replica, Redis for cache, sessions and queues. The split exists because a slow payout must never make the app feel slow, and because the two fleets scale for different reasons.",
  "flow": [
   {"step": "Route: every API route is versioned and rate limited per user",
    "code": r"""Route::prefix('v1')->middleware(['auth:sanctum', 'throttle:api'])->group(function () {
    Route::get('/orders', [OrderController::class, 'index']);
});"""},
   {"step": "Read: list endpoints read from the replica, writes go to the primary",
    "code": r"""'mysql' => ['read' => ['host' => ['replica.internal']], 'write' => ['host' => ['primary.internal']],
             'sticky' => true]"""},
   {"step": "Write: the request commits and hands slow work to a job",
    "code": r"""DB::transaction(fn() => $order->update(['status' => 'paid']));
DB::afterCommit(fn() => SendReceipt::dispatch($order->id)->onQueue('mail'));"""},
   {"step": "Work: queues are separated by latency budget, not by convenience",
    "code": r"""# supervisor: payouts, mail, default, each with its own worker count
php artisan queue:work --queue=payouts --tries=3 --timeout=60
php artisan queue:work --queue=mail,default --tries=3 --timeout=20"""},
   {"step": "Serve: cache the read heavy endpoints and bust them on write",
    "code": r"""$feed = Cache::remember("feed:{$userId}:{$page}", 120, fn() => Feed::forUser($userId, $page));
Cache::forget("feed:{$userId}:1");   // on a new post by someone they follow"""},
   {"step": "Observe: per endpoint latency, queue wait time, and the replica lag",
    "code": r"""select variable_value from performance_schema.global_status where variable_name = 'Seconds_Behind_Source';"""},
  ],
  "failures": [
   {"what": "Users see their own order missing for a few seconds right after placing it",
    "why": "The list endpoint read from the replica and the write went to the primary, so a read a moment after the write hit a replica that had not caught up yet. It looks like data loss and is only lag.",
    "fix": "Sticky reads for a short window after a write, or read the row from the primary by id on the order page, and alert on replica lag so a slow replica is visible before users notice."},
   {"what": "Payout jobs stop running for two hours and the queue depth alert fires too late",
    "why": "Payouts shared a worker with mail, and a mail provider outage made every send take 30 seconds, so the payout queue starved behind it. Nobody had separated the queues by latency budget.",
    "fix": "One queue per latency budget with its own workers, a timeout on every external call inside a job, and an alert on queue wait time rather than queue length."},
   {"what": "A cached feed shows a deleted post for two minutes after it is removed",
    "why": "The delete path removed the row and forgot the cache keys, and the cache key included a page number, so a fan-out of pages stayed warm.",
    "fix": "Invalidate by version: cache the key with a per-user version integer and bump it on write, so one increment clears every page at once."},
  ],
  "question": "A user posts a photo and pulls to refresh, and the post is not there for three seconds. Walk me through where that time goes, and which of those places you would fix in the code versus the infrastructure.",
 }
]

PROJECTS = [
 {"title": "A multi-tenant task API with policies and tests",
  "brief": "Users belong to teams, tasks belong to teams, and every endpoint is authorized by policy. A user from one team must get 403 on another team's task, and that must be proved by a test rather than by reading the code.",
  "time": "A weekend",
  "stack": "Laravel 12, MySQL or SQLite, Pest or PHPUnit, Sanctum for tokens",
  "steps": [
   {"text": "Model the tenancy first, with foreign keys that make a cross team row impossible to write by accident.",
    "code": r"""Schema::create('tasks', function (Blueprint $t) {
    $t->id(); $t->foreignId('team_id')->constrained(); $t->foreignId('user_id')->constrained();
    $t->string('title'); $t->string('status')->default('open'); $t->timestamps();
});"""},
   {"text": "Scope every query through the relationship, so the tenant filter cannot be forgotten.",
    "code": r"""Route::middleware('auth:sanctum')->group(function () {
    Route::apiResource('teams.tasks', TaskController::class)->scoped();
});
// controller: $team->tasks()->paginate()  never Task::all()"""},
   {"text": "Write the policy, and let convention wire it up.",
    "code": r"""final class TaskPolicy {
    public function view(User $u, Task $t): bool { return $u->teams->contains($t->team_id); }
    public function update(User $u, Task $t): bool { return $this->view($u, $t); }
}"""},
   {"text": "Test the forbidden path before the happy path, for every verb.",
    "code": r"""it('forbids a stranger', function () {
    $task = Task::factory()->create();
    $this->actingAs(User::factory()->create())
        ->patchJson("/teams/{$task->team_id}/tasks/{$task->id}", ['status' => 'done'])
        ->assertForbidden();
});"""},
   {"text": "Add the query count test on the index, so tenancy does not become an N+1.",
    "code": r"""expect(count(DB::getQueryLog()))->toBeLessThan(8);"""}],
  "done": ["Every verb has a 403 test for a user outside the team.",
           "No controller calls Task::all() or Task::find() directly.",
           "The index endpoint issues a fixed number of queries regardless of row count.",
           "A second team's task id in the URL returns 404 or 403, never data."],
  "learn": "That tenancy is a scoping decision made once in the routes and the relationships, and that policies plus tests are how you stop the one endpoint somebody forgets."},
 {"title": "A checkout with a queue that never double charges",
  "brief": "Create an order, charge a card in a job, send a receipt in another job, and make the whole thing survive retries, a worker timeout and a duplicate webhook.",
  "time": "Two weekends",
  "stack": "Laravel 12, Redis queue, a payment provider in test mode, MySQL",
  "steps": [
   {"text": "Write the order and its lines in one transaction, with a status that says nothing has been charged.",
    "code": r"""$order = DB::transaction(function () use ($request) {
    $order = Order::create(['user_id' => auth()->id(), 'status' => 'pending', 'total' => $total]);
    $order->lines()->createMany($request->validated()['items']);
    return $order;
});
DB::afterCommit(fn() => ChargeOrder::dispatch($order->id));"""},
   {"text": "Charge with an idempotency key and a unique payment row, so a retry cannot charge twice.",
    "code": r"""$payment = Payment::firstOrCreate(['order_id' => $order->id], ['status' => 'pending']);
if ($payment->status === 'succeeded') return;
$result = $gateway->charge($order->total, ['idempotency_key' => "order-{$order->id}"]);"""},
   {"text": "Bound the job: tries, backoff, timeout shorter than the worker, and a deadline.",
    "code": r"""public int $tries = 3; public int $timeout = 25;
public array $backoff = [30, 120];
public function retryUntil(): DateTime { return now()->addHours(2); }"""},
   {"text": "Treat the webhook as the authority and route it through the same guard.",
    "code": r"""Route::post('/webhooks/payments', function (Request $r) {
    abort_unless(hash_equals(config('services.pay.secret'), $r->header('X-Signature')), 403);
    Payment::where('reference', $r->input('id'))
        ->where('status', '!=', 'succeeded')
        ->update(['status' => $r->input('status')]);
    return response()->noContent();
})->withoutMiddleware(['csrf']);"""},
   {"text": "Prove it with tests that replay the job and the webhook twice.",
    "code": r"""it('charges once across a retry', function () {
    $job = new ChargeOrder($order->id);
    $job->handle($gateway); $job->handle($gateway);
    expect(Payment::where('order_id', $order->id)->count())->toBe(1);
});"""}],
  "done": ["Two job runs and two webhook deliveries leave one payment and one receipt.",
           "A worker killed mid job leaves no half charged order, and the retry completes it.",
           "failed_jobs is empty after a load test of 500 checkouts.",
           "The receipt job is guarded by a sent timestamp, not by hope."],
  "learn": "That a queue turns one request into several independent attempts, and that idempotency is the property that makes attempts safe. This is the most common Laravel interview scenario, and this project is the answer."},
 {"title": "A dashboard that stays fast at 100,000 rows",
  "brief": "An orders dashboard with filters, totals and a detail drawer that loads in under 300ms at 100,000 rows, with the query count and the response time both asserted in tests.",
  "time": "Two weekends",
  "stack": "Laravel 12, MySQL with seeded data, Redis cache, Pest",
  "steps": [
   {"text": "Seed the volume first. You cannot optimise what you have not measured at scale.",
    "code": r"""php artisan tinker --execute="Order::factory()->count(100000)->create();"""},
   {"text": "Eager load what the view reads, and select only the columns it shows.",
    "code": r"""Order::query()->with('customer:id,name')->withCount('lines')
    ->select('id','customer_id','total','status','created_at')
    ->orderByDesc('created_at')->paginate(50);"""},
   {"text": "Add the index the filters need, and check it with EXPLAIN rather than hoping.",
    "code": r"""Schema::table('orders', function (Blueprint $t) {
    $t->index(['status','created_at'], 'orders_status_created_idx');
});
DB::select('EXPLAIN SELECT id FROM orders WHERE status = ? ORDER BY created_at DESC LIMIT 50', ['paid']);"""},
   {"text": "Cache the aggregate numbers, which do not need to be exact to the second.",
    "code": r"""$totals = Cache::remember("totals:{$teamId}", 300, fn() =>
    Order::where('team_id', $teamId)->where('status','paid')
        ->selectRaw('count(*) as orders, sum(total) as revenue')->first()
);"""},
   {"text": "Lock the performance in with tests, so the next feature cannot quietly undo it.",
    "code": r"""it('loads the dashboard in under 8 queries', function () {
    Order::factory()->count(200)->create();
    DB::enableQueryLog();
    $this->actingAs($admin)->get('/dashboard')->assertOk();
    expect(count(DB::getQueryLog()))->toBeLessThan(8);
});"""}],
  "done": ["100,000 seeded rows, dashboard under 300ms locally, query count under 8.",
           "EXPLAIN shows the index in use for each filter combination.",
           "The totals come from cache and the page states how fresh they are.",
           "A CI test fails if the query count regresses."],
  "learn": "That Laravel performance is three decisions, not a package: what you eager load, what the database can index, and what you refuse to compute on every request."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "fundamentals", "debugging",
 "system design", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  'One request, one kernel: the lifecycle and the container': {
   "svg": chain([{'t': 'public/index.php', 's': 'the only entry point; loads the autoloader and boots the app', 'f': 'fails here: a stale optimized autoloader gives Class not found for a class that exists'}, {'t': 'Service providers', 's': 'register bindings and boot config for every request', 'f': 'fails here: heavy work in register() runs on every request, including health checks'}, {'t': 'HTTP kernel', 's': 'runs global middleware, then the router', 'f': 'fails here: a middleware that throws returns 500 before any route logic runs'}, {'t': 'Router and route middleware', 's': 'match the path, apply auth, can, throttle', 'f': 'fails here: no match is a 404, a failed can is a 403, a missing CSRF token is a 419'}, {'t': 'Controller and container', 's': 'build the controller with its dependencies, call the action', 'f': 'fails here: an interface with no binding is not instantiable, and the error names the class'}, {'t': 'Response', 's': 'view, JSON or redirect, back out through the same middleware', 'f': 'fails here: a Blade error inside the view throws after the action already wrote data'}]),
   "caption": 'Six steps from index.php to bytes, and what each one fails with.',
   "steps": steps(('public/index.php', "loads Composer's autoloader and boots the application kernel", 'an application instance with providers registered', 'an optimized autoloader built before a class was added means Class not found until composer dump-autoload runs'), ('Service providers', 'register container bindings and boot framework pieces like the database and queue', 'bindings in the container, and a booted framework', 'a provider that queries the database or calls an API on boot adds that cost to every request, including the health check'), ('HTTP kernel', 'runs global middleware such as trust proxies, CORS and maintenance mode', 'the request, possibly modified, or an early response', 'a throwing middleware returns 500 with an empty body, and the route never appears in the log'), ('Router and route middleware', 'match the path, then apply auth, can, throttle and signed', 'a resolved route and an authorized user', '401 for no session, 403 for a failed policy, 419 for a CSRF mismatch, 429 for the limiter: each one names a different fix'), ('Controller', 'receives validated input and coordinates the domain work', 'a response object, or an exception the handler renders', 'an unbound interface gives BindingResolutionException at resolve time, which is why it fails on the route and not at boot'), ('Response', 'renders the view or serializes the payload and returns through the middleware stack', 'HTTP status, headers and body', 'a Blade exception after a successful write means the user sees 500 while the order exists: the write belongs in a job or before the render')),
  },
  'Queues, jobs, retries, and idempotency': {
   "svg": chain([{'t': 'Request commits', 's': 'writes the order row, then dispatches a job', 'f': 'fails here: dispatching before commit, so the worker looks up a row that is not visible yet'}, {'t': 'Queue store', 's': 'holds the job payload in Redis, database or SQS', 'f': 'fails here: a closure or a model with a closure cannot be serialized'}, {'t': 'Worker picks it up', 's': 'runs handle() under tries and a timeout', 'f': 'fails here: timeout kills the process mid job, so the work is retried from the start'}, {'t': 'External call', 's': 'charges a card or sends mail, with an idempotency key', 'f': 'fails here: the call succeeds but the response is lost, so the retry charges again'}, {'t': 'Retry or fail', 's': 'backoff, then the failed_jobs table after the last try', 'f': 'fails here: nobody watches failed_jobs, so the work is simply never done'}, {'t': 'Deploy restarts workers', 's': 'queue:restart makes workers boot the new code', 'f': "fails here: without it the worker runs last week's code and the fix never lands"}]),
   "caption": 'A job is an attempt, not an event: six places it can run twice or not at all.',
   "steps": steps(('Request commits', 'writes the database rows and hands the job to the queue', 'a job class name and a serialized payload', 'dispatching inside a transaction lets the worker run before the commit, so it reads a row that does not exist yet: use afterCommit'), ('Queue store', 'persists the payload until a worker reserves it', 'a reserved job with an attempt count', "anything not serializable, a closure or a resource, fails at dispatch with Serialization of 'Closure' is not allowed"), ('Worker', 'calls handle, enforces the timeout and counts the attempt', 'a result, or an exception that decides retry or fail', "a timeout kills the process, so the job's own cleanup never runs and the next attempt starts from an unknown state"), ('External call', 'performs the side effect outside your database', 'a provider response, and a row recording it', 'the classic: the charge succeeds, the response is lost, the retry charges again unless an idempotency key is sent'), ('Retry or fail', 'applies backoff, then moves the job to failed_jobs', 'a row in failed_jobs with the exception', 'without alerting, failed_jobs grows silently and customers wait for emails that will never send'), ('Deploy', 'restarts workers so they load the new release', 'a worker process running the current code', 'skipping queue:restart leaves the old code running for days, which looks like a bug that will not die')),
  },
 },
 "company": {},
}

VIDEOS = {
 "One request, one kernel: the lifecycle and the container": {
  "id": "0M84Nk7iWkA", "title": "Laravel 12 in 11 hours - Laravel for Beginners Full Course",
  "channel": "The Codeholic", "length": "10:54:51", "views": "334K",
  "why": "A full course rather than one concept, and the first hour is the clearest free walkthrough of routing, middleware and the container in a current Laravel. At 334K views it is the most watched current course on the framework.",
 },
 "Eloquent, relationships, and the N+1 that hides in a Blade loop": {
  "id": "-oN4ry0b_io", "title": "Eloquent N+1 Query: All You Need to Know",
  "channel": "Laravel Daily", "length": "12:05", "views": "8.5K",
  "why": "Twelve minutes on exactly one bug, with the query count before and after and the preventLazyLoading switch. A small channel at 8.5K views, and the only video that treats the N+1 as the measurement problem it is.",
 },
 "Migrations, and the deploy that runs them": {
  "id": "PgeP3vsWbTc", "title": "Laravel Tutorial for Beginners #8 - Database Migrations",
  "channel": "Net Ninja", "length": "9:13", "views": "32K",
  "why": "Nine minutes building migrations from scratch with up and down explained, from a channel that teaches in small numbered steps. It predates Laravel 11, so the file location is older than the framework you will use.",
 },
 "Validation, Form Requests, and where it belongs": {
  "id": "lQQfENyrW8U", "title": "Laravel 13 Validation Tutorial - Beginner to Advanced | Form Requests and Custom Rules",
  "channel": "Code With ERaufi", "length": "14:13", "views": "525",
  "why": "The only current video that goes from inline validation to a FormRequest with custom rules in one sitting. It is a tiny channel at 525 views, and I would rather say that than send you to an eight year old video with more views.",
 },
 "Middleware, gates, policies: authorization that denies by default": {
  "id": "kZOgH3-0Bko", "title": "Laravel Roles and Permissions: All CORE Things You Need To Know",
  "channel": "Laravel Daily", "length": "16:32", "views": "250K",
  "why": "Gates, policies and the can middleware built against a real roles feature, which is how authorization actually arrives in a project. At 250K views it is the most watched treatment of the topic and it is still accurate.",
 },
 "Queues, jobs, retries, and idempotency": {
  "id": "D5tr7r2_i7E", "title": "Queues in Laravel: Main Things You Need to Know (Two Examples)",
  "channel": "Laravel Daily", "length": "12:18", "views": "39K",
  "why": "Two worked examples with tries, backoff and the failed jobs table, which is the part a tutorial usually skips. The Horizon video by DKA-DEVELOP covers the dashboard but not the retry semantics.",
 },
 "Caching, and the deploy commands that make or break it": {
  "id": "1zwsdl0eCwo", "title": "Ultimate Laravel Optimization Guide! (Queries, Queues, Caching, Infrastructure)",
  "channel": "David Grzyb", "length": "35:17", "views": "19K",
  "why": "Thirty five minutes covering config and route caching, query optimisation and queue tuning in one pass, which is the deploy checklist this concept describes. Under 20K views and still the most complete free version of that checklist.",
 },
 "Testing: feature tests, factories, and RefreshDatabase": {
  "id": "UkodVBJrp70", "title": "Laravel 11 Testing for Beginners: Pest-first Course",
  "channel": "Laravel Daily", "length": "6:43", "views": "6.7K",
  "why": "Six minutes from an empty test directory to feature tests with factories and fakes, in Pest, which is the default in new Laravel projects. Small at 6.7K views, and the shortest path to a working suite.",
 },
}
