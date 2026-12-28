# -*- coding: utf-8 -*-
"""Deep page: Elixir."""
from diagrams import chain, steps

PAGE = {
  'title': 'Elixir',
  'standfirst': 'Elixir runs on the Erlang VM, where a process is a few kilobytes and a crash is a design decision. That combination is why a chat server holds two million connections on one node and why the same code can lose a process without losing the service.',
  'what': {
   'plain': 'Elixir is a functional language with immutable data, pattern matching and lightweight processes, running on the BEAM, the virtual machine built for Erlang and telecom switches. You write modules of functions, you model state as processes, and you let a supervisor restart what fails. Phoenix, LiveView and the whole real-time stack are built on the same three primitives: processes, messages, supervision.',
   'picture': 'A websocket gateway keeps one process per connection. At two million connections the node holds two million processes, most of them asleep, and a single connection crashing takes down one process and nothing else. In a thread-per-connection server the same load is two million threads and a different bill entirely.',
   'aside': 'The BEAM gives you fault isolation and cheap concurrency, and asks you to stop sharing state. Almost every Elixir anti-pattern is somebody rebuilding shared mutable state inside a process and making it the bottleneck.',
  },
  'why': {
   'problem': 'Real-time features, presence, chat, notifications and anything with long-lived connections are where threads and locks stop being fun. Elixir makes those cheap, and it is the runtime behind a large share of the chat and collaboration products you use. It is also a good second language: pattern matching and immutability change how you write code everywhere else.',
   'before': 'Erlang solved this in 1986 for telephone switches that could not go down: isolated processes, message passing, supervisors, hot code loading. Elixir put a friendlier syntax, a real build tool and the Phoenix framework on top, which is why the ideas reached web teams instead of staying in telecom.',
   'aside': 'The trade is real: the ecosystem is smaller, hiring is harder, and the moment you need a library that does not exist you are writing it. What you get in exchange is a runtime that does not fall over.',
  },
  'concepts': [
   {
    'name': 'The BEAM: processes, mailboxes and preemption',
    'body': "A BEAM process is not an OS thread and not a green thread bolted onto one: it is a few kilobytes of heap and stack scheduled by the virtual machine itself, and a node runs millions of them. Each has a mailbox, receives messages with receive, and shares nothing with any other process, so there is no lock to take and no shared mutable state to corrupt. The scheduler is preemptive and counts reductions, roughly function calls, so a process that computes for a long time is paused and another runs; a busy loop cannot starve the node the way a tight thread can. Garbage collection is per process, which is why a large heap in one process does not pause the world. The failure model follows from the isolation: a process that raises dies alone, and whoever is linked to it is told, which is what makes supervision possible. The parts people get wrong are the mailbox and the heap. An unbounded mailbox is a memory leak with no error, because a producer that sends faster than the consumer receives grows the queue silently until the node dies, and a single process holding a large binary keeps that binary alive even after the caller has moved on. The mistake it prevents is sizing a service by threads: a chat server holds two million connections because a connection is a process and a process is cheap, and then falls over because each connection's mailbox was never bounded. The listing starts processes, sends messages, and shows reductions and queue length as the two numbers the scheduler and the leak both live in.",
    'code': 'defmodule Mailbox do\n  def run do\n    parent = self()\n\n    # a process is cheap: 200k of them, each doing one thing\n    pids =\n      for i <- 1..200_000 do\n        spawn(fn -> send(parent, {:done, i * 2}) end)\n      end\n\n    total =\n      Enum.reduce(pids, 0, fn _pid, acc ->\n        receive do\n          {:done, value} -> acc + value\n        after\n          5_000 -> acc\n        end\n      end)\n\n    IO.puts("processes: #{length(pids)}, sum: #{total}")\n\n    # a mailbox that grows because nobody receives: a leak with no error\n    slow = spawn(fn ->\n      receive do\n        :stop -> :ok\n      end\n    end)\n\n    for i <- 1..50_000 do\n      send(slow, {:job, i})\n    end\n\n    {:message_queue_len, depth} = Process.info(slow, :message_queue_len)\n    {:reductions, work} = Process.info(self(), :reductions)\n    IO.puts("queued for a process that never reads: #{depth}")\n    IO.puts("reductions used by this process: #{work}")\n\n    # preemption: a long computation is paused, so this receive still gets its turn\n    spinner = spawn(fn -> Stream.repeatedly(fn -> :math.sqrt(2) end) |> Stream.run() end)\n    send(spinner, :ignored)\n    IO.puts("spinner alive: #{Process.alive?(spinner)}")\n    Process.exit(spinner, :kill)\n  end\nend\n\nMailbox.run()',
    'lang': 'elixir',
   },
   {
    'name': 'Pattern matching and function clauses',
    'body': 'In Elixir = is a match, not an assignment: the left side is a pattern, the right side a value, and a mismatch raises MatchError instead of quietly storing something. That one change removes most defensive code, because the shape of the data is checked where it enters. You destructure a map by naming the keys you need and ignoring the rest, you pin an existing value with ^ so the match compares instead of rebinding, and you write several clauses of the same function and let the arguments choose the clause. Clauses are tried in order, so the specific ones come first and a catch-all comes last with a comment saying why. Guards, the `when` part, extend matching with comparisons that a pattern cannot express, and they are deliberately limited to functions that cannot fail, which is why a guard cannot call your own code. A FunctionClauseError is not a language defect: it means the caller sent a shape nobody wrote a clause for, and the fix is either a clause or a validation at the boundary, not a rescue. The mechanism people miss is that matching is also how control flow and error handling are written, with `with` chaining the successful shapes and one else branch for the rest, which is flatter than nested case statements. The mistake it prevents is the function that accepts anything and crashes three frames later on a nil it was never given. The listing shows a match that raises, a pinned match, clauses with guards, and a `with` chain that fails once and reports why.',
    'code': 'defmodule Orders do\n  # clauses in order: the specific shapes first, the catch-all last\n  def status(%{state: :paid, cents: cents}) when cents > 0, do: {:ok, :paid}\n  def status(%{state: :paid}), do: {:error, :zero_amount}\n  def status(%{state: state}), do: {:pending, state}\n  def status(other), do: {:error, {:unexpected, other}}\n\n  def apply_discount(%{cents: cents} = order, percent) when percent in 0..100 do\n    %{order | cents: cents - div(cents * percent, 100)}\n  end\n\n  def apply_discount(_order, percent), do: {:error, {:bad_discount, percent}}\n\n  # with: the happy path in a line, one place for the failures\n  def place(order) do\n    with {:ok, cart} <- validate(order),\n         {:ok, priced} <- price(cart),\n         {:ok, receipt} <- charge(priced) do\n      {:ok, receipt}\n    else\n      {:error, reason} -> {:error, reason}\n    end\n  end\n\n  defp validate(%{lines: []}), do: {:error, :empty_cart}\n  defp validate(order), do: {:ok, order}\n  defp price(%{cents: cents} = order) when cents > 0, do: {:ok, order}\n  defp price(_order), do: {:error, :unpriced}\n  defp charge(%{cents: cents}), do: {:ok, %{charged: cents}}\nend\n\n# a match that must hold, and one that raises\ntrue = 1 == 1\n{:ok, value} = {:ok, 42}\nIO.puts("matched: #{value}")\n\ntry do\n  {:ok, value} = {:error, :timeout}\nrescue\n  MatchError -> IO.puts("MatchError on the shape, not on the value")\nend\n\n# pinning: ^existing compares instead of rebinding\nexpected = :paid\n{:ok, ^expected} = Orders.status(%{state: :paid, cents: 4990})\nIO.puts("pinned match held")\n\nIO.inspect(Orders.status(%{state: :paid, cents: 0}), label: "zero amount")\nIO.inspect(Orders.status(%{state: :cart}), label: "other state")\nIO.inspect(Orders.status(:garbage), label: "wrong type")\nIO.inspect(Orders.place(%{lines: [], cents: 0}), label: "empty cart")',
    'lang': 'elixir',
   },
   {
    'name': 'GenServer: the shape of a stateful process',
    'body': "A GenServer is a process with a protocol: one callback per kind of message. handle_call answers a caller and is synchronous, handle_cast is fire and forget, handle_info catches everything else including timers, and init sets the state up before any message arrives. State is an argument in and a return value out, never a variable you mutate, which is exactly what makes the module testable as plain functions. The property that decides the design is that a GenServer is one process: every call is serialised, so a slow callback blocks every caller behind it, and one GenServer holding all your work is a bottleneck with a friendly name. Two habits keep that from happening. Keep the callback short and push slow work to a task, or return `{:noreply, state, {:continue, arg}}` from init so the slow setup happens after the process can answer. And put a timeout on the call, because a caller waiting forever on a wedged server is a deadlock that looks like a hang. The other half is lifecycle: terminate is only called when the process traps exits or the supervisor shuts it down, so anything that must happen on every crash belongs in the supervisor's restart strategy rather than in terminate. The mistake it prevents is the rate limiter that became the single point of failure for the whole API because every request had to wait for its one process. The listing is a rate limiter with a synchronous call, an asynchronous cast, a timer landing in handle_info, and a call timeout.",
    'code': 'defmodule RateLimiter do\n  use GenServer\n\n  # client API: what callers see, and the only part they should touch\n  def start_link(limit_per_second), do: GenServer.start_link(__MODULE__, limit_per_second, name: __MODULE__)\n  def allow?(key), do: GenServer.call(__MODULE__, {:allow?, key}, 500)\n  def reset(key), do: GenServer.cast(__MODULE__, {:reset, key})\n\n  # server callbacks\n  @impl true\n  def init(limit) do\n    # slow setup belongs here only if it is cheap; otherwise {:continue, :warm}\n    {:ok, %{limit: limit, counts: %{}}, {:continue, :schedule_tick}}\n  end\n\n  @impl true\n  def handle_continue(:schedule_tick, state) do\n    Process.send_after(self(), :tick, 1_000)\n    {:noreply, state}\n  end\n\n  @impl true\n  def handle_call({:allow?, key}, _from, state) do\n    used = Map.get(state.counts, key, 0)\n    allowed = used < state.limit\n    counts = if allowed, do: Map.put(state.counts, key, used + 1), else: state.counts\n    {:reply, allowed, %{state | counts: counts}}\n  end\n\n  @impl true\n  def handle_cast({:reset, key}, state) do\n    {:noreply, %{state | counts: Map.delete(state.counts, key)}}\n  end\n\n  # timers and stray messages land here\n  @impl true\n  def handle_info(:tick, state) do\n    Process.send_after(self(), :tick, 1_000)\n    {:noreply, %{state | counts: %{}}}\n  end\nend\n\n{:ok, _pid} = RateLimiter.start_link(2)\n\nresults = for _ <- 1..4, do: RateLimiter.allow?("user-1")\nIO.inspect(results, label: "four calls against a limit of two")\n\nRateLimiter.reset("user-1")\nProcess.sleep(10)\nIO.inspect(RateLimiter.allow?("user-1"), label: "after reset")',
    'lang': 'elixir',
   },
   {
    'name': 'OTP behaviours: GenServer is one of a family',
    'body': 'A behaviour is a contract between a module and the runtime: it declares callbacks with their arities and the shapes they must return, and a module that declares `@behaviour` gets a compile warning when it misses one. GenServer is the most used, but it is one of a family with the same idea behind each member. Supervisor starts and restarts children. GenStateMachine adds states and transitions to the same process model. Application is the top of the tree, started by the release. Task.Supervisor gives you supervised fire and forget work. And a behaviour you write yourself is how a codebase keeps forty connectors, forty payment providers or forty source integrations behaving the same way under supervision, instead of forty snowflake processes. The convention that makes a behaviour usable is the split between the client API and the callbacks, with `@impl true` on the callbacks so a typo in a callback name fails at compile time rather than silently doing nothing. The callback shapes matter more than they look: init returning `{:ok, state}` or `{:stop, reason}`, handle_* returning `{:noreply, state}` or `{:reply, reply, state}`, and terminate running only on a graceful shutdown or when the process traps exits. The mistake it prevents is a custom connector that looks supervised but never implements the restart hook, so a failed source stays dead while the supervisor reports everything green. The listing defines a behaviour, implements it twice, and starts either implementation from the same supervisor.',
    'code': 'defmodule Source do\n  @doc "Every source polls, reports its name, and can be started under a supervisor."\n  @callback fetch(state :: term) :: {:ok, list, term} | {:error, term, state :: term}\n  @callback name() :: String.t()\nend\n\ndefmodule Source.Http do\n  @behaviour Source\n\n  @impl true\n  def name, do: "http"\n\n  @impl true\n  def fetch(state) do\n    # a real one would call Req or :httpc; the shape is what matters here\n    {:ok, [%{id: 1}, %{id: 2}], %{state | polls: state.polls + 1}}\n  end\nend\n\ndefmodule Source.Csv do\n  @behaviour Source\n\n  @impl true\n  def name, do: "csv"\n\n  @impl true\n  def fetch(_state), do: {:error, :file_missing, %{polls: 0}}\nend\n\ndefmodule Source.Worker do\n  use GenServer\n\n  # any module that implements Source can be started here: that is the point\n  def start_link({module, opts}), do: GenServer.start_link(__MODULE__, {module, opts})\n\n  @impl true\n  def init({module, opts}) do\n    Process.send_after(self(), :poll, 0)\n    {:ok, %{module: module, state: Map.new(opts) |> Map.put_new(:polls, 0)}}\n  end\n\n  @impl true\n  def handle_info(:poll, %{module: module, state: state} = server) do\n    state =\n      case module.fetch(state) do\n        {:ok, rows, next} -> IO.puts("#{module.name()}: #{length(rows)} rows"); next\n        {:error, reason, next} -> IO.puts("#{module.name()}: #{inspect(reason)}"); next\n      end\n\n    Process.send_after(self(), :poll, 1_000)\n    {:noreply, %{server | state: state}}\n  end\nend\n\nchildren = [{Source.Worker, {Source.Http, []}}, {Source.Worker, {Source.Csv, []}}]\n{:ok, sup} = Supervisor.start_link(children, strategy: :one_for_one)\nProcess.sleep(50)\nIO.puts("children under supervision: #{length(Supervisor.which_children(sup))}")',
    'lang': 'elixir',
   },
   {
    'name': 'Supervision trees: let it crash, on purpose',
    'body': 'A supervisor starts children, watches them with links, and restarts them according to a strategy. one_for_one restarts the failed child. rest_for_one also restarts everything started after it, which is what you want when a later child depends on an earlier one, a queue consumer on a connection pool. one_for_all restarts the whole group, which is right when the children are only meaningful together. The limits are max_restarts inside max_seconds, and when they are exceeded the supervisor itself terminates and its parent decides what to do, which is how a crash loop propagates to the top instead of spinning forever. Restart types decide the semantics: permanent always restarts, transient restarts only on an abnormal exit, temporary never restarts, and a child that is temporary inside a permanent supervisor is a deliberate one-shot. Two rules keep trees healthy. A supervisor holds no business logic, because a supervisor that crashes takes its children with it and a supervisor that thinks is a supervisor that will crash. And children must be startable in any order with no side effects during init, because a restart rebuilds the world in that order. The mistake it prevents is the crash loop that took the whole application down, which is what happens when a child fails on every restart and the restart intensity is high enough to look like a busy service rather than a broken one. The listing builds a rest_for_one tree with a dependent child, and a DynamicSupervisor for processes that come and go.',
    'code': 'defmodule Conn do\n  use GenServer\n\n  def start_link(name), do: GenServer.start_link(__MODULE__, name, name: name)\n\n  @impl true\n  def init(name), do: {:ok, name}\n\n  @impl true\n  def handle_call(:ping, _from, name), do: {:reply, {:pong, name}, name}\nend\n\ndefmodule Pool do\n  use GenServer\n\n  def start_link(opts), do: GenServer.start_link(__MODULE__, opts)\n\n  # the pool depends on Conn being alive: rest_for_one restarts it when Conn dies\n  @impl true\n  def init(opts), do: {:ok, Map.new(opts)}\n\n  @impl true\n  def handle_call(:size, _from, state), do: {:reply, Map.get(state, :size, 0), state}\nend\n\ndefmodule PerUser do\n  use DynamicSupervisor\n\n  def start_link(_opts), do: DynamicSupervisor.start_link(__MODULE__, :ok, name: __MODULE__)\n\n  @impl true\n  def init(:ok), do: DynamicSupervisor.init(strategy: :one_for_one, max_restarts: 10, max_seconds: 5)\n\n  def start_session(id) do\n    DynamicSupervisor.start_child(__MODULE__, %{\n      id: {:session, id},\n      start: {Agent, :start_link, [fn -> %{id: id} end]},\n      restart: :temporary\n    })\n  end\nend\n\nchildren = [\n  {Conn, :db},\n  {Pool, [size: 10]}\n]\n\n{:ok, sup} = Supervisor.start_link(children, strategy: :rest_for_one, max_restarts: 3, max_seconds: 5)\nIO.puts("pool size: #{GenServer.call(Pool, :size)}")\n\n# killing the connection takes the pool with it, and both come back\nconn_pid =\n  Supervisor.which_children(sup)\n  |> Enum.find_value(fn\n    {Conn, pid, _type, _modules} -> pid\n    _other -> nil\n  end)\n\nProcess.exit(conn_pid, :kill)\nProcess.sleep(50)\nIO.puts("pool size after restart: #{GenServer.call(Pool, :size)}")\n\n{:ok, _} = PerUser.start_link([])\nfor id <- 1..3, do: PerUser.start_session(id)\nIO.puts("dynamic sessions: #{length(DynamicSupervisor.which_children(PerUser))}")',
    'lang': 'elixir',
   },
   {
    'name': 'Task, Agent and Registry: the concurrency toolbox',
    'body': 'Most concurrency does not need a GenServer, and reaching for one is how a codebase ends up with a process per feature. Task.async starts a process, links it to the caller and returns a handle; Task.await collects the result or raises if the task died, which is the right shape for parallel work inside one request. Task.async_stream runs an enumerable with a concurrency limit, which is the tool for calling twenty endpoints without opening twenty connections at once, and its options are the ones that matter in production: max_concurrency, timeout, on_timeout to decide whether a slow item is killed or waited for, and ordered: false when the consumer does not care about order. Task.Supervisor.async_nolink is for work that must survive the caller, with the supervisor owning the failure instead of the request. Agent is a GenServer specialised for one piece of state: fine in tests and tiny caches, rarely worth it in production because it serialises every read behind one process. Registry maps a name to a process, which is how you find the process for a user without a global name, and it scales because it is partitioned. The mistake it prevents is the request that fans out 200 concurrent HTTP calls with Task.async and takes the upstream down, or the one that awaits a task whose owner has already timed out. The listing runs an async_stream with a concurrency cap, then registers and looks up a process by key.',
    'code': 'defmodule Fanout do\n  def fetch(id) do\n    Process.sleep(20)                 # stand-in for an HTTP call\n    %{id: id, status: 200}\n  end\n\n  def run do\n    {micros, results} =\n      :timer.tc(fn ->\n        1..12\n        |> Task.async_stream(&fetch/1, max_concurrency: 4, timeout: 1_000, on_timeout: :kill_task)\n        |> Enum.map(fn\n          {:ok, result} -> result\n          {:exit, reason} -> %{id: nil, status: {:error, reason}}\n        end)\n      end)\n\n    IO.puts("12 calls, at most 4 in flight, #{div(micros, 1000)} ms")\n    IO.puts("succeeded: #{Enum.count(results, &(&1.status == 200))}")\n  end\n\n  # Registry: a name per key, no global atom names, no single process in the way\n  def start_session(id) do\n    Registry.register(SessionRegistry, id, nil)\n    spawn(fn ->\n      receive do\n        :stop -> :ok\n      end\n    end)\n  end\n\n  def whereis(id) do\n    case Registry.lookup(SessionRegistry, id) do\n      [{pid, _value}] -> {:ok, pid}\n      [] -> :error\n    end\n  end\nend\n\n{:ok, _} = Registry.start_link(keys: :unique, name: SessionRegistry)\nFanout.run()\n\npid = Fanout.start_session("user-1")\nIO.inspect(Fanout.whereis("user-1"), label: "lookup")\nIO.puts("same process: #{Fanout.whereis("user-1") == {:ok, pid}}")\nIO.inspect(Fanout.whereis("user-2"), label: "unknown key")',
    'lang': 'elixir',
   },
   {
    'name': 'GenStage and Flow: demand-driven pipelines',
    'body': 'GenStage is the answer to the question a plain GenServer pipeline cannot answer: what happens when the consumer is slower than the producer. Instead of pushing events into a mailbox and hoping, the consumer asks for a number of events, max_demand, and the producer is only called with handle_demand when there is capacity for them. Nothing arrives unrequested, so a slow consumer slows the producer rather than growing a queue, and the backpressure is a protocol rather than a monitoring problem. The three roles are producer, which emits; producer_consumer, which consumes and emits, with its own buffer; and consumer, which terminates the chain. min_demand and max_demand set how eagerly each stage asks, and the numbers decide throughput against memory: a producer_consumer holding a large buffer keeps a fast producer ahead of a slow consumer, which is a trade rather than a free win. Flow sits on top and turns the same model into parallel map and reduce with partitions, which is how a batch job uses every core without a thread pool of its own, and Broadway sits above that for queue sources with acknowledgements and batched writes. The mistake it prevents is the ingestion pipeline that looked fine at 2,000 events a second and died at 30,000 because every stage buffered instead of asking. The listing has a producer that emits only on demand, a consumer that is deliberately slow, and a Flow stage over the same enumerable.',
    'code': 'defmodule Counter do\n  use GenStage\n\n  def start_link(limit), do: GenStage.start_link(__MODULE__, limit)\n\n  @impl true\n  def init(limit), do: {:producer, %{emitted: 0, limit: limit}}\n\n  # called only when a downstream stage has demand: that is the backpressure\n  @impl true\n  def handle_demand(demand, %{emitted: emitted, limit: limit} = state) do\n    remaining = max(0, limit - emitted)\n    count = min(demand, remaining)\n\n    events =\n      if count == 0 do\n        []                                     # nothing left: emit nothing, not a backwards range\n      else\n        Enum.map((emitted + 1)..(emitted + count), &%{id: &1})\n      end\n\n    {:noreply, events, %{state | emitted: emitted + count}}\n  end\nend\n\ndefmodule SlowConsumer do\n  use GenStage\n\n  def start_link(opts), do: GenStage.start_link(__MODULE__, opts)\n\n  @impl true\n  def init(opts), do: {:consumer, %{handled: 0, delay: Keyword.fetch!(opts, :delay)}}\n\n  @impl true\n  def handle_events(events, _from, state) do\n    Process.sleep(state.delay)\n    handled = state.handled + length(events)\n    IO.puts("handled #{handled} of 200")\n    {:noreply, [], %{state | handled: handled}}\n  end\nend\n\n{:ok, producer} = Counter.start_link(200)\n{:ok, consumer} = SlowConsumer.start_link(delay: 30)\nGenStage.sync_subscribe(consumer, to: producer, max_demand: 25, min_demand: 10)\nProcess.sleep(400)\n\n# Flow: the same demand model, partitioned across cores, with batching\nsum =\n  1..10_000\n  |> Flow.from_enumerable()\n  |> Flow.partition()\n  |> Flow.map(fn n -> n * 2 end)\n  |> Flow.reduce(fn -> 0 end, fn n, acc -> acc + n end)\n  |> Enum.sum()\n\nIO.puts("flow sum of 1..10_000 doubled: #{sum}")',
    'lang': 'elixir',
   },
   {
    'name': 'Mix, dependencies and releases',
    'body': 'Mix is the build tool and it covers four things: project layout, dependencies, configuration and the release artefact. mix new creates a project, mix.exs declares the application and its dependencies, mix deps.get resolves them into mix.lock, mix test runs the suite and mix format settles the arguments. Configuration has two files and the difference decides whether a deploy works. config/config.exs is evaluated at compile time, so a value read there is baked into the build and a container that runs the same image in staging and production cannot tell them apart. config/runtime.exs is evaluated when the release boots, which is where anything from the environment belongs, and it is the file that made environment-driven configuration in Elixir sane. A release bundles the VM, your code and the compiled dependencies into one directory, so the target machine needs no Elixir installed, and it gives you remote console, RPC, and a named node with a cookie for cluster membership. Two habits follow. Secrets come from the environment at boot, never from a committed file, and never from a compile-time read. And dependencies are reviewed like code, because a dependency with a NIF can crash the VM in a way no supervisor can catch. The mistake it prevents is the deploy where every node read the same database URL because it was compiled into the build, and the one where a secret ended up in the release tarball. The listing is the mix.exs, the runtime.exs, and the release commands that actually ship it.',
    'code': '# mix.exs\n# def project do\n#   [app: :shop, version: "0.1.0", elixir: "~> 1.15",\n#    deps: deps(), releases: [shop: [include_executables_for: [:unix]]]]\n# end\n#\n# defp deps do\n#   [{:phoenix, "~> 1.7"}, {:req, "~> 0.4"}, {:jason, "~> 1.4"},\n#    {:credo, "~> 1.7", only: [:dev, :test], runtime: false}]\n# end\n\n# config/config.exs: compile time, so only things that cannot differ per environment\nimport Config\n\nconfig :shop, ecto_repos: [Shop.Repo]\nconfig :logger, level: :info\n\n# config/runtime.exs: evaluated when the release boots, so the environment decides\nimport Config\n\nif config_env() == :prod do\n  config :shop, Shop.Repo,\n    url: System.fetch_env!("DATABASE_URL"),\n    pool_size: String.to_integer(System.get_env("POOL_SIZE", "10"))\n\n  config :shop, ShopWeb.Endpoint,\n    secret_key_base: System.fetch_env!("SECRET_KEY_BASE"),\n    server: true\nend\n\n# what ships and how it is started\n# MIX_ENV=prod mix deps.get --only prod\n# MIX_ENV=prod mix release\n# _build/prod/rel/shop/bin/shop start\n# _build/prod/rel/shop/bin/shop eval "Shop.Release.migrate()"\n# _build/prod/rel/shop/bin/shop remote        # a shell on the running node',
    'lang': 'elixir',
   },
   {
    'name': 'Immutability and the data you actually use',
    'body': 'Data in Elixir does not change: updating a map returns a new map that shares almost all of its structure with the old one, so the copy is cheap and the old value stays valid for anyone holding it. That is what makes concurrency safe without locks, and it is also what makes the cost model different from the languages people arrive from. Lists are linked, so prepending is constant time and appending walks the whole list, which turns `list ++ [item]` inside a loop into quadratic work that is invisible until the list is large. A FIFO queue is :queue, not a list. Maps beyond a few dozen keys are hash array mapped tries, so access is effectively constant but iteration order is not insertion order and should not be relied on. Binaries are reference counted and cheap to pass, but building a large string by concatenation copies it every time, which is what iodata and IO.iodata_to_binary exist for. Enum is eager and Stream is lazy, and choosing wrong is either wasted work or an unclosed resource. Structs are maps with a tag, so pattern matching on a struct also asserts its type. The mistake it prevents is the nightly job that took forty minutes because it appended to a list in a loop, and the report generator that spent its time copying a 40 MB string. The listing measures the append against the prepend, and builds a string with iodata.',
    'code': 'defmodule Cost do\n  def append_in_loop(n) do\n    {micros, _list} =\n      :timer.tc(fn ->\n        Enum.reduce(1..n, [], fn i, acc -> acc ++ [i] end)\n      end)\n\n    micros\n  end\n\n  def prepend_and_reverse(n) do\n    {micros, _list} =\n      :timer.tc(fn ->\n        1..n |> Enum.reduce([], fn i, acc -> [i | acc] end) |> Enum.reverse()\n      end)\n\n    micros\n  end\n\n  def string_by_concat(n) do\n    {micros, _} =\n      :timer.tc(fn ->\n        Enum.reduce(1..n, "", fn i, acc -> acc <> Integer.to_string(i) end)\n      end)\n\n    micros\n  end\n\n  def string_by_iodata(n) do\n    {micros, binary} =\n      :timer.tc(fn ->\n        1..n |> Enum.map(&Integer.to_string/1) |> IO.iodata_to_binary()\n      end)\n\n    {micros, byte_size(binary)}\n  end\n\n  def run(n \\\\ 20_000) do\n    IO.puts("append in a loop:   #{append_in_loop(n)} us")\n    IO.puts("prepend + reverse:  #{prepend_and_reverse(n)} us")\n    IO.puts("string concat:      #{string_by_concat(n)} us")\n    {us, bytes} = string_by_iodata(n)\n    IO.puts("iodata:             #{us} us for #{bytes} bytes")\n  end\nend\n\nCost.run()\n\n# structural sharing: the update copies a path, not the map\nbig = Map.new(1..100_000, fn i -> {i, i * 2} end)\nupdated = Map.put(big, 1, :changed)\nIO.puts("original still 2: #{big[1]}, updated: #{updated[1]}, size kept: #{map_size(updated)}")\n\n# a FIFO queue, which is what a list is not\nq = :queue.from_list([1, 2, 3])\n{{:value, head}, q2} = :queue.out(q)\nIO.puts("queue head: #{head}, size after out: #{:queue.len(q2)}")',
    'lang': 'elixir',
   },
   {
    'name': 'Operating it: telemetry, Logger and the process table',
    'body': 'A running BEAM node tells you almost everything if you ask it. :observer.start gives you process count, run queue length, memory per process, mailbox sizes and reductions per process, which is CPU work, in one window. :telemetry is how libraries and your own code emit measurements you can attach handlers to, and it is the seam that lets a metrics library stay out of your business logic: you execute events, someone else decides where they go. Logger carries metadata rather than interpolated strings, so a request id can be attached once and appear on every line without being passed around. The production failures specific to this runtime are worth memorising. A mailbox that grows because the consumer is slower than the producer, which is invisible in the logs and visible in message_queue_len. A binary leak, where sub-binaries of a large payload hold the whole payload alive. A process that traps exits and never handles them, so shutdown hangs. And a run queue that stays above the number of schedulers, which is the honest signal of CPU saturation. The tools that answer these in production are :recon, which is designed to be safe to call on a live node: :recon.proc_window for the top consumers over time, :recon.bin_leak for the leak, and :recon.info for a snapshot. The mistake it prevents is the incident where the node had 900,000 processes and nobody knew which 400 were holding the memory. The listing attaches a telemetry handler and a mailbox watchdog that names the worst offenders.',
    'code': 'defmodule Watch do\n  require Logger\n\n  @doc "Every process with a mailbox over the limit, worst first."\n  def noisy(limit \\\\ 1_000) do\n    Process.list()\n    |> Enum.map(fn pid ->\n      case Process.info(pid, [:message_queue_len, :memory, :registered_name]) do\n        nil -> nil\n        info -> {pid, info[:message_queue_len], info[:memory], info[:registered_name]}\n      end\n    end)\n    |> Enum.reject(&is_nil/1)\n    |> Enum.filter(fn {_pid, queue, _mem, _name} -> queue > limit end)\n    |> Enum.sort_by(fn {_pid, queue, _mem, _name} -> -queue end)\n    |> Enum.take(5)\n  end\n\n  @doc "Telemetry: emit a measurement, and attach a handler that logs it."\n  def attach do\n    :telemetry.attach(\n      "log-slow-queries",\n      [:shop, :repo, :query],\n      fn _event, measurements, metadata, _config ->\n        if measurements.total_time > 100_000 do\n          Logger.warning("slow query #{metadata.query} took #{measurements.total_time} us")\n        end\n      end,\n      nil\n    )\n  end\n\n  def emit(total_time) do\n    :telemetry.execute([:shop, :repo, :query], %{total_time: total_time}, %{query: "select * from orders"})\n  end\n\n  def run do\n    # a consumer that cannot keep up, which is what a leak looks like from outside\n    slow = spawn(fn ->\n      receive do\n        :stop -> :ok\n      end\n    end)\n    for i <- 1..2_000, do: send(slow, {:job, i})\n    Process.sleep(20)\n\n    IO.inspect(Watch.noisy(500), label: "mailboxes over 500")\n\n    Watch.attach()\n    Watch.emit(50)\n    Watch.emit(250_000)\n    Process.exit(slow, :kill)\n  end\nend\n\nWatch.run()',
    'lang': 'elixir',
   },
  ],
  'worked': [
   {
    'title': 'The GenServer that made the app single threaded',
    'problem': 'A team put the price cache in one GenServer. Every request called it. At 200 requests a second it was fine; at 3,000 the p99 went to four seconds and the node was at 15 percent CPU, which made no sense until someone looked at the mailbox.',
    'steps': [
     {
      'text': 'Look at the process, not the CPU: mailbox length and reductions on the one server.',
      'code': 'Process.info(pid, [:message_queue_len, :reductions])\n# {:message_queue_len, 14_000} {:reductions, 900_000_000}',
     },
     {
      'text': 'Confirm the shape: every read is serialised through one process, so throughput is one callback at a time.',
      'code': 'def handle_call({:get, sku}, _from, state), do: {:reply, Map.get(state, sku), state}\n# 3,000 callers queue behind whichever callback is running',
     },
     {
      'text': 'Move the reads out of the process: an ETS table that any process can read concurrently.',
      'code': 'table = :ets.new(:prices, [:named_table, :public, read_concurrency: true, write_concurrency: true])\n:ets.insert(table, {:sku_1, 499})\n:ets.lookup(:prices, :sku_1)     # no message, no queue, no single process',
     },
     {
      'text': 'Keep one process for writes, which are rare, and let reads be direct.',
      'code': 'def handle_cast({:set, sku, price}, state) do\n  :ets.insert(:prices, {sku, price})\n  {:noreply, state}\nend',
     },
     {
      'text': 'Re-measure the same numbers: mailbox, p99, and the read throughput that was the actual limit.',
      'code': '# before: mailbox 14,000, p99 4.1s, ~1,100 reads/s ceiling\n# after:  mailbox 0,      p99 38ms, reads scale with schedulers',
     },
    ],
    'final': 'Reads that never enter a process, writes that stay serialised, and a mailbox that stays empty. The GenServer was not slow; routing every read through one process was.',
   },
   {
    'title': 'The crash loop that took the whole application down',
    'problem': 'A dependency started returning 500s. The worker that polled it crashed on every failure, the supervisor restarted it, and after ten restarts in sixty seconds the supervisor itself terminated, which took the web endpoint down with it. A dependency outage became a total outage.',
    'steps': [
     {
      'text': 'Read the log properly: the supervisor did not fail, it gave up, and it says so.',
      'code': '** (EXIT) shutdown: failed to start child: MyApp.Poller\n** (EXIT) reached_max_restarts',
     },
     {
      'text': 'Separate the things that must not die from the things that are allowed to die: the poller belongs in its own tree.',
      'code': 'children = [\n  MyAppWeb.Endpoint,                                  # must stay up\n  {MyApp.PollerSupervisor, []}                        # allowed to give up\n]',
     },
     {
      'text': 'Make the failure a normal outcome rather than an exception, and back off instead of hammering.',
      'code': 'def handle_info(:poll, state) do\n  case MyApp.Client.fetch() do\n    {:ok, items} -> process(items); Process.send_after(self(), :poll, 30_000)\n    {:error, reason} ->\n      Logger.warning("poll failed: #{inspect(reason)}")\n      Process.send_after(self(), :poll, min(state.backoff * 2, 300_000))\n  end\n  {:noreply, state}\nend',
     },
     {
      'text': 'Set the restart limits deliberately, so a genuinely broken child still escalates.',
      'code': '{MyApp.Poller, []},  # restart: :permanent, and its supervisor has max_restarts: 5',
     },
     {
      'text': 'Prove it: kill the dependency in staging and check the endpoint still serves.',
      'code': '# dependency down 5 minutes: endpoint 200s throughout, poller logs backoff,\n# one warning per attempt, no restart storm',
     },
    ],
    'final': 'A dependency failure that degrades one feature instead of the service, backoff instead of a restart storm, and a supervisor limit that still escalates when the child is genuinely broken.',
   },
   {
    'title': 'The memory that grew because of one small slice',
    'problem': 'A service parsed 5MB uploads, kept a 40 byte slice of each for a preview, and dropped the rest. Memory grew by hundreds of megabytes a day and every restart bought a few hours. Nothing in the code held a reference to the big binary.',
    'steps': [
     {
      'text': 'Measure by process, not by node total: the top processes by memory tell you whether it is one process or a thousand.',
      'code': 'Process.list()\n|> Enum.map(&{&1, Process.info(&1, :memory)})\n|> Enum.sort_by(fn {_, {:memory, m}} -> -m end) |> Enum.take(3)\n# one connection process holding 5MB per upload',
     },
     {
      'text': 'Recognise the pattern: a sub-binary references the parent binary, so the slice keeps all 5MB alive.',
      'code': 'preview = :binary.part(big, 0, 40)     # 40 bytes, and a reference to 5MB',
     },
     {
      'text': 'Detach the slice so the parent can be collected.',
      'code': 'preview = :binary.copy(:binary.part(big, 0, 40))',
     },
     {
      'text': 'Watch the binary memory, which is separate from process memory and is where this shows up.',
      'code': ':erlang.memory(:binary)\n# before: 1.4GB and climbing with uploads\n# after:  90MB steady',
     },
    ],
    'final': 'A one line copy that detached the slice, a measurement that showed the leak by process, and a dashboard panel on binary memory so the next one is visible.',
   },
   {
    'title': 'The deploy where every node read the same database URL',
    'problem': 'A team built one release and deployed it to staging and production. Both connected to the production database. The staging node ran migrations against production, and the first anyone knew was a column that had changed on live.',
    'steps': [
     {
      'text': 'Find where the value came from: config.exs is compile time, so System.get_env there is frozen into the build.',
      'code': '# config/config.exs  -- evaluated when the release is BUILT\nconfig :my_app, MyApp.Repo, url: System.get_env("DATABASE_URL")',
     },
     {
      'text': 'Move anything environment specific into runtime.exs, which runs when the node boots.',
      'code': '# config/runtime.exs\nimport Config\nconfig :my_app, MyApp.Repo, url: System.fetch_env!("DATABASE_URL")',
     },
     {
      'text': 'Make the boot fail loudly when the variable is missing, instead of starting with nil.',
      'code': '# fetch_env! raises at boot: a bad deploy fails immediately, not at first query',
     },
     {
      'text': 'Add the check that catches it before a human does.',
      'code': '# a health endpoint that reports the database host, not the full URL\ndef health, do: json(conn, %{db_host: Application.get_env(:my_app, MyApp.Repo)[:hostname]})',
     },
    ],
    'final': 'One build that can be deployed anywhere, a boot that refuses to start without its configuration, and a health endpoint that shows which database the node actually reached.',
   },
  ],
  'mistakes': [
   {
    'title': 'Putting everything in one GenServer',
    'wrong': 'def handle_call({:get, sku}, _from, state), do: {:reply, Map.get(state, sku), state}',
    'right': 'ETS for concurrent reads, and a process only where serialisation is the point',
    'why': 'A GenServer is one process, so every call is serialised and throughput is one callback at a time no matter how many cores you have. You find it as a mailbox in the tens of thousands, p99 rising while CPU stays low, and a single process at the top of the memory list. Keep the process for the writes that must be ordered, and move reads to ETS or to the caller.',
   },
   {
    'title': 'Doing slow work inside handle_call',
    'wrong': 'def handle_call(:sync, _from, state) do\n  result = HTTPoison.get!(url, [], timeout: 30_000)   # 30s inside the server\n  {:reply, result, state}\nend',
    'right': 'return quickly, do the work in a Task, and send the result back with handle_info',
    'why': 'Every caller behind that callback waits, and callers time out at five seconds by default, so a slow dependency turns into GenServer.call timeouts across the app. You find it as `exited in: GenServer.call(...) ** (EXIT) time out` in the logs and as a mailbox that drains only after the dependency recovers. The server should own state, not do I/O on the critical path.',
   },
   {
    'title': 'Reading environment variables at compile time',
    'wrong': '# config/config.exs\nconfig :my_app, url: System.get_env("SERVICE_URL")',
    'right': 'config/runtime.exs with System.fetch_env!, so the value is read at boot',
    'why': 'config.exs is evaluated when the release is built, so the value from the build machine is baked into every deployment of that artefact, and staging talks to production. You find it as two environments behaving identically, or a host that is wrong only on one node. Move environment dependent config to runtime.exs and use fetch_env! so a missing value fails the boot instead of the request.',
   },
   {
    'title': 'Rescuing everything so nothing crashes',
    'wrong': 'try do\n  risky()\nrescue\n  _ -> :ok\nend',
    'right': 'let it crash, and put the recovery in the supervisor where the restart is defined',
    'why': 'A blanket rescue hides the state that caused the failure and keeps a process alive in a state nobody designed, which is exactly what supervision exists to avoid. You find it as a process that logs nothing and returns wrong answers, or a task that "succeeds" with an empty result. Rescue only errors you can handle, log the rest, and let the supervisor restart from a known state.',
   },
   {
    'title': 'Starting processes that nobody stops',
    'wrong': 'spawn(fn -> loop_forever() end)',
    'right': 'a supervised child, or a Task under a Task.Supervisor',
    'why': 'An unsupervised process survives its parent, is invisible in the supervision tree, and accumulates until the node runs out of memory or processes. You find it as a process count that climbs on a graph and never falls, and as `:erlang.system_info(:process_count)` growing after every deploy. Start processes under a supervisor, and give long lived ones a shutdown path.',
   },
  ],
  'interview': [
   {
    'q': 'What is a BEAM process, and how is it different from an OS thread?',
    'a': 'It is a lightweight process scheduled by the VM, a few kilobytes, with its own mailbox and heap and no shared memory. The scheduler is preemptive and counts reductions, so no process can monopolise a core, and garbage collection is per process. A node runs millions of them, which is why thread per connection is not the model.',
   },
   {
    'q': 'What does the = operator do in Elixir?',
    'a': 'It matches: the left side is a pattern and the right side is a value, and it raises MatchError when the shape disagrees. That is how destructuring, function clause selection and validation all work. The pin operator ^ matches against an existing value instead of rebinding.',
   },
   {
    'q': 'What happens when a process crashes?',
    'a': 'Its supervisor gets an exit signal and applies its restart strategy, restarting that child or a group of them. If restarts exceed max_restarts within max_seconds, the supervisor terminates and its parent decides, up to the application. That escalation is deliberate: a component that cannot stay up is not healthy, and hiding it makes the failure worse.',
   },
   {
    'q': 'Why is a single GenServer a scalability problem?',
    'a': 'Because it is one process, so every call is serialised: throughput is one callback at a time regardless of cores. It shows up as a long mailbox and rising p99 with low CPU. The fix is to keep the process for ordered writes and move concurrent reads to ETS, or shard by key with a Registry.',
   },
   {
    'q': 'What is the difference between handle_call, handle_cast and handle_info?',
    'a': 'handle_call is synchronous and replies to the caller, handle_cast is asynchronous and does not, and handle_info receives everything else, including timer messages and messages from other processes. The choice is a contract with the caller: use call when the caller needs the answer or must know it failed.',
   },
   {
    'q': 'Where does configuration belong, and why?',
    'a': 'Anything that differs between environments goes in config/runtime.exs, which is evaluated when the release boots. config.exs is compile time, so an environment variable read there is baked into the artefact. Using fetch_env! at boot turns a missing variable into a failed deploy rather than a failed request.',
   },
   {
    'q': 'How do you find a memory leak in an Elixir node?',
    'a': 'I look at memory per process and at binary memory separately, because sub-binaries that reference a large parent are the classic leak. Then I check mailbox lengths for a consumer falling behind, and process count for processes nobody stops. :observer shows all three live, and :erlang.memory(:binary) is the number that catches the binary case.',
   },
   {
    'q': 'What does a release give you that mix run does not?',
    'a': 'A self contained directory with the VM, the code and the dependencies, started by a script, with runtime configuration evaluated at boot and a remote console for a running node. It is the artefact you deploy, and it is why the same build can run in staging and production with different environment variables.',
   },
   {
    'q': 'How would you design a per-user process for a chat feature?',
    'a': 'A DynamicSupervisor for the processes and a Registry keyed by user id for lookup, with the process holding that user socket or session state. On disconnect the process stops, and the supervisor removes it. The registry is what makes the lookup O(1) instead of a global map behind one server.',
   },
   {
    'q': 'When would you not choose Elixir?',
    'a': 'When the work is CPU bound and the ecosystem matters more than the runtime: heavy numerical work, a team already deep in another stack, or a product where the library you need does not exist and you cannot afford to write it. The BEAM is excellent at many concurrent, mostly idle things and not a shortcut for compute.',
   },
  ],
  'practice': [
   {
    'task': 'Build a supervised counter: a GenServer with call and cast, a supervisor with a restart limit, and a test that kills the process and asserts the state comes back as designed.',
    'good': 'A restart you can watch in the log, a documented decision about whether state survives a crash, and a test that proves it. A good answer explains why the state is or is not persisted.',
   },
   {
    'task': 'Take a loop that calls twenty URLs in sequence and make it concurrent with Task.async_stream, then measure the difference and the failure behaviour when two of them time out.',
    'good': 'A timing before and after, a max_concurrency you can justify, and a result that reports the two failures instead of crashing the whole batch. A good answer explains what happens to the other tasks when one exits.',
   },
   {
    'task': 'Put a cache behind ETS: one process owns writes, every reader looks up directly, and a periodic task expires old entries. Then load test it against the single GenServer version.',
    'good': 'A read path with no message passing, a mailbox that stays near zero, and numbers for both versions under the same load. A good answer says what you gave up by making the table public.',
   },
  ],
  'next': [
   [
    'Elixir, getting started',
    'https://hexdocs.pm/elixir/introduction.html',
   ],
   [
    'Elixir, GenServer',
    'https://hexdocs.pm/elixir/GenServer.html',
   ],
   [
    'Elixir, Supervisor and child specs',
    'https://hexdocs.pm/elixir/Supervisor.html',
   ],
   [
    'Elixir, mix release',
    'https://hexdocs.pm/mix/Mix.Tasks.Release.html',
   ],
  ],
 }


