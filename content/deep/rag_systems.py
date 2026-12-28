# -*- coding: utf-8 -*-
"""Deep page: RAG Systems."""

from diagrams import chain, steps

PAGE = {
 'title': 'RAG Systems',
 'standfirst': 'A retrieval-augmented generation system is not a prompt trick. It is a search product with a language model bolted on the end, and almost every wrong answer you will ship comes from the search half.',
 'what': {
  'plain': 'A RAG system keeps your documents in a form a machine can search, finds the few passages that answer a question, and gives those passages to a language model as the only evidence it is allowed to use. Four moving parts: an ingest pipeline that turns files into chunks and vectors, an index that can be searched by meaning and by keyword, a retrieval step that picks a shortlist and reorders it, and a generation step that answers with citations or refuses. The model is the part everyone talks about and the cheapest part to change. The retrieval decisions are what decide whether the answer is right.',
  'picture': 'A support team has 14,000 help-centre articles and 40 of them change every working day. Their bot answers 9,000 questions a week. When it is wrong, the transcript usually shows the right article sitting at rank 12 while rank 1 to 4 were near-duplicates of an old version, and the model faithfully summarised the old version. Nobody had to touch the prompt to fix that: the fix was chunking on headings, keeping a document version in the payload, and filtering superseded articles out of the search.',
  'aside': 'If you remember one number from this page, make it recall at the retrieval step. If the answer is not in the eight passages you send, no prompt, model upgrade or temperature setting will produce it honestly.',
 },
 'why': {
  'problem': 'A language model knows what was in its training data and nothing about your company. The moment a question needs a current price, a specific policy clause, or a customer\'s own contract, the model has two options: say it does not know, or invent something plausible. RAG exists to make the first option unnecessary by putting the actual text in front of the model, and to make the second option detectable by attaching the source to every claim.',
  'before': 'Before RAG, teams either fine-tuned a model on their documents, which taught it style and not facts, or pasted everything into the prompt, which worked until the corpus outgrew the context window and the bill. The shift RAG made was architectural: retrieval became a separate, measurable component with its own metrics (recall at k, mean reciprocal rank) and its own failure modes, instead of a lump of text a prompt engineer hoped was complete.',
  'aside': 'The interview version of this: "why not just put everything in a million-token context window?" Because you pay for every token on every question, latency grows with the window, and models attend worse in the middle of a huge context. Retrieval is a cost and precision decision as much as a knowledge one.',
 },
 'concepts': [
  {'name': 'The pipeline, end to end',
   'body': 'There are two pipelines and they fail differently. The ingest pipeline runs when documents change: parse, clean, split into chunks, embed, write to the index with metadata. The query pipeline runs per question: embed the question (or rewrite it), retrieve candidates, rerank, assemble a prompt with numbered sources, generate an answer with citations, log everything. Ingest failures show up as missing or stale content; query failures show up as answers that are confident and wrong. Treat them as separate systems with separate tests, because a change to chunking silently invalidates every vector you already stored, and a change to the prompt never touches the index at all.',
   'code': '''# the two pipelines, at the shape level
def ingest(path):
    doc = parse(path)                        # pdf -> text + page numbers
    for ch in split(doc, target=700, overlap=80):
        ch["id"] = f"{doc.id}#{ch.page}:{ch.ordinal}"
        ch["vector"] = embed(ch["text"])
        index.upsert(ch)                     # text + vector + metadata together

def answer(question, tenant):
    q = rewrite(question)                    # "it" -> the thing it refers to
    cands = index.search(embed(q), k=40, filter={"tenant": tenant, "live": True})
    top = rerank(q, cands)[:8]
    prompt = render(top)                     # numbered sources, verbatim text
    return generate(prompt, question, max_tokens=400)   # cites [3], refuses if empty''',
   'lang': 'py'},
  {'name': 'Chunking: what a good chunk is',
   'body': 'A chunk is the unit of retrieval, so its size is a precision and recall trade. Too small and it loses the sentence that gives it meaning ("the second one applies only to enterprise plans" with no idea what "the second one" is). Too large and one irrelevant paragraph drags a chunk into the shortlist, then eats context you could have spent on a better passage. The practical answer is to split on structure first: headings, then paragraphs, then sentences, and only fall back to a fixed character count. Carry the document title and the heading path into the chunk text so an isolated passage still says what it is about. Overlap of 10 to 15 percent covers sentences that straddle a boundary. Then measure: build twenty questions whose answers you know are on page 3, and check the chunk containing that answer is retrievable.',
   'code': '''def split(doc, target=700, overlap=80):
    out, buf, heads = [], [], []
    for block in doc.blocks:                  # blocks keep their heading level
        if block.is_heading:
            heads = heads[:block.level - 1] + [block.text]
            continue
        text = block.text.strip()
        if not text:
            continue
        prefix = " > ".join(heads)            # the heading path travels with the text
        if len(" ".join(buf)) + len(text) > target and buf:
            out.append({"text": prefix + "\\n" + " ".join(buf), "page": block.page})
            buf = buf[-2:]                    # carry the tail as overlap
        buf.append(text)
    if buf:
        out.append({"text": prefix + "\\n" + " ".join(buf), "page": doc.last_page})
    return out''',
   'lang': 'py'},
  {'name': 'Embeddings and the vector index',
   'body': 'An embedding model turns text into a vector so that similar meanings land near each other. The index is an approximate nearest neighbour structure, usually HNSW, that answers "which vectors are closest to this one" without comparing against all of them. Approximation is the point: exact search over 10 million vectors is too slow per query, so HNSW builds a layered graph and walks it greedily, trading a small amount of recall for a large amount of speed. Two knobs matter in production. `ef_search` (or the equivalent search breadth) raises recall at the cost of latency, and it is the first thing to raise when recall is bad. The second is the embedding model itself: if you change models you must re-embed the entire corpus, because vectors from different models live in different spaces and cannot be compared.',
   'code': '''-- pgvector: the whole index in two statements
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE chunks (
  id text PRIMARY KEY,
  doc_id text NOT NULL,
  tenant text NOT NULL,
  live boolean NOT NULL DEFAULT true,
  body text NOT NULL,
  embedding vector(1024) NOT NULL
);
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- search: filter and limit in the same statement, never after
SET LOCAL hnsw.ef_search = 100;              -- recall knob, per transaction
SELECT id, body, embedding <=> $1 AS distance
FROM chunks
WHERE tenant = $2 AND live
ORDER BY embedding <=> $1
LIMIT 40;''',
   'lang': 'sql'},
  {'name': 'Hybrid retrieval: keywords plus vectors',
   'body': 'Dense retrieval is good at paraphrase and bad at rare tokens: part numbers, error codes, product names, surnames. BM25 is the reverse. Almost every serious RAG system runs both and fuses the two lists, which is a two-line change that lifts recall on the questions that used to fail. Reciprocal rank fusion is the usual fuser because it needs no score calibration between two systems that produce incomparable numbers: each document scores 1/(60 + rank) in each list and the scores are added. The failure mode is treating fusion as a replacement for reranking. Fusion fixes "the right document was not in the list at all". Reranking fixes "the right document was in the list but at position 14".',
   'code': '''def hybrid(q, tenant, k=40):
    dense = index.search(embed(q), k=k, filter={"tenant": tenant})
    sparse = bm25.search(q, k=k, filter={"tenant": tenant})   # same filter, same k
    scores = {}
    for rank, hit in enumerate(dense):
        scores[hit["id"]] = scores.get(hit["id"], 0) + 1 / (60 + rank)
    for rank, hit in enumerate(sparse):
        scores[hit["id"]] = scores.get(hit["id"], 0) + 1 / (60 + rank)
    ids = sorted(scores, key=scores.get, reverse=True)[:k]
    return [by_id[i] for i in ids]            # order is fused, text comes from the store''',
   'lang': 'py'},
  {'name': 'Reranking the shortlist',
   'body': 'A reranker is a cross encoder: it reads the question and one passage together and outputs a relevance score. That is far more accurate than comparing two independently computed vectors, and far too slow to run over a whole corpus, which is why it sits at the end of the funnel. Retrieve 40 to 100 candidates cheaply, rerank them, keep the top 5 to 8. Two practical details decide whether this helps or hurts. Keep the reranker model small enough that 40 pairs fit in your latency budget (a 100M parameter cross encoder scores 40 short passages in tens of milliseconds on CPU). And use the reranker score as a threshold, not only as a sort key: if the best score is below a calibrated cut-off, the honest answer is "the docs do not cover this", and that branch is what stops the model from free-associating.',
   'code': '''from sentence_transformers import CrossEncoder

reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", max_length=512)

def shortlist(question, candidates, keep=6, floor=0.15):
    pairs = [(question, c["text"][:2000]) for c in candidates]
    scores = reranker.predict(pairs)
    ranked = sorted(zip(candidates, scores), key=lambda x: -x[1])
    kept = [dict(c, rerank=float(s)) for c, s in ranked[:keep] if s >= floor]
    return kept, float(ranked[0][1]) if len(ranked) else 0.0

kept, best = shortlist(q, hybrid(q, tenant))
if not kept:
    return {"answer": "I could not find this in the documentation.", "sources": []}''',
   'lang': 'py'},
  {'name': 'Grounding, citations and saying I do not know',
   'body': 'Grounding is a constraint you enforce in code, not an instruction you hope the model follows. Three mechanisms do most of the work. Number the sources in the prompt and require every sentence to carry a bracket marker, so an unsupported claim is visible. Validate those markers after generation: strip any citation that points at a source not in the prompt, and flag answers where fewer than half the sentences are cited. Ask for a refusal path with a fixed shape ("not in the provided documents") so you can route it to a human instead of showing it as an answer. And keep the retrieved text verbatim in the prompt, with the doc title and date, because a model that can see the date stops quoting a policy that was replaced in March.',
   'code': '''SYSTEM = """Answer only from the SOURCES below. Every sentence must end with [n]
pointing at the source it came from. If the sources do not answer the question,
reply exactly: NOT_IN_SOURCES. Do not use outside knowledge."""

def render(sources):
    return "\\n\\n".join(f"[{i+1}] {s['title']} ({s['updated']})\\n{s['text']}"
                        for i, s in enumerate(sources))

def check(answer, n_sources):
    if answer.strip().startswith("NOT_IN_SOURCES"):
        return {"answer": None, "refused": True}
    cited = {int(x) for x in re.findall(r"\\[(\\d+)\\]", answer)}
    if not cited or max(cited) > n_sources:
        return {"answer": None, "refused": True, "why": "bad citation"}
    return {"answer": answer, "cited": sorted(cited)}''',
   'lang': 'py'},
  {'name': 'Evaluating retrieval and answers',
   'body': 'You cannot improve what you do not measure, and "it looks better" is how RAG systems rot. Build a golden set of 60 to 200 real questions with the document and page that answers each one. Then measure the two halves separately. Retrieval: recall at k (was the right chunk in the top 8), and mean reciprocal rank (how high). Generation: faithfulness (is every claim supported by the cited source), and answer correctness against the reference answer. Retrieval metrics are cheap and deterministic, so they run on every commit. Generation metrics need a judge model, so they run nightly with a fixed judge and a fixed prompt, and you keep the judge prompt in the repo like any other code. A regression in recall after a chunking change is a number you can point at in review.',
   'code': '''# a golden row is one question and where its answer lives
GOLDEN = [{"q": "what is the refund window for annual plans?",
           "doc": "billing/annual.md", "page": 4, "answer": "30 days from renewal"}]

def recall_at_k(k=8):
    hits = 0
    for row in GOLDEN:
        got = [c["doc_id"] for c in shortlist(row["q"], hybrid(row["q"], "acme"))]
        hits += row["doc"] in got[:k]
    return hits / len(GOLDEN)

def faithfulness(answer, sources, judge):
    prompt = f"SOURCES:\\n{sources}\\n\\nANSWER:\\n{answer}\\n\\nIs every claim supported? yes/no"
    return judge(prompt).strip().lower().startswith("yes")''',
   'lang': 'py'},
  {'name': 'Running it: freshness, cost and tenancy',
   'body': 'Three operational facts decide whether the system survives its first month. Freshness: a document that changed must stop being quoted, so every chunk carries a doc version and the query filters out superseded versions; a re-index job that takes six hours is a six-hour window of wrong answers, which is why incremental upserts keyed by chunk id matter more than a nightly full rebuild. Cost: embedding is a one-off per document version, but generation is per question, so cache the retrieval for repeated questions and cap the context you send. Tenancy: the tenant filter must be part of the index query, not applied to the results afterwards. A post-filter over an approximate search both loses recall (you asked for 40 and kept 6) and, in the worst case, shows one customer another customer\'s text in the prompt.',
   'code': '''# every chunk carries the facts the filter needs; nothing is filtered after the search
doc = {"doc_id": "billing/annual.md", "version": 7, "updated": "2026-12-01",
       "tenant": "acme", "acl": ["support", "finance"], "live": True}

def upsert_version(doc_id, chunks, version):
    index.update(filter={"doc_id": doc_id}, set={"live": False})   # retire the old
    index.upsert([dict(c, version=version, live=True) for c in chunks])

def query(q, tenant, roles):
    return index.search(embed(q), k=40,
        filter={"tenant": tenant, "live": True, "acl": {"$in": roles}})''',
   'lang': 'py'},
 ],
}

