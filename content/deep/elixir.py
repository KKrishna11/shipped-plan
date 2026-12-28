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
  {'name': 'The BEAM: processes, mailboxes and preemption',
   'body': 'A BEAM process is not an OS thread: it is a few kilobytes of memory scheduled by the VM, and a node runs millions of them. Each has a mailbox, receives messages with receive, and shares nothing with any other process. The scheduler is preemptive and counts reductions, so one process cannot hog a core the way a busy thread can. Garbage collection is per process, which is why a large heap in one process does not pause the whole node. The cost is that state must be owned by a process and reached by message, and that messaging is copying.',
   'lang': 'elixir',
   'code': """# a process is a function, and it dies when the function returns
pid = spawn(fn ->
  receive do
    {:add, a, b, from} -> send(from, {:sum, a + b})
  end
end)

send(pid, {:add, 2, 3, self()})
receive do
  {:sum, n} -> IO.puts("sum #{n}")     # sum 5
after
  1_000 -> IO.puts("no answer in 1s")   # the timeout you always write
end

# how many processes does this node have, and how many are ready to run?
:erlang.system_info(:process_count)
:erlang.statistics(:run_queue)          # a run queue that stays long is a CPU problem

# a mailbox that never drains is a memory leak you can see
Process.info(pid, :message_queue_len)   # {:message_queue_len, 0}""",
  },
  {'name': 'Pattern matching and function clauses',
   'body': 'In Elixir = is a match, not an assignment: the left side is a pattern and the right side a value, and a mismatch raises MatchError. That one change removes most defensive code. You destructure a map by naming the keys you need, you pin an existing value with ^, and you write several clauses of the same function and let the arguments choose. A FunctionClauseError is not a bug in the language, it is the language telling you the input shape you did not handle. Guards add conditions that patterns cannot express, like a number being positive.',
   'lang': 'elixir',
   'code': """defmodule Orders do
  # clauses are tried in order, and the first match wins
  def describe(%{status: :paid, total: t}) when t > 10_000, do: "large paid order"
  def describe(%{status: :paid}), do: "paid order"
  def describe(%{status: :refunded}), do: "refunded"
  def describe(_), do: "unknown"

  # destructuring in the head, and the pin operator
  def find(orders, %{id: wanted} = criteria) do
    Enum.find(orders, fn %{id: id} -> id == wanted end)
  end
end

Orders.describe(%{status: :paid, total: 25_000})   # "large paid order"
# Orders.describe("nope")
# ** (FunctionClauseError) no function clause matching in Orders.describe/1

# = is a match: this rebinds, and the shape must agree
%{id: id, total: total} = %{id: 7, total: 100, status: :paid}
^id = 7                                           # pin: match, do not rebind""",
  },
 ],
}

