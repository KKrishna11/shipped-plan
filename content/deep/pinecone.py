# -*- coding: utf-8 -*-
"""Deep page: Pinecone."""

from diagrams import chain, steps

PAGE = {
 "title": "Pinecone",
 "standfirst": "Pinecone is a managed vector database: you send it vectors with metadata, and it returns the nearest ones fast. There is no schema to design and no index to tune by hand, which is the point and also the trap, because the decisions that decide whether retrieval works are made before anything reaches Pinecone.",
 "what": {
  "plain": "An index holds records. A record is an id, a vector, and optionally a metadata object of key-value pairs. You write records with upsert and read them with query, which takes a vector and returns the top k nearest by cosine, dot product or euclidean distance depending on how the index was created. Records can be partitioned into namespaces, which are isolated from each other for search, and filtered by metadata at query time. Serverless indexes scale storage and compute separately and you pay for what you use; pod-based indexes are the older model where you choose and size machines.",
  "picture": "A documentation search box. Each documentation section is split into chunks, each chunk is embedded by a model, and each chunk becomes a record with the text in metadata and a pointer to its page. A user question is embedded by the same model, queried with top k of eight and a filter on product version, and the eight chunks are pasted into a prompt. If the chunks are wrong, the answer is wrong, and no amount of index tuning fixes it.",
  "aside": "The mental model: Pinecone answers one question well, which vectors are near this vector, under this filter. Everything that decides whether the answer is useful happens in the embedding model, the chunking and the metadata you chose to store.",
 },
 "why": {
  "problem": "Similarity search over millions of vectors is an approximate nearest neighbour problem, and doing it yourself means choosing an index structure, tuning it, sharding it, and operating it while it holds your only copy of the vectors. A managed service removes that work, and the reason teams reach for one is usually that the alternative is a search team they do not have.",
  "before": "The first approach was a vector column in an existing database with an exact scan, which is fine at ten thousand rows and unusable at ten million. Then came approximate indexes inside Postgres and dedicated libraries, which work but put the tuning and the operations back on you. Pinecone's bet was that most teams want the capability without the index engineering, and that a serverless billing model fits the bursty access pattern of a retrieval feature.",
  "aside": "In an interview the questions are about recall, filtering and freshness: what you do when the right document is not in the top k, what a metadata filter costs, and what happens when a source document changes. Those are the three that decide whether a RAG feature survives contact with users.",
 },
 "concepts": [
  {"name": "Vectors, embeddings and similarity",
   "body": "An embedding is a fixed-length list of floats that places text, or an image, in a space where distance means similarity. A vector database stores those lists and finds the nearest ones to a query vector. The distance metric has to match how the model was trained: cosine similarity for most text embedding models, dot product when the model normalises or expects it, euclidean rarely. Getting the metric wrong does not error, it just returns plausible neighbours that are worse, which is the most expensive kind of bug because everything still works.",
   "code": r'''idx = pc.create_index(name="docs", dimension=1024, metric="cosine",
                      spec={"serverless": {"cloud": "aws", "region": "us-east-1"}})
# dimension must equal the embedding model's output size, and metric must match
# how that model was trained. Neither mismatch raises; both degrade results.''',
   "lang": "python"},
  {"name": "Indexes: serverless and pod-based",
   "body": "A serverless index separates storage from compute: you write vectors and query them, and capacity follows usage, with a cold start when a namespace has not been queried recently. A pod-based index is a set of machines you choose, with replicas for query throughput and shards for storage, which gives predictable latency and a predictable bill at steady high volume. The choice is about traffic shape: bursty and mostly idle fits serverless, sustained heavy query load with tight latency targets fits pods. Migrating later is a reindex, so the shape of the first year of traffic matters.",
   "code": r'''# serverless: no capacity decisions, pay for storage and reads
pc.create_index(name="docs", dimension=1024, metric="cosine",
                spec={"serverless": {"cloud": "aws", "region": "us-east-1"}})

# pod-based: you choose size, replicas and shards
pc.create_index(name="docs-pods", dimension=1024, metric="cosine",
                spec={"pod": {"environment": "us-east-1-aws", "pod_type": "p1.x1", "replicas": 2, "shards": 1}})''',
   "lang": "python"},
  {"name": "Upsert, namespaces and metadata filters",
   "body": "Upsert takes a list of records: an id, values, and metadata. Writing the same id again replaces the record, which makes reingestion idempotent if your ids are stable, such as a hash of the source path and chunk number. Namespaces partition an index for search: a query only sees one namespace, so per-tenant isolation is a namespace rather than a filter, and it is cheaper and safer than trusting a metadata field. Metadata filters narrow a query to records whose fields match, which is how you implement version, language or access scoping, and a filter that matches few records can cost more latency than one that matches many.",
   "code": r'''index.upsert(namespace=f"tenant-{tenant_id}", vectors=[
    {"id": f"{doc_id}#{i}", "values": vec,
     "metadata": {"text": chunk, "doc": doc_id, "version": "2026-01", "lang": "en"}},
])

res = index.query(namespace=f"tenant-{tenant_id}", vector=qvec, top_k=8,
                  filter={"version": {"$eq": "2026-01"}, "lang": {"$eq": "en"}},
                  include_metadata=True)''',
   "lang": "python"},
  {"name": "The embedding model is the design decision",
   "body": "Two models produce two different spaces, and a vector from one is meaningless to the other. Changing the embedding model means re-embedding every record, so the choice is expensive to reverse and deserves the time people spend on index tuning instead. What matters: the dimension, the training domain, whether it handles your languages, the max input length, and whether it is available as a hosted service you can call at ingest time. The same model must embed documents and queries, and if the model has separate modes for the two, use them, because asymmetric search is what most retrieval models expect.",
   "code": r'''# one model, used for both sides, recorded next to the index
EMBED_MODEL = "the-embedding-model-you-chose"
def embed(texts): return embed_client.embed(texts, model=EMBED_MODEL)

# changing it is a reindex, not a config change:
# for each doc: re-embed, upsert into a new namespace, verify, then switch reads''',
   "lang": "python"},
  {"name": "Chunking: what you store is what you retrieve",
   "body": "A record is one retrievable unit, so chunking decides the granularity of everything downstream. Too large and the retrieved text buries the answer in noise and wastes context; too small and the answer is split across two records and neither one contains it. Fixed-size chunks with overlap are the baseline and work better than their reputation, provided the split respects paragraph or section boundaries when it can. Store enough metadata to reconstruct context, keep the heading or the page number in the chunk text, and keep ids stable so reingestion replaces rather than duplicates.",
   "code": r'''def chunks(text, size=1200, overlap=200):
    parts, i = [], 0
    while i < len(text):
        part = text[i:i + size]
        cut = max(part.rfind("\n\n"), part.rfind(". "))
        if cut > size // 2: part = part[:cut]
        parts.append(part.strip()); i += len(part) - overlap
    return parts

# keep the section heading in the text so a chunk is readable alone
record_text = f"{section_title}\n\n{chunk}"''',
   "lang": "python"},
  {"name": "Query tuning: top_k, recall and latency",
   "body": "Approximate search trades recall for speed. The knobs are top_k, how many neighbours you ask for, and the index's internal search breadth, which you rarely control directly on a managed service but which you affect through index type and filter selectivity. Asking for more neighbours raises the chance the right record appears and raises latency and context cost, so the number should be chosen against an evaluation set rather than guessed. If the right answer is usually at rank nine of a top-eight query, the fix is often the query text or the chunking, not a bigger k.",
   "code": r'''# measure recall at k on a labelled set instead of guessing k
def recall_at_k(cases, k):
    hits = 0
    for q, want in cases:
        got = {m["id"] for m in search(q, k)}
        hits += bool(got & set(want))
    return hits / len(cases)

for k in (4, 8, 16, 32):
    print(k, recall_at_k(cases, k))     # pick the knee, not the maximum''',
   "lang": "python"},
  {"name": "RAG: putting retrieval in the prompt",
   "body": "Retrieval-augmented generation is a pipeline, not a database feature: embed the question, retrieve chunks, build a prompt that contains them, and instruct the model to answer only from what it was given. The parts that decide quality are the instruction, the ordering of the chunks, and what happens when nothing relevant is retrieved. Give the model an explicit way to say it does not know, cite the source ids so an answer can be checked, and cap the retrieved context so a long tail of marginal chunks cannot crowd out the good one.",
   "code": r'''hits = search(question, k=8)
if not hits or hits[0]["score"] < MIN_SCORE:
    return "I could not find that in the documentation."

context = "\n\n".join(f"[{h['metadata']['doc']}] {h['metadata']['text']}" for h in hits)
prompt = f"""Answer only from the sources below. If they do not contain the answer, say so.
Cite the source id in brackets.

{context}

Question: {question}"""''',
   "lang": "python"},
  {"name": "Freshness: updates, deletes and re-embedding",
   "body": "A vector index is a copy of your content, and copies go stale. The three jobs that keep it honest are reingestion when a document changes, deletion when it goes away, and a periodic full rebuild when the embedding model or the chunking changes. Stable ids make the first two cheap: the same id upserted replaces the record, and a delete by id removes it. Deletion is the one teams forget, which is how a retrieval system keeps citing a policy that was withdrawn six months ago. Keep the source document's version or modified time in metadata and you can find what has drifted.",
   "code": r'''# update: same id, new vector and metadata
index.upsert(namespace=ns, vectors=[rec(doc_id, i, new_chunk)])
# delete: the ids that no longer exist in the source
index.delete(namespace=ns, ids=[f"{doc_id}#{i}" for i in removed])
# audit: what was ingested from before the last source change
stale = index.query(namespace=ns, vector=probe, top_k=100,
                    filter={"modified": {"$lt": cutoff}}, include_metadata=True)''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "Build documentation search from an empty index",
   "problem": "A product has 4,000 documentation pages and a search box that matches keywords, so a question phrased in the user's words returns nothing. The team wants semantic search over the docs, with a filter for product version.",
   "steps": [
    {"text": "Choose the embedding model first and record its dimension and metric, because those are baked into the index at creation and expensive to change.",
     "code": r'''DIM, METRIC = 1024, "cosine"
pc.create_index(name="docs", dimension=DIM, metric=METRIC,
                spec={"serverless": {"cloud": "aws", "region": "us-east-1"}})'''},
    {"text": "Chunk by section, keeping the heading in the chunk text, and use an id derived from the source path and chunk index so reingestion replaces instead of duplicating.",
     "code": r'''for path, text in pages():
    for i, chunk in enumerate(chunks(text)):
        rec = {"id": f"{path}#{i}", "values": embed([f"{title(path)}\n\n{chunk}"])[0],
               "metadata": {"text": chunk, "doc": path, "version": version(path)}}
        batch.append(rec)'''},
    {"text": "Upsert in batches, and write the count you intended next to the count you sent, because a silent partial ingest is the most common first-day bug.",
     "code": r'''for b in batched(records, 100):
    index.upsert(namespace="docs", vectors=b)
assert index.describe_index_stats().total_vector_count == len(records)'''},
    {"text": "Query with the same model, a version filter and a score floor, so a question the docs do not answer returns an honest message instead of the eight least-bad chunks.",
     "code": r'''hits = index.query(namespace="docs", vector=embed([q])[0], top_k=8,
                    filter={"version": {"$eq": v}}, include_metadata=True).matches
hits = [h for h in hits if h.score >= 0.25]'''},
   ],
   "final": "Search returns relevant sections for questions phrased in user language, the version filter keeps old docs out, and the score floor turns a miss into a message rather than a confident wrong answer."},
  {"title": "Find out why retrieval misses the right document",
   "problem": "Users report that the assistant says the documentation does not cover a topic that the documentation clearly covers. The team's instinct is to raise top_k from eight to forty, which will raise cost and latency and probably not fix it.",
   "steps": [
    {"text": "Build a small labelled set: twenty questions, each with the doc id that should be retrieved. Without it, every change is a guess.",
     "code": r'''CASES = [("how do I rotate an api key", {"security/api-keys.md"}),
         ("what is the refund window", {"billing/refunds.md"})]'''},
    {"text": "Measure recall at several k, then inspect the misses directly: what was retrieved, and where the correct doc actually ranked.",
     "code": r'''for q, want in CASES:
    got = search(q, k=8)
    if not ({h["metadata"]["doc"] for h in got} & want):
        print(q, "->", [(h["metadata"]["doc"], round(h["score"], 3)) for h in got])'''},
    {"text": "Read the chunk that should have matched. In this case the answer was split across a chunk boundary, so the text that matched the question was in one record and the answer in the next.",
     "code": r'''# fix: overlap, and split on headings rather than a fixed character count
parts = chunks(section, size=1200, overlap=300)'''},
    {"text": "Re-measure after the change, and only then tune k. If recall at eight went from 0.6 to 0.9, k stays where it is.",
     "code": r'''print(recall_at_k(CASES, 8))   # 0.6 -> 0.9 without touching k'''},
   ],
   "final": "The problem was chunking, not the index. Recall improved by changing what a record contains, and the query cost did not move because k did not change."},
  {"title": "Isolate tenants with namespaces instead of filters",
   "problem": "A multi-tenant product filters by tenant id in metadata. A query that forgets the filter returns another customer's documents, which is a data leak waiting for one careless code path.",
   "steps": [
    {"text": "Make the tenant part of the call signature so a query without a tenant is not expressible, and map it to a namespace rather than a filter value.",
     "code": r'''def search(tenant_id: str, q: str, k: int = 8):
    return index.query(namespace=f"t-{tenant_id}", vector=embed([q])[0], top_k=k,
                       include_metadata=True).matches'''},
    {"text": "Write with the same namespace, and assert at ingest that every record's tenant matches the namespace it is written to.",
     "code": r'''assert all(r["metadata"]["tenant"] == tenant_id for r in batch)
index.upsert(namespace=f"t-{tenant_id}", vectors=batch)'''},
    {"text": "Test the boundary: a query in one tenant's namespace must never return a record from another, and a delete for one tenant must not touch the rest.",
     "code": r'''assert not ({r["metadata"]["tenant"] for r in search("acme", "refund policy")} - {"acme"})'''},
   ],
   "final": "The tenant is in the namespace, so isolation is a property of the query path rather than of every filter anyone remembers to write. Deleting a tenant becomes a namespace delete."},
  {"title": "Keep the index fresh when documents change",
   "problem": "The index was built once, and six months later the assistant answers questions using a policy that was withdrawn. Nothing in the system noticed, because the source documents changed and the vectors did not.",
   "steps": [
    {"text": "Give every record an id that is a function of the source path and chunk index, so an update is an upsert and a removal is a delete of known ids.",
     "code": r'''rec_id = f"{path}#{i}"'''},
    {"text": "Run the sync as a diff against the source: changed documents are re-embedded, deleted ones are removed, and the counts are asserted per run.",
     "code": r'''for doc in changed_since(last_run):
    index.upsert(namespace=ns, vectors=records_for(doc))
for doc in deleted_since(last_run):
    index.delete(namespace=ns, ids=ids_for(doc))'''},
    {"text": "Store the source modified time in metadata so drift is queryable, and alert when a document's age in the index exceeds its age in the source.",
     "code": r'''filter={"modified": {"$lt": cutoff}}   # candidates for a stale check'''},
    {"text": "When the embedding model or the chunking changes, write to a new namespace and switch reads only after a recall check, so the old index stays usable while the new one is verified.",
     "code": r'''search_ns = "docs-v2"   # flip this one line after recall_at_k improves'''},
   ],
   "final": "The index tracks the source, deletions propagate, and a model change is a parallel build with a verified switch instead of a night of downtime."},
 ],
 "mistakes": [
  {"title": "Changing the embedding model without reindexing",
   "wrong": "Switching to a better embedding model for queries only, because re-embedding the corpus takes hours, and the old vectors are still in the index.",
   "right": "Treat the model as part of the index: re-embed everything into a new namespace, verify recall, then switch. Queries and documents must come from the same model.",
   "why": "Vectors from different models are not comparable, so the nearest neighbours become arbitrary while the results still look like search results. Catch it by storing the model name in the index's metadata or config and asserting that the query model equals the ingest model on every request."},
  {"title": "Trusting top_k as a recall dial",
   "wrong": "Raising top_k from eight to forty when retrieval misses, then pasting forty chunks into the prompt because more context must be better.",
   "right": "Measure recall at k on a labelled set, find the knee, and fix the cause, which is usually chunking, the query text, or a filter that excludes the right record.",
   "why": "If the right record ranks below the cut because the chunk does not contain the answer, a larger k just adds noise and cost while the model gets worse at finding the signal. Catch it by logging the rank of the correct document for known questions; if it is usually outside the top twenty, the problem is not k."},
  {"title": "Using metadata filters for tenant isolation",
   "wrong": "One namespace for all customers, with a tenant id in metadata and a filter in every query, added by hand in each code path.",
   "right": "A namespace per tenant, and a query function whose signature requires the tenant, so a query without isolation cannot be written.",
   "why": "A filter is a line of code that someone will forget, and the failure is another customer's data in a prompt. A namespace makes the isolation structural. Catch it with a test that queries as one tenant and asserts no record from another appears."},
  {"title": "Ignoring score distributions",
   "wrong": "Taking the top eight results unconditionally, including when every score is low, so the model is handed eight irrelevant chunks and asked to answer from them.",
   "right": "A score floor calibrated per index and model, plus an explicit not-found path in the prompt and in the product.",
   "why": "Retrieval always returns something, so an unfiltered query makes every question look answerable and the assistant invents answers from noise. Catch it by plotting score distributions for answerable and unanswerable questions; the floor sits where they separate."},
  {"title": "Forgetting deletes",
   "wrong": "An ingest job that upserts changed documents and never removes records for documents that were deleted or moved, on the assumption that stale content will rank low.",
     "right": "A sync that diffs against the source and deletes ids for removed content, with a periodic audit of records whose source no longer exists.",
   "why": "Stale records keep ranking, and a withdrawn policy is exactly the kind of text a retrieval system loves: specific, keyword-rich and confident. Catch it by counting records whose source path is missing from the current corpus; the number should be zero."},
 ],
 "interview": [
  {"q": "What does a vector database actually do that a normal database does not?",
   "a": "It answers nearest-neighbour queries over high-dimensional vectors, approximately, at scale. A normal database can do an exact scan of a vector column, which is fine at small sizes and hopeless at millions of rows, so the value is the approximate index and the operations around it: sharding, replicas, metadata filtering and incremental writes. What it does not do is understand text. The meaning is in the embedding model; the database only compares numbers."},
  {"q": "How do you choose the embedding model?",
   "a": "Start from the task and the data: language coverage, domain, the maximum input length, the dimension you can afford to store, and whether it is available as a service you can call at ingest time. Then measure on a labelled set of your own queries rather than on a public benchmark, because retrieval quality is domain specific. The decision is expensive to reverse, since changing it means re-embedding everything, so it deserves the time teams usually spend tuning the index."},
  {"q": "Serverless or pod-based?",
   "a": "It depends on traffic shape. Serverless fits bursty or low-volume query traffic, removes capacity decisions, and charges for storage and reads, with a cold-start cost when a namespace has been idle. Pod-based fits sustained heavy query load with tight latency, where you want replicas for throughput and predictable capacity. Because switching means reindexing, the honest answer is to look at the first year's expected traffic rather than the first month's."},
  {"q": "How do namespaces differ from metadata filters?",
   "a": "A namespace partitions the index for search: a query sees exactly one namespace, so records in another are unreachable, and deleting a namespace deletes its records. A metadata filter narrows within a namespace at query time. Namespaces are the right tool for tenant isolation and for large partitions you switch between, like a model version. Filters are the right tool for attributes that vary per query, like language or document type."},
  {"q": "How do you decide chunk size?",
   "a": "From the retrieval unit you want, not from a character count someone recommended. A chunk should contain one answerable thing and enough context to be read alone, so section boundaries usually beat fixed windows, and overlap covers the case where an answer straddles a boundary. Then measure: if recall is low and the right document ranks just outside the cut, the chunks are probably too large; if answers are split across two results, they are too small."},
  {"q": "What does top_k cost you, and how do you pick it?",
   "a": "Latency grows and the prompt grows, so cost grows in both directions, and past a point extra context makes the model worse at finding the relevant part. Pick it from a recall curve on labelled questions: the smallest k where recall stops improving. If the correct document usually ranks outside the top twenty, the problem is chunking or the query, and raising k only hides it."},
  {"q": "How do you handle a query that has no good match?",
   "a": "With a score floor and an explicit not-found path. Retrieval always returns something, so an unfiltered query makes every question look answerable, and the model will build an answer from irrelevant text. Calibrate the floor from the score distribution of answerable versus unanswerable questions, instruct the model to say it does not know when the sources do not contain the answer, and return that message to the user rather than a hedge."},
  {"q": "How do you keep the index in sync with the source of truth?",
   "a": "Stable ids derived from the source, so an update is an upsert and a removal is a delete of known ids, and a sync job that diffs against the source rather than reingesting everything. Store the source modified time in metadata so you can find drift, and assert counts per run because a partial ingest fails silently. Deletes are the part teams forget, and a withdrawn document is exactly what a retrieval system likes to cite."},
  {"q": "How would you evaluate a retrieval system?",
   "a": "Two levels. Retrieval: recall at k and mean reciprocal rank on a labelled set of questions with the correct document ids, which tells you whether the right thing is found. End to end: whether the answer is correct, grounded in the retrieved sources, and refuses when it should. Keep the labelled set small but real, add every production failure to it, and run both after any change to chunking, model, filters or prompt."},
  {"q": "What would make you move off Pinecone, and what would that cost?",
   "a": "Cost at sustained volume, a latency requirement the managed service cannot meet in a region, a need for a query feature it does not have such as hybrid search with your own ranking, or a data residency rule. The cost is a reindex and a dual-write period: build the new store, write to both, verify recall and latency, then switch reads. That is why the embedding model and ids should be documented outside the vendor from day one."},
 ],
 "practice": [
  {"task": "Build a labelled evaluation set of twenty questions over a corpus you know, with the document id that should be retrieved for each.",
   "good": "Recall at k is a number you can print, and every later change to chunking, model or filters is judged against it. The set includes questions the corpus cannot answer, so the not-found path is tested too."},
  {"task": "Measure recall at k equal to four, eight, sixteen and thirty-two, and plot the curve before changing anything.",
   "good": "The knee of the curve is visible and the chosen k sits on it. If recall is flat and low, the diagnosis moves to chunking or the query rather than the index."},
  {"task": "Add a sync job with upserts, deletes and a count assertion, and run it twice to prove it is idempotent.",
   "good": "The second run changes nothing and the vector count is identical. Deleting a source document removes its records, and a record count matches the expected total from the corpus."},
 ],
 "next": [
  ["Function Calling and Structured Outputs", "#/skill/function-calling-and-structured-outputs"],
  ["Anthropic API", "#/skill/anthropic-api"],
  ["Elasticsearch", "#/skill/elasticsearch"],
  ["AI Agents", "#/skill/ai-agents"],
 ],
}

