# -*- coding: utf-8 -*-
from base import s, MDN

# ---------------- API Development ----------------

s("rest-apis",
  "Resources, verbs, status codes, headers, pagination, idempotency and caching headers.",
  "Status codes and pagination are what separate an API from a script that returns JSON. Learn to say 422 with a useful body.",
  [("MDN, HTTP", "https://developer.mozilla.org/en-US/docs/Web/HTTP")],
  "An API is a contract with clients you do not control. Changing a field name is a migration.",
  "A documented REST API for a real dataset, with pagination and error shapes a client can rely on.")
s("microservices",
  "Service boundaries, contracts, independent deploys, synchronous calls versus events, and the cost of a network hop.",
  "Most Indian product teams run a modular monolith. Splitting early is the expensive mistake, not the mature move.",
  [("Martin Fowler, Microservices", "https://martinfowler.com/articles/microservices.html")],
  "A service boundary is a team boundary. If one team owns both sides, the network call buys latency and nothing else.",
  "Extract one feature of your app into its own deployable and write down what got slower.")
s("raml",
  "YAML-based API modelling: resources, methods, types, traits and reusable patterns, and generating docs from it.",
  "RAML is MuleSoft's world. If you are applying to an enterprise integration team, knowing it is a filter you pass.",
  [("RAML spec", "https://github.com/raml-org/raml-spec/blob/master/versions/raml-10/raml-10.md/")],
  "A spec-first API is a contract written before the code. It fails when nobody regenerates the docs.",
  "Write a RAML spec for your own API and generate documentation from it.")
s("api-design",
  "Naming resources, choosing verbs, shaping responses, versioning, errors, and designing for the client's next screen.",
  "Design the error envelope and the list response once. Every client that follows will thank you.",
  [("Google, API design guide", "https://cloud.google.com/apis/design")],
  "Good API design is predicting the second client. If the shape only fits today's screen, it is a query, not an API.",
  "A written API design for a product feature: endpoints, payloads, errors, and what happens on failure.")
s("api-versioning",
  "URL versus header versioning, additive changes, deprecation policy, and running two versions at once.",
  "Additive changes are free, breaking changes are expensive. Knowing which is which is the whole skill.",
  [("Stripe, API versioning", "https://docs.stripe.com/api/versioning")],
  "Versioning is a promise with an expiry date. Write the date down before clients depend on it.",
  "Ship v2 of one endpoint alongside v1 and write the deprecation note a client would need.")
s("graphql",
  "Schemas and types, queries and mutations, resolvers, fragments, and the N+1 problem.",
  "GraphQL moves complexity to the server. If your clients are one mobile app, REST is usually less work.",
  [("GraphQL learn", "https://graphql.org/learn/"), ("Apollo, N+1 problem", "https://www.apollographql.com/blog/optimizing-graphql-resolvers-for-n-1-queries")],
  "A graph query is a promise that the server can answer any shape. That promise is where the performance work lives.",
  "A GraphQL API over your database with one resolver that would N+1 and a dataloader that fixes it.")
s("grpc",
  "Protocol buffers, service definitions, unary and streaming calls, and generating clients.",
  "gRPC is for service-to-service calls where latency and types matter. Browsers still prefer REST or Connect.",
  [("gRPC docs", "https://grpc.io/docs/"), ("Protocol buffers", "https://protobuf.dev/")],
  "Binary contracts make service calls fast and versioning strict. The schema file becomes the API.",
  "Two services talking over gRPC with a generated client, and a note on what broke versus REST.")
s("openapi-swagger",
  "Writing an OpenAPI document, generating docs, generating clients, and keeping the spec honest.",
  "A spec that is out of date is worse than none. Generate it from the code, or generate the code from it, never both by hand.",
  [("OpenAPI spec", "https://spec.openapis.org/oas/latest.html"), ("Swagger editor", "https://editor.swagger.io/")],
  "The spec is the single source of truth for the contract. Everything else should be generated.",
  "Publish an OpenAPI document for your API and a client generated from it.")

# ---------------- NoSQL Databases ----------------

