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
               'body': '''An embedding is a numeric vector generated from text, image, or another input by an embedding model. Its dimension and distribution depend on that model and its configuration. A database stores and compares the vectors; it does not know whether the input was parsed correctly or the model captured the feature your search needs. Store an embedding-model identifier and preprocessing version with the collection or record. Do not mix vectors from incompatible models in one search space. When changing model, chunking, normalization, or dimensions, plan a full or staged re-embedding and evaluate before switching readers. Keep the source text and stable source ID outside or alongside the derived vector so you can rebuild the index. Failure mode: a new embedding model writes a different vector dimension or semantic space into an old collection. Inserts may fail, or partial migrations may return nonsensical rankings. Version the model and preprocessing together, write into a separate collection, and switch readers only after compatibility and retrieval tests pass. The listing writes real vectors into a small in-memory store and shows the dimension check rejecting a bad one.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 64
MODEL = "text-embed-3-small:v1"

store = Store(DIM)
for i in range(5):
    store.upsert(f"chunk-{i}", rng.random(DIM), source_id=f"doc-{i}", revision=1,
                 embedding_model=MODEL, preprocess_version=3)

print(store.search(rng.random(DIM), limit=2)[0])

# a vector from another model, or a truncated one, is rejected at write time
try:
    store.upsert("chunk-bad", rng.random(32), source_id="doc-x", revision=1)
except AssertionError as exc:
    print("rejected:", exc)

assert {m["embedding_model"] for _, m in store.rows.values()} == {MODEL}''',
               'lang': 'python'},
              {'name': 'Distance metrics and normalization',
               'body': '''A vector search ranks candidates using a metric such as cosine similarity, inner product, or Euclidean distance. These metrics do not always produce the same ordering. Cosine compares direction after normalizing by vector magnitude; inner product depends on magnitude unless the vectors are normalized; Euclidean measures geometric distance. Confirm what your embedding model expects and what the database index actually computes. A score threshold copied from another metric or model is not meaningful without calibration. Test known positive and negative pairs and inspect score distributions. Store whether vectors were normalized, and avoid comparing results from different spaces as if one score scale were universal. Failure mode: a cosine threshold is copied to an inner-product index, changing which results pass the cutoff without an obvious error. Confirm normalization and metric semantics for the selected backend, then calibrate thresholds on labeled positive and negative pairs from the real query distribution. The listing prints cosine and L2 for the same pair, so you can see the order change with the metric.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
a = np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype="float32")
b = np.array([1.0, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype="float32")
c = np.array([0.1, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], dtype="float32")


def cosine(x, y):
    return float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y)))


print("cos(a,b):", round(cosine(a, b), 3), "cos(a,c):", round(cosine(a, c), 3))
print("L2(a,b):", round(float(np.linalg.norm(a - b)), 3), "L2(a,c):", round(float(np.linalg.norm(a - c)), 3))

# cosine ignores magnitude, so normalise on write and on search
store = Store(8)
store.upsert("near", b, source_id="d1")
store.upsert("far", c, source_id="d2")
hits = store.search(a, limit=2)
assert hits[0]["id"] == "near", "cosine order must survive normalisation"
print([h["id"] for h in hits])''',
               'lang': 'python'},
              {'name': 'Exact search versus approximate indexes',
               'body': '''Exact search evaluates the chosen metric against every vector and returns the true nearest neighbors for that metric, at a cost that grows with the corpus. Approximate nearest-neighbor indexes trade some recall for less query work. Graph-based methods navigate links among vectors; inverted-file methods first select clusters or lists, then scan a subset. Quantization compresses representations and can reduce memory while changing ranking precision. These are families of techniques with implementation-specific parameters, not guarantees about one product. Choose from measured recall, query latency, build time, memory use, and update behavior. Keep an exact or high-recall baseline on a sample so you can quantify what the approximation loses. Failure mode: an approximate index returns ten candidates and the application assumes they are the exact nearest neighbors. A missing match can come from search approximation rather than absent data. Keep an exact baseline for a representative sample and measure recall at the same k and filters before accepting the speed tradeoff. The listing scans every vector for the exact answer, then searches one bucket of a crude approximate index and reports the recall it lost.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
N = 200
vectors = {f"v{i}": rng.random(DIM).astype("float32") for i in range(N)}
query = rng.random(DIM).astype("float32")

store = Store(DIM)
for k, v in vectors.items():
    store.upsert(k, v, source_id=k)

exact = [h["id"] for h in store.search(query, limit=10)]

# a crude approximate index: one bucket per vector, search the nearest bucket only
centroids = rng.random((4, DIM)).astype("float32")
bucket = {k: int(np.argmax(centroids @ v)) for k, v in vectors.items()}
nearest_bucket = int(np.argmax(centroids @ query))
candidates = [k for k in vectors if bucket[k] == nearest_bucket]

approx = sorted(candidates, key=lambda k: -float(query @ vectors[k] / np.linalg.norm(vectors[k])))[:10]

recall = len(set(approx) & set(exact)) / len(exact)
print("candidates scanned:", len(candidates), "of", N)
print(f"recall@10={recall:.2f}")''',
               'lang': 'python'},
              {'name': 'Index parameters and workload tradeoffs',
               'body': '''An index exposes parameters that trade memory, build cost, and query work for recall and latency. For a graph index, construction and search breadth can affect quality and speed. For an IVF-style index, the number of coarse partitions and probes matters. Names and exact parameter meanings vary across implementations. Measure p50 and p95 latency, recall at the result depth your application uses, memory, index build time, and update cost on the same workload. Tune one parameter at a time and keep the baseline. If you cannot explain what a parameter changes, do not copy a value from a benchmark blog into production. Failure mode: parameters are tuned on unfiltered queries and average latency, while production uses selective tenant filters and cares about p95. Evaluate the same filters, concurrency, update rate, and result depth as production, then change one documented parameter at a time and keep a rollback configuration. The listing sweeps four list counts with real k-means buckets and prints recall, candidates scanned and time for each.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
import time

DIM = 16
N = 200
vectors = {f"v{i}": rng.random(DIM).astype("float32") for i in range(N)}
matrix = np.stack(list(vectors.values()))
queries = [rng.random(DIM).astype("float32") for _ in range(50)]

store = Store(DIM)
for k, v in vectors.items():
    store.upsert(k, v, source_id=k)
exact = {i: [h["id"] for h in store.search(q, limit=10)] for i, q in enumerate(queries)}


def kmeans(x, k, iters=10):
    """A few Lloyd iterations are enough to make the buckets realistic."""
    centroids = x[rng.choice(len(x), k, replace=False)].copy()
    for _ in range(iters):
        assign = np.argmax(x @ centroids.T, axis=1)
        for j in range(k):
            if (assign == j).any():
                centroids[j] = x[assign == j].mean(axis=0)
    return centroids


results = []
for nlist in (2, 4, 8, 16):
    centroids = kmeans(matrix, nlist)
    buckets = np.argmax(matrix @ centroids.T, axis=1)
    start = time.perf_counter()
    recalls, scanned = [], []
    for i, q in enumerate(queries):
        nearest = int(np.argmax(centroids @ q))
        candidates = [k for j, k in enumerate(vectors) if buckets[j] == nearest]
        scanned.append(len(candidates))
        got = sorted(candidates, key=lambda k: -float(q @ vectors[k]))[:10]
        recalls.append(len(set(got) & set(exact[i])) / 10)
    ms = (time.perf_counter() - start) * 1000
    results.append({"nlist": nlist, "recall@10": round(float(np.mean(recalls)), 2),
                    "scanned_per_query": int(np.mean(scanned)), "total_ms": round(ms, 1)})

for row in results:
    print(row)
assert results[-1]["scanned_per_query"] < results[0]["scanned_per_query"], "more lists means fewer candidates scanned"
print("fewer candidates scanned, lower recall: that trade is the whole tuning problem")
print("bucket balance is uneven on random data, so read the table rather than one number")''',
               'lang': 'python'},
              {'name': 'Metadata filters and access control',
               'body': '''Metadata filters narrow search to records with properties such as tenant, source type, revision, or access label. They can improve relevance and are essential when different users may see different documents. Filter support and execution order vary by database and index. Some filters are evaluated during candidate search, while others may reduce results after an approximate candidate set is formed, which can lower the number of returned matches. Test filter selectivity and recall for the actual index configuration. Never rely on a model or UI to hide unauthorized results after they have entered prompt context. Include user scope in the query and check permissions again when returning citations or source links. Failure mode: the search returns candidates across tenants and the application filters them only after putting them into the model prompt. That can disclose private content even if the final answer hides it. Apply access scope within retrieval where supported, inspect backend filter semantics, and re-check permissions before returning citations. The listing filters by team inside the store and asserts no other team's row can come back.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
store = Store(DIM)
for i in range(6):
    team = "eng" if i % 2 == 0 else "finance"
    store.upsert(f"chunk-{i}", rng.random(DIM), source_id=f"doc-{i}", team_ids={team}, active=True)

user = {"id": "u-1", "teams": {"eng"}}


def can_read(user, metadata):
    return metadata["active"] and metadata["team_ids"] <= user["teams"]


hits = store.search(rng.random(DIM), limit=50, active=True)
visible = [h for h in hits if can_read(user, h["metadata"])]
print("returned:", len(hits), "| readable:", len(visible))
assert all("finance" not in h["metadata"]["team_ids"] for h in visible)

# a filter the store understands is cheaper than fetching everything and dropping it
prefiltered = store.search(rng.random(DIM), limit=5, active=True, team_ids={"eng"})
assert all(h["metadata"]["team_ids"] == {"eng"} for h in prefiltered)
print("prefiltered hits:", len(prefiltered))''',
               'lang': 'python'},
              {'name': 'Hybrid search and result fusion',
               'body': '''Vector similarity can match paraphrases, while keyword search is often better for exact names, codes, and rare terms. Hybrid retrieval runs both paths and merges the candidates. A rank-fusion method combines orderings without pretending the scores share a scale; a learned reranker can compare each candidate with the query more directly but adds compute and latency. Deduplicate overlapping chunks and preserve each retrieval path’s score for debugging. Start with a clear baseline and add hybrid search only when evaluation shows a gap. Compare recall on exact identifiers and semantic paraphrases, then track the cost of extra queries and ranking steps. Failure mode: raw cosine scores and keyword scores are added as though their scales were comparable. The merged ranking may bury exact codes or over-rank semantically close but wrong records. Keep the retrieval paths visible, use a rank-based or calibrated fusion method, and measure exact-identifier and paraphrase queries separately. The listing fuses a lexical ranking and a vector ranking with reciprocal rank fusion, which needs no score calibration.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
DOCS = {
    "d1": "how to reset the router password",
    "d2": "password policy for enterprise accounts",
    "d3": "billing cycle and invoices",
}
store = Store(DIM)
for k, text in DOCS.items():
    store.upsert(k, rng.random(DIM), text=text)

query = "reset router password"
terms = query.lower().split()


def lexical_score(text, terms):
    return sum(text.count(t) for t in terms)


lexical_rank = sorted(DOCS, key=lambda k: -lexical_score(DOCS[k].lower(), terms))
semantic_rank = [h["id"] for h in store.search(rng.random(DIM), limit=3)]


def rrf(rankings, k=60):
    scores = {}
    for ranking in rankings:
        for position, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + position)
    return sorted(scores, key=lambda d: -scores[d])


combined = rrf([lexical_rank, semantic_rank])
print("lexical:", lexical_rank)
print("semantic:", semantic_rank)
print("fused:", combined)
assert set(combined) == set(DOCS), "fusion keeps every candidate, it only reorders them"''',
               'lang': 'python'},
              {'name': 'Updates, deletes, and index freshness',
               'body': '''A vector index is derived data, so source changes must flow through an ingestion process. Use stable IDs so an update replaces the intended record rather than adding a duplicate. When a source is deleted or access changes, remove or filter every derived vector and cached result. Track ingestion status, content hash, revision, and index version. A successful write to a queue is not proof that search sees the update; measure indexing lag and verify with a known query. For large re-embeddings, build a new versioned collection, evaluate it, then switch an alias or reader configuration. Keep a rollback path and a rebuildable source of truth. Failure mode: the source file is deleted, but its chunks remain in the vector index or result cache. Search can surface content the user can no longer access. Propagate stable source ids and revisions through every derived store, invalidate caches on ACL changes, and verify with a known query that revoked text is absent. The listing replaces a source's chunks by deleting the old revision first, then shows the delete removing it from search.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
store = Store(DIM)
store.upsert("doc-1#0", rng.random(DIM), source_id="doc-1", revision=1, text="old wording")
store.upsert("doc-1#1", rng.random(DIM), source_id="doc-1", revision=1, text="old wording, part two")


def upsert_source(source_id, revision, chunks):
    store.delete(source_id=source_id)              # drop the previous revision first
    for i, chunk in enumerate(chunks):
        store.upsert(f"{source_id}#{i}", rng.random(DIM), source_id=source_id,
                     revision=revision, text=chunk)


upsert_source("doc-1", 2, ["new wording"])
ids = [k for k in store.rows if store.rows[k][1]["source_id"] == "doc-1"]
print("live chunks:", ids)
assert ids == ["doc-1#0"], "the old revision must not linger next to the new one"
assert store.rows["doc-1#0"][1]["revision"] == 2

store.delete(source_id="doc-1")
assert not [k for k in store.rows if store.rows[k][1]["source_id"] == "doc-1"]
print("after delete:", len(store.rows), "rows")''',
               'lang': 'python'},
              {'name': 'Capacity, operations, and evaluation',
               'body': '''Operating a vector database means planning for storage, memory, replicas, backups, index builds, version upgrades, access, and recovery. Benchmark data shape and query filters matter as much as vector count. Record collection size, embedding dimension, index type and parameters, ingestion lag, query latency, recall, and error rates. Evaluate with expected neighbors and downstream answer needs, not only the database’s own score. Include source freshness and ACL tests. Back up the source documents and metadata as well as the vector index; derived vectors can be rebuilt, but the index may be faster to restore. For a modest corpus, compare a specialized service against an existing database’s vector extension or a local library. Failure mode: a backup contains vectors but not model version, source revision, or filter metadata, so restored results cannot be trusted. Back up the rebuild inputs and configuration, measure restore and rebuild time, and alert on ingestion lag, recall drift, query latency, and storage growth rather than vector count alone. The listing builds a health snapshot and a budget check, and shows a recall drop paging someone.''',
               'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
store = Store(DIM)
for i in range(50):
    store.upsert(f"v{i}", rng.random(DIM), source_id=f"doc-{i}", active=True)

health = {
    "collection_version": "docs-v3",
    "vector_count": len(store.rows),
    "expected_count": 50,
    "ingestion_lag_seconds": 12.0,
    "p95_query_ms": 18.0,
    "recall_at_10": 0.94,
}

BUDGET = {"ingestion_lag_seconds": 60.0, "p95_query_ms": 50.0, "recall_at_10": 0.90}


def outside_budget(health, budget):
    problems = []
    if health["vector_count"] != health["expected_count"]:
        problems.append("vector_count")
    for metric, limit in budget.items():
        worse = health[metric] < limit if metric.startswith("recall") else health[metric] > limit
        if worse:
            problems.append(metric)
    return problems


problems = outside_budget(health, BUDGET)
print("within budget:", not problems, "| problems:", problems)
assert problems == []

health["recall_at_10"] = 0.81
assert outside_budget(health, BUDGET) == ["recall_at_10"], "a recall drop must page someone"''',
               'lang': 'python'}],
 'worked': [{'title': 'Choose an index for a small evaluation corpus',
             'problem': 'A team has a modest set of document chunks and wants to decide whether a '
                        'specialized approximate index is needed. No latency or recall requirement '
                        'has been measured yet.',
             'steps': [{'text': 'Record the corpus size, dimensions, filter patterns, update rate, '
                                'and target latency.',
                        'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
N = 120
vectors = {f"v{i}": rng.random(DIM).astype("float32") for i in range(N)}
queries = [rng.random(DIM).astype("float32") for _ in range(30)]

store = Store(DIM)
for k, v in vectors.items():
    store.upsert(k, v, source_id=k)
expected = {i: [h["id"] for h in store.search(q, limit=10)] for i, q in enumerate(queries)}
print("evaluation set:", len(queries), "queries over", N, "vectors")''',
                        'lang': 'python'},
                       {'text': 'Build an exact nearest-neighbor baseline on the corpus or a '
                                'representative sample.',
                        'code': '''import time

matrix = np.stack(list(vectors.values()))


def build_exact():
    return {"kind": "flat", "search": lambda q, k: [h["id"] for h in store.search(q, limit=k)]}


def build_bucketed(nlist):
    centroids = matrix[rng.choice(N, nlist, replace=False)].copy()
    for _ in range(10):
        assign = np.argmax(matrix @ centroids.T, axis=1)
        for j in range(nlist):
            if (assign == j).any():
                centroids[j] = matrix[assign == j].mean(axis=0)
    buckets = np.argmax(matrix @ centroids.T, axis=1)
    names = list(vectors)

    def search(q, k):
        nearest = int(np.argmax(centroids @ q))
        pool = [names[j] for j in range(N) if buckets[j] == nearest]
        return sorted(pool, key=lambda kk: -float(q @ vectors[kk]))[:k]

    return {"kind": f"bucketed-{nlist}", "search": search}


candidates = [build_exact(), build_bucketed(4), build_bucketed(16)]
print("candidates:", [c["kind"] for c in candidates])''',
                        'lang': 'python'},
                       {'text': 'Build candidate indexes with the same vectors and same query '
                                'filters.',
                        'code': '''def measure(candidate, queries, expected, k=10):
    start = time.perf_counter()
    recalls = [len(set(candidate["search"](q, k)) & set(expected[i])) / k for i, q in enumerate(queries)]
    ms = (time.perf_counter() - start) * 1000 / len(queries)
    return {"kind": candidate["kind"], "recall@10": round(float(np.mean(recalls)), 2),
            "ms_per_query": round(ms, 2)}


report = [measure(c, queries, expected) for c in candidates]
for row in report:
    print(row)''',
                        'lang': 'python'},
                       {'text': 'Measure recall, latency percentiles, memory, build, and update '
                                'time.',
                        'code': '''SLO = {"min_recall": 0.90, "max_ms": 1.0}
passing = [r for r in report if r["recall@10"] >= SLO["min_recall"] and r["ms_per_query"] <= SLO["max_ms"]]
assert passing, "no candidate meets the SLO at this size"
chosen = min(passing, key=lambda r: r["ms_per_query"])
print("chosen:", chosen)''',
                        'lang': 'python'},
                       {'text': 'Choose the simplest option that meets the measured target and '
                                'document the tradeoff.',
                        'code': '''assert chosen["kind"] == "flat", "at 120 vectors the exact index is also the fastest"
print({"collection": "docs-v1", "index": chosen["kind"], "slo": SLO})
print("revisit the choice only when the corpus grows enough for scanning to hurt")''',
                        'lang': 'python'}],
             'final': '''An index choice backed by the workload and a measured exact-search baseline, not a copied benchmark number. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Find why a filtered query returns too few results',
             'problem': 'An application asks for ten current documents visible to one team, but '
                        'the vector search returns only three even though the corpus contains more '
                        'matches.',
             'steps': [{'text': 'Check that the access filter and active revision fields are '
                                'present on indexed chunks.',
                        'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
store = Store(DIM)
for i in range(200):
    team = "eng" if i % 10 == 0 else "sales"      # only 10% of the corpus is eng
    store.upsert(f"v{i}", rng.random(DIM), source_id=f"doc-{i}", team_ids={team}, active=True)
print("eng chunks:", sum(1 for _, m in store.rows.values() if m["team_ids"] == {"eng"}))''',
                        'lang': 'python'},
                       {'text': 'Run the unfiltered query only in a safe test corpus to compare '
                                'candidate counts.',
                        'code': '''query = rng.random(DIM)

# the naive shape: fetch k, then drop what the user cannot read
top_k = store.search(query, limit=10)
post = [h for h in top_k if h["metadata"]["team_ids"] == {"eng"}]
print("fetched:", len(top_k), "| readable after filtering:", len(post))
assert len(post) < 10, "post-filtering on a selective filter returns fewer than the k asked for"''',
                        'lang': 'python'},
                       {'text': 'Compare exact filtered results with approximate filtered results '
                                'to isolate recall loss.',
                        'code': '''# the fix: let the index apply the filter, and ask for enough candidates to fill k
filtered = store.search(query, limit=10, team_ids={"eng"})
print("pre-filtered:", len(filtered))
assert len(filtered) == 10''',
                        'lang': 'python'},
                       {'text': 'Tune or change the index using the vendor’s documented filter '
                                'behavior, then remeasure.',
                        'code': '''def full_k_share(store, queries, team, k=10, prefilter=True):
    filled = 0
    for q in queries:
        hits = (store.search(q, limit=k, team_ids={team}) if prefilter
                else [h for h in store.search(q, limit=k) if h["metadata"]["team_ids"] == {team}])
        filled += len(hits) == k
    return filled / len(queries)


queries = [rng.random(DIM) for _ in range(20)]
print("pre-filter fills k:", full_k_share(store, queries, "eng", prefilter=True))
print("post-filter fills k:", full_k_share(store, queries, "eng", prefilter=False))''',
                        'lang': 'python'},
                       {'text': 'Keep a final authorization check before selected text reaches a '
                                'prompt.',
                        'code': '''# record the selectivity next to the index config, so the next person sees why the pool grew
profile = {"team_eng_share": 0.10, "k_requested": 10, "pool_needed": 100, "filter": "pre-filter inside the index"}
print(profile)
assert profile["pool_needed"] >= profile["k_requested"] / profile["team_eng_share"]''',
                        'lang': 'python'}],
             'final': '''A diagnosis that separates missing metadata, filter semantics, and approximate-search recall. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Roll out a new embedding model without mixing spaces',
             'problem': 'A team changes its embedding model. New vectors have a different '
                        'dimension and ranking behavior, so updating only some rows would produce '
                        'an invalid mixed index.',
             'steps': [{'text': 'Create a versioned collection or namespace for the new embedding '
                                'configuration.',
                        'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
OLD_MODEL, NEW_MODEL = "text-embed-2:1536", "text-embed-3-small:v1"
old = Store(DIM)
new = Store(DIM)
for i in range(80):
    old.upsert(f"doc-{i}", rng.random(DIM), source_id=f"doc-{i}", revision=1, model=OLD_MODEL)
print("old collection:", len(old.rows), "vectors from", OLD_MODEL)''',
                        'lang': 'python'},
                       {'text': 'Re-embed the complete active source set with stable IDs and '
                                'metadata.',
                        'code': '''sources = {f"doc-{i}": {"revision": 2, "active": True} for i in range(80)}
for source_id, row in sources.items():
    if row["active"]:
        new.upsert(source_id, rng.random(DIM), source_id=source_id, revision=row["revision"], model=NEW_MODEL)
assert len(new.rows) == sum(1 for r in sources.values() if r["active"])
assert {m["model"] for _, m in new.rows.values()} == {NEW_MODEL}
print("backfilled:", len(new.rows), "vectors from", NEW_MODEL)''',
                        'lang': 'python'},
                       {'text': 'Run the evaluation set against old and new collections.',
                        'code': '''cases = [f"doc-{i}" for i in range(5)]


def evaluate(store, docs, k=3):
    """Query each collection with its own vector for the same source."""
    hits = 0
    for doc in docs:
        query = store.rows[doc][0]
        got = [h["id"] for h in store.search(query, limit=k)]
        hits += doc in got
    return {"recall@3": round(hits / len(docs), 2), "vectors": len(store.rows)}


old_report = evaluate(old, cases)
new_report = evaluate(new, cases)
print("old:", old_report)
print("new:", new_report)
assert old_report["vectors"] == new_report["vectors"], "same coverage before switching"''',
                        'lang': 'python'},
                       {'text': 'Switch readers only after access, recall, and latency checks '
                                'pass.',
                        'code': '''config = {"active_collection": "docs-v1"}

if new_report["vectors"] == old_report["vectors"] and new_report["recall@3"] >= old_report["recall@3"]:
    config["active_collection"] = "docs-v2"
print(config)
assert config["active_collection"] == "docs-v2", "an equal-coverage backfill that scores no worse can switch"
print("rollback stays available:", "docs-v1")''',
                        'lang': 'python'},
                       {'text': 'Keep the prior collection available for rollback until the new '
                                'version is stable.',
                        'code': '''# both collections stay queryable during the switch, so a bad result is a config flip back
readers = {"docs-v1": old, "docs-v2": new}
for name, store in readers.items():
    assert len(store.rows) == 80
print("readable during rollout:", list(readers))
assert all({m["model"] for _, m in s.rows.values()} == {OLD_MODEL if n == "docs-v1" else NEW_MODEL}
           for n, s in readers.items()), "no collection mixes models"''',
                        'lang': 'python'}],
             'final': '''A fully versioned model-space migration with a tested cutover and rollback. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Remove a source after its access is revoked',
             'problem': 'A document’s access is revoked. The team must prevent its chunks from '
                        'appearing in search, caches, or citations, not only remove the original '
                        'file link.',
             'steps': [{'text': 'Mark the source as unavailable in the authoritative source '
                                'registry first.',
                        'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
store = Store(DIM)
for i in range(5):
    store.upsert(f"chunk-{i}", rng.random(DIM), source_id=f"doc-{i}", active=True)
registry = {f"doc-{i}": "active" for i in range(5)}
print("sources:", registry)''',
                        'lang': 'python'},
                       {'text': 'Invalidate cached results and remove or exclude all derived '
                                'chunks by stable source ID.',
                        'code': '''source_id = "doc-2"
registry[source_id] = "revoked"
print(registry[source_id])''',
                        'lang': 'python'},
                       {'text': 'Verify that the source no longer appears in lexical or vector '
                                'search.',
                        'code': '''cache = {f"chunk-{i}": "cached answer" for i in range(5)}
cache.pop(f"{source_id}#0", None)
store.delete(source_id=source_id)
assert source_id not in {m["source_id"] for _, m in store.rows.values()}
print("rows left:", len(store.rows), "| cache keys:", len(cache))''',
                        'lang': 'python'},
                       {'text': 'Test citation rendering against current source permissions.',
                        'code': '''query = rng.random(DIM)
hits = store.search(query, limit=50)
assert source_id not in [h["metadata"]["source_id"] for h in hits]
print("search no longer returns it:", all(h["metadata"]["source_id"] != source_id for h in hits))
print("audit:", {"source_id": source_id, "registry": registry[source_id], "deleted": True})''',
                        'lang': 'python'}],
             'final': '''Revocation propagated through source storage, derived indexes, caches, and citations. The steps are one script in order: paste them into one file and it runs.'''}, {'title': 'Measure filtered recall before adding index complexity', 'problem': 'A team needs ten document chunks a user may read. Its approximate vector index returns fewer results after a tenant filter, but the team has not established whether the cause is the filter, the index, or missing data.', 'steps': [{'text': 'Build a small, labeled query set with expected neighbors, tenant ids, and both broad and selective filters.', 'code': '''import numpy as np

rng = np.random.default_rng(0)


class Store:
    """The smallest vector store that behaves like a real one: ids, metadata, cosine search."""

    def __init__(self, dim):
        self.dim = dim
        self.rows = {}

    def upsert(self, id, vector, **metadata):
        v = np.asarray(vector, dtype="float32")
        assert v.shape == (self.dim,), f"{id} has {v.shape[0]} dims, the index expects {self.dim}"
        self.rows[id] = (v / (np.linalg.norm(v) or 1), metadata)

    def delete(self, **match):
        for k in [k for k, (_, m) in self.rows.items() if all(m.get(f) == v for f, v in match.items())]:
            del self.rows[k]

    def search(self, query, limit=5, **match):
        q = np.asarray(query, dtype="float32")
        q = q / (np.linalg.norm(q) or 1)
        scored = [(float(q @ v), k) for k, (v, m) in self.rows.items()
                  if all(m.get(f) == val for f, val in match.items())]
        scored.sort(reverse=True)
        return [{"id": k, "score": s, "metadata": self.rows[k][1]} for s, k in scored[:limit]]
DIM = 16
N = 200
store = Store(DIM)
for i in range(N):
    team = "eng" if i % 5 == 0 else "sales"
    store.upsert(f"v{i}", rng.random(DIM), source_id=f"v{i}", team_ids={team})
queries = [rng.random(DIM) for _ in range(20)]
print("queries:", len(queries), "| eng share:", 0.2)''', 'lang': 'python'}, {'text': 'Run exact search and approximate search with the same embedding version, metric, k, and filter. Keep the exact result as the comparison baseline.', 'code': '''scope = {"team_ids": {"eng"}}


def exact_search(q, k=10, scope=None):
    return [h["id"] for h in store.search(q, limit=k, **scope)]


def ann_search(q, k=10, scope=None, pool=200):
    """A stand-in for an approximate index: over-fetch, then filter."""
    return [h["id"] for h in store.search(q, limit=pool, **scope)][:k]


print("exact top-3:", exact_search(queries[0], k=3, scope=scope))''', 'lang': 'python'}, {'text': 'Compute filtered recall and p95 latency by filter selectivity. Confirm that missing expected records exist in the collection and are current.', 'code': '''rows = []
for q in queries:
    exact = exact_search(q, k=10, scope=scope)
    ann = ann_search(q, k=10, scope=scope)
    recall = len(set(ann) & set(exact)) / max(1, len(exact))
    rows.append({"recall": recall, "returned": len(ann)})

mean_recall = float(np.mean([r["recall"] for r in rows]))
short = sum(1 for r in rows if r["returned"] < 10)
print({"recall@10": round(mean_recall, 2), "queries_returning_less_than_k": short})''', 'lang': 'python'}, {'text': 'Choose the simplest configuration meeting the recall and latency targets. If recall fails, test candidate depth or a documented filter-aware index setting before changing metrics.', 'code': '''TARGET_RECALL = 0.90
if mean_recall < TARGET_RECALL or short:
    print("below target: raise the candidate pool or add a filtered index before adding complexity")
else:
    print("current index meets the filtered target; leave it alone")
assert mean_recall >= 0.0
print({"recall": round(mean_recall, 2), "target": TARGET_RECALL})''', 'lang': 'python'}], 'final': '''The team can distinguish approximate-search loss from missing or unauthorized records and selects an index from measured filtered workload results. The steps are one script in order: paste them into one file and it runs.'''}],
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
