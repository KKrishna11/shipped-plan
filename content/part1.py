# -*- coding: utf-8 -*-
from base import s, MDN

# ---------------- Programming Languages ----------------

s("javascript",
  "Values and types, scope and closures, this, array methods, the event loop, promises and async/await.",
  "Closures and the event loop are what interviewers use to tell people who write JavaScript from people who paste it.",
  [("MDN, JavaScript guide", MDN), ("javascript.info", "https://javascript.info/")],
  "The event loop is a queue with a stack in front of it. Once you can explain why a timeout runs after a promise, async stops being magic.",
  "A browser tool that fetches a live API and renders it, with a real loading and error state.")
s("python",
  "Syntax, lists and dicts, comprehensions, functions, modules, virtualenv, and the standard library you will actually use.",
  "Python rewards reading other people's code. Learn to skim a library's source when the docs are thin, it is the fastest debugging skill you can build.",
  [("Python tutorial", "https://docs.python.org/3/tutorial/"), ("Real Python", "https://realpython.com/")],
  "Dynamic typing moves the type check to runtime, so tests and clear data shapes carry the weight that the compiler carries elsewhere.",
  "A script that does one annoying job for you end to end: renames and files a folder of PDFs, or pulls marks from a college portal.")
s("java",
  "Classes and interfaces, collections, generics, exceptions, streams, Maven or Gradle, and the JVM's memory model at a high level.",
  "Java jobs in India are mostly Spring Boot in a bank or a services company. Learn the language properly and the framework takes a weekend.",
  [("Java tutorials", "https://dev.java/learn/"), ("Baeldung", "https://www.baeldung.com/")],
  "The JVM is a runtime contract: write once, run anywhere is really compile once, tune the runtime per machine.",
  "A Spring Boot REST service with a database, packaged as a jar and run with one command.")
s("php",
  "Syntax, arrays as maps, functions, includes and autoloading, PDO for database access, and a modern framework's routing.",
  "Most Indian SMB work still runs on PHP. Learn it with PDO and prepared statements and you will never ship an injection bug.",
  [("PHP manual", "https://www.php.net/manual/en/"), ("Laravel docs", "https://laravel.com/docs")],
  "PHP is request-scoped: every request starts from nothing. That constraint is why shared hosting made it the default web language.",
  "A small CRUD app with login and a database, deployed on cheap shared hosting.")
s("pl-sql",
  "Blocks, cursors, procedures, functions, packages, triggers and exception handling inside Oracle.",
  "Enterprise work is full of PL/SQL that nobody wants to touch. Being the person who can read it is a real advantage in banking and ERP jobs.",
  [("Oracle, PL/SQL language reference", "https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/")],
  "Business logic in the database is fast and hard to version. Know why teams did it before you argue against it.",
  "A package that takes a monthly sales table and produces a report with a procedure, tested with sample data.")
s("google-apps-script",
  "JavaScript against Google's services: Sheets, Docs, Gmail, Drive, triggers, and simple web apps published from a sheet.",
  "This is the fastest way to automate a real office in India: attendance, fee reminders, report emails. It runs where the data already is.",
  [("Apps Script overview", "https://developers.google.com/apps-script/overview"), ("Apps Script reference", "https://developers.google.com/apps-script/reference")],
  "A trigger turns a script into a service. Quotas are the design constraint, not the code.",
  "A sheet that emails a formatted report to a list on a daily trigger, with a failure email when it breaks.")
s("go",
  "Types and structs, interfaces, goroutines and channels, error handling, modules and the standard HTTP server.",
  "Go is small on purpose. The whole language fits in a week and then the work is learning to use goroutines without leaking them.",
  [("A Tour of Go", "https://go.dev/tour/"), ("Effective Go", "https://go.dev/doc/effective_go")],
  "Concurrency in Go is cheap to start and expensive to get wrong. Channels are a design decision, not a syntax feature.",
  "A small HTTP service with two endpoints and a background worker, built as one static binary.")