COMPANY = [
  {"title": "Why a managed vector index exists at all",
   "context": "The first wave of semantic search ran on an approximate nearest neighbour library inside an application process, with the index rebuilt from a file on startup. That works for a static corpus and falls apart for anything that changes, because incremental updates, deletion and multi-process access are the hard parts, not the search itself.",
   "flow": [
    {"step": "Start from the operational gap: an index that must be updated continuously, served from many processes, and rebuilt without downtime.",
     "code": r'''# library index: build in memory, serve from one process
# managed index: write through an API, read from anywhere, scale independently'''},
    {"step": "Make the write path the product: upsert by id, delete by id, and partitions that can be dropped whole.",
     "code": r'''index.upsert(vectors=[{"id": "doc#1", "values": vec, "metadata": {"text": "Refunds within 30 days"}}])'''},
    {"step": "Expose filtering as part of the query, because real retrieval always has a scope: tenant, version, language, permission.",
     "code": r'''index.query(vector=q, top_k=8, filter={"version": {"$eq": "2026-01"}})'''},
   ],
   "failures": [
    {"what": "Teams treated the index as a cache that would eventually be right, ran a one-off ingest, and served stale content for months.",
     "why": "The write path was built as a migration script rather than as a job with a schedule, a diff and a count assertion.",
     "fix": "A sync job that upserts changed documents, deletes removed ones, and asserts counts, run on a schedule and after every content deploy."},
    {"what": "A tenant filter was omitted on one code path and returned another customer's documents into a prompt.",
     "why": "Isolation was a metadata field that every query had to remember to filter on.",
     "fix": "A namespace per tenant, with the tenant as a required argument of the search function, so the unsafe call cannot be written."},
   ],
   "question": "Which parts of a retrieval system are the vendor's problem, and which remain yours no matter which vendor you pick?"},
  {"title": "Retrieval quality in a support assistant",
   "context": "A support assistant answers from a documentation corpus and a set of past tickets. Users complain about confident wrong answers, and the team's first response was to increase the number of retrieved chunks and add a stronger instruction not to hallucinate.",
   "flow": [
    {"step": "Instrument before changing: log the retrieved ids, their scores and the rank of the document that contained the answer, for a sample of real questions.",
     "code": r'''log.info(json.dumps({"q": q, "hits": [(h["id"], round(h["score"], 3)) for h in hits]}))'''},
    {"step": "Split the corpus by purpose. Policy documents answer policy questions and tickets answer how-to questions, so they belong in separate namespaces with separate prompts.",
     "code": r'''search(ns="policy", q=q); search(ns="tickets", q=q)   # then merge or route'''},
    {"step": "Calibrate a score floor from the distributions of answerable and unanswerable questions, and make not-found a normal product state.",
     "code": r'''if not hits or hits[0]["score"] < FLOOR: return NOT_FOUND_MESSAGE'''},
    {"step": "Re-measure recall and answer correctness on a fixed set after each change, so improvement is a number rather than an opinion.",
     "code": r'''print(recall_at_k(CASES, 8), answer_accuracy(CASES))'''},
   ],
   "failures": [
    {"what": "Raising top_k and adding a stronger no-hallucination instruction made answers longer and no more correct, and doubled the token cost.",
     "why": "The retrieved set did not contain the answer, so more chunks added noise and the instruction could not create evidence.",
     "fix": "Fix retrieval first: measure recall at k, inspect the misses, and change chunking or the embedding model before touching the prompt."},
    {"what": "Old policy versions stayed in the index after being superseded, and the assistant cited a withdrawn rule with total confidence.",
     "why": "Ingestion only ever added records, and nothing deleted the ids of replaced documents.",
     "fix": "Stable ids plus a sync that deletes removed ids, with a version in metadata so reads can be scoped to the current one."},
   ],
   "question": "If the retrieved context does not contain the answer, what in the pipeline is supposed to notice, and what does the user see when it does?"},
 ]

