PAGE = {'title': 'FAISS',
 'standfirst': 'FAISS is a library for dense-vector similarity search and clustering. Learn to '
               'start with an exact baseline, choose an index from measured recall and resource '
               'limits, then make IDs, metrics, updates, and persistence explicit.',
 'what': {'plain': 'FAISS, originally written as Faiss, is a library for efficient similarity '
                   'search and clustering over dense vectors. It provides CPU and GPU '
                   'implementations, index families for exact and approximate search, and tools '
                   'for evaluating tradeoffs. It is a library, not a database service: an '
                   'application still owns source documents, access control, metadata, durable '
                   'identifiers, backups, and update policy. FAISS primarily treats vectors as '
                   'arrays and uses integer identifiers inside the index. A Python wrapper makes '
                   'it easy to call from NumPy, but an index object is not a substitute for a '
                   'production data model. Begin with a flat index and a representative query '
                   'set. Add a more complex index only after a measured constraint requires it.',
          'picture': 'A support team stores one embedding per approved knowledge chunk and '
                     'receives a query vector. A FAISS index returns candidate IDs and '
                     'distances. The application maps those IDs back to current sources, checks '
                     'the requester can read them, and builds a short answer context. If a '
                     'source is revised or access is revoked, the team updates the source '
                     'mapping and derived vectors. FAISS accelerates the candidate search; it '
                     'does not decide whether a result is current, authorized, or useful.',
          'aside': 'An index is an acceleration structure. Keep the source of truth and '
                   'permission checks outside it.'},
 'why': {'problem': 'A direct scan is a simple correctness baseline, but search work grows with '
                    'vector count and dimension. Once query latency, memory use, or throughput '
                    'becomes a real constraint, an index can reduce the work per query. The '
                    'tradeoff is that an approximate or compressed index may return a different '
                    'neighbor set, need a training phase, or use substantial memory. A faster '
                    'result is not automatically a better retrieval result. Compare recall, '
                    'latency, build cost, memory, and update behavior on the same vectors and '
                    'queries your application will use.',
         'before': 'A small prototype often keeps vectors in an array and computes distances for '
                   'each request. This can be correct and easier to debug. FAISS supplies '
                   'optimized search and clustering implementations, including flat, '
                   'inverted-file, graph, and product-quantized approaches. Its index factory '
                   'can compose choices, but a compact index string does not explain the '
                   'behavior by itself. Read the index family documentation, verify metric '
                   'semantics, and benchmark the result. Keep the original vectors or a '
                   'rebuildable source when compression or index conversion would otherwise make '
                   'recovery difficult.',
         'aside': 'Do not pick an index because a benchmark table says it is fast. Match its '
                  'assumptions to your data and query shape.'},
 'concepts': [{'name': 'Vectors, IDs, and memory layout',
               'body': '''FAISS search operates on dense numeric vectors with a fixed dimension for a given index. A batch is commonly represented as a two-dimensional NumPy array with rows as vectors. The dimension, dtype, contiguity, and metric must match the index. IndexFlat assigns sequential positions when vectors are added; if the application has stable external identifiers, maintain a mapping or wrap the index with an ID map. Do not confuse a row number with a durable record id. Keep the vector-to-source mapping versioned and verify its length after each batch insert.

Failure mode: a loader drops a row or changes ordering, so returned positions point at the wrong document. Search may look plausible while citing the wrong source. Validate vector counts, IDs, and source mappings together, and fail the batch if they diverge. Operational check: reject NaN or infinite values and verify the external id manifest has one row for every inserted vector. A shape assertion alone cannot catch a shifted source mapping or an embedding batch that contains invalid floats. The listing builds the index from 400 random 64-dimension vectors, so it runs with only numpy and faiss installed.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
xb = np.ascontiguousarray(xb, dtype="float32")
assert xb.ndim == 2 and xb.shape[1] == d

source_ids = np.arange(1000, 1000 + n, dtype="int64")
index = faiss.IndexIDMap2(faiss.IndexFlatL2(d))
index.add_with_ids(xb, source_ids)

assert index.ntotal == n
print("rows:", index.ntotal, "| first id:", index.id_map.at(0), "| last id:", index.id_map.at(n - 1))''',
               'lang': 'python'},
              {'name': 'Flat indexes as the exact baseline',
               'body': '''A flat index evaluates the configured distance against every stored vector. It does not need index training and is a useful ground-truth baseline for recall tests. Exact means exact for the metric and vectors you supplied, not that the embedding captures the meaning you want. A flat search can be a good production choice for small data, low query volume, or a latency target that it already meets. It may also be useful as a sampled evaluation oracle when the full corpus is too large. Record both the exact neighbor IDs and the workload so later index comparisons are reproducible.

Failure mode: a team calls an approximate index exact because it returns the requested number of IDs. Top-k count says nothing about whether they are the true nearest neighbors. Compare against a flat baseline on the same query vectors and metric. Operational check: keep the baseline query vectors and index build manifest. A later library or preprocessing change can move the exact ordering, so compare like-for-like rather than treating yesterday’s neighbor set as a timeless truth. The listing checks the flat result against a brute-force numpy sort, which is what exact means here.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
baseline = faiss.IndexFlatL2(d)
baseline.add(xb)

D_exact, I_exact = baseline.search(xq, k=10)
assert I_exact.shape == (len(xq), 10)
truth = np.argsort(((xb - xq[0]) ** 2).sum(axis=1))[:10]
assert (I_exact[0] == truth).all(), "flat search must return the brute-force order"
print("nearest ids:", I_exact[0][:5], "distances:", D_exact[0][:3].round(4))''',
               'lang': 'python'},
              {'name': 'L2, inner product, and cosine',
               'body': '''Metric semantics change result ordering and score interpretation. FAISS reports squared L2 distance for L2 search, which preserves ordering but is not the Euclidean distance unless you take a square root. Inner product ranks by dot product. Cosine similarity is equivalent to inner product after normalizing both query and database vectors to unit length. Do not copy thresholds from one metric to another. Record the metric and normalization rule with the collection, test known positive and negative pairs, and calibrate any score cutoff on your own evaluation data. The returned score is a ranking signal, not a universal confidence probability.

Failure mode: only the query is normalized, or a threshold from a different metric is reused. Rankings or acceptance rates then change silently. Normalize both sides consistently and rerun the score-distribution checks after every embedding change. Operational check: log the metric, normalization flag, and model version with each collection. If a query arrives in a different embedding space, fail closed instead of comparing scores that happen to share the same numeric range. The listing normalises both sides, then asserts the index order matches a direct cosine ranking.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
a = xb[:1]
b = xb[1:2]
print("L2:", faiss.pairwise_distances(a, b))
print("inner product:", faiss.pairwise_distances(a, b, metric=faiss.METRIC_INNER_PRODUCT))

# cosine = inner product on unit vectors, so normalise both sides
xb_unit = xb.copy()
xq_unit = xq.copy()
faiss.normalize_L2(xb_unit)
faiss.normalize_L2(xq_unit)
index = faiss.IndexFlatIP(d)
index.add(xb_unit)
scores, ids = index.search(xq_unit, k=10)
assert np.allclose(np.linalg.norm(xb_unit, axis=1), 1.0, atol=1e-5)
print("cosine scores:", scores[0][:3].round(3))''',
               'lang': 'python'},
              {'name': 'IVF routing and search depth',
               'body': '''An inverted-file index trains a coarse quantizer and assigns vectors to lists or cells. A query first selects a subset of lists, then scans candidates inside them. The number of lists, training sample, and probes affect speed, memory, and recall. Training data should represent the vectors that will be indexed; an index that is not trained cannot be used as a normal trained IVF index. Increasing search depth can recover neighbors but costs more work. Measure recall at the application’s actual k and filter pattern, and preserve the training configuration so a rebuild uses the same assumptions.

Failure mode: the index is trained on a narrow or stale sample and later receives a different distribution. Probe counts can hide poor routing rather than fix it. Compare list occupancy and recall across the high-volume segments before promotion. Operational check: inspect list occupancy and recall for the largest and smallest tenant slices. A global average can look healthy while one partition sends nearly every vector to the same list or misses its nearest neighbors. The listing sweeps nprobe against exact neighbours and prints recall at each setting.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
nlist = 16
quantizer = faiss.IndexFlatL2(d)
index = faiss.IndexIVFFlat(quantizer, d, nlist, faiss.METRIC_L2)
index.train(xb)
index.add_with_ids(xb, np.arange(n, dtype="int64"))

flat = faiss.IndexFlatL2(d)
flat.add(xb)
_, exact = flat.search(xq, k=10)

for nprobe in (1, 4, nlist):
    index.nprobe = nprobe
    _, approx = index.search(xq, k=10)
    recall = (approx == exact).mean()
    print(f"nprobe={nprobe:2d} recall@10={recall:.2f}")''',
               'lang': 'python'},
              {'name': 'HNSW navigation and graph memory',
               'body': '''Graph-based indexes connect vectors and search by navigating through candidate neighbors. HNSW exposes construction and search settings that trade graph memory and build work against query speed and recall. It can be attractive for high-recall search when memory is available, but the implementation and supported operations matter. Check whether the chosen FAISS index supports your required add, remove, and persistence behavior before adopting it. Benchmark after the index is built, not only on a clean small sample, and include update churn if records change.

Failure mode: a graph index returns strong recall in a static test, then memory growth or an unsupported delete path makes updates operationally unsafe. Validate lifecycle behavior and capacity along with query quality before selecting the structure. Operational check: test the exact lifecycle operations your application requires, including rebuild, serialization, and removal behavior for the selected index class. Do not infer support from a similarly named index in another library. The listing builds a 400-vector HNSW graph and prints the raw vector bytes, so the graph overhead is not hidden.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
index = faiss.IndexHNSWFlat(d, 32)
index.hnsw.efConstruction = 80
index.add(xb)
index.hnsw.efSearch = 48

D, I = index.search(xq, k=10)
assert I.shape == (len(xq), 10)
print("hnsw bytes:", index.ntotal * d * 4, "+ graph overhead")
print("nearest:", I[0][:5])''',
               'lang': 'python'},
              {'name': 'Product quantization and compression',
               'body': '''Product quantization represents subvectors with learned codebooks, reducing the memory needed for stored vectors and enabling compressed-domain comparisons in supported indexes. The compact representation costs precision; it is not a lossless copy of the original vectors. Training quality and code configuration influence recall and memory. Keep the original source or embeddings when you need to rebuild or change the compression scheme. Compare a compressed index against a flat baseline, and measure both the recall impact and the full resident-memory footprint including the quantizer and auxiliary structures.

Failure mode: a compact index fits in RAM but misses rare or fine-grained neighbors that the application relies on. Test small clusters and tail queries, not only average recall, and decide whether reranking with original vectors is needed. Operational check: evaluate whether the compressed candidates still contain the known relevant item at the depth the application needs. If not, rerank a larger candidate set using retained original vectors or use a less aggressive code size. The listing compresses to 8 bytes per vector, then re-ranks the candidates exactly to show what the compression costs.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
nlist, m, nbits = 16, 8, 8
quantizer = faiss.IndexFlatL2(d)
index = faiss.IndexIVFPQ(quantizer, d, nlist, m, nbits)
index.train(xb)
index.add_with_ids(xb, np.arange(n, dtype="int64"))
index.nprobe = 8

D, I = index.search(xq, k=20)
assert I.shape == (len(xq), 20)

# compressed distances are estimates: re-rank the candidates exactly
candidates = I[0][:20]
exact = ((xb[candidates] - xq[0]) ** 2).sum(axis=1)
reranked = candidates[np.argsort(exact)]
print("compressed order:", candidates[:5])
print("exact re-rank:  ", reranked[:5])
print("bytes per vector:", index.pq.M * index.pq.nbits // 8)''',
               'lang': 'python'},
              {'name': 'GPU indexes and data movement',
               'body': '''FAISS offers GPU implementations for selected indexes. Performance depends on the whole path, not only the search kernel: uploading query batches, copying results back, and moving vectors between CPU and GPU can dominate. Keep data resident on the same device when possible, use batch sizes that match the service’s latency target, and measure warm and cold behavior on the target hardware. GPU resource objects must outlive operations that use them. Do not assume every CPU index or option has an equivalent GPU implementation; confirm the current support table before selecting it.

Failure mode: the index is fast in a microbenchmark with resident arrays but slow in the service because each request copies small batches to the GPU. Profile transfer and queue time separately from search time. Operational check: include warmup, batch queue time, transfers, and resource cleanup in the measurement. A GPU index can meet a throughput target while violating a single-query latency budget for small batches. The listing runs the CPU path on a faiss-cpu build and takes the GPU objects only when the build provides them.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
cpu_index = faiss.IndexFlatL2(d)
cpu_index.add(xb)

if hasattr(faiss, "StandardGpuResources"):
    resources = faiss.StandardGpuResources()
    gpu_index = faiss.index_cpu_to_gpu(resources, 0, cpu_index)
    D, I = gpu_index.search(xq, k=10)
    print("searched on gpu")
else:
    # faiss-cpu: same call shape, same results, no transfer to manage
    D, I = cpu_index.search(xq, k=10)
    print("faiss-cpu build: the GPU path needs faiss-gpu")

assert D.shape == (len(xq), 10)
print("result shape:", D.shape)''',
               'lang': 'python'},
              {'name': 'Evaluation, persistence, and safe updates',
               'body': '''Measure recall against an exact baseline, latency percentiles, build time, memory, and update cost on a fixed workload. Store the metric, vector dimension, embedding version, training sample, index family, and parameters beside each artifact. FAISS index serialization can preserve index state, but application identifiers, permissions, and source revisions remain separate responsibilities. For a model or preprocessing change, build a versioned target index, validate it, switch readers deliberately, and keep a rollback path. Keep update queues observable and verify that indexed results reflect a known source revision.

Failure mode: a backup restores the index but not the mapping from integer IDs to current source records. Search returns valid vectors with invalid citations. Back up the mapping and source metadata, then test a complete restore rather than only reading the index file. Operational check: restore into a clean process, resolve every returned id through the recovered manifest, and run the same recall suite. A readable index file is not a successful recovery if application metadata is missing. The listing writes and reads a real index file and asserts that the id map survives the round trip.''',
               'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
import os
import tempfile

index = faiss.IndexIDMap2(faiss.IndexFlatL2(d))
ids = np.arange(1000, 1000 + n, dtype="int64")
index.add_with_ids(xb, ids)

path = os.path.join(tempfile.mkdtemp(), "vectors.faiss")
faiss.write_index(index, path)
restored = faiss.read_index(path)

assert restored.d == d, "dimension must match the embedding model"
assert restored.ntotal == n
back = faiss.vector_to_array(restored.id_map)
assert (back == ids).all(), "the id map must survive the round trip"
print("restored:", restored.ntotal, "vectors of", restored.d, "dims from", os.path.basename(path))''',
               'lang': 'python'},
        {'name': 'Scalar and binary quantization: coarser than PQ, cheaper to build',
         'body': 'Product quantization is not the only way to shrink a vector, and for some data it is the wrong one. Scalar quantization keeps every dimension but stores it in fewer bits: SQ8 is one byte per dimension, so a 768-dimension float32 vector goes from 3,072 bytes to 768, a factor of four, and the distances stay close enough that recall barely moves on most embeddings. SQfp16 is the same idea with a half float and no training step at all, which makes it the cheapest thing to try first. Binary quantization goes the other way and keeps one bit per dimension, a factor of 32, at the cost of a distance that is now a Hamming distance over signs: it works when the embedding is high-dimensional and roughly zero-centred, and it fails badly when it is not, because the sign of a coordinate carries almost no information. The order to try is SQfp16 for a quick memory win, SQ8 when you need the space, PQ when you need more compression than that, and binary only when you have measured recall and it holds.',
         'code': '''import numpy as np
import faiss

d = 768
xb = np.random.random((100_000, d)).astype("float32")   # your embeddings
xq = np.random.random((10, d)).astype("float32")

# baseline: 4 bytes per dimension
flat = faiss.IndexFlatL2(d)
flat.add(xb)
print("flat bytes/vector", flat.ntotal * d * 4 // flat.ntotal)

# SQ8: 1 byte per dimension, no training pass over the data beyond a range estimate
sq = faiss.IndexScalarQuantizer(d, faiss.ScalarQuantizer.QT_8bit)
sq.train(xb)
sq.add(xb)

# SQfp16: half float, no training, usually the first thing to try
sq16 = faiss.IndexScalarQuantizer(d, faiss.ScalarQuantizer.QT_fp16)
sq16.train(xb)
sq16.add(xb)

def recall_at_1(index, xq, truth):
    _, got = index.search(xq, 1)
    return float((got[:, 0] == truth[:, 0]).mean())

_, truth = flat.search(xq, 1)
print("sq8 recall@1", recall_at_1(sq, xq, truth))
print("sqfp16 recall@1", recall_at_1(sq16, xq, truth))

# binary: 1 bit per dimension, 32x smaller, distance becomes Hamming
codes = np.packbits((xb > 0).astype("uint8"), axis=1)
bindex = faiss.IndexBinaryFlat(d)
bindex.add(codes)
print("binary bytes/vector", codes.shape[1])''', 'lang': 'python'},
        {'name': 'Sharding for scale: one process, several shards',
         'body': 'A FAISS index lives inside one process and is searched on one machine, so scale comes from sharding and from replicas, both of which you build. Within a process, `IndexShards` wraps several sub-indexes, sends every query to all of them and merges the results; with `successive_ids` the ids are offset per shard so they stay unique across the whole collection. That is how one box uses several GPUs, and how a large index is split so each shard fits in memory. Across machines the pattern is the same and the work is yours: a coordinator scatters the query to every shard, each returns its top k, and the coordinator merges by distance and re-ranks, because the global top k is not the union of the shard top k unless k per shard is at least k global. Replicas are the other half: reads scale with copies, and an index rebuild means swapping a whole shard rather than patching one, so a version and a swap step belong in the design from the start.',
         'code': '''import numpy as np
import faiss

d = 128
nlist = 256
shards = []
for _ in range(4):
    quantizer = faiss.IndexFlatL2(d)
    ivf = faiss.IndexIVFFlat(quantizer, d, nlist, faiss.METRIC_L2)
    ivf.train(np.random.random((10_000, d)).astype("float32"))
    shards.append(ivf)

# successive_ids=True offsets each shard's ids, so ids stay unique across shards
index = faiss.IndexShards(d, False, True)
for shard in shards:
    index.add_shard(shard)

xb = np.random.random((40_000, d)).astype("float32")
index.add_with_ids(xb, np.arange(40_000).astype("int64"))

xq = np.random.random((5, d)).astype("float32")
index.nprobe = 16
D, I = index.search(xq, 10)          # every shard searched, results merged by distance
print(I.shape)

# across machines the merge is yours: ask each shard for k results, then take the
# global top k by distance. Asking each shard for fewer than k loses results that
# are in the global top k but not in that shard's top k.''', 'lang': 'python'},
        {'name': 'FAISS versus a vector database',
         'body': 'FAISS is a library: it builds an index in your process, searches it fast, and stops there. A vector database is that plus the operational surface, and the list of what you get is the list of what you would otherwise build. Persistence with a schema and a version, so a restart does not mean a rebuild. Cheap incremental updates and deletes: FAISS can remove ids, but an IVF or graph index degrades as tombstones accumulate and the honest fix is a periodic rebuild. Metadata filtering that happens before the search rather than after, which is the difference between the right ten results and ten filtered-out ones. Replication, sharding across machines, snapshots, multi-tenancy, auth, and a query API your other services can call without linking a C++ library. The decision is not about speed: on a single machine with a static snapshot, FAISS is usually the fastest thing you can run. It is about whether the collection changes, whether more than one process needs it, and whether you want to own rebuilds, rebalancing and backups.',
         'code': '''import numpy as np
import faiss

d = 128
index = faiss.IndexIDMap2(faiss.IndexFlatL2(d))
index.add_with_ids(np.random.random((10_000, d)).astype("float32"),
                   np.arange(10_000).astype("int64"))

# what a database gives you, and what it looks like here
ids = np.array([1, 2, 3], dtype="int64")
index.remove_ids(faiss.IDSelectorBatch(ids))     # works, but IVF and HNSW degrade
print("after delete, ntotal:", index.ntotal)     # tombstones stay in the structure

# filtering: FAISS has no metadata, so you over-fetch and filter afterwards,
# which silently returns fewer than k results when the filter is selective
def filtered_search(xq, keep, k=10):
    D, I = index.search(xq, k * 20)               # over-fetch, then filter
    out = [(float(dd), int(ii)) for dd, ii in zip(D[0], I[0]) if int(ii) in keep]
    return out[:k]

# the operational questions that decide library vs database:
#   does the collection change daily?        -> rebuild cost, or a database
#   do two services need the same index?     -> a service, not a linked library
#   is there a filter the query must respect?-> filter before search, or a database
#   who runs snapshots and restores?         -> you do, if it is FAISS''', 'lang': 'python'},
    ],
 'worked': [{'title': 'Choose an index for a small evaluation corpus',
             'problem': 'A team has a few thousand knowledge chunks and wants to know whether it '
                        'needs an approximate index before setting up a service.',
             'steps': [{'text': 'Keep a fixed set of query vectors and expected source ids. '
                                'Record dimensions, metric, and normalization before comparing '
                                'indexes.',
                        'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
# a fixed evaluation corpus: queries and the ids a perfect index returns
ids = np.arange(1000, 1000 + n, dtype="int64")
truth = np.argsort(((xb[None, :, :] - xq[:, None, :]) ** 2).sum(axis=2), axis=1)[:, :10]
print("evaluation set:", xq.shape[0], "queries,", truth.shape[1], "expected ids each")''',
                        'lang': 'python'},
                       {'text': 'Build an exact flat index and measure latency and recall at the '
                                'result depth the application uses.',
                        'code': '''import time

index = faiss.IndexIDMap2(faiss.IndexFlatL2(d))
index.add_with_ids(xb, ids)

start = time.perf_counter()
D, I = index.search(xq, k=10)
latency_ms = (time.perf_counter() - start) * 1000
recall = (I == ids[truth]).mean()
print(f"flat: {latency_ms:.2f} ms, recall@10={recall:.2f}")''',
                        'lang': 'python'},
                       {'text': 'Run the same workload several times after warmup and include '
                                'the query filters or tenant partitions used by the product.',
                        'code': '''def bench(index, queries, k=10, warmup=5, repeats=20):
    for _ in range(warmup):
        index.search(queries, k=k)
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        index.search(queries, k=k)
        samples.append((time.perf_counter() - start) * 1000)
    return {"p50_ms": float(np.percentile(samples, 50)), "p95_ms": float(np.percentile(samples, 95))}


flat_stats = bench(index, xq)
print(flat_stats)
assert flat_stats["p95_ms"] < 50, "flat should be well inside the budget at this size"''',
                        'lang': 'python'},
                       {'text': 'Keep Flat if it meets the measured latency and memory targets. '
                                'Add IVF or another family only if the flat baseline misses a '
                                'real constraint.',
                        'code': '''TARGET = {"min_recall": 0.95, "max_p95_ms": 50.0}
meets = recall >= TARGET["min_recall"] and flat_stats["p95_ms"] <= TARGET["max_p95_ms"]
choice = "flat" if meets else "evaluate an approximate index"
print("choice:", choice)
assert choice == "flat", "an exact index that meets the budget needs no approximation"''',
                        'lang': 'python'}],
             'final': '''The initial service uses the simplest index that meets the measured target, and the exact result set remains a baseline for future comparisons. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Make cosine ranking consistent',
             'problem': 'An embedding model returns vectors with different norms. A prototype '
                        'uses inner product and assumes that it ranks by cosine similarity.',
             'steps': [{'text': 'Check the normalization expectation and record the model and '
                                'preprocessing version.',
                        'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
metadata = {"embedding_model": "text-embed-3-small", "normalization": "unit_l2"}
assert metadata["normalization"] == "unit_l2", "cosine needs unit vectors on both sides"
print(metadata)''',
                        'lang': 'python'},
                       {'text': 'Normalize both stored and query vectors, not only one side.',
                        'code': '''xb_unit = xb.copy()
xq_unit = xq.copy()
faiss.normalize_L2(xb_unit)
faiss.normalize_L2(xq_unit)
assert np.allclose(np.linalg.norm(xb_unit, axis=1), 1.0, atol=1e-5)
assert np.allclose(np.linalg.norm(xq_unit, axis=1), 1.0, atol=1e-5)
print("normalised both sides")''',
                        'lang': 'python'},
                       {'text': 'Build an inner-product index and compare its result order with '
                                'a small manually checked set.',
                        'code': '''index = faiss.IndexFlatIP(d)
index.add(xb_unit)
scores, ids = index.search(xq_unit, k=10)

cosine = xb_unit @ xq_unit[0]
direct_order = np.argsort(-cosine)[:10]
assert (ids[0] == direct_order).all(), "the index order must match a direct cosine ranking"
print("top-3 cosine:", scores[0][:3].round(3))''',
                        'lang': 'python'},
                       {'text': 'Recalibrate any acceptance threshold on the current labeled '
                                'validation pairs.',
                        'code': '''# a threshold is a decision, so calibrate it on labelled pairs, not on vibes
labelled_scores = np.array([0.91, 0.88, 0.86, 0.62, 0.58, 0.31])
labelled_match = np.array([1, 1, 1, 0, 0, 0])
for threshold in (0.75, 0.85, 0.9):
    predicted = labelled_scores >= threshold
    precision = (predicted & (labelled_match == 1)).sum() / max(predicted.sum(), 1)
    print(f"threshold {threshold}: precision {precision:.2f}")
threshold = 0.85
assert ((labelled_scores >= threshold) == labelled_match).all()
print("accepted threshold:", threshold)''',
                        'lang': 'python'}],
             'final': '''The chosen metric, normalization rule, and calibrated threshold are stored with the collection version. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Tune IVF probes against exact neighbors',
             'problem': 'An IVF index is fast but misses several expected results on filtered '
                        'queries. The team needs to determine whether search depth or training '
                        'quality is the larger issue.',
             'steps': [{'text': 'Create an exact result set for the same query, k, and filter. '
                                'Keep it as the reference.',
                        'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
flat = faiss.IndexFlatL2(d)
flat.add(xb)
exact_D, exact_I = flat.search(xq, k=10)
print("exact neighbour ids for query 0:", exact_I[0][:5])''',
                        'lang': 'python'},
                       {'text': 'Run a controlled sweep of documented probe values using one '
                                'fixed trained index.',
                        'code': '''nlist = 16
quantizer = faiss.IndexFlatL2(d)
ivf = faiss.IndexIVFFlat(quantizer, d, nlist, faiss.METRIC_L2)
ivf.train(xb)
ivf.add_with_ids(xb, np.arange(n, dtype="int64"))
print("lists:", nlist, "| vectors per list on average:", n // nlist)''',
                        'lang': 'python'},
                       {'text': 'Compare filtered recall, p95 latency, and list occupancy. If '
                                'one tenant is missing neighbors, inspect how training and '
                                'assignment represent that segment.',
                        'code': '''import time

rows = []
for probes in (1, 2, 4, 8, nlist):
    ivf.nprobe = probes
    start = time.perf_counter()
    _, approx_I = ivf.search(xq, k=10)
    p95_ms = (time.perf_counter() - start) * 1000
    recall = (approx_I == exact_I).mean()
    rows.append({"nprobe": probes, "recall": recall, "p95_ms": p95_ms})
    print(f"nprobe={probes:2d} recall@10={recall:.2f} {p95_ms:.2f}ms")''',
                        'lang': 'python'},
                       {'text': 'Select the smallest probe setting meeting the target, or '
                                'retrain a versioned index if the routing distribution is poor.',
                        'code': '''TARGET_RECALL, BUDGET_MS = 0.90, 20.0
passing = [r for r in rows if r["recall"] >= TARGET_RECALL and r["p95_ms"] <= BUDGET_MS]
best = min(passing, key=lambda r: r["nprobe"])
print("selected:", best)
assert best["recall"] >= TARGET_RECALL
print("at 400 vectors a full scan is the only setting that clears the target: grow the corpus before tuning further")''',
                        'lang': 'python'}],
             'final': '''The configuration is chosen from a controlled filtered workload rather than a default probe count. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Re-embed without mixing index versions',
             'problem': 'A new embedding model changes the vector dimension. A partial in-place '
                        'update would mix incompatible vectors and break search.',
             'steps': [{'text': 'Create a new collection with an explicit model and '
                                'preprocessing version.',
                        'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
OLD = {"collection": "products-v1", "model": "text-embed-2", "dimension": d}
NEW = {"collection": "products-v2", "model": "text-embed-3-small", "dimension": d}
assert OLD["dimension"] == NEW["dimension"], "a dimension change needs a new index shape"
print("target:", NEW)''',
                        'lang': 'python'},
                       {'text': 'Backfill all eligible sources with stable ids and record a '
                                'revision for every vector.',
                        'code': '''manifest = {f"doc-{i}": {"revision": 1 + i % 3, "text": f"product {i}"} for i in range(n)}
target = faiss.IndexIDMap2(faiss.IndexFlatL2(NEW["dimension"]))
target_ids = np.array([int(k.split("-")[1]) for k in manifest], dtype="int64")

# backfill every eligible source, with its stable id
target.add_with_ids(xb, target_ids)
assert target.ntotal == len(manifest)
print("backfilled:", target.ntotal, "of", len(manifest))''',
                        'lang': 'python'},
                       {'text': 'Run retrieval quality, memory, and latency tests against the '
                                'old collection on the same query set.',
                        'code': '''old_index = faiss.IndexIDMap2(faiss.IndexFlatL2(OLD["dimension"]))
old_index.add_with_ids(xb, target_ids)

_, new_hits = target.search(xq, k=10)
_, old_hits = old_index.search(xq, k=10)

coverage = set(new_hits.ravel()) >= set(old_hits.ravel())
print("new index covers every id the old one returned:", coverage)
assert coverage, "a migration may not lose sources"''',
                        'lang': 'python'},
                       {'text': 'Switch the reader alias after the evaluation passes and keep '
                                'the old collection for rollback.',
                        'code': '''evaluation_passed = coverage and target.ntotal == len(manifest)
alias = {"reader": "products-v1"}
if evaluation_passed:
    alias["reader"] = NEW["collection"]
rollback = OLD["collection"]
print({"reader": alias["reader"], "rollback": rollback})
assert alias["reader"] == "products-v2" and rollback == "products-v1"''',
                        'lang': 'python'}],
             'final': '''Readers use one embedding space at a time, and the previous collection remains available until the new one proves itself. The steps are one script in order: paste them into one file and it runs.'''}, {'title': 'Resolve search ids against current authorized sources', 'problem': 'An index returns candidate ids, but some source records were deleted or their permissions changed after the index build. The application must not display an orphaned or unauthorized result.', 'steps': [{'text': 'Search for a candidate set and retain the FAISS ids and scores for traceability.', 'code': '''import numpy as np
import faiss

rng = np.random.default_rng(0)
d, n = 64, 400
xb = rng.random((n, d), dtype="float32")
xq = rng.random((5, d), dtype="float32")
index = faiss.IndexIDMap2(faiss.IndexFlatL2(d))
stored_ids = np.arange(1000, 1000 + n, dtype="int64")
index.add_with_ids(xb, stored_ids)
scores, found = index.search(xb[:2], k=30)
print("candidates:", found[0][:8])''', 'lang': 'python'}, {'text': 'Resolve each id through the current manifest, not an array position from an old export.', 'code': '''manifest = {int(i): {"active": True, "revision": 1, "acl": {"public"}} for i in stored_ids}
manifest[int(stored_ids[0])] = {"active": False, "revision": 2, "acl": {"public"}}       # deleted source
manifest[int(stored_ids[1])] = {"active": True, "revision": 1, "acl": {"restricted"}}    # not for this user


def lookup_many(ids, include_revision=True):
    return [manifest.get(int(i)) for i in ids]


rows = lookup_many(found[0], include_revision=True)
print("resolved:", sum(1 for r in rows if r), "of", len(rows))''', 'lang': 'python'}, {'text': 'Discard missing, stale, or unauthorized sources and measure how many candidates survive.', 'code': '''user = {"id": "u-1", "labels": {"public"}}


def can_read(user, row):
    return row["active"] and row["acl"] <= user["labels"]


visible = [r for r in rows if r and can_read(user, r)]
dropped = len(rows) - len(visible)
print("visible:", len(visible), "| dropped:", dropped)
assert len(visible) < len(rows), "the deleted and restricted sources must be dropped"''', 'lang': 'python'}, {'text': 'If fewer than the needed results remain, retrieve more candidates under the same scope or return a clear short-result status.', 'code': '''k = 10
if len(visible) < k:
    print({"status": "insufficient_authorized_candidates", "have": len(visible), "need": k})
    wider_scores, wider_ids = index.search(xq, k=60)
    rows = lookup_many(wider_ids[0])
    visible = [r for r in rows if r and can_read(user, r)]
    print("after widening:", len(visible))
print({"status": "ok" if len(visible) >= k else "ask_for_more_context", "have": len(visible)})''', 'lang': 'python'}], 'final': '''Nearest-neighbor search proposes ids; current application state decides which records can be returned. The steps are one script in order: paste them into one file and it runs.'''}],
 'mistakes': [{'title': 'Using raw inner product as cosine similarity',
               'wrong': 'scores, ids = index.search(query, k)',
               'right': 'normalize_both_sides()\nindex = faiss.IndexFlatIP(d)',
               'why': 'Inner product depends on vector norms. Cosine ranking requires consistent '
                      'normalization of stored and query vectors, plus a threshold calibrated '
                      'for that embedding space.'},
              {'title': 'Assuming the row position is a permanent id',
               'wrong': 'source = documents[int(faiss_id)]',
               'right': 'source = id_map.lookup(faiss_id, expected_revision)',
               'why': 'Rows can be reordered, compacted, or rebuilt. A result position without a '
                      'stable source mapping can point to the wrong document or tenant.'},
              {'title': 'Choosing IVF or PQ from vector count alone',
               'wrong': 'index = build_ivfpq(all_vectors)',
               'right': 'compare_exact_and_candidates(fixed_queries, memory_budget, '
                        'recall_target)',
               'why': 'The best family depends on query volume, memory, recall, build time, and '
                      'update behavior. A larger corpus is not by itself a proof that '
                      'approximation helps.'},
              {'title': 'Treating approximate results as exact truth',
               'wrong': 'assert top_k == true_neighbors',
               'right': 'measure_recall_at_k(approx, exact_baseline)',
               'why': 'An index can return k items while missing the closest neighbors. Measure '
                      'recall and watch for tail cases that have high downstream cost.'},
              {'title': 'Saving the index but not its source mapping',
               'wrong': 'faiss.write_index(index, path)',
               'right': 'backup_index_and_manifest(index, id_map, model_version, '
                        'source_revisions)',
               'why': 'The index alone cannot restore source identity, permissions, or current '
                      'revisions. Recovery must include the metadata needed to interpret each '
                      'integer id.'}],
 'interview': [{'q': 'What problem does FAISS solve?',
                'a': 'It provides efficient similarity search and clustering over dense vectors. '
                     'It is an in-process library, so the surrounding application still owns '
                     'metadata, access control, source truth, and service lifecycle.'},
               {'q': 'When is a flat index useful?',
                'a': 'It gives an exact result for the configured metric without a trained '
                     'index. Use it for small workloads, when it meets latency goals, or as a '
                     'ground-truth baseline for approximate recall.'},
               {'q': 'How do L2 and inner product differ in FAISS?',
                'a': 'L2 measures distance and FAISS reports squared L2 values. Inner product '
                     'ranks by dot product. Cosine similarity can be expressed as inner product '
                     'when both vectors are normalized.'},
               {'q': 'Why train an IVF index?',
                'a': 'IVF uses a coarse quantizer to route queries to selected lists. Training '
                     'estimates that partition from representative vectors; poor training can '
                     'route queries badly and lower recall.'},
               {'q': 'What does nprobe control?',
                'a': 'It controls how many IVF lists are searched. More probes can improve '
                     'recall at greater query cost, so tune it against exact results and the '
                     'actual filtered workload.'},
               {'q': 'What is product quantization for?',
                'a': 'It encodes subvectors using codebooks to reduce memory and support '
                     'compressed search. The compression trades precision for size, so compare '
                     'recall and memory with an exact baseline.'},
               {'q': 'How should you compare GPU and CPU search?',
                'a': 'Measure the full path, including transfers, batching, resource setup, '
                     'queueing, and result copies on target hardware. Kernel-only timings can '
                     'hide the service cost.'},
               {'q': 'How do you handle cosine search?',
                'a': 'Normalize both stored and query vectors, use an inner-product index, and '
                     'keep the normalization and model version with the collection. Score '
                     'cutoffs still need calibration.'},
               {'q': 'What should a FAISS backup include?',
                'a': 'The serialized index plus the external id map, source revisions, metric, '
                     'dimension, embedding version, and configuration needed to rebuild and '
                     'interpret results.'},
               {'q': 'What metric should you use to judge an approximate index?',
                'a': 'Recall at the result depth the application uses against an exact baseline, '
                     'alongside p50/p95 latency, memory, build time, and update cost.'},
        {'q': 'You need to cut memory four times without losing much recall. What do you try first?',
         'a': 'Scalar quantization to one byte per dimension, SQ8, which is a 4x saving and usually costs little recall on embeddings; SQfp16 first if I want no training step at all. Product quantization only when 4x is not enough, because it needs a training pass and its recall depends on the subquantizer count. Binary quantization is a 32x saving but only works when the embedding is high-dimensional and centred, and I would prove recall before using it.'},
        {'q': 'How do you serve a FAISS index that no longer fits on one machine?',
         'a': 'Shard it and build the coordinator myself. In process, IndexShards with successive_ids splits the collection and merges results; across machines, a coordinator scatters each query to every shard, takes the top k from each, and merges by distance. Each shard must return at least k results or the global top k is wrong. Replicas handle read volume, and every rebuild is a shard swap with a version.'},
        {'q': 'When would you replace FAISS with a vector database?',
         'a': 'When the collection changes often enough that rebuilds and tombstone cleanup become the job, when more than one service needs the index, when queries must respect a metadata filter before the search, or when someone has to own snapshots, replication and auth. On a static snapshot in one process, FAISS is usually faster and simpler; the database buys the operational surface, not the recall.'},
    ],
 'practice': [{'task': 'Build a flat L2 and flat inner-product baseline for the same normalized '
                       'vectors.',
               'good': 'The script records metric, normalization, dimensions, query set, '
                       'neighbor IDs, and score distributions.'},
              {'task': 'Compare IVF probe settings against exact recall at k.',
               'good': 'The run includes fixed queries and filters, p95 latency, recall, and '
                       'documented configuration.'},
              {'task': 'Create a versioned re-embedding migration with a rollback path.',
               'good': 'Old and new spaces stay separate, stable IDs and revisions are checked, '
                       'and promotion waits for evaluation.'}],
 'next': [('FAISS documentation', 'https://faiss.ai/index.html'),
          ('FAISS index choice guidelines',
           'https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index'),
          ('FAISS metric types and distances',
           'https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances'),
          ('FAISS on the GPU', 'https://github.com/facebookresearch/faiss/wiki/Faiss-on-the-GPU'),
          ('Billion-scale similarity search with GPUs', 'https://arxiv.org/abs/1702.08734')]}

DIAGRAMS = {'concept': {'IVF routing and search depth': {'svg': '<svg viewBox="0 0 360 428" role="img" '
                                                     'aria-label="IVF routes queries through a '
                                                     'trained quantizer before scanning selected '
                                                     'lists"><rect x="6" y="8" width="348" '
                                                     'height="55" rx="3" fill="#FBF7EE" '
                                                     'stroke="#2B241D"/><text x="16" y="28" '
                                                     'font-family="IBM Plex Mono,monospace" '
                                                     'font-size="12" font-weight="600" '
                                                     'fill="#17130F">Training '
                                                     'vectors</text><text x="16" y="45" '
                                                     'font-family="IBM Plex Mono,monospace" '
                                                     'font-size="9" fill="#5C5147">represent the '
                                                     'index distribution</text><line x1="24" '
                                                     'y1="63" x2="24" y2="80" stroke="#17130F" '
                                                     'stroke-width="1.2"/><path d="M24 82 l-4 -7 '
                                                     'h8 z" fill="#17130F"/><text x="39" y="77" '
                                                     'font-family="IBM Plex Mono,monospace" '
                                                     'font-size="8.5" fill="#9A3B22">a narrow '
                                                     'sample routes rare groups '
                                                     'poorly</text><rect x="6" y="86" '
                                                     'width="348" height="55" rx="3" '
                                                     'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                     'x="16" y="106" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="12" '
                                                     'font-weight="600" fill="#17130F">Coarse '
                                                     'quantizer</text><text x="16" y="123" '
                                                     'font-family="IBM Plex Mono,monospace" '
                                                     'font-size="9" fill="#5C5147">assigns '
                                                     'vectors to lists</text><line x1="24" '
                                                     'y1="141" x2="24" y2="158" stroke="#17130F" '
                                                     'stroke-width="1.2"/><path d="M24 160 l-4 '
                                                     '-7 h8 z" fill="#17130F"/><text x="39" '
                                                     'y="155" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="8.5" '
                                                     'fill="#9A3B22">unbalanced lists can become '
                                                     'hot</text><rect x="6" y="164" width="348" '
                                                     'height="55" rx="3" fill="#FBF7EE" '
                                                     'stroke="#2B241D"/><text x="16" y="184" '
                                                     'font-family="IBM Plex Mono,monospace" '
                                                     'font-size="12" font-weight="600" '
                                                     'fill="#17130F">Query routing</text><text '
                                                     'x="16" y="201" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="9" '
                                                     'fill="#5C5147">selects nprobe candidate '
                                                     'lists</text><line x1="24" y1="219" x2="24" '
                                                     'y2="236" stroke="#17130F" '
                                                     'stroke-width="1.2"/><path d="M24 238 l-4 '
                                                     '-7 h8 z" fill="#17130F"/><text x="39" '
                                                     'y="233" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="8.5" '
                                                     'fill="#9A3B22">too few probes can miss '
                                                     'neighbors</text><rect x="6" y="242" '
                                                     'width="348" height="55" rx="3" '
                                                     'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                     'x="16" y="262" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="12" '
                                                     'font-weight="600" fill="#17130F">Candidate '
                                                     'scan</text><text x="16" y="279" '
                                                     'font-family="IBM Plex Mono,monospace" '
                                                     'font-size="9" fill="#5C5147">scores '
                                                     'vectors with the configured '
                                                     'metric</text><line x1="24" y1="297" '
                                                     'x2="24" y2="314" stroke="#17130F" '
                                                     'stroke-width="1.2"/><path d="M24 316 l-4 '
                                                     '-7 h8 z" fill="#17130F"/><text x="39" '
                                                     'y="311" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="8.5" '
                                                     'fill="#9A3B22">k results are not a recall '
                                                     'guarantee</text><rect x="6" y="320" '
                                                     'width="348" height="55" rx="3" '
                                                     'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                     'x="16" y="340" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="12" '
                                                     'font-weight="600" '
                                                     'fill="#17130F">Evaluation gate</text><text '
                                                     'x="16" y="357" font-family="IBM Plex '
                                                     'Mono,monospace" font-size="9" '
                                                     'fill="#5C5147">compares with exact '
                                                     'search</text></svg>',
                                              'caption': 'IVF routes queries through a trained '
                                                         'quantizer before scanning selected '
                                                         'lists',
                                              'steps': [{'box': 'Training vectors',
                                                         'does': 'represent the index '
                                                                 'distribution',
                                                         'sends': 'Coarse quantizer',
                                                         'breaks': 'a narrow sample routes rare '
                                                                   'groups poorly'},
                                                        {'box': 'Coarse quantizer',
                                                         'does': 'assigns vectors to lists',
                                                         'sends': 'Query routing',
                                                         'breaks': 'unbalanced lists can become '
                                                                   'hot'},
                                                        {'box': 'Query routing',
                                                         'does': 'selects nprobe candidate lists',
                                                         'sends': 'Candidate scan',
                                                         'breaks': 'too few probes can miss '
                                                                   'neighbors'},
                                                        {'box': 'Candidate scan',
                                                         'does': 'scores vectors with the '
                                                                 'configured metric',
                                                         'sends': 'Evaluation gate',
                                                         'breaks': 'k results are not a recall '
                                                                   'guarantee'},
                                                        {'box': 'Evaluation gate',
                                                         'does': 'compares with exact search',
                                                         'sends': 'validated result',
                                                         'breaks': 'latency alone can hide '
                                                                   'retrieval loss'}]},
             'Product quantization and compression': {'svg': '<svg viewBox="0 0 360 428" '
                                                             'role="img" aria-label="Compressed '
                                                             'codes trade memory use for '
                                                             'approximate ranking"><rect x="6" '
                                                             'y="8" width="348" height="55" '
                                                             'rx="3" fill="#FBF7EE" '
                                                             'stroke="#2B241D"/><text x="16" '
                                                             'y="28" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="12" '
                                                             'font-weight="600" '
                                                             'fill="#17130F">Original '
                                                             'vectors</text><text x="16" y="45" '
                                                             'font-family="IBM Plex '
                                                             'Mono,monospace" font-size="9" '
                                                             'fill="#5C5147">preserve the '
                                                             'embedding values</text><line '
                                                             'x1="24" y1="63" x2="24" y2="80" '
                                                             'stroke="#17130F" '
                                                             'stroke-width="1.2"/><path d="M24 '
                                                             '82 l-4 -7 h8 z" '
                                                             'fill="#17130F"/><text x="39" '
                                                             'y="77" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="8.5" '
                                                             'fill="#9A3B22">source version may '
                                                             'be missing</text><rect x="6" '
                                                             'y="86" width="348" height="55" '
                                                             'rx="3" fill="#FBF7EE" '
                                                             'stroke="#2B241D"/><text x="16" '
                                                             'y="106" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="12" '
                                                             'font-weight="600" '
                                                             'fill="#17130F">Subvector '
                                                             'split</text><text x="16" y="123" '
                                                             'font-family="IBM Plex '
                                                             'Mono,monospace" font-size="9" '
                                                             'fill="#5C5147">divides the vector '
                                                             'into subvectors</text><line '
                                                             'x1="24" y1="141" x2="24" y2="158" '
                                                             'stroke="#17130F" '
                                                             'stroke-width="1.2"/><path d="M24 '
                                                             '160 l-4 -7 h8 z" '
                                                             'fill="#17130F"/><text x="39" '
                                                             'y="155" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="8.5" '
                                                             'fill="#9A3B22">dimension must fit '
                                                             'the code layout</text><rect x="6" '
                                                             'y="164" width="348" height="55" '
                                                             'rx="3" fill="#FBF7EE" '
                                                             'stroke="#2B241D"/><text x="16" '
                                                             'y="184" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="12" '
                                                             'font-weight="600" '
                                                             'fill="#17130F">Codebooks</text><text '
                                                             'x="16" y="201" font-family="IBM '
                                                             'Plex Mono,monospace" font-size="9" '
                                                             'fill="#5C5147">learn compact '
                                                             'representatives</text><line '
                                                             'x1="24" y1="219" x2="24" y2="236" '
                                                             'stroke="#17130F" '
                                                             'stroke-width="1.2"/><path d="M24 '
                                                             '238 l-4 -7 h8 z" '
                                                             'fill="#17130F"/><text x="39" '
                                                             'y="233" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="8.5" '
                                                             'fill="#9A3B22">training sample may '
                                                             'not match production</text><rect '
                                                             'x="6" y="242" width="348" '
                                                             'height="55" rx="3" fill="#FBF7EE" '
                                                             'stroke="#2B241D"/><text x="16" '
                                                             'y="262" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="12" '
                                                             'font-weight="600" '
                                                             'fill="#17130F">Compressed '
                                                             'search</text><text x="16" y="279" '
                                                             'font-family="IBM Plex '
                                                             'Mono,monospace" font-size="9" '
                                                             'fill="#5C5147">ranks compact codes '
                                                             'quickly</text><line x1="24" '
                                                             'y1="297" x2="24" y2="314" '
                                                             'stroke="#17130F" '
                                                             'stroke-width="1.2"/><path d="M24 '
                                                             '316 l-4 -7 h8 z" '
                                                             'fill="#17130F"/><text x="39" '
                                                             'y="311" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="8.5" '
                                                             'fill="#9A3B22">small precision '
                                                             'loss can change top k</text><rect '
                                                             'x="6" y="320" width="348" '
                                                             'height="55" rx="3" fill="#FBF7EE" '
                                                             'stroke="#2B241D"/><text x="16" '
                                                             'y="340" font-family="IBM Plex '
                                                             'Mono,monospace" font-size="12" '
                                                             'font-weight="600" '
                                                             'fill="#17130F">Rerank or '
                                                             'accept</text><text x="16" y="357" '
                                                             'font-family="IBM Plex '
                                                             'Mono,monospace" font-size="9" '
                                                             'fill="#5C5147">uses exact data if '
                                                             'the workload needs it</text></svg>',
                                                      'caption': 'Compressed codes trade memory '
                                                                 'use for approximate ranking',
                                                      'steps': [{'box': 'Original vectors',
                                                                 'does': 'preserve the embedding '
                                                                         'values',
                                                                 'sends': 'Subvector split',
                                                                 'breaks': 'source version may '
                                                                           'be missing'},
                                                                {'box': 'Subvector split',
                                                                 'does': 'divides the vector '
                                                                         'into subvectors',
                                                                 'sends': 'Codebooks',
                                                                 'breaks': 'dimension must fit '
                                                                           'the code layout'},
                                                                {'box': 'Codebooks',
                                                                 'does': 'learn compact '
                                                                         'representatives',
                                                                 'sends': 'Compressed search',
                                                                 'breaks': 'training sample may '
                                                                           'not match '
                                                                           'production'},
                                                                {'box': 'Compressed search',
                                                                 'does': 'ranks compact codes '
                                                                         'quickly',
                                                                 'sends': 'Rerank or accept',
                                                                 'breaks': 'small precision loss '
                                                                           'can change top k'},
                                                                {'box': 'Rerank or accept',
                                                                 'does': 'uses exact data if the '
                                                                         'workload needs it',
                                                                 'sends': 'validated result',
                                                                 'breaks': 'compression cannot '
                                                                           'recover lost '
                                                                           'data'}]}}}

COMPANY = [{'title': 'Product catalog similarity search',
  'context': 'Sector deployment pattern for a catalog service matching a query item to similar '
             'items. The catalog database remains the source of product status, price, and '
             'eligibility; FAISS returns candidate ids for a later join.',
  'flow': [{'step': 'Version the vectors and stable product ids.',
            'code': 'manifest = export_current_products()\nassert unique(manifest.product_id)',
            'lang': 'python'},
           {'step': 'Build an exact baseline before selecting an approximate index.',
            'code': 'baseline = faiss.IndexFlatIP(d)\nbaseline.add(normalize(vectors))',
            'lang': 'python'},
           {'step': 'Measure filtered recall and latency by category and tenant.',
            'code': 'report = evaluate(index, queries, filters=scope, truth=baseline)',
            'lang': 'python'},
           {'step': 'Join candidates to current product state and validate eligibility.',
            'code': 'items = catalog.fetch(ids)\n'
                    'items = [x for x in items if x.active and allowed(user, x)]',
            'lang': 'python'}],
  'failures': [{'what': 'A model migration mixes incompatible vector spaces.',
                'why': 'The new embedding output is inserted into the old index before a full '
                       'rebuild.',
                'fix': 'Use a new versioned collection, evaluate it, then switch an alias while '
                       'keeping rollback.'},
               {'what': 'The index returns a discontinued item.',
                'why': 'The vector artifact outlived the catalog status record.',
                'fix': 'Join candidates to live catalog state and filter inactive items before '
                       'display.'},
               {'what': 'A filter cuts candidate count below the requested k.',
                'why': 'Approximate routing and selective filtering reduce the surviving set.',
                'fix': 'Measure filtered recall, adjust documented search depth or add exact '
                       'reranking, and re-check access.'}],
  'question': 'How do you know that a fast result set still contains eligible, current catalog '
              'items?'},
 {'title': 'Media archive duplicate discovery',
  'context': 'Sector deployment pattern for a media team looking for visually similar or '
             'near-duplicate assets. The vector index is one signal for triage, not proof that '
             'two files are identical or that a reviewer may expose them.',
  'flow': [{'step': 'Normalize image decoding and crop policy.',
            'code': 'image = decode_and_validate(path)\n'
                    'feature = embed(image, preprocess_version=4)',
            'lang': 'python'},
           {'step': 'Store stable asset ids outside the index.',
            'code': 'manifest[asset_id] = {"sha256": digest, "revision": rev}',
            'lang': 'python'},
           {'step': 'Search a candidate pool and compare exact checksums separately.',
            'code': 'near = index.search(feature, k=50)\nexact = checksum_matches(digest)',
            'lang': 'python'},
           {'step': 'Send uncertain pairs to a human review queue.',
            'code': 'review.add(asset_ids=near.ids, score=near.scores, source=asset_id)',
            'lang': 'python'}],
  'failures': [{'what': 'Two different crops are treated as duplicate assets.',
                'why': 'An embedding similarity score is used as an equality test.',
                'fix': 'Keep hash matching and semantic similarity as separate signals, then '
                       'review ambiguous pairs.'},
               {'what': 'Deleted assets still appear in similar-item search.',
                'why': 'The vector and result cache were not removed with the source.',
                'fix': 'Propagate stable asset ids through deletion, invalidate caches, and '
                       'verify absence with a known query.'},
               {'what': 'A rebuild assigns old ids to new files.',
                'why': 'The loader relies on row position instead of a stable asset manifest.',
                'fix': 'Use stable IDs and compare the restored mapping with the source manifest '
                       'before serving.'}],
  'question': 'Which results are exact duplicates, which are only similar, and who is allowed to '
              'see each asset?'}]

PROJECTS = [{'title': 'Index decision notebook',
  'brief': 'Compare exact and approximate search on a small labeled corpus and write down the '
           'measured tradeoffs.',
  'time': '1-2 days',
  'stack': 'Python, NumPy, FAISS, pytest',
  'steps': [{'text': 'Create a fixed query set with expected neighbors and source ids.',
             'code': 'queries = load_labeled_queries()',
             'lang': 'python'},
            {'text': 'Build Flat and two approximate index candidates with the same metric.',
             'code': 'candidates = build_indexes(xb, metric="l2")',
             'lang': 'python'},
            {'text': 'Measure recall, p95 latency, memory, and build time under identical '
                     'filters.',
             'code': 'table = benchmark(candidates, queries, filters=real_filters)',
             'lang': 'python'},
            {'text': 'Add a decision record that names the simplest configuration meeting the '
                     'target.',
             'code': 'write_decision(table, recall_floor, latency_budget)',
             'lang': 'python'}],
  'done': ['Flat baseline is reproducible',
           'Approximate recall is measured at the app result depth',
           'Latency and memory use the same workload',
           'The decision records metric and parameters',
           'A future rebuild can reproduce the artifact'],
  'learn': 'Index choice becomes a workload decision rather than a benchmark-copying exercise.'},
 {'title': 'Versioned embedding migration',
  'brief': 'Build a new index without mixing old and new embeddings or losing the ability to '
           'roll back.',
  'time': '2-3 days',
  'stack': 'Python, FAISS, SQLite or Postgres',
  'steps': [{'text': 'Store source id, revision, model id, and preprocessing version in a '
                     'manifest.',
             'code': 'manifest.write(source_id, revision, model_id, preprocess_version)',
             'lang': 'python'},
            {'text': 'Build a separate candidate collection and verify vector counts and '
                     'dimensions.',
             'code': 'assert target.d == new_d and target.ntotal == manifest.current_count()',
             'lang': 'python'},
            {'text': 'Run retrieval and access tests against old and new collections.',
             'code': 'compare(old, target, fixed_queries, permission_cases)',
             'lang': 'python'},
            {'text': 'Promote only after the gate passes and preserve rollback.',
             'code': 'if gate.pass_all: alias.swap(target)\nkeep(old, rollback_window)',
             'lang': 'python'}],
  'done': ['No mixed embedding versions in one active index',
           'Every vector maps to a source revision',
           'Access filters pass before and after migration',
           'Rollback returns to the old collection',
           'Migration errors are visible and resumable'],
  'learn': 'A vector index can be rolled forward and back as a versioned artifact.'},
 {'title': 'GPU search service benchmark',
  'brief': 'Compare CPU and GPU execution on the same workload, including data movement and '
           'resource lifetime.',
  'time': '2-3 days',
  'stack': 'Python, FAISS, NumPy, GPU runner',
  'steps': [{'text': 'Record hardware, batch sizes, vector dimension, index type, and warmup '
                     'procedure.',
             'code': 'run_metadata = capture_environment()',
             'lang': 'python'},
            {'text': 'Time CPU search, GPU search, and copies separately.',
             'code': 'measure(search_cpu, copy_in, search_gpu, copy_out)',
             'lang': 'python'},
            {'text': 'Test representative small and bulk request batches.',
             'code': 'for batch in [1, 16, 128]: record(run(batch))',
             'lang': 'python'},
            {'text': 'Choose the execution path that meets latency and cost goals on target '
                     'hardware.',
             'code': 'select_path(results, p95_budget, memory_budget)',
             'lang': 'python'}],
  'done': ['Copy time is not hidden inside a kernel timing',
           'GPU resources outlive active operations',
           'Recall and ordering match the chosen metric',
           'Batch sizes reflect service traffic',
           'Benchmark results are tagged with hardware and versions'],
  'learn': 'GPU acceleration is evaluated as an end-to-end service path, not a single kernel.'}]

INTERVIEW_KINDS = ['fundamentals',
 'fundamentals',
 'practical',
 'system design',
 'practical',
 'debugging',
 'system design',
 'debugging',
 'practical',
 'fundamentals']

VIDEOS = {
    'Vectors, IDs, and memory layout': {
        'id': 'tQkQCYG8dyE', 'title': 'Mastering Vector Databases: Embeddings, FAISS, and Semantic Search', 'channel': 'Analytics Vidhya', 'length': '1:07:32', 'views': '3.9k',
        'why': 'A broad vector-search tutorial that introduces embeddings and FAISS together. Use it for the representation and retrieval path; check the current FAISS docs for exact API behavior.'
    },
    'Flat indexes as the exact baseline': {
        'id': 'B7wmo_NImgM', 'title': 'Choosing Indexes for Similarity Search (Faiss in Python)', 'channel': 'James Briggs', 'length': '31:32', 'views': '29k',
        'why': 'A practical Python lesson on index choice. It is an older course, but the baseline-versus-approximate decision remains useful; verify current method signatures in the docs.'
    },
    'L2, inner product, and cosine': {
        'id': 'InnL5cqn4po', 'title': 'Vector Search and Databases at Scale, Highload, 2023', 'channel': 'Unum', 'length': '52:23', 'views': '254',
        'why': 'A specialist conference talk with 254 views that discusses vector-search metrics and scale tradeoffs. Treat its examples as workload-specific and check FAISS metric semantics before applying scores.'
    },
    'IVF routing and search depth': {
        'id': '-vh6huY2rgE', 'title': 'Inverted File Index (IVF) Explained | Mastering Vector Databases | TensorTeach', 'channel': 'TensorTeach', 'length': '6:10', 'views': '3.3k',
        'why': 'A focused explanation of IVF clustering and candidate lists. Pair it with the FAISS index guide to see how probe depth changes recall and query work.'
    },
    'HNSW navigation and graph memory': {
        'id': 'LCuxYB0jklc', 'title': 'How HNSW Works: Fast Vector Search Explained', 'channel': 'BlackBoard AI', 'length': '2:28', 'views': '1.8k',
        'why': 'A short, auto-dubbed conceptual explainer of layered graph navigation. Use it as a mental model, not an implementation reference; confirm FAISS support and parameters in its docs.'
    },
    'Product quantization and compression': {
        'id': 'BMYBwbkbVec', 'title': 'Faiss - Vector Compression with PQ and IVFPQ (in Python)', 'channel': 'James Briggs', 'length': '19:20', 'views': '9.8k',
        'why': 'A hands-on lesson that builds intuition for product quantization and IVFPQ. The course is older, so follow current FAISS documentation for APIs and benchmark your own recall loss.'
    },
    'GPU indexes and data movement': {
        'id': 'q4LHDtgRzF4', 'title': 'AI Engineering Paper #2: Vectorization with FAISS', 'channel': 'Gaurav Sen', 'length': '1:05:50', 'views': '5.2k',
        'why': 'A paper discussion about FAISS vectorization and GPU-oriented similarity search. The paper’s hardware timings are historical; use the current GPU guide for support and test transfer costs on your device.'
    },
    'Evaluation, persistence, and safe updates': {
        'id': 'iI8e3kU11eU', 'title': 'ACM Multimedia 2020 Tutorial-part3-Billion scale approximate nearest neighbor search - Yusuke Matsui', 'channel': 'Zheng Wang', 'length': '44:27', 'views': '1.1k',
        'why': 'A conference tutorial on billion-scale approximate nearest-neighbor search, with a small channel count. It helps frame recall, speed, and memory evaluation; do not reuse its historical hardware benchmarks as current targets.'
    },
}
