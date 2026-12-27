# -*- coding: utf-8 -*-
from base import s, MDN

# ---------------- Frontend Technologies ----------------

s("reactjs",
  "Components, props, state, lists and keys, forms, effects, and writing your own hook.",
  "State is the whole game. One source of truth, everything else derived, and most state-library advice becomes unnecessary.",
  [("react.dev, Learn", "https://react.dev/learn")],
  "A UI is a function of state. When that is true in your code, the bugs get smaller.",
  "A task board you actually use: add, edit, complete, filter, and it survives a refresh.")
s("nextjs",
  "The App Router, server and client components, layouts, data fetching, server actions and metadata.",
  "The value is the server/client boundary. Learn what runs where and the framework stops feeling magic.",
  [("Next.js docs", "https://nextjs.org/docs"), ("Next.js learn", "https://nextjs.org/learn")],
  "Rendering is a location decision: server, edge or client. Every performance argument is that decision made badly.",
  "A second product with server-rendered pages, real routes and metadata that previews properly when shared.")
s("bootstrap",
  "The grid, spacing utilities, components, and theming through Sass variables.",
  "Bootstrap gets a working interface in an afternoon, which is why agencies still use it. The cost is looking like every other Bootstrap site.",
  [("Bootstrap docs", "https://getbootstrap.com/docs/5.3/getting-started/introduction/")],
  "A grid system is a shared vocabulary. Its value is consistency across a team, not beauty.",
  "Rebuild one page you like in Bootstrap, then restyle it until it stops looking like Bootstrap.")
s("tailwind-css",
  "Utility classes, responsive prefixes, states, the config file, and building a small set of components on top.",
  "Tailwind forces the design decisions once. The win is consistency, not typing speed.",
  [("Tailwind docs", "https://tailwindcss.com/docs/styling-with-utility-classes")],
  "Design tokens are a cache for decisions. Utilities make that cache visible in the markup.",
  "A responsive page with a four-step spacing scale and two fonts, no component library.")
s("sass-scss",
  "Variables, nesting, mixins, functions, partials and the module system.",
  "Nesting is the trap: three levels deep and you have written CSS nobody can override. Keep selectors flat.",
  [("Sass docs", "https://sass-lang.com/documentation/")],
  "CSS preprocessors exist because CSS had no variables or functions. Modern CSS has both, so use Sass for structure, not for math.",
  "A small design system compiled from partials, with one mixin used in three places.")
s("extjs",
  "Sencha's component framework: class system, layouts, stores, grids and the build tool.",
  "Legacy enterprise front ends run on ExtJS and pay well because nobody new learns it. Know what it is before you take that job.",
  [("Sencha Ext JS docs", "https://docs.sencha.com/extjs/")],
  "ExtJS is a heavyweight framework from before components were cheap. Bundle size and upgrade cost are the real design questions.",
  "A grid with server-side paging and a form, if you can get a trial licence.")
s("chartjs",
  "Line, bar, doughnut and scatter charts, datasets, scales, tooltips and updating data in place.",
  "Charts are an argument, not decoration. Pick the chart that answers the question and drop the gridlines.",
  [("Chart.js docs", "https://www.chartjs.org/docs/latest/")],
  "Every chart is a data shape plus a scale. Get the shape right and the chart draws itself.",
  "A dashboard page that charts real data you collected, with one chart that changes on a filter.")
s("squarespace",
  "Templates, sections, blocks, commerce settings, domains, and what you can and cannot change without code.",
  "Clients pay for a site that looks good in a week. Learn the limits early so you quote honestly.",
  [("Squarespace help", "https://support.squarespace.com/hc/en-us")],
  "A hosted builder trades control for time. Say which one the client is buying before you start.",
  "A one-page site for a real business, live on a domain, with working forms and analytics.")
s("wix",
  "The editor, templates, Wix apps, Velo for code, stores and SEO settings.",
  "Same trade as Squarespace with a bigger app store and worse performance. Know which clients should not be on it.",
  [("Wix help", "https://support.wix.com/en")],
  "Builder sites are fast to ship and slow to load. Measure before promising Core Web Vitals.",
  "A live Wix site for a small business with a booking or catalogue, and a Lighthouse score you can explain.")

# ---------------- ORM & Database Tools ----------------

s("prisma",
  "Schema file, models and relations, migrations, the client API, and seeding.",
  "Prisma makes the first week fast and the tenth month interesting. Learn the SQL it emits before you debug performance.",
  [("Prisma docs", "https://www.prisma.io/docs")],
  "A schema file is a contract between your code and your database. Migrations are how that contract changes.",
  "A Postgres-backed app with Prisma migrations, a relation, and one query you optimised by reading the generated SQL.")
s("mongodb-odm",
  "Mongoose-style modelling: schemas, validation, middleware, population and indexes.",
  "An ODM pretends a document store is relational. That is convenient until the joins get expensive.",
  [("Mongoose docs", "https://mongoosejs.com/docs/guide.html")],
  "Validation in the ODM is the last line, not the first. The API boundary should already have rejected bad input.",
  "A Mongoose schema with validation and one population that you replaced with a manual lookup for speed.")
