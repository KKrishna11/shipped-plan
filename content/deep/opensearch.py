from diagrams import chain, steps

PAGE = {
  'title': 'OpenSearch',
  'standfirst': 'OpenSearch is a search and analytics engine built around JSON documents, mappings, and distributed indexes. Learn how data is shaped, searched, grouped, and operated without treating a valid HTTP response as proof of a useful result.',
  'what': {
    'plain': 'OpenSearch stores JSON documents in indexes and builds search-oriented representations of their fields. Clients use a REST API to create mappings, ingest documents, run text and exact queries, and build aggregations. A cluster distributes shard copies across nodes. Dashboards provides a browser interface for exploring data and building saved views. This is not a relational database replacement: use the system of record for transactions and use OpenSearch as a search or analytics projection where that fits.',
    'picture': 'A product search request arrives with a phrase and price limit. The mapping decides how title text is analyzed and whether price is numeric. Query DSL combines relevance and exact constraints. Shards return candidates, the coordinating node combines them, and an aggregation supplies facets. The client sees only the final response, so mapping, indexing, query design, and operations all shape the experience.',
    'aside': 'Most search bugs start before the query: a field was mapped the wrong way, a bulk item failed, or the UI expects fresher data than the indexing pipeline provides.',
  },
  'why': {
    'problem': 'Search is useful only when it returns the right records quickly and explains the limits of its data. Developers need to know whether a miss comes from the query, mapping, ingest, routing, or stale source data.',
    'before': 'A database can answer exact queries over authoritative records, but a search experience often needs analyzed text, ranking, facets, and a projection built for retrieval. OpenSearch provides those search-oriented structures and APIs. It also adds distributed-system decisions: shard layout, replicas, mappings, reindexing, snapshots, and access control.',
    'aside': 'Learn the data path first. Knowing where a field is transformed is faster than guessing at the query.',
  },
  'concepts': [
    {
      'name': 'Cluster, nodes, shards, and replicas',
      'body': "A cluster is a group of OpenSearch nodes that share cluster state and can serve requests. An index is divided into primary shards when it is created. Each primary shard is a Lucene index with its own segments; a replica is a copy of a primary shard that can serve searches and can take over if a node is lost. The cluster manager coordinates metadata and shard placement, while data nodes hold shard copies and execute search or indexing work. This is a logical picture, not a promise that each shard gets its own machine. A single node can hold many shards, and too many small shards add coordination and memory overhead. Start by asking how large an index will become, how it will be queried, and what failure the replicas must cover. Observe the live allocation before changing settings. Cluster health is a summary, not a backup and not proof that every query is fast. Failure mode and diagnosis: a cluster can answer requests while one shard copy is unassigned or one node carries a disproportionate load. Compare node and shard allocation with the request's target index before changing shard counts. Separate a missing primary, which affects data availability, from a missing replica, which affects redundancy. Capture health and allocation before and after the change so the team knows whether it moved the cause or only changed the symptom. A node disappearing is different from a query that returns an empty set. Use health and shard allocation to determine whether the target primary is available, then test a known document ID. Keep a recovery note that says what data is expected on each index generation.",
      'code': r"""# Inspect before changing shard settings
export OS_URL="http://localhost:9200"
curl -sS "$OS_URL/_cluster/health?pretty"
curl -sS "$OS_URL/_cat/nodes?v"
curl -sS "$OS_URL/_cat/shards?v"

# A new index declares its shard layout at creation
curl -sS -X PUT "$OS_URL/catalog-v1" \
  -H 'content-type: application/json' \
  -d '{"settings":{"index":{"number_of_shards":1,"number_of_replicas":1}}}' 
""",
      'lang': 'bash',
    },
    {
      'name': 'Documents, mappings, and explicit field types',
      'body': 'A document is a JSON object stored under an index name and an identifier. A mapping tells OpenSearch how to index each field: a full-text field is analyzed into terms, while a keyword field keeps a value suitable for exact filters, sorting, and buckets. Numeric and date fields are typed so range queries and aggregations behave as expected. Dynamic mapping is convenient for a prototype, but the first value seen can decide a type that later values cannot satisfy. A date-like string can be interpreted as a date, and an unexpected object can create nested field paths. Define important fields before loading the stream, then keep an original source value in `_source` when you need to display it. A keyword subfield lets one logical string support both text search and exact matching. If the mapping has already been applied to stored documents, changing the template alone does not rewrite those documents. Build a new index and reindex when the field type must change. Failure mode and diagnosis: a field mapping can appear healthy until a new producer sends a different value shape. Keep one fixture for each upstream producer and test the first and later documents against the same mapping. When an item fails, read the item error and compare its source value with the mapping. Do not rebuild from an incomplete fixture, because that can hide the exact type conflict that will recur on the next feed. Templates apply when a new index is created, not retroactively to every existing index. Add a deployment check that reads the mapping of both the current index and the next generation. Catch a type conflict from the item error rather than guessing from the source JSON alone.',
      'code': r"""curl -sS -X PUT "$OS_URL/products-v1" \
  -H 'content-type: application/json' \
  -d '{
    "mappings": {"properties": {
      "sku": {"type":"keyword"},
      "title": {"type":"text", "fields":{"raw":{"type":"keyword"}}},
      "price": {"type":"scaled_float", "scaling_factor":100},
      "created_at": {"type":"date"}
    }}
  }'

curl -sS -X POST "$OS_URL/products-v1/_doc/SKU-42" \
  -H 'content-type: application/json' \
  -d '{"sku":"SKU-42","title":"Rain shell","price":49.95,"created_at":"2026-12-01"}' 
""",
      'lang': 'bash',
    },
    {
      'name': 'Analyzers, tokens, and text search',
      'body': 'An analyzer turns text into the terms that the index stores and the query compares. It usually has a character filter, a tokenizer, and token filters such as lowercasing. That means a search for a word is not a raw substring check. Punctuation, case, stemming, synonyms, and language all affect which terms meet. Test the analyzer against representative product names or documents before indexing a large collection. The Analyze API is a cheap way to see the exact tokens that a proposed analyzer emits. Keep a keyword field alongside analyzed text when exact filtering is needed. Query analysis should be compatible with index analysis, otherwise a query can emit terms that are never present. Analyzer changes generally require rebuilding the index, so version the index and move an alias after a verified reindex. Avoid assuming that one analyzer is right for titles, identifiers, descriptions, and multilingual text alike. Failure mode and diagnosis: an expected word returns no results even though `_source` contains it. Inspect the stored mapping and run the Analyze API on both a representative document value and the user query. Compare the emitted terms, punctuation handling, and language assumptions. If the analyzer is wrong, create a new index generation and test it before cutover. Changing the analyzer definition alone does not retroactively rebuild already indexed terms. Keep test text in the same language, punctuation, and identifier shape as the real source. An analyzer that works for a simple English phrase may not handle the actual catalog or event stream. A change should include a reindex plan and before-and-after query examples.',
      'code': r"""curl -sS -X POST "$OS_URL/_analyze" \
  -H 'content-type: application/json' \
  -d '{"analyzer":"standard","text":"Rain-shell, WATERPROOF!"}'

# Inspect a field mapping before choosing a query
curl -sS "$OS_URL/products-v1/_mapping?pretty"

# Keep an exact-match field for filters and aggregations
curl -sS "$OS_URL/products-v1/_search" -H 'content-type: application/json' -d \
  '{"query":{"term":{"title.raw":"Rain shell"}}}' 
""",
      'lang': 'bash',
    },
    {
      'name': 'Bulk ingestion, stable IDs, and refresh visibility',
      'body': 'The Bulk API accepts newline-delimited JSON. An action line declares an operation and target; an index or create operation is followed by a source line. The final newline matters because the parser consumes one JSON object per line. A single bulk request can partially fail, so a successful HTTP response does not mean every item succeeded. Inspect the top-level `errors` flag and each item result, then retry only safe failures. Stable document IDs make replay behavior explicit: using `index` with the same ID overwrites that document, while `create` rejects a duplicate ID. A refresh makes recent writes searchable, but setting refresh to every operation can reduce indexing efficiency. Design ingestion for bounded batches, backpressure, and visible per-item errors. Separate transport success from item success, and do not mark a source offset complete until the batch outcome is understood. Failure mode and diagnosis: the source offset advances, but a subset of a batch is missing. Preserve the full bulk response, count input actions, and compare it with per-item outcomes. Put failed items in a durable repair path before acknowledging the source. Replaying stable IDs should be safe for the chosen operation, and a test should kill the loader between send and checkpoint so the recovery behavior is visible. Bound each batch so a single bad source record does not create an unmanageable retry. Keep the original payload, item error, source offset, and retry count together. Make the repair path observable so a growing dead-letter queue becomes a signal to fix the producer or mapping.',
      'code': r"""cat > products.ndjson <<'EOF'
{"index":{"_index":"products-v1","_id":"SKU-43"}}
{"sku":"SKU-43","title":"Trail mug","price":18.50}
{"index":{"_index":"products-v1","_id":"SKU-44"}}
{"sku":"SKU-44","title":"Insulated bottle","price":31.00}
EOF
# The request body is NDJSON, with a trailing newline
curl -sS -X POST "$OS_URL/_bulk" \
  -H 'content-type: application/x-ndjson' --data-binary @products.ndjson
# Inspect item-level failures in the response before acknowledging the batch
""",
      'lang': 'bash',
    },
    {
      'name': 'Query DSL, relevance, and vector search',
      'body': 'The Query DSL is a JSON language for combining full-text search, exact constraints, and scoring. A `match` query analyzes user text and is the usual starting point for an analyzed text field. A `term` query compares an exact indexed value and is usually right for keyword, numeric, or boolean fields. In a `bool` query, `must` contributes to matching and score, `filter` constrains without scoring, `should` can express a preference, and `must_not` excludes. Put stable constraints such as status and price in filter context, then test text relevance using realistic queries and documents. Use a small `size` while inspecting results, and request only the fields the client needs. When an empty result is surprising, check the target index, field mapping, analyzer output, and query shape before loosening the filter. Query correctness is a user experience contract: a syntactically valid request can still rank the wrong documents. Vector retrieval adds a similarity signal over embeddings and has its own mapping, scoring, and evaluation choices. Keep it as a deliberate retrieval mode, test it with representative queries, and compare it with lexical results before blending signals. Failure mode and diagnosis: the query is valid but returns irrelevant or empty results. Start with one known document, test each bool clause separately, inspect the field mapping, and compare score changes with and without filters. Keep exact constraints out of analyzed text fields. For vector retrieval, evaluate representative query and document pairs separately before combining it with lexical relevance; do not assume a larger result size fixes a ranking problem. For a relevance change, compare a small ranked set against expected intent and keep the same test queries across revisions. For vector retrieval, evaluate its candidates separately before combining scores. A larger response size can hide recall problems without fixing which records rank first.',
      'code': r"""curl -sS -X POST "$OS_URL/products-v1/_search" \
  -H 'content-type: application/json' -d '{
    "size": 5,
    "query": {"bool": {
      "must": [{"match":{"title":"waterproof shell"}}],
      "filter": [{"range":{"price":{"lte":120}}}],
      "must_not": [{"term":{"status":"archived"}}]
    }},
    "_source": ["sku","title","price"]
  }' | jq '.hits.hits[] | {score:._score, source:._source}' 
""",
      'lang': 'bash',
    },
    {
      'name': 'Aggregations and dashboard facets',
      'body': 'An aggregation summarizes matching documents into buckets or metric values. A terms aggregation is the common basis for a facet, such as counts by brand, and metrics such as min, max, or average can describe a numeric field. The aggregation reads the indexed field representation, so a text field is usually not the right field for a terms bucket. Use its keyword subfield or define a separate keyword field. Keep the hit list small or empty when the page needs only facet counts. A top-N bucket response is not a complete enumeration of all distinct terms; if you need to walk a high-cardinality set, use a pagination strategy supported for that purpose rather than increasing a limit without bounds. A facet also needs a product decision: the filter that controls hits and the filter that controls facet counts can differ. Test both against a small fixture before building the storefront UI around them. Failure mode and diagnosis: a facet is empty or displays fragments instead of the intended label. Verify the target field is a keyword value, that the aggregation is nested under the correct query, and that matching documents actually contain the field. Use a small fixture with repeated and missing values, then compare the returned buckets with an independent count. A visible dashboard panel can still be wrong if its index pattern or time filter excludes the expected documents. A terms aggregation is a top-bucket summary, not a promise to enumerate every distinct value. Compare a small known fixture and use an appropriate pagination method when a complete walk is required. Do not build a filter panel around a count until the query scope is explicit.',
      'code': r"""curl -sS -X POST "$OS_URL/products-v1/_search" \
  -H 'content-type: application/json' -d '{
    "size": 0,
    "query": {"match":{"title":"rain shell"}},
    "aggs": {
      "brands": {"terms":{"field":"brand.raw"}},
      "price_range": {"stats":{"field":"price"}}
    }
  }' | jq '.aggregations' 
""",
      'lang': 'bash',
    },
    {
      'name': 'Aliases, snapshots, and safe cutovers',
      'body': "An alias is a stable name that points to one or more physical indexes. Applications can keep querying `products-live` while an operator builds `products-v2`, loads it, checks its mapping and query results, then changes the alias in one aliases request. This is a useful migration pattern because it separates application names from index generations. It does not remove the need to validate counts, representative queries, permissions, and write behavior before the cutover. A read alias and a write alias can be managed separately; a write alias should have an unambiguous target. If multiple indexes are behind an alias, the application must understand whether that is intentional. Keep the previous generation until rollback is no longer needed, and record the exact alias state before and after the switch. The same approach supports template-driven time-series indexes, where new indexes are created with consistent settings and mappings. A snapshot in a configured repository is a recovery artifact, not a restore drill. Practice restoring into an isolated target and verify expected data and aliases before treating recovery as ready. Failure mode and diagnosis: a cutover moves reads but leaves writes on the old index, or a snapshot cannot be restored as expected. Record current alias membership and its write target before migration. Validate destination counts and queries, move intended aliases in one explicit request, and keep the prior index until rollback is no longer needed. Restore a snapshot into an isolated target and verify data and access separately; a successful snapshot job does not prove a recovery drill. Record the alias state before reindex and test which alias receives writes. A snapshot restore may not recreate all cluster security settings or role mappings; treat access verification as a separate recovery step. Keep the prior index until the application has passed the new generation's smoke tests.",
      'code': r"""# Create a read alias for the current generation
curl -sS -X POST "$OS_URL/_aliases" -H 'content-type: application/json' -d '{
  "actions":[{"add":{"index":"products-v1","alias":"products-live"}}]
}'

# After reindex and checks, move the alias in one request
curl -sS -X POST "$OS_URL/_aliases" -H 'content-type: application/json' -d '{
  "actions":[
    {"remove":{"index":"products-v1","alias":"products-live"}},
    {"add":{"index":"products-v2","alias":"products-live"}}
  ]
}' 

# Snapshot and restore must be exercised in a test target
curl -sS "$OS_URL/_snapshot/catalog-repo/_all?pretty"
# Restore only into an isolated cluster, then compare expected counts
""",
      'lang': 'bash',
    },
    {
      'name': 'Dashboards, cluster metrics, and day-two operations',
      'body': 'OpenSearch Dashboards is the browser interface for inspecting data, building visualizations, and saving views. An index pattern tells the UI which indexes to browse; it is not a substitute for a mapping or an access policy. For operations, monitor cluster and shard health, indexing rejections, query latency, storage, and JVM pressure together. Diagnose a symptom before raising shard counts or changing caches. A high CPU signal can come from query shape, shard distribution, merges, or workload changes, so capture the affected request and compare one change at a time. A green status or successful snapshot does not prove every query is fast or a recovery will work. Keep credentials and access decisions outside dashboard links and sample code. Failure mode and diagnosis: a dashboard shows a high CPU alert but the team changes shard settings without identifying the cause. Capture the same time window for query latency, node pressure, shard distribution, and indexing or search rejections. Reproduce the expensive request and change one cause at a time. Verify the index pattern, timestamp field, and access context in Dashboards before interpreting an empty or stale panel as a cluster failure. Use dashboards to answer a question such as which query or shard is slow, then corroborate it with API results and node metrics. A panel can be stale, filtered, or permission-limited. Check its index pattern and time range before changing cluster settings based on a visual alone.',
      'code': r"""# Inspect operational state before changing settings
curl -sS "$OS_URL/_cluster/health?pretty"
curl -sS "$OS_URL/_cat/nodes?v"
curl -sS "$OS_URL/_cat/indices?v"

# In Dashboards, test the index pattern and timestamp field first
""",
      'lang': 'bash',
    },
  ],
  'worked': [
    {
      'title': 'A new catalog field is mapped with the wrong type',
      'problem': 'A product feed starts indexing normally, then an update fails because one producer sent a string where another sent a number. The query page also cannot sort that field consistently.',
      'steps': [
        {
          'text': 'Inspect the mapping and a failed item first. Do not delete the index or silently coerce every source value before learning which producer changed the field.',
          'code': r"""curl -sS "$OS_URL/products-v1/_mapping?pretty"
curl -sS "$OS_URL/products-v1/_doc/SKU-44?pretty"
""",
          'lang': 'bash',
        },
        {
          'text': 'Compare the source payloads and pick the intended business type. Keep raw identifiers as keywords; use numeric types only for values on which arithmetic or numeric ranges are meaningful.',
          'code': "jq -r '.sku, .price, .updated_at' sample-product.json",
          'lang': 'bash',
        },
        {
          'text': 'Create a versioned index with an explicit mapping, then reindex and run representative query and sort tests before moving the application alias.',
          'code': r"""curl -sS -X PUT "$OS_URL/products-v2" -H 'content-type: application/json' -d @mapping.json
curl -sS -X POST "$OS_URL/_reindex" -H 'content-type: application/json' -d '{"source":{"index":"products-v1"},"dest":{"index":"products-v2"}}'
""",
          'lang': 'bash',
        },
        {
          'text': 'Count source and destination documents, test exact filters and full-text queries, then switch the alias. Keep the old index until the rollback window has passed.',
          'code': r"""curl -sS "$OS_URL/products-v2/_count"
curl -sS -X POST "$OS_URL/products-v2/_search" -H 'content-type: application/json' -d @smoke-query.json
""",
          'lang': 'bash',
        },
      ],
    },
    {
      'title': 'The bulk request is HTTP-successful but some rows are missing',
      'problem': 'A batch sender treats a successful HTTP status as success. A later reconciliation finds a few documents absent because individual operations failed.',
      'steps': [
        {
          'text': "Check the bulk response's `errors` field and item results. Bulk success is per item, not an all-or-nothing transaction.",
          'code': r"""curl -sS -X POST "$OS_URL/_bulk" -H 'content-type: application/x-ndjson' --data-binary @batch.ndjson | tee response.json
jq '{errors, failed: [.items[] | to_entries[] | select(.value.error)]}' response.json
""",
          'lang': 'bash',
        },
        {
          'text': 'Use stable IDs and make the source checkpoint explicit. Retry only items whose failure is safe to retry, with bounded exponential backoff for transient rejection.',
          'code': 'jq -r \'.items[] | to_entries[] | select(.value.error) | .key + " " + .value._id\' response.json',
          'lang': 'bash',
        },
        {
          'text': 'Acknowledge the input offset only after every item is either indexed or recorded for repair. Alert on repeated failures instead of dropping the batch.',
          'code': r"""# Pseudocode: advance_checkpoint only after success or durable dead-letter write
if failed_items: write_dead_letter(failed_items)
if all_items_accounted_for: advance_checkpoint()
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A mapping migration needs a reversible cutover',
      'problem': 'Search relevance and sorting both need a field change. Existing documents cannot be fixed by editing an index template, so the migration needs a new index generation.',
      'steps': [
        {
          'text': 'Create the new index from an explicit mapping and a versioned template where future indexes need the same shape.',
          'code': r"""curl -sS -X PUT "$OS_URL/_index_template/products-v2" -H 'content-type: application/json' -d @template.json
curl -sS -X PUT "$OS_URL/products-v2"
""",
          'lang': 'bash',
        },
        {
          'text': 'Reindex while keeping the live alias on the old index. Check document counts, required fields, a sample of source records, and the exact queries the product uses.',
          'code': 'curl -sS -X POST "$OS_URL/_reindex?wait_for_completion=true" -H \'content-type: application/json\' -d \'{"source":{"index":"products-v1"},"dest":{"index":"products-v2"}}\'',
          'lang': 'bash',
        },
        {
          'text': 'Switch the alias only after checks pass, record the old target, and keep a rollback step that returns the alias to that target.',
          'code': r"""curl -sS "$OS_URL/_alias/products-live?pretty"
# Move the alias atomically, then run the same smoke queries again
""",
          'lang': 'bash',
        },
      ],
    },
    {
      'title': 'A write succeeds but the next search looks stale',
      'problem': 'A client creates a record and immediately searches for it. The write response is successful, but the follow-up query does not return the new document, so the team starts changing the mapping.',
      'steps': [
        {
          'text': 'Confirm the write target, stable document ID, and response before changing the mapping.',
          'code': r"""GET /products-live/_doc/SKU-44
GET /_alias/products-live?pretty
""",
          'lang': 'bash',
        },
        {
          'text': 'Check the query target and current refresh behavior. Separate an indexing delay from a query or alias mistake.',
          'code': r"""GET /products-live/_search
{"query":{"term":{"sku":"SKU-44"}}}
""",
          'lang': 'json',
        },
        {
          'text': 'Choose an explicit read-after-write behavior for the user flow and measure its effect. Avoid forced refresh on every bulk operation.',
          'code': r"""# Test the chosen refresh strategy with a known ID and representative write volume
# Verify both the write response and the next query result
""",
          'lang': 'text',
        },
        {
          'text': 'Add an integration test for the write and search path so a future alias or refresh change is caught.',
          'code': r"""assert create_product(product).ok
assert search_by_sku(product.sku).contains(product.sku)
""",
          'lang': 'python',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Using a term query on analyzed text',
      'wrong': '{"query":{"term":{"title":"rain shell"}}}',
      'right': '{"query":{"match":{"title":"rain shell"}}}',
      'why': 'The term query looks for an exact indexed term and does not run the full-text analysis that a match query uses. The request can be valid and return no hits. Check the field mapping and inspect analyzer output, then use match for analyzed text and term for keyword fields. Catch it with a fixture that tests the same phrase through the actual field mapping, then compare the Analyze API output with the query terms. A dashboard screenshot alone cannot show whether the request used the right field.',
    },
    {
      'title': 'Letting the first event define a production mapping',
      'wrong': 'curl -X PUT "$OS_URL/events/_doc/1" -d \'{"amount":"unknown"}\'',
      'right': 'Create an explicit mapping first, validate source types, and route invalid records to a repair path.',
      'why': 'Dynamic mapping can infer a type from early data. A later event that treats the same field as another type can be rejected or behave unlike the client expects. Catch it with a representative fixture and a mapping assertion before bulk ingest. Catch it by indexing one representative document from every producer and asserting the mapping before the full load. Save the exact failed item so the team can reproduce the type conflict.',
    },
    {
      'title': 'Treating bulk HTTP success as item success',
      'wrong': 'if response.status_code == 200: mark_batch_done()',
      'right': 'Check the top-level errors flag and every action result, then retry or durably record failed items.',
      'why': 'The bulk endpoint reports item-level outcomes. A 200 response can contain failed actions. A missing check silently drops documents. Add a test with one bad item and assert the source checkpoint does not advance until every item is accounted for. Catch it by recording expected tokens for a small set of real titles, then running the Analyze API when results diverge. Keep the input examples with the mapping change.',
    },
    {
      'title': 'Increasing shards to fix every slow query',
      'wrong': 'PUT /products-v1/_settings {"index.number_of_shards": 24}',
      'right': 'Profile the slow query, inspect shard sizes and node pressure, then change one cause at a time.',
      'why': 'Shard count is an architectural choice and too many small shards add overhead. A slow query may come from an unselective clause, expensive aggregation, skewed data, or storage pressure. Capture a baseline and compare the same query after one bounded change. Catch it with a test response containing one intentional invalid item. Assert that the loader writes that item to repair storage and does not advance the input checkpoint silently.',
    },
    {
      'title': 'Assuming a snapshot means restore is proven',
      'wrong': 'The scheduled snapshot says SUCCESS, so recovery is finished.',
      'right': 'Restore into an isolated cluster and verify expected documents, aliases, and access behavior.',
      'why': 'A snapshot job only establishes that a snapshot operation completed. Restore rules, repository permissions, system indexes, and the target cluster can still cause trouble. Exercise the recovery path and record what is not included. Catch it by capturing the exact request, shard distribution, and same-window latency before any setting change. A change is accepted only when the same workload improves and result quality is unchanged.',
    },
  ],
  'interview': [
    {
      'q': 'What is the difference between an index, a document, and a shard?',
      'a': "An index is a logical collection with settings and a mapping. A document is a JSON record in that collection. A shard is a Lucene index that holds part of an index's documents and can be placed on a node. Primaries are the original shard copies; replicas are copies used for redundancy and search capacity.",
    },
    {
      'q': 'When do you use `text` and when do you use `keyword`?',
      'a': "Use text when the input should be analyzed for full-text search. Use keyword for exact matching, sorting, and terms buckets. A multi-field can preserve both use cases for one source string. Confirm the mapping instead of inferring from a field's name.",
    },
    {
      'q': 'Why can dynamic mapping cause a later indexing error?',
      'a': "The first observed value can determine the field's type. Later documents with incompatible values may be rejected or indexed in an unexpected way. Define important mappings before ingestion, validate payloads at the edge, and test mixed producer examples.",
    },
    {
      'q': 'What does the Bulk API optimize, and what must the caller still check?',
      'a': "It groups operations into NDJSON to reduce request overhead. The caller still checks the `errors` flag and each item's status. A top-level HTTP success is not an all-items transaction. Design retries and checkpointing around item-level outcomes.",
    },
    {
      'q': 'How do `match` and `term` differ?',
      'a': '`match` analyzes query text for full-text search. `term` looks for an exact indexed term and is commonly used on keyword, numeric, or boolean fields. A term on analyzed text often surprises people because it bypasses the analysis they expected.',
    },
    {
      'q': 'How do filter and must clauses differ in a bool query?',
      'a': 'Both can constrain which documents match. `must` participates in relevance scoring; `filter` is a yes-or-no condition that is not scored. Put stable exact constraints in filter context and full-text relevance clauses in must or should where the product needs scoring.',
    },
    {
      'q': 'Why should a facet use a keyword field?',
      'a': 'A terms bucket groups exact indexed values. An analyzed text field is split into tokens, which changes the bucket meaning. Use a keyword field or a keyword subfield and test the returned buckets against known documents.',
    },
    {
      'q': 'How can an alias make a mapping migration safer?',
      'a': 'Build and validate a new index generation while clients keep using a stable alias. Then remove the alias from the old index and add it to the new index in one aliases request. Keep the previous index until rollback is no longer needed.',
    },
    {
      'q': 'What does a snapshot protect, and what does it not prove?',
      'a': 'A snapshot is a backup artifact in a configured repository. Its completion does not prove that a restore will meet recovery needs. Restore it into a test target and check the data, aliases, plugin or security settings that matter.',
    },
    {
      'q': 'A query suddenly returns zero results. What do you inspect first?',
      'a': 'Check that the request targets the expected index or alias, inspect the field mapping, verify the analyzer output, and simplify the query. Then test each bool clause independently and compare with a known document. Do not remove filters before understanding their intended contract.',
    },
  ],
  'practice': [
    {
      'task': 'Create a product index with explicit mappings, index a small fixture, and implement a search request with text matching, exact filters, and a brand facet.',
      'good': 'The mapping distinguishes analyzed and exact fields; the fixture covers mixed case and a punctuation example; the query uses match for text and filter for exact constraints; the facet returns only expected brand values; a test documents one result that should not match.',
    },
    {
      'task': 'Build a bulk loader that reads newline-delimited records, uses stable IDs, reports per-item failures, and resumes without losing a source record.',
      'good': 'A deliberately invalid row appears in a durable error report; successful rows can be replayed without duplication; the checkpoint moves only when every input row is indexed or recorded for repair; a test verifies final counts.',
    },
    {
      'task': 'Reindex a test catalog into a new mapping, switch an alias, and show how you would roll back.',
      'good': 'The old index remains intact; before and after counts and smoke-query outputs are recorded; the alias transition is a single request; the rollback target is written down and tested in a non-production environment. This example follows a write that succeeds but is not visible in a search immediately. First check whether the index refresh interval explains the delay and whether the request wrote to the index or alias the search reads. For a user flow that needs read-after-write behavior, choose and test an explicit refresh strategy instead of forcing refresh on every bulk item. Confirm the write result and follow-up query against a known ID. Use this diagnostic sequence when an index has slow search and an engineer proposes a shard-count change. Capture the exact request and target index, compare latency and node metrics during the same workload, and inspect shard sizes and allocation. Run a representative query with profiling only in a controlled test because profiling adds overhead. State one hypothesis, change one variable, and compare the same fixture or load profile. A second practice case can test alias safety: deliberately leave one test client pointed at the physical index, move the alias, and see which client fails. The acceptance condition is that all intended clients use the alias, counts match before and after, and rollback restores the original target. The goal is to discover an untracked dependency before a production cutover.',
    },
  ],
  'next': [
    ('Search API', 'https://docs.opensearch.org/latest/api-reference/search-apis/search/'),
    ('Bulk API', 'https://docs.opensearch.org/latest/api-reference/document-apis/bulk/'),
    ('Index templates', 'https://docs.opensearch.org/latest/im-plugin/index-templates/'),
    ('Index aliases', 'https://docs.opensearch.org/latest/im-plugin/index-alias/'),
    ('Snapshot and restore', 'https://docs.opensearch.org/latest/tuning-your-cluster/availability-and-recovery/snapshots/snapshot-restore/'),
    ('OpenSearch mappings', 'https://docs.opensearch.org/latest/mappings/'),
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: retail catalog search',
    'context': 'This is an illustrative design exercise, not a report about a named retailer. A commerce team has product documents from several systems and needs title search, exact SKU lookup, price filtering, and brand facets. Treat the index as a search projection of the commerce database, not as the authority for inventory or order state.',
    'flow': [
      {
        'step': 'Define a versioned product mapping and record which source system owns each field.',
        'code': r"""PUT products-v1
{"mappings":{"properties":{"sku":{"type":"keyword"},"title":{"type":"text","fields":{"raw":{"type":"keyword"}}},"price":{"type":"scaled_float","scaling_factor":100}}}}
""",
      },
      {
        'step': 'Ingest with stable identifiers and inspect every bulk item result before acknowledging the feed offset.',
        'code': r"""POST _bulk
{"index":{"_index":"products-v1","_id":"SKU-1"}}
{"sku":"SKU-1","title":"Rain shell","price":49.95}
""",
      },
      {
        'step': 'Translate user input into text clauses and exact filters, then test results and facet counts against a small expected fixture.',
        'code': '{"query":{"bool":{"must":[{"match":{"title":"rain shell"}}],"filter":[{"range":{"price":{"lte":100}}}]}},"aggs":{"brands":{"terms":{"field":"brand.raw"}}}}',
      },
      {
        'step': 'Reindex behind a new generation and move a stable alias only after the client smoke tests pass.',
        'code': r"""GET /_alias/products-live
POST /_aliases  # add new target and remove old target in one request
""",
      },
    ],
    'failures': [
      {
        'what': 'The feed accepts a document but the new value cannot be indexed.',
        'why': 'A producer changed a field type or added an unexpected object path.',
        'fix': 'Validate at the ingest boundary, inspect the mapping and item error, quarantine the bad source record, and use a versioned mapping migration if the schema truly changed.',
      },
      {
        'what': 'A facet shows tokens rather than brand names.',
        'why': 'The aggregation targets analyzed text instead of an exact-value field.',
        'fix': 'Aggregate on a keyword field, compare against a small known fixture, and document whether the UI filters hits or only changes facet counts.',
      },
      {
        'what': 'The catalog search page becomes stale after a feed backlog.',
        'why': 'The search projection and source-of-truth system are updated at different times.',
        'fix': 'Expose freshness and ingest lag, make replay idempotent, and send users to the authoritative system for inventory or checkout decisions.',
      },
    ],
    'question': 'Which records are authoritative, and what consistency delay can the search page safely show without misleading a shopper?',
  },
  {
    'title': 'Sector deployment pattern: service operations telemetry',
    'context': 'This illustrative pattern uses application logs and metrics for a digital service team. It does not assert a named organization or a fixed workload. The team needs searchable events for incident diagnosis while keeping retention, access, and restore decisions separate from dashboard convenience.',
    'flow': [
      {
        'step': 'Choose an event schema and index template before the first daily or service-specific index is created.',
        'code': r"""PUT _index_template/service-events
{"index_patterns":["service-events-*"],"template":{"mappings":{"properties":{"@timestamp":{"type":"date"},"service":{"type":"keyword"},"level":{"type":"keyword"},"message":{"type":"text"}}}}}
""",
      },
      {
        'step': 'Send bounded batches through an ingest pipeline and alert on item errors, queue growth, and stale data.',
        'code': r"""GET /_cat/indices/service-events-*?v
GET /_cluster/health?pretty
""",
      },
      {
        'step': 'Build a dashboard from explicit index patterns and access rules; save a query that supports one concrete incident question.',
        'code': r"""GET /service-events-*/_search
{"size":10,"query":{"bool":{"filter":[{"term":{"service":"checkout"}}]}}}
""",
      },
      {
        'step': 'Test snapshot restore in an isolated cluster and verify data, aliases, and access settings before calling recovery ready.',
        'code': r"""GET /_snapshot/service-repo/_all?pretty
# Restore into a test target, then compare expected counts and permissions
""",
      },
    ],
    'failures': [
      {
        'what': 'A dashboard is empty after a retention or naming change.',
        'why': 'The saved index pattern no longer resolves to the intended index set.',
        'fix': 'Check the pattern and timestamp field in a test space, then update and review the saved dashboard before changing an operator workflow.',
      },
      {
        'what': 'A recovery drill restores data but changes the access behavior.',
        'why': "The snapshot and the target cluster's security configuration are separate concerns.",
        'fix': 'Use a restricted test cluster, review roles and mappings explicitly, and verify the least-privilege outcome before restoring to a shared environment.',
      },
      {
        'what': 'Operations responds to high CPU by changing settings without a baseline.',
        'why': 'A symptom can come from query shape, shard distribution, merges, or workload changes.',
        'fix': 'Capture the affected query and node metrics, identify the source, change one variable, and compare the same workload.',
      },
    ],
    'question': 'Which incident decisions depend on searchable logs, and how will the team prove that retention and restore behavior are adequate?',
  },
]

PROJECTS = [
  {
    'title': 'Catalog search with honest facets',
    'brief': 'Build a small product search projection with explicit mappings, a bulk loader, text search, exact filters, a brand facet, and a test that catches an incorrect mapping.',
    'time': 'One weekend',
    'stack': 'OpenSearch, curl or Python requests, a small JSON product fixture, pytest or equivalent',
    'steps': [
      {
        'text': 'Create the mapping and a fixture with varied titles, exact SKUs, and numeric prices.',
        'code': r"""PUT products-v1
{"mappings":{"properties":{"sku":{"type":"keyword"},"title":{"type":"text","fields":{"raw":{"type":"keyword"}}},"price":{"type":"float"},"brand":{"type":"keyword"}}}}
""",
        'lang': 'json',
      },
      {
        'text': 'Load with stable IDs and assert the bulk response has no failed items.',
        'code': r"""POST _bulk
{"index":{"_index":"products-v1","_id":"SKU-1"}}
{"sku":"SKU-1","title":"Rain shell","brand":"North","price":49.95}
""",
        'lang': 'json',
      },
      {
        'text': 'Write a query with match, a numeric filter, and a facet. Keep the hit list separate from the aggregation result.',
        'code': '{"size":5,"query":{"bool":{"must":[{"match":{"title":"rain shell"}}],"filter":[{"range":{"price":{"lte":100}}}]}},"aggs":{"brands":{"terms":{"field":"brand"}}}}',
        'lang': 'json',
      },
      {
        'text': 'Add a test that fails if a title filter uses the wrong field type or the query returns an unexpected brand.',
        'code': r"""# Fixture tests should assert exact expected IDs and bucket keys
# Include punctuation, capitalization, and a missing optional field
""",
        'lang': 'text',
      },
    ],
    'done': [
      'Mapping defines exact and analyzed uses separately.',
      'Bulk loader reports each failed item and can replay stable IDs.',
      'Text query, price filter, and facet return the expected fixture.',
      'A deliberate bad mapping or item makes a test fail.',
    ],
    'learn': "Search features depend on field design and test data. A visible green response is not evidence that the query matches the product's intent.",
  },
  {
    'title': 'Replayable event ingestion',
    'brief': 'Build a small log or event loader that sends bounded batches, reports item failures, and resumes from a durable checkpoint without duplicating records.',
    'time': 'A weekend',
    'stack': 'OpenSearch, Python, NDJSON, a local event file',
    'steps': [
      {
        'text': 'Choose a stable event identifier and validate required fields before sending.',
        'code': r"""record_id = event['event_id']
assert event['timestamp'] and event['service']
""",
        'lang': 'python',
      },
      {
        'text': 'Generate NDJSON action and source lines with a trailing newline.',
        'code': r"""lines.append(json.dumps({'index': {'_index': index, '_id': record_id}}))
lines.append(json.dumps(event))
body = '\n'.join(lines) + '\n'
""",
        'lang': 'python',
      },
      {
        'text': 'Read the item-level response and keep failed rows for repair.',
        'code': r"""result = response.json()
failures = [item for item in result['items'] if any(op.get('error') for op in item.values())]
if failures: write_dead_letter(failures)
""",
        'lang': 'python',
      },
      {
        'text': 'Advance the source checkpoint only after all inputs are indexed or durably recorded for repair.',
        'code': r"""if success_count + dead_letter_count == input_count:
    save_checkpoint(next_offset)
""",
        'lang': 'python',
      },
    ],
    'done': [
      'Replaying the same batch does not create duplicate event IDs.',
      'One malformed item is visible in a repair queue.',
      'The checkpoint does not move before all rows are accounted for.',
      'A test verifies recovery after a simulated process stop.',
    ],
    'learn': 'Ingestion is a reliability contract between a source and a search projection. Stable IDs and per-item outcomes make retries explainable.',
  },
  {
    'title': 'Zero-downtime mapping migration',
    'brief': 'Create a new index generation with a changed field, reindex a fixture, validate queries, move an alias, and exercise rollback in a test cluster.',
    'time': 'One weekend',
    'stack': 'OpenSearch, Python or curl, fixture data, a test environment',
    'steps': [
      {
        'text': 'Create v2 with the desired mapping and keep the live alias on v1.',
        'code': r"""PUT products-v2
{"mappings":{"properties":{"title":{"type":"text","fields":{"raw":{"type":"keyword"}}}}}}
""",
        'lang': 'json',
      },
      {
        'text': 'Reindex and compare counts, required fields, and the key search queries.',
        'code': r"""POST _reindex
{"source":{"index":"products-v1"},"dest":{"index":"products-v2"}}
""",
        'lang': 'json',
      },
      {
        'text': 'Move alias targets together in one aliases request after checks pass.',
        'code': r"""POST _aliases
{"actions":[{"remove":{"index":"products-v1","alias":"products-live"}},{"add":{"index":"products-v2","alias":"products-live"}}]}
""",
        'lang': 'json',
      },
      {
        'text': 'Record the old alias target and switch it back in a test if smoke queries fail.',
        'code': r"""GET /_alias/products-live?pretty
# Verify document counts and query results before deleting the old index
""",
        'lang': 'bash',
      },
    ],
    'done': [
      'v2 mapping and data are checked before cutover.',
      'Alias change is atomic and the old index remains available.',
      'Smoke queries are run before and after the change.',
      'Rollback is exercised outside production.',
    ],
    'learn': 'Aliases separate application names from index generations. A migration is not complete until data, behavior, and rollback are checked.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'debugging',
  'system design',
  'practical',
  'debugging',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Cluster, nodes, shards, and replicas': {
      "svg": chain([
          {
            't': 'Client request',
            's': 'uses an index or alias name',
            'f': 'fails when the alias points to the wrong generation',
          },
          {
            't': 'Cluster state',
            's': 'resolves index metadata and shard routing',
            'f': 'fails when the cluster cannot agree on current state',
          },
          {
            't': 'Primary shard',
            's': 'owns the authoritative indexed copy',
            'f': 'fails when an unassigned primary removes access to that slice',
          },
          {
            't': 'Replica shard',
            's': 'copies data and may serve a search',
            'f': 'fails when replicas are not placed across intended failure domains',
          },
          {
            't': 'Result merge',
            's': 'combines shard responses for the client',
            'f': 'fails when one slow shard dominates the whole request',
          },
        ]),
      "caption": 'A request resolves through cluster metadata to shard copies; replicas protect availability and can serve searches.',
      "steps": steps(*(('Client request', 'The caller uses a stable index or alias name, not a node-specific shard address.', 'The client only knows its endpoint and query.', 'A stale alias can make the request hit an unintended index.'), ('Cluster state', 'The cluster resolves the index metadata and routes the request to shard copies.', 'Routing table and index metadata guide execution.', 'An unhealthy manager path or stale metadata can delay or reject work.'), ('Primary shard', 'Each primary owns a subset of the index documents.', 'Query runs on relevant primary or replica copies.', 'Loss of an unassigned primary can make that document slice unavailable.'), ('Replica shard', 'Replica copies can increase read capacity and support failover.', 'A replica is a copy, not a substitute for a tested backup.', 'Placing all copies in one failure domain defeats the intended protection.'), ('Result merge', 'The coordinating node combines shard results and returns the response.', 'The slowest relevant shard can affect overall latency.', 'Large scatter-gather queries can make an apparently small request expensive.'))),
    },
    'Documents, mappings, and explicit field types': {
      "svg": chain([
          {
            't': 'Source JSON',
            's': 'contains business values and stable identifiers',
            'f': "fails when producers disagree on one field's type",
          },
          {
            't': 'Mapping',
            's': 'assigns type and indexing behavior',
            'f': 'fails when dynamic inference freezes an unintended type',
          },
          {
            't': 'Analyzer',
            's': 'turns text into terms for matching',
            'f': 'fails when tokenization differs from query assumptions',
          },
          {
            't': 'Inverted index',
            's': 'stores searchable terms and field values',
            'f': 'fails when an exact facet targets analyzed text',
          },
          {
            't': 'Query result',
            's': 'matches, scores, filters, or buckets fields',
            'f': 'fails when a valid query uses the wrong field',
          },
        ]),
      "caption": 'A source value passes through a mapping and analyzer before a query can match or aggregate it correctly.',
      "steps": steps(*(('Source JSON', 'The document is a JSON record sent to an index.', 'Stable ID and validated values make replay and updates understandable.', 'Mixed producer formats can send incompatible values for one field.'), ('Mapping', 'The mapping tells OpenSearch the type and indexing behavior of a field.', 'A keyword and a text multi-field can serve exact and full-text uses.', 'Changing a template does not rewrite documents already indexed.'), ('Analyzer', 'Text analysis emits terms that search queries compare.', 'The Analyze API lets you inspect tokens before loading a large set.', 'A user query can emit terms that the stored text never produced.'), ('Inverted index', 'The indexed terms and field values make search and aggregation possible.', 'The index holds a search representation alongside source JSON.', 'A facet can return tokens instead of the intended exact value.'), ('Query result', 'The query uses the field representation created by mapping and analysis.', 'Use match for analyzed text and exact filters on keyword fields.', 'A syntactically valid query can still express the wrong product behavior.'))),
    },
  },
}

VIDEOS = {
  'Cluster, nodes, shards, and replicas': {
    'id': 'F5Fxb6Z6wec',
    'title': 'Managing Over 1,000 OpenSearch Clusters in a Private Cloud - Sun Ro Lee, LINE',
    'channel': 'OpenSearch',
    'length': '36:15',
    'views': '265',
    'why': 'An operations case about managing a large OpenSearch fleet. It is useful for thinking about repeatable operations, not a sizing prescription for a different workload.',
  },
  'Documents, mappings, and explicit field types': {
    'id': 'KBMTES9lMOM',
    'title': 'Dynamic index mappings in Elasticsearch and OpenSearch',
    'channel': 'George Bridgeman',
    'length': '4:27',
    'views': '7.6k',
    'why': 'A concise look at dynamic mapping behavior and its drawbacks. Pair it with the explicit mapping exercise rather than treating inferred types as a production schema.',
  },
  'Analyzers, tokens, and text search': {
    'id': '3tqLanasKUY',
    'title': 'Exploring OpenSearch, Python, and Serverless: Crafting Efficient and Modern Search App [PyOhio 2023]',
    'channel': 'PyOhio',
    'length': '13:19',
    'views': '195',
    'why': 'An end-to-end OpenSearch app session connecting indexing and search. Treat it as an integration example and check current APIs in the official docs.',
  },
  'Bulk ingestion, stable IDs, and refresh visibility': {
    'id': 'lZFBI1lGk-E',
    'title': 'Ingestion at Scale: Open Source Pipelines for Getting Data Into Open...- Anurag Gupta & Kevin Fallis',
    'channel': 'OpenSearch',
    'length': '42:13',
    'views': '228',
    'why': 'A conference session about ingestion pipelines into OpenSearch. It helps connect source, processing, and destination roles; validate current product details against the docs.',
  },
  'Query DSL, relevance, and vector search': {
    'id': 'N2kn4UybFBI',
    'title': 'Vector Search Made Simple: Getting Started with OpenSearch for AI Applications - Dotan Horovits',
    'channel': 'NDC Conferences',
    'length': '55:24',
    'views': '1.4k',
    'why': 'A conference introduction to OpenSearch vector search. It is most useful after basic mappings and lexical search, and does not replace query DSL practice.',
  },
  'Aggregations and dashboard facets': {
    'id': 'pbABIerUYQI',
    'title': 'Master OpenSearch: Create Your First Index Pattern Easily',
    'channel': 'KnoDAX',
    'length': '0:44',
    'views': '1.3k',
    'why': 'A very short visual orientation to index patterns in Dashboards. It is a quick entry point, not a full dashboard tutorial.',
  },
  'Aliases, snapshots, and safe cutovers': {
    'id': 'YVsKnZhuAcs',
    'title': 'Mastering Snapshots in OpenSearch: From Basics To Advanced Strategi... Ashish Singh & Bukhtawar Khan',
    'channel': 'OpenSearch',
    'length': '45:36',
    'views': '987',
    'why': 'A focused OpenSearch snapshot session. Use it to see snapshot capabilities, then follow the docs and practice a restore in an isolated cluster.',
  },
  'Dashboards, cluster metrics, and day-two operations': {
    'id': 'uZ0XD5F8IoA',
    'title': 'How do I troubleshoot high CPU utilization on my OpenSearch Service cluster?',
    'channel': 'Amazon Web Services',
    'length': '7:33',
    'views': '576',
    'why': 'A short AWS-managed service troubleshooting walkthrough. Its metrics are provider-specific, so use the diagnostic questions rather than copying settings to a self-managed cluster.',
  },
}
C = []

C.append({
 "name": "Query performance tuning",
 "lang": "bash",
 "body": "Most OpenSearch slowness is one of five things, and each has a specific fix. First, scoring work you do not need: a filter clause is cacheable and skips the scoring pass, while a must clause scores every hit, so anything with a yes or no answer belongs in filter. Second, deep pagination: from plus size makes every shard collect and sort from plus size documents, so page one thousand costs a thousand times page one, and search_after with a sort on a unique tiebreaker is the fix. Third, the wrong field type for the job: text fields are analyzed and cannot be sorted or aggregated efficiently, so sorting, filtering and aggregations belong on keyword fields with doc values. Fourth, shard sizing: many small shards multiply the per request overhead, one huge shard limits parallelism, and the working guidance is tens of gigabytes per shard with a count that fits on your nodes. Fifth, the shape of the index itself: heavy bulk loads should raise refresh_interval and drop replicas to zero, then restore both, and read only indices benefit from a force merge that collapses segments. The mistake people make is adding nodes when the profile API would have shown a single wildcard query scanning every term in the index.",
 "code": """# what the profile API shows: where the time actually goes, per shard
curl -sS -X POST "$OS_URL/products-v1/_search" \\
  -H 'Content-Type: application/json' -d '
{
  "profile": true,
  "query": { "bool": {
    "filter": [ { "term": { "status": "active" } } ],
    "must":   [ { "match": { "title": "running shoes" } } ]
  } }
}' | jq '.profile.shards[0].searches[0].query[0].breakdown'

# filter context is cacheable and does not score; must does
curl -sS -X POST "$OS_URL/products-v1/_search" \\
  -H 'Content-Type: application/json' -d '
{ "size": 0, "track_total_hits": false,
  "query": { "bool": { "filter": [
    { "term": { "status": "active" } },
    { "range": { "price_cents": { "gte": 1000, "lte": 5000 } } }
  ] } } }' | jq '.hits.total'

# deep pagination: from plus size grows with the page, search_after does not
curl -sS -X POST "$OS_URL/products-v1/_search" \\
  -H 'Content-Type: application/json' -d '
{ "size": 20,
  "sort": [ { "created_at": "desc" }, { "id": "asc" } ],
  "search_after": [ "2026-03-01T09:14:22Z", "sku-841233" ],
  "query": { "term": { "status": "active" } } }' | jq '.hits.hits | length'

# bulk load: stop refreshing per document and stop replicating while you write
curl -sS -X PUT "$OS_URL/products-v1/_settings" \\
  -H 'Content-Type: application/json' -d '
{ "index": { "refresh_interval": "60s", "number_of_replicas": 0 } }'

curl -sS -X POST "$OS_URL/products-v1/_forcemerge?max_num_segments=1"
curl -sS -X PUT "$OS_URL/products-v1/_settings" \\
  -H 'Content-Type: application/json' -d '
{ "index": { "refresh_interval": "1s", "number_of_replicas": 1 } }'

# segment count and shard size, the two numbers behind most slow clusters
curl -sS "$OS_URL/_cat/indices?v&h=index,pri,rep,docs.count,store.size,pri.store.size"
curl -sS "$OS_URL/_cat/segments/products-v1?v&h=shard,segment,docs.count,size" | head""",
})

C.append({
 "name": "OpenSearch versus Elasticsearch",
 "lang": "bash",
 "body": "The two share a lineage and have diverged since. In 2021 Elastic moved Elasticsearch and Kibana from Apache 2.0 to the SSPL and the Elastic License, and AWS forked the last Apache licensed release, 7.10.2, into OpenSearch under Apache 2.0, with Kibana forked into OpenSearch Dashboards. That history explains the practical differences. Licensing is the first: OpenSearch is Apache 2.0 with no field of use restriction, which matters if you resell a product built on it, and Elastic later added AGPLv3 as an option for Elasticsearch but the SSPL path is still the default for the free tier. Managed service is the second: OpenSearch is the native engine on AWS OpenSearch Service, and Elasticsearch is offered as a service by Elastic and by some clouds, so the choice is often decided by where your data already lives. Features have drifted: Elastic has invested in newer query languages and vector features, while OpenSearch ships a security plugin, anomaly detection, SQL and PPL, and cross cluster replication as part of the distribution, so which one you want depends on which of those you would otherwise buy. Client compatibility is the trap: the 7.10 API surface is broadly compatible, later Elastic APIs are not, and a client library pinned to a recent Elasticsearch version may not talk to OpenSearch at all. The mistake people make is assuming they are interchangeable because the query DSL looks the same, then discovering a plugin, a client version or a managed feature that only exists on one side.",
 "code": """# the same request on both, and the version check that decides client compatibility
curl -sS "$OS_URL/" | jq '{distribution: .version.distribution, number: .version.number,
                           build: .version.build_flavor}'

# OpenSearch ships security in the distribution; every call carries a credential
curl -sS -u "$OS_USER:$OS_PASS" "$OS_URL/_plugins/_security/api/roles" | jq 'keys | length'

# the query DSL is shared for the common cases
curl -sS -X POST "$OS_URL/products-v1/_search" \\
  -H 'Content-Type: application/json' -d '
{ "size": 5, "query": { "multi_match": { "query": "running shoes",
    "fields": ["title^3", "description"] } } }' | jq '.hits.hits[]._source.title'

# a feature that only exists on one side: PPL, shipped with OpenSearch
curl -sS -X POST "$OS_URL/_plugins/_ppl" \\
  -H 'Content-Type: application/json' -d '
{ "query": "source = products-v1 | where status = \\"active\\" | stats count() by category" }' \\
  | jq '.datarows'

# before migrating either way, check what the client library was built against
pip show opensearch-py | grep -E 'Name|Version'
pip show elasticsearch | grep -E 'Name|Version'""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Scoring documents nobody ranks",
  "wrong": "A status filter and a date range sit in must, so every matching document is scored, and the query costs far more than the answer needs.",
  "right": "Put yes or no conditions in filter, which is cacheable and skips scoring, and keep must for the clauses that actually affect relevance.",
  "why": "Scoring is the expensive part of a search request. Filters also populate the filter cache, so the same condition gets cheaper on the next request.",
 },
 {
  "title": "Paginating with from and size at depth",
  "wrong": "The UI asks for page 500 with from 9980 and size 20, and every shard collects and sorts ten thousand documents to return twenty.",
  "right": "search_after with a sort on the same fields plus a unique tiebreaker, so each page is a seek rather than a growing collect.",
  "why": "from plus size is a per shard cost, so depth multiplies by shard count. search_after has no such term, at the price of losing random page access.",
 },
])

PAGE["interview"].extend([
 {"q": "A search query is slow. What do you check first?",
  "a": "The profile API, to see whether the time is in the query phase, the fetch phase or the sort. Then the usual suspects in order: clauses in must that belong in filter, sorting or aggregating on a text field instead of a keyword, deep from plus size, wildcard patterns, and shard count that is far too high for the data size."},
 {"q": "How do you make a bulk load faster?",
  "a": "Raise refresh_interval so segments are not built per document, set replicas to zero so writes are not copied, batch with the bulk API at a few megabytes per request, and restore both settings afterwards. On a read only index, a force merge to a single segment reduces the per request overhead and shrinks the store."},
 {"q": "OpenSearch or Elasticsearch, and why?",
  "a": "Start from licensing and hosting: OpenSearch is Apache 2.0 and is the native engine on AWS, while Elasticsearch is SSPL and Elastic License with Elastic's managed service. Then feature needs, since OpenSearch ships security, SQL and PPL, and anomaly detection in the distribution, while Elastic has moved ahead on some newer query and vector features. Then client compatibility, because the 7.10 API surface is shared but later versions are not."},
])

INTERVIEW_KINDS.extend(["debugging", "practical", "fundamentals"])
