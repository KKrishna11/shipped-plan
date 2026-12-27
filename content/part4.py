# -*- coding: utf-8 -*-
from base import s, MDN

# ---------------- Python Libraries ----------------

s("pandas",
  "Series and DataFrames, indexing, filtering, groupby, joins, missing data, and reading CSV and Excel.",
  "Eighty percent of data work in Indian startups is cleaning a spreadsheet. Pandas is the tool that makes that a ten-minute job.",
  [("Pandas docs", "https://pandas.pydata.org/docs/user_guide/index.html"), ("10 minutes to pandas", "https://pandas.pydata.org/docs/user_guide/10min.html")],
  "A DataFrame is a table with an index. Almost every confusing bug is an index you did not reset.",
  "Take a messy real dataset, clean it, and answer five questions with a printed table.")
s("matplotlib",
  "Figures and axes, plots, labels, legends, subplots, and saving images for a report.",
  "Matplotlib is ugly by default and total in what it can draw. Learn the object API, not just pyplot.",
  [("Matplotlib docs", "https://matplotlib.org/stable/users/index")],
  "A figure is an object tree. Once you can name the axes, you can change anything.",
  "A four-chart report on a dataset you cleaned, saved as PNGs and used in a README.")
s("tkinter",
  "Windows, widgets, layout managers, events, and packaging a small desktop tool.",
  "The fastest way to give a non-technical person a tool they can double-click. Not pretty, and that is fine.",
  [("Tkinter docs", "https://docs.python.org/3/library/tkinter.html")],
  "Desktop apps live on one machine, so the data model can be a file. That simplicity is the feature.",
  "A desktop tool that does one job for a real person, packaged so they can run it without Python installed.")
s("turtle",
  "Drawing with a pen: movement, angles, loops, functions and recursion.",
  "This is a teaching library. Use it to explain loops and recursion to someone else; that is when you actually learn them.",
  [("Turtle docs", "https://docs.python.org/3/library/turtle.html")],
  "Recursion becomes visible when a drawing repeats itself. It is the cheapest way to see a call stack.",
  "A recursive drawing, published with the code, and a one-paragraph explanation of the recursion.")
s("eel",
  "A Python backend with an HTML/JS front end in a local Chrome window, and the two talking over exposed functions.",
  "Eel is how you ship a Python tool with a real interface without learning desktop frameworks.",
  [("Eel docs", "https://github.com/python-eel/Eel")],
  "The browser is the UI toolkit. Security is local-only: never expose a function that runs shell commands on input.",
  "A desktop app where Python does the work and the interface is HTML, packaged and shared.")
s("opencv",
  "Reading and writing images and video, colour spaces, resizing, thresholds, contours, and drawing on frames.",
  "OpenCV is the practical half of computer vision. Most production work is preprocessing, not model training.",
  [("OpenCV Python tutorials", "https://docs.opencv.org/4.x/d6/d00/tutorial_py_root.html")],
  "An image is a matrix. Every filter is arithmetic on numbers, which is why the order of operations changes the result.",
  "A tool that takes a photo or a video and produces a measurement or a marked-up frame.")

# ---------------- SQL Databases ----------------

s("mysql",
  "Tables, keys, joins, indexes, transactions, and the storage engine differences that matter.",
  "MySQL runs half the web in India. Learn EXPLAIN and the difference between InnoDB and MyISAM before you tune anything.",
  [("MySQL reference", "https://dev.mysql.com/doc/refman/8.4/en/")],
  "An index is a sorted copy. Every query plan question is really a question about which copy exists.",
  "A schema for a real app with two joins and an index you added because EXPLAIN told you to.")
s("amazon-rds",
  "Managed MySQL or Postgres on AWS: instances, storage, backups, parameter groups, read replicas and security groups.",
  "RDS is the default database answer in Indian startups. Knowing backups and failover is what separates you from a tutorial.",
  [("Amazon RDS docs", "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Welcome.html")],
  "Managed means the boring parts are somebody else's job, except the parts you configure wrong: backups, network access, sizing.",
  "A database on RDS with automated backups, a security group that only your app can reach, and a restore you actually tested.")
s("postgresql",
  "Types, joins, window functions, indexes, transactions, and the parts of SQL that make it a language.",
  "Postgres is the safest default in 2026. Learn JSONB and window functions and you can skip a lot of application code.",
  [("PostgreSQL tutorial", "https://www.postgresql.org/docs/current/tutorial.html"), ("Use the index, Luke", "https://use-the-index-luke.com/")],
  "A database is a data structure with a durability promise. Indexes are where that promise costs you writes.",
  "A schema with a window function report and a query plan you improved with one index.")

