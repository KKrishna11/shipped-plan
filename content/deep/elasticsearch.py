# -*- coding: utf-8 -*-
"""Deep page: Elasticsearch."""

from diagrams import chain, steps

PAGE = {
 "title": "Elasticsearch",
 "standfirst": "Elasticsearch is a search engine wrapped in an HTTP API: documents go in as JSON, an inverted index makes text findable in milliseconds, and aggregations turn the same data into counts and buckets. It is not a database, and most of the incidents people have with it come from treating it like one.",
 "what": {
  "plain": "Elasticsearch stores JSON documents in indices, each index split into shards, each shard a Lucene index with its own inverted index and doc values. You write with PUT or POST, read with a query DSL over HTTP, and get back hits with scores plus aggregations computed in the same pass. Text is analysed on the way in, which means the words are split, lowercased and stemmed before they are indexed, and a search only matches if it goes through the same analysis. Near real time means a write is durable immediately but not searchable until the next refresh, one second by default. Everything else on this page follows from those three facts: analysis, segments, and shards.",
  "picture": "A marketplace searches 2.4 million products. A search box sends a multi_match query, filters by category and price as a filter clause, and asks for a terms aggregation on brand and a date_histogram on listing age. p95 is 40ms, the index is 18GB across 6 shards with one replica, and the whole thing runs on three nodes with 8GB of heap each. Then a merchandiser changes the mapping of the color field from keyword to text to support partial matching, and the facet counts for colour come back empty, because a text field cannot be aggregated without fielddata, and fielddata on 2.4 million documents is how you find out what a circuit breaker is.",
  "aside": "The useful mental model is a copy of your data, shaped for questions, not a place to keep it. The moment you cannot rebuild the index from somewhere else, you have a database with weaker guarantees than a database.",
 },
 "why": {
  "problem": "The database you already have can answer 'all orders for customer 42' with an index. It cannot answer 'orders that mention a refund and were shipped to Pune, ranked by how well they match' without a full scan and a scoring function you write yourself. Search is a different access pattern: fuzzy text, relevance order, facets, and counts over millions of rows in tens of milliseconds. Elasticsearch exists to answer that pattern, and to keep answering it while data keeps arriving.",
  "before": "Before Elasticsearch, teams put LIKE '%term%' queries on a relational table, which cannot use an index and gets slower with every row, or ran a nightly job that wrote a static search page, or installed Lucene and wrote the server around it. Each failed at a different point: LIKE failed at scale, the nightly job failed at freshness, and Lucene failed at operations, because you were now maintaining a distributed system. Elasticsearch took Lucene, wrapped it in shards, replicas, a REST API and a cluster that heals itself, which is why it became the default answer for search and for logs.",
  "aside": "The interview version of this is one question: why not just use the database. The answer is the inverted index plus relevance plus aggregations in one round trip, and the honest cost is a second copy of the data that can be wrong and has to be rebuilt.",
 },
 "concepts": [
  {"name": "Segments, refresh and the inverted index",
   "body": "An inverted index maps each term to the documents that contain it, which is why a search for one word does not scan anything: it looks the word up and gets a list. A Lucene index is not one file but a set of immutable segments, and each segment has its own dictionary. A write goes to the translog on disk for durability and into an in-memory buffer; a refresh turns that buffer into a new segment that searches can see, which is why the default delay is about one second and why the index is called near real time rather than real time. Refreshes are cheap but not free: each one makes a small segment, and a background merge combines segments later, which costs IO. Every segment is a file handle and a piece of heap, so an index that is refreshed thousands of times a second with no merging headroom becomes a problem in file descriptors before it becomes a problem in disk. Searches have to visit every segment that could hold a match, so query latency is a function of segment count as well as document count.",
   "code": r'''# write, then look for it before and after a refresh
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
   "lang": "bash"},
  {"name": "Mapping: the schema you get whether you write it or not",
   "body": "A mapping declares each field's type, and Elasticsearch will invent one from the first document it sees if you do not. That guess is usually wrong in one specific way: every string becomes both text, which is analysed and searchable, and keyword, which is exact and aggregatable, and after that the type is fixed for the life of the index, because changing a field's type means reindexing everything. Text is for full text: it is split into terms, so a search for 'running' can match 'runs', and it cannot be sorted or aggregated without loading fielddata into heap. Keyword is for identity: an email, a status, a category id, a tag, and it is what you filter, sort and aggregate on. Numbers have their own trap, because a field that sees an integer first and a decimal later will reject the decimal. Dates need an explicit format if they are not ISO. Nested objects need an explicit nested type, because an object flattens its arrays and loses the pairing between them.",
   "code": r'''PUT /products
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
   "lang": "bash"},
  {"name": "Query and filter context: match, term, bool",
   "body": "Every clause in a query runs in one of two contexts. In query context the engine scores each document for relevance, which costs time and fills the cache with nothing reusable. In filter context the answer is yes or no, no score is computed, and the result is cached as a bitmap, which is why a filter that runs a thousand times a second costs almost nothing after the first time. The practical rule is to put anything that narrows, category, price range, status, date, tenant id, inside filter, and to keep only the part that decides ranking in must. The other rule is about matching: match analyses your input with the field's analyzer and finds documents whose terms overlap, while term compares the exact indexed value, so term on a text field only works if you pass the analysed term, which is why term queries on a name field appear to return nothing. A bool query combines must, should, filter and must_not, and minimum_should_match decides how many optional clauses are enough.",
   "code": r'''GET /products/_search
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
   "lang": "bash"},
  {"name": "Relevance: BM25 and the analyzer behind it",
   "body": "BM25 scores a document on three things: how often the term appears, how rare the term is across the index, and how long the field is compared with the average. Rare terms matter more, repetition helps but with diminishing returns, and a long description does not automatically outrank a short one. Two parameters tune it: k1 controls how quickly repetition stops helping, and b controls how much field length is penalised. The analyzer decides what the terms even are, so it decides relevance more than any boost does. The standard analyzer lowercases and splits on punctuation, which is why a search for 'node.js' fails when the indexed text produced 'node' and 'js', and why an email address is broken into pieces. Changing an analyzer on a live field requires a reindex, and it changes every score, which is why relevance work needs a test set of queries with expected results rather than an opinion.",
   "code": r'''# what the analyzer did to the text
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
   "lang": "bash"},
  {"name": "Shards, replicas and routing",
   "body": "An index is split into shards because a single Lucene index cannot use more than one machine. Each shard is a full Lucene index, each replica is a copy of a primary, and a search hits one copy of every shard and merges the results, which is why latency has a floor set by the slowest shard. A document's shard is chosen by hashing its id, so a get by id is routed to exactly one shard and is cheap, while a search touches all of them. The number of primary shards is fixed when the index is created, and the only ways to change it are reindex, split or shrink. That makes the initial choice the one decision you cannot take back: too few shards and one node does all the work, too many and every search pays for coordination across shards that hold almost nothing. The usual guidance is tens of gigabytes per shard and a shard count that is a multiple of your node count, and the failure mode of getting it wrong is a cluster with 4,000 shards, a cluster state that takes seconds to update, and searches that spend more time merging than matching.",
   "code": r'''PUT /products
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
   "lang": "bash"},
  {"name": "Aggregations: buckets, metrics and the top ten lie",
   "body": "An aggregation computes something over the matching documents in the same pass as the search: a terms aggregation builds a bucket per distinct value with a count, a date_histogram builds one per interval, a cardinality estimates distinct count, and metrics like avg, percentiles and stats attach numbers to each bucket. Three details decide whether the numbers are true. First, the field must be aggregatable, which means keyword, numeric, date or boolean, not text without fielddata. Second, terms aggregations are computed per shard and then merged, so with size 10 on a high cardinality field the result is an approximation and doc_count_error_upper_bound tells you how much to distrust it; raising shard_size reduces the error. Third, a terms aggregation returns the top N buckets by count, so 'the 10 largest' is not 'all of them', and paging through them needs a composite aggregation with after_key rather than a bigger size.",
   "code": r'''GET /products/_search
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
   "lang": "bash"},
  {"name": "Writes: translog, refresh, merges, and optimistic concurrency",
   "body": "A write is acknowledged when the primary has applied it to memory and appended it to the translog, which is fsynced every five seconds by default, so an acknowledged write survives a crash of the process and can be lost if the machine loses power between syncs. The document becomes searchable at the next refresh, one second later by default. An update is not an in-place edit: Elasticsearch reads the document, applies the change, writes a new document with a new version and marks the old one deleted, which is why a loop of single updates on a large document is expensive and why update_by_query or a scripted update exists. Concurrency is optimistic: every write carries _seq_no and _primary_term, and you can send if_seq_no and if_primary_term to get a 409 instead of overwriting someone else's change. Bulk requests are the only sane way to load data, batched by bytes rather than by document count.",
   "code": r'''# a conditional update, so two writers cannot silently overwrite each other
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
   "lang": "bash"},
  {"name": "Operating it: heap, ILM, snapshots and rejections",
   "body": "The heap is for segments, caches and in-flight requests, not for the data itself, which lives in the filesystem cache. That is why the guidance is a heap no larger than half the RAM and no larger than about 31GB, where compressed object pointers stop working, and why swapping is worse than an outage: a swapped node answers in seconds and looks alive to the cluster. Search and write operations run in bounded thread pools, and when a pool's queue fills the node rejects the request with an EsRejectedExecutionException rather than queueing forever, which is backpressure and should be treated as a signal rather than retried blindly. ILM moves an index through hot, warm, cold and delete phases by age or size, which is the difference between a cluster that runs for years and one that fills a disk in a quarter. Snapshots go to a registered repository and are the only backup that matters, because a replica is not a backup and neither is a second node in the same rack.",
   "code": r'''# heap, from the node's own view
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
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The filter that matched nothing",
   "problem": "A new search page filters by brand and returns zero results for every brand, while a free text search on the same index finds the products. The field clearly has values: the document page in Kibana shows brand: Acme.",
   "steps": [
    {"text": "Look at the mapping first, because the mapping decides what the indexed value actually is.",
     "code": r'''GET /products/_mapping/field/brand
# "brand": {"type": "text", "fields": {"keyword": {"type": "keyword", "ignore_above": 256}}}
# text, analysed: "Acme" was indexed as "acme"''',
     "lang": "bash"},
    {"text": "Prove it with _analyze rather than by reasoning about it.",
     "code": r'''GET /products/_analyze {"field": "brand", "text": "Acme"}
# "tokens": [{"token": "acme", "position": 0}]

GET /products/_search {"query": {"term": {"brand": "Acme"}}}   # 0 hits
GET /products/_search {"query": {"term": {"brand": "acme"}}}   # hits, by accident''',
     "lang": "bash"},
    {"text": "Fix the query to use the exact subfield, which is what a filter on identity should always use.",
     "code": r'''GET /products/_search
{"query": {"bool": {"filter": [{"term": {"brand.keyword": "Acme"}}]}}}
# hits, case sensitive, and cacheable''',
     "lang": "bash"},
    {"text": "Make it impossible to repeat: declare brand as keyword in the template, and add the test that would have caught it.",
     "code": r'''PUT /_index_template/products
{"index_patterns": ["products*"],
 "template": {"mappings": {"properties": {"brand": {"type": "keyword"}}}}}

# in CI, against a real index
def test_brand_filter_returns_results(es, seeded):
    hits = es.search(index="products", query={"term": {"brand.keyword": "Acme"}})
    assert hits["hits"]["total"]["value"] > 0''',
     "lang": "python"}],
   "final": "A mapping read before a query was blamed, and an identity field that is now a keyword by template rather than by luck."},
  {"title": "The cluster that went red at 03:00",
   "problem": "A three node cluster goes red overnight. Searches on one index return partial results, writes fail with 'no shard available', and nobody deployed anything. The on-call engineer restarts the node that looks unhealthy and it comes back, then goes red again an hour later.",
   "steps": [
    {"text": "Read the cluster before touching it. Red means a primary is unassigned, yellow means a replica is, and the difference decides the urgency.",
     "code": r'''GET /_cluster/health?pretty
# "status": "red", "number_of_nodes": 3, "unassigned_shards": 4, "active_shards_percent": 98.1

GET /_cat/indices?v&health=red
# red open products 12 1 2401220 3.1gb 3.1gb''',
     "lang": "bash"},
    {"text": "Ask the cluster why it will not allocate, which is the one command that turns a red cluster into a sentence.",
     "code": r'''GET /_cluster/allocation/explain?pretty
# "unassigned_info": {"reason": "NODE_LEFT", "at": "2026-12-28T02:58:11Z"},
# "node_allocation_decisions": [{"node_name": "node-3",
#   "deciders": [{"decider": "disk_threshold",
#     "explanation": "the node is above the high watermark cluster setting [85%]"}]}]''',
     "lang": "bash"},
    {"text": "Fix the cause, which is disk, and stop the same thing recurring tonight.",
     "code": r'''GET /_cat/allocation?v
# node-3 12 92.1gb 108.4gb 15 85 1.2tb 91%
# the disk is not full, the shard just does not fit under the watermark

# free space by removing what nobody reads, and stop writing to the hot node
DELETE /logs-2026.09.*
PUT /products/_settings {"index.routing.allocation.total_shards_per_node": 2}

# then let the cluster move the shard back
POST /_cluster/reroute?retry_failed=true''',
     "lang": "bash"},
    {"text": "Add the guardrails: ILM to delete old indices, a watermark alert, and a snapshot that is tested by restoring it.",
     "code": r'''GET /_cat/indices?v&h=index,pri,store.size&s=store.size:desc | head -5
# logs-2026.12.28 6 41.2gb
# logs-2026.12.27 6 40.8gb     <- 90 days of these is the outage

# snapshot, then actually restore into a scratch index
PUT _snapshot/backups/verify-2026-12-28?wait_for_completion=true
POST _snapshot/backups/verify-2026-12-28/_restore
{"indices": "products", "rename_pattern": "(.+)", "rename_replacement": "restore-$1"}''',
     "lang": "bash"}],
   "final": "A red cluster explained by the allocation explain API instead of a restart, the disk watermark treated as the cause, and ILM plus a tested restore so it does not come back next month."},
  {"title": "The facet counts that were a lie, then a crash",
   "problem": "A category page shows brand facets. The counts look plausible but the merchandising team says the top brand is missing. Someone raises the terms size from 10 to 500 to be safe, and the node starts throwing circuit breaker exceptions instead.",
   "steps": [
    {"text": "Understand what a terms aggregation returns before changing its size. It is the top N per shard, merged, not the top N overall.",
     "code": r'''GET /products/_search
{"size": 0, "aggs": {"brands": {"terms": {"field": "brand.keyword", "size": 10}}}}
# "doc_count_error_upper_bound": 41, "sum_other_doc_count": 18233
# the top ten by count, with an error bound of 41 documents per bucket''',
     "lang": "bash"},
    {"text": "Raise shard_size rather than size, which is the knob that actually improves accuracy without changing the response size.",
     "code": r'''GET /products/_search
{"size": 0, "aggs": {"brands": {"terms": {"field": "brand.keyword", "size": 10, "shard_size": 200}}}}
# "doc_count_error_upper_bound": 0    <- exact, for this cardinality''',
     "lang": "bash"},
    {"text": "If the facet needs every bucket, page with a composite aggregation instead of asking for 500 at once.",
     "code": r'''GET /products/_search
{"size": 0, "aggs": {"brands": {"composite": {"size": 100,
  "sources": [{"brand": {"terms": {"field": "brand.keyword"}}}]}}}}
# "after_key": {"brand": "Nike"}  -> next request passes it back
# memory is bounded by the page size, not by the cardinality''',
     "lang": "bash"},
    {"text": "Find what caused the circuit breaker, which was almost always a field that should have been a keyword.",
     "code": r'''GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "description"}}}}
# "CircuitBreakingException: [parent] Data too large, data for [<reducer>] would be [8123mb]"

GET /products/_mapping/field/description
# "description": {"type": "text"}   <- no keyword subfield, no doc_values''',
     "lang": "bash"},
    {"text": "Make the facet field explicit in the template, and assert the count against the database in a test.",
     "code": r'''PUT /_index_template/products
{"index_patterns": ["products*"],
 "template": {"mappings": {"properties": {
   "brand": {"type": "keyword"}, "description": {"type": "text", "index": true}}}}}

# nightly: the facet count must equal the source of truth
select brand, count(*) from products where in_stock group by brand order by 2 desc limit 10;''',
     "lang": "sql"}],
   "final": "Facet numbers that are exact or explicitly bounded, a paging path that does not grow memory, and a template that stops the next text field from being aggregated."},
  {"title": "The bulk load that slowed from 4,000 to 90 documents a second",
   "problem": "A nightly job indexes 1.2 million documents into a fresh index. It starts at about 4,000 documents a second and is down to 90 after twenty minutes, with the node's write queue full and rejections climbing. Nothing else is running.",
   "steps": [
    {"text": "Read the rejections and the merge activity. Slow ingestion is usually self-inflicted: refresh, replicas, or one document per request.",
     "code": r'''GET /_cat/thread_pool/write?v&h=node_name,active,queue,rejected
# node-1 8 200 44122      <- queue full, requests dropped

GET /products/_stats/merge,refresh
# "refresh": {"total": 18322}, "merge": {"total_time_in_millis": 611004}''',
     "lang": "bash"},
    {"text": "Turn off what you do not need during the load: refresh, and replicas.",
     "code": r'''PUT /products/_settings
{"index": {"refresh_interval": "-1", "number_of_replicas": 0}}
# searches on this index see nothing new until the load finishes''',
     "lang": "bash"},
    {"text": "Batch by bytes, not by document count, and use the bulk API with one request per few megabytes.",
     "code": r'''# 5 to 15MB per request is the usual sweet spot; measure, do not assume
curl -s -XPOST localhost:9200/_bulk --data-binary @batch.ndjson \
  -H 'Content-Type: application/x-ndjson'
# "took": 812, "errors": false, "items": [...]
# 1.2M docs in 12,000 documents per batch: 100 requests, 41s''',
     "lang": "bash"},
    {"text": "Restore the settings, force a merge once, and take the numbers that prove the change.",
     "code": r'''PUT /products/_settings
{"index": {"refresh_interval": "1s", "number_of_replicas": 1}}
POST /products/_forcemerge?max_num_segments=1

# before: 90 docs/s, 44,122 rejections, 18,322 refreshes
# after: 29,000 docs/s, 0 rejections, 1 refresh per batch''',
     "lang": "bash"},
    {"text": "Keep the load path in a script so the settings cannot be forgotten next time.",
     "code": r'''#!/usr/bin/env bash
set -euo pipefail
curl -s -XPUT localhost:9200/products/_settings -H 'Content-Type: application/json' \
  -d '{"index":{"refresh_interval":"-1","number_of_replicas":0}}'
python load.py --batch-bytes 10000000
curl -s -XPUT localhost:9200/products/_settings -H 'Content-Type: application/json' \
  -d '{"index":{"refresh_interval":"1s","number_of_replicas":1}}' ''',
     "lang": "bash"}],
   "final": "A load that runs at the speed of the disk instead of the speed of refreshes, with the settings change captured in a script rather than in someone's memory."},
 ],
 "mistakes": [
  {"title": "Filtering with term on a text field",
   "wrong": r'''GET /products/_search {"query": {"term": {"brand": "Acme"}}}''',
   "right": r'''GET /products/_search {"query": {"term": {"brand.keyword": "Acme"}}}
# or match, if you actually want analysis
GET /products/_search {"query": {"match": {"brand": "Acme"}}}''',
   "why": "term does not analyse the input, but the field did analyse the value on the way in, so term compares 'Acme' against the stored term 'acme' and finds nothing. It is the most common Elasticsearch bug there is, and it hides because the same query works for lowercase values and for numeric fields. You find it with _analyze on the field, or by noticing that a query works in Kibana's Discover but not in the API. Filter identity fields through their keyword subfield, and keep match for text you want analysed."},
  {"title": "Treating the index as the source of truth",
   "wrong": r'''# the only copy of the data, with no snapshot repository configured''',
   "right": r'''# Postgres is the record, the index is rebuilt from it
PUT _snapshot/backups {"type": "s3", "settings": {"bucket": "acme-es-backups"}}
PUT _slm/policy/nightly {"schedule": "0 30 2 * * ?", "name": "<nightly-{now/d}>",
  "repository": "backups", "config": {"indices": ["products", "orders"]}}''',
   "why": "Elasticsearch has no transactions across documents, no foreign keys, no referential integrity, and a mapping you cannot change without a reindex. A cluster that loses a disk can lose an index, and a replica is a copy on another node, not a backup. You find out when a restore is needed and there is no snapshot repository, or when a mapping mistake means the data cannot be reindexed because there is no original. Keep the record in a database, treat the index as derived, and configure snapshots on day one."},
  {"title": "Over-sharding a small index",
   "wrong": r'''PUT /products {"settings": {"number_of_shards": 24, "number_of_replicas": 2}}''',
   "right": r'''PUT /products {"settings": {"number_of_shards": 2, "number_of_replicas": 1}}
# aim for 10 to 50GB per shard, and a count that divides across your nodes''',
   "why": "Every shard is a Lucene index with its own files, heap and merge work, and every search pays for a fan-out to one copy of each shard. Twenty four shards holding 200MB each turn a 20ms query into 200ms of coordination and make the cluster state expensive to update on every node join. You find it in _cat/shards where the store size per shard is small, and in search latency that does not improve when you add nodes. Size for the data you expect in a year, and remember the count is fixed until you reindex."},
  {"title": "Deep pagination with from and size",
   "wrong": r'''GET /products/_search {"from": 9000, "size": 20}''',
   "right": r'''GET /products/_search {"size": 20, "search_after": [1766891000000, "sku-8812"],
  "sort": [{"created": "desc"}, {"sku": "asc"}], "pit": {"id": "<point in time id>", "keep_alive": "1m"}}''',
   "why": "from and size make every shard materialise and sort from + size documents, so page 500 costs fifty times page one and the coordinator holds all of it. Past index.max_result_window, which defaults to 10,000, the request fails outright, which is the only thing stopping the cluster from doing it. You find it as latency that grows with page number, and as 'Result window is too large' on a report nobody tested. Use search_after with a stable sort and a point in time for deep or exported paging."},
  {"title": "Aggregating or sorting on a text field",
   "wrong": r'''GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "description"}}}}
# or: "sort": [{"name": "asc"}] on a text field''',
   "right": r'''# aggregate the keyword field, which has doc_values
GET /products/_search {"size": 0, "aggs": {"c": {"terms": {"field": "category.keyword"}}}}
# and if you truly need the analysed terms, use a keyword field built by the analyzer''',
   "why": "doc_values exist for keyword, numeric, date and boolean fields and give sorting and aggregation a columnar view on disk. Text fields have none, so the only way to aggregate them is fielddata, which loads every term into heap, is disabled by default, and produces a circuit breaker on anything large. You find it as an illegal_argument_exception mentioning fielddata, or as a node that dies with 'Data too large' during a facet request. Map identity and facet fields as keyword, and never enable fielddata on a field that holds prose."},
 ],
 "interview": [
  {"q": "Why is Elasticsearch not a database?",
   "a": "Because it gives up the guarantees a database is for. There are no cross-document transactions, no joins that hold consistency, no foreign keys, and a field's type cannot change without reindexing the data. Writes are near real time, so a document you just wrote is not in search results for up to a second. Mapping mistakes are permanent for that index, and a single bad document can be rejected while the rest of a bulk succeeds. It is excellent at answering questions over a copy of the data. The record belongs in Postgres or whatever owns the writes, and the index is rebuilt from it."},
  {"q": "What is an inverted index, and why does it make search fast?",
   "a": "A map from each term to the list of documents that contain it, built at index time. A query for one word looks the word up and gets a posting list instead of scanning documents, so the cost depends on how many documents match rather than how many exist. The price is paid on writes and on disk, plus analysis, which is the step that decides what the terms are. It also means a search only matches if the query goes through the same analysis as the field, which is why term queries on analysed fields fail."},
  {"q": "Walk me through what happens between a document being indexed and a search finding it.",
   "a": "The coordinating node routes by id hash to a primary shard. The primary applies the document to an in-memory buffer and appends the operation to the translog, which is fsynced every five seconds, then acknowledges. On the next refresh, one second by default, the buffer becomes a new segment that searches can open. The write is replicated to replicas in parallel and each replica does the same. Later, a merge combines small segments and drops deleted documents. Durability comes from the translog, visibility comes from the refresh, and disk hygiene comes from the merge."},
  {"q": "Query context and filter context: what is the difference and why does it matter?",
   "a": "Query context computes a relevance score for each document, which costs CPU and cannot be cached as a reusable answer. Filter context only asks yes or no, computes no score, and the result is cached as a bitmap, so repeated filters are almost free. Filters also let the engine skip scoring work entirely. Put anything that narrows the result set into filter, and keep only the clauses that decide ranking in must. A page that filters by tenant, status and date and ranks by a text match should have one scored clause and three filters."},
  {"q": "Why does a term query return nothing on a field that contains the value?",
   "a": "Because the field was analysed on the way in and term does not analyse on the way out. A text field mapped from a string stores lowercased, split, possibly stemmed terms, so 'Acme' becomes 'acme' and 'Trail running shoe' becomes three terms. term compares the raw input against those terms. The fixes are to query the keyword subfield for exact identity, or to use match when you want the input analysed the same way the field was. _analyze on the field shows exactly what is stored."},
  {"q": "How do you change a mapping on a live index?",
   "a": "You cannot change a field's type in place, so you create a new index with the mapping you want, write to both, backfill from the source of truth or from the old index with _reindex, then swap an alias and delete the old index. The alias is what makes it look atomic to clients. The steps that get skipped are the backfill of documents written during the copy, and a check that the new index has the same document count and a few known queries return the same or better results."},
  {"q": "How many shards should an index have?",
   "a": "As few as will hold the data with headroom, aiming at tens of gigabytes per shard, because every shard costs files, heap and a fan-out per search. A count that is a multiple of the node count keeps the load even. The count is fixed at creation, so the mistake is permanent until a reindex, and the symptoms of too many shards are slow cluster state updates, slow searches on small data, and a cluster that struggles to recover after a restart because it has thousands of shards to allocate."},
  {"q": "A terms aggregation gives counts that do not match the database. Why?",
   "a": "Because terms aggregations are computed per shard and merged, and each shard only returns its own top N buckets. On a high cardinality field a brand that is common globally but not in the top N of any single shard can be missed, and doc_count_error_upper_bound reports how much the counts might be off. shard_size raises the per-shard sample and reduces the error. For exact counts you need a keyword field and a large enough shard_size, or a composite aggregation that walks every bucket, or the count from the database itself."},
  {"q": "How do you load a million documents quickly?",
   "a": "Bulk requests of 5 to 15MB, refresh_interval set to -1 during the load, replicas set to 0 and restored afterwards, and a mapping declared up front so no dynamic mapping surprises appear halfway through. Batch by bytes rather than document count, watch the write thread pool's rejected count, and force a merge once at the end. Single document indexing at a million requests is dominated by per-request overhead and by a refresh every second, which is why it starts fast and degrades as segments accumulate."},
  {"q": "A cluster is red. What do you do, in order?",
   "a": "Read _cluster/health to see whether a primary or a replica is unassigned, then _cluster/allocation/explain for the specific reason, which is usually a disk watermark, a node that left, or a setting that blocks allocation. Check _cat/allocation for disk, and _cat/shards for unassigned reasons. Fix the cause rather than restarting nodes, since a restart of a node with a full disk just repeats the cycle. Then prevent it: ILM to remove old indices, a watermark alert, and a snapshot that has actually been restored once as a test."},
 ],
 "practice": [
  {"task": "Index 100,000 rows of real data with an explicit mapping, then measure the same filter as a query clause and as a filter clause, and with a text field against its keyword subfield.",
   "good": "Latency numbers for both forms on the same data, the profile output showing scoring work that disappears in filter context, and the zero hit count from term on the text field explained with _analyze. A good answer says which one is cached and why the cache is what makes the difference at the second call, not the first."},
  {"task": "Change a field's type on a live index with no downtime: build the new index, dual write, reindex, swap an alias, and prove that a search never saw an empty index.",
   "good": "An alias pointing at the new index at the end, the document counts matching, a known query returning the same or better results, and a note on how writes that arrived during the copy were caught. A good answer shows the alias swap as a single atomic request and what the rollback would be."},
  {"task": "Break a single node cluster on purpose and diagnose it: stop a node, watch yellow, then red, then use allocation explain to say why, and fix it without restarting anything.",
   "good": "The exact reason from _cluster/allocation/explain, the change that allowed allocation, and the health status going back to green. A good answer distinguishes a replica problem from a primary problem, and says what would have happened to writes in each case."},
 ],
 "next": [
  ("Elasticsearch reference, the whole guide", "https://www.elastic.co/guide/en/elasticsearch/reference/current/index.html"),
  ("Query DSL reference", "https://www.elastic.co/guide/en/elasticsearch/reference/current/query-dsl.html"),
  ("Mapping and field types", "https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html"),
  ("Tune for search speed", "https://www.elastic.co/guide/en/elasticsearch/reference/current/tune-for-search-speed.html"),
 ],
}
COMPANY = [{
 "title": "Product search for a marketplace",
 "context": "A marketplace with 2.4 million listings runs search on a three node Elasticsearch cluster. Postgres is the record. A CDC pipeline streams changes into an index named products_v7, and a single alias called products points at it, which is the only name the API knows. Two people own it: a backend engineer who owns the pipeline and the cluster, and a merchandiser who owns synonyms and boosts. Everything below is the part that is not in a tutorial: the alias, the analyzer, the facets and the rebuild.",
 "flow": [
  {"step": "The record stays in Postgres, and the index is derived from it, with the document shaped for the query rather than for the table",
   "code": r'''{"id": "sku-8812", "name": "Trail running shoe", "brand": "Acme",
 "category": ["sports", "running"], "price": 4200, "in_stock": true,
 "created": "2026-11-02T09:14:00Z", "attrs": [{"k": "size", "v": "9"}]}
-- one document per listing, denormalised, rebuilt from Postgres whenever it changes'''},
  {"step": "The mapping is declared in an index template, so a new field cannot arrive with a guessed type",
   "code": r'''PUT /_index_template/products
{"index_patterns": ["products_v*"],
 "template": {"settings": {"number_of_shards": 6, "number_of_replicas": 1,
   "analysis": {"filter": {"synonyms": {"type": "synonym", "synonyms_path": "analysis/synonyms.txt"}},
                "analyzer": {"product": {"tokenizer": "standard",
                  "filter": ["lowercase", "asciifolding", "synonyms"]}}}},
  "mappings": {"properties": {
    "name": {"type": "text", "analyzer": "product", "fields": {"raw": {"type": "keyword"}}},
    "brand": {"type": "keyword"}, "category": {"type": "keyword"},
    "price": {"type": "scaled_float", "scaling_factor": 100},
    "created": {"type": "date"}, "attrs": {"type": "nested"}}}}}'''},
  {"step": "One query shape for the search box: a scored clause for text, filters for everything that narrows, facets in the same request",
   "code": r'''GET /products/_search
{"size": 24, "track_total_hits": false,
 "query": {"bool": {
   "must": [{"multi_match": {"query": "trail shoes", "fields": ["name^3", "brand^2"],
             "operator": "and", "fuzziness": "AUTO"}}],
   "filter": [{"term": {"category": "running"}},
              {"range": {"price": {"lte": 5000}}},
              {"term": {"in_stock": true}}]}},
 "aggs": {"brands": {"terms": {"field": "brand", "size": 20, "shard_size": 100}},
          "sizes": {"nested": {"path": "attrs"}, "aggs": {"v": {"terms": {"field": "attrs.v"}}}}}}'''},
  {"step": "The pipeline is idempotent: every change is an index with the full document, keyed by sku, so a replay is harmless",
   "code": r'''POST /_bulk
{"index": {"_index": "products_v7", "_id": "sku-8812"}}
{"id": "sku-8812", "name": "Trail running shoe", "price": 3999, "in_stock": true}
# a CDC replay of the same row writes the same document, and the version goes up'''},
  {"step": "A mapping change is a new index and an alias swap, never an in-place edit",
   "code": r'''PUT /products_v8 {"aliases": {"products": {}}}    # the new index owns the name
POST /_reindex?wait_for_completion=false
{"source": {"index": "products_v7"}, "dest": {"index": "products_v8"}}
# then: POST /_aliases with remove products_v7 / add products_v8 in one request
POST /_aliases
{"actions": [{"remove": {"index": "products_v7", "alias": "products"}},
             {"add":    {"index": "products_v8", "alias": "products"}}]}'''},
  {"step": "Operations: heap at half the RAM, ILM for the log indices, snapshots nightly, and a dashboard on rejections rather than on cluster colour",
   "code": r'''GET /_cat/thread_pool?v&h=node_name,name,active,queue,rejected
GET /_cat/allocation?v
GET /_cat/indices?v&h=index,pri,store.size,docs.count&s=store.size:desc | head
# alerts: rejected > 0 for 5 minutes, heap_used_percent > 85, unassigned_primary > 0'''},
 ],
 "failures": [
  {"what": "Colour facets went empty the afternoon a merchandiser changed the mapping",
   "why": "The field moved from keyword to text so partial colour matching would work. A text field has no doc_values, so the terms aggregation that built the facet had nothing to aggregate, and the change was applied to a live index by reindexing into a new one without re-running the facet tests.",
   "fix": "Keep the facet field as keyword and add a second text field for partial matching, or a keyword field produced by an analyzer. The durable fix is a query test suite run against every new index before the alias moves, with the facet counts compared to the database."},
  {"what": "Search went down for eleven minutes during a reindex, with the cluster green the whole time",
   "why": "The alias was removed and re-added in two separate requests. For the gap between them, the name products pointed at nothing, so every search got an index_not_found_exception. The cluster was healthy, the index was healthy, and the API was down.",
   "fix": "One _aliases request with both actions, which is atomic. Better, point the alias at the new index first and keep the old one as a fallback name, then remove it after a soak period. The alert that would have caught it was a search error rate on the API, not a cluster health check."},
  {"what": "p99 search latency doubled after a bulk backfill and stayed doubled for a day",
   "why": "The backfill ran with the default refresh interval, which produced thousands of small segments, and merges were still catching up. Every search had to visit far more segments than before, and the extra cost looked like a relevance problem because results were also slower to return.",
   "fix": "Set refresh_interval to -1 and replicas to 0 during a bulk load, then restore and force merge once. Watch segment count per shard as a first class metric, and schedule backfills away from peak traffic."}],
 "question": "Your alias swap worked and the cluster is green, but a merchandiser says the top result for one query is wrong. What do you change, and what do you refuse to change without a test?",
},
 {
  "title": "A log platform for forty services",
  "context": "An SRE team runs Elasticsearch as the place forty services send their logs. It is the opposite workload to product search: almost all writes, almost no scoring, and a retention problem that arrives every day at the same time. Data comes in through Filebeat and a few hand written shippers, lands in data streams, and is read through dashboards and ad hoc queries during incidents. The cluster is six nodes, split into hot and warm, and the number that matters is not relevance. It is bytes per day and how long a query can run before it takes the cluster down with it.",
  "flow": [
   {"step": "An ingest pipeline owns the shape of the document: the fields that matter are mapped, and everything else is flattened rather than guessed",
    "code": r'''PUT _ingest/pipeline/logs-common
 {"processors": [
   {"set": {"field": "@timestamp", "value": "{{{_ingest.timestamp}}}"}},
   {"remove": {"field": ["agent.ephemeral_id", "host.mac"], "ignore_missing": true}},
   {"json": {"field": "labels_json", "target_field": "labels", "ignore_failure": true}}]}

 # in the template: known fields typed, unknown ones flattened, nothing dynamic
 PUT _index_template/logs
 {"index_patterns": ["logs-*"], "data_stream": {},
  "template": {"mappings": {"dynamic": "strict",
    "properties": {"@timestamp": {"type": "date"}, "service": {"type": "keyword"},
      "level": {"type": "keyword"}, "message": {"type": "text"},
      "labels": {"type": "flattened"}}}}}'''},
   {"step": "Shippers write to a data stream, never to an index name they construct, so rollover is invisible to them",
    "code": r'''POST logs-generic-default/_doc
 {"@timestamp": "2026-12-28T10:14:02Z", "service": "checkout", "level": "error",
  "message": "payment gateway timeout", "labels": {"region": "ap-south-1"}}
 # the backing index is .ds-logs-generic-default-2026.12.28-000014 and nobody types that'''},
   {"step": "ILM is the retention policy, written before the first byte arrives, with the delete phase the part that is actually load bearing",
    "code": r'''PUT _ilm/policy/logs
 {"policy": {"phases": {
   "hot":  {"actions": {"rollover": {"max_primary_shard_size": "50gb", "max_age": "1d"}}},
   "warm": {"min_age": "2d",  "actions": {"forcemerge": {"max_num_segments": 1},
             "shrink": {"number_of_shards": 1}, "allocate": {"require": {"data": "warm"}}}},
   "delete": {"min_age": "30d", "actions": {"delete": {}}}}}}'''},
   {"step": "Hot and warm are different node roles, so a force merge on old data cannot take the write path with it",
    "code": r'''# hot nodes: fast disk, no forcemerge, rollover at 50GB
 # warm nodes: bigger disk, forcemerge and shrink run here
 GET /_cat/nodeattrs?v&h=node,attr,value | grep -E "data|box_type"
 # node-4 box_type warm
 # node-1 box_type hot'''},
   {"step": "Queries are shaped for the cluster: a time range always, filters not scoring, and no leading wildcard on a keyword field",
    "code": r'''GET /logs-*/_search
 {"size": 0, "track_total_hits": false,
  "query": {"bool": {"filter": [
    {"term": {"service": "checkout"}},
    {"range": {"@timestamp": {"gte": "now-1h"}}}]}},
  "aggs": {"errors": {"date_histogram": {"field": "@timestamp", "fixed_interval": "1m"},
           "aggs": {"levels": {"terms": {"field": "level"}}}}}}'''},
   {"step": "The numbers on the dashboard are capacity numbers: rejections, field count per index, shard size, and the age of the oldest backing index",
    "code": r'''GET /_cat/thread_pool/search?v&h=node_name,active,queue,rejected
 GET /_cat/indices/.ds-logs-*?v&h=index,pri,store.size,docs.count&s=store.size:desc | head -3
 GET /_cat/allocation?v
 # alerts: rejected > 0, store.size per shard > 60gb, index age > 2d in the hot tier'''},
  ],
  "failures": [
   {"what": "The cluster went yellow and every mapping update started timing out, after a service added one log line",
    "why": "A developer logged request headers as a JSON blob. Dynamic mapping turned each header name into a field, so one index gained 2,800 fields in a day. Every new field is a cluster state update, cluster state has to be broadcast to every node, and the cluster spent its time publishing mapping changes instead of serving writes.",
    "fix": "dynamic: strict on the template so an unknown field is rejected at ingest rather than mapped, a flattened field for anything that is genuinely free form, and an alert on the field count per index. Recovering the existing index means a reindex into a new data stream with the corrected template."},
   {"what": "Every tenant's dashboards timed out for twenty minutes during one customer's incident",
    "why": "One engineer ran a 90 day query with a leading wildcard on a text field and a terms aggregation, from a dashboard that auto-refreshed every ten seconds. The search thread pool queue filled, other tenants' requests were rejected, their clients retried, and the retries kept the queue full after the original query finished.",
    "fix": "Cap the time range in the dashboard, use a filter on a keyword field instead of a wildcard on text, and use async search for long reports so they do not hold a search slot. Add per-tenant concurrency limits at the API layer, and treat a rejection as a signal to shed load rather than to retry immediately."},
   {"what": "Writes to one dataset failed with no shard available, while the other datasets were fine",
    "why": "The ILM delete phase was configured with min_age 30d, which is measured from the rollover of the index it applies to, and one dataset had rolled over every few hours because its shards were small. The phase never arrived for the older indices, the hot nodes filled past the high watermark, and the new write index could not allocate a primary.",
    "fix": "Read _ilm/explain for the specific index instead of assuming the policy applied, fix the rollover size so shards are tens of gigabytes, and set the delete phase from rollover with a value that matches the retention the business actually agreed. Alert on disk usage per tier, not on cluster colour."}],
  "question": "A dashboard query took the search thread pool down for every tenant. Which layer would you fix first, the query, the dashboard, or the cluster, and what would you change so the next bad query is one tenant's problem?",
 },]