s("query-optimization",
  "Reading query plans, index types, selectivity, covering indexes, and finding the query that is actually slow.",
  "Measure before you tune. Most slow pages are one missing index, not an architecture problem.",
  [("Use the index, Luke", "https://use-the-index-luke.com/"), ("PostgreSQL, using EXPLAIN", "https://www.postgresql.org/docs/current/using-explain.html")],
  "The planner is an optimiser with statistics. Give it accurate statistics and it usually makes the right call.",
  "A slow query made fast, with the before and after plans and the index that did it.")

# ---------------- DevOps ----------------

s("ci-cd",
  "Pipelines, build versus deploy, environments, secrets, artefacts, and a rollback you have practised.",
  "A pipeline that only builds is half a pipeline. The value is the deploy and the rollback.",
  [("GitHub Actions quickstart", "https://docs.github.com/en/actions/get-started/quickstart")],
  "Deployment is a repeatable process, not a person. If it needs you, it is not done.",
  "A pipeline that tests, builds and deploys on every push to main, with one rehearsed rollback.")
s("github-actions",
  "Workflows, jobs, steps, runners, caching, matrix builds, secrets and reusable workflows.",
  "Actions is the default CI for Indian startups because the code is already there. Learn caching first, it is the speed win.",
  [("GitHub Actions docs", "https://docs.github.com/en/actions")],
  "A workflow is a YAML program with a bill attached to minutes. Cache dependencies and matrix only what matters.",
  "A workflow with two jobs, a cache, and a deploy step that only runs on main.")
s("jenkins",
  "Jobs, pipelines as code, agents, credentials and plugins.",
  "Jenkins runs in every Indian enterprise that has been around a decade. It is unglamorous and everywhere.",
  [("Jenkins docs", "https://www.jenkins.io/doc/")],
  "A Jenkins controller with agents is a small distributed system. Keep the controller clean and the agents disposable.",
  "A Jenkinsfile pipeline that builds, tests and deploys, with credentials out of the repo.")
s("docker",
  "Images, layers, containers, volumes, networks, compose and multi-stage builds.",
  "A Dockerfile is a reproducibility argument. If a clean machine runs your project in one command, you did it right.",
  [("Docker get started", "https://docs.docker.com/get-started/")],
  "Containers make dependencies explicit. The image is the deployment contract.",
  "Your whole stack in one compose file, running from a clean clone.")
s("kubernetes",
  "Pods, deployments, services, ingress, config maps, secrets, and the mental model of a desired state.",
  "Kubernetes is an operations tool. Learn it when you have more than a handful of services, not before.",
  [("Kubernetes docs", "https://kubernetes.io/docs/home/")],
  "You describe the desired state and a controller works to reach it. Every debugging session is a gap between the two.",
  "A deployment with a service, a config map and a probe, running on a local cluster.")
s("ansible",
  "Inventories, playbooks, modules, roles, idempotency and inventory secrets.",
  "Ansible is for machines you own and cannot replace. Idempotency is the entire point.",
  [("Ansible docs", "https://docs.ansible.com/")],
  "Configuration management is a promise that running it twice changes nothing the second time.",
  "A playbook that provisions a server from scratch and is safe to run twice.")
s("terraform",
  "Providers, resources, state, variables, modules, plan and apply.",
  "Terraform's state file is the real asset. Treat it like a database and lock it.",
  [("Terraform docs", "https://developer.hashicorp.com/terraform/docs")],
  "Infrastructure as code is a diff you review before it happens. That review is the safety.",
  "Provision a small stack with Terraform, destroy it, and rebuild it from the same code.")

# ---------------- AI & Machine Learning ----------------

s("langchain",
  "Chains, prompt templates, tools, memory, retrievers and the abstractions it puts over model calls.",
  "LangChain is convenient glue and a moving target. Learn the raw API first so you can debug what the framework hides.",
  [("LangChain docs", "https://python.langchain.com/docs/introduction/")],
  "A chain is a pipeline with a model in the middle. The abstraction only pays off when the pipeline changes often.",
  "A small chain with one tool call and a retriever, built twice: with the framework and without.")
s("langgraph",
  "Graphs of nodes and edges, state, cycles, human-in-the-loop interrupts and persistence.",
  "Use a graph when the flow needs loops and checkpoints. A single prompt with a loop is not an agent.",
  [("LangGraph docs", "https://langchain-ai.github.io/langgraph/")],
  "State machines beat prompt spaghetti. Draw the graph before you write it.",
  "A three-node graph with a retry loop and a checkpoint that resumes after a restart.")
s("rag-systems",
  "Ingestion, chunking, embeddings, retrieval, reranking, and answering with citations.",
  "Chunking decides quality more than the model does. Bad chunks give confident wrong answers.",
  [("Anthropic, contextual retrieval", "https://www.anthropic.com/news/contextual-retrieval")],
  "Retrieval is search with a quality ceiling. Reranking buys back the last twenty percent.",
  "Ask questions over a real document set and answer with links to the exact passage.")