# ---------------- Streaming & Messaging ----------------

s("kafka",
  "Topics, partitions, offsets, consumer groups, retention, and delivery guarantees.",
  "Kafka is a log, not a queue. Once you see partitions as ordered streams, consumer groups make sense.",
  [("Kafka docs", "https://kafka.apache.org/documentation/")],
  "Ordering is per partition. Choose the key that must stay ordered and everything else follows.",
  "A producer and two consumer groups on one topic, with a key that keeps per-user order.")
s("aws-kinesis",
  "Streams, shards, producers, consumers, and the difference from Kafka in practice.",
  "Kinesis is Kafka with AWS billing. Shard count is your throughput dial, and it is easy to get wrong.",
  [("Kinesis docs", "https://docs.aws.amazon.com/streams/latest/dev/introduction.html")],
  "A shard is an ordered lane with a rate limit. Scaling means resharding, which is an operational event.",
  "A small stream ingesting events and a consumer writing aggregates to S3 or DynamoDB.")
s("google-pubsub",
  "Topics, subscriptions, at-least-once delivery, push and pull, and dead-letter topics.",
  "Pub/Sub is the easiest of the three to operate, and the easiest to overspend on.",
  [("Pub/Sub docs", "https://cloud.google.com/pubsub/docs/overview")],
  "A subscription is a queue per consumer. Ack deadlines are the design constraint people forget.",
  "A publisher and two subscriptions, one push to a service and one pull worker.")
s("sns",
  "Topics, subscriptions, fan-out to SQS, Lambda, email and HTTP, and message filtering.",
  "SNS is fan-out, not storage. If a message matters after it is sent, put SQS behind it.",
  [("Amazon SNS docs", "https://docs.aws.amazon.com/sns/latest/dg/welcome.html")],
  "Publish once, deliver many. The failure mode is a subscriber that silently drops messages.",
  "An SNS topic fanning out to an SQS queue and a Lambda, with a filter policy.")
s("sqs",
  "Standard and FIFO queues, visibility timeout, dead-letter queues, and long polling.",
  "Visibility timeout is the setting that breaks first. If a job takes longer than it, you will process it twice.",
  [("Amazon SQS docs", "https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html")],
  "A queue turns a promise into a process. Every consumer must be safe to run twice.",
  "A worker consuming from SQS with a dead-letter queue and a duplicate-delivery test.")
s("rabbitmq",
  "Exchanges, queues, bindings, routing keys, acknowledgements and prefetch.",
  "RabbitMQ routes; Kafka stores. Pick RabbitMQ when the routing rules are the interesting part.",
  [("RabbitMQ tutorials", "https://www.rabbitmq.com/tutorials")],
  "An exchange is a routing table. Most bugs are a binding that does not match the key you publish.",
  "Two queues bound to one exchange with different routing keys, and a consumer that acknowledges properly.")

# ---------------- System Design ----------------

s("event-driven-architecture",
  "Producers, brokers, consumers, event schemas, ordering, replay and eventual consistency.",
  "Events decouple teams and make debugging harder. Adopt it for organisational reasons, not for fashion.",
  [("Martin Fowler, event-driven", "https://martinfowler.com/articles/201701-event-driven.html")],
  "An event is a fact that already happened. Commands ask, events report. Mixing them is where systems rot.",
  "One feature rebuilt as events, with a consumer that can replay the last day without duplicating.")
s("high-availability",
  "Redundancy, health checks, failover, multi-zone deployment, and the difference between HA and backup.",
  "Availability is a budget you spend. Three nines is cheap, five nines is a different company.",
  [("AWS, availability and resilience", "https://docs.aws.amazon.com/whitepapers/latest/availability-and-beyond-improving-resilience/welcome.html")],
  "No single point of failure means every component has a spare and a way to notice it died.",
  "An app that survives killing one instance, with the failover you watched happen.")
s("scalability",
  "Vertical versus horizontal, stateless services, shared state, database scaling and the bottlenecks in between.",
  "Scalability is about the first bottleneck, not the last. Find it with a load test before you re-architect.",
  [("AWS, scaling", "https://docs.aws.amazon.com/whitepapers/latest/aws-overview/scaling.html")],
  "Stateless services scale by adding copies. Everything else is a queue, a cache or a partition.",
  "A load test on your app, the first thing that broke, and the fix.")