s("mongodb",
  "Documents, collections, queries, aggregation pipeline, indexes and the schema decisions you make by accident.",
  "MongoDB is fast to start and expensive to fix. Decide the document boundaries before the second feature.",
  [("MongoDB docs", "https://www.mongodb.com/docs/manual/")],
  "Embedding versus referencing is the whole schema design. It is a question about how the data is read.",
  "An app on MongoDB with an aggregation that answers a real question, and a written note on what you would normalise.")
s("dynamodb",
  "Tables, partition and sort keys, indexes, capacity modes, and single-table design.",
  "DynamoDB punishes access patterns you did not plan. Write the queries first, then the table.",
  [("DynamoDB docs", "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html")],
  "The partition key is the scale decision. Everything hot lands on one partition if you choose badly.",
  "A table designed for three access patterns, with a GSI and a load test that shows it holding.")
s("cassandra",
  "Wide rows, partition keys, clustering columns, tunable consistency, and the write path.",
  "Cassandra is for writes at scale and known queries. If you need ad-hoc queries, it is the wrong tool.",
  [("Cassandra docs", "https://cassandra.apache.org/doc/latest/")],
  "Denormalise per query. Cassandra trades storage and duplication for predictable write speed.",
  "A table modelled for one heavy query, loaded with sample data, with a note on the read cost.")
s("marklogic",
  "A document database with XML and JSON, indexes, and enterprise search built in.",
  "MarkLogic shows up in publishing and government work in India. It is a niche that pays for itself if you are in it.",
  [("MarkLogic docs", "https://docs.marklogic.com/")],
  "Documents plus a search index means the query is the schema. Design the index, not just the documents.",
  "Load a document set, build a search with facets, and show the index configuration.")
s("sanity-cms",
  "Schemas in code, the studio, GROQ queries, and content that a non-developer can edit.",
  "A headless CMS is a content contract. Model the fields a marketer needs, not the ones your components want.",
  [("Sanity docs", "https://www.sanity.io/docs")],
  "Content and presentation split means the schema is the API for the editor. Treat it as a product decision.",
  "A live site where the client edits the copy themselves, with a schema you can explain in five minutes.")
s("redis",
  "Strings, hashes, lists, sets, sorted sets, expiry, and the patterns built on them: cache, queue, rate limit.",
  "Redis is a data structure server, not just a cache. Sorted sets alone solve leaderboards, queues and rate limits.",
  [("Redis docs", "https://redis.io/docs/latest/")],
  "In-memory means fast and forgetful. Decide what loss is acceptable before you put anything important in it.",
  "A cached page that loads in under 200ms on the second request, with the timing shown.")
s("drizzle-orm",
  "A TypeScript-first SQL ORM: schema in code, typed queries, migrations, and the SQL it generates.",
  "Drizzle stays close to SQL, which is the point. If you cannot read the query it generates, use the raw driver.",
  [("Drizzle docs", "https://orm.drizzle.team/docs/overview")],
  "Typed query builders are a compromise between safety and control. Know when to drop to raw SQL.",
  "A typed schema with two migrations and one raw SQL query kept beside the ORM code.")

# ---------------- Networking & Infrastructure ----------------

s("linux",
  "Files, permissions, processes, systemd, package management, ssh, and the handful of commands you use daily.",
  "Every server you will ever debug is Linux. Learn the process and network commands before you learn a distro's quirks.",
  [("Linux journey", "https://linuxjourney.com/"), ("Ubuntu server guide", "https://documentation.ubuntu.com/server/")],
  "Everything is a file and every service is a process. That model answers most questions.",
  "A server you set up from scratch with ssh keys, a firewall and one service running under systemd.")
s("tcp-ip",
  "Packets, ports, handshakes, DNS, TLS and what actually happens when a request leaves the machine.",
  "Most 'the API is slow' tickets are DNS, TLS or a connection pool. Knowing the layers saves days.",
  [("Cloudflare, what is TCP/IP", "https://www.cloudflare.com/learning/ddos/glossary/tcp-ip/")],
  "Each layer has its own failure and its own tool. tcpdump sees what the browser cannot tell you.",
  "Trace one request end to end with dig, curl and tcpdump, and write down the timings.")
