# -*- coding: utf-8 -*-
"""Deep page: Elasticsearch."""

PAGE = {
    'title': 'Elasticsearch',
    'standfirst': 'Elasticsearch is a search engine wrapped in an HTTP API: documents go in as JSON, an inverted index makes text findable in milliseconds, and aggregations turn the same data into counts and buckets. It is not a database, and most of the incidents people have with it come from treating it like one.',
    'what': {
     'plain': 'Elasticsearch stores JSON documents in indices, each index split into shards, each shard a Lucene index with its own inverted index and doc values. You write with PUT or POST, read with a query DSL over HTTP, and get back hits with scores plus aggregations computed in the same pass. Text is analysed on the way in, which means the words are split, lowercased and stemmed before they are indexed, and a search only matches if it goes through the same analysis. Near real time means a write is durable immediately but not searchable until the next refresh, one second by default. Everything else on this page follows from those three facts: analysis, segments, and shards.',
     'picture': 'A marketplace searches 2.4 million products. A search box sends a multi_match query, filters by category and price as a filter clause, and asks for a terms aggregation on brand and a date_histogram on listing age. p95 is 40ms, the index is 18GB across 6 shards with one replica, and the whole thing runs on three nodes with 8GB of heap each. Then a merchandiser changes the mapping of the color field from keyword to text to support partial matching, and the facet counts for colour come back empty, because a text field cannot be aggregated without fielddata, and fielddata on 2.4 million documents is how you find out what a circuit breaker is.',
     'aside': 'The useful mental model is a copy of your data, shaped for questions, not a place to keep it. The moment you cannot rebuild the index from somewhere else, you have a database with weaker guarantees than a database.',
    },
    'why': {
     'problem': "The database you already have can answer 'all orders for customer 42' with an index. It cannot answer 'orders that mention a refund and were shipped to Pune, ranked by how well they match' without a full scan and a scoring function you write yourself. Search is a different access pattern: fuzzy text, relevance order, facets, and counts over millions of rows in tens of milliseconds. Elasticsearch exists to answer that pattern, and to keep answering it while data keeps arriving.",
     'before': "Before Elasticsearch, teams put LIKE '%term%' queries on a relational table, which cannot use an index and gets slower with every row, or ran a nightly job that wrote a static search page, or installed Lucene and wrote the server around it. Each failed at a different point: LIKE failed at scale, the nightly job failed at freshness, and Lucene failed at operations, because you were now maintaining a distributed system. Elasticsearch took Lucene, wrapped it in shards, replicas, a REST API and a cluster that heals itself, which is why it became the default answer for search and for logs.",
     'aside': 'The interview version of this is one question: why not just use the database. The answer is the inverted index plus relevance plus aggregations in one round trip, and the honest cost is a second copy of the data that can be wrong and has to be rebuilt.',
    },
    'concepts': [
     {
      'name': 'Segments, refresh and the inverted index',
      'body': 'An inverted index maps each term to the documents that contain it, which is why a search for one word does not scan anything: it looks the word up and gets a list. A Lucene index is not one file but a set of immutable segments, and each segment has its own dictionary. A write goes to the translog on disk for durability and into an in-memory buffer; a refresh turns that buffer into a new segment that searches can see, which is why the default delay is about one second and why the index is called near real time rather than real time. Refreshes are cheap but not free: each one makes a small segment, and a background merge combines segments later, which costs IO. Every segment is a file handle and a piece of heap, so an index that is refreshed thousands of times a second with no merging headroom becomes a problem in file descriptors before it becomes a problem in disk. Searches have to visit every segment that could hold a match, so query latency is a function of segment count as well as document count.',
      'code': '''# write, then look for it before and after a refresh
PUT /products/_doc/1
{"name": "Trail running shoe", "brand": "Acme", "price": 4200}

GET /products/_search {"query": {"match": {"name": "trail"}}}
# "hits": {"total": {"value": 0}}   <- written, durable, not yet searchable

POST /products/_refresh
GET /products/_search {"query": {"match": {"name": "trail"}}}
# "hits": {"total": {"value": 1}}

# what the index is actually made of
GET /_cat/segments/products?v&h=index,shard,segment,docs.count,size
# products 0 _0 120431 88.1mb
# products 0 _3  14022  9.4mb      <- a new segment from the last refresh

GET /products/_stats/refresh,flush,merge
# "refresh": {"total": 18422, "total_time_in_millis": 92114}
# "merge":   {"total": 611,   "total_time_in_millis": 402118}''',
      'lang': 'bash',
     },
     {
      'name': 'Mapping: the schema you get whether you write it or not',
      'body': "A mapping declares each field's type, and Elasticsearch will invent one from the first document it sees if you do not. That guess is usually wrong in one specific way: every string becomes both text, which is analysed and searchable, and keyword, which is exact and aggregatable, and after that the type is fixed for the life of the index, because changing a field's type means reindexing everything. Text is for full text: it is split into terms, so a search for 'running' can match 'runs', and it cannot be sorted or aggregated without loading fielddata into heap. Keyword is for identity: an email, a status, a category id, a tag, and it is what you filter, sort and aggregate on. Numbers have their own trap, because a field that sees an integer first and a decimal later will reject the decimal. Dates need an explicit format if they are not ISO. Nested objects need an explicit nested type, because an object flattens its arrays and loses the pairing between them.",
      'code': '''PUT /products
{"mappings": {"properties": {
  "name":    {"type": "text", "analyzer": "english"},
  "brand":   {"type": "keyword"},
  "price":   {"type": "scaled_float", "scaling_factor": 100},
  "created": {"type": "date"},
  "attrs":   {"type": "nested", "properties": {
     "key": {"type": "keyword"}, "value": {"type": "keyword"}}}
}}}

# what the dynamic guess looks like when you do not declare anything
GET /products/_mapping
# "name": {"type": "text", "fields": {"keyword": {"type": "keyword", "ignore_above": 256}}}

# the error that ends an index, once and for all
PUT /products/_doc/2 {"price": 4199.5}
# "mapper_parsing_exception: failed to parse field [price] of type [long]"

# and the reason a filter on a text field finds nothing
GET /products/_analyze {"field": "name", "text": "Trail running shoes"}
# trail, run, shoe      <- the indexed terms, not the string you wrote''',
      'lang': 'bash',
     },
     {
      'name': 'Query and filter context: match, term, bool',
      'body': "Every clause in a query runs in one of two contexts. In query context the engine scores each document for relevance, which costs time and fills the cache with nothing reusable. In filter context the answer is yes or no, no score is computed, and the result is cached as a bitmap, which is why a filter that runs a thousand times a second costs almost nothing after the first time. The practical rule is to put anything that narrows, category, price range, status, date, tenant id, inside filter, and to keep only the part that decides ranking in must. The other rule is about matching: match analyses your input with the field's analyzer and finds documents whose terms overlap, while term compares the exact indexed value, so term on a text field only works if you pass the analysed term, which is why term queries on a name field appear to return nothing. A bool query combines must, should, filter and must_not, and minimum_should_match decides how many optional clauses are enough.",
      'code': '''GET /products/_search
{"query": {"bool": {
  "must":   [{"multi_match": {"query": "trail running", "fields": ["name^2", "description"]}}],
  "filter": [{"term":  {"brand": "Acme"}},
             {"range": {"price": {"gte": 1000, "lte": 5000}}},
             {"term":  {"in_stock": true}}],
  "must_not": [{"term": {"status": "archived"}}],
  "minimum_should_match": 1
}},
 "sort": [{"_score": "desc"}, {"created": "desc"}],
 "size": 20}

# the query that returns nothing, on a field full of the right value
GET /products/_search {"query": {"term": {"name": "Trail running shoe"}}}
# 0 hits: term does not analyse, and the index holds trail, run, shoe

# the same intent, correctly
GET /products/_search {"query": {"term": {"brand.keyword": "Acme"}}}

# proof of what is cached and what is scored
GET /products/_search {"query": {"bool": {"filter": [{"term": {"brand": "Acme"}}]}},
  "profile": true}''',
      'lang': 'bash',
     },
     {
      'name': 'Relevance: BM25 and the analyzer behind it',
      'body': "BM25 scores a document on three things: how often the term appears, how rare the term is across the index, and how long the field is compared with the average. Rare terms matter more, repetition helps but with diminishing returns, and a long description does not automatically outrank a short one. Two parameters tune it: k1 controls how quickly repetition stops helping, and b controls how much field length is penalised. The analyzer decides what the terms even are, so it decides relevance more than any boost does. The standard analyzer lowercases and splits on punctuation, which is why a search for 'node.js' fails when the indexed text produced 'node' and 'js', and why an email address is broken into pieces. Changing an analyzer on a live field requires a reindex, and it changes every score, which is why relevance work needs a test set of queries with expected results rather than an opinion.",
      'code': '''# what the analyzer did to the text
GET /products/_analyze {"analyzer": "standard", "text": "Node.js 20.11.1"}
# node, js, 20.11.1

# a custom analyzer that keeps the dot and the version together
PUT /products/_settings
{"analysis": {"tokenizer": "standard",
  "filter": ["lowercase", "asciifolding"],
  "analyzer": {"tech": {"tokenizer": "standard", "filter": ["lowercase"]}}}}

# boosting a field, and the shape of the explanation
GET /products/_search
{"query": {"multi_match": {"query": "trail shoe", "fields": ["name^3", "brand^2", "description"]}},
 "explain": true}
# "value": 6.4182, "description": "score(freq=1.0), computed as boost * idf * tf"
# "details": [{"value": 2.2, "description": "idf, computed as log(1 + (N - n + 0.5)/(n + 0.5))"}]

# the tuning knobs, rarely worth touching before the analyzer is right
PUT /products/_settings
{"index": {"similarity": {"default": {"type": "BM25", "k1": 1.2, "b": 0.75}}}}''',
      'lang': 'bash',
     },
     {
      'name': 'Shards, replicas and routing',
      'body': "An index is split into shards because a single Lucene index cannot use more than one machine. Each shard is a full Lucene index, each replica is a copy of a primary, and a search hits one copy of every shard and merges the results, which is why latency has a floor set by the slowest shard. A document's shard is chosen by hashing its id, so a get by id is routed to exactly one shard and is cheap, while a search touches all of them. The number of primary shards is fixed when the index is created, and the only ways to change it are reindex, split or shrink. That makes the initial choice the one decision you cannot take back: too few shards and one node does all the work, too many and every search pays for coordination across shards that hold almost nothing. The usual guidance is tens of gigabytes per shard and a shard count that is a multiple of your node count, and the failure mode of getting it wrong is a cluster with 4,000 shards, a cluster state that takes seconds to update, and searches that spend more time merging than matching.",
      'code': '''PUT /products
{"settings": {"number_of_shards": 6, "number_of_replicas": 1}}

# where each shard actually lives, and whether it is started
GET /_cat/shards/products?v&h=index,shard,prirep,state,node,unassigned.reason
# products 0 p STARTED  node-1
# products 0 r STARTED  node-2
# products 3 r UNASSIGNED        NODE_LEFT

# routing: the id decides the shard, and you can see which one
GET /products/_search_shards?routing=sku-8812
# "shards": [["node-1", "node-2"]]   <- one shard, both copies

# a custom routing key puts one customer's documents on one shard
PUT /orders/_doc/8812?routing=customer-42 {"total": 4200}
GET /orders/_search?routing=customer-42 {"query": {"match_all": {}}}

# the cluster state that grows with every shard
GET /_cluster/health?pretty
# "status": "yellow", "number_of_nodes": 3, "active_shards": 6112''',
      'lang': 'bash',
     },
     {
      'name': 'Aggregations: buckets, metrics and the top ten lie',
      'body': "An aggregation computes something over the matching documents in the same pass as the search: a terms aggregation builds a bucket per distinct value with a count, a date_histogram builds one per interval, a cardinality estimates distinct count, and metrics like avg, percentiles and stats attach numbers to each bucket. Three details decide whether the numbers are true. First, the field must be aggregatable, which means keyword, numeric, date or boolean, not text without fielddata. Second, terms aggregations are computed per shard and then merged, so with size 10 on a high cardinality field the result is an approximation and doc_count_error_upper_bound tells you how much to distrust it; raising shard_size reduces the error. Third, a terms aggregation returns the top N buckets by count, so 'the 10 largest' is not 'all of them', and paging through them needs a composite aggregation with after_key rather than a bigger size.",
      'code': '''GET /products/_search
{"size": 0,
 "query": {"bool": {"filter": [{"term": {"in_stock": true}}]}},
 "aggs": {
   "by_brand": {"terms": {"field": "brand", "size": 10, "shard_size": 100},
     "aggs": {"avg_price": {"avg": {"field": "price"}},
              "p95": {"percentiles": {"field": "price", "percents": [95]}}}},
   "per_day": {"date_histogram": {"field": "created", "calendar_interval": "day"}},
   "distinct_skus": {"cardinality": {"field": "sku", "precision_threshold": 40000}}}}

# the honesty field, present in every terms aggregation
# "doc_count_error_upper_bound": 41,
# "sum_other_doc_count": 18233

# paging the buckets that did not fit, without a bigger size
GET /products/_search
{"size": 0, "aggs": {"brands": {"composite": {"size": 100,
  "sources": [{"brand": {"terms": {"field": "brand"}}}, {"day": {"date_histogram": {"field": "created", "calendar_interval": "day"}}}]}}}}
# next page: pass "after": {"brand": "...", "day": 1766891000000}

# the error when the field is text and fielddata is off
GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "name"}}}}
# "illegal_argument_exception: Fielddata is disabled on text fields by default"''',
      'lang': 'bash',
     },
     {
      'name': 'Writes: translog, refresh, merges, and optimistic concurrency',
      'body': "A write is acknowledged when the primary has applied it to memory and appended it to the translog, which is fsynced every five seconds by default, so an acknowledged write survives a crash of the process and can be lost if the machine loses power between syncs. The document becomes searchable at the next refresh, one second later by default. An update is not an in-place edit: Elasticsearch reads the document, applies the change, writes a new document with a new version and marks the old one deleted, which is why a loop of single updates on a large document is expensive and why update_by_query or a scripted update exists. Concurrency is optimistic: every write carries _seq_no and _primary_term, and you can send if_seq_no and if_primary_term to get a 409 instead of overwriting someone else's change. Bulk requests are the only sane way to load data, batched by bytes rather than by document count.",
      'code': '''# a conditional update, so two writers cannot silently overwrite each other
PUT /products/_doc/1?if_seq_no=42&if_primary_term=3
{"name": "Trail running shoe", "stock": 4}
# 409 version_conflict_engine_exception when someone else wrote first

# the atomic counter that avoids read, modify, write
POST /products/_update/1
{"script": {"source": "ctx._source.stock -= params.n", "params": {"n": 1}}}

# bulk, one action line per document, batched by size
POST /_bulk
{"index": {"_index": "products", "_id": "1"}}
{"name": "Trail running shoe", "price": 4200}
{"update": {"_index": "products", "_id": "2"}}
{"doc": {"price": 3999}}

# the durability and freshness knobs, and their defaults
# index.translog.sync_interval: 5s
# index.translog.flush_threshold_size: 512mb
# index.refresh_interval: 1s

GET /products/_stats/translog
# "size_in_bytes": 84120611, "uncommitted_operations": 12041''',
      'lang': 'bash',
     },
     {
      'name': 'Operating it: heap, ILM, snapshots and rejections',
      'body': "The heap is for segments, caches and in-flight requests, not for the data itself, which lives in the filesystem cache. That is why the guidance is a heap no larger than half the RAM and no larger than about 31GB, where compressed object pointers stop working, and why swapping is worse than an outage: a swapped node answers in seconds and looks alive to the cluster. Search and write operations run in bounded thread pools, and when a pool's queue fills the node rejects the request with an EsRejectedExecutionException rather than queueing forever, which is backpressure and should be treated as a signal rather than retried blindly. ILM moves an index through hot, warm, cold and delete phases by age or size, which is the difference between a cluster that runs for years and one that fills a disk in a quarter. Snapshots go to a registered repository and are the only backup that matters, because a replica is not a backup and neither is a second node in the same rack.",
      'code': '''# heap, from the node's own view
GET /_nodes/stats/jvm?filter_path=nodes.*.jvm.mem
# "heap_used_percent": 71, "heap_max_in_bytes": 8589934592

# the rejection that means you are over capacity
# EsRejectedExecutionException[rejected execution of ... on EsThreadPoolExecutor
GET /_cat/thread_pool?v&h=node_name,name,active,queue,rejected
# node-1 search 24 118 0
# node-1 write  32 200 1442      <- the queue is full and requests are dropped

# ILM: roll over at 50GB or 30 days, then shrink, then delete
PUT _ilm/policy/logs
{"policy": {"phases": {
  "hot":  {"actions": {"rollover": {"max_size": "50gb", "max_age": "30d"}}},
  "warm": {"min_age": "7d",  "actions": {"forcemerge": {"max_num_segments": 1}, "shrink": {"number_of_shards": 1}}},
  "delete": {"min_age": "90d", "actions": {"delete": {}}}}}}

# the snapshot, and the only restore that counts
PUT _snapshot/backups {"type": "s3", "settings": {"bucket": "acme-es-backups"}}
PUT _snapshot/backups/snap-2026-12-28?wait_for_completion=true
# "shards": {"total": 12, "successful": 12, "failed": 0}''',
      'lang': 'bash',
     },
     {
      'name': 'Cluster health and shard allocation',
      'body': 'Cluster health is three states and one of them is a lie by omission. Green means every primary and replica shard is assigned. Yellow means every primary is assigned but at least one replica is not, so you have the data and no redundancy: a single node loss takes a shard offline, and a search that spans the missing shard fails or returns partial results. Red means at least one primary is unassigned, which means data is missing from queries. The usual cause of yellow is a node count lower than the replica count plus one, or an allocation rule that forbids placement: a shard filter, a zone, a disk watermark, a node that dropped out. `_cluster/allocation/explain` is the API that answers why, per shard, and it is the first call in any shard incident. The other thing to watch is the disk watermark: at 85 percent used Elasticsearch stops allocating new shards to a node, and at 90 it starts relocating them away, which turns a full disk into a cluster-wide shuffle.',
      'code': """# health, then the reason, then the fix
curl -s 'localhost:9200/_cluster/health?pretty'
# {"status":"yellow","number_of_nodes":2,"active_primaries":12,
#  "active_shards":12,"unassigned_shards":12}

# why is a shard unassigned? this answers per shard, with a decider
curl -s 'localhost:9200/_cluster/allocation/explain?pretty' -H 'content-type: application/json' -d '{
  "index": "orders",
  "shard": 0,
  "primary": false
}'
# "can_allocate": "no",
# "allocate_explanation": "cannot allocate because allocation is not permitted
#   to any of the nodes",
# "node_allocation_decisions": [{ "deciders": [{
#     "decider": "same_shard", "decision": "NO",
#     "explanation": "a copy of this shard is already allocated to this node" }]}]

# the two causes worth checking first
curl -s 'localhost:9200/_cat/allocation?v'          # disk per node, and the watermark
curl -s 'localhost:9200/_cat/shards?v' | grep UNASSIGNED

# one replica with two nodes is green; three replicas with two nodes can never be
curl -s -XPUT 'localhost:9200/orders/_settings' -H 'content-type: application/json' -d '{
  "index": { "number_of_replicas": 1 }
}'

# and the watermark that turns a full disk into a cluster-wide shuffle
curl -s -XPUT 'localhost:9200/_cluster/settings' -H 'content-type: application/json' -d '{
  "persistent": {
    "cluster.routing.allocation.disk.watermark.low":  "85%",
    "cluster.routing.allocation.disk.watermark.high": "90%",
    "cluster.routing.allocation.disk.watermark.flood_stage": "95%"
  }
}'""",
      'lang': 'bash',
     },
     {
      'name': 'Index templates and aliases: the two indirections that save you',
      'body': 'An index template applies settings, mappings and aliases to indices whose name matches a pattern, which is how you get a consistent mapping for every daily index instead of writing it once and forgetting it. A composable template layers: a component template holds the mapping, an index template references the components and the pattern, and the pattern decides which indices get it. Aliases are the second indirection and the more important one, because they let the name your application uses stay fixed while the index behind it changes. A write alias points at exactly one index, which is what a reindex or a rollover needs; a read alias can point at several, which is what makes a reindex with zero downtime possible: build the new index, move the alias, delete the old one. The trap is that a template change does not apply to existing indices, so an old index keeps the old mapping until it is rolled over or reindexed, and a query that works on new data fails on old data.',
      'code': r'''# a component template for the mapping, an index template that uses it,
# and aliases that keep the application's name fixed
curl -s -XPUT 'localhost:9200/_component_template/orders_mappings' \
  -H 'content-type: application/json' -d '{
  "template": {
    "mappings": {
      "properties": {
        "order_id":   { "type": "keyword" },
        "customer_id":{ "type": "keyword" },
        "total_cents":{ "type": "long" },
        "status":     { "type": "keyword" },
        "created_at": { "type": "date" }
      }
    }
  }
}'

curl -s -XPUT 'localhost:9200/_index_template/orders' \
  -H 'content-type: application/json' -d '{
  "index_patterns": ["orders-*"],
  "composed_of": ["orders_mappings"],
  "priority": 200,
  "template": {
    "settings": { "number_of_shards": 3, "number_of_replicas": 1 },
    "aliases": { "orders_write": {} }
  }
}'

# create the index through the write alias, then move the read alias when ready
curl -s -XPUT 'localhost:9200/orders-000001/_alias/orders_write'
curl -s -XPOST 'localhost:9200/_aliases' -H 'content-type: application/json' -d '{
  "actions": [
    { "add":    { "index": "orders-000002", "alias": "orders_read" } },
    { "remove": { "index": "orders-000001", "alias": "orders_read" } }
  ]
}'

# the trap: a template change does not touch existing indices
curl -s 'localhost:9200/orders-000001/_mapping?pretty'   # still the old mapping
# fix by rollover or reindex, not by hoping the template applied retroactively''',
      'lang': 'bash',
     },
     {
      'name': 'Security: roles, TLS and API keys',
      'body': "Elasticsearch's security model has three layers and each answers a different question. Authentication: who is calling, through native users, an LDAP or SAML realm, or a certificate. Transport TLS: is the traffic encrypted and are the nodes sure they are talking to each other, which is why the transport layer needs certificates and not just HTTPS on the HTTP layer. Authorisation: a role, which is a set of cluster privileges, index privileges and document-level or field-level rules, granted to a user. For applications the right credential is an API key, not a user password: it is scoped to the privileges it was created with, it can expire, and it can be revoked without changing anything a person uses. The two mistakes that matter: giving an application the superuser or `all` privilege because the role was fiddly to write, and leaving the HTTP layer on plaintext inside a network that is assumed private, which is where a compromised pod reads everything.",
      'code': r'''# 1. a role with the minimum an application needs
curl -s -XPOST 'localhost:9200/_security/role/orders_app' -u elastic:pw \
  -H 'content-type: application/json' -d '{
  "cluster": ["monitor"],
  "indices": [{
    "names": ["orders-*"],
    "privileges": ["read", "write", "view_index_metadata"],
    "field_security": { "grant": ["order_id", "customer_id", "total_cents", "status", "created_at"] }
  }]
}'

# 2. an API key scoped to that role, with an expiry, for the application
curl -s -XPOST 'localhost:9200/_security/api_key' -u elastic:pw \
  -H 'content-type: application/json' -d '{
  "name": "orders-service",
  "role_descriptors": {
    "orders_app": {
      "cluster": ["monitor"],
      "indices": [{ "names": ["orders-*"], "privileges": ["read", "write"] }]
    }
  },
  "expiration": "30d"
}'
# {"name":"orders-service","encoded":"base64 of id and api_key",
#  "expiration":1740000000000}

# 3. the application sends the encoded key, never a password
curl -s 'localhost:9200/orders-*/_search' \
  -H "Authorization: ApiKey $(printf '%s' 'BASE64_ENCODED' | tr -d '\n')" \
  -H 'content-type: application/json' -d '{"query": {"match_all": {}}, "size": 1}'

# 4. transport TLS between nodes, and HTTPS on the HTTP layer, are separate
# elasticsearch.yml
#   xpack.security.transport.ssl.enabled: true
#   xpack.security.transport.ssl.verification_mode: certificate
#   xpack.security.http.ssl.enabled: true
#
# the two mistakes: an application on the superuser role because writing the
# role was fiddly, and plaintext HTTP on a "private" network.''',
      'lang': 'bash',
     },
     {
      'name': 'Elasticsearch vs OpenSearch',
      'body': "OpenSearch is the Apache-2.0 fork AWS made after Elastic moved Elasticsearch to a non-open licence, and the practical question is which one your client libraries and your team's knowledge match. The API surface is still very close, because both descend from the same code: indices, mappings, queries, aggregations and the bulk API work the same, and most clients can talk to either with a different host. The divergence is in the parts that moved after the fork: OpenSearch has its own security and alerting plugins and its own dashboards, Elastic has newer aggregations, vectors, ES|QL and the newer Java client, and the version numbers no longer line up, so a feature you read about in one may not exist in the other. The migration risks are concrete: a plugin that exists only on one side, a client library that pins a major version, and a managed service that offers only one. Decide by where the data lives and who supports it, not by a benchmark, and keep the mapping and query layer portable by avoiding the proprietary extras.",
      'code': r'''# the same call against both, to show where they agree and where they diverge
#
# elasticsearch 8.x
curl -s 'https://es.example.com:9200/orders/_search' -u 'app:pw' \
  -H 'content-type: application/json' -d '{
  "size": 0,
  "aggs": { "by_status": { "terms": { "field": "status", "size": 10 } } }
}'
#
# opensearch 2.x
curl -s 'https://os.example.com:9200/orders/_search' -u 'app:pw' \
  -H 'content-type: application/json' -d '{
  "size": 0,
  "aggs": { "by_status": { "terms": { "field": "status", "size": 10 } } }
}'

# where the two diverge, in the order that bites:
#   auth        elastic: API keys and native roles as above
#               opensearch: its own security plugin, similar but not identical
#   clients     elastic: the 8.x Java client is a rewrite, not compatible with 7.x
#   features    ES|QL, newer vector search and some aggregations are Elastic only;
#               OpenSearch has its own k-NN, alerting and anomaly detection plugins
#   versions    7.10 is the last common ancestor, so the numbers no longer align
#
# the portability rule: keep mappings, queries and the bulk API plain, and the
# move is a reindex; use a vendor-only plugin and the move is a rewrite.''',
      'lang': 'bash',
     },
    ],
    'worked': [
     {
      'title': 'The filter that matched nothing',
      'problem': 'A new search page filters by brand and returns zero results for every brand, while a free text search on the same index finds the products. The field clearly has values: the document page in Kibana shows brand: Acme.',
      'steps': [
       {
        'text': 'Look at the mapping first, because the mapping decides what the indexed value actually is.',
        'code': '''GET /products/_mapping/field/brand
# "brand": {"type": "text", "fields": {"keyword": {"type": "keyword", "ignore_above": 256}}}
# text, analysed: "Acme" was indexed as "acme"''',
        'lang': 'bash',
       },
       {
        'text': 'Prove it with _analyze rather than by reasoning about it.',
        'code': '''GET /products/_analyze {"field": "brand", "text": "Acme"}
# "tokens": [{"token": "acme", "position": 0}]

GET /products/_search {"query": {"term": {"brand": "Acme"}}}   # 0 hits
GET /products/_search {"query": {"term": {"brand": "acme"}}}   # hits, by accident''',
        'lang': 'bash',
       },
       {
        'text': 'Fix the query to use the exact subfield, which is what a filter on identity should always use.',
        'code': '''GET /products/_search
{"query": {"bool": {"filter": [{"term": {"brand.keyword": "Acme"}}]}}}
# hits, case sensitive, and cacheable''',
        'lang': 'bash',
       },
       {
        'text': 'Make it impossible to repeat: declare brand as keyword in the template, and add the test that would have caught it.',
        'code': '''PUT /_index_template/products
{"index_patterns": ["products*"],
 "template": {"mappings": {"properties": {"brand": {"type": "keyword"}}}}}

# in CI, against a real index
def test_brand_filter_returns_results(es, seeded):
    hits = es.search(index="products", query={"term": {"brand.keyword": "Acme"}})
    assert hits["hits"]["total"]["value"] > 0''',
        'lang': 'python',
       },
      ],
      'final': 'A mapping read before a query was blamed, and an identity field that is now a keyword by template rather than by luck.',
     },
     {
      'title': 'The cluster that went red at 03:00',
      'problem': "A three node cluster goes red overnight. Searches on one index return partial results, writes fail with 'no shard available', and nobody deployed anything. The on-call engineer restarts the node that looks unhealthy and it comes back, then goes red again an hour later.",
      'steps': [
       {
        'text': 'Read the cluster before touching it. Red means a primary is unassigned, yellow means a replica is, and the difference decides the urgency.',
        'code': '''GET /_cluster/health?pretty
# "status": "red", "number_of_nodes": 3, "unassigned_shards": 4, "active_shards_percent": 98.1

GET /_cat/indices?v&health=red
# red open products 12 1 2401220 3.1gb 3.1gb''',
        'lang': 'bash',
       },
       {
        'text': 'Ask the cluster why it will not allocate, which is the one command that turns a red cluster into a sentence.',
        'code': '''GET /_cluster/allocation/explain?pretty
# "unassigned_info": {"reason": "NODE_LEFT", "at": "2026-12-28T02:58:11Z"},
# "node_allocation_decisions": [{"node_name": "node-3",
#   "deciders": [{"decider": "disk_threshold",
#     "explanation": "the node is above the high watermark cluster setting [85%]"}]}]''',
        'lang': 'bash',
       },
       {
        'text': 'Fix the cause, which is disk, and stop the same thing recurring tonight.',
        'code': '''GET /_cat/allocation?v
# node-3 12 92.1gb 108.4gb 15 85 1.2tb 91%
# the disk is not full, the shard just does not fit under the watermark

# free space by removing what nobody reads, and stop writing to the hot node
DELETE /logs-2026.09.*
PUT /products/_settings {"index.routing.allocation.total_shards_per_node": 2}

# then let the cluster move the shard back
POST /_cluster/reroute?retry_failed=true''',
        'lang': 'bash',
       },
       {
        'text': 'Add the guardrails: ILM to delete old indices, a watermark alert, and a snapshot that is tested by restoring it.',
        'code': '''GET /_cat/indices?v&h=index,pri,store.size&s=store.size:desc | head -5
# logs-2026.12.28 6 41.2gb
# logs-2026.12.27 6 40.8gb     <- 90 days of these is the outage

# snapshot, then actually restore into a scratch index
PUT _snapshot/backups/verify-2026-12-28?wait_for_completion=true
POST _snapshot/backups/verify-2026-12-28/_restore
{"indices": "products", "rename_pattern": "(.+)", "rename_replacement": "restore-$1"}''',
        'lang': 'bash',
       },
      ],
      'final': 'A red cluster explained by the allocation explain API instead of a restart, the disk watermark treated as the cause, and ILM plus a tested restore so it does not come back next month.',
     },
     {
      'title': 'The facet counts that were a lie, then a crash',
      'problem': 'A category page shows brand facets. The counts look plausible but the merchandising team says the top brand is missing. Someone raises the terms size from 10 to 500 to be safe, and the node starts throwing circuit breaker exceptions instead.',
      'steps': [
       {
        'text': 'Understand what a terms aggregation returns before changing its size. It is the top N per shard, merged, not the top N overall.',
        'code': '''GET /products/_search
{"size": 0, "aggs": {"brands": {"terms": {"field": "brand.keyword", "size": 10}}}}
# "doc_count_error_upper_bound": 41, "sum_other_doc_count": 18233
# the top ten by count, with an error bound of 41 documents per bucket''',
        'lang': 'bash',
       },
       {
        'text': 'Raise shard_size rather than size, which is the knob that actually improves accuracy without changing the response size.',
        'code': '''GET /products/_search
{"size": 0, "aggs": {"brands": {"terms": {"field": "brand.keyword", "size": 10, "shard_size": 200}}}}
# "doc_count_error_upper_bound": 0    <- exact, for this cardinality''',
        'lang': 'bash',
       },
       {
        'text': 'If the facet needs every bucket, page with a composite aggregation instead of asking for 500 at once.',
        'code': '''GET /products/_search
{"size": 0, "aggs": {"brands": {"composite": {"size": 100,
  "sources": [{"brand": {"terms": {"field": "brand.keyword"}}}]}}}}
# "after_key": {"brand": "Nike"}  -> next request passes it back
# memory is bounded by the page size, not by the cardinality''',
        'lang': 'bash',
       },
       {
        'text': 'Find what caused the circuit breaker, which was almost always a field that should have been a keyword.',
        'code': '''GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "description"}}}}
# "CircuitBreakingException: [parent] Data too large, data for [<reducer>] would be [8123mb]"

GET /products/_mapping/field/description
# "description": {"type": "text"}   <- no keyword subfield, no doc_values''',
        'lang': 'bash',
       },
       {
        'text': 'Make the facet field explicit in the template, and assert the count against the database in a test.',
        'code': '''PUT /_index_template/products
{"index_patterns": ["products*"],
 "template": {"mappings": {"properties": {
   "brand": {"type": "keyword"}, "description": {"type": "text", "index": true}}}}}

# nightly: the facet count must equal the source of truth
select brand, count(*) from products where in_stock group by brand order by 2 desc limit 10;''',
        'lang': 'sql',
       },
      ],
      'final': 'Facet numbers that are exact or explicitly bounded, a paging path that does not grow memory, and a template that stops the next text field from being aggregated.',
     },
     {
      'title': 'The bulk load that slowed from 4,000 to 90 documents a second',
      'problem': "A nightly job indexes 1.2 million documents into a fresh index. It starts at about 4,000 documents a second and is down to 90 after twenty minutes, with the node's write queue full and rejections climbing. Nothing else is running.",
      'steps': [
       {
        'text': 'Read the rejections and the merge activity. Slow ingestion is usually self-inflicted: refresh, replicas, or one document per request.',
        'code': '''GET /_cat/thread_pool/write?v&h=node_name,active,queue,rejected
# node-1 8 200 44122      <- queue full, requests dropped

GET /products/_stats/merge,refresh
# "refresh": {"total": 18322}, "merge": {"total_time_in_millis": 611004}''',
        'lang': 'bash',
       },
       {
        'text': 'Turn off what you do not need during the load: refresh, and replicas.',
        'code': '''PUT /products/_settings
{"index": {"refresh_interval": "-1", "number_of_replicas": 0}}
# searches on this index see nothing new until the load finishes''',
        'lang': 'bash',
       },
       {
        'text': 'Batch by bytes, not by document count, and use the bulk API with one request per few megabytes.',
        'code': r'''# 5 to 15MB per request is the usual sweet spot; measure, do not assume
curl -s -XPOST localhost:9200/_bulk --data-binary @batch.ndjson \
  -H 'Content-Type: application/x-ndjson'
# "took": 812, "errors": false, "items": [...]
# 1.2M docs in 12,000 documents per batch: 100 requests, 41s''',
        'lang': 'bash',
       },
       {
        'text': 'Restore the settings, force a merge once, and take the numbers that prove the change.',
        'code': '''PUT /products/_settings
{"index": {"refresh_interval": "1s", "number_of_replicas": 1}}
POST /products/_forcemerge?max_num_segments=1

# before: 90 docs/s, 44,122 rejections, 18,322 refreshes
# after: 29,000 docs/s, 0 rejections, 1 refresh per batch''',
        'lang': 'bash',
       },
       {
        'text': 'Keep the load path in a script so the settings cannot be forgotten next time.',
        'code': r"""#!/usr/bin/env bash
set -euo pipefail
curl -s -XPUT localhost:9200/products/_settings -H 'Content-Type: application/json' \
  -d '{"index":{"refresh_interval":"-1","number_of_replicas":0}}'
python load.py --batch-bytes 10000000
curl -s -XPUT localhost:9200/products/_settings -H 'Content-Type: application/json' \
  -d '{"index":{"refresh_interval":"1s","number_of_replicas":1}}' """,
        'lang': 'bash',
       },
      ],
      'final': "A load that runs at the speed of the disk instead of the speed of refreshes, with the settings change captured in a script rather than in someone's memory.",
     },
    ],
    'mistakes': [
     {
      'title': 'Filtering with term on a text field',
      'wrong': 'GET /products/_search {"query": {"term": {"brand": "Acme"}}}',
      'right': '''GET /products/_search {"query": {"term": {"brand.keyword": "Acme"}}}
# or match, if you actually want analysis
GET /products/_search {"query": {"match": {"brand": "Acme"}}}''',
      'why': "term does not analyse the input, but the field did analyse the value on the way in, so term compares 'Acme' against the stored term 'acme' and finds nothing. It is the most common Elasticsearch bug there is, and it hides because the same query works for lowercase values and for numeric fields. You find it with _analyze on the field, or by noticing that a query works in Kibana's Discover but not in the API. Filter identity fields through their keyword subfield, and keep match for text you want analysed.",
     },
     {
      'title': 'Treating the index as the source of truth',
      'wrong': '# the only copy of the data, with no snapshot repository configured',
      'right': '''# Postgres is the record, the index is rebuilt from it
PUT _snapshot/backups {"type": "s3", "settings": {"bucket": "acme-es-backups"}}
PUT _slm/policy/nightly {"schedule": "0 30 2 * * ?", "name": "<nightly-{now/d}>",
  "repository": "backups", "config": {"indices": ["products", "orders"]}}''',
      'why': 'Elasticsearch has no transactions across documents, no foreign keys, no referential integrity, and a mapping you cannot change without a reindex. A cluster that loses a disk can lose an index, and a replica is a copy on another node, not a backup. You find out when a restore is needed and there is no snapshot repository, or when a mapping mistake means the data cannot be reindexed because there is no original. Keep the record in a database, treat the index as derived, and configure snapshots on day one.',
     },
     {
      'title': 'Over-sharding a small index',
      'wrong': 'PUT /products {"settings": {"number_of_shards": 24, "number_of_replicas": 2}}',
      'right': '''PUT /products {"settings": {"number_of_shards": 2, "number_of_replicas": 1}}
# aim for 10 to 50GB per shard, and a count that divides across your nodes''',
      'why': 'Every shard is a Lucene index with its own files, heap and merge work, and every search pays for a fan-out to one copy of each shard. Twenty four shards holding 200MB each turn a 20ms query into 200ms of coordination and make the cluster state expensive to update on every node join. You find it in _cat/shards where the store size per shard is small, and in search latency that does not improve when you add nodes. Size for the data you expect in a year, and remember the count is fixed until you reindex.',
     },
     {
      'title': 'Deep pagination with from and size',
      'wrong': 'GET /products/_search {"from": 9000, "size": 20}',
      'right': '''GET /products/_search {"size": 20, "search_after": [1766891000000, "sku-8812"],
  "sort": [{"created": "desc"}, {"sku": "asc"}], "pit": {"id": "<point in time id>", "keep_alive": "1m"}}''',
      'why': "from and size make every shard materialise and sort from + size documents, so page 500 costs fifty times page one and the coordinator holds all of it. Past index.max_result_window, which defaults to 10,000, the request fails outright, which is the only thing stopping the cluster from doing it. You find it as latency that grows with page number, and as 'Result window is too large' on a report nobody tested. Use search_after with a stable sort and a point in time for deep or exported paging.",
     },
     {
      'title': 'Aggregating or sorting on a text field',
      'wrong': '''GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "description"}}}}
# or: "sort": [{"name": "asc"}] on a text field''',
      'right': '''# aggregate the keyword field, which has doc_values
GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "category.keyword"}}}}
# and if you truly need the analysed terms, use a keyword field built by the analyzer''',
      'why': "doc_values exist for keyword, numeric, date and boolean fields and give sorting and aggregation a columnar view on disk. Text fields have none, so the only way to aggregate them is fielddata, which loads every term into heap, is disabled by default, and produces a circuit breaker on anything large. You find it as an illegal_argument_exception mentioning fielddata, or as a node that dies with 'Data too large' during a facet request. Map identity and facet fields as keyword, and never enable fielddata on a field that holds prose.",
     },
    ],
    'interview': [
     {
      'q': 'Why is Elasticsearch not a database?',
      'a': "Because it gives up the guarantees a database is for. There are no cross-document transactions, no joins that hold consistency, no foreign keys, and a field's type cannot change without reindexing the data. Writes are near real time, so a document you just wrote is not in search results for up to a second. Mapping mistakes are permanent for that index, and a single bad document can be rejected while the rest of a bulk succeeds. It is excellent at answering questions over a copy of the data. The record belongs in Postgres or whatever owns the writes, and the index is rebuilt from it.",
     },
     {
      'q': 'What is an inverted index, and why does it make search fast?',
      'a': 'A map from each term to the list of documents that contain it, built at index time. A query for one word looks the word up and gets a posting list instead of scanning documents, so the cost depends on how many documents match rather than how many exist. The price is paid on writes and on disk, plus analysis, which is the step that decides what the terms are. It also means a search only matches if the query goes through the same analysis as the field, which is why term queries on analysed fields fail.',
     },
     {
      'q': 'Walk me through what happens between a document being indexed and a search finding it.',
      'a': 'The coordinating node routes by id hash to a primary shard. The primary applies the document to an in-memory buffer and appends the operation to the translog, which is fsynced every five seconds, then acknowledges. On the next refresh, one second by default, the buffer becomes a new segment that searches can open. The write is replicated to replicas in parallel and each replica does the same. Later, a merge combines small segments and drops deleted documents. Durability comes from the translog, visibility comes from the refresh, and disk hygiene comes from the merge.',
     },
     {
      'q': 'Query context and filter context: what is the difference and why does it matter?',
      'a': 'Query context computes a relevance score for each document, which costs CPU and cannot be cached as a reusable answer. Filter context only asks yes or no, computes no score, and the result is cached as a bitmap, so repeated filters are almost free. Filters also let the engine skip scoring work entirely. Put anything that narrows the result set into filter, and keep only the clauses that decide ranking in must. A page that filters by tenant, status and date and ranks by a text match should have one scored clause and three filters.',
     },
     {
      'q': 'Why does a term query return nothing on a field that contains the value?',
      'a': "Because the field was analysed on the way in and term does not analyse on the way out. A text field mapped from a string stores lowercased, split, possibly stemmed terms, so 'Acme' becomes 'acme' and 'Trail running shoe' becomes three terms. term compares the raw input against those terms. The fixes are to query the keyword subfield for exact identity, or to use match when you want the input analysed the same way the field was. _analyze on the field shows exactly what is stored.",
     },
     {
      'q': 'How do you change a mapping on a live index?',
      'a': "You cannot change a field's type in place, so you create a new index with the mapping you want, write to both, backfill from the source of truth or from the old index with _reindex, then swap an alias and delete the old index. The alias is what makes it look atomic to clients. The steps that get skipped are the backfill of documents written during the copy, and a check that the new index has the same document count and a few known queries return the same or better results.",
     },
     {
      'q': 'How many shards should an index have?',
      'a': 'As few as will hold the data with headroom, aiming at tens of gigabytes per shard, because every shard costs files, heap and a fan-out per search. A count that is a multiple of the node count keeps the load even. The count is fixed at creation, so the mistake is permanent until a reindex, and the symptoms of too many shards are slow cluster state updates, slow searches on small data, and a cluster that struggles to recover after a restart because it has thousands of shards to allocate.',
     },
     {
      'q': 'A terms aggregation gives counts that do not match the database. Why?',
      'a': 'Because terms aggregations are computed per shard and merged, and each shard only returns its own top N buckets. On a high cardinality field a brand that is common globally but not in the top N of any single shard can be missed, and doc_count_error_upper_bound reports how much the counts might be off. shard_size raises the per-shard sample and reduces the error. For exact counts you need a keyword field and a large enough shard_size, or a composite aggregation that walks every bucket, or the count from the database itself.',
     },
     {
      'q': 'How do you load a million documents quickly?',
      'a': "Bulk requests of 5 to 15MB, refresh_interval set to -1 during the load, replicas set to 0 and restored afterwards, and a mapping declared up front so no dynamic mapping surprises appear halfway through. Batch by bytes rather than document count, watch the write thread pool's rejected count, and force a merge once at the end. Single document indexing at a million requests is dominated by per-request overhead and by a refresh every second, which is why it starts fast and degrades as segments accumulate.",
     },
     {
      'q': 'A cluster is red. What do you do, in order?',
      'a': 'Read _cluster/health to see whether a primary or a replica is unassigned, then _cluster/allocation/explain for the specific reason, which is usually a disk watermark, a node that left, or a setting that blocks allocation. Check _cat/allocation for disk, and _cat/shards for unassigned reasons. Fix the cause rather than restarting nodes, since a restart of a node with a full disk just repeats the cycle. Then prevent it: ILM to remove old indices, a watermark alert, and a snapshot that has actually been restored once as a test.',
     },
     {
      'q': 'The cluster is yellow. What does that mean and what do you check?',
      'a': 'Every primary shard is assigned but at least one replica is not, so the data is there without redundancy. Check _cluster/allocation/explain for the decider, then _cat/allocation for disk watermarks and _cat/shards for unassigned ones. The usual causes are fewer nodes than replicas plus one, a shard filter, or a node at the 85 percent disk watermark.',
     },
     {
      'q': 'How do you change a mapping on a live index?',
      'a': 'You do not: a template change does not apply to existing indices. Create a new index with the new mapping, reindex into it, and move the read alias in one _aliases call so there is no window where the name resolves to nothing. Then delete the old index.',
     },
     {
      'q': 'Why an API key rather than a user password for an application?',
      'a': 'It is scoped to the privileges it was created with, it can expire, and it can be revoked without touching anything a person uses. Give it a role with the minimum index privileges and field security rather than the superuser, and keep transport TLS and HTTP TLS both on.',
     },
     {
      'q': 'Elasticsearch or OpenSearch?',
      'a': 'They descend from the same code, so indices, queries, aggregations and the bulk API are close, and the choice comes down to where the data lives, which managed service you use and what your clients pin. The divergence is in the plugins, the newer features and the version numbers, so keep the mapping and query layer plain if a move is plausible.',
     },
    ],
    'practice': [
     {
      'task': 'Index 100,000 rows of real data with an explicit mapping, then measure the same filter as a query clause and as a filter clause, and with a text field against its keyword subfield.',
      'good': 'Latency numbers for both forms on the same data, the profile output showing scoring work that disappears in filter context, and the zero hit count from term on the text field explained with _analyze. A good answer says which one is cached and why the cache is what makes the difference at the second call, not the first.',
     },
     {
      'task': "Change a field's type on a live index with no downtime: build the new index, dual write, reindex, swap an alias, and prove that a search never saw an empty index.",
      'good': 'An alias pointing at the new index at the end, the document counts matching, a known query returning the same or better results, and a note on how writes that arrived during the copy were caught. A good answer shows the alias swap as a single atomic request and what the rollback would be.',
     },
     {
      'task': 'Break a single node cluster on purpose and diagnose it: stop a node, watch yellow, then red, then use allocation explain to say why, and fix it without restarting anything.',
      'good': 'The exact reason from _cluster/allocation/explain, the change that allowed allocation, and the health status going back to green. A good answer distinguishes a replica problem from a primary problem, and says what would have happened to writes in each case.',
     },
    ],
    'next': [
     ('Elasticsearch reference, the whole guide', 'https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html'),
     ('Query DSL reference', 'https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl.html'),
     ('Mapping and field types', 'https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html'),
     ('Tune for search speed', 'https://www.elastic.co/guide/en/elasticsearch/reference/current/tune-for-search-speed.html'),
    ],
}
