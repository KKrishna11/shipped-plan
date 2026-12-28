# -*- coding: utf-8 -*-
"""Deep page: Vector Databases."""

PAGE = {'title': 'Vector Databases',
 'standfirst': 'A vector database stores embeddings and metadata so a system can search by '
               'similarity. Its index, distance metric, filters, update path, and evaluation '
               'determine whether retrieval is useful and safe.',
 'what': {'plain': 'A vector database stores vector representations, often alongside an identifier '
                   'and metadata, and returns nearby vectors for a query vector. The embedding '
                   'model produces the vector; the database indexes and searches it. Many systems '
                   'also support metadata filters, hybrid search, payload retrieval, and update or '
                   'delete operations. The database does not understand the meaning of a vector by '
                   'itself, and a nearest neighbor is not automatically relevant or authorized. '
                   'Choose an index and storage layout based on corpus size, update patterns, '
                   'query latency, filtering needs, recall target, operational skill, and cost. '
                   'For a small corpus, a database you already operate or an exact in-memory '
                   'search may be enough.',
          'picture': 'A knowledge assistant has one million document chunks, each with an '
                     'embedding, source id, revision, and access label. A user query becomes an '
                     'embedding, the index returns candidate chunks, and filters restrict those '
                     'candidates to current documents the user may read. If a filter is applied '
                     'after search or the index is stale, the nearest result can be private or '
                     'obsolete. The application still validates sources and tests whether the '
                     'returned passages answer the question.',
          'aside': 'A vector database is a retrieval component. It does not replace '
                   'source-of-truth storage, authorization, or evaluation.'},
 'why': {'problem': 'A linear scan compares a query vector with every stored vector. That can be '
                    'fine for a small dataset, but response time and compute can grow with corpus '
                    'size. Index structures reduce the amount of work needed for a query by '
                    'organizing vectors or navigating an approximate neighborhood. Metadata '
                    'filters and persistence also let applications search a changing corpus '
                    'without keeping all logic in one process. The tradeoff is operational '
                    'complexity and sometimes approximate results: an index may return a slightly '
                    'different set from exact nearest neighbors, and filtering or updates can '
                    'affect recall and latency.',
         'before': 'Earlier semantic search prototypes often stored vectors in local arrays and '
                   'recomputed distances at request time. As data grew, teams adopted specialized '
                   'indexes or extended existing databases with vector search. Index choices '
                   'include exact flat search and approximate methods such as graph-based or '
                   'clustered indexes. The right choice depends on dimensions, corpus size, update '
                   'rate, memory budget, filters, and required recall. A more complex index is not '
                   'automatically faster or better for every workload.',
         'aside': 'Benchmark on your real query distribution and filters. Published speed claims '
                  'rarely match your corpus, hardware, or access pattern.'},
 'concepts': [{'name': 'Vectors, dimensions, and embedding versions',
               'body': 'An embedding is a numeric vector generated from text, image, or another input by an embedding model. Its dimension and distribution depend on that model and its configuration. A database stores and compares the vectors; it does not know whether the input was parsed correctly or the model captured the feature your search needs. Store an embedding-model identifier and preprocessing version with the collection or record. Do not mix vectors from incompatible models in one search space. When changing model, chunking, normalization, or dimensions, plan a full or staged re-embedding and evaluate before switching readers. Keep the source text and stable source ID outside or alongside the derived vector so you can rebuild the index. Failure mode: a new embedding model writes a different vector dimension or semantic space into an old collection. Inserts may fail, or partial migrations may return nonsensical rankings. Version the model and preprocessing together, write into a separate collection, and switch readers only after compatibility and retrieval tests pass.',
               'code': 'record = {\n'
                       '    "id": chunk_id,\n'
                       '    "vector": embedding_model.embed(chunk.text),\n'
                       '    "metadata": {\n'
                       '        "source_id": source.id,\n'
                       '        "revision": source.revision,\n'
                       '        "embedding_model": EMBEDDING_MODEL_ID,\n'
                       '        "preprocess_version": 3,\n'
                       '    },\n'
                       '}',
               'lang': 'python'},
              {'name': 'Distance metrics and normalization',
               'body': 'A vector search ranks candidates using a metric such as cosine similarity, inner product, or Euclidean distance. These metrics do not always produce the same ordering. Cosine compares direction after normalizing by vector magnitude; inner product depends on magnitude unless the vectors are normalized; Euclidean measures geometric distance. Confirm what your embedding model expects and what the database index actually computes. A score threshold copied from another metric or model is not meaningful without calibration. Test known positive and negative pairs and inspect score distributions. Store whether vectors were normalized, and avoid comparing results from different spaces as if one score scale were universal. Failure mode: a cosine threshold is copied to an inner-product index, changing which results pass the cutoff without an obvious error. Confirm normalization and metric semantics for the selected backend, then calibrate thresholds on labeled positive and negative pairs from the real query distribution.',
               'code': '# Example with NumPy, assuming same-dimensional vectors.\n'
                       'import numpy as np\n'
                       '\n'
                       'def cosine(a, b):\n'
                       '    denom = np.linalg.norm(a) * np.linalg.norm(b)\n'
                       '    return float(np.dot(a, b) / denom) if denom else 0.0\n'
                       '\n'
                       'score = cosine(query_vector, candidate_vector)\n'
                       '# Validate metric and normalization against the index configuration.',
               'lang': 'python'},
              {'name': 'Exact search versus approximate indexes',
               'body': 'Exact search evaluates the chosen metric against every vector and returns the true nearest neighbors for that metric, at a cost that grows with the corpus. Approximate nearest-neighbor indexes trade some recall for less query work. Graph-based methods navigate links among vectors; inverted-file methods first select clusters or lists, then scan a subset. Quantization compresses representations and can reduce memory while changing ranking precision. These are families of techniques with implementation-specific parameters, not guarantees about one product. Choose from measured recall, query latency, build time, memory use, and update behavior. Keep an exact or high-recall baseline on a sample so you can quantify what the approximation loses. Failure mode: an approximate index returns ten candidates and the application assumes they are the exact nearest neighbors. A missing match can come from search approximation rather than absent data. Keep an exact baseline for a representative sample and measure recall at the same k and filters before accepting the speed tradeoff.',
               'code': '# Exact baseline over a small sample.\n'
                       'def exact_top_k(query, vectors, k):\n'
                       '    scored = [(metric(query, v), item_id) for item_id, v in vectors]\n'
                       '    return sorted(scored, reverse=True)[:k]\n'
                       '\n'
                       '# Compare approximate results against exact IDs on the same query set.\n'
                       'recall_at_k = len(set(approx_ids) & set(exact_ids)) / max(1, '
                       'len(exact_ids))',
               'lang': 'python'},
              {'name': 'Index parameters and workload tradeoffs',
               'body': 'An index exposes parameters that trade memory, build cost, and query work for recall and latency. For a graph index, construction and search breadth can affect quality and speed. For an IVF-style index, the number of coarse partitions and probes matters. Names and exact parameter meanings vary across implementations. Measure p50 and p95 latency, recall at the result depth your application uses, memory, index build time, and update cost on the same workload. Tune one parameter at a time and keep the baseline. If you cannot explain what a parameter changes, do not copy a value from a benchmark blog into production. Failure mode: parameters are tuned on unfiltered queries and average latency, while production uses selective tenant filters and cares about p95. Evaluate the same filters, concurrency, update rate, and result depth as production, then change one documented parameter at a time and keep a rollback configuration.',
               'code': '# Example experiment table; fill from repeatable measurements.\n'
                       'results = []\n'
                       'for config in candidate_index_configs:\n'
                       '    index = build_index(sample_vectors, config)\n'
                       '    results.append({\n'
                       '        "config": config.name,\n'
                       '        "recall_at_10": evaluate_recall(index, queries, exact_reference),\n'
                       '        "p95_ms": measure_p95(index, queries),\n'
                       '        "memory_bytes": index.memory_usage(),\n'
                       '    })',
               'lang': 'python'},
              {'name': 'Metadata filters and access control',
               'body': 'Metadata filters narrow search to records with properties such as tenant, source type, revision, or access label. They can improve relevance and are essential when different users may see different documents. Filter support and execution order vary by database and index. Some filters are evaluated during candidate search, while others may reduce results after an approximate candidate set is formed, which can lower the number of returned matches. Test filter selectivity and recall for the actual index configuration. Never rely on a model or UI to hide unauthorized results after they have entered prompt context. Include user scope in the query and check permissions again when returning citations or source links. Failure mode: the search returns candidates across tenants and the application filters them only after putting them into the model prompt. That can disclose private content even if the final answer hides it. Apply access scope within retrieval where supported, inspect backend filter semantics, and re-check permissions before returning citations.',
               'code': 'allowed = permissions.source_ids_for(user.id)\n'
                       'hits = vector_store.search(\n'
                       '    query_vector,\n'
                       '    limit=50,\n'
                       '    filter={"source_id": {"$in": allowed}, "active": True},\n'
                       ')\n'
                       'assert all(user.can_read(hit.metadata["source_id"]) for hit in hits)',
               'lang': 'python'},
              {'name': 'Hybrid search and result fusion',
               'body': 'Vector similarity can match paraphrases, while keyword search is often better for exact names, codes, and rare terms. Hybrid retrieval runs both paths and merges the candidates. A rank-fusion method combines orderings without pretending the scores share a scale; a learned reranker can compare each candidate with the query more directly but adds compute and latency. Deduplicate overlapping chunks and preserve each retrieval path’s score for debugging. Start with a clear baseline and add hybrid search only when evaluation shows a gap. Compare recall on exact identifiers and semantic paraphrases, then track the cost of extra queries and ranking steps. Failure mode: raw cosine scores and keyword scores are added as though their scales were comparable. The merged ranking may bury exact codes or over-rank semantically close but wrong records. Keep the retrieval paths visible, use a rank-based or calibrated fusion method, and measure exact-identifier and paraphrase queries separately.',
               'code': 'lexical = text_index.search(query, limit=20)\n'
                       'semantic = vector_index.search(embed(query), limit=20)\n'
                       'combined = reciprocal_rank_fusion([lexical, semantic])\n'
                       'selected = dedupe_by_source_and_chunk(combined)[:8]',
               'lang': 'python'},
              {'name': 'Updates, deletes, and index freshness',
               'body': 'A vector index is derived data, so source changes must flow through an ingestion process. Use stable IDs so an update replaces the intended record rather than adding a duplicate. When a source is deleted or access changes, remove or filter every derived vector and cached result. Track ingestion status, content hash, revision, and index version. A successful write to a queue is not proof that search sees the update; measure indexing lag and verify with a known query. For large re-embeddings, build a new versioned collection, evaluate it, then switch an alias or reader configuration. Keep a rollback path and a rebuildable source of truth. Failure mode: the source file is deleted, but its chunks remain in the vector index or result cache. Search can surface content the user can no longer access. Propagate stable source ids and revisions through every derived store, invalidate caches on ACL changes, and verify with a known query that revoked text is absent.',
               'code': 'def upsert_source(source):\n'
                       '    chunks = parse_and_split(source)\n'
                       '    vector_store.delete(filter={"source_id": source.id})\n'
                       '    vector_store.upsert([\n'
                       '        make_record(chunk, source_id=source.id, revision=source.revision)\n'
                       '        for chunk in chunks\n'
                       '    ])\n'
                       '    assert vector_store.count(filter={"source_id": source.id}) == '
                       'len(chunks)',
               'lang': 'python'},
              {'name': 'Capacity, operations, and evaluation',
               'body': 'Operating a vector database means planning for storage, memory, replicas, backups, index builds, version upgrades, access, and recovery. Benchmark data shape and query filters matter as much as vector count. Record collection size, embedding dimension, index type and parameters, ingestion lag, query latency, recall, and error rates. Evaluate with expected neighbors and downstream answer needs, not only the database’s own score. Include source freshness and ACL tests. Back up the source documents and metadata as well as the vector index; derived vectors can be rebuilt, but the index may be faster to restore. For a modest corpus, compare a specialized service against an existing database’s vector extension or a local library. Failure mode: a backup contains vectors but not model version, source revision, or filter metadata, so restored results cannot be trusted. Back up the rebuild inputs and configuration, measure restore and rebuild time, and alert on ingestion lag, recall drift, query latency, and storage growth rather than vector count alone.',
               'code': 'health = {\n'
                       '    "collection_version": index.version,\n'
                       '    "vector_count": index.count(),\n'
                       '    "ingestion_lag_seconds": measure_ingestion_lag(),\n'
                       '    "p95_query_ms": metrics.p95("vector_query_ms"),\n'
                       '    "recall_at_10": evaluate_recall(index, fixed_queries),\n'
                       '}\n'
                       'alert_if_outside_budget(health)',
               'lang': 'python'}],
 'worked': [{'title': 'Choose an index for a small evaluation corpus',
             'problem': 'A team has a modest set of document chunks and wants to decide whether a '
                        'specialized approximate index is needed. No latency or recall requirement '
                        'has been measured yet.',
             'steps': [{'text': 'Record the corpus size, dimensions, filter patterns, update rate, '
                                'and target latency.',
                        'code': 'profile = {"count": len(vectors), "dims": vectors[0].size,\n'
                                '           "filters": query_filter_samples, "updates_per_day": '
                                'update_rate}',
                        'lang': 'python'},
                       {'text': 'Build an exact nearest-neighbor baseline on the corpus or a '
                                'representative sample.',
                        'code': 'exact = ExactIndex(vectors, metric=chosen_metric)\n'
                                'reference = {q.id: exact.search(q.vector, k=10) for q in queries}',
                        'lang': 'python'},
                       {'text': 'Build candidate indexes with the same vectors and same query '
                                'filters.',
                        'code': 'candidates = [build(config, vectors) for config in '
                                'index_configs]\n'
                                'for idx in candidates: run_filter_tests(idx, queries)',
                        'lang': 'python'},
                       {'text': 'Measure recall, latency percentiles, memory, build, and update '
                                'time.',
                        'code': 'report = benchmark(candidates, queries, reference,\n'
                                '    metrics=["recall@10", "p50_ms", "p95_ms", "memory", '
                                '"build_s", "upsert_s"])',
                        'lang': 'python'},
                       {'text': 'Choose the simplest option that meets the measured target and '
                                'document the tradeoff.',
                        'code': 'chosen = min((i for i in report if i.meets_slo), key=lambda x: '
                                'x.operational_complexity)',
                        'lang': 'python'}],
             'final': 'An index choice backed by the workload and a measured exact-search '
                      'baseline, not a copied benchmark number.'},
            {'title': 'Find why a filtered query returns too few results',
             'problem': 'An application asks for ten current documents visible to one team, but '
                        'the vector search returns only three even though the corpus contains more '
                        'matches.',
             'steps': [{'text': 'Check that the access filter and active revision fields are '
                                'present on indexed chunks.',
                        'code': 'assert all("team_ids" in r.metadata for r in sample_records)\n'
                                'assert index.inspect_filters()',
                        'lang': 'python'},
                       {'text': 'Run the unfiltered query only in a safe test corpus to compare '
                                'candidate counts.',
                        'code': 'all_hits = test_index.search(query, limit=100)\n'
                                'allowed_hits = test_index.search(query, filter=team_filter, '
                                'limit=100)',
                        'lang': 'python'},
                       {'text': 'Compare exact filtered results with approximate filtered results '
                                'to isolate recall loss.',
                        'code': 'expected = exact.search(query, filter=team_filter, limit=10)\n'
                                'actual = approximate.search(query, filter=team_filter, limit=10)',
                        'lang': 'python'},
                       {'text': 'Tune or change the index using the vendor’s documented filter '
                                'behavior, then remeasure.',
                        'code': 'for cfg in documented_configs:\n'
                                '    results.append(measure(cfg, filtered_queries, expected))',
                        'lang': 'python'},
                       {'text': 'Keep a final authorization check before selected text reaches a '
                                'prompt.',
                        'code': 'assert all(user.can_read(x.source_id) for x in actual)',
                        'lang': 'python'}],
             'final': 'A diagnosis that separates missing metadata, filter semantics, and '
                      'approximate-search recall.'},
            {'title': 'Roll out a new embedding model without mixing spaces',
             'problem': 'A team changes its embedding model. New vectors have a different '
                        'dimension and ranking behavior, so updating only some rows would produce '
                        'an invalid mixed index.',
             'steps': [{'text': 'Create a versioned collection or namespace for the new embedding '
                                'configuration.',
                        'code': 'target = create_collection(name="docs-v2",\n'
                                '    embedding_model=new_model.id, dimension=new_model.dimension)',
                        'lang': 'python'},
                       {'text': 'Re-embed the complete active source set with stable IDs and '
                                'metadata.',
                        'code': 'for source in active_sources:\n'
                                '    target.upsert(embed_all(source, model=new_model))',
                        'lang': 'python'},
                       {'text': 'Run the evaluation set against old and new collections.',
                        'code': 'old_report = evaluate(old_index, cases)\n'
                                'new_report = evaluate(target, cases)',
                        'lang': 'python'},
                       {'text': 'Switch readers only after access, recall, and latency checks '
                                'pass.',
                        'code': 'if new_report.meets_thresholds:\n'
                                '    config.set("active_vector_collection", "docs-v2")',
                        'lang': 'python'},
                       {'text': 'Keep the prior collection available for rollback until the new '
                                'version is stable.',
                        'code': 'assert rollback_target == "docs-v1"\n'
                                'monitor(ingestion_lag, recall, p95_latency)',
                        'lang': 'python'}],
             'final': 'A fully versioned model-space migration with a tested cutover and '
                      'rollback.'},
            {'title': 'Remove a source after its access is revoked',
             'problem': 'A document’s access is revoked. The team must prevent its chunks from '
                        'appearing in search, caches, or citations, not only remove the original '
                        'file link.',
             'steps': [{'text': 'Mark the source as unavailable in the authoritative source '
                                'registry first.',
                        'code': 'source_registry.set_access(source_id, "revoked")',
                        'lang': 'python'},
                       {'text': 'Invalidate cached results and remove or exclude all derived '
                                'chunks by stable source ID.',
                        'code': 'cache.invalidate_source(source_id)\n'
                                'vector_store.delete(filter={"source_id":source_id})',
                        'lang': 'python'},
                       {'text': 'Verify that the source no longer appears in lexical or vector '
                                'search.',
                        'code': 'assert source_id not in ids(vector_store.search(test_query, '
                                'limit=100))\n'
                                'assert source_id not in ids(text_index.search(test_query, '
                                'limit=100))',
                        'lang': 'python'},
                       {'text': 'Test citation rendering against current source permissions.',
                        'code': 'for citation in recent_citations(source_id):\n'
                                '    assert permission_service.can_read(user, citation.source_id) '
                                'is False',
                        'lang': 'python'}],
             'final': 'Revocation propagated through source storage, derived indexes, caches, and '
                      'citations.'}, {'title': 'Measure filtered recall before adding index complexity', 'problem': 'A team needs ten document chunks a user may read. Its approximate vector index returns fewer results after a tenant filter, but the team has not established whether the cause is the filter, the index, or missing data.', 'steps': [{'text': 'Build a small, labeled query set with expected neighbors, tenant ids, and both broad and selective filters.', 'code': 'cases = load_queries()\nassert all(c.expected_ids and c.tenant_id for c in cases)', 'lang': 'python'}, {'text': 'Run exact search and approximate search with the same embedding version, metric, k, and filter. Keep the exact result as the comparison baseline.', 'code': 'exact = exact_search(q, k=10, filter=scope)\nann = index.search(q, k=10, filter=scope)', 'lang': 'python'}, {'text': 'Compute filtered recall and p95 latency by filter selectivity. Confirm that missing expected records exist in the collection and are current.', 'code': 'recall = len(set(ann.ids) & set(exact.ids)) / max(1, len(exact.ids))\nrecord(q.id, recall=recall, latency_ms=ann.latency_ms)', 'lang': 'python'}, {'text': 'Choose the simplest configuration meeting the recall and latency targets. If recall fails, test candidate depth or a documented filter-aware index setting before changing metrics.', 'code': 'if recall < target_recall:\n    evaluate_next_documented_config()\nelse:\n    keep_current_index()', 'lang': 'python'}], 'final': 'The team can distinguish approximate-search loss from missing or unauthorized records and selects an index from measured filtered workload results.'}],
 'mistakes': [{'title': 'Assuming an approximate index returns exact neighbors',
               'wrong': 'hits = index.search(query, k=10)\n'
                        '# Treat all 10 as the true nearest matches.',
               'right': 'reference = exact_index.search(query, k=10)\n'
                        'measure_recall(index.search(query, k=10), reference)',
               'why': 'Approximate indexes trade search work for recall and can return a different '
                      'set. Compare against an exact baseline on representative queries.'},
              {'title': 'Comparing scores from different metrics as if they match',
               'wrong': 'if cosine_score > 0.8 or euclidean_score > 0.8: accept()',
               'right': 'calibrate_threshold(metric, model_version, eval_set)\n'
                        'validate_candidate_against_sources()',
               'why': 'Metric scales and vector distributions differ. Scores rank candidates and '
                      'need calibration; they are not universal confidence values.'},
              {'title': 'Filtering permissions after retrieval and generation',
               'wrong': 'hits = search(query, filter=None)\n'
                        'answer = model.invoke(format(hits))\n'
                        'return hide_restricted_links(answer)',
               'right': 'hits = search(query, filter=trusted_user_acl)\n'
                        'assert all(user.can_read(h.source_id) for h in hits)',
               'why': 'Unauthorized text should not enter model context. Enforce access filters '
                      'before generation and verify citations before display.'},
              {'title': 'Updating one part of an embedding space in place',
               'wrong': 'for new_doc in changed_docs:\n'
                        '    index.upsert(embed(new_doc, model=new_model))',
               'right': 'build_versioned_collection(all_active_docs, model=new_model)\n'
                        'evaluate_then_switch_alias()',
               'why': 'A model change can alter dimensions and vector geometry. Mixing old and new '
                      'vectors makes distances meaningless.'},
              {'title': 'Choosing an index from a benchmark headline',
               'wrong': 'index = HNSW()\n# Blog says it is fastest, so use these copied settings.',
               'right': 'benchmark(corpus, queries, filters, exact_reference, documented_configs)',
               'why': 'Performance depends on corpus, dimensions, filters, hardware, and update '
                      'pattern. Measure the workload you actually have.'}],
 'interview': [{'q': 'What does a vector database store and what does it not do?',
                'a': 'It stores vectors, identifiers, and often metadata, then searches by a '
                     'configured metric. It does not create semantic meaning, validate source '
                     'truth, or enforce every application permission automatically.'},
               {'q': 'How do cosine similarity and Euclidean distance differ?',
                'a': 'Cosine focuses on direction after accounting for magnitude, while Euclidean '
                     'measures geometric distance. Inner product also depends on magnitude unless '
                     'vectors are normalized. The index metric must match the embedding setup.'},
               {'q': 'What is the tradeoff in approximate nearest-neighbor search?',
                'a': 'It can reduce query work compared with exact scanning, with some loss or '
                     'variation in recall. Measure recall, latency, memory, build, and update cost '
                     'on the same data.'},
               {'q': 'When is exact search a useful baseline?',
                'a': 'For small corpora or a representative sample, exact search gives the true '
                     'neighbors for the chosen metric. It helps quantify the recall cost of an '
                     'approximate index.'},
               {'q': 'Why version embedding models in the index?',
                'a': 'Vectors from different models or preprocessing may not be comparable. '
                     'Versioning lets a system re-embed consistently and switch collections only '
                     'after evaluation.'},
               {'q': 'What can go wrong with metadata filters?',
                'a': 'Filters may be unsupported or applied at different points in approximate '
                     'search. Selective filters can reduce returned results or recall. Test real '
                     'filter patterns and keep a final authorization check.'},
               {'q': 'When would you use hybrid search?',
                'a': 'When vector search helps with paraphrases but keyword search is needed for '
                     'exact codes, names, or rare terms. Merge candidates, deduplicate, and '
                     'compare against separate baselines.'},
               {'q': 'How should source updates and deletions reach the vector index?',
                'a': 'Use stable source IDs, revisions, and an observable ingestion pipeline. '
                     'Replace or remove derived chunks, invalidate caches, verify indexing, and '
                     'test that revoked sources no longer appear.'},
               {'q': 'How do you compare index configurations?',
                'a': 'Use a representative fixed query set and exact reference. Measure recall at '
                     'the needed depth, latency percentiles, memory, build time, update cost, and '
                     'filter behavior.'},
               {'q': 'Why is a similarity score not a probability of answer correctness?',
                'a': 'It is a ranking metric whose scale depends on model, preprocessing, and '
                     'distance function. It does not establish that the passage supports an answer '
                     'or that the user may read it.'}],
 'practice': [{'task': 'Benchmark exact, graph-based, and clustered approximate search on a '
                       'representative sample.',
               'good': 'Compare recall at the application’s result depth, p50/p95 latency, memory, '
                       'index build, and update cost with the same metric and filters.'},
              {'task': 'Add an access-revocation test to a retrieval pipeline.',
               'good': 'After revocation, the document is absent from vector search, lexical '
                       'search, cache results, prompt context, and citation display.'},
              {'task': 'Compare vector-only and hybrid retrieval for exact identifiers and '
                       'paraphrases.',
               'good': 'Use labeled expected sources, preserve ACL filters, inspect false '
                       'positives and false negatives, and report recall and latency by query '
                       'type.'}],
 'next': [['Faiss index selection guide',
           'https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index'],
          ['Faiss index types', 'https://github.com/facebookresearch/faiss/wiki/Faiss-indexes'],
          ['pgvector README', 'https://github.com/pgvector/pgvector'],
          ['Qdrant indexing', 'https://qdrant.tech/documentation/manage-data/indexing/'],
          ['Qdrant filtering', 'https://qdrant.tech/documentation/search/filtering/']]}