PROJECTS = [
  {"title": "Documentation search with a measured baseline",
   "brief": "Ingest a documentation corpus into a Pinecone index, build a search endpoint, and establish recall at k on a labelled set before tuning anything.",
   "time": "Two days",
   "stack": "Python, the Pinecone client, any embedding model, a small labelled question set",
   "steps": [
    {"text": "Create the index with the dimension and metric of your embedding model, and write both into the project config so a mismatch is impossible.",
     "code": r'''DIM, METRIC = 1024, "cosine"   # must match the embedding model'''},
    {"text": "Chunk by section with overlap, keep the heading in the text, and derive ids from the source path plus chunk index.",
     "code": r'''{"id": f"{path}#{i}", "values": vec, "metadata": {"text": chunk, "doc": path}}'''},
    {"text": "Upsert in batches and assert the vector count against the number of chunks you generated.",
     "code": r'''assert stats.total_vector_count == expected'''},
    {"text": "Build the query path with a score floor and a not-found answer, then measure recall at four values of k.",
     "code": r'''for k in (4, 8, 16, 32): print(k, recall_at_k(CASES, k))'''},
   ],
   "done": ["Every chunk is in the index and the counts match", "Recall at k is a printed number with the k that produced it", "An unanswerable question returns not-found rather than chunks"],
   "learn": "The baseline is the deliverable. Once recall is measurable, every later decision about chunking, model and k has a referee."},
  {"title": "A sync job that keeps the index honest",
   "brief": "Write an ingestion job that upserts changed documents, deletes removed ones, and is safe to run twice, with a report of what it changed.",
   "time": "One day",
   "stack": "Python, the Pinecone client, a manifest of the corpus with modified times",
   "steps": [
    {"text": "Build a manifest of source path, hash and modified time, and compare it with the previous run's manifest rather than with the index.",
     "code": r'''changed = [p for p in manifest if prev.get(p) != manifest[p]]'''},
    {"text": "Upsert new and changed documents with stable ids, and delete the ids of removed documents.",
     "code": r'''index.delete(ids=[f"{p}#{i}" for p in removed for i in range(prev_chunks[p])])'''},
    {"text": "Assert counts and log a summary: documents changed, records written, records deleted, total in the index.",
     "code": r'''log.info("changed=%s written=%s deleted=%s total=%s", len(changed), w, d, total)'''},
    {"text": "Run it twice in a test and assert the second run changes nothing, which is what makes it safe to schedule.",
     "code": r'''assert run() == {"changed": 0, "written": 0, "deleted": 0}'''},
   ],
   "done": ["A deleted source document leaves no records behind", "A second run is a no-op", "The summary reconciles with the index's own count"],
   "learn": "Freshness is a job, not a feature. The diff and the delete are the parts that keep a retrieval system from citing last year's policy."},
  {"title": "Recall regression harness in CI",
   "brief": "Make retrieval quality a test: run recall at k against a labelled set on every change to chunking, model or prompt, and fail the build when it drops.",
   "time": "Half a day",
   "stack": "Python, pytest, a small labelled set, a staging namespace",
   "steps": [
    {"text": "Keep the labelled set in the repository as data, with the question and the expected document ids, including unanswerable cases.",
     "code": r'''[{"q": "rotate an api key", "docs": ["security/api-keys.md"]}, {"q": "pricing for mars", "docs": []}]'''},
    {"text": "Build the staging namespace from a fixed snapshot so the test is deterministic and cheap to rebuild.",
     "code": r'''pytest.fixture(scope="session") def ns(): return build_snapshot_ns("test-snapshot")'''},
    {"text": "Assert recall above a threshold and the not-found behaviour for unanswerable questions, with the failing cases printed.",
     "code": r'''assert recall >= 0.85, failures'''},
   ],
   "done": ["CI fails when recall drops below the threshold", "Unanswerable questions return not-found in the test", "The harness runs in minutes against a snapshot namespace"],
   "learn": "Quality that is not tested regresses quietly. A small labelled set in CI is worth more than a large benchmark nobody runs."},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "system design", "practical", "practical", "practical", "debugging", "debugging", "system design", "system design"]