PAGE['concepts'] += [
  {'name': 'GenServer: the shape of a stateful process',
   'body': 'A GenServer is a process with a protocol: a callback for each kind of message. handle_call answers the caller and is synchronous, handle_cast is fire and forget, handle_info catches everything else including timers. The state is an argument in and a return value out, never a variable you mutate, and that is what makes it testable. The important property is that a GenServer is one process: every call is serialised, so a slow callback blocks every caller behind it, and a single GenServer holding all your work is a bottleneck with a friendly name.',
   'lang': 'elixir',
   'code': """defmodule Counter do
  use GenServer

  # client API: what callers see
  def start_link(initial \\\\ 0), do: GenServer.start_link(__MODULE__, initial, name: __MODULE__)
  def bump, do: GenServer.cast(__MODULE__, :bump)
  def value, do: GenServer.call(__MODULE__, :value)

  # server callbacks: state in, state out
  @impl true
  def init(initial), do: {:ok, initial}

  @impl true
  def handle_cast(:bump, n), do: {:noreply, n + 1}

  @impl true
  def handle_call(:value, _from, n), do: {:reply, n, n}

  @impl true
  def handle_info(:tick, n), do: {:noreply, n}      # timers land here
end

{:ok, _} = Counter.start_link(0)
Counter.bump()
Counter.value()            # 1

# what a slow callback looks like from the outside
# ** (exit) exited in: GenServer.call(Counter, :value, 5000)
#     ** (EXIT) time out
# one process, serialised: 5s of work in handle_call is 5s for every caller""",
  },
  {'name': 'Supervision trees: let it crash, on purpose',
   'body': 'A supervisor starts children, watches them, and restarts them according to a strategy. one_for_one restarts the failed child, rest_for_one also restarts everything started after it, one_for_all restarts the group. The limits are max_restarts in max_seconds, and when they are exceeded the supervisor itself terminates and its parent decides what to do, which is how a crash loop reaches the top and takes the application down. That is a feature: a component that cannot stay up for a minute is not healthy, and the supervisor escalates instead of pretending. The design work is the shape of the tree, so a failing subsystem restarts a small subtree and not the world.',
   'lang': 'elixir',
   'code': """defmodule MyApp.Application do
  use Application

  @impl true
  def start(_type, _args) do
    children = [
      {Registry, keys: :unique, name: MyApp.Registry},
      MyApp.Repo,
      MyAppWeb.Endpoint,
      # a supervised task supervisor for fire and forget work
      {Task.Supervisor, name: MyApp.TaskSupervisor},
      # dynamic children: one per connected user, started on demand
      {DynamicSupervisor, name: MyApp.UserSupervisor, strategy: :one_for_one}
    ]

    # :one_for_one is the default; :rest_for_one matters when order matters
    Supervisor.start_link(children,
      strategy: :one_for_one,
      max_restarts: 10,
      max_seconds: 60,
      name: MyApp.Supervisor)
  end
end

# a crash loop that exceeds the limits takes the whole tree down:
# ** (EXIT) shutdown: failed to start child: MyApp.Repo
# ** (EXIT) reached_max_restarts
# that is the supervisor escalating, not a bug to silence""",
  },
  {'name': 'Task, Agent and Registry: the concurrency toolbox',
   'body': 'Most concurrency does not need a GenServer. Task.async starts a process and returns a handle, Task.await collects the result, and Task.async_stream runs a list with a concurrency limit, which is the right tool for calling twenty endpoints at once. Agent is a GenServer specialised for one piece of state, useful in tests and small caches and rarely in production code you care about. Registry maps a name to a process so you can find the process for a user id without a global table, and it is how per-entity processes are addressed. ETS is the other half: a process-owned table that many processes can read, which is how you avoid routing every read through one server.',
   'lang': 'elixir',
   'code': """# fan out, then collect: 20 calls in parallel, not 20 in sequence
results =
  1..20
  |> Task.async_stream(&fetch_price/1, max_concurrency: 10, timeout: 5_000)
  |> Enum.map(fn {:ok, price} -> price end)

# a supervised task: if the caller dies, the task does not linger
{:ok, pid} = Task.Supervisor.start_child(MyApp.TaskSupervisor, fn -> send_email(user) end)

# a registered per-user process, found by key
{:ok, _} = Registry.register(MyApp.Registry, {:user, 42}, nil)
[{pid, _}] = Registry.lookup(MyApp.Registry, {:user, 42})

# a table many processes read without asking a server
:ets.new(:prices, [:named_table, :public, read_concurrency: true])
:ets.insert(:prices, {:sku_1, 499})
:ets.lookup(:prices, :sku_1)        # [{:sku_1, 499}]

# Agent: fine for a counter in a test, not for your hot path
{:ok, agent} = Agent.start_link(fn -> 0 end)
Agent.update(agent, &(&1 + 1))""",
  },
  {'name': 'Mix, dependencies and releases',
   'body': 'Mix is the build tool: mix new creates a project, mix.exs declares the app and its dependencies, mix deps.get fetches them, mix test runs the suite. Configuration has two files and the difference matters: config/config.exs is evaluated at compile time, and config/runtime.exs is evaluated when the release boots, which is where anything from the environment belongs. A release bundles the VM, your code and the dependencies into one directory you can copy to a server and start with bin/app start. Hot code upgrades exist and almost nobody uses them, because a rolling deploy of containers is simpler and easier to reason about.',
   'lang': 'elixir',
   'code': """# mix.exs
def project do
  [app: :my_app, version: "0.1.0", elixir: "~> 1.17",
   deps: deps(), releases: [my_app: [include_executables_for: [:unix]]]]
end

defp deps do
  [{:phoenix, "~> 1.7"}, {:ecto_sql, "~> 3.11"}, {:postgrex, ">= 0.0.0"}]
end

# config/runtime.exs: read at boot, so the same build runs everywhere
import Config
if config_env() == :prod do
  config :my_app, MyApp.Repo,
    url: System.fetch_env!("DATABASE_URL"),
    pool_size: String.to_integer(System.get_env("POOL_SIZE", "10"))
end

# build and run
# MIX_ENV=prod mix release
# _build/prod/rel/my_app/bin/my_app start
# the classic failure: System.get_env in config.exs, which bakes the value
# into the build, so every environment gets the value from the build machine""",
  },
]