DIAGRAMS = {'concept': {'Exact search versus approximate indexes': {'svg': '<svg viewBox="0 0 360 428" '
                                                                'role="img" '
                                                                'aria-label="Approximate indexes '
                                                                'reduce search work with a '
                                                                'measured recall tradeoff against '
                                                                'exact neighbors."><rect x="6" '
                                                                'y="8" width="348" height="55" '
                                                                'rx="3" fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="28" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Query '
                                                                'vector</text><text x="16" y="45" '
                                                                'font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">same model space '
                                                                'and metric</text><line x1="24" '
                                                                'y1="63" x2="24" y2="80" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '82 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="77" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">wrong dimension or '
                                                                'preprocessing gives '
                                                                'nonsense</text><rect x="6" y="86" '
                                                                'width="348" height="55" rx="3" '
                                                                'fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="106" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Index '
                                                                'navigation</text><text x="16" '
                                                                'y="123" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">graph, clusters, '
                                                                'or exact scan</text><line x1="24" '
                                                                'y1="141" x2="24" y2="158" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '160 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="155" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">approximation may '
                                                                'omit a true neighbor</text><rect '
                                                                'x="6" y="164" width="348" '
                                                                'height="55" rx="3" fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="184" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Candidate '
                                                                'set</text><text x="16" y="201" '
                                                                'font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">top candidates for '
                                                                'current filter</text><line '
                                                                'x1="24" y1="219" x2="24" y2="236" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '238 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="233" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">selective filter '
                                                                'leaves too few '
                                                                'results</text><rect x="6" y="242" '
                                                                'width="348" height="55" rx="3" '
                                                                'fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="262" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Rank and '
                                                                'validate</text><text x="16" '
                                                                'y="279" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">fusion, metadata, '
                                                                'source checks</text><line x1="24" '
                                                                'y1="297" x2="24" y2="314" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '316 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="311" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">score is mistaken '
                                                                'for probability</text><rect x="6" '
                                                                'y="320" width="348" height="55" '
                                                                'rx="3" fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="340" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Return '
                                                                'evidence</text><text x="16" '
                                                                'y="357" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">authorized IDs and '
                                                                'current revisions</text></svg>',
                                                         'caption': 'Approximate indexes reduce '
                                                                    'search work with a measured '
                                                                    'recall tradeoff against exact '
                                                                    'neighbors.',
                                                         'steps': [{'box': 'Query vector',
                                                                    'does': 'same model space and '
                                                                            'metric',
                                                                    'sends': 'Index navigation',
                                                                    'breaks': 'wrong dimension or '
                                                                              'preprocessing gives '
                                                                              'nonsense'},
                                                                   {'box': 'Index navigation',
                                                                    'does': 'graph, clusters, or '
                                                                            'exact scan',
                                                                    'sends': 'Candidate set',
                                                                    'breaks': 'approximation may '
                                                                              'omit a true '
                                                                              'neighbor'},
                                                                   {'box': 'Candidate set',
                                                                    'does': 'top candidates for '
                                                                            'current filter',
                                                                    'sends': 'Rank and validate',
                                                                    'breaks': 'selective filter '
                                                                              'leaves too few '
                                                                              'results'},
                                                                   {'box': 'Rank and validate',
                                                                    'does': 'fusion, metadata, '
                                                                            'source checks',
                                                                    'sends': 'Return evidence',
                                                                    'breaks': 'score is mistaken '
                                                                              'for probability'},
                                                                   {'box': 'Return evidence',
                                                                    'does': 'authorized IDs and '
                                                                            'current revisions',
                                                                    'sends': 'validated result',
                                                                    'breaks': 'stale or private '
                                                                              'chunks reach the '
                                                                              'model'}]},
             'Metadata filters and access control': {'svg': '<svg viewBox="0 0 360 428" role="img" '
                                                            'aria-label="Access scope constrains '
                                                            'the search before evidence reaches a '
                                                            'model or user."><rect x="6" y="8" '
                                                            'width="348" height="55" rx="3" '
                                                            'fill="#FBF7EE" '
                                                            'stroke="#2B241D"/><text x="16" y="28" '
                                                            'font-family="IBM Plex Mono,monospace" '
                                                            'font-size="12" font-weight="600" '
                                                            'fill="#17130F">Authenticated '
                                                            'user</text><text x="16" y="45" '
                                                            'font-family="IBM Plex Mono,monospace" '
                                                            'font-size="9" fill="#5C5147">trusted '
                                                            'identity and current '
                                                            'permissions</text><line x1="24" '
                                                            'y1="63" x2="24" y2="80" '
                                                            'stroke="#17130F" '
                                                            'stroke-width="1.2"/><path d="M24 82 '
                                                            'l-4 -7 h8 z" fill="#17130F"/><text '
                                                            'x="39" y="77" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="8.5" '
                                                            'fill="#9A3B22">caller-supplied tenant '
                                                            'id is trusted</text><rect x="6" '
                                                            'y="86" width="348" height="55" rx="3" '
                                                            'fill="#FBF7EE" '
                                                            'stroke="#2B241D"/><text x="16" '
                                                            'y="106" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="12" '
                                                            'font-weight="600" '
                                                            'fill="#17130F">Filter '
                                                            'construction</text><text x="16" '
                                                            'y="123" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="9" '
                                                            'fill="#5C5147">allowed sources and '
                                                            'active versions</text><line x1="24" '
                                                            'y1="141" x2="24" y2="158" '
                                                            'stroke="#17130F" '
                                                            'stroke-width="1.2"/><path d="M24 160 '
                                                            'l-4 -7 h8 z" fill="#17130F"/><text '
                                                            'x="39" y="155" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="8.5" '
                                                            'fill="#9A3B22">stale ACL cache '
                                                            'broadens access</text><rect x="6" '
                                                            'y="164" width="348" height="55" '
                                                            'rx="3" fill="#FBF7EE" '
                                                            'stroke="#2B241D"/><text x="16" '
                                                            'y="184" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="12" '
                                                            'font-weight="600" '
                                                            'fill="#17130F">Filtered '
                                                            'search</text><text x="16" y="201" '
                                                            'font-family="IBM Plex Mono,monospace" '
                                                            'font-size="9" '
                                                            'fill="#5C5147">index-specific filter '
                                                            'semantics</text><line x1="24" '
                                                            'y1="219" x2="24" y2="236" '
                                                            'stroke="#17130F" '
                                                            'stroke-width="1.2"/><path d="M24 238 '
                                                            'l-4 -7 h8 z" fill="#17130F"/><text '
                                                            'x="39" y="233" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="8.5" '
                                                            'fill="#9A3B22">post-filter reduces '
                                                            'recall unexpectedly</text><rect x="6" '
                                                            'y="242" width="348" height="55" '
                                                            'rx="3" fill="#FBF7EE" '
                                                            'stroke="#2B241D"/><text x="16" '
                                                            'y="262" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="12" '
                                                            'font-weight="600" '
                                                            'fill="#17130F">Citation '
                                                            'check</text><text x="16" y="279" '
                                                            'font-family="IBM Plex Mono,monospace" '
                                                            'font-size="9" fill="#5C5147">re-check '
                                                            'source at display time</text><line '
                                                            'x1="24" y1="297" x2="24" y2="314" '
                                                            'stroke="#17130F" '
                                                            'stroke-width="1.2"/><path d="M24 316 '
                                                            'l-4 -7 h8 z" fill="#17130F"/><text '
                                                            'x="39" y="311" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="8.5" '
                                                            'fill="#9A3B22">permission changed '
                                                            'after retrieval</text><rect x="6" '
                                                            'y="320" width="348" height="55" '
                                                            'rx="3" fill="#FBF7EE" '
                                                            'stroke="#2B241D"/><text x="16" '
                                                            'y="340" font-family="IBM Plex '
                                                            'Mono,monospace" font-size="12" '
                                                            'font-weight="600" '
                                                            'fill="#17130F">Observed '
                                                            'metrics</text><text x="16" y="357" '
                                                            'font-family="IBM Plex Mono,monospace" '
                                                            'font-size="9" fill="#5C5147">filtered '
                                                            'recall, latency, denial '
                                                            'logs</text></svg>',
                                                     'caption': 'Access scope constrains the '
                                                                'search before evidence reaches a '
                                                                'model or user.',
                                                     'steps': [{'box': 'Authenticated user',
                                                                'does': 'trusted identity and '
                                                                        'current permissions',
                                                                'sends': 'Filter construction',
                                                                'breaks': 'caller-supplied tenant '
                                                                          'id is trusted'},
                                                               {'box': 'Filter construction',
                                                                'does': 'allowed sources and '
                                                                        'active versions',
                                                                'sends': 'Filtered search',
                                                                'breaks': 'stale ACL cache '
                                                                          'broadens access'},
                                                               {'box': 'Filtered search',
                                                                'does': 'index-specific filter '
                                                                        'semantics',
                                                                'sends': 'Citation check',
                                                                'breaks': 'post-filter reduces '
                                                                          'recall unexpectedly'},
                                                               {'box': 'Citation check',
                                                                'does': 're-check source at '
                                                                        'display time',
                                                                'sends': 'Observed metrics',
                                                                'breaks': 'permission changed '
                                                                          'after retrieval'},
                                                               {'box': 'Observed metrics',
                                                                'does': 'filtered recall, latency, '
                                                                        'denial logs',
                                                                'sends': 'validated result',
                                                                'breaks': 'overall recall hides a '
                                                                          'scoped failure'}]}}}