s("caching",
  "Cache-aside, write-through, TTLs, invalidation, warm caches and what to do when the cache is cold.",
  "A cache is a copy with a lifetime. The design question is how stale the user can tolerate, not what to cache.",
  [("AWS, caching best practices", "https://aws.amazon.com/caching/best-practices/")],
  "Every cache trades freshness for speed. Write the staleness window down.",
  "A cached read with a measured hit rate and a TTL you can defend.")
s("load-balancing",
  "Round robin, least connections, health checks, sticky sessions, and layer 4 versus layer 7.",
  "A load balancer is where sessions go to die. Keep services stateless and the algorithm stops mattering.",
  [("NGINX, load balancing", "https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/")],
  "Balancing is only as good as the health check. A wrong check sends traffic to dead machines.",
  "Two instances behind a balancer, one killed, and a health check that removed it.")
s("distributed-systems",
  "Partitions, consensus, clocks, retries, idempotency, and the failure modes that only appear across a network.",
  "The network is not reliable and the clock is not shared. Every design decision follows from those two facts.",
  [("Designing Data-Intensive Applications", "https://dataintensive.net/")],
  "Partial failure is the whole discipline. A timeout tells you nothing about what the other side did.",
  "A two-service flow with retries and idempotency keys, plus a written failure table.")
s("fault-tolerance",
  "Timeouts, retries with backoff, circuit breakers, bulkheads, graceful degradation and fallbacks.",
  "Retries without backoff are how a small failure becomes an outage. Add jitter and a cap.",
  [("Microsoft, circuit breaker", "https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker")],
  "Assume every dependency fails. The design question is what the user sees while it does.",
  "A service that degrades instead of dying when its dependency is down, demonstrated.")

# ---------------- Testing & Quality ----------------

s("unit-testing",
  "Test structure, assertions, fixtures, mocking boundaries and what makes a test worth keeping.",
  "Test behaviour that costs money or trust. A hundred tests of your own getters is a hobby, not a suite.",
  [("Martin Fowler, unit test", "https://martinfowler.com/bliki/UnitTest.html")],
  "A test is a specification that runs. If you cannot state the expectation, you cannot test it.",
  "A suite over the three functions in your app where a bug would hurt a user.",
  edge="A prompt can generate tests; it cannot tell which behaviour deserves one and which assertion is testing the mock instead of the code.")
s("junit",
  "Annotations, assertions, lifecycle, parameterised tests, and running it in a build.",
  "Java shops live on JUnit. Being the person who writes the test first changes how the team reviews your code.",
  [("JUnit docs", "https://junit.org/junit5/docs/current/user-guide/")],
  "The test runner is infrastructure. Fast tests get run; slow ones get skipped.",
  "A JUnit suite on a Spring service with one parameterised case and a failing test you fixed.",
  edge="A prompt can write a JUnit method; it cannot design a test boundary that survives a refactor of the class under test.")
s("mockito",
  "Mocks, stubs, spies, verification and the difference between testing behaviour and testing calls.",
  "Mockito makes it easy to test nothing. Over-mocking is why suites pass while production breaks.",
  [("Mockito docs", "https://site.mockito.org/")],
  "A mock is a claim about a collaborator. Every claim you make is a place the test can drift from reality.",
  "A test that mocks one boundary, plus a written note on what it would miss.",
  edge="A prompt can stub a method; it cannot judge which collaborator is safe to fake and which one must be real for the test to mean anything.")
s("jest",
  "Matchers, async tests, mocking modules, snapshots, coverage and configuration.",
  "Jest is the default in the JavaScript world. Learn async testing properly; most flaky suites are timing bugs.",
  [("Jest docs", "https://jestjs.io/docs/getting-started")],
  "Snapshots catch change, not correctness. They are a diff, not an assertion.",
  "A Jest suite over a React component and one API handler, with a deliberate failure caught.",
  edge="A prompt can write a snapshot; it cannot decide which assertions would have caught the bug that actually shipped last week.")
s("jasmine",
  "Specs, suites, spies, async specs and the BDD style it popularised.",
  "Jasmine is legacy Angular and older projects. Know it well enough to keep an old suite honest.",
  [("Jasmine docs", "https://jasmine.github.io/")],
  "The framework matters less than the boundary. Moving a suite between runners should not change its meaning.",
  "Port one Jasmine spec file to a modern runner and explain what changed.",
  edge="A prompt can rewrite a spec; it cannot tell which of the old assertions were protecting real behaviour and which were noise.")