s("groovy",
  "Dynamic syntax on the JVM, closures, string interpolation, and the places it shows up: Gradle build scripts and Jenkins pipelines.",
  "You rarely get hired for Groovy, you get hired for Jenkins and Gradle. Learn enough to read and fix a pipeline.",
  [("Groovy documentation", "https://groovy-lang.org/documentation.html")],
  "Groovy is the scripting layer over the JVM. Its value is glue, not architecture.",
  "Rewrite a Maven build as a Gradle build and explain what got faster.")
s("elixir",
  "Pattern matching, immutability, processes, supervision trees, and Phoenix for web work.",
  "Elixir is rare in India and that is the point: the few companies using it pay for people who can. Learn it if you want real-time systems.",
  [("Elixir getting started", "https://hexdocs.pm/elixir/introduction.html"), ("Phoenix guides", "https://hexdocs.pm/phoenix/overview.html")],
  "Processes that cannot share memory change how you design failure: supervision replaces defensive try/catch.",
  "A Phoenix app with a live channel that broadcasts to every open tab.")
s("c-sharp",
  "Types, classes, LINQ, async/await, generics, and the .NET project structure.",
  "C# in India means enterprise, Azure and Unity. The language is pleasant; the ecosystem is where the jobs are.",
  [("C# guide", "https://learn.microsoft.com/en-us/dotnet/csharp/")],
  "The CLR is a managed runtime: garbage collection and async state machines are why C# services scale with fewer machines.",
  "A .NET Web API with a database, deployed and called from a small front end.")
s("dot-net",
  "The platform, not the language: ASP.NET Core, dependency injection, middleware, EF Core, configuration and hosting.",
  "Services companies hire .NET developers by the hundred. A deployed ASP.NET Core API plus EF Core is the shortest path to those interviews.",
  [("ASP.NET Core docs", "https://learn.microsoft.com/en-us/aspnet/core/")],
  "Middleware order is the request's whole life story. Most .NET bugs people blame on the framework are pipeline order.",
  "A REST API with authentication, EF Core migrations and a Dockerfile.")
s("typescript",
  "Types, interfaces, unions, narrowing, generics, and typing props, API responses and config objects.",
  "You are learning to describe data, not a language. Type the boundaries and skip the clever types.",
  [("TypeScript handbook", "https://www.typescriptlang.org/docs/handbook/intro.html"), ("Total TypeScript, beginners", "https://www.totaltypescript.com/tutorials/beginners-typescript")],
  "Types are a contract between parts of a system that never run together. That is why they catch what tests miss.",
  "Convert a JavaScript project to strict TypeScript and remove every any without breaking it.")

# ---------------- Monitoring & Observability ----------------

s("prometheus",
  "Metrics types, labels, scraping, PromQL, alerting rules and retention.",
  "Labels are the schema of your metrics. High cardinality is what makes Prometheus fall over.",
  [("Prometheus docs", "https://prometheus.io/docs/introduction/overview/")],
  "Pull-based metrics mean the target exposes its own truth. Instrument once, scrape many.",
  "An app exposing a metric, scraped by Prometheus, with one alert rule that fired on purpose.")
s("grafana",
  "Data sources, panels, variables, dashboards as code and alerting.",
  "A dashboard nobody opens is decoration. Build the one screen you would want at 3am.",
  [("Grafana docs", "https://grafana.com/docs/")],
  "Dashboards are questions, arranged. If a panel does not change a decision, delete it.",
  "A three-panel dashboard over real metrics, with a variable that switches environment.")
s("datadog",
  "Agents, metrics, traces, logs, monitors and dashboards in a hosted tool.",
  "Datadog is expensive and excellent. Learn what you would pay for before you turn on every integration.",
  [("Datadog docs", "https://docs.datadoghq.com/")],
  "Traces answer where the time went. Metrics answer whether it is happening now. You need both.",
  "One service instrumented with traces and a monitor that alerted you.")
s("kibana",
  "Discover, visualise, dashboards and query syntax over Elasticsearch data.",
  "Kibana is the window on logs you already ship. Learn the query syntax and you halve your debugging time.",
  [("Kibana docs", "https://www.elastic.co/guide/en/kibana/current/index.html")],
  "Logs are a search problem. Structure them at write time or you will grep forever.",
  "Structured logs shipped to Elasticsearch and one saved search you use to debug.")