COMPANY = [{'title': 'Internal search: access-filtered candidate retrieval',
  'context': 'Sector deployment pattern for a multi-team knowledge system. A user sees only '
             'records allowed by the source system, and operators can inspect how filtering '
             'affects result quality.',
  'flow': [{'step': 'Resolve current permissions',
            'code': 'scope = access_service.current_scope(user.id)\nassert scope.is_fresh',
            'lang': 'python'},
           {'step': 'Embed query and search within filter',
            'code': 'query_vector = embed(question)\n'
                    'hits = index.search(query_vector, filter=scope.filter, limit=40)',
            'lang': 'python'},
           {'step': 'Rerank and deduplicate',
            'code': 'ranked = reranker.rank(question, hits)\nselected = dedupe(ranked)[:8]',
            'lang': 'python'},
           {'step': 'Re-check source access before display',
            'code': 'visible = [h for h in selected if acl.can_read(user, h.source_id)]',
            'lang': 'python'},
           {'step': 'Record metrics without logging source bodies',
            'code': 'trace.write(ids=ids(selected), filter_version=scope.version,\n'
                    '           p95_ms=elapsed, result_count=len(visible))',
            'lang': 'python'}],
  'failures': [{'what': 'A selective filter returns too few candidates',
                'why': 'Approximate search and post-filter behavior reduce matches after candidate '
                       'selection.',
                'fix': 'Measure filtered recall, increase candidate depth or select a documented '
                       'index strategy, then validate user access again.'},
               {'what': 'A permission revocation leaves a cached result visible',
                'why': 'The result cache key omits permission version or source invalidation.',
                'fix': 'Key caches by access scope and invalidate them on ACL changes; re-check '
                       'before showing citations.'},
               {'what': 'An exact identifier is missing despite a close semantic result',
                'why': 'The vector representation and metric do not preserve every literal token.',
                'fix': 'Add lexical retrieval or structured lookup and evaluate exact-code queries '
                       'separately.'}],
  'question': 'Does every returned candidate satisfy the current access filter, and how does the '
              'system measure recall after filtering?'},
 {'title': 'Product manuals: versioned embedding migration',
  'context': 'Sector deployment pattern for a help center with a changing manual set. The vector '
             'index is derived data and must be rebuilt and rolled back without serving mixed '
             'embedding spaces.',
  'flow': [{'step': 'Read active source registry',
            'code': 'sources = registry.list(status="published")\n'
                    'manifest = version_manifest(sources)',
            'lang': 'python'},
           {'step': 'Build a versioned index from one embedding model',
            'code': 'new_index = create_collection(embedding_model=MODEL_ID,\n'
                    '    preprocess_version=VERSION)',
            'lang': 'python'},
           {'step': 'Validate counts, metadata, and representative queries',
            'code': 'assert new_index.count() == expected_chunks\n'
                    'report = evaluate(new_index, fixed_queries)',
            'lang': 'python'},
           {'step': 'Switch readers only after quality and access checks',
            'code': 'if report.passes and acl_tests_pass(new_index):\n'
                    '    alias.swap("manuals-current", new_index.id)',
            'lang': 'python'},
           {'step': 'Retain rollback target and watch indexing health',
            'code': 'monitor(new_index)\nrollback = previous_index_id',
            'lang': 'python'}],
  'failures': [{'what': 'Old and new vectors share one collection',
                'why': 'A partial migration mixes incompatible dimensions or distributions.',
                'fix': 'Build a separate versioned collection, re-embed all active sources, then '
                       'switch readers.'},
               {'what': 'An old revision remains searchable',
                'why': 'The update path only inserts new chunks and leaves previous IDs behind.',
                'fix': 'Use stable source IDs and explicit replacement/deletion, then verify with '
                       'a known query.'},
               {'what': 'Cutover succeeds but updates stop arriving',
                'why': 'The new index is not connected to the production ingestion job.',
                'fix': 'Verify live ingestion status, lag, and update events before changing the '
                       'read alias.'}],
  'question': 'Can the team name the active embedding and preprocessing versions, prove the new '
              'index passed the fixed test set, and roll back?'}]