COMPANY = [
 {'title': 'The presence service that lost users on every deploy',
  'context': 'A collaboration product tracked who was online with a Registry and one process per connection. Every deploy, about 4 percent of users showed as offline until they reloaded. The team blamed the load balancer until someone watched the supervision tree during a restart.',
  'flow': [
   {'step': 'The connection processes were children of the top level supervisor, so a deploy restarted them all at once and every socket dropped.',
    'code': """children = [
  MyAppWeb.Endpoint,
  {MyApp.Presence, []},          # one process per connection, all restarted together
  MyApp.Repo
]"""},
   {'step': 'Presence state lived in those processes, so restarting them lost it even for clients that reconnected instantly.',
    'code': """def terminate(_reason, state) do
  Presence.remove(state.user_id)   # never runs on a brutal kill
end"""},
   {'step': 'The fix was to move presence out of the connection process into a supervised table with a heartbeat.',
    'code': """# ETS row per user, updated by a heartbeat, expired by a sweep
:ets.insert(:presence, {user_id, System.monotonic_time(:second)})
# a user is online if the row is younger than 30 seconds"""},
   {'step': 'Deploys became rolling, and the presence sweep stopped depending on a clean shutdown.',
    'code': """# before: 4% of users offline after each deploy until reload
# after:  presence converges within one heartbeat interval, no reload needed"""}],
  'failures': [
   {'what': 'The first fix was a terminate callback that cleaned up presence.',
    'why': 'terminate is not guaranteed to run, especially on a kill or a node shutdown, so cleanup that only happens there is cleanup that sometimes does not happen.',
    'fix': 'Model liveness with a timestamp and a sweep, so the state expires on its own rather than depending on a callback firing.'},
   {'what': 'The team scaled the load balancer first.',
    'why': 'The sockets were dropping because the processes owning them were restarted, and no amount of balancer capacity changes what a restart does to a supervision tree.',
    'fix': 'Look at the supervision tree during the failure: which children restart together, and what state dies with them.'},
   {'what': 'Presence was rebuilt from the database on every restart.',
    'why': 'The query took eleven seconds at peak and every node ran it, so the recovery itself became the outage.',
    'fix': 'Rebuild from the cheapest source available, cap the work, and let the system converge over a heartbeat rather than all at once.'}],
  'question': 'What state in your system dies when a process restarts, and who notices?'},
 {'title': 'The queue that grew all weekend',
  'context': 'A job queue was implemented as a GenServer with a list of work. Producers cast jobs in, one worker consumed them. On a normal day the mailbox was empty by evening. On a Monday the team found 2.4 million queued messages, the node at 6GB of memory, and the consumer making no progress because every job called a third party API that was rate limiting.',
  'flow': [
   {'step': 'Casts are fire and forget, so producers kept sending while the consumer stalled, and nothing pushed back.',
    'code': """GenServer.cast(MyApp.Queue, {:job, payload})   # returns :ok immediately"""},
   {'step': 'The consumer did the HTTP call inside handle_cast, so a 30 second timeout blocked the whole queue.',
    'code': """def handle_cast({:job, payload}, state) do
  HTTPoison.post!(url, payload, [], timeout: 30_000)   # serialised, and slow
  {:noreply, state}
end"""},
   {'step': 'The fix was a real queue with backpressure: a bounded queue in the database or a broker, and a consumer that acks.',
    'code': """# enqueue is a row insert with a visibility timeout
# the consumer takes a batch, acks on success, and the row becomes visible again on failure"""},
   {'step': 'The rate limit became an explicit policy, with a token bucket and a delay, instead of a timeout.',
    'code': """# 20 requests/second, refill every 50ms, retry with backoff on 429"""}],
  'failures': [
   {'what': 'The queue was made bigger to absorb the backlog.',
    'why': 'An unbounded mailbox is not a queue, it is memory; growing it moved the failure from slow to out of memory.',
    'fix': 'Bound the intake, reject or slow the producer, and keep the backlog in storage that survives a restart.'},
   {'what': 'The consumer was given more concurrency inside the same process.',
    'why': 'More work inside one process is still one process: the callbacks run one after another, and the mailbox keeps growing.',
    'fix': 'Scale by starting more supervised workers, and keep each one small, so a slow call costs one worker rather than the queue.'},
   {'what': 'Nothing measured the backlog.',
    'why': 'A queue length is the earliest signal that production is slower than consumption, and it was invisible until the node ran out of memory.',
    'fix': 'Emit the queue length as a telemetry gauge and alert on the trend, not on the crash.'}],
  'question': 'Where can work pile up in your system, and what tells you before the memory does?'},
]