DIAGRAMS = {"concept": {
  "Chunking: what you store is what you retrieve": {
   "svg": chain([
    {"t": "Source document", "s": "Sections, headings, tables", "f": "Splitting on character count cuts mid-sentence"},
    {"t": "Chunk", "s": "One answerable thing, with its heading", "f": "The answer straddles two chunks"},
    {"t": "Embedding", "s": "The same model that will embed queries", "f": "A different model on the two sides"},
    {"t": "Record", "s": "Id, vector, metadata with the text", "f": "Unstable ids, so reingest duplicates"},
    {"t": "Retrieved chunk", "s": "Text pasted into the prompt", "f": "Metadata has no text, so nothing to paste"},
   ]),
   "caption": "The record is the retrieval unit. Everything about answer quality is decided here, before the index is involved.",
   "steps": steps(
    ("Read the source", "A document with structure", "Sections and headings", "Chunking ignores structure and cuts through an answer"),
    ("Cut into chunks", "One answerable thing per chunk", "Chunk text with overlap", "Fixed windows split an answer across two records"),
    ("Add context", "The heading goes into the chunk text", "A self-contained passage", "A chunk with no heading is unreadable alone"),
    ("Embed", "The ingest model produces the vector", "A vector per chunk", "A different model embeds the query later"),
    ("Store with metadata", "Id, vector and the text itself", "A record in the index", "The text is not stored, so retrieval returns ids you cannot use"),
   )},
  "RAG: putting retrieval in the prompt": {
   "svg": chain([
    {"t": "Question", "s": "The user's words", "f": "Query text rewritten into keywords, losing meaning"},
    {"t": "Query vector", "s": "The same model as ingest", "f": "A model mismatch makes neighbours arbitrary"},
    {"t": "Top k with a filter", "s": "Scope, then nearest neighbours", "f": "No filter, so another tenant's text is in scope"},
    {"t": "Score floor", "s": "Below the floor means not found", "f": "Every query returns something, so every question looks answerable"},
    {"t": "Prompt", "s": "Sources with ids, and an instruction to cite", "f": "Sources with no ids, so an answer cannot be checked"},
   ]),
   "caption": "Retrieval in a prompt is a chain with two honest exits: an answer grounded in the sources, or an explicit not-found.",
   "steps": steps(
    ("Embed the question", "The query goes through the ingest model", "A query vector", "A different model, so distance stops meaning similarity"),
    ("Retrieve within scope", "Namespace plus metadata filter, then top k", "Candidate records with scores", "No scope, so the search crosses tenants or versions"),
    ("Apply the floor", "Scores below the floor are dropped", "A filtered set or an empty one", "No floor, so noise is treated as evidence"),
    ("Build the prompt", "Sources with ids, plus an instruction to answer only from them", "A grounded prompt", "No ids, so citations cannot be verified"),
    ("Answer or refuse", "The model answers, or says it does not know", "A cited answer or a not-found message", "Refusal is not a product state, so the model invents instead"),
   )},
  },
}