PAGE['worked'] = [
 {'title': 'Ingest 40,000 PDFs so every answer can cite a page',
  'problem': 'A legal team has 40,000 PDFs, an average of 60 pages each, and a partner who will not accept an answer without a page number. Naive character chunking produces chunks that straddle pages, so the citation is a guess, and a full re-index takes eleven hours.',
  'steps': [
   {'text': 'Parse with page boundaries kept. Every chunk records the page it started on and the page it ended on, and a chunk that spans a page break is split at the break rather than carried across it.',
    'code': '''for page_no, page in enumerate(pdf.pages(), start=1):
    text = page.extract_text() or ""
    for block in split_blocks(text, target=700):     # headings, paragraphs, sentences
        yield {"text": block, "page_start": page_no, "page_end": page_no}''',
    'lang': 'py'},
   {'text': 'Attach the document identity to the chunk text, not just to the payload. When a chunk is retrieved in isolation the model still needs to know which contract and which clause it is reading.',
    'code': '''prefix = f"{doc.title} / section {block.heading}"
chunk = {"id": f"{doc.sha}:{page_no}:{i}", "text": prefix + "\\n" + block.text,
         "doc_id": doc.id, "page": page_no, "version": doc.version}''',
    'lang': 'py'},
   {'text': 'Key chunks by content hash so a re-index of an unchanged document writes nothing. On the first run 40,000 documents embed; on the nightly run only the 300 that changed do.',
    'code': '''key = hashlib.sha1((doc.version + chunk["text"]).encode()).hexdigest()
if not index.exists(key):
    index.upsert(dict(chunk, id=key, vector=embed(chunk["text"])))''',
    'lang': 'py'},
   {'text': 'Retire the previous version of a document in the same job that inserts the new one, so no query can see both. Without this step a policy that changed in March is still quotable in June.',
    'code': '''with index.batch() as b:
    b.update(filter={"doc_id": doc.id, "version": {"$lt": doc.version}}, set={"live": False})
    b.upsert(new_chunks)''',
    'lang': 'py'},
   {'text': 'Verify with twenty questions whose answer page you wrote down by hand, then check the page number in the citation matches. This is the test that catches a parser that silently drops tables.',
    'code': '''for row in GOLDEN[:20]:
    got = answer(row["q"])
    assert got["sources"][0]["page"] == row["page"], (row["q"], got["sources"][0])''',
    'lang': 'py'}],
  'final': 'A 40,000 document corpus where a nightly job re-embeds only what changed, every chunk knows its document and page, retired versions cannot be retrieved, and 20 hand-checked questions confirm the citations point at the right page. Full rebuild time drops from eleven hours to under four minutes of incremental work.'},
 {'title': 'Make the answer say I do not know when the docs do not cover it',
  'problem': 'A pricing bot answers "what discount do you give to registered charities?" with a confident paragraph about partner discounts. Nothing in the corpus mentions charities. The support team loses trust in every other answer.',
  'steps': [
   {'text': 'Log the reranker score of the best passage for every question, for a week, before changing anything. You cannot pick a threshold without seeing the distribution of scores for questions that are in scope and questions that are not.',
    'code': '''log.info("answer", extra={"q": q, "best_rerank": best, "kept": len(kept),
                            "refused": refused, "tenant": tenant})''',
    'lang': 'py'},
   {'text': 'Split the log by hand into 200 questions the corpus answers and 100 it does not, then read the two score distributions. In practice the in-scope questions cluster above 0.2 and the out-of-scope ones below 0.05, with a thin overlap.',
    'code': '''import numpy as np
inside = np.array([r["best_rerank"] for r in rows if r["in_scope"]])
outside = np.array([r["best_rerank"] for r in rows if not r["in_scope"]])
print(np.percentile(inside, [5, 50]), np.percentile(outside, [50, 95]))''',
    'lang': 'py'},
   {'text': 'Set the floor from that data, not from a blog post, and make it a config value you can move per tenant. A legal tenant would rather refuse than guess; a marketing tenant would rather see a near miss.',
    'code': '''REFUSE_BELOW = float(os.environ.get("RAG_REFUSE_BELOW", "0.12"))
if best < REFUSE_BELOW:
    return {"answer": None, "refused": True, "reason": "no source above floor"}''',
    'lang': 'py'},
   {'text': 'Add a second check after generation: if the model produced an answer whose sentences cite nothing, treat it as a refusal even when the reranker was confident. Two independent gates catch different mistakes.',
    'code': '''res = check(answer, len(sources))
if res["refused"]:
    metrics.incr("rag.refused", tags={"gate": "citation"})
    return {"answer": "I could not find this in the documentation.", "sources": sources[:3]}''',
    'lang': 'py'},
   {'text': 'Route refusals to a human queue with the question attached. A refusal is a content gap you can fix, and the queue is how the corpus improves instead of the bot just saying no more often.',
    'code': '''if res["refused"]:
    queue.push({"question": q, "tenant": tenant, "top_sources": [s["doc_id"] for s in kept]})''',
    'lang': 'py'}],
  'final': 'The bot answers what the corpus covers, refuses what it does not, and every refusal becomes a ticket that names the nearest documents. False confidence on out-of-scope questions drops to near zero, and the content team gets a ranked list of what to write next.'},
 {'title': 'Cut p95 from 9 seconds to 2.4 without losing recall',
  'problem': 'A RAG endpoint takes 9 seconds at p95. Product wants 3 seconds. The instinct is to retrieve fewer chunks and use a smaller model, which would cost recall on exactly the questions that matter.',
  'steps': [
   {'text': 'Instrument the stages before touching them. In this case retrieval was 180 ms, reranking 2.1 s, and generation 6.4 s, so the model and the reranker were the problem and retrieval had room to grow.',
    'code': '''with tracer.span("retrieve"): cands = hybrid(q, tenant, k=40)
with tracer.span("rerank"):   kept = shortlist(q, cands, keep=8)
with tracer.span("generate"): out = generate(prompt, q)''',
    'lang': 'py'},
   {'text': 'Batch the reranker instead of scoring pairs one at a time, and truncate each passage to the tokens the model actually reads. That single change took reranking from 2.1 s to 340 ms with no change in the top 8.',
    'code': '''pairs = [(q, c["text"][:1200]) for c in cands]        # 40 pairs, one forward pass
scores = reranker.predict(pairs, batch_size=16)''',
    'lang': 'py'},
   {'text': 'Stream the answer so the first token arrives while the rest generates. Perceived latency drops even though total time does not, and the product metric that matters is time to first useful token.',
    'code': '''for tok in generate_stream(prompt, q):
    yield tok''',
    'lang': 'py'},
   {'text': 'Cache retrieval, not answers, keyed by the normalised question plus the index version. Repeat questions are a large share of support traffic, and a cached retrieval still produces a fresh, cited answer.',
    'code': '''key = hashlib.sha1((norm(q) + tenant + index.version).encode()).hexdigest()
kept = cache.get(key) or shortlist(q, hybrid(q, tenant))
cache.set(key, kept, ttl=3600)''',
    'lang': 'py'},
   {'text': 'Re-run the golden set after each change and compare recall at 8 and the faithfulness rate. Optimising latency without this step is how a fast system gets quietly worse.',
    'code': '''before = {"recall@8": 0.86, "faithful": 0.94, "p95_ms": 9000}
after  = {"recall@8": recall_at_k(8), "faithful": nightly_faithfulness(), "p95_ms": 2400}''',
    'lang': 'py'}],
  'final': 'A 2.4 second p95 with recall at 8 unchanged at 0.86, achieved by batching the reranker, streaming generation and caching retrieval. The model was never swapped, which is the point: most RAG latency work is plumbing, not model choice.'},
 {'title': 'Find the tenant leak that only appeared under load',
  'problem': 'A multi-tenant RAG service occasionally answers with a passage from another customer. It happens roughly once in 3,000 requests, only during peak, and never in staging.',
  'steps': [
   {'text': 'Read the query path and find the filter position. The code retrieved 40 neighbours with no filter, then dropped anything whose tenant did not match. That is the bug: the ANN search returns global neighbours, so a small tenant can lose all 40 to larger tenants.',
    'code': '''# wrong: filter after the search
cands = index.search(vec, k=40)
cands = [c for c in cands if c["tenant"] == tenant]

# right: filter inside the search, and ask for more than you need
cands = index.search(vec, k=40, filter={"tenant": tenant, "live": True})''',
    'lang': 'py'},
   {'text': 'Check the second path: a cache keyed only by question text. Two tenants asking the same question shared one entry, which is the leak that only shows up when both are active.',
    'code': '''# wrong: key has no tenant
cache_key = norm(q)
# right
cache_key = f"{tenant}:{index.version}:{norm(q)}"''',
    'lang': 'py'},
   {'text': 'Make the failure impossible to reintroduce: one function that builds the filter, and every retrieval call goes through it. Tests assert that a query without a tenant raises instead of searching everything.',
    'code': '''def search(q, tenant, roles, k=40):
    if not tenant:
        raise ValueError("tenant required")
    return index.search(embed(q), k=k, filter=base_filter(tenant, roles))''',
    'lang': 'py'},
   {'text': 'Add a runtime assertion on the results, not just on the request. Any returned chunk whose tenant differs from the caller is a bug you want to page on, not to filter silently.',
    'code': '''for c in kept:
    assert c["tenant"] == tenant, f"tenant leak: {c['id']}"''',
    'lang': 'py'},
   {'text': 'Write the test that would have caught it: two tenants, one huge and one tiny, the same question, run 500 times, assert the small tenant always gets its own passage back.',
    'code': '''def test_small_tenant_never_starves():
    for _ in range(500):
        got = search("refund window", "tiny-co", ["support"])
        assert got and all(c["tenant"] == "tiny-co" for c in got)''',
    'lang': 'py'}],
  'final': 'A single filter-building function, an assertion on every result set, a tenant-scoped cache key, and a load test with a deliberately tiny tenant. The class of bug is gone, not just the instance.'},
]