s("routing",
  "IP routing, subnets, gateways, NAT, and how a packet finds a machine inside a VPC.",
  "If you cannot explain why a private subnet cannot reach the internet, you will lose a day to it.",
  [("Cloudflare, what is routing", "https://www.cloudflare.com/learning/network-layer/what-is-routing/")],
  "Routing is a table of destinations and next hops. Misconfiguration looks exactly like a firewall.",
  "A network diagram of your own setup with the route tables annotated.")
s("edge-ipcs",
  "Inter-process communication at the edge: sockets, shared memory, message queues and the trade-offs between them.",
  "A narrow topic that shows up in embedded, telecom and trading systems. Learn it if that is the job you want.",
  [("Linux IPC overview", "https://tldp.org/LDP/tlk/ipc/ipc.html")],
  "Processes that cannot share memory must copy messages. That copy is the cost model.",
  "Two local processes talking over a socket and over a queue, with a latency comparison.")
s("on-prem-servers",
  "Racking, power, RAID, backups, monitoring and the realities of hardware you can touch.",
  "Indian enterprises still run on-prem for compliance and cost. Understanding it makes you credible in those rooms.",
  [("Ubuntu, server docs", "https://documentation.ubuntu.com/server/")],
  "On-prem means you are the availability zone. Every redundancy decision is a purchase order.",
  "A written plan for a two-machine on-prem deployment with backups and a failover drill.")

# ---------------- Forecasting & Predictive Models ----------------

s("xgboost",
  "Gradient boosting: trees, learning rate, depth, regularisation, early stopping and feature importance.",
  "On tabular data XGBoost still beats most neural networks. Learn to tune three parameters, not thirty.",
  [("XGBoost docs", "https://xgboost.readthedocs.io/")],
  "Boosting fits the residual. That is why the learning rate and the number of rounds trade off.",
  "A model on a real tabular dataset with a held-out score and the three features that mattered.")
s("prophet",
  "Trend, seasonality, holidays, changepoints and uncertainty intervals.",
  "Prophet is for business time series with holidays and missing days. It is not a general forecasting win.",
  [("Prophet docs", "https://facebook.github.io/prophet/")],
  "Decomposition assumes the future resembles the past pattern. Say when that assumption breaks.",
  "A forecast of something real (footfall, sales, attendance) with the uncertainty band shown.")
s("sarimax",
  "AR, MA, differencing, seasonality and exogenous variables in one classical model.",
  "Classical time series gives you a baseline every fancy model must beat. Build it first.",
  [("statsmodels, SARIMAX", "https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.sarimax.SARIMAX.html")],
  "Stationarity is the assumption that makes the maths work. Differencing is how you buy it.",
  "A seasonal forecast compared against a naive baseline, with the error reported honestly.")
s("random-forest",
  "Bagged trees, feature sampling, out-of-bag error and feature importance.",
  "A random forest is the model to try first on tabular data. It is hard to break and easy to explain.",
  [("scikit-learn, forests", "https://scikit-learn.org/stable/modules/ensemble.html#forest")],
  "Averaging many weak, uncorrelated trees beats one strong one. Correlation is the enemy.",
  "A classifier on a real dataset with a confusion matrix and a written explanation of the errors.")

# ---------------- BPM & Workflow Tools ----------------

s("pega-bpm",
  "Case types, stages, flows, data pages, decision rules and the deployment model.",
  "Pega is enterprise India: banks, insurers, BPO. It pays well and locks you into one platform, so go in with eyes open.",
  [("Pega docs", "https://docs.pega.com/")],
  "A case management platform is a workflow engine plus a UI. The architecture is the case lifecycle.",
  "One case type with three stages and a decision rule, built in a trial environment.",
  edge="A prompt can write a rule; it cannot map how a loan application actually moves through six departments and where it really gets stuck.")
s("business-process-management",
  "Process modelling, roles, handoffs, SLAs, escalation and the measurement of a process.",
  "BPM is how large Indian organisations think about work. If you can model a process, you can talk to the people who pay for software.",
  [("BPMN quick guide", "https://www.bpmnquickguide.com/")],
  "A process is a state machine with humans in it. The humans are the unreliable part, so the design must handle waiting.",
  "A BPMN diagram of a real process, with the steps that wait for a person marked.",
  edge="A prompt can draw a flowchart; it cannot interview the clerk who actually does the work and find the two steps the official process leaves out.")