PAGE['concepts'] += [
  {'name': 'Immutability and the data you actually use',
   'body': 'Data in Elixir does not change: updating a map returns a new map that shares almost all of its structure with the old one, so the copy is cheap and the old value stays valid for anyone holding it. That is what makes concurrency safe without locks. The practical consequences: lists are linked, so prepending is O(1) and appending is O(n); a map with more than a few dozen keys is a hash map with O(log n) access; strings are UTF-8 binaries and concatenating them in a loop is the one place where immutability costs you, which is why iodata and IO.iodata_to_binary exist.',
   'lang': 'elixir',
   'code': """# updating shares structure: this is not a deep copy
user = %{id: 7, name: "Krishna", plan: %{name: :pro, seats: 3}}
upgraded = put_in(user.plan.seats, 10)
user.plan.seats        # 3, unchanged
upgraded.plan.seats    # 10

# lists are linked: prepend is cheap, append is a walk
list = [1, 2, 3]
[0 | list]             # [0, 1, 2, 3], O(1)
list ++ [4]            # O(n) in the length of list

# building a large string by concatenation is the classic quadratic loop
Enum.reduce(1..10_000, "", fn i, acc -> acc <> Integer.to_string(i) end)   # slow
1..10_000 |> Enum.map(&Integer.to_string/1) |> IO.iodata_to_binary()       # fast

# match on the shape you need, and the data tells you what it is
case File.read("config.json") do
  {:ok, body} -> Jason.decode!(body)
  {:error, :enoent} -> %{}
  {:error, reason} -> raise "config unreadable: #{reason}"
end""",
  },
  {'name': 'Operating it: telemetry, Logger and the process table',
   'body': 'A running BEAM node tells you almost everything if you ask it: process count, run queue length, memory per process, mailbox sizes, and reductions per process, which is CPU work. :observer.start gives you all of it in a window, and :telemetry is how libraries and your own code emit measurements you can ship to a collector. The production failures specific to this runtime are worth memorising: a mailbox that grows because a consumer is slower than its producer, a binary that stays alive because a small slice of it is still referenced, and a process count that climbs because something starts processes it never stops.',
   'lang': 'elixir',
   'code': """# attach to telemetry events and forward them as metrics
:telemetry.attach("log-slow", [:my_app, :request, :stop], fn _event, measurements, meta, _ ->
  if measurements.duration > 1_000_000 do        # native units: microseconds
    Logger.warning("slow request", path: meta.path, ms: div(measurements.duration, 1000))
  end
end, nil)

# the numbers to look at first on a node that feels wrong
:erlang.system_info(:process_count)
:erlang.system_info(:process_limit)
:erlang.statistics(:run_queue)                    # long queue: CPU bound
:erlang.memory(:total)                            # total, and :binary for binaries
Process.list() |> Enum.map(&Process.info(&1, :message_queue_len))
|> Enum.sort_by(fn {_, {:message_queue_len, n}} -> -n end) |> Enum.take(5)

# a big binary kept alive by a small sub-binary is a real leak:
# binary_part/3 or :binary.copy/1 detaches the slice
small = :binary.part(big, 0, 10)                  # still references big
detached = :binary.copy(small)                    # a copy that does not""",
  },
]