PAGE['mistakes'] = [
 {'title': 'Chunking by character count and hoping',
  'wrong': '''# 1000 characters, 0 overlap, no structure
chunks = [text[i:i+1000] for i in range(0, len(text), 1000)]''',
  'right': '''# split on structure, keep the heading path, overlap the tail
for block in blocks:
    if block.is_heading: heads = heads[:block.level-1] + [block.text]; continue
    emit(" > ".join(heads) + "\\n" + block.text, page=block.page)''',
  'why': 'A fixed window cuts mid-sentence and strips the heading that says what the passage is about, so a chunk about enterprise pricing looks identical to one about the free tier. You catch it by reading twenty random chunks from the index and asking whether each one makes sense alone. If you cannot tell what document section it came from, neither can the model.'},
 {'title': 'Trusting top-k as if it were relevance',
  'wrong': '''results = index.search(vec, k=5)
answer = generate(prompt(results), q)      # always answers''',
  'right': '''kept = [r for r in results if r["score"] >= FLOOR]
if not kept: return refuse()''',
  'why': 'Nearest neighbour search always returns k results, including when the corpus has nothing relevant. Without a floor the model is handed five weak passages and does its best with them, which reads as confident nonsense. You catch it by logging the best score per question and reviewing the bottom decile weekly; a healthy system has a visible tail of low scores, not a flat distribution.'},
 {'title': 'Filtering after the approximate search',
  'wrong': '''cands = index.search(vec, k=40)
cands = [c for c in cands if c["tenant"] == tenant]''',
  'right': '''cands = index.search(vec, k=40, filter={"tenant": tenant})''',
  'why': 'The index returns the 40 nearest vectors globally, so a small tenant can be represented by none of them. The symptom is a tenant whose questions always refuse, or worse, a passage from another tenant. You catch it by querying as the smallest tenant in production data and by asserting tenant equality on every returned chunk.'},
 {'title': 'Evaluating with vibes',
  'wrong': '''# "the answers look better now" shipped to production''',
  'right': '''GOLDEN = load("golden.jsonl")   # 120 questions, doc + page + answer
print("recall@8", recall_at_k(8), "faithful", faithfulness())''',
  'why': 'Every change to chunking, embedding model or prompt is invisible without a fixed set of questions. Teams that skip it ship a regression, hear about it from a customer, and cannot tell which change caused it. You catch it by making the golden set a pull-request requirement: retrieval metrics run in CI, generation metrics run nightly.'},
 {'title': 'Re-embedding everything on every document change',
  'wrong': '''for doc in all_docs:          # every night, 40,000 documents
    index.upsert(embed_all(doc))''',
  'right': '''for doc in changed_since(last_run):
    upsert_version(doc.id, chunks(doc), doc.version)''',
  'why': 'A full rebuild every night is a nightly outage of freshness and a bill you cannot justify, and it still leaves a window where old and new versions are both live. You catch it by putting the ingest duration and the embedding spend on a dashboard next to the count of documents that changed; when the two lines move together you are doing incremental work, and when they do not you are rebuilding.'},
]