s("tdd",
  "Red, green, refactor, the smallest failing test, and designing from the outside in.",
  "TDD is a design technique disguised as a testing one. It forces you to define the interface before the implementation.",
  [("Kent Beck, TDD by example", "https://www.oreilly.com/library/view/test-driven-development/0321146530/")],
  "Writing the test first is a commitment to a public shape. That commitment is the design work.",
  "One feature built strictly test-first, with the commit history showing red, green, refactor.",
  edge="A prompt can produce code and tests in either order; it cannot hold the discipline of a failing test that names the next small step.")
s("bdd",
  "Given-when-then, feature files, step definitions and the conversation with the business it is meant to force.",
  "BDD fails when it becomes a test format nobody reads. It works when the scenarios are written with the person who owns the rule.",
  [("Cucumber, BDD", "https://cucumber.io/docs/bdd/")],
  "The value is the shared language, not the runner. If the business never reads the scenarios, the format is overhead.",
  "Three scenarios written with a real stakeholder and wired to executable steps.",
  edge="A prompt can write Given-When-Then; it cannot sit with a stakeholder and find the boundary case they forgot to mention.")

# ---------------- the rest of the sheet ----------------

s("rds",
  "A managed relational database on AWS: engines, instance classes, storage, backups, replicas and parameter groups.",
  "RDS is the default database in Indian startups. The exam is not creating one, it is backups, network access and a restore you have actually tried.",
  [("Amazon RDS docs", "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Welcome.html")],
  "Managed means someone else runs the machine. You still own the schema, the indexes and the cost.",
  "A database with automated backups, a private security group and one restore rehearsed.",
  edge="A prompt can create an instance; it cannot decide whether this workload needs a read replica, and prove it with a query plan.")
s("clevertap",
  "Events, user profiles, segments, campaigns across push, email and in-app, and the analytics behind them.",
  "CleverTap is the Indian default for retention marketing. The work is defining events a marketer can segment on.",
  [("CleverTap docs", "https://developer.clevertap.com/docs/")],
  "Retention tooling is only as good as the event schema. Bad event names make every future campaign impossible.",
  "A product with five well-named events and one segment you could target tomorrow.",
  edge="A prompt can fire an event; it cannot sit with a growth team and design the event schema that will still make sense after six campaigns.")
s("amplitude",
  "Event tracking, funnels, retention charts, cohorts and the product questions each answers.",
  "Amplitude answers 'where do people leave', not 'how many people came'. Ask the question before you chart.",
  [("Amplitude docs", "https://amplitude.com/docs")],
  "A funnel is a hypothesis about behaviour. The drop-off is only meaningful if the steps match what users actually do.",
  "A funnel over your own product with one drop-off identified and one change made.",
  edge="A prompt can build a chart; it cannot look at a retention curve and tell which cohort's behaviour actually explains the shape.")
s("mixpanel",
  "Events, properties, cohorts, funnels, flows and the query model behind them.",
  "Same family as Amplitude with a different query model. Choosing between them is a budget and team decision.",
  [("Mixpanel docs", "https://docs.mixpanel.com/")],
  "Event properties are the analysis surface. If a property is not captured, that question is unanswerable forever.",
  "A board with one funnel and one flow report, and a property you added because a question needed it.",
  edge="A prompt can add tracking; it cannot predict which property a product manager will need in three months and put it in now.")
s("monolith",
  "One deployable, one database, modules inside, and the discipline that keeps it from becoming a mess.",
  "The monolith is not the beginner option, it is the default for a reason: one deploy, one debug, one transaction.",
  [("Martin Fowler, monolith", "https://martinfowler.com/bliki/MonolithFirst.html")],
  "A monolith's boundary is a module boundary. If the modules are honest, splitting later is mechanical.",
  "A modular monolith with enforced module boundaries and a written note on what would split first.",
  edge="A prompt can generate a codebase; it cannot keep a growing team from turning modules into spaghetti, which is the actual skill.")
s("cqrs",
  "Separate write and read models, commands versus queries, projections and eventual consistency.",
  "CQRS is a scaling answer, not an architecture you adopt for elegance. Most systems need it on one screen, not everywhere.",
  [("Martin Fowler, CQRS", "https://martinfowler.com/bliki/CQRS.html")],
  "Two models mean the read side is eventually right. The product decision is how long the user tolerates that.",
  "One feature with a separate read model and a measured lag between write and read.",
  edge="A prompt can add a projection; it cannot decide which screens can tolerate being seconds stale and which absolutely cannot.")