VIDEOS = {
 "Vectors, embeddings and similarity": {"id": "gl1r1XV0SLw", "title": "What is a Vector Database? Powering Semantic Search & AI Applications", "channel": "IBM Technology", "length": "9:48", "views": "1,065,576", "why": "The best short explanation of what an embedding space is and why nearest neighbour search is the operation, from a channel with the production experience to back it."},
 "Indexes: serverless and pod-based": {"id": "H6kCi7esgw0", "title": "Getting Started with Pinecone", "channel": "Pinecone", "length": "8:57", "views": "7,147", "why": "The vendor's own walkthrough of creating an index and writing records, which is the fastest way to see the API shape before reading docs."},
 "Upsert, namespaces and metadata filters": {"id": "ttnPUbiLjv0", "title": "SDK(s) in Pinecone Vector DB", "channel": "New Machina", "length": "6:21", "views": "264", "why": "Shows the SDK calls including namespaces and metadata. A small channel with modest numbers, so use it for the mechanics and check the docs for current limits."},
 "The embedding model is the design decision": {"id": "2aZ90zcJUJI", "title": "Pinecone Vector Database Tutorial 2027 | Getting Started With Pinecone Vector Database | Simplilearn", "channel": "Simplilearn", "length": "20:54", "views": "5,302", "why": "A full walkthrough that includes choosing and wiring an embedding model, which is where most of the real decisions sit."},
 "Chunking: what you store is what you retrieve": {"id": "vvp97qJB6CU", "title": "RAG Chunking Strategies Explained (Fixed Size vs Semantic Chunking)", "channel": "KodeKloud", "length": "2:12", "views": "17,360", "why": "Two minutes on the chunking tradeoff that decides retrieval quality, which is a better use of time than a longer tour of the API."},
 "Query tuning: top_k, recall and latency": {"id": "cZyTZ-EMskI", "title": "Vector Database Search: HNSW Algorithm Explained", "channel": "Redis", "length": "13:04", "views": "17,844", "why": "Explains the approximate index underneath, which is what makes top_k a recall dial rather than a quantity dial."},
 "RAG: putting retrieval in the prompt": {"id": "erUfLIi9OFM", "title": "End To End LLM Langchain Project using Pinecone Vector Database #genai", "channel": "Krish Naik", "length": "36:00", "views": "134,374", "why": "A complete retrieval pipeline built end to end, useful for seeing the prompt assembly in context. Uses a framework, so read it for the shape rather than the code."},
 "Freshness: updates, deletes and re-embedding": {"id": "pY_7RSUnotk", "title": "Getting started with Pinecone monthly webinar (November 2025)", "channel": "Pinecone", "length": "41:54", "views": "581", "why": "The vendor's longer session covers index lifecycle and updates, which is the part that decides whether an index stays honest. Long, and small numbers, so treat it as reference."},
}