PAGE['worked'] = [
  {'title': 'The GenServer that made the app single threaded',
   'problem': 'A team put the price cache in one GenServer. Every request called it. At 200 requests a second it was fine; at 3,000 the p99 went to four seconds and the node was at 15 percent CPU, which made no sense until someone looked at the mailbox.',
   'steps': [
    {'text': 'Look at the process, not the CPU: mailbox length and reductions on the one server.',
     'code': """Process.info(pid, [:message_queue_len, :reductions])
# {:message_queue_len, 14_000} {:reductions, 900_000_000}"""},
    {'text': 'Confirm the shape: every read is serialised through one process, so throughput is one callback at a time.',
     'code': """def handle_call({:get, sku}, _from, state), do: {:reply, Map.get(state, sku), state}
# 3,000 callers queue behind whichever callback is running"""},
    {'text': 'Move the reads out of the process: an ETS table that any process can read concurrently.',
     'code': """table = :ets.new(:prices, [:named_table, :public, read_concurrency: true, write_concurrency: true])
:ets.insert(table, {:sku_1, 499})
:ets.lookup(:prices, :sku_1)     # no message, no queue, no single process"""},
    {'text': 'Keep one process for writes, which are rare, and let reads be direct.',
     'code': """def handle_cast({:set, sku, price}, state) do
  :ets.insert(:prices, {sku, price})
  {:noreply, state}
end"""},
    {'text': 'Re-measure the same numbers: mailbox, p99, and the read throughput that was the actual limit.',
     'code': """# before: mailbox 14,000, p99 4.1s, ~1,100 reads/s ceiling
# after:  mailbox 0,      p99 38ms, reads scale with schedulers"""}],
   'final': 'Reads that never enter a process, writes that stay serialised, and a mailbox that stays empty. The GenServer was not slow; routing every read through one process was.'},
  {'title': 'The crash loop that took the whole application down',
   'problem': 'A dependency started returning 500s. The worker that polled it crashed on every failure, the supervisor restarted it, and after ten restarts in sixty seconds the supervisor itself terminated, which took the web endpoint down with it. A dependency outage became a total outage.',
   'steps': [
    {'text': 'Read the log properly: the supervisor did not fail, it gave up, and it says so.',
     'code': """** (EXIT) shutdown: failed to start child: MyApp.Poller
** (EXIT) reached_max_restarts"""},
    {'text': 'Separate the things that must not die from the things that are allowed to die: the poller belongs in its own tree.',
     'code': """children = [
  MyAppWeb.Endpoint,                                  # must stay up
  {MyApp.PollerSupervisor, []}                        # allowed to give up
]"""},
    {'text': 'Make the failure a normal outcome rather than an exception, and back off instead of hammering.',
     'code': """def handle_info(:poll, state) do
  case MyApp.Client.fetch() do
    {:ok, items} -> process(items); Process.send_after(self(), :poll, 30_000)
    {:error, reason} ->
      Logger.warning("poll failed: #{inspect(reason)}")
      Process.send_after(self(), :poll, min(state.backoff * 2, 300_000))
  end
  {:noreply, state}
end"""},
    {'text': 'Set the restart limits deliberately, so a genuinely broken child still escalates.',
     'code': """{MyApp.Poller, []},  # restart: :permanent, and its supervisor has max_restarts: 5"""},
    {'text': 'Prove it: kill the dependency in staging and check the endpoint still serves.',
     'code': """# dependency down 5 minutes: endpoint 200s throughout, poller logs backoff,
# one warning per attempt, no restart storm"""}],
   'final': 'A dependency failure that degrades one feature instead of the service, backoff instead of a restart storm, and a supervisor limit that still escalates when the child is genuinely broken.'},
]

PAGE['worked'] += [
  {'title': 'The memory that grew because of one small slice',
   'problem': 'A service parsed 5MB uploads, kept a 40 byte slice of each for a preview, and dropped the rest. Memory grew by hundreds of megabytes a day and every restart bought a few hours. Nothing in the code held a reference to the big binary.',
   'steps': [
    {'text': 'Measure by process, not by node total: the top processes by memory tell you whether it is one process or a thousand.',
     'code': """Process.list()
|> Enum.map(&{&1, Process.info(&1, :memory)})
|> Enum.sort_by(fn {_, {:memory, m}} -> -m end) |> Enum.take(3)
# one connection process holding 5MB per upload"""},
    {'text': 'Recognise the pattern: a sub-binary references the parent binary, so the slice keeps all 5MB alive.',
     'code': """preview = :binary.part(big, 0, 40)     # 40 bytes, and a reference to 5MB"""},
    {'text': 'Detach the slice so the parent can be collected.',
     'code': """preview = :binary.copy(:binary.part(big, 0, 40))"""},
    {'text': 'Watch the binary memory, which is separate from process memory and is where this shows up.',
     'code': """:erlang.memory(:binary)
# before: 1.4GB and climbing with uploads
# after:  90MB steady"""}],
   'final': 'A one line copy that detached the slice, a measurement that showed the leak by process, and a dashboard panel on binary memory so the next one is visible.'},
  {'title': 'The deploy where every node read the same database URL',
   'problem': 'A team built one release and deployed it to staging and production. Both connected to the production database. The staging node ran migrations against production, and the first anyone knew was a column that had changed on live.',
   'steps': [
    {'text': 'Find where the value came from: config.exs is compile time, so System.get_env there is frozen into the build.',
     'code': """# config/config.exs  -- evaluated when the release is BUILT
config :my_app, MyApp.Repo, url: System.get_env("DATABASE_URL")"""},
    {'text': 'Move anything environment specific into runtime.exs, which runs when the node boots.',
     'code': """# config/runtime.exs
import Config
config :my_app, MyApp.Repo, url: System.fetch_env!("DATABASE_URL")"""},
    {'text': 'Make the boot fail loudly when the variable is missing, instead of starting with nil.',
     'code': """# fetch_env! raises at boot: a bad deploy fails immediately, not at first query"""},
    {'text': 'Add the check that catches it before a human does.',
     'code': """# a health endpoint that reports the database host, not the full URL
def health, do: json(conn, %{db_host: Application.get_env(:my_app, MyApp.Repo)[:hostname]})"""}],
   'final': 'One build that can be deployed anywhere, a boot that refuses to start without its configuration, and a health endpoint that shows which database the node actually reached.'},
]