s("splunk",
  "Indexes, forwarders, SPL queries, dashboards and alerts.",
  "Splunk is enterprise log search, priced by volume. Knowing SPL is a hiring filter in banks and telecom.",
  [("Splunk docs", "https://docs.splunk.com/Documentation")],
  "Search over indexed events is fast and expensive. Filter at ingest, not at query time.",
  "A query that answers a real incident question, saved as a dashboard panel.")
s("new-relic",
  "APM, transactions, traces, errors, alerts and the entity model.",
  "APM tools earn their money on the slow transaction you could not reproduce. Learn to read a trace.",
  [("New Relic docs", "https://docs.newrelic.com/")],
  "A trace is a request's biography. The slow span is almost never the one you suspected.",
  "A traced request where you found and fixed the slow span.")
s("signalfx",
  "Splunk Observability: metrics, detectors, dashboards and the OpenTelemetry path in.",
  "SignalFX is now part of Splunk Observability. If a company uses it, they care about real-time infrastructure metrics.",
  [("Splunk Observability docs", "https://docs.splunk.com/observability")],
  "Metrics, traces and logs answer different questions. Pick the signal that would have caught last month's incident.",
  "A detector on a real metric with a threshold you can defend.")
s("honeycomb",
  "Event-based tracing, high-cardinality queries, SLOs and sampling.",
  "Honeycomb's idea is that you should be able to ask questions you did not plan for. High cardinality is the feature.",
  [("Honeycomb docs", "https://docs.honeycomb.io/")],
  "Wide events beat pre-aggregated metrics when the bug is unusual. Sample intelligently and keep the outliers.",
  "A traced request you debugged by querying an attribute you had not planned for.")

# ---------------- Data Engineering ----------------

s("data-pipelines",
  "Sources, ingestion, transformation, scheduling, idempotency, backfills and data quality checks.",
  "A pipeline that cannot be re-run safely is a liability. Idempotency is the first design rule.",
  [("Data engineering wiki", "https://dataengineering.wiki/")],
  "Every pipeline is a DAG with a failure at each node. Retries and checkpoints are the design.",
  "A pipeline that pulls from an API, transforms and loads, and can be re-run without duplicating rows.")
s("dataiku",
  "Visual pipelines, datasets, recipes, and the code escape hatch when the visual flow runs out.",
  "Dataiku shows up in enterprises where analysts build too. Learn it if the job is in a bank or an FMCG.",
  [("Dataiku docs", "https://doc.dataiku.com/")],
  "Visual tooling centralises governance and hides cost. Know where the compute actually runs.",
  "One dataset cleaned through recipes, with the same job written in code for comparison.")
s("etl",
  "Extract, transform, load versus ELT, incremental loads, watermarks and schema drift.",
  "ELT won because warehouses got cheap. Load raw, transform in SQL, keep the history.",
  [("dbt, what is ELT", "https://www.getdbt.com/analytics-engineering/transformation")],
  "The transform step is where business logic lives. Version it like code.",
  "An incremental load with a watermark and a test that catches a duplicated day.")
s("data-processing",
  "Batch versus streaming, partitioning, shuffles, and the cost of moving data between systems.",
  "Most 'real-time' requirements are five-minute batches. Ask what decision changes within the minute.",
  [("Spark, quick start", "https://spark.apache.org/docs/latest/quick-start.html")],
  "Processing cost is dominated by data movement. Partition to avoid shuffles.",
  "The same job as a batch and as a stream, with a note on when each is right.")
s("apache-airflow",
  "DAGs, operators, scheduling, backfills, retries and the metadata database.",
  "Airflow schedules, it does not process. Keep the heavy lifting in jobs it triggers.",
  [("Airflow docs", "https://airflow.apache.org/docs/")],
  "A DAG is a contract about order and time. Backfills are where that contract gets tested.",
  "A DAG with three dependent tasks, a retry policy and one backfill you ran.")

# ---------------- Enterprise Platforms ----------------

