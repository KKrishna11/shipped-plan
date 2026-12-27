# -*- coding: utf-8 -*-
"""The full inventory from Krishna's Skill Set sheet, category by category,
with the five parts written per skill. One entry per distinct skill; a skill
that sits in two categories is listed in both CATS but written once."""

CATS = [
 ("Programming Languages", ["JavaScript","Python","Java","PHP","PL/SQL","Google Apps Script","Go","Groovy","Elixir","C#",".NET","Typescript"]),
 ("Backend Frameworks & Runtime", ["Node.js","Express.js","FastAPI","NestJS","Next.js API Routes"]),
 ("Frontend Technologies", ["React.js","Next.js","Bootstrap","Tailwind CSS","Sass (SCSS)","ExtJS","Chart.js","Squarespace","Wix"]),
 ("Python Libraries", ["Pandas","Matplotlib","Tkinter","Turtle","Eel","OpenCV"]),
 ("API Development", ["REST APIs","Microservices","RAML","API Design","API Versioning","GraphQL","gRPC","OpenAPI/Swagger"]),
 ("Authentication & Security", ["JWT","OAuth","SSO","Session Management","RBAC","Refresh Tokens"]),
 ("SQL Databases", ["MySQL","PL/SQL","Amazon RDS","PostgreSQL"]),
 ("NoSQL Databases", ["MongoDB","DynamoDB","Cassandra","MarkLogic","Sanity CMS","Redis","Drizzle ORM"]),
 ("ORM & Database Tools", ["Prisma","MongoDB ODM","Query Optimization"]),
 ("Streaming & Messaging", ["Kafka","AWS Kinesis","Google Pub/Sub","SNS","SQS","RabbitMQ"]),
 ("Cloud Platforms", ["AWS","EC2","S3","Lambda","DynamoDB","RDS","SNS","SQS","Google Cloud Platform (GCP)","Azure","API Gateway","CloudFront","CloudWatch","IAM","VPC"]),
 ("DevOps", ["CI/CD","GitHub Actions","Jenkins","Docker","Kubernetes","Ansible","Terraform"]),
 ("Monitoring & Observability", ["Prometheus","Grafana","Datadog","Kibana","Splunk","New Relic","SignalFX","Honeycomb"]),
 ("System Design", ["Microservices","Event-Driven Architecture","High Availability","Scalability","Caching","Load Balancing","Distributed Systems","Fault Tolerance"]),
 ("Networking & Infrastructure", ["Linux","TCP/IP","Routing","Load Balancing","Edge IPCs","On-Prem Servers"]),
 ("AI & Machine Learning", ["LangChain","LangGraph","RAG Systems","AI Agents","Agentic AI","Vector Databases","FAISS","OpenCV","YOLO","RAG","Agentic RAG","MCP","Gemini API","Anthropic API","Pinecone"]),
 ("Forecasting & Predictive Models", ["XGBoost","Prophet","SARIMAX","Random Forest"]),
 ("Data Engineering", ["Data Pipelines","Dataiku","ETL","Data Processing","Apache Airflow"]),
 ("Enterprise Platforms", ["Dynamics 365","OSS/BSS","BPM Concepts"]),
 ("Testing & Quality", ["Unit Testing","JUnit","Mockito","Jest","Jasmine","TDD","BDD"]),
 ("BPM & Workflow Tools", ["Pega BPM","Business Process Management","Workflow Automation"]),
 ("Search Technologies", ["Elasticsearch","OpenSearch"]),
 ("Project Management", ["Agile Methodologies","SDLC","Jira","Confluence"]),
 ("E-Commerce Development", ["Shopify","WordPress","WooCommerce","App Development","Plugin Development","Headless Commerce","Custom Checkout Flows","Order Processing","Fulfillment Systems","Discount Engine System","AOV Optimization"]),
 ("SEO & Analytics", ["SEO","Google Analytics","Google Tag Manager","Google Ads"]),
 ("Product Analytics & Marketing", ["CleverTap","Amplitude","Mixpanel"]),
 ("Architecture Patterns", ["Monolith","Microservices","Event-Driven Architecture","CQRS","Pub/Sub","High Availability","Caching","Scalability","Clean Architecture","Hexagonal Architecture"]),
 ("Real-Time Systems", ["Kafka","AWS Kinesis","Google Pub/Sub","WebSockets","Event Streaming"]),
 ("AI Automation", ["Automation Workflows","AI Agents","Agentic RAG Solutions","LLM Applications"]),
 ("LLM Engineering", ["Transformer architecture","Tokens, embeddings and context windows","Prompt engineering","Function calling and structured outputs","Fine-tuning: LoRA and QLoRA","Multimodal LLMs","Model selection and inference optimization"]),
 ("Machine Learning & Deep Learning", ["Supervised and unsupervised learning","Regression, classification and clustering","Neural networks and backpropagation","PyTorch","Transformers and attention mechanism","Agent frameworks"]),
 ("Agentic AI & Google Cloud", ["Vertex AI","Cloud Run","BigQuery"]),
]

MDN = "https://developer.mozilla.org/en-US/docs/Web/JavaScript"
S = {}

def s(slug, learn, matters="", reads=(), sd="", build="", edge=""):
    S[slug] = {"learn": learn, "matters": matters, "reads": list(reads), "sd": sd, "build": build, "edge": edge}