PROJECTS = [{'title': 'Filtered semantic search service',
  'brief': 'Build a small service that embeds documents, indexes them with metadata, and returns '
           'only records allowed by the authenticated user.',
  'time': '7 to 10 hours',
  'stack': 'Python, vector search library or database, SQLite source registry, pytest',
  'steps': [{'step': 'Create source records with stable ids, revisions, and ACL labels.',
             'code': 'source = {"id":..., "revision":..., "allowed_groups":...}',
             'lang': 'python'},
            {'step': 'Embed and upsert chunks using a fixed model version.',
             'code': 'index.upsert(id=chunk.id, vector=embed(chunk.text),\n'
                     '             metadata=chunk.metadata)',
             'lang': 'python'},
            {'step': 'Resolve the user filter from trusted identity before search.',
             'code': 'scope = acl.for_user(auth.user_id)\n'
                     'hits = index.search(embed(query), filter=scope.filter, limit=20)',
             'lang': 'python'},
            {'step': 'Re-check citation access and return source ids.',
             'code': 'assert all(acl.can_read(auth.user_id, h.source_id) for h in hits)',
             'lang': 'python'},
            {'step': 'Test revocation, stale revision, exact identifier, and missing source.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['Every vector has model and source version metadata',
           'Unauthorized results never reach response context',
           'Revoked sources disappear from search and citations',
           'Exact identifier queries have a lexical or structured path',
           'Metrics report latency and filtered recall'],
  'learn': 'The service teaches that an index is only one part of permission-aware retrieval.'},
 {'title': 'ANN index comparison lab',
  'brief': 'Compare an exact baseline with two documented approximate-index configurations using a '
           'fixed query set.',
  'time': '5 to 8 hours',
  'stack': 'Python, Faiss or another selected library, NumPy, JSONL queries',
  'steps': [{'step': 'Make a labeled query set with expected neighbors.',
             'code': 'queries = load_jsonl("queries.jsonl")',
             'lang': 'python'},
            {'step': 'Build exact reference results for the chosen metric.',
             'code': 'reference = exact_index.search_all(queries, k=10)',
             'lang': 'python'},
            {'step': 'Build indexes from documented configuration options.',
             'code': 'indexes = [build_index(cfg, vectors) for cfg in configs]',
             'lang': 'python'},
            {'step': 'Measure recall, latency, memory, build, and update.',
             'code': 'report = benchmark(indexes, queries, reference)',
             'lang': 'python'},
            {'step': 'Repeat under realistic metadata filters and explain the choice.',
             'code': 'filtered_report = benchmark_filtered(indexes, queries, reference)',
             'lang': 'python'}],
  'done': ['A reproducible query set and exact baseline exist',
           'Metrics include recall@k and p95 latency',
           'Filtered performance is measured separately',
           'Index settings are documented and not copied blindly',
           'Tradeoffs are summarized with workload context'],
  'learn': 'Approximate nearest-neighbor search is an empirical tradeoff, not a universal index '
           'ranking.'},
 {'title': 'Versioned re-embedding pipeline',
  'brief': 'Build a migration job that creates a new collection for a changed embedding or '
           'preprocessing version and promotes it only after tests pass.',
  'time': '6 to 9 hours',
  'stack': 'Python, vector database, source manifest, pytest',
  'steps': [{'step': 'Write a manifest of active source revisions and content hashes.',
             'code': 'manifest = registry.manifest(status="published")',
             'lang': 'python'},
            {'step': 'Create a new collection with explicit model and dimension metadata.',
             'code': 'target = create_collection(model_id=NEW_MODEL,\n'
                     '    dimension=NEW_DIM, preprocess=NEW_PREPROCESS)',
             'lang': 'python'},
            {'step': 'Re-embed every source and upsert by stable chunk ID.',
             'code': 'for source in manifest: target.upsert(embed_source(source))',
             'lang': 'python'},
            {'step': 'Run recall, ACL, freshness, and latency gates.',
             'code': 'report = evaluate(target, fixed_suite)\n'
                     'assert report.acl_pass and report.recall >= MIN_RECALL',
             'lang': 'python'},
            {'step': 'Switch alias and preserve a rollback path.',
             'code': 'alias.promote(target.id)\nrollback_store.keep(previous_collection)',
             'lang': 'python'}],
  'done': ['Old and new vectors are not mixed',
           'Every active source is represented once',
           'Evaluation gates run before promotion',
           'Rollback target is recorded',
           'Ingestion health remains monitored after cutover'],
  'learn': 'A vector collection can be rebuilt like an application artifact when source and '
           'version metadata are preserved.'}]

INTERVIEW_KINDS = ['fundamentals',
 'fundamentals',
 'fundamentals',
 'practical',
 'system design',
 'practical',
 'practical',
 'debugging',
 'system design',
 'fundamentals']

VIDEOS = {
    'Vectors, dimensions, and embedding versions': {
        'id': 'JEBDfGqrAUA', 'title': 'Vector Search RAG Tutorial – Combine Your Data with LLMs with Advanced Search', 'channel': 'freeCodeCamp.org', 'length': '1:11:47', 'views': '366,512',
        'why': 'A detailed vector-search tutorial that connects embeddings to retrieval behavior. Use it to reason about dimensions and version compatibility, then pin your embedding model and metadata in the application.'
    },
    'Distance metrics and normalization': {
        'id': 'MJHUVUXBRFE', 'title': 'pgvector for Python developers | POSETTE 2024', 'channel': 'Microsoft Developer', 'length': '26:42', 'views': '3.4k',
        'why': 'A conference talk about using pgvector from Python, including distance operations. Check the database and embedding assumptions in the current pgvector docs before choosing a metric.'
    },
    'Exact search versus approximate indexes': {
        'id': '744E2X-idks', 'title': 'ANN Indexes Explained: HNSW, IVF and Product Quantization', 'channel': 'Easy Explain', 'length': '15:28', 'views': '183',
        'why': 'A focused ANN overview from a small channel with 183 views. It is a useful first pass on HNSW, IVF, and compression, but benchmark the accuracy and latency tradeoff on your own data.'
    },
    'Index parameters and workload tradeoffs': {
        'id': '0EaNHE82jlM', 'title': '6 Vector Databases Compared: Which One Should You Use?', 'channel': 'Analytics Vidhya', 'length': '1:28', 'views': '9.3k',
        'why': 'A brief comparison of vector database options. It is a landscape overview, not an index benchmark; choose parameters only after testing your query mix and recall target.'
    },
    'Metadata filters and access control': {
        'id': 'VJVHU47IAik', 'title': 'Qdrant Essentials | Combine Search & Filtering with Qdrant Filterable HNSW', 'channel': 'Qdrant Vector Search', 'length': '4:45', 'views': '3.2k',
        'why': 'The Qdrant channel demonstrates filtering alongside vector search. Treat metadata filters as a query feature and enforce tenant authorization at the data boundary.'
    },
    'Hybrid search and result fusion': {
        'id': 'LxNVgdIz9sU', 'title': 'RAG From Scratch: Part 3 (Retrieval)', 'channel': 'LangChain', 'length': '5:14', 'views': '67,636',
        'why': 'A focused retrieval lesson from LangChain. It separates candidate retrieval from generation, a useful base for testing dense and lexical candidates before choosing a fusion rule.'
    },
    'Updates, deletes, and index freshness': {
        'id': 'uU6TEeaIh3o', 'title': 'pg_pinecone: Under the hood of vector search in Postgres', 'channel': 'Pinecone', 'length': '7:55', 'views': '590',
        'why': 'A Pinecone engineering video about pgvector and Postgres search, with 590 views. Use it for implementation context, then verify update visibility and delete behavior against the chosen backend docs.'
    },
    'Capacity, operations, and evaluation': {
        'id': '7_LTU0LA374', 'title': 'RAG Evaluation: Precision, Recall, Faithfulness, RAGAS Explained Clearly', 'channel': 'Logical Lenses', 'length': '12:19', 'views': '56,769',
        'why': 'A focused explanation of retrieval and answer evaluation. Use its metrics as one layer, then separately measure index latency, recall, storage growth, and freshness under load.'
    },
}