s("workflow-automation",
  "Triggers, actions, conditions, approvals and the tools that connect them (n8n, Zapier, Power Automate).",
  "Automation is where a student can create visible value in a real job in a week. Start with the process someone complains about.",
  [("n8n docs", "https://docs.n8n.io/")],
  "An automation is a distributed system with no error handling until you add it. Every step can fail silently.",
  "A live automation that saves someone an hour a week, with a failure alert.",
  edge="A prompt can write a trigger; it cannot notice that the process changes every month-end and build the version that survives it.")

# ---------------- Search Technologies ----------------

s("elasticsearch",
  "Indexes, mappings, analyzers, queries, aggregations, and relevance scoring.",
  "Search is a product feature, not a database query. Relevance tuning is where the wins are, and it needs real queries.",
  [("Elasticsearch guide", "https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html")],
  "An inverted index is a dictionary of terms to documents. Mappings decide what can be found at all.",
  "A search over your own content with synonym handling and a relevance test set.",
  edge="A prompt can write a query; it cannot look at ten real searches that returned nothing and work out that the analyzer is stripping the wrong characters.")
s("opensearch",
  "The AWS fork of Elasticsearch: indexes, queries, dashboards and the operational differences.",
  "Same skills, different licence and cloud. Choosing between them is a cost and compliance decision, not a technical one.",
  [("OpenSearch docs", "https://docs.opensearch.org/")],
  "Search clusters are stateful and expensive. Sharding is a decision you cannot easily undo.",
  "A small index on OpenSearch with a query and a dashboard, and a written cost comparison.",
  edge="A prompt can port a query; it cannot tell which version differences will break the client in production.")

# ---------------- SEO & Analytics ----------------

s("seo",
  "Crawling, indexing, titles and meta, internal links, schema, page speed, and search intent.",
  "SEO is mostly making a page the best answer to one question. Technical fixes remove blockers; the content is the ranking.",
  [("Google Search Central", "https://developers.google.com/search/docs"), ("web.dev, learn performance", "https://web.dev/learn/performance")],
  "Search is a crawler plus a ranking system. You optimise for a reader and remove obstacles for the machine.",
  "A page that ranks for one long-tail query it did not rank for before, with the change you made.",
  edge="A prompt can write meta tags; it cannot read a Search Console report and work out that the page losing rankings answers a different question than the one people search.")
s("google-analytics",
  "Events, conversions, audiences, attribution and the GA4 data model.",
  "Most analytics setups answer nothing because nobody defined the event that matters. Define three events before you install anything.",
  [("GA4 docs", "https://support.google.com/analytics/answer/9304153")],
  "Attribution is a guess about cause. Every model is wrong in a different direction, so pick one and stay consistent.",
  "A GA4 property with three meaningful events and one report you actually check weekly.",
  edge="A prompt can install a tag; it cannot decide which three events describe whether a business is working, and defend that choice to the owner.")
s("google-tag-manager",
  "Tags, triggers, variables, data layer, preview mode and consent.",
  "GTM is where marketing changes tracking without developers, which is exactly why it needs rules.",
  [("Tag Manager docs", "https://support.google.com/tagmanager")],
  "A tag manager is a runtime injection system. Every tag is code you did not review running on your page.",
  "A container with a data layer, two tags and a consent setting you can explain.",
  edge="A prompt can add a tag; it cannot trace why the same purchase fires twice across a pixel, a tag and an app.")
s("google-ads",
  "Campaign structure, keywords and match types, bidding, landing pages, conversion tracking and wasted spend.",
  "Ads are a measurement problem with a budget. The fastest win is usually stopping spend on queries that never convert.",
  [("Google Ads help", "https://support.google.com/google-ads")],
  "Auction economics: quality and bid together decide position and price. Cheap clicks on the wrong query are the most expensive thing you can buy.",
  "A campaign with a negative keyword list built from a real search terms report.",
  edge="A prompt can write ad copy; it cannot look at a search terms report and see which spend is quietly buying nothing.")