PROJECTS = [
 {'title': 'A supervised cache with ETS and one writer',
  'brief': 'Build a cache that serves reads from ETS with no message passing, takes writes through one supervised GenServer, expires entries on a timer, and survives a restart of the writer.',
  'time': 'A weekend',
  'stack': 'Elixir, ETS, ExUnit',
  'steps': [
   {'text': 'Create a public named table with read and write concurrency, owned by a long lived process.',
    'code': """:ets.new(:cache, [:named_table, :public, read_concurrency: true, write_concurrency: true])"""},
   {'text': 'Serve reads directly from the caller, with a hit and miss path that never touches a process.',
    'code': """case :ets.lookup(:cache, key) do
  [{^key, value}] -> {:ok, value}
  [] -> :miss
end"""},
   {'text': 'Send writes and expiry through one supervised process, and rebuild the table if the owner dies.',
    'code': """def init(_), do: {:ok, :ets.new(:cache, [:named_table, :public])}"""},
   {'text': 'Load test both shapes and record the numbers.',
    'code': """# GenServer cache: 1,100 reads/s ceiling, mailbox 14k
# ETS cache: reads scale with schedulers, mailbox 0"""}],
  'done': ['Reads that never send a message, proved with a mailbox length of zero under load.', 'A restart of the writer that leaves the cache usable.', 'A comparison table with the single GenServer version.'],
  'learn': 'A process is for state that must be ordered, not for every read.'},
 {'title': 'A supervisor tree that degrades instead of dying',
  'brief': 'Build an app where a failing dependency makes one feature return degraded results while the web endpoint keeps serving, and prove it by killing the dependency in a test.',
  'time': 'A weekend',
  'stack': 'Elixir, OTP, ExUnit',
  'steps': [
   {'text': 'Put the risky worker in its own supervisor under the application, not next to the endpoint.',
    'code': """children = [MyAppWeb.Endpoint, {MyApp.PollerSupervisor, []}]"""},
   {'text': 'Make the failure a value, not an exception, and back off between attempts.',
    'code': """{:error, reason} -> Process.send_after(self(), :poll, backoff(state))"""},
   {'text': 'Expose the degraded state so the UI can show it.',
    'code': """def status, do: %{poller: :degraded, last_error: last_error()}"""},
   {'text': 'Test it by pointing the client at a dead port and asserting the endpoint still returns 200.',
    'code': """assert HTTPoison.get!(base_url() <> "/health").status_code == 200"""}],
  'done': ['A test where the dependency is dead and the app still serves.', 'A log with one warning per attempt and a growing backoff.', 'A status endpoint that reports the degraded feature.'],
  'learn': 'Fault tolerance is a tree shape and a failure policy, not a try/rescue.'},
 {'title': 'A release you can deploy anywhere',
  'brief': 'Build an Elixir release that reads all its configuration at boot, fails loudly when a variable is missing, and runs the same artefact in two environments against different databases.',
  'time': 'An evening',
  'stack': 'Elixir, mix release, Docker',
  'steps': [
   {'text': 'Move every environment dependent value into config/runtime.exs with fetch_env!.',
    'code': """config :my_app, MyApp.Repo, url: System.fetch_env!("DATABASE_URL")"""},
   {'text': 'Build the release once and start it twice with different variables.',
    'code': """MIX_ENV=prod mix release"""},
   {'text': 'Prove the failure path: start it with the variable unset and read the error.',
    'code': """** (System.EnvError) could not fetch environment variable "DATABASE_URL\""""},
   {'text': 'Add a health endpoint that reports which database host the node reached.',
    'code': """def health(conn, _), do: json(conn, %{db: db_hostname()})"""}],
  'done': ['One artefact, two environments, no rebuild.', 'A boot that fails fast with a clear message when config is missing.', 'A health endpoint that shows the database host per node.'],
  'learn': 'Configuration is a runtime concern, and the build should not know where it will run.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "debugging", "practical",
                   "practical", "debugging", "practical", "system design", "system design"]

VIDEOS = {
 'The BEAM: processes, mailboxes and preemption': {
  'id': 'A4x6IfceJCM',
  'title': 'BEAM Concurrency in Action • Sasa Juric • YOW! 2022', 'channel': 'GOTO Conferences', 'length': '49:07', 'views': '15K',
  'why': 'The clearest talk on what the BEAM actually does: processes, scheduling, preemption and why a crash is isolated. Long, and worth it once, because every other concept on this page rests on it.'},
 'Pattern matching and function clauses': {
  'id': 'kXqdkAnHXiE',
  'title': 'Elixir crash course #14: Pattern matching', 'channel': 'Daniel Bergholz [EN]', 'length': '24:07', 'views': '2.7K',
  'why': 'A small channel, and the most thorough walk through matching, pinning and function heads found. It is part 14 of a course, so the syntax basics come from the earlier parts.'},
 'GenServer: the shape of a stateful process': {
  'id': 'zC7TcrRi46Q',
  'title': 'Elixir GenServer basics', 'channel': 'omgneering', 'length': '8:10', 'views': '23K',
  'why': 'Eight minutes that build a GenServer with call, cast and state on screen, which is exactly the shape this concept describes. The best views to minutes ratio of anything found on the topic.'},
 'Supervision trees: let it crash, on purpose': {
  'id': '4SCwubzqsVU',
  'title': 'The ABCs of OTP - Jesse J. Anderson', 'channel': 'Erlang Solutions', 'length': '42:20', 'views': '26K',
  'why': 'The OTP talk that explains supervisors, strategies and restart intensity from first principles, by someone who has run them in production for years. Watch the supervision half for this concept.'},
 'Task, Agent and Registry: the concurrency toolbox': {
  'id': 'XrQVmTkVonM',
  'title': 'Learn Elixir: OTP, GenServers, Agents, & Tasks', 'channel': 'Learn Elixir', 'length': '13:05', 'views': '9.3K',
  'why': 'Covers Task, Agent and GenServer in one pass, which is the comparison a beginner needs before reaching for a GenServer for everything. Registry is not covered, so take that from the code here.'},
 'Mix, dependencies and releases': {
  'id': '_GHKTCFcdaQ',
  'title': 'Mix Releases for Elixir: everything you need to know', 'channel': 'Andrew Stewart', 'length': '38:03', 'views': '2.8K',
  'why': 'A small channel, and the only video found that walks a real release end to end: build, boot, remote console, runtime config. Thirty eight minutes is the honest length for a topic most tutorials skip.'},
 'Immutability and the data you actually use': {
  'id': '_uKorrkyWPM',
  'title': 'Pattern Matching | Elixir Getting Started Guide', 'channel': 'Elixir Mentor', 'length': '24:57', 'views': '1.5K',
  'why': 'A small channel, and it spends its time on matching against maps and structs, which is how you take immutable data apart in practice. Pair it with the cost notes on lists and binaries in this concept.'},
 'Operating it: telemetry, Logger and the process table': {
  'id': '4OBtc_eIKIE',
  'title': 'Monitoring Elixir With OpenTelemetry | Kamil Kowalski | ElixirConf EU 2021', 'channel': 'Code Sync', 'length': '38:43', 'views': '4.8K',
  'why': 'A conference talk on instrumenting a real Elixir service: what to measure, what the BEAM gives you for free, and where the traces pay off. It predates some library names, and the reasoning holds.'},
}

DIAGRAMS = {"concept": {
  'The BEAM: processes, mailboxes and preemption': {
    'svg': chain([
      {'t': 'Spawn a process', 's': 'a few kilobytes, scheduled by the VM', 'f': 'fails here: spawning per request with no limit turns traffic into memory'},
      {'t': 'A message arrives', 's': 'copied into that process mailbox', 'f': 'fails here: a 1MB payload sent to 1,000 processes is 1GB of copying'},
      {'t': 'The scheduler runs it', 's': 'preemptive, counted in reductions', 'f': 'fails here: a blocking NIF takes the scheduler thread with it'},
      {'t': 'It crashes', 's': 'the supervisor decides what happens', 'f': 'fails here: with no supervisor the crash is invisible and the work is lost'},
      {'t': 'Its state dies with it', 's': 'nothing shared, nothing corrupted', 'f': 'fails here: state you needed lived only in that process'},
    ]),
    'caption': 'The life of one BEAM process, and the five ways it costs you.',
    'steps': steps(
      ('Spawn a process', 'is how you get concurrency: no thread pool, no config', 'a pid, and a mailbox', 'spawning one per request without a bound turns a traffic spike into a memory graph: put the spawn under a supervisor and cap the work in flight'),
      ('A message arrives', 'is copied into the receiving process mailbox', 'an immutable term, copied once per receiver', 'large messages are the hidden cost of this model: send a reference or a small payload, and measure before fanning out a megabyte'),
      ('The scheduler runs it', 'gives each process a slice, counted in reductions', 'progress, then a context switch', 'a NIF that blocks or a long dirty computation stalls a scheduler thread: keep blocking work in dirty schedulers or in a port'),
      ('It crashes', 'sends an exit signal to whoever is linked', 'a restart, or an escalation', 'an unsupervised process that crashes simply disappears, and the work it owned is lost with no log unless you linked it or supervised it'),
      ('Its state dies with it', 'is the design: no shared memory to corrupt', 'a clean restart from a known state', 'if that state mattered, it has to live in ETS, a database or a supervised sibling, because a restart does not bring it back')),
  },
  'Supervision trees: let it crash, on purpose': {
    'svg': chain([
      {'t': 'Application supervisor', 's': 'the top of the tree', 'f': 'fails here: everything under one supervisor restarts together'},
      {'t': 'Endpoint child', 's': 'must stay up', 'f': 'fails here: a sibling crash loop exhausts max_restarts and the endpoint dies too'},
      {'t': 'Poller supervisor', 's': 'allowed to give up', 'f': 'fails here: max_restarts set too low makes a transient blip permanent'},
      {'t': 'Worker restarts', 's': 'fresh state, same configuration', 'f': 'fails here: a crash loop with no backoff burns CPU and fills the log'},
      {'t': 'Escalation', 's': 'reached_max_restarts reaches the parent', 'f': 'fails here: the whole app stops, correct only if the child is truly broken'},
    ]),
    'caption': 'A supervision tree, and the five decisions that decide whether a crash stays small.',
    'steps': steps(
      ('Application supervisor', 'owns the shape of the system and its restart strategy', 'child specs, in order, with strategies', 'one flat list of children means every crash is a sibling of the web endpoint: group risky work under its own supervisor'),
      ('Endpoint child', 'is the part users notice', 'a listening socket', 'a crash loop elsewhere that escalates takes the endpoint down with it, which is how a dependency outage becomes a total outage'),
      ('Poller supervisor', 'contains the risky work in its own subtree', 'a subtree that can fail independently', 'restart limits that are too tight turn a ten second blip into a permanent stop: set max_restarts against the real failure rate'),
      ('Worker restarts', 'starts the child from a known state', 'a new process, and an entry in the log', 'restarting immediately on every failure is a busy loop: back off inside the child, and let the supervisor handle the truly unexpected'),
      ('Escalation', 'is the system admitting the subtree is unhealthy', 'a shutdown of the parent, and its own decision', 'that is correct behaviour for a broken child and wrong for a flaky dependency: the fix is the failure policy, not a higher restart limit')),
  },
}}