PAGE['mistakes'] = [
  {'title': 'Putting everything in one GenServer',
   'wrong': 'def handle_call({:get, sku}, _from, state), do: {:reply, Map.get(state, sku), state}',
   'right': 'ETS for concurrent reads, and a process only where serialisation is the point',
   'why': 'A GenServer is one process, so every call is serialised and throughput is one callback at a time no matter how many cores you have. You find it as a mailbox in the tens of thousands, p99 rising while CPU stays low, and a single process at the top of the memory list. Keep the process for the writes that must be ordered, and move reads to ETS or to the caller.'},
  {'title': 'Doing slow work inside handle_call',
   'wrong': 'def handle_call(:sync, _from, state) do\n  result = HTTPoison.get!(url, [], timeout: 30_000)   # 30s inside the server\n  {:reply, result, state}\nend',
   'right': 'return quickly, do the work in a Task, and send the result back with handle_info',
   'why': 'Every caller behind that callback waits, and callers time out at five seconds by default, so a slow dependency turns into GenServer.call timeouts across the app. You find it as `exited in: GenServer.call(...) ** (EXIT) time out` in the logs and as a mailbox that drains only after the dependency recovers. The server should own state, not do I/O on the critical path.'},
  {'title': 'Reading environment variables at compile time',
   'wrong': '# config/config.exs\nconfig :my_app, url: System.get_env("SERVICE_URL")',
   'right': 'config/runtime.exs with System.fetch_env!, so the value is read at boot',
   'why': 'config.exs is evaluated when the release is built, so the value from the build machine is baked into every deployment of that artefact, and staging talks to production. You find it as two environments behaving identically, or a host that is wrong only on one node. Move environment dependent config to runtime.exs and use fetch_env! so a missing value fails the boot instead of the request.'},
  {'title': 'Rescuing everything so nothing crashes',
   'wrong': 'try do\n  risky()\nrescue\n  _ -> :ok\nend',
   'right': 'let it crash, and put the recovery in the supervisor where the restart is defined',
   'why': 'A blanket rescue hides the state that caused the failure and keeps a process alive in a state nobody designed, which is exactly what supervision exists to avoid. You find it as a process that logs nothing and returns wrong answers, or a task that "succeeds" with an empty result. Rescue only errors you can handle, log the rest, and let the supervisor restart from a known state.'},
  {'title': 'Starting processes that nobody stops',
   'wrong': 'spawn(fn -> loop_forever() end)',
   'right': 'a supervised child, or a Task under a Task.Supervisor',
   'why': 'An unsupervised process survives its parent, is invisible in the supervision tree, and accumulates until the node runs out of memory or processes. You find it as a process count that climbs on a graph and never falls, and as `:erlang.system_info(:process_count)` growing after every deploy. Start processes under a supervisor, and give long lived ones a shutdown path.'},
]