_EXTRA = [
 " The consequence for design is that the embedding model, the dimension and the metric are one decision, and the index is a cache of that decision rather than a source of truth.",
 " Serverless removes capacity planning but not the cold start, so a latency-sensitive path needs a warm-up query or a minimum replica rather than hope.",
 " Metadata is for filtering and for returning the citation text; a record with no metadata is a vector you cannot cite, debug or delete selectively.",
 " Record the model name and version next to the index name, because the failure mode of a mismatched model is a plausible ranking rather than an error.",
 " Chunk on structure first, then size, and keep the heading inside the text so a retrieved passage is understandable without its neighbours.",
 " Measure recall against a labelled set before you tune, because every knob that improves latency also quietly removes answers.",
 " The prompt contract, the score floor and the citation check are part of retrieval quality, not a layer above it.",
 " Freshness is a pipeline property: an id per chunk, a document version, and a delete path that runs when the source disappears.",
]
for _i, _s in enumerate(_EXTRA):
    PAGE["concepts"][_i]["body"] = PAGE["concepts"][_i]["body"] + _s

PAGE["concepts"] += [
 {"name": "Sparse and hybrid vectors in one index",
  "body": "A dense vector captures meaning and loses exact strings, so a SKU, an error code or a rare surname can rank badly. Pinecone indexes sparse vectors alongside dense ones, and a query can carry both: the dense part finds paraphrases, the sparse part (a BM25 or SPLADE style representation) finds the exact token, and the scores are combined before the top_k is chosen. That is hybrid retrieval without running two systems, and it is the single biggest quality win for catalogue and support search. The cost is that you must produce the sparse representation at ingestion and at query time with the same encoder, and that the balance between the two scores is a parameter you tune on a labelled set rather than a default you trust.",
  "code": r'''# dense and sparse in the same record, queried together
records = [
    {"id": "sku#KTL-991",
     "values": dense_vec,                       # from the embedding model
     "sparse_values": {"indices": [1042, 88123], "values": [0.81, 0.42]},
     "metadata": {"text": "KTL-991 1.5 litre steel kettle", "doc": "catalogue"}},
]
index.upsert(namespace="catalogue", vectors=records)

res = index.query(
    namespace="catalogue",
    top_k=5,
    vector=dense_query_vec,
    sparse_vector={"indices": [1042], "values": [0.93]},   # the exact SKU term
    include_metadata=True,
)
for match in res["matches"]:
    print(round(match["score"], 3), match["metadata"]["text"][:60])''',
  "lang": "python"},
 {"name": "What you actually pay for",
  "body": "A managed vector index bills for storage, for writes and for reads, and the three are driven by different things: storage by the number of vectors times the dimension, writes by ingestion and re-embedding, reads by queries times the amount of data scanned. That has two practical consequences. Dimension is a cost decision as well as a quality one, so a 1536-dimension model costs more to store than a 768-dimension one and the extra quality has to be worth it. And re-embedding a large corpus is a write bill plus an embedding bill at once, which is why a model change is planned rather than improvised. Namespaces make the accounting possible: one per tenant or per environment, so a cost surprise has an owner.",
  "code": r'''def monthly_cost(n_vectors, dimension, bytes_per_float=4,
                 queries_per_month=0, writes_per_month=0,
                 storage_rate_per_gb=0.33, read_rate_per_million=8.25,
                 write_rate_per_million=2.0):
    gb = n_vectors * dimension * bytes_per_float / 1e9
    storage = gb * storage_rate_per_gb
    reads = queries_per_month / 1e6 * read_rate_per_million
    writes = writes_per_month / 1e6 * write_rate_per_million
    return {"storage_gb": round(gb, 2), "storage": round(storage, 2),
            "reads": round(reads, 2), "writes": round(writes, 2),
            "total": round(storage + reads + writes, 2)}

print(monthly_cost(1_000_000, 1536, queries_per_month=2_000_000, writes_per_month=1_000_000))
print(monthly_cost(1_000_000, 768, queries_per_month=2_000_000, writes_per_month=1_000_000))''',
  "lang": "python"},
 {"name": "Batching writes: size, throughput and the partial failure",
  "body": "An upsert is a network call with a payload limit, so ingestion is a loop over batches rather than one call per record or one call for a million. Batch by a few hundred records or a few megabytes, whichever comes first, and send batches concurrently with a bounded pool so a slow batch does not stall the rest. Partial failure is the part people miss: a batch can succeed for most records and fail for some, so the ingestion job has to read the response, retry the failures with backoff, and record what never made it. And the whole job should be idempotent, which it is only if the ids are deterministic, so a rerun replaces the same records rather than duplicating them.",
  "code": r'''import time

def batched(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]

def ingest(index, records, namespace, batch_size=200, retries=3):
    written, failed = 0, []
    for batch in batched(records, batch_size):
        for attempt in range(retries):
            try:
                resp = index.upsert(namespace=namespace, vectors=batch)
                written += resp.get("upserted_count", len(batch))
                break
            except Exception as err:                     # network or quota
                if attempt == retries - 1:
                    failed.extend(r["id"] for r in batch)
                else:
                    time.sleep(2 ** attempt)
    return {"written": written, "failed": failed}

records = [{"id": f"doc#{i}", "values": [0.1] * 8, "metadata": {"i": i}} for i in range(1000)]
print(len(list(batched(records, 200))), "batches of 200")''',
  "lang": "python"},
 {"name": "Keys, namespaces and the browser you must not trust",
  "body": "A Pinecone API key can read and write every namespace in the project, so it is a server-side secret and never a value in a mobile app or a browser bundle. The safe shape is a thin backend endpoint that authenticates the user, decides which namespace they may see, and runs the query with the server key; the client sends a question, never a namespace. Namespaces are the isolation mechanism, and a metadata filter is not a substitute, because a filter is applied after the search and a bug in the filter expression leaks another tenant's rows. Add a per-user rate limit on that endpoint, since a vector query is cheap to send and expensive to serve, and log the namespace with each call so an incident has a scope.",
  "code": r'''# server side: the client never names a namespace
from fastapi import Depends, HTTPException

def current_user():                      # stands in for real auth
    return {"id": "u_42", "tenant": "acme"}

@app.post("/search")
def search(body: dict, user=Depends(current_user)):
    if not body.get("question"):
        raise HTTPException(status_code=422, detail="question required")
    ns = f"tenant-{user['tenant']}"      # decided here, not by the caller
    vector = embed(body["question"])
    return index.query(namespace=ns, vector=vector, top_k=5, include_metadata=True)

# never: the browser holds the key and sends namespace=tenant-other''',
  "lang": "python"},
 {"name": "Backups, rebuilds and the index you can reconstruct",
  "body": "A vector index is derived data: every record can be rebuilt from the source document plus the embedding model, as long as you kept both. That is the real backup plan, and it is worth testing, because a rebuild that takes three days is not a plan. Keep the source documents, the chunking code, the embedding model name and version, and the ingestion job in version control; then a lost index is a rerun rather than a loss. Collections and index snapshots cover the shorter-term cases, but treat them as a convenience: a snapshot restores vectors you could have recomputed, while a missing embedding model version is unrecoverable if the provider retires it.",
  "code": r'''import hashlib, json

def record_for(doc_id, chunk_index, text, embed, model_version):
    vector = embed(text)
    return {
        "id": f"{doc_id}#{chunk_index}",
        "values": vector,
        "metadata": {
            "doc": doc_id,
            "chunk": chunk_index,
            "model": model_version,
            "text_hash": hashlib.sha256(text.encode()).hexdigest()[:16],
            "text": text[:1000],
        },
    }

manifest = {"index": "docs", "embedding_model": "model-x", "version": "2026-12",
            "chunking": "heading-1200-200", "source": "s3://docs/prod"}
print(json.dumps(manifest, indent=2))
print("a rebuild is: read the manifest, re-chunk, re-embed, upsert the same ids")''',
  "lang": "python"},
]