PROJECTS = [
 {"title": "Search over a real dataset with facets",
 "brief": "Index 50,000 rows you actually care about, products, movies, recipes or jobs, with an explicit mapping, then build a search page with filters, facets, sorting and a measured p95. The point is the mapping and the query shape, not the UI.",
 "time": "A weekend",
 "stack": "Elasticsearch 8 in docker, Python or Node client, a CSV of 50k rows, a load generator",
 "steps": [
  {"text": "Write the mapping before the first document, deciding for every field whether it is text, keyword, number or date.",
   "code": r'''PUT /items
{"settings": {"number_of_shards": 2, "number_of_replicas": 0},
 "mappings": {"properties": {
   "title": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
   "brand": {"type": "keyword"}, "price": {"type": "scaled_float", "scaling_factor": 100},
   "created": {"type": "date"}, "tags": {"type": "keyword"}}}}''',
   "lang": "bash"},
  {"text": "Bulk load with refresh off, and record the throughput you got.",
   "code": r'''PUT /items/_settings {"index": {"refresh_interval": "-1", "number_of_replicas": 0}}
python load.py --batch-bytes 8000000     # 50,000 docs in 4.1s, 12,195 docs/s
PUT /items/_settings {"index": {"refresh_interval": "1s", "number_of_replicas": 0}}''',
   "lang": "bash"},
  {"text": "Build the query with one scored clause and the rest as filters, plus the facets in the same request.",
   "code": r'''GET /items/_search
{"size": 20, "query": {"bool": {
   "must": [{"multi_match": {"query": "trail", "fields": ["title^2"]}}],
   "filter": [{"term": {"brand": "Acme"}}, {"range": {"price": {"lte": 5000}}}]}},
 "aggs": {"brands": {"terms": {"field": "brand", "size": 10}},
          "days": {"date_histogram": {"field": "created", "calendar_interval": "month"}}}}''',
   "lang": "bash"},
  {"text": "Measure it, including the wrong version, so the difference is a number rather than an opinion.",
   "code": r'''hey -n 5000 -c 20 'http://localhost:8000/search?q=trail&brand=Acme'
# query clause version: p95 62ms
# filter clause version: p95 18ms, and the second call hits the request cache''',
   "lang": "bash"}],
 "done": ["A mapping written by hand, with every field's type justified in the README",
          "A p95 for the search endpoint, and the same number for a version that scores everything",
          "Facet counts that match the database for the top ten buckets",
          "A test that asserts a term query on the keyword subfield returns the expected document"],
 "learn": "That search quality is decided by the mapping and the analyzer before any query is written, and that filter context is the cheapest performance win available."},
 {"title": "A zero-downtime reindex",
 "brief": "Change a field's type on a live index without a single failed search: build the new index, dual write, reindex, compare, swap an alias, then remove the old one. Run a load generator throughout and show zero errors.",
 "time": "An evening",
 "stack": "Elasticsearch, a script that writes and searches continuously, curl or a client",
 "steps": [
  {"text": "Start with an alias in front of the current index, because that is the only way the swap can be atomic.",
   "code": r'''PUT /items_v1 {"aliases": {"items": {}}, "mappings": {"properties": {"title": {"type": "text"}}}}
# every client queries items, never items_v1''',
   "lang": "bash"},
  {"text": "Create the new index with the corrected mapping and start writing to both.",
   "code": r'''PUT /items_v2 {"aliases": {"items": {}}, "mappings": {"properties": {
   "title": {"type": "text", "fields": {"raw": {"type": "keyword"}}},
   "sku": {"type": "keyword"}}}}
# the writer now indexes into items_v1 and items_v2''',
   "lang": "bash"},
  {"text": "Backfill the old data, then wait for the in-flight writes to catch up and compare counts.",
   "code": r'''POST /_reindex?wait_for_completion=false
{"source": {"index": "items_v1"}, "dest": {"index": "items_v2"}}
GET /_cat/count/items_v1?v
GET /_cat/count/items_v2?v     # must be equal before the swap''',
   "lang": "bash"},
  {"text": "Swap in one request, verify with a known query, then remove the old index.",
   "code": r'''POST /_aliases
{"actions": [{"remove": {"index": "items_v1", "alias": "items"}},
             {"add":    {"index": "items_v2", "alias": "items"}}]}
GET /items/_search {"query": {"term": {"sku": "sku-8812"}}}   # the known document
DELETE /items_v1''',
   "lang": "bash"}],
 "done": ["Zero failed searches while a load generator ran through the whole swap",
          "Equal document counts before the swap, and the reason the numbers can differ for a minute",
          "A rollback plan written down: swap the alias back and what state the two indices are in",
          "A note on how writes during the reindex were handled, which is the step everyone forgets"],
 "learn": "That an alias is what makes a mapping change survivable, and that the hard part is not the reindex but the writes that arrive while it runs."},
 {"title": "A log pipeline with ILM and a dashboard",
 "brief": "Ship nginx or application logs into daily indices with an ILM policy that rolls over, shrinks, force merges and deletes, then build one dashboard with a histogram and a top-N. This is the operations half of Elasticsearch, and the half that gets ignored until a disk fills.",
 "time": "Two evenings",
 "stack": "Elasticsearch, Kibana, Filebeat or a small shipper you write, docker compose",
 "steps": [
  {"text": "Create the ILM policy first, then the template that references it, then write.",
   "code": r'''PUT _ilm/policy/logs
{"policy": {"phases": {
  "hot": {"actions": {"rollover": {"max_primary_shard_size": "20gb", "max_age": "1d"}}},
  "warm": {"min_age": "3d", "actions": {"forcemerge": {"max_num_segments": 1}}},
  "delete": {"min_age": "14d", "actions": {"delete": {}}}}}}''',
   "lang": "bash"},
  {"text": "Ship logs into the write alias, not into a dated index name you construct yourself.",
   "code": r'''PUT /logs-2026.12.28-000001 {"aliases": {"logs-write": {"is_write_index": true}}}
POST /logs-write/_doc {"@timestamp": "2026-12-28T10:00:00Z", "status": 500, "path": "/checkout"}''',
   "lang": "bash"},
  {"text": "Watch the policy do its work, and confirm the index it rolled over to.",
   "code": r'''GET /logs-*/_ilm/explain?pretty
# "phase": "hot", "action": "rollover", "step": "check-rollover-ready"
GET /_cat/indices/logs-*?v&h=index,pri,store.size,docs.count''',
   "lang": "bash"},
  {"text": "Build the two panels that answer the only questions anyone asks: how many, and which paths.",
   "code": r'''GET /logs-*/_search
{"size": 0, "query": {"range": {"@timestamp": {"gte": "now-24h"}}},
 "aggs": {"per_hour": {"date_histogram": {"field": "@timestamp", "fixed_interval": "1h"}},
          "top_paths": {"terms": {"field": "path.keyword", "size": 10}},
          "errors": {"filter": {"range": {"status": {"gte": 500}}}}}}''',
   "lang": "bash"}],
 "done": ["An ILM policy visible in _ilm/explain, with a real rollover that happened on its own",
          "A dashboard with a histogram and a top ten that you can explain to someone else",
          "A note on what happens to the cluster when the delete phase is missing, with the disk numbers",
          "Snapshots configured for the indices that matter, and a restore tried once"],
 "learn": "That log search is a retention problem more than a query problem, and that ILM plus a write alias is the whole answer to it."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "system design",
 "system design", "practical", "debugging", "debugging", "system design",
]

DIAGRAMS = {"concept": {
 "Segments, refresh and the inverted index": {
  "svg": chain([
   {"t": "Bulk request", "s": "documents arrive at the coordinating node in one HTTP call", "f": "fails here: one document per request caps throughput at the round trip time"},
   {"t": "Primary shard", "s": "applies the document to memory and appends to the translog", "f": "fails here: the write queue is full and the node rejects with EsRejectedExecutionException"},
   {"t": "Translog on disk", "s": "fsynced every 5s, which is what makes an ack durable", "f": "fails here: power loss between syncs loses the last few seconds of acknowledged writes"},
   {"t": "Refresh, once a second", "s": "turns the in-memory buffer into a searchable segment", "f": "fails here: a write is not in results until the next refresh, so read-after-write tests fail"},
   {"t": "Segments on disk", "s": "immutable files, each with its own inverted index", "f": "fails here: thousands of small segments make every search visit more files than it should"},
   {"t": "Merge", "s": "combines segments in the background and drops deleted documents", "f": "fails here: merges compete for disk IO with the queries they are meant to speed up"},
  ]),
  "caption": "One document, six places it can go wrong, and the difference between durable, searchable and fast.",
  "steps": steps(
   ("Bulk request", "batches many documents into one HTTP call so the per-request overhead is paid once", "an NDJSON body, one action line per document", "indexing one document per request pays the network and coordination cost per document, which is why a load that starts at 4,000 a second is at 90 by the twentieth minute"),
   ("Primary shard", "receives the document because the id hashes to it, and owns the write", "a document in memory, plus a translog entry", "the write thread pool has a bounded queue, and when it fills the node rejects requests rather than buffering them, so a retry loop without backoff makes the rejection rate worse"),
   ("Translog on disk", "records the operation so a restart can replay what was not yet in a segment", "an fsynced append, every 5 seconds by default", "an acknowledged write can still be lost if the machine dies inside the sync interval, which is the trade every search engine makes for write throughput"),
   ("Refresh, once a second", "makes the buffer searchable by writing a new segment and opening it", "a new segment visible to searches", "a document indexed a moment ago is not in results yet, so a test that writes and immediately searches is flaky by design, and refresh_interval of 1ms would fix the test and destroy the cluster"),
   ("Segments on disk", "hold the inverted index and doc values that searches actually read", "immutable files, one per refresh", "an index refreshed thousands of times with no merge headroom accumulates segments, and search latency climbs with the file count rather than the document count"),
   ("Merge", "rewrites small segments into larger ones and physically removes deleted documents", "fewer, larger segments, and freed disk", "merges run in the background against the same disk that serves searches, so a bulk load and a merge storm together produce the latency spike nobody attributes to the load"),
  ),
 },
 "Shards, replicas and routing": {
  "svg": chain([
   {"t": "Client request", "s": "a search, or a get by id, to any node", "f": "fails here: the client sends every request to one node and calls the cluster slow"},
   {"t": "Coordinating node", "s": "parses the query and fans it out to one copy of each shard", "f": "fails here: too many shards means the fan-out costs more than the search"},
   {"t": "Routing", "s": "hash of the id picks the shard; a get touches exactly one", "f": "fails here: a custom routing key puts a hot customer on one shard"},
   {"t": "Primary shard", "s": "holds the authoritative copy and serves writes", "f": "fails here: the primary is unassigned and the cluster goes red, so writes fail"},
   {"t": "Replica shard", "s": "a second copy that serves reads and takes over on failure", "f": "fails here: replicas unassigned makes the cluster yellow and removes the failover"},
   {"t": "Merge and reply", "s": "the coordinator combines hits and aggregations from every shard", "f": "fails here: terms aggregations are approximate because each shard sends only its top buckets"},
  ]),
  "caption": "How one search becomes a fan-out, and the six places where the shard layout decides the answer.",
  "steps": steps(
   ("Client request", "sends a query to any node, which becomes the coordinator for that request", "an HTTP request with a query body", "a client pinned to one node turns that node into a bottleneck while the other two idle, and the fix is a client that round-robins or a load balancer in front"),
   ("Coordinating node", "parses the query, picks the shards to ask, and merges what comes back", "one sub-request per shard copy, with a preference for the local node", "an index with 60 shards on 3 nodes makes every query 60 sub-requests, so latency is set by the slowest shard and by the merge, not by the data size"),
   ("Routing", "hashes the document id to pick a shard, so a get by id is a single hop", "the shard id, computed from the id or the routing value", "a routing key chosen for locality, such as a large customer, sends all of that customer's writes to one shard and creates a hot spot the other shards cannot help with"),
   ("Primary shard", "owns the write, applies it, and replicates it before acknowledging", "an acknowledgement after the replicas respond, by default one", "a primary with no assignable node makes the cluster red, and red means writes to that index fail while searches return partial results from the shards that are up"),
   ("Replica shard", "serves read requests and becomes primary when the node holding the primary leaves", "a copy of the shard's segments, kept in sync by the primary", "with replicas unassigned the cluster is yellow: searches work, but there is no failover, and a single node loss turns yellow into red"),
   ("Merge and reply", "combines hits, scores and aggregation buckets from every shard into one response", "a sorted page of hits and a merged aggregation tree", "terms aggregations merge per-shard top buckets, so a brand that is not in any shard's top ten is missing from the facets, and doc_count_error_upper_bound is how the response tells you"),
  ),
 },
}}

VIDEOS = {
 "Segments, refresh and the inverted index": {
  "id": "iHHqnyThrqE", "title": "Inverted Index - The Data Structure Behind Search Engines",
  "channel": "Arpit Bhayani", "length": "14:44", "views": "56,234",
  "why": "Builds the inverted index from a list of documents and then explains why the lookup is a dictionary hit rather than a scan, which is the mental model the rest of this page assumes. The same channel's Redis internals videos cover the adjacent ideas.",
 },
 "Mapping: the schema you get whether you write it or not": {
  "id": "KBMTES9lMOM", "title": "Dynamic index mappings in Elasticsearch and OpenSearch",
  "channel": "George Bridgeman", "length": "4:28", "views": "7,671",
  "why": "Four minutes on what dynamic mapping guesses and why the guess is hard to undo, with the same behaviour shown in both engines. A small channel, and the only short video that treats the mapping as a decision rather than a formality.",
 },
 "Query and filter context: match, term, bool": {
  "id": "6F8BtXne41w", "title": "Elasticsearch: Complete Search Guide with Query DSL | ELK Stack Tutorial",
  "channel": "StackTrekker", "length": "13:47", "views": "1,691",
  "why": "Walks match, term and bool in order with the responses on screen, including the case where term returns nothing on an analysed field. Modest views, and it shows the query bodies rather than describing them.",
 },
 "Relevance: BM25 and the analyzer behind it": {
  "id": "TW9vHU1GpU4", "title": "A no nonsense intro to BM25",
  "channel": "Abhishek Thakur", "length": "15:45", "views": "13,950",
  "why": "Derives the scoring formula term by term with the numbers worked out, so idf, tf saturation and the length penalty stop being a black box. It is not Elasticsearch specific, which is why it pairs with the analyzer video instead of replacing it.",
 },
 "Shards, replicas and routing": {
  "id": "m6biQ3LlG9w", "title": "Elasticsearch Deep Dive: Architecture and System Design",
  "channel": "BuildStack", "length": "34:09", "views": "1,377",
  "why": "Draws the cluster, the shards, the replicas and the write path end to end, which is the part of the architecture that decides latency and failover. A small channel with under two thousand views, and the structure is worth the thirty four minutes.",
 },
 "Aggregations: buckets, metrics and the top ten lie": {
  "id": "iGKOdep1Iss", "title": "Beginner’s Crash Course to Elastic Stack - Part 4: Aggregations",
  "channel": "Official Elastic Community", "length": "51:34", "views": "79,764",
  "why": "From the Elastic team, with a real index and every aggregation type run in Kibana, including the metric sub-aggregations that make facets useful. Long, and the only one here that shows composite aggregation paging.",
 },
 "Writes: translog, refresh, merges, and optimistic concurrency": {
  "id": "PpX7J-G2PEo", "title": "Elasticsearch from the bottom up",
  "channel": "EuroPython 2014", "length": "36:54", "views": "232,839",
  "why": "The talk that explains segments, refresh, translog and merges from first principles, and it is still the clearest version of that story despite its age. The internals it describes are the ones still in use, so ignore the version numbers and keep the model.",
 },
 "Operating it: heap, ILM, snapshots and rejections": {
  "id": "xAgdHLsqKRI", "title": "Elasticsearch Administration: A Guide to Provisioning, Monitoring, Scaling, ILM & Snapshots",
  "channel": "Official Elastic Community", "length": "1:10:52", "views": "11,599",
  "why": "Covers the operational half in one sitting: heap sizing, thread pools, ILM phases and snapshot and restore, which is exactly the material that only shows up during an incident. Long, so watch the heap and ILM sections first.",
 },
}