s("ai-agents",
  "Tool schemas, planning loops, stopping conditions, guardrails and human approval.",
  "Most agent demos are a while loop with a prompt. Understand the loop before you add a framework.",
  [("Anthropic, building effective agents", "https://www.anthropic.com/research/building-effective-agents")],
  "An agent is a controller with side effects. The design question is what it may do without a human.",
  "An agent that finishes one real task with a human approval step and a replayable trace.")
s("agentic-ai",
  "Systems where the model plans, calls tools and checks its own work over multiple steps.",
  "Agentic systems fail in new ways: loops, tool misuse, silent drift. Log every step or you cannot debug them.",
  [("Anthropic, agents", "https://www.anthropic.com/research/building-effective-agents")],
  "Autonomy is a dial, not a switch. Give it the smallest authority that still solves the problem.",
  "A multi-step agent with a step budget, a log and one guardrail that stopped it.")
s("vector-databases",
  "Embeddings, similarity metrics, indexes (HNSW, IVF), metadata filters and hybrid search.",
  "Vector search is approximate by design. Recall is a setting, and it costs latency.",
  [("Pinecone, vector database", "https://www.pinecone.io/learn/vector-database/")],
  "Nearest neighbour at scale means giving up exactness. Say what recall you can live with.",
  "Two indexes over the same data with measured recall and latency, and a written pick.")
s("faiss",
  "Index types, training, adding vectors, searching with metadata, and running it on CPU or GPU.",
  "FAISS is the library under many vector databases. Knowing it means you can run retrieval without a vendor.",
  [("FAISS docs", "https://faiss.ai/")],
  "An index is trained on a distribution. Add enough new data and it stops fitting.",
  "A local index of your own documents with a recall and latency number.")
s("yolo",
  "Object detection: anchors, boxes, confidence, non-max suppression, training on your own labelled set.",
  "YOLO is the practical detection model. Most of the work is labelling and evaluation, not the network.",
  [("Ultralytics YOLO docs", "https://docs.ultralytics.com/")],
  "Detection quality is a data problem. A hundred well-labelled images beat a clever architecture.",
  "A detector trained on your own small dataset with precision and recall you measured.")
s("rag",
  "The pattern behind retrieval-augmented generation: fetch, ground, answer, cite.",
  "RAG is how you make a model answer about private data without training anything. Citations are the trust.",
  [("Anthropic, contextual retrieval", "https://www.anthropic.com/news/contextual-retrieval")],
  "Grounding beats fine-tuning for facts that change. The index is the product.",
  "A question-answering tool over a live document set that refuses when the answer is not there.")
s("agentic-rag",
  "Retrieval where the model decides what to search, reformulates, and checks its own answer.",
  "Agentic RAG fixes multi-hop questions and doubles the cost. Measure the gain before you ship it.",
  [("Anthropic, building effective agents", "https://www.anthropic.com/research/building-effective-agents")],
  "Letting the model choose the query turns retrieval into a control problem. Bound the number of hops.",
  "A two-hop question answered correctly, with the query trail shown.")
s("mcp",
  "The Model Context Protocol: servers, tools, resources, and connecting a model to your own systems.",
  "MCP standardises how tools are exposed to models. Learn it once and every client can use your integration.",
  [("Model Context Protocol", "https://modelcontextprotocol.io/")],
  "A protocol for capability, not for trust. Whatever you expose, the model can call.",
  "A small MCP server exposing one safe tool, connected to a client and used end to end.")
s("gemini-api",
  "Google's model API: messages, structured output, function calling, multimodal input and quotas.",
  "Every provider's API is the same shape with different quirks. Learn one well and the rest take an hour.",
  [("Gemini API docs", "https://ai.google.dev/gemini-api/docs")],
  "Model choice is a cost, latency and quality triangle. Measure your own task, not the benchmark.",
  "A feature on Gemini with a fallback provider and a cost per 1,000 calls.")
s("anthropic-api",
  "Messages, system prompts, tool use, streaming, caching and token accounting.",
  "Prompt caching is the biggest cost lever for long system prompts. Learn it before you optimise anything else.",
  [("Anthropic API docs", "https://docs.anthropic.com/en/api/overview")],
  "Context is a budget. Cache what repeats, and keep what changes at the end.",
  "A tool-using feature with prompt caching on and a measured cost reduction.")
s("pinecone",
  "Indexes, namespaces, metadata filters, upserts and hybrid search as a managed service.",
  "Managed vector search removes the ops and adds a bill. Know when a Postgres extension would do.",
  [("Pinecone docs", "https://docs.pinecone.io/")],
  "Namespaces are cheap isolation. Metadata filters decide whether one index can serve many products.",
  "A live retrieval endpoint on Pinecone with metadata filtering per user.")