PAGE['interview'] = [
 {'q': 'What is RAG, and what problem does it actually solve?',
  'a': 'Retrieval-augmented generation puts the relevant text in front of the model at question time instead of relying on what it memorised. It solves three problems at once: current facts the model never saw, private data it cannot have seen, and attribution, because you can return the passage the answer came from. It does not make the model smarter and it does not fix a corpus that is wrong. Say that last part out loud in an interview, because the follow-up is always about quality.'},
 {'q': 'How do you choose a chunk size?',
  'a': 'Start from structure, not from a number: split on headings, then paragraphs, then sentences, and only fall back to a character count for unstructured text. Pick a target around 500 to 800 tokens with 10 to 15 percent overlap, carry the heading path into the chunk, and then measure recall at 8 on a golden set. If recall is low, the chunks are too small or the boundaries are wrong; if precision is low and the model is distracted, they are too large. The number is an output of the measurement, not an input.'},
 {'q': 'Walk me through a query from user input to a cited answer.',
  'a': 'Normalise and rewrite the question if it contains pronouns or missing context. Embed it with the same model used for the corpus. Run hybrid retrieval with the tenant and ACL filter inside the search, taking 40 candidates. Rerank those with a cross encoder and keep the top 6 to 8 above a score floor. Render a prompt with numbered, verbatim sources that include title and date. Generate with instructions to cite each sentence and to refuse when the sources do not answer. Validate the citations in code, strip anything that points outside the prompt, log scores and sources, and return the answer with the sources attached.'},
 {'q': 'How do you stop the model from making things up?',
  'a': 'Four layers. Retrieval quality, because most hallucinations are the model covering for a passage that does not answer the question. A refusal path with a fixed shape, so "not in the sources" is a valid output the system can route. Citation requirements enforced by a post-check in code, not by trust. And a faithfulness metric on a golden set, run nightly, so a regression shows up as a number. Temperature is the least useful lever here; a well-grounded prompt at temperature 0 can still invent a number if the passage is weak.'},
 {'q': 'Why hybrid retrieval instead of pure vector search?',
  'a': 'Dense vectors handle paraphrase and synonyms, which keyword search misses. BM25 handles rare exact tokens like part numbers, error codes and surnames, which embeddings blur. Real questions contain both, so you run both retrievers and fuse the ranked lists with reciprocal rank fusion, which needs no score calibration. It is cheap: two queries instead of one, and the fusion is arithmetic over ranks.'},
 {'q': 'Users report that answers suddenly got worse after a deploy. How do you debug it?',
  'a': 'First, split the problem: is retrieval worse or is generation worse? Pull the logs for the affected questions and look at the reranker scores and the sources that were sent. If the right document is not in the sources, the deploy touched ingest, chunking, the embedding model or the filter, and I would diff the index version and re-run the golden set against the previous index. If the right document is present and the answer is still wrong, the prompt or the model changed. In both cases the golden set turns "it feels worse" into a recall number, which is the only way to know whether a rollback fixed it.'},
 {'q': 'A tenant says they get no results at all. Where do you look?',
  'a': 'The filter first. Either their documents were never ingested (check document counts per tenant in the index), or they were ingested without the tenant field, or the ACL filter is excluding the role they are calling with. Then check that the query is not being filtered by a version or a live flag that never got set. A useful diagnostic is a single query with no filter, run as that tenant, compared with the same query filtered: if unfiltered returns their text and filtered returns nothing, the payload is wrong, not the model.'},
 {'q': 'How do you keep the index fresh when documents change all day?',
  'a': 'Content-addressed chunk ids, incremental upserts, and a version field. On each change, insert the new chunks with a higher version and flip the old ones to not live in the same batch, so no query can see both. Run the ingest on a queue rather than a nightly cron so the lag is minutes. Monitor the age of the oldest changed-but-not-indexed document; that number is the real freshness metric, not the time the job took.'},
 {'q': 'Design RAG for a company with 50 million documents and 40 tenants.',
  'a': 'Partition the index by tenant, or use a payload filter that the search engine can apply inside the traversal, and size the shards per tenant rather than globally so one large tenant does not starve the others. Ingest through a queue with idempotent chunk ids and per-tenant rate limits on embedding spend. Serve queries with hybrid retrieval and a reranker sized to the latency budget, caching retrieval by tenant, index version and normalised question. Keep an eval harness that runs a per-tenant golden set, because a global average hides a broken tenant. Add a cost model per 1,000 questions, since embedding is one-off and generation is per question, and that ratio decides whether you optimise ingest or inference.'},
 {'q': 'When would you not use RAG?',
  'a': 'When the task is style or format rather than facts, where fine-tuning or a good prompt does better. When the corpus is small enough to fit in a cached context and changes rarely, where a long context with prompt caching is simpler and often cheaper. When the question needs arithmetic or joins over structured data, where SQL over a warehouse beats retrieving prose about numbers. And when no trustworthy corpus exists, because RAG over bad documents produces confident bad answers with citations, which is worse than a plain refusal.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "fundamentals", "fundamentals",
 "debugging", "debugging", "practical", "system design", "system design"]

PAGE['practice'] = [
 {'task': 'Take any public PDF corpus (an RFC series, a product manual) and build the ingest pipeline with page-level citations, then prove the citations are right with 20 hand-checked questions.',
  'good': 'A pipeline that keeps page numbers through parsing, chunks on headings with the heading path in the text, keys chunks by content hash so a re-run writes nothing, and a 20 row check table where the cited page matches the page you found the answer on. The interesting part of your answer is which documents broke the parser and what you did about it.'},
 {'task': 'Add hybrid retrieval to a dense-only system and measure the change on a golden set of 50 questions.',
  'good': 'Two retrievers with the same filter, reciprocal rank fusion at k=60, and before and after numbers for recall at 8 and MRR. A good answer names the questions that only the keyword retriever could answer, such as ones containing a part number, and reports the latency you added.'},
 {'task': 'Calibrate a refusal threshold for a RAG endpoint using logged reranker scores.',
  'good': 'A log of at least 200 in-scope and 100 out-of-scope questions, the two score distributions plotted or tabulated, a floor chosen at the overlap, and the resulting refusal rate and false-refusal rate. You should be able to say what a wrong refusal costs versus a wrong answer in this product.'},
 {'task': 'Take a RAG endpoint with a 6 second p95 and get it under 3 seconds without losing recall.',
  'good': 'Stage timings first, then the changes in order of return: batched reranking, truncated passages, streamed generation, cached retrieval keyed by tenant and index version. Recall at 8 before and after, p95 before and after, and a note on which change you would make first next time.'},
 {'task': 'Write the tenant isolation test that a multi-tenant RAG service is missing.',
  'good': 'Two tenants, one with 50,000 chunks and one with 20, the same question asked 500 times, an assertion that the small tenant always gets its own chunk back, plus a cache key that includes the tenant. If you can also show the version of the code where the filter ran after the search, and the failure it produced, you have the whole interview answer.'},
]

PAGE['next'] = [
 ['Anthropic: contextual retrieval', 'https://www.anthropic.com/news/contextual-retrieval'],
 ['Pinecone: chunking strategies for LLM applications', 'https://www.pinecone.io/learn/chunking-strategies/'],
 ['pgvector: the extension, the operators and the index types', 'https://github.com/pgvector/pgvector'],
 ['Elasticsearch: reciprocal rank fusion', 'https://www.elastic.co/guide/en/elasticsearch/reference/current/rrf.html'],
 ['Ragas: metrics for retrieval and generation', 'https://docs.ragas.io/'],
 ['Azure AI Search: hybrid search and semantic ranking', 'https://learn.microsoft.com/en-us/azure/search/hybrid-search-overview'],
 ['BEIR: a benchmark for retrieval beyond one dataset', 'https://arxiv.org/abs/2104.08663'],
 ['MTEB: the embedding model leaderboard', 'https://huggingface.co/spaces/mteb/leaderboard'],
]


VIDEOS = {
 'The pipeline, end to end': {
  'id': 'Mbe2Tw57QFE', 'title': 'Your RAG Is Broken: Production RAG Architecture Nobody Teaches',
  'channel': 'Manifold AI Learning', 'length': '28:25', 'views': '14K',
  'why': 'The only video here that treats ingest and query as two separate pipelines with separate failure modes, which is the frame the rest of this page uses. Watch the first twenty minutes for the architecture and skip the demo setup.'},
 'Chunking: what a good chunk is': {
  'id': 'Lk6D1huUK0s', 'title': 'Why Your RAG Gives Wrong Answers (And 4 Chunking Strategies to Fix It)',
  'channel': 'Venelin Valkov', 'length': '17:54', 'views': '6.3K',
  'why': 'Four splitters built in code with the retrieved chunks printed side by side, so the trade-off is visible rather than asserted. It uses LangChain, but the split decisions transfer to any stack.'},
 'Embeddings and the vector index': {
  'id': 'cZyTZ-EMskI', 'title': 'Vector Database Search: HNSW Algorithm Explained',
  'channel': 'Redis', 'length': '13:04', 'views': '18K',
  'why': 'Walks the layered graph with the search breadth changing, which is the intuition you need before you tune ef_search. Short enough to watch twice.'},
 'Hybrid retrieval: keywords plus vectors': {
  'id': 'XvKiTfd6Xvo', 'title': 'The Complete Guide to Hybrid Search in RAG (BM25 + Embeddings + Reranker)',
  'channel': 'Dave Ebbelaar', 'length': '59:17', 'views': '56K',
  'why': 'Builds keyword, dense and fused retrieval in one project and shows the queries each one wins. Long, so use the chapters: the fusion section is the part this page depends on.'},
 'Reranking the shortlist': {
  'id': 'tA85v3aGBIU', 'title': 'RAG Reranking Explained: Bi-Encoder vs Cross-Encoder (with benchmarking code)',
  'channel': 'Abid Saudagar', 'length': '12:01', 'views': '5.5K',
  'why': 'Measures the accuracy and latency of both encoder types on the same data, which is the argument you need when someone asks why not just embed everything better.'},
 'Grounding, citations and saying I do not know': {
  'id': 'BLR02z8mtIo', 'title': 'Build a RAG Chatbot That Does Not Hallucinate',
  'channel': 'MLTut', 'length': '9:07', 'views': '233',
  'why': 'A short build that puts the refusal branch in code instead of in the prompt, which is the point most tutorials skip. Low view count, but it shows the branch and the citation check together.'},
 'Evaluating retrieval and answers': {
  'id': '7_LTU0LA374', 'title': 'RAG Evaluation: Precision, Recall, Faithfulness, RAGAS Explained Clearly',
  'channel': 'Logical Lenses', 'length': '12:19', 'views': '57K',
  'why': 'Separates retrieval metrics from generation metrics in the first three minutes, which is the distinction teams get wrong. The Ragas wiring at the end is a bonus.'},
 'Running it: freshness, cost and tenancy': {
  'id': 'NQZqET-jjws', 'title': 'RAG at 10 Million Documents: System Design',
  'channel': 'Code with Lucian', 'length': '14:37', 'views': '39K',
  'why': 'Scales the pipeline up to a corpus where a full rebuild is not an option, which is exactly where freshness and per-tenant isolation stop being theoretical.'},
}

DIAGRAMS = {"concept": {
 'The pipeline, end to end': {
  'svg': chain([
   {"t": "Source documents", "s": "40,000 files, 300 change a day", "f": "fails here: a parser silently drops tables, so the numbers are never in the index"},
   {"t": "Chunker", "s": "splits on headings, keeps the heading path", "f": "fails here: fixed windows cut a clause in half and the chunk has no subject"},
   {"t": "Embedder", "s": "one vector per chunk, model version recorded", "f": "fails here: the model is swapped and old vectors are compared with new ones"},
   {"t": "Index", "s": "HNSW plus BM25, payload carries tenant, version, live", "f": "fails here: the tenant filter is applied after the search, so recall collapses"},
   {"t": "Retriever and reranker", "s": "40 candidates fused, then rescored, 6 kept above a floor", "f": "fails here: no score floor, so five weak passages still produce an answer"},
   {"t": "Generator", "s": "answers from numbered sources, cites, refuses", "f": "fails here: the citation check is missing and an invented number ships"},
  ]),
  'caption': "One question through the system: every hop is a place where the answer can quietly stop being true.",
  'steps': steps(
   ("Source documents", "own the truth of the corpus: which files are current, which are superseded, who may read them", "raw bytes plus a document id, version and ACL", "the parser drops tables and scanned pages without an error, so a question about a figure in a table can never be answered and nobody notices until a customer asks"),
   ("Chunker", "turn a document into passages that make sense alone, and record where each came from", "chunk text with its heading path, page number and ordinal", "fixed-size windows with no overlap split a sentence and strip the heading, so a chunk about enterprise pricing is indistinguishable from one about the free tier"),
   ("Embedder", "map text to a vector with one model version, recorded on every chunk", "a vector plus the model name and dimension", "the model is upgraded for new documents only, and the two vector spaces are compared as if they were one, so retrieval degrades for everything written after the change"),
   ("Index", "answer nearest-neighbour and keyword queries with the payload filters applied during the search", "ranked ids, one list from vectors and one from BM25", "the tenant or ACL filter runs after the ANN search, so a small tenant can lose every slot to a larger one and occasionally sees another tenant's text"),
   ("Retriever and reranker", "fuse the two lists, rescore the shortlist with a cross encoder, and drop anything under the floor", "6 to 8 passages with rerank scores", "there is no floor and no rerank, so the top 5 by cosine similarity are always passed on, including when the corpus does not cover the question"),
   ("Generator", "answer only from the supplied passages, cite each sentence, refuse when they do not answer", "an answer with citation markers, or a refusal", "citations are requested in the prompt but never validated, so an uncited sentence or an invented figure reaches the user looking exactly like a sourced one"),
  ),
 },
 'Hybrid retrieval: keywords plus vectors': {
  'svg': chain([
   {"t": "Question", "s": "what changed in invoice INV-8842?", "f": "fails here: pronouns and acronyms are not rewritten, so the query means nothing on its own"},
   {"t": "Dense retriever", "s": "finds passages about invoices and changes", "f": "fails here: the exact token INV-8842 is blurred into the general idea of an invoice"},
   {"t": "BM25 retriever", "s": "matches the exact identifier", "f": "fails here: a synonym the user chose never appears in the document"},
   {"t": "Rank fusion", "s": "1/(60+rank) summed across both lists", "f": "fails here: one list is truncated to 10, so its tail can never contribute"},
   {"t": "Cross-encoder rerank", "s": "reads question and passage together, rescores the top 40", "f": "fails here: passages are truncated to 512 tokens and the answer sits in the last paragraph"},
   {"t": "Shortlist", "s": "6 passages above the floor, verbatim, with dates", "f": "fails here: the floor is set from a blog post, so in-scope questions get refused"},
  ]),
  'caption': "Two retrievers, one fused list, one reranker: the funnel that decides what the model is allowed to see.",
  'steps': steps(
   ("Question", "carry the user's actual words into both retrievers, with a rewrite only when the question is incomplete", "a normalised query string plus the original", "the rewrite invents context the user did not give, and both retrievers search for the wrong thing consistently"),
   ("Dense retriever", "catch paraphrase and synonyms by meaning", "40 ids ranked by cosine distance", "it returns confident neighbours for an identifier it cannot see, so the passage about the wrong invoice ranks first"),
   ("BM25 retriever", "catch rare exact tokens: ids, codes, names, part numbers", "40 ids ranked by term score", "it returns nothing for a question phrased in words the document never uses, and the empty list is silently accepted"),
   ("Rank fusion", "merge two incomparable rankings without calibrating scores", "one fused list of ids with combined scores", "each list is capped at 10, so a document at rank 12 in both lists is dropped even though it is the right answer"),
   ("Cross-encoder rerank", "read the question and each passage together and score true relevance", "the top 6 to 8 with a score each", "passages are cut to the model's token limit and the sentence that answers the question is in the part that was cut"),
   ("Shortlist", "hand the generator a small, verbatim, dated set of passages", "numbered sources in the prompt", "the score floor is copied from someone else's model, so a fifth of in-scope questions come back as refusals"),
  ),
 },
}, "company": {
 'A support answer bot over 14,000 help articles': {
  'svg': chain([
   {"t": "Help centre CMS", "s": "40 edits a day, articles get superseded", "f": "fails here: the old article stays live and both versions are retrieved"},
   {"t": "Ingest worker", "s": "re-chunks only the changed article, versions every chunk", "f": "fails here: a failed webhook means the article is never re-indexed"},
   {"t": "Hybrid index", "s": "vectors plus BM25, payload has product, plan, version", "f": "fails here: product filtering is not in the payload, so a Pro answer is served to a Free user"},
   {"t": "Answer service", "s": "reranks, refuses below the floor, cites article ids", "f": "fails here: refusals are counted as errors and the floor is lowered to hide them"},
   {"t": "Agent handoff", "s": "refusals and low-confidence answers open a ticket", "f": "fails here: the ticket has no question attached, so the content team cannot fix the gap"},
  ]),
  'caption': "How a support bot stays honest: the CMS, the ingest worker and the refusal queue are one loop.",
  'steps': steps(
   ("Help centre CMS", "own what is true about the product, including which article replaces which", "an edit event with the article id and version", "an article is superseded but never marked, so both the old and new version are indexed and the model quotes whichever ranks higher"),
   ("Ingest worker", "re-chunk and re-embed only the changed article, retiring the old version in the same batch", "chunks with version, product and plan in the payload", "the webhook is missed during a deploy, so the article that changed on Friday still answers with Thursday's text"),
   ("Hybrid index", "return candidates filtered by product, plan and live version", "40 candidate ids, fused from dense and keyword", "plan is not in the payload, so an enterprise-only limitation is quoted to a free-tier customer"),
   ("Answer service", "rerank, apply the score floor, require citations, refuse in a fixed shape", "an answer with article ids, or a refusal", "refusals are treated as failures and the floor is lowered until the bot answers everything, including things the corpus never covered"),
   ("Agent handoff", "turn refusals and low-confidence answers into tickets for the content team", "a ticket with the question and the nearest articles", "the ticket carries only the transcript id, so the content team cannot see what was missing and writes nothing"),
  ),
 },
 'A bank policy assistant with per-role access': {
  'svg': chain([
   {"t": "Policy repository", "s": "3,400 documents, 11 access tiers, quarterly review", "f": "fails here: a document has no tier and defaults to readable by everyone"},
   {"t": "Chunker and classifier", "s": "splits by clause, inherits the document tier", "f": "fails here: the tier is set on the document but not copied to the chunk payload"},
   {"t": "Index with ACL payload", "s": "filter on tenant, tier and role inside the search", "f": "fails here: the filter is optional in the client library and one caller omits it"},
   {"t": "Answer service", "s": "cites clause numbers, refuses outside the caller's tier", "f": "fails here: the model summarises a restricted clause because it was in the prompt"},
   {"t": "Audit log", "s": "question, caller, tiers, documents cited", "f": "fails here: the log stores the answer but not the source ids, so a review cannot prove what was shown"},
  ]),
  'caption': "Access control travels with the text: a chunk that loses its tier is a leak waiting for a query.",
  'steps': steps(
   ("Policy repository", "own the document, its access tier and its review date", "a document with tier and owner", "a new document is published without a tier and inherits the default, which is the most permissive one"),
   ("Chunker and classifier", "split by clause so a citation can name a clause, and copy the tier onto every chunk", "clauses with clause number, tier and document id", "the tier is enforced at the document level only, so the retrieval filter has nothing to match on and falls back to no filter"),
   ("Index with ACL payload", "apply tier and role filtering inside the vector search and the keyword search", "candidates the caller is allowed to see", "the filter is an optional argument, so a new endpoint is written without it and returns restricted clauses"),
   ("Answer service", "answer from allowed clauses only, cite clause numbers, refuse when the answer needs a tier the caller lacks", "an answer with clause citations, or a refusal naming the missing access", "the refusal is silent, so the user assumes the policy does not exist and asks a colleague for the text"),
   ("Audit log", "record who asked, which tiers were used and exactly which documents were cited", "an immutable record per answer", "only the answer text is stored, so a compliance review cannot reconstruct what was shown or prove that nothing restricted was included"),
  ),
 },
}}

COMPANY = [
 {'title': 'A support answer bot over 14,000 help articles',
  'context': 'A B2B SaaS company runs a help centre with 14,000 articles across four products and three plans. Support handles 9,000 questions a week and about 40 percent of them are answered by a single article that the customer could have found themselves. The bot is built by two engineers in a quarter, serves the in-app help widget, and must never contradict the help centre, because the help centre is what the support team is measured on.',
  'flow': [
   {'step': 'A CMS webhook fires on publish, update and archive. The payload carries the article id, version and the products and plans the article applies to. The webhook is the only source of change, so a missed delivery means a stale article.',
    'code': '''# POST /hooks/cms
{"event": "article.updated", "id": "kb_8842", "version": 12,
 "products": ["billing"], "plans": ["pro", "enterprise"], "archived": false}''',
    'lang': 'json'},
   {'step': 'The ingest worker fetches the article, splits it on headings, and writes chunks whose payload carries everything the query will filter on. The old version is retired in the same batch, so no query can see both.',
    'code': '''def on_update(evt):
    art = cms.get(evt["id"])
    chunks = split(art, target=700, overlap=80)
    with index.batch() as b:
        b.update(filter={"doc_id": art.id, "version": {"$lt": art.version}}, set={"live": False})
        b.upsert([dict(c, doc_id=art.id, version=art.version, live=not art.archived,
                       product=art.products, plan=art.plans,
                       id=f"{art.id}:{art.version}:{c['ordinal']}",
                       vector=embed(c["text"])) for c in chunks])''',
    'lang': 'py'},
   {'step': 'The answer service filters by the caller\'s product and plan inside the search, fuses dense and keyword results, and reranks. The floor is calibrated per product, because the finance articles are terse and score lower than the onboarding ones.',
    'code': '''flt = {"live": True, "product": {"$in": [ctx.product]}, "plan": {"$in": [ctx.plan]}}
cands = fuse(index.search(embed(q), k=40, filter=flt), bm25.search(q, k=40, filter=flt))
kept = rerank(q, cands, keep=6, floor=FLOOR[ctx.product])''',
    'lang': 'py'},
   {'step': 'Every answer returns the article titles and ids it used, and the widget renders them as links. A refusal returns the three closest articles instead of an apology, which turns a dead end into a possible answer.',
    'code': '''{"answer": "...", "sources": [{"id": "kb_8842", "title": "Change your billing plan"}],
 "refused": false}
{"answer": null, "nearest": ["kb_8842", "kb_9011"], "refused": true}''',
    'lang': 'json'},
   {'step': 'Refusals and low-confidence answers open a ticket with the question and the nearest articles. The content team works that queue weekly, which is how the corpus improves rather than the bot getting quieter.',
    'code': '''if res["refused"] or best < FLOOR[ctx.product] * 1.5:
    zendesk.create(subject="KB gap: " + q[:80], tags=["kb-gap", ctx.product],
                   comment=f"nearest: {[s['id'] for s in cands[:3]]}")''',
    'lang': 'py'}],
  'failures': [
   {'what': 'Customers on the free plan were told about an enterprise-only data retention option for three weeks',
    'why': 'Plan was stored on the article but not copied into the chunk payload, so the retrieval filter had nothing to match and the endpoint filtered on product only. The article itself was correct.',
    'fix': 'Copy every filterable attribute onto the chunk at ingest, assert in a test that a free-plan query never returns a chunk tagged enterprise, and add the plan to the answer log so a review can see which plan a cited article was scoped to.'},
   {'what': 'The bot answered a question about a feature that had been removed six months earlier',
    'why': 'The article was archived in the CMS, but the archive event arrived during a deploy and was dropped. The index kept the old version live, and it outranked the newer article because it was longer and matched more terms.',
    'fix': 'Make the ingest idempotent and replayable: a nightly job re-reads the CMS modified-since watermark and re-indexes anything the webhook missed. Alert on the age of the oldest changed-but-not-indexed article rather than on job success.'},
   {'what': 'Answer quality dropped after a reranker upgrade, and nobody could say when',
    'why': 'The reranker was swapped without re-running the golden set, and the new model scored terse finance articles below the floor, so those questions started refusing. Refusals were logged as errors but not charted by product.',
    'fix': 'Run retrieval and refusal metrics per product on every model or prompt change, gate the deploy on them, and chart refusal rate by product so a change that only breaks one corpus is visible.'}],
  'question': 'The bot now refuses 11 percent of questions. How would you decide whether that number is too high, and what would you change first?'},
 {'title': 'A bank policy assistant with per-role access',
  'context': 'A bank runs an internal assistant over 3,400 policy documents: credit, compliance, HR and operations. Eleven access tiers decide who may read what, and a compliance review can ask, months later, exactly which document an employee was shown. About 4,000 employees use it, peak is 60 questions a minute at month end, and the corpus is reviewed quarterly.',
  'flow': [
   {'step': 'Each document is registered with an owner, a tier and a review date. Publishing without a tier is a validation error, because the default must not be the permissive one.',
    'code': '''INSERT INTO policy_doc (id, title, tier, owner, reviewed_at)
VALUES ($1, $2, $3, $4, now())
-- tier is NOT NULL and has no default: an untiered document cannot be published''',
    'lang': 'sql'},
   {'step': 'Chunks inherit the document tier and the clause number, so a citation can name clause 4.2 and the filter has something to match on.',
    'code': '''for clause in split_by_clause(doc):
    index.upsert({"id": f"{doc.id}#{clause.no}", "text": clause.text,
                  "tier": doc.tier, "clause": clause.no, "doc_id": doc.id,
                  "reviewed_at": doc.reviewed_at, "vector": embed(clause.text)})''',
    'lang': 'py'},
   {'step': 'The query applies the caller\'s tier set inside the search. A single helper builds the filter, and a query without a tier raises instead of searching everything.',
    'code': '''def search(q, employee, k=40):
    if not employee.tiers:
        raise PermissionError("no tiers on caller")
    flt = {"tier": {"$in": employee.tiers}, "live": True}
    return index.search(embed(q), k=k, filter=flt)''',
    'lang': 'py'},
   {'step': 'The answer cites clause numbers and document titles, and a refusal says which tier would answer the question, so the employee knows to ask their manager rather than assume the policy does not exist.',
    'code': '''{"answer": "Credit limits above 5M need two approvers [1].",
 "sources": [{"doc": "credit-policy", "clause": "4.2", "title": "Credit approval"}],
 "refused": false}
{"answer": null, "refused": true, "needs_tier": "credit-l2"}''',
    'lang': 'json'},
   {'step': 'Every answer writes an audit row: caller, question hash, tiers used, documents cited. The row is append-only and retained for seven years, which is what the review actually asks for.',
    'code': '''INSERT INTO answer_audit (at, employee_id, q_hash, tiers, cited_docs, model)
VALUES (now(), $1, $2, $3, $4, $5);''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'An HR employee received a paragraph from a restricted credit committee minute',
    'why': 'A new endpoint was written against the vector client and omitted the tier filter, because the filter was an optional keyword argument with a default of none. The document itself was correctly tiered.',
    'fix': 'Make the filter a required argument with no default, wrap the client in a single search function, and add a runtime assertion that every returned chunk\'s tier is in the caller\'s tier set. The failing endpoint is now impossible to write without a tier.'},
   {'what': 'A compliance review could not prove which documents had been shown for 40 answers',
    'why': 'The audit table stored the answer text and the model name but not the source ids, so the review could see what was said and not what it was based on. The retrieval logs had rolled off after 14 days.',
    'fix': 'Write the cited document ids and clause numbers into the audit row at answer time, keep that table append-only with a seven year retention, and treat the retrieval log as debugging data rather than evidence.'},
   {'what': 'Month-end questions about credit limits started refusing, with no change to the model or the corpus',
    'why': 'A quarterly review republished 300 documents with a new review date and a new version. The re-index job retired old chunks before inserting new ones, so for about four minutes the whole credit tier had no live chunks, and the refusal rate spiked.',
    'fix': 'Insert the new version and retire the old one in a single batch so the transition is atomic from the query\'s point of view, and run the re-index during a change window with a canary query that asserts a known question still answers.'}],
  'question': 'A document is reclassified from internal to restricted. What has to happen to the index, the caches and the audit trail, and in what order?'},
]

PROJECTS = [
 {'title': 'Citation-first Q&A over a public corpus',
  'brief': 'Pick a public document set you actually care about (RFCs, a city\'s planning rules, a product manual). Build ingest, retrieval and an answer endpoint where every sentence carries a citation and a refusal is a first-class answer. Ship it with a page that shows the sources next to the answer.',
  'time': 'One weekend',
  'stack': 'Python, pgvector or SQLite with numpy, one embedding API, one chat model',
  'steps': [
   {'text': 'Write the parser first and print ten chunks by hand. If you cannot tell which document and section a chunk came from, fix that before writing any retrieval code.',
    'code': '''for c in split(parse("data/manual.pdf"))[:10]:
    print("---", c["doc_id"], c["page"])
    print(c["text"][:400])''',
    'lang': 'py'},
   {'text': 'Store text and vectors in one table with the metadata the query will filter on. pgvector keeps this to one dependency.',
    'code': '''CREATE TABLE chunk (id text PRIMARY KEY, doc_id text, page int,
  body text, embedding vector(1024));
CREATE INDEX ON chunk USING hnsw (embedding vector_cosine_ops);''',
    'lang': 'sql'},
   {'text': 'Retrieve 30, rerank to 6, and render numbered sources. Keep the retrieved text verbatim in the prompt; paraphrasing it before the model sees it is how citations stop matching the source.',
    'code': '''cands = retrieve(q, k=30)
kept = rerank(q, cands)[:6]
prompt = "\\n\\n".join(f"[{i+1}] {s['doc_id']} p{s['page']}\\n{s['body']}" for i, s in enumerate(kept))''',
    'lang': 'py'},
   {'text': 'Validate citations after generation and refuse when the model answers without them. Log the best rerank score for every question so you can calibrate a floor later.',
    'code': '''res = check(answer, len(kept))
log.info("qa", extra={"q": q, "best": kept[0]["rerank"], "refused": res["refused"]})''',
    'lang': 'py'},
   {'text': 'Hand-check 20 questions and write the answers into a golden file. This is the smallest useful eval, and it takes an hour.',
    'code': '''[{"q": "what is the appeal deadline?", "doc": "planning/appeals.pdf", "page": 12}]''',
    'lang': 'json'}],
  'done': ['A single command ingests the corpus and prints how many chunks and documents it wrote',
           'The endpoint returns an answer with at least one citation, or a refusal with the nearest documents',
           'A 20 row golden file exists and a script prints recall at 6 against it',
           'The page shows each answer with its sources and the rerank score',
           'You can explain every decision in the pipeline and what you would measure to change it'],
  'learn': 'You will have built the two-pipeline structure that every larger system reuses, and you will have felt the moment where a chunking choice shows up as a wrong answer. That experience is what interview answers about chunking are made of.'},
 {'title': 'Hybrid retrieval with a reranker, measured',
  'brief': 'Take the corpus from the first project and add BM25, reciprocal rank fusion and a cross-encoder reranker. Then measure the four combinations (dense, keyword, fused, fused plus reranked) on 50 questions and write down which questions each stage fixes.',
  'time': 'Two evenings',
  'stack': 'Python, rank_bm25 or Postgres full text search, sentence-transformers cross encoder',
  'steps': [
   {'text': 'Build the keyword index over the same chunks with the same ids, so fusion is a merge of two rankings and not a join between two datasets.',
    'code': '''from rank_bm25 import BM25Okapi
bm25 = BM25Okapi([tok(c["body"]) for c in chunks])
kw = sorted(range(len(chunks)), key=lambda i: -bm25.get_scores(tok(q))[i])[:40]''',
    'lang': 'py'},
   {'text': 'Fuse with reciprocal rank fusion at k=60. Do not try to normalise cosine distances against BM25 scores; the ranks are the only comparable thing.',
    'code': '''score = {}
for rank, i in enumerate(dense): score[i] = score.get(i, 0) + 1/(60+rank)
for rank, i in enumerate(kw):    score[i] = score.get(i, 0) + 1/(60+rank)
fused = sorted(score, key=score.get)[:40]''',
    'lang': 'py'},
   {'text': 'Rerank the fused 40 and keep the top 6. Record the score so you can see the gap between the first and sixth result, which is your confidence signal.',
    'code': '''pairs = [(q, chunks[i]["body"][:1200]) for i in fused]
scores = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2").predict(pairs, batch_size=16)
order = sorted(range(len(fused)), key=lambda j: -scores[j])''',
    'lang': 'py'},
   {'text': 'Write 50 questions with the id of the chunk that answers each, then run all four configurations against them and print recall at 6 and MRR.',
    'code': '''for name, fn in [("dense", dense_only), ("kw", kw_only), ("fused", fused_only), ("rerank", full)]:
    print(name, recall_at(6, fn), mrr(fn))''',
    'lang': 'py'},
   {'text': 'List the questions each stage fixed and each stage broke. That table is the deliverable, and it is what you will talk about in the interview.',
    'code': '''fixed = [r["q"] for r in rows if not dense_hit(r) and rerank_hit(r)]
broke = [r["q"] for r in rows if dense_hit(r) and not rerank_hit(r)]''',
    'lang': 'py'}],
  'done': ['Four configurations run against the same 50 questions from one script',
           'A table of recall at 6 and MRR per configuration',
           'A list of the questions keyword retrieval fixed and the ones it broke',
           'A reranker score floor you can justify from the score distribution',
           'A note on the latency each stage added'],
  'learn': 'You will stop believing that better embeddings solve retrieval. The measurement habit transfers to every search problem, and the fusion plus rerank pattern is the default shape of a production retriever.'},
 {'title': 'A multi-tenant RAG service with freshness and evals in CI',
  'brief': 'Build the version you would actually run: tenant isolation, incremental ingest from a change feed, versioned documents, retrieval caching, and a golden set per tenant that runs on every pull request. Expose one HTTP endpoint and a small admin view that shows ingest lag.',
  'time': 'A week of evenings',
  'stack': 'FastAPI, Postgres with pgvector, a queue (Redis or SQS), GitHub Actions',
  'steps': [
   {'text': 'Model the data so a chunk cannot exist without its tenant and version. A NOT NULL constraint is a cheaper guard than a code review.',
    'code': '''CREATE TABLE chunk (
  id text PRIMARY KEY, tenant text NOT NULL, doc_id text NOT NULL,
  version int NOT NULL, live boolean NOT NULL DEFAULT true,
  acl text[] NOT NULL, body text NOT NULL, embedding vector(1024) NOT NULL);
CREATE INDEX chunk_tenant_live ON chunk (tenant, live);''',
    'lang': 'sql'},
   {'text': 'Ingest from a change feed with content-addressed ids, so a replayed message writes nothing new and a missed message is recoverable by replay.',
    'code': '''def handle(msg):
    doc = source.fetch(msg["doc_id"])
    if doc.version <= store.latest_version(doc.id): return      # already applied
    upsert_version(doc.id, chunks(doc), doc.version)''',
    'lang': 'py'},
   {'text': 'One search function per tenant, with the filter built in one place, the cache key including tenant and index version, and an assertion on the way out.',
    'code': '''def search(q, tenant, roles):
    key = f"{tenant}:{index.version}:{sha(norm(q))}:{','.join(sorted(roles))}"
    hit = cache.get(key)
    if hit: return hit
    out = index.search(embed(q), k=40, filter={"tenant": tenant, "live": True, "acl": {"$in": roles}})
    assert all(c["tenant"] == tenant for c in out)
    cache.set(key, out, ttl=900)
    return out''',
    'lang': 'py'},
   {'text': 'Put the eval in CI: a golden file per tenant, a script that exits non-zero when recall at 6 drops below the recorded baseline, and the baseline stored next to the golden file.',
    'code': '''- run: python evals/run.py --tenant acme --min-recall 0.80 --min-faithful 0.90''',
    'lang': 'bash'},
   {'text': 'Expose ingest lag as a metric: the age of the oldest document whose version in the source is newer than the version in the index. Alert on that, not on job success.',
    'code': '''SELECT max(now() - source.updated_at) AS lag
FROM source JOIN store USING (doc_id)
WHERE source.version > store.latest_version;''',
    'lang': 'sql'}],
  'done': ['Two tenants with different golden sets, both passing in CI',
           'An ingest lag metric with an alert threshold you chose and can defend',
           'A cache that is provably tenant-scoped, with a test that proves it',
           'A test where a 20-chunk tenant and a 50,000-chunk tenant ask the same question and both get their own answer',
           'A README that states the cost per 1,000 questions, split into ingest and generation'],
  'learn': 'This is the project that makes you sound like someone who has run RAG rather than read about it: isolation, freshness, cost and evals are the four things a senior interviewer probes, and each one here has a number attached.'},
]