_TAIL = {
 0: " Distance is a design choice: cosine ignores magnitude and suits text, dot product rewards magnitude and suits recommendations, and picking one after the index is built means rebuilding it.",
 1: " The index type also decides what you can tune later, so choose on the query pattern you will actually have rather than on the cheapest row in the pricing table.",
 4: " Keep the chunk id deterministic from the document id and the position, so a reingestion replaces records instead of duplicating them.",
 5: " Log the score of the top hit with every query; a distribution that drifts is the earliest signal that the corpus or the questions have changed.",
 6: " A refusal path is part of the design: a score floor, a fixed message and a link to a human, decided before the first wrong answer reaches a customer.",
 7: " Deletes are the half people forget, and the failure is quiet: a removed policy keeps answering questions because nothing told the index it was gone.",
 8: " Start with dense only if you must ship this week, then add the sparse half as a measured improvement rather than a rewrite.",
 9: " Put the cost estimate in the design document, because a vector index is cheap to start and the bill arrives with the traffic.",
 10: " Log the ids that failed permanently, and make the ingestion job safe to rerun, since the only reliable recovery is running it again.",
 11: " Rotate the key on a schedule and keep it out of logs; a leaked vector key exposes every namespace in the project, not just one tenant.",
 12: " Write the manifest before you need it, and rehearse the rebuild once on a staging index so the first real run is not the first run.",
}
for _i, _s in _TAIL.items():
    PAGE["concepts"][_i]["body"] = PAGE["concepts"][_i]["body"] + _s