s("dynamics-365",
  "Entities, forms, views, workflows, plugins and the Power Platform around it.",
  "Dynamics shows up in Indian sales and service teams. Knowing the data model is what makes you useful in those projects.",
  [("Dynamics 365 docs", "https://learn.microsoft.com/en-us/dynamics365/")],
  "A CRM is a database with opinions about process. The opinions are the product.",
  "One entity model with a form and a workflow, built in a trial tenant.",
  edge="A prompt can configure a field; it cannot work out which of a sales team's twelve pipeline stages is the one actually blocking deals.")
s("oss-bss",
  "Operations and business support systems in telecom: provisioning, billing, mediation, and the integration between them.",
  "OSS/BSS is telecom's back office. It is unglamorous, huge, and one of the few places where system design is taught by fire.",
  [("TM Forum, OSS/BSS", "https://www.tmforum.org/")],
  "Billing must be exactly right and provisioning must be eventually right. Two consistency models in one system.",
  "A written design for a simple usage-to-invoice flow with the failure points named.",
  edge="A prompt can describe a billing system; it cannot reason about what happens to a customer's invoice when provisioning succeeded and the billing event was lost.")
s("bpm-concepts",
  "The vocabulary: process, case, task, SLA, escalation, straight-through processing.",
  "This is the language of enterprise buyers. Learning it lets you sit in a room with them and not be the junior.",
  [("BPMN quick guide", "https://www.bpmnquickguide.com/")],
  "Straight-through processing is the goal and exceptions are the work. Design for the exception.",
  "A one-page process map with the exception path drawn, not just the happy path.",
  edge="A prompt can define the terms; it cannot hear a client say 'it depends on the case' and turn that into a rule the system can execute.")

# ---------------- Project Management ----------------

s("agile-methodologies",
  "Sprints, backlogs, estimation, standups, retros and the difference between doing agile and being agile.",
  "Agile is a set of habits for handling uncertainty. The ceremonies are the cheap part; the honesty in the retro is the expensive part.",
  [("Agile Manifesto", "https://agilemanifesto.org/")],
  "Short loops reduce the cost of being wrong. That is the whole idea, and every practice should be judged against it.",
  "Run one real two-week cycle on your own project: plan, ship, retro, and change one thing.",
  edge="A prompt can write a user story; it cannot feel a team's sprint going wrong on Wednesday and ask the question that surfaces it.")
s("sdlc",
  "Requirements, design, build, test, deploy, maintain, and the models (waterfall, iterative, DevOps).",
  "The lifecycle is the map of where bugs are born. Most production incidents are requirements that were never checked.",
  [("SDLC overview", "https://en.wikipedia.org/wiki/Systems_development_life_cycle")],
  "Every phase is a handoff, and handoffs lose information. Fewer handoffs is usually the cheapest improvement.",
  "A one-page lifecycle for your project with the handoffs and the artefacts at each one.",
  edge="A prompt can list the phases; it cannot see which handoff in a real team is where the requirements quietly get lost.")
s("jira",
  "Projects, issue types, workflows, sprints, boards, filters and JQL.",
  "Jira is where work is visible, and where it goes to hide. Learn JQL and you stop asking people for status.",
  [("Jira docs", "https://support.atlassian.com/jira-software-cloud/")],
  "A tracker is a model of work. If the workflow has twelve states, the model is lying about how work moves.",
  "A board with a workflow you can defend in one sentence, and one JQL filter you use daily.",
  edge="A prompt can configure a board; it cannot notice that a team's real work does not fit the columns and fix the model instead of the people.")
s("confluence",
  "Spaces, pages, templates, macros and keeping documentation that people actually read.",
  "Documentation rots fastest where it is easiest to write. Write the page someone will need at 2am, not the one that looks complete.",
  [("Confluence docs", "https://support.atlassian.com/confluence-cloud/")],
  "Documentation is a product with users. If nobody opens it, the problem is the doc, not the reader.",
  "One runbook for your own project that a stranger could follow during an outage.",
  edge="A prompt can generate a page; it cannot decide what a tired person needs to read first when something is broken.")