PAGE['interview'] = [
  {'q': 'What is a BEAM process, and how is it different from an OS thread?',
   'a': 'It is a lightweight process scheduled by the VM, a few kilobytes, with its own mailbox and heap and no shared memory. The scheduler is preemptive and counts reductions, so no process can monopolise a core, and garbage collection is per process. A node runs millions of them, which is why thread per connection is not the model.'},
  {'q': 'What does the = operator do in Elixir?',
   'a': 'It matches: the left side is a pattern and the right side is a value, and it raises MatchError when the shape disagrees. That is how destructuring, function clause selection and validation all work. The pin operator ^ matches against an existing value instead of rebinding.'},
  {'q': 'What happens when a process crashes?',
   'a': 'Its supervisor gets an exit signal and applies its restart strategy, restarting that child or a group of them. If restarts exceed max_restarts within max_seconds, the supervisor terminates and its parent decides, up to the application. That escalation is deliberate: a component that cannot stay up is not healthy, and hiding it makes the failure worse.'},
  {'q': 'Why is a single GenServer a scalability problem?',
   'a': 'Because it is one process, so every call is serialised: throughput is one callback at a time regardless of cores. It shows up as a long mailbox and rising p99 with low CPU. The fix is to keep the process for ordered writes and move concurrent reads to ETS, or shard by key with a Registry.'},
  {'q': 'What is the difference between handle_call, handle_cast and handle_info?',
   'a': 'handle_call is synchronous and replies to the caller, handle_cast is asynchronous and does not, and handle_info receives everything else, including timer messages and messages from other processes. The choice is a contract with the caller: use call when the caller needs the answer or must know it failed.'},
  {'q': 'Where does configuration belong, and why?',
   'a': 'Anything that differs between environments goes in config/runtime.exs, which is evaluated when the release boots. config.exs is compile time, so an environment variable read there is baked into the artefact. Using fetch_env! at boot turns a missing variable into a failed deploy rather than a failed request.'},
  {'q': 'How do you find a memory leak in an Elixir node?',
   'a': 'I look at memory per process and at binary memory separately, because sub-binaries that reference a large parent are the classic leak. Then I check mailbox lengths for a consumer falling behind, and process count for processes nobody stops. :observer shows all three live, and :erlang.memory(:binary) is the number that catches the binary case.'},
  {'q': 'What does a release give you that mix run does not?',
   'a': 'A self contained directory with the VM, the code and the dependencies, started by a script, with runtime configuration evaluated at boot and a remote console for a running node. It is the artefact you deploy, and it is why the same build can run in staging and production with different environment variables.'},
  {'q': 'How would you design a per-user process for a chat feature?',
   'a': 'A DynamicSupervisor for the processes and a Registry keyed by user id for lookup, with the process holding that user socket or session state. On disconnect the process stops, and the supervisor removes it. The registry is what makes the lookup O(1) instead of a global map behind one server.'},
  {'q': 'When would you not choose Elixir?',
   'a': 'When the work is CPU bound and the ecosystem matters more than the runtime: heavy numerical work, a team already deep in another stack, or a product where the library you need does not exist and you cannot afford to write it. The BEAM is excellent at many concurrent, mostly idle things and not a shortcut for compute.'},
]

PAGE['practice'] = [
  {'task': 'Build a supervised counter: a GenServer with call and cast, a supervisor with a restart limit, and a test that kills the process and asserts the state comes back as designed.',
   'good': 'A restart you can watch in the log, a documented decision about whether state survives a crash, and a test that proves it. A good answer explains why the state is or is not persisted.'},
  {'task': 'Take a loop that calls twenty URLs in sequence and make it concurrent with Task.async_stream, then measure the difference and the failure behaviour when two of them time out.',
   'good': 'A timing before and after, a max_concurrency you can justify, and a result that reports the two failures instead of crashing the whole batch. A good answer explains what happens to the other tasks when one exits.'},
  {'task': 'Put a cache behind ETS: one process owns writes, every reader looks up directly, and a periodic task expires old entries. Then load test it against the single GenServer version.',
   'good': 'A read path with no message passing, a mailbox that stays near zero, and numbers for both versions under the same load. A good answer says what you gave up by making the table public.'},
]

PAGE['next'] = [
  ('Elixir, getting started', 'https://hexdocs.pm/elixir/introduction.html'),
  ('Elixir, GenServer', 'https://hexdocs.pm/elixir/GenServer.html'),
  ('Elixir, Supervisor and child specs', 'https://hexdocs.pm/elixir/Supervisor.html'),
  ('Elixir, mix release', 'https://hexdocs.pm/mix/Mix.Tasks.Release.html'),
]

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