PAGE["mistakes"] += [
 {"title": "Sending the API key to the browser",
  "wrong": "const pc = new Pinecone({ apiKey: process.env.NEXT_PUBLIC_PINECONE_KEY });   // in a client bundle",
  "right": "// the browser calls your endpoint; the endpoint holds the key and picks the namespace",
  "why": "A key shipped to a browser is a key in a bundle anyone can read, and a Pinecone key reaches every namespace in the project. It is also visible in the network tab of every user. Keep the key on the server, authenticate the user, and let the server decide which namespace the query may touch."},
 {"title": "Using a metadata filter as tenant isolation",
  "wrong": "index.query(vector=q, top_k=5, filter={\"tenant\": {\"$eq\": tenant_from_request}})",
  "right": "index.query(namespace=f\"tenant-{tenant_from_session}\", vector=q, top_k=5)",
  "why": "A filter narrows the result after the search and depends on the request being well formed; one missing clause returns another tenant's rows, and the bug is invisible until it is an incident. Namespaces are the boundary the index enforces. Use filters for content within a tenant, such as a document type or a date."},
 {"title": "Re-embedding a corpus without a plan for the bill",
  "wrong": "# change the model in the code and let the nightly job re-embed 8 million chunks",
  "right": "# build a shadow index with the new model, measure recall, then swap the alias",
  "why": "Re-embedding is a write bill and an embedding bill at the same time, and if it runs against the live index the corpus is briefly a mix of two vector spaces, which ranks nonsense without erroring. Build the new index alongside, compare it on the labelled set, then move traffic in one step and keep the old one until the new one is trusted."},
]

PAGE["interview"] += [
 {"q": "Why would you add sparse vectors to a dense index?",
  "a": "Because dense vectors miss exact strings: a SKU, an error code or a rare name ranks by whatever the model guessed the token means. A sparse representation carries the exact term, and querying both in one index gets hybrid retrieval without running a second system. The balance between the two scores is tuned on a labelled set, and the sparse encoder must be the same at ingestion and query time."},
 {"q": "What drives the cost of a vector index?",
  "a": "Storage scales with the number of vectors times the dimension, reads with queries times the data scanned, writes with ingestion and re-embedding. Dimension is therefore a cost decision as well as a quality one, and a model change is a write bill plus an embedding bill at once. Namespaces per tenant or environment make the cost attributable."},
 {"q": "How do you isolate tenants?",
  "a": "A namespace per tenant, chosen by the server from the authenticated session, never by the client. A metadata filter is applied after the search and depends on the request being well formed, so it is a convenience within a tenant rather than the boundary. The API key stays server-side, because it reaches every namespace in the project."},
 {"q": "How do you recover a lost or corrupted index?",
  "a": "Rebuild it: the vectors are derived from the source documents, the chunking code and the embedding model, so keep all three versioned and rehearse the rebuild on a staging index. Snapshots help for the short term, but the manifest of model and chunking parameters is what makes a rebuild possible at all, especially if the provider retires the model."},
]