s("pub-sub",
  "Publish once, deliver to many subscribers, with topics, subscriptions and fan-out.",
  "Pub/sub is the cheapest decoupling there is, and the easiest way to lose track of who depends on what.",
  [("Google Cloud Pub/Sub overview", "https://cloud.google.com/pubsub/docs/overview")],
  "The publisher does not know the subscribers. That is freedom for the publisher and invisibility for the operator.",
  "One event with two independent consumers and a documented list of who listens.",
  edge="A prompt can publish a message; it cannot map which teams silently depend on that event before you change its shape.")
s("clean-architecture",
  "Layers, dependency direction, entities, use cases and keeping frameworks at the edge.",
  "The point is that business rules do not import a framework. That is what makes them testable and replaceable.",
  [("Uncle Bob, clean architecture", "https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html")],
  "Dependencies point inward. When they do not, your domain logic is trapped inside a library you will replace.",
  "One use case extracted so it runs with no database and no web framework in a test.",
  edge="A prompt can create the folders; it cannot decide which rules are the business's and which are the framework's, which is where every such project succeeds or dies.")
s("hexagonal-architecture",
  "Ports and adapters: the domain in the middle, everything else plugged in at the edge.",
  "Same instinct as clean architecture with a sharper metaphor: your code owns the interface, the world adapts to it.",
  [("Alistair Cockburn, hexagonal", "https://alistair.cockburn.us/hexagonal-architecture/")],
  "A port is a promise the domain makes to the outside. Adapters are the only place that knows about HTTP or SQL.",
  "A domain service with two adapters, one real database and one in-memory, swapped in a test.",
  edge="A prompt can sketch ports; it cannot tell which of a real system's messy integrations deserves a port and which is fine to hard-code.")
s("websockets",
  "Persistent connections, the handshake, frames, reconnection, heartbeats and scaling across servers.",
  "A socket is a state you now have to keep. Reconnection and backpressure are the work, not the connect.",
  [("MDN, WebSockets", "https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API")],
  "Long-lived connections break the request-response model, which means your load balancer and your state assumptions must change.",
  "A live feature with reconnection and a second server instance, and the moment it broke.",
  edge="A prompt can open a socket; it cannot debug why a mobile user on a train keeps losing messages when the tab sleeps.")
s("event-streaming",
  "Ordered, replayable event logs, retention, consumer offsets and stream processing.",
  "A stream is a log you can replay. Replay is the superpower and the thing that surprises people in production.",
  [("Kafka, introduction", "https://kafka.apache.org/intro")],
  "Retention defines your recovery window. Decide it before the incident, not during.",
  "A stream with retention set deliberately and one consumer rebuilt from a replay.",
  edge="A prompt can wire a consumer; it cannot reason about ordering and replay across partitions to tell you what will double-count.")
s("automation-workflows",
  "Triggers, branches, retries, approvals and human steps inside an automated flow.",
  "Automation gets valuable when it handles the boring 90 percent and escalates the rest to a person, not when it pretends to do everything.",
  [("n8n docs", "https://docs.n8n.io/")],
  "A workflow is a pipeline with a person in the middle. The handoff is the design.",
  "A workflow with a human approval step and a failure path that emails someone.",
  edge="A prompt can build the happy path; it cannot decide which decisions must stay with a human for legal or trust reasons.")
s("agentic-rag-solutions",
  "Retrieval where the model plans searches, checks sources and iterates before answering.",
  "Useful for questions that need several documents. Expensive and slower, so prove the gain.",
  [("Anthropic, building effective agents", "https://www.anthropic.com/research/building-effective-agents")],
  "Every extra hop is latency and money. Bound the loop and log each step.",
  "A multi-document question answered with a visible trail of searches.",
  edge="A prompt can chain two calls; it cannot tell when the extra retrieval is making the answer worse rather than better.")
s("llm-applications",
  "The shape of a real LLM product: prompt, retrieval, tools, guardrails, evaluation and cost control.",
  "A demo is one call; a product is retries, evals, budgets and a fallback when the provider is slow.",
  [("Anthropic, building effective agents", "https://www.anthropic.com/research/building-effective-agents")],
  "Every LLM feature is a probability distribution in production. The eval set is your regression test.",
  "One feature with an eval set, a cost per 1,000 requests and a fallback path.",
  edge="A prompt can write the prompt; it cannot build the eval set that tells you the prompt got worse after an innocent edit.")
