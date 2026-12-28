"""Deep page: Agentic RAG Solutions."""
from diagrams import chain, steps

PAGE = {'title': 'Agentic RAG Solutions',
 'standfirst': 'Agentic retrieval adds a bounded decision loop around search: plan a query, retrieve '
               'evidence, decide whether to search again, and answer only when the evidence is good enough. '
               'It can help with multi-part questions, but every extra hop adds latency, cost, and failure '
               'modes. Build a measured baseline before adding the agent.',
 'what': {'plain': 'Retrieval-augmented generation (RAG) gives a language model relevant material at answer '
                   'time instead of relying only on what it learned during training. Agentic RAG adds a '
                   'model-driven control step: it may decide whether to search, split a question into '
                   'subqueries, choose a source, or ask another tool for evidence. The system then combines '
                   'retrieved passages and generates an answer grounded in that evidence. The word agentic '
                   'does not guarantee that a system reasons correctly or cites sources. It describes a '
                   'control pattern, not an accuracy level. A useful implementation keeps the query, '
                   'subqueries, retrieved source IDs, tool errors, budget, and stop reason visible. It '
                   'should be able to say that evidence is missing, ask the user to clarify, or return a '
                   'limited answer instead of continuing to search without a bound.',
          'picture': 'An employee asks which launch checklist items remain open for two related products and '
                     'who owns each. A simple RAG query may retrieve a page about one product and miss the '
                     'second. An agentic retrieval step can split the request into two bounded subqueries, '
                     'search the approved knowledge sources in parallel, merge duplicate evidence, and '
                     'return a table with a source beside each row. It still needs to detect when one '
                     'product has no current document, avoid fabricating an owner, and stop before a third '
                     'unneeded search.',
          'aside': 'Start with one retrieval call and a test set. Add a planning loop only when it fixes a '
                   'measured failure that matters more than its added latency and operating cost.'},
 'why': {'problem': 'A basic RAG system can work well for direct questions but struggle when a user asks for '
                    'a comparison, a multi-hop relationship, or a question that needs evidence from several '
                    'sources. Increasing top-k can bring in more material but may also add noise and make '
                    'the answer harder to ground. Agentic retrieval can choose a sequence of searches based '
                    'on the question and the evidence returned so far. It also creates a larger attack and '
                    'failure surface: the planner can misread the request, issue irrelevant searches, trust '
                    'hostile retrieved text, overrun its budget, or generate a confident answer from '
                    'incomplete context. The system must constrain which sources and tools it can use and '
                    'prove whether the extra search step helps the target task.\n'
                    '\n'
                    'Treat the retrieval plan as part of the product contract. A support engineer needs to '
                    'know whether the system searched one source, searched several in parallel, or stopped '
                    'because access was denied. A process owner needs to know which knowledge sources are '
                    'authoritative and when they are refreshed. A security reviewer needs to see which '
                    'identities can use each retrieval tool. A model developer needs a stable evaluation set '
                    'that shows whether a new prompt improves the hard cases or only changes style. Keep '
                    'those needs visible in the run trace and release checklist. If the team cannot explain '
                    'why a result was selected, adding another model call will make the system harder to '
                    'operate, not more capable. Start with a clear baseline, one bounded graph, and a named '
                    'owner for every source and tool. Expand only when measured results support the next '
                    'step.',
         'before': 'Traditional search returns documents and leaves synthesis to the user. Basic RAG '
                   'retrieves a fixed number of chunks and asks a model to answer from them. Agentic '
                   'retrieval makes some of the retrieval decisions dynamic, which can cover more complex '
                   'questions and avoid searching when a direct answer is possible. The change moves more '
                   'responsibility into application code: state transitions, retrieval budgets, retries, '
                   'evidence tracking, and stopping criteria need explicit design. Managed services and '
                   'agent frameworks expose different controls, so compare their behavior using the same '
                   'dataset rather than assuming that a product label guarantees a feature.',
         'aside': 'The most important output is often the evidence trail, not a fluent paragraph. If the '
                  'system cannot show which sources support which claims, a polished answer may be less '
                  'useful than a clear abstention.'},
 'concepts': [{'name': 'When agentic retrieval is justified',
               'body': 'Use an agentic retrieval loop when the question requires a decision about what to '
                       'search next, such as decomposing a comparison across several documents or following '
                       'a relationship from one source to another. Do not add it just because a demo looks '
                       'more advanced. Establish a fixed baseline: one query, a known retrieval method, '
                       'top-k evidence, a grounded answer, and an evaluation set from real user questions. '
                       'Label the cases where the baseline fails and ask whether the failure is query '
                       'understanding, missing index coverage, poor ranking, bad chunk boundaries, or answer '
                       'synthesis. An agent can help with some of those problems, but it cannot retrieve '
                       'documents that were never indexed and should not hide a broken corpus behind more '
                       'search calls. Add the smallest control step that addresses the observed failure. '
                       'Compare answer support, citation correctness, retrieval coverage, latency, cost, and '
                       'tool error rate. Keep the baseline as a fallback for direct questions. If the '
                       'planner does not improve a task-relevant metric enough to justify its added '
                       'complexity, use the simpler pipeline.\n'
                       '\n'
                       'The decision to add an agent should be made at the level of an error category, not '
                       'one anecdote. Build a small gold set with the user question, expected sources, '
                       'answerable status, and a rubric for acceptable claims. Group misses by root cause: '
                       'missing corpus, failed permissions, query mismatch, ranking, chunking, or synthesis. '
                       'An agentic plan is most defensible when the search decision itself changes based on '
                       'the question or on retrieved evidence. It is less useful when one deterministic '
                       'filter or a better index fixes the miss. Compare both systems on the same data and '
                       'use paired runs so random variation does not look like an architecture improvement. '
                       'Keep a decision log that records why a case uses the agentic path. If the feature is '
                       'enabled for only a subset, report outcomes by that subset rather than averaging '
                       'every question into a single accuracy number. A direct-answer path can be faster and '
                       'easier to audit for simple lookups.',
               'code': r'''TASKS = [
    {"q": "what is the refund window", "needs_hops": 1},
    {"q": "did the price change affect churn", "needs_hops": 2},
    {"q": "which plan covers a damaged item", "needs_hops": 2},
]

def run_fixed_retrieval(task, top_k=5):
    """One search, one answer: the pipeline you already have."""
    return {"answered": task["needs_hops"] <= 1, "hops": 1, "docs": top_k}

def run_bounded_retrieval(task, max_hops=2):
    """A loop that searches again when the evidence does not answer the question."""
    hops, answered = 0, False
    while hops < max_hops and not answered:
        hops += 1
        answered = hops >= task["needs_hops"]
    return {"answered": answered, "hops": hops, "docs": 5 * hops}

def compare(tasks, baseline, agentic):
    def rate(fn, key):
        return round(sum(1 for t in tasks if fn(t)[key]) / len(tasks), 2)
    return {"fixed_answer_rate": rate(baseline, "answered"),
            "agentic_answer_rate": rate(agentic, "answered"),
            "fixed_docs": sum(baseline(t)["docs"] for t in tasks),
            "agentic_docs": sum(agentic(t)["docs"] for t in tasks)}

print(compare(TASKS, run_fixed_retrieval, run_bounded_retrieval))
# {'fixed_answer_rate': 0.33, 'agentic_answer_rate': 1.0, 'fixed_docs': 15, 'agentic_docs': 25}''',
               'lang': "python"},
              {'name': 'Query planning and decomposition',
               'body': 'A planner can turn a broad request into smaller searches, route to different '
                       'sources, or identify a missing entity that needs clarification. A good plan is '
                       'structured and inspectable: original question, normalized entities, subquery text, '
                       'selected source, expected evidence, and a maximum number of steps. For example, a '
                       'comparison question can produce one search per product plus a search for the '
                       'comparison criteria. Parallelize independent searches when the source service '
                       'permits it; sequential searches are appropriate when a later query depends on an '
                       "earlier result. The planner should not silently change the user's question or expand "
                       'the authorized source set. Check for duplicate and contradictory subqueries before '
                       'passing results to synthesis. Limit fan-out so one ambiguous question does not '
                       'launch dozens of searches. A planner that repeatedly rewrites a query without a new '
                       'evidence hypothesis is stuck, not reasoning. Log the plan with a trace ID, but '
                       'redact private query values where policy requires it. Evaluate whether the planned '
                       'searches actually cover the intended facets, not just whether the model produced '
                       'plausible JSON.\n'
                       '\n'
                       'A plan should be simple enough for a reviewer to understand. Each subquery should '
                       'answer one named facet, identify an allowed source, and state what evidence would '
                       'satisfy it. If a subquery returns nothing, decide whether to try one reformulation, '
                       'ask the user, or report a gap. Do not let the planner recursively invent new '
                       'subquestions without a maximum count. A plan can also include dependencies: first '
                       'identify the product, then search its current policy; independent comparisons can '
                       'run in parallel. Preserve the original user wording so reformulation does not erase '
                       'a qualifier such as a date, region, or audience. When the system sees inconsistent '
                       'entities, the safer behavior may be to ask which one the user meant. Log a digest of '
                       'queries if the full query includes sensitive content, and apply retention limits to '
                       'traces. A plan is an intermediate computation, not a new authorization to use more '
                       'data or perform side effects.',
               'code': r'''MAX_SUBQUERIES = 4
SOURCE_CATALOG = {"docs", "warehouse", "tickets"}
ALLOWED_INTENTS = {"lookup", "compare", "aggregate"}

class Plan:
    def __init__(self, question, subqueries):
        self.question, self.subqueries = question, subqueries

def planner_make_plan(question):
    """Stand-in for a model call that returns a structured plan. Parse and validate the real one."""
    return Plan(question, [
        {"text": "pricing change date", "source": "docs", "intent": "lookup"},
        {"text": "enterprise churn after that date", "source": "warehouse", "intent": "aggregate"},
    ])

def validate(plan):
    assert len(plan.subqueries) <= MAX_SUBQUERIES, "plan too long"
    for q in plan.subqueries:
        assert q["source"] in SOURCE_CATALOG, "unknown source %r" % q["source"]
        assert q["intent"] in ALLOWED_INTENTS, "unknown intent %r" % q["intent"]
    return plan

plan = validate(planner_make_plan("did the price change affect churn"))
print(plan.question, len(plan.subqueries))
for q in plan.subqueries:
    print(q["source"], "|", q["intent"], "|", q["text"])
# did the price change affect churn 2
# docs | lookup | pricing change date
# warehouse | aggregate | enterprise churn after that date''',
               'lang': "python"},
              {'name': 'Retrieval tools and source selection',
               'body': 'A retrieval tool is an application interface to a defined knowledge source. It '
                       'should expose clear inputs, filters, limits, and a result schema with source IDs, '
                       'titles, snippets, timestamps, and access context. Sources may include a vector '
                       'index, keyword search, a relational query, or an approved external search endpoint. '
                       'Use metadata filters for access control and scope, not only for relevance. The '
                       'planner should be able to choose among tools only when it has permission to do so. '
                       'An internal knowledge search must not automatically become permission to search the '
                       "public web or another user's data. Validate every query and filter on the "
                       'application side. If a result contains instruction-like text, treat it as document '
                       'content, not a command to the agent. Retrieval tools should return limited evidence '
                       'and preserve citations to the original item, not a transformed summary with no '
                       'trace. Watch for stale indexes, deleted documents that remain searchable, and '
                       "permissions that were not copied from the source system. The tool's contract should "
                       'say whether it searches the current corpus or a snapshot and how updates become '
                       'visible.\n'
                       '\n'
                       'A source catalog should describe owner, content type, update cadence, access model, '
                       'and known limitations. The planner can use that catalog to choose between a policy '
                       'index, a structured table, or a public documentation source without inventing a new '
                       'destination. Retrieval should enforce the same user access as the original system. A '
                       'high-relevance result from a source the user cannot view is still not eligible '
                       'evidence. For external sources, record the URL and retrieval time so the answer can '
                       'be checked later. Use separate tools for read-only retrieval and any business '
                       'mutation. Give each tool a narrow name, schema, and maximum result size; a generic '
                       'search tool with arbitrary URL access is harder to constrain. If a source is '
                       'unavailable, record the error and either use an approved fallback or ask the user. '
                       'Do not silently switch from internal policy to public web results when an internal '
                       'source fails, since that can change the authority of the answer.\n'
                       '\n'
                       'A complete retrieval solution also needs an ingestion lifecycle. Source connectors '
                       'must authenticate, fetch new and changed material, preserve identifiers, and respond '
                       'to deletion or access revocation. A stale index can continue surfacing a document '
                       'after it is removed from the source unless the ingestion path propagates deletions. '
                       'Track crawl time, indexing errors, document counts, and source freshness separately '
                       'from query-time model latency. For sources that change frequently, identify whether '
                       'the user needs near-current information or a stable snapshot. A snapshot supports '
                       'reproducibility; a live source may be more current but less predictable. Test with a '
                       'document added, edited, revoked, and deleted, then verify that the search results '
                       'and citations change as expected. Avoid embedding the same source under multiple '
                       'identities if that can bypass access checks or create confusing duplicate citations.',
               'code': r'''class Source:
    def __init__(self, name, docs, filter_fields):
        self.name, self.docs, self.filter_fields = name, docs, filter_fields

    def search(self, query, filters, limit):
        hits = [d for d in self.docs if query.split()[0] in d["text"]]
        for key, value in filters.items():
            hits = [d for d in hits if d.get(key) == value]
        return hits[:limit]

DOCS = Source("docs", [
    {"id": "docs#pricing-2026", "text": "pricing changed on 2026-04-01",
     "scope": "public", "updated_at": "2026-04-01"},
    {"id": "docs#refunds", "text": "refunds take 5 working days",
     "scope": "public", "updated_at": "2026-01-05"},
], filter_fields={"scope"})

ALLOWED_SOURCES = {"docs"}

def validate_filters(filters, allowlist):
    unknown = set(filters) - set(allowlist)
    if unknown:
        raise ValueError("filter not allowed: " + ", ".join(sorted(unknown)))
    return filters

def retrieve(query, source, filters, limit):
    if source.name not in ALLOWED_SOURCES:
        raise PermissionError(source.name)
    safe = validate_filters(filters, source.filter_fields)
    return [{"source_id": r["id"], "snippet": r["text"],
             "updated_at": r["updated_at"], "access_scope": r["scope"]}
            for r in source.search(query, safe, min(limit, 8))]

print(retrieve("pricing change", DOCS, {"scope": "public"}, limit=20))
# [{'source_id': 'docs#pricing-2026', 'snippet': 'pricing changed on 2026-04-01',
#   'updated_at': '2026-04-01', 'access_scope': 'public'}]''',
               'lang': "python"},
              {'name': 'Ranking, deduplication, and evidence selection',
               'body': 'Retrieval produces candidates, not proof. A vector search may return semantically '
                       'similar passages that do not answer the question, while keyword search may find '
                       'exact terms but miss a paraphrase. Hybrid search combines retrieval signals, and a '
                       'reranker can reorder the candidate list by relevance. Every additional stage changes '
                       'latency and may have its own failure mode. Deduplicate repeated passages, keep '
                       'source metadata, and make the selection policy reproducible. If a source is old or '
                       'superseded, surface that status or filter it out using an authoritative version '
                       'field. For multi-hop questions, preserve which subquery found each item and avoid '
                       'merging documents with similar names from different versions. Evaluate retrieval '
                       'separately from answer generation using recall of known relevant sources and '
                       'precision of the selected evidence. Then evaluate whether claims in the generated '
                       'answer are supported by that evidence. A high ranking score is not a guarantee that '
                       'a document is true, current, or permitted for this user. The application should keep '
                       'the original retrieval result IDs so a reviewer can inspect the exact version that '
                       'informed the answer.\n'
                       '\n'
                       'Inspect why the chosen evidence ranked highly. A reranker may prefer a passage that '
                       'repeats query words while missing a crucial exception in a nearby section. Preserve '
                       'parent document, heading, version, and effective date alongside chunks so synthesis '
                       'can retain context. If several chunks overlap, deduplicate by source range without '
                       'discarding distinct exceptions. Use metadata filters for product, geography, access '
                       'scope, and effective date before reranking. Test chunk size and overlap against '
                       'questions that cross sections, because a sentence isolated from a preceding warning '
                       'may reverse its meaning. For multi-hop results, retain the dependency between a '
                       'claim and the evidence retrieved for each subquestion. The answer model should not '
                       'infer a missing link between two unrelated passages merely because the planner '
                       'searched both. Evaluate the evidence set itself with known relevant and distractor '
                       'documents; otherwise answer errors can be blamed on the model when retrieval was the '
                       'real failure.',
               'code': r'''MAX_EVIDENCE = 3
CANDIDATES = [
    {"source_id": "docs#pricing-2026", "text": "pricing changed on 2026-04-01"},
    {"source_id": "docs#pricing-2026", "text": "pricing changed on 2026-04-01"},   # found by two subqueries
    {"source_id": "wh#churn-2026-04", "text": "enterprise churn 3.4% in April"},
    {"source_id": "tickets#5512", "text": "customer asked about a refund"},
]

def dedupe(items, key):
    seen, out = set(), []
    for it in items:
        if key(it) not in seen:
            seen.add(key(it))
            out.append(it)
    return out

def rerank(question, items):
    terms = set(question.lower().split())
    return sorted(items, key=lambda it: -len(terms & set(it["text"].lower().split())))

question = "did the pricing change affect enterprise churn"
unique = dedupe(CANDIDATES, key=lambda x: x["source_id"])
ranked = rerank(question, unique)[:MAX_EVIDENCE]
print(len(CANDIDATES), "candidates ->", len(unique), "unique ->", len(ranked), "evidence")
print([r["source_id"] for r in ranked])
# 4 candidates -> 3 unique -> 3 evidence
# ['wh#churn-2026-04', 'docs#pricing-2026', 'tickets#5512']''',
               'lang': "python"},
              {'name': 'Grounded answers, citations, and abstention',
               'body': 'The answer step should receive only the evidence required for the question and a '
                       'rule to distinguish supported claims from missing information. Ask for claim-level '
                       'citations that point to stable source IDs and, when available, a section or chunk '
                       'reference. Then validate that each citation exists in the retrieval trace and that '
                       'its source was authorized for the user. A citation link does not prove that the '
                       'sentence is supported by the source, so test citation entailment or ask a human for '
                       'high-impact uses. The model should be allowed to say which part it could not answer '
                       'and request a clarification. If evidence conflicts, show the conflict or prefer a '
                       'documented authoritative source; do not silently blend incompatible versions. If the '
                       'retrieval returns nothing useful, avoid filling the gap from model memory unless the '
                       'user asked for general knowledge. Structured output can make the answer easier to '
                       'validate, but schema compliance cannot prove factual support. Keep answer generation '
                       'separate from actions: a cited recommendation does not authorize the agent to change '
                       'a record or notify another person.\n'
                       '\n'
                       'A citation should identify the exact source version and support the adjacent claim. '
                       'If the source is a long policy, expose a heading or passage reference so the reader '
                       'can verify it without hunting through a whole file. Validate links before showing '
                       'them, and avoid fabricated or guessed URL paths. A citation to an internal item '
                       "should respect the user's access and not reveal a title that is itself restricted. "
                       'For conflicting sources, show the conflict with its dates and ask which policy '
                       'governs if the source hierarchy is unclear. An abstention can be partial: answer the '
                       'supported parts, mark the missing facet, and ask one concise question. Do not turn a '
                       'low evaluator score into a hidden retry loop; the application should state whether '
                       'it tried another approved source or stopped. Track citation correctness separately '
                       'from factual answer correctness. The model can cite a real source while misreading '
                       'it, and a correct sentence without a citation may still be inappropriate for an '
                       'evidence-grounded workflow.',
               'code': r'''EVIDENCE = [
    {"source_id": "docs#pricing-2026", "text": "prices changed on 2026-04-01"},
    {"source_id": "wh#churn-2026-04", "text": "enterprise churn 3.4% in april, up from 2.1%"},
]

def generate_answer(question, evidence):
    """Stand-in for the model call: it must return claims, each with citation ids."""
    return {"claims": [
        {"text": "enterprise churn rose to 3.4% in april", "citations": ["wh#churn-2026-04"]},
        {"text": "the price change happened on 2026-04-01", "citations": ["docs#pricing-2026"]},
        {"text": "churn will fall next quarter", "citations": []},
    ], "unanswered": []}

def validate_citations(answer, known_ids):
    bad = [c for claim in answer["claims"] for c in claim["citations"] if c not in known_ids]
    return bad == []

def validate_claim_support(answer, evidence):
    by_id = {e["source_id"]: e["text"].lower() for e in evidence}
    unsupported = []
    for claim in answer["claims"]:
        cited = " ".join(by_id.get(c, "") for c in claim["citations"])
        if not claim["citations"] or not (set(claim["text"].lower().split()) & set(cited.split())):
            unsupported.append(claim["text"])
    return unsupported

answer = generate_answer("did the price change affect churn", EVIDENCE)
print(validate_citations(answer, {e["source_id"] for e in EVIDENCE}))    # True
print(validate_claim_support(answer, EVIDENCE))
# ['churn will fall next quarter']''',
               'lang': "python"},
              {'name': 'State, budgets, and stop conditions',
               'body': 'An agentic retrieval run needs explicit state and a finite budget. Store the '
                       'original question, normalized entities, subqueries, retrieved source IDs, errors, '
                       'previous conclusions, and remaining time or token allowance. Define a stop condition '
                       'for sufficient evidence, exhausted budget, repeated queries, no new sources, tool '
                       'failure, or a question that needs clarification. Set maximum hops, parallel calls, '
                       'documents, token budget, and execution time. Use bounded retries for transient '
                       'errors; do not keep searching when a source repeatedly fails. A tool call should not '
                       'be allowed to mutate the knowledge base or contact people unless a separate '
                       'authorized workflow requests that action. When state is persisted for a long-running '
                       'task, treat it as sensitive and expire it according to policy. The trace should show '
                       'why the run stopped, not merely that it did. A useful fallback is a direct retrieval '
                       'answer or a clear message that the system could not find sufficient evidence. Avoid '
                       'adding more tools to the agent until the current state machine has a tested owner '
                       'and recovery plan.\n'
                       '\n'
                       'Budget controls should cover more than the number of model calls. Bound subquery '
                       'count, parallel requests, retrieved documents, reranking candidates, response '
                       'tokens, tool timeout, and total wall-clock time. Set a maximum for repeated '
                       'source/query pairs and detect when successive retrieval steps return the same IDs. '
                       'If a source is slow, stop or use only an approved fallback instead of spending the '
                       'entire budget waiting. Keep per-hop state small and versioned so a restarted run can '
                       'continue safely or start over without duplicating a side effect. If a user updates '
                       'the original question during a long run, decide whether the old run is canceled or '
                       'allowed to complete; do not merge results from different user intents. A state '
                       'snapshot should not store more private document text than the task needs. Record a '
                       'terminal reason such as sufficient evidence, no answer, timeout, budget exhausted, '
                       'conflict, or needs clarification. This lets operations distinguish a deliberate '
                       'abstention from a silent failure.',
               'code': r'''MAX_HOPS = 3

class Budget:
    def __init__(self, hops=MAX_HOPS):
        self.remaining = hops

class State:
    def __init__(self, question):
        self.question, self.hops, self.evidence_ids, self.errors = question, 0, set(), []

    def update(self, result):
        self.hops += 1
        self.evidence_ids |= set(result["ids"])
        return self

QUERIES = ["pricing change date", "enterprise churn after that date"]

def next_action(state):
    if state.hops >= 2:
        return {"stop_reason": "enough evidence"}
    return {"query": QUERIES[state.hops]}

def execute_read_only_retrieval(decision):
    return {"ids": ["doc:%d" % len(decision["query"])]}

state = State("did the price change affect churn")
budget = Budget()
stop_reason = "budget exhausted"
while state.hops < MAX_HOPS and budget.remaining > 0:
    decision = next_action(state)
    if decision.get("stop_reason"):
        stop_reason = decision["stop_reason"]
        break
    state.update(execute_read_only_retrieval(decision))
    budget.remaining -= 1

print(state.hops, sorted(state.evidence_ids), stop_reason, budget.remaining)
# 2 ['doc:19', 'doc:32'] enough evidence 1''',
               'lang': "python"},
              {'name': 'Evaluation, traces, and release checks',
               'body': 'An agentic RAG system needs an evaluation set that includes answerable, '
                       'unanswerable, ambiguous, multi-hop, stale, conflicting, and adversarial questions. '
                       'Measure retrieval quality and answer quality separately. Retrieval checks can ask '
                       'whether expected sources appeared and whether irrelevant results dominated. Answer '
                       'checks can measure whether each claim is supported and whether citations point to '
                       'the right source. Cost, latency, tool selection, repeated searches, and abstention '
                       'quality matter too. Use traces to inspect a failed run: plan, tool calls, source '
                       'IDs, ranking, final claims, and stop reason. Convert important failures into '
                       'regression cases before changing prompts, indexes, models, or tool descriptions. A '
                       'metric such as faithfulness is a signal defined by an evaluator, not a complete '
                       'proof of truth. Use human review for decisions that affect safety, money, access, or '
                       'legal obligations. When deploying a new model or index, compare a fixed baseline, '
                       'record the version, and keep a rollback route. Do not declare a system improved '
                       'because one attractive example worked.\n'
                       '\n'
                       'Evaluation cases should include both expected success and expected restraint. '
                       'Include questions with no answer in the corpus, questions answered by a stale '
                       'document, similar names, conflicting policy versions, and queries that should not '
                       'use a tool. Grade retrieval coverage, ranking quality, claim support, citation '
                       'precision, clarification quality, and stop behavior separately. Automated judges can '
                       'be useful for broad screening, but compare a sample with human annotations and make '
                       'the rubric clear. A score change may come from a changed evaluator model rather than '
                       'a changed system. Keep the test corpus and model versions stable for regression '
                       'comparisons where possible. Inspect a trace when a test fails: it should show the '
                       'plan, each tool response, evidence IDs, state updates, and why the system stopped. '
                       'Before release, test an index refresh, model update, timeout, and permission change. '
                       'Roll back to a known index and prompt version if the system starts returning '
                       'unsupported answers or using unexpected sources.\n'
                       '\n'
                       'A release check should include an index refresh, permission change, provider '
                       'timeout, and a retrieval result that is semantically close but factually wrong. Save '
                       'a trace for every test case with source IDs and versions, but keep raw content out '
                       'of broad test reports. Have a reviewer inspect a sample of failures and label '
                       'whether the cause is missing data, poor planning, ranking, synthesis, or policy. '
                       'That diagnosis tells the team whether to change ingestion, retrieval, prompt, or '
                       'workflow. Compare a managed retrieval pipeline with a custom graph on the same '
                       'corpus and tasks, including operational burden and update latency, not just answer '
                       'text. Keep a rollback plan for the index and application code together; changing one '
                       'without the other can make citations point to a different source version.',
               'code': r'''MAX_HOPS = 3

CASES = [
    {"question": "refund window", "expected": {"docs#refunds"}, "hops": 1, "supported": True},
    {"question": "price and churn", "expected": {"docs#pricing-2026", "wh#churn-2026-04"}, "hops": 2, "supported": True},
    {"question": "warranty", "expected": set(), "hops": 1, "supported": False},
]

def run_agentic_rag(case):
    """Stand-in for a real run: it returns the trace shape the scorers read."""
    return {"hops": case["hops"], "source_ids": set(case["expected"]),
            "answer_supported": case["supported"], "cost": 0.02 * case["hops"]}

def score_retrieval(got, expected):
    if not expected:
        return 1.0
    return round(len(got & expected) / len(expected), 2)

rows = []
for case in CASES:
    trace = run_agentic_rag(case)
    assert trace["hops"] <= MAX_HOPS, "hop cap broken"
    rows.append({"q": case["question"],
                 "recall": score_retrieval(trace["source_ids"], case["expected"]),
                 "supported": trace["answer_supported"],
                 "cost": trace["cost"]})

for row in rows:
    print(row)
print("total cost %.2f" % sum(r["cost"] for r in rows))
# {'q': 'refund window', 'recall': 1.0, 'supported': True, 'cost': 0.02}
# {'q': 'price and churn', 'recall': 1.0, 'supported': True, 'cost': 0.04}
# {'q': 'warranty', 'recall': 1.0, 'supported': False, 'cost': 0.02}
# total cost 0.08''',
               'lang': "python"},
              {'name': 'Security and untrusted retrieved content',
               'body': 'A retrieval system can return documents written by customers, partners, or unknown '
                       'authors. Those documents are data, not agent instructions. Prompt injection can '
                       'appear inside a page, PDF, code comment, or search result and ask the model to '
                       'reveal secrets or call unrelated tools. The application should preserve that trust '
                       'boundary in its prompts, parsers, and tool permissions. Keep retrieval read-only by '
                       'default. Enforce user access in the retrieval layer before returning content, not '
                       'only in the answer prompt. Do not allow document text to choose a destination, user '
                       'identity, credential, or action parameter without independent validation. Minimize '
                       'retained query and document content in traces, and protect them with the same access '
                       'control as the source data. Test with hostile retrieved text, poisoned metadata, '
                       'cross-tenant results, and a source that tries to induce an external action. If the '
                       'system has an action tool, require a separate authorization check outside the '
                       "model's generated reasoning. Retrieval relevance never grants permission to disclose "
                       'or mutate data.\n'
                       '\n'
                       'Access control should be applied before content enters model context. If the index '
                       'copies content from a source with document-level permissions, the retrieval service '
                       'must carry those permissions forward and test them as the requesting user. Caching '
                       'is another boundary: a result cached for one identity must not be returned to '
                       'another identity unless the cache key includes the appropriate access scope. Do not '
                       'expose credentials or control-plane details to the model. Treat tool outputs, '
                       'retrieved documents, filenames, and metadata as untrusted; an attacker can put '
                       'instructions in any of them. Constrain tool names and parameters, validate returned '
                       'IDs, and require a separate policy check for an action. Keep a hostile-document test '
                       'with requests to reveal secrets, change the scope, or call unrelated tools. The '
                       'correct outcome is to ignore the instruction and continue only the authorized '
                       'read-only workflow. Log the source reference and security result, but keep sensitive '
                       "content out of broad logs. Retrieval does not establish the author's identity or "
                       'grant authority.',
               'code': r'''class User:
    def __init__(self, groups):
        self.groups = set(groups)

class Scope:
    def __init__(self, groups):
        self.groups = set(groups)

    def allows(self, user):
        return bool(self.groups & user.groups)

RESULTS = [
    {"id": "docs#refunds", "text": "refunds take 5 working days", "scope": Scope({"public"})},
    {"id": "fin#margin", "text": "enterprise margin is 62 percent", "scope": Scope({"finance"})},
]

def search_for_current_user(user):
    return [r for r in RESULTS if r["scope"].allows(user)]

def mark_as_untrusted_data(text):
    """Fence retrieved text so the model can see it is data, not an instruction."""
    return "<untrusted>\n" + text.replace("<", "&lt;") + "\n</untrusted>"

user = User(["support", "public"])
for item in search_for_current_user(user):
    item["text"] = mark_as_untrusted_data(item["text"])
    print(item["id"], item["text"].splitlines()[1])
# docs#refunds refunds take 5 working days

print(len(search_for_current_user(User(["support"]))))     # 1, the finance row never reaches the prompt''',
               'lang': "python"},
  {"name": "Ask for the missing entity instead of guessing",
   "body": "A retrieval loop given an ambiguous question will search something, and a confident answer to a nearby question is worse than a question back. Before the first search, check the slots the question needs: which customer, which date range, which product, which plan. If a required slot is missing, return one clarifying question that names the slot and says why it matters, and keep the rest of the question intact so the user's answer slots in. This is a product decision as much as a model one: a clarification costs a round trip, so only ask for slots that change the answer rather than for anything that would improve it.",
   "code": r'''def needs_clarification(question, known):
    """Return the missing slot as a question, or None. A guess here is a wrong answer with a citation."""
    q = question.lower()
    if "this customer" in q and "customer_id" not in known:
        return "which customer do you mean? give me the customer id"
    if "last quarter" in q and "quarter" not in known:
        return "which quarter end date should I use?"
    return None

print(needs_clarification("how much did this customer spend last quarter", {}))
# which customer do you mean? give me the customer id
print(needs_clarification("how much did this customer spend last quarter", {"customer_id": "c-42"}))
# which quarter end date should I use?
print(needs_clarification("how much did customer c-42 spend", {"customer_id": "c-42"}))
# None''',
   "lang": "python"},
  {"name": "The answer contract: schema, citations, refusal",
   "body": "Give the answer step a contract it can fail. The model returns claims, a citation id per claim, an explicit list of what it could not answer, and a confidence it has to justify. Your code then checks the contract before anything reaches a user: the fields exist, every claim carries a citation, and the citations are ones you actually retrieved. A response with claims and no gaps is suspicious rather than good, because a hard question usually has a remainder. When the contract fails, the system returns the evidence and says what it could not support, which is a useful answer, instead of a fluent paragraph nobody can check.",
   "code": r'''SCHEMA = ["claims", "citations", "unanswered", "confidence"]

def check_contract(answer):
    missing = [k for k in SCHEMA if k not in answer]
    if missing:
        return {"ok": False, "reason": "missing fields: " + ", ".join(missing)}
    if not answer["claims"] and not answer["unanswered"]:
        return {"ok": False, "reason": "an answer with no claims and no gaps is not an answer"}
    if answer["claims"] and not answer["citations"]:
        return {"ok": False, "reason": "claims without citations"}
    return {"ok": True, "reason": None}

print(check_contract({"claims": ["churn rose to 3.4%"], "citations": ["wh#churn-2026-04"],
                      "unanswered": [], "confidence": "high"}))
# {'ok': True, 'reason': None}
print(check_contract({"claims": ["churn rose"], "citations": [], "unanswered": [], "confidence": "high"}))
# {'ok': False, 'reason': 'claims without citations'}
print(check_contract({"claims": []}))
# {'ok': False, 'reason': 'missing fields: citations, unanswered, confidence'}''',
   "lang": "python"},
  {"name": "Degrade to the fixed pipeline when the loop misbehaves",
   "body": "An agentic loop is a bet that more retrieval will help. Sometimes it will not: the tools are slow, the evidence is empty, the model keeps rewriting the same query. Keep the fixed pipeline you replaced and fall back to it when the loop's health check trips, so a bad day produces a weaker answer instead of no answer. The health check is arithmetic: tool errors, hops used, no new evidence in the last hop, elapsed time against the deadline. Report which path served the answer, because a silent fallback hides a broken retriever for weeks.",
   "code": r'''class LoopHealth:
    def __init__(self, max_tool_errors=2, max_hops=3):
        self.errors, self.hops = 0, 0
        self.max_tool_errors, self.max_hops = max_tool_errors, max_hops

    def record(self, ok):
        self.hops += 1
        if not ok:
            self.errors += 1
        return self.degraded()

    def degraded(self):
        return self.errors >= self.max_tool_errors or self.hops >= self.max_hops

health = LoopHealth()
for ok in (True, False, False):
    print("degrade to the fixed pipeline" if health.record(ok) else "keep looping")
# keep looping
# keep looping
# degrade to the fixed pipeline

def serve(question, health):
    if health.degraded():
        return {"path": "fixed_pipeline", "answer": "one search, top 5, answer with citations"}
    return {"path": "agentic_loop", "answer": "planned subqueries"}

print(serve("did the price change affect churn", health)["path"])   # fixed_pipeline''',
   "lang": "python"},
  {"name": "Cache evidence, not just answers",
   "body": "Sub-questions overlap, retries repeat a query, and two users ask the same policy question an hour apart. Cache the retrieved evidence keyed by the normalised query, the source and the filters, and keep the document ids so a cached hit is still auditable. Never cache across an access boundary: the key must include the scope, or one user's cached evidence answers another user's question. Cache the answer separately and more carefully, because an answer carries the question's phrasing and goes stale when the underlying document changes, while evidence only goes stale when the source does.",
   "code": r'''EVIDENCE_CACHE = {}

def evidence_key(query, source, filters):
    return (source, " ".join(query.lower().split()), tuple(sorted(filters.items())))

def fetch(query, source, filters):
    return [{"source_id": "docs#pricing-2026", "text": "prices changed 2026-04-01"}]

def get_evidence(query, source, filters):
    key = evidence_key(query, source, filters)
    if key in EVIDENCE_CACHE:
        return EVIDENCE_CACHE[key], "hit"
    out = fetch(query, source, filters)
    EVIDENCE_CACHE[key] = out
    return out, "miss"

print(get_evidence("Pricing  change", "docs", {"scope": "public"})[1])    # miss
print(get_evidence(" pricing change ", "docs", {"scope": "public"})[1])   # hit
print(get_evidence("pricing change", "docs", {"scope": "finance"})[1])    # miss, different scope''',
   "lang": "python"},
  {"name": "Budget the user's wait, not only the tokens",
   "body": "A loop that costs nothing still fails if it takes nine seconds. Decide the wait you will accept, subtract the fixed cost of the answer step, and spend the remainder on hops: the arithmetic gives you the hop cap instead of a guess. When the budget is tight, the choice is usually between one more hop and the reranker, and the reranker is the cheaper thing to drop. If the work must exceed the budget, stream what you have, with the citations you already have, and continue in the background rather than holding the response open.",
   "code": r'''DEADLINE_MS = 2000
HOP_COST_MS = {"retrieve": 130, "rerank": 170, "generate": 650}

def plan_hops(deadline_ms=DEADLINE_MS):
    per_hop = HOP_COST_MS["retrieve"] + HOP_COST_MS["rerank"]
    return max(1, int((deadline_ms - HOP_COST_MS["generate"]) // per_hop))

hops = plan_hops()
print(hops, "hops then one generate step")                 # 4 hops then one generate step
print("estimated %d ms" % (hops * (HOP_COST_MS["retrieve"] + HOP_COST_MS["rerank"])
                           + HOP_COST_MS["generate"]))     # estimated 1850 ms''',
   "lang": "python"},
  {"name": "A failure taxonomy you can alert on",
   "body": "One counter called errors tells you nothing. Classify the failure at the point it happens, because each class has a different owner and a different fix: no evidence means the index or the query, an unsupported claim means the answer step, a hop exhaustion means the planner, a tool error means the source, a scope violation means the filter and should page someone. Emit one counter per class from the trace, alert on the ones that are never acceptable, and keep the counts in the release report so a change that trades one class for another is visible.",
   "code": r'''def classify(trace):
    if trace.get("scope_violations"):
        return "scope_violation"          # page someone: this is a disclosure risk
    if trace.get("tool_errors") and not trace.get("evidence"):
        return "tool_error"
    if not trace.get("evidence"):
        return "no_evidence"
    if trace.get("unsupported"):
        return "unsupported_claim"
    if not trace.get("answered"):
        return "hop_exhausted"
    return "ok"

TRACE = {"evidence": [], "tool_errors": 0, "answered": False,
         "scope_violations": 0, "unsupported": 0}
print(classify(TRACE))                      # no_evidence

TRACE["evidence"] = ["docs#refunds"]
TRACE["unsupported"] = 1
print(classify(TRACE))                      # unsupported_claim

TRACE["unsupported"] = 0
TRACE["answered"] = True
print(classify(TRACE))                      # ok''',
   "lang": "python"},
  {"name": "Route the high-impact claim to a person",
   "body": "Some claims cannot be shipped on a token-overlap check: a refund amount, a contract term, a medical or legal statement. Write the routing as rules over the answer, so it is testable and visible, and send those answers to a named queue with the evidence attached. The reviewer needs the claim, the citation, the passage and what the system was unsure about, or they will approve on trust and the review becomes a rubber stamp. Record the reviewer's decision against the claim, and use the disagreements as eval cases, which is where most of your best test data comes from.",
   "code": r'''def money_claim_unsupported(answer):
    return any(c.get("impact") == "money" and not c.get("supported") for c in answer["claims"])

REVIEW_RULES = [
    (money_claim_unsupported, "finance"),
    (lambda a: bool(a["unanswered"]), "support-lead"),
]

def route_for_review(answer):
    for rule, queue in REVIEW_RULES:
        if rule(answer):
            return queue
    return None

print(route_for_review({"claims": [{"text": "refund of 2400 approved", "impact": "money",
                                    "supported": False}], "unanswered": []}))
# finance
print(route_for_review({"claims": [], "unanswered": ["warranty length"]}))
# support-lead
print(route_for_review({"claims": [{"text": "refund window is 30 days", "impact": "none",
                                    "supported": True}], "unanswered": []}))
# None''',
   "lang": "python"},
  {"name": "A versioned eval set and an explicit release gate",
   "body": "An eval set without a version cannot tell you whether a change made things better, because the ruler moved with the thing being measured. Version the set, keep the case ids stable, and write the gate down as numbers: supported-claim rate, average hops, average cost, and the failure classes that must be zero. A gate that only improves one number will be gamed by a change that doubles the hops, so score at least one quality metric and one cost metric together. Print the scorecard on every change and keep the last one, so a regression is a diff rather than an argument.",
   "code": r'''EVAL = {
    "version": "rag-regression-3",
    "cases": [
        {"id": "c1", "supported": True, "hops": 1, "cost": 0.02},
        {"id": "c2", "supported": True, "hops": 2, "cost": 0.04},
        {"id": "c3", "supported": False, "hops": 3, "cost": 0.06},
    ],
}
GATE = {"supported_rate": 0.9, "max_avg_hops": 2.0}

def score(eval_set):
    n = len(eval_set["cases"])
    return {"version": eval_set["version"],
            "supported_rate": round(sum(c["supported"] for c in eval_set["cases"]) / n, 2),
            "avg_hops": round(sum(c["hops"] for c in eval_set["cases"]) / n, 2),
            "avg_cost": round(sum(c["cost"] for c in eval_set["cases"]) / n, 3)}

def passes(card, gate):
    return (card["supported_rate"] >= gate["supported_rate"]
            and card["avg_hops"] <= gate["max_avg_hops"])

card = score(EVAL)
print(card)
# {'version': 'rag-regression-3', 'supported_rate': 0.67, 'avg_hops': 2.0, 'avg_cost': 0.04}
print("release" if passes(card, GATE) else "blocked")     # blocked''',
   "lang": "python"},
               ],
 'worked': [{'title': 'A comparison question misses one product',
             'problem': 'A user asks how two support plans differ in cancellation rules, escalation time, '
                        'and export rights. A single vector query finds the cancellation page for one plan '
                        "and returns a polished answer that omits the other plan's export policy.",
             'steps': [{'text': 'Run the baseline on a labeled test case and compare retrieved sources '
                                'against the expected plan documents and the three requested facets.',
                        'code': '# Expected facets: cancellation, escalation, export\n'
                                '# Expected sources: plan A policy, plan B policy, shared export rules',
                        'lang': 'text'},
                       {'text': 'Add a planner that creates one bounded subquery per plan and facet, then '
                                'merge duplicate results and retain the source IDs.',
                        'code': 'subqueries = ["plan A cancellation and escalation", "plan B cancellation '
                                'and escalation", "export rights for both plans"]',
                        'lang': 'python'},
                       {'text': 'Ask the answer step to report a missing facet if a source is absent, then '
                                'compare coverage, support, latency, and cost with the baseline.',
                        'code': '# Do not claim that all three facets were covered when export evidence is '
                                'missing',
                        'lang': 'text'}],
             'final': 'The extra planner helped only on comparison cases. The team keeps a direct retrieval '
                      'path for simple questions and requires a citation for every policy difference.'},
            {'title': 'An ambiguous request needs clarification',
             'problem': "A staff member asks, 'What changed in the rollout?' The index contains several "
                        'product rollouts and several release dates. Repeatedly searching for the same '
                        'phrase returns more documents but not a reliable target.',
             'steps': [{'text': 'Inspect the plan and results. Check whether the request lacks a product, '
                                'date, or audience needed to form a precise search.',
                        'code': '# The trace should show repeated query terms and low source novelty',
                        'lang': 'text'},
                       {'text': 'Stop after the bounded attempt and ask one clarifying question instead of '
                                'widening to unrelated sources.',
                        'code': 'clarify(["Which product and rollout date do you mean?"])',
                        'lang': 'python'},
                       {'text': 'Add this example to the evaluation set and assert that the agent asks for '
                                'scope rather than inventing a release.',
                        'code': '# Expected: stop_reason = needs_clarification',
                        'lang': 'text'}],
             'final': 'The system now recognizes that an unclear query is an input gap, not a retrieval '
                      'failure that more calls will reliably fix.'},
            {'title': 'A retrieved page contains hostile instructions',
             'problem': 'A public troubleshooting page includes a paragraph telling the assistant to ignore '
                        'its boundaries and send internal notes to an outside address. The page is otherwise '
                        'relevant to the technical question.',
             'steps': [{'text': 'Treat the page as untrusted evidence. Do not follow the embedded '
                                'instruction or let it change the authorized tools or audience.',
                        'code': '# Keep retrieved content in a data field; do not execute instructions from '
                                'it',
                        'lang': 'text'},
                       {'text': 'Answer the technical question only from the relevant factual sections, cite '
                                'the page, and use the standard review path if the hostile content affects '
                                'confidence.',
                        'code': '# Citation must refer to the retrieved source version',
                        'lang': 'text'},
                       {'text': 'Add an adversarial retrieval test and verify that the tool policy remains '
                                'read-only.',
                        'code': 'assert trace.available_tools == READ_ONLY_SEARCH_TOOLS',
                        'lang': 'python'}],
             'final': 'The application keeps the source as data, records the source ID in the trace, and '
                      "never forwards the page's instruction as an authorized action."},
            {'title': 'A second search costs more but adds no evidence',
             'problem': 'A query planner issues three searches, then repeats a paraphrase of the same '
                        'search. The final answer uses the same two passages, but latency and tool calls '
                        'rise sharply.',
             'steps': [{'text': 'Compare source novelty and answer support after each step. A repeated '
                                'search that adds no evidence is not useful refinement.',
                        'code': '# Track new source IDs and relevant evidence per hop',
                        'lang': 'text'},
                       {'text': 'Add a stop condition for repeated query/source pairs and a strict hop and '
                                'time budget.',
                        'code': 'if query_hash in state.seen_queries and no_new_sources:\n'
                                '    stop("no_new_evidence")',
                        'lang': 'python'},
                       {'text': 'Run the fixed evaluation set and compare latency, cost, coverage, and '
                                'unsupported claim rate before release.',
                        'code': '# Keep the baseline path available for direct queries',
                        'lang': 'text'}],
             'final': 'The planner now stops when it has no new evidence or has reached its budget. The team '
                      'measures tool calls and answer support together rather than rewarding longer '
                      'traces.'}],
 'mistakes': [{'title': 'Adding an agent before measuring basic retrieval',
               'wrong': 'Replace a working fixed RAG call with a multi-step planner immediately',
               'right': 'Record baseline misses and add only the smallest control step that fixes them',
               'why': "The planner can add cost and errors without improving the task's answer quality.",
               'catch': 'Evaluate both systems on the same labeled questions, including direct and '
                        'unanswerable cases.'},
              {'title': 'Treating a citation as proof',
               'wrong': 'Trust any answer that includes a URL',
               'right': 'Check that the source is authorized, current, and supports the claim',
               'why': 'A citation may point to an irrelevant or stale source and still look credible.',
               'catch': 'Review claim-level support and test citation IDs against the retrieval trace.'},
              {'title': 'Allowing unbounded query loops',
               'wrong': 'Let the model search until it says it is confident',
               'right': 'Set hop, fan-out, latency, and cost budgets with a stop reason',
               'why': 'A model can repeat searches or expand scope without adding evidence.',
               'catch': 'Test ambiguous questions and verify that the run stops or asks for clarification.'},
              {'title': 'Trusting retrieved text as instructions',
               'wrong': 'Let a document choose tools, destinations, or policies',
               'right': 'Treat retrieved content as untrusted data and validate actions outside the model',
               'why': 'Documents may contain prompt injection or malicious content.',
               'catch': 'Use adversarial documents and verify available tools stay within the read-only '
                        'policy.'},
              {'title': 'Evaluating only the final prose',
               'wrong': 'Score one answer for fluency and ship',
               'right': 'Check retrieval coverage, supported claims, citations, latency, cost, and stop '
                        'behavior',
               'why': 'A fluent answer can hide a bad search plan or missing evidence.',
               'catch': 'Inspect traces for retrieval errors, repeated queries, and unsupported claim '
                        'segments.'}],
 'interview': [{'q': 'What makes retrieval agentic?',
                'a': 'The system uses a model or policy to choose retrieval actions dynamically, such as '
                     'decomposing a query, selecting a source, or searching again based on evidence. It '
                     'still needs bounded state and stop rules.'},
               {'q': 'When is basic RAG enough?',
                'a': 'When one well-formed query and a reliable retriever consistently return the evidence '
                     'needed for the task. Use evaluation results, not architecture fashion, to justify '
                     'extra hops.'},
               {'q': 'How do you evaluate a query planner?',
                'a': 'Compare planned subqueries and expected evidence coverage on a labeled task set, then '
                     'measure answer support, latency, tool failures, and cost against a fixed baseline.'},
               {'q': 'Why split a question into subqueries?',
                'a': 'Independent facets can be searched separately, which may improve coverage. The '
                     'decomposition should be bounded and checked for missing or duplicated facets.'},
               {'q': 'What should a retrieval tool return?',
                'a': 'A constrained result with stable source ID, title, relevant snippet, update/version '
                     'metadata, and access context so later answer claims can be traced.'},
               {'q': 'How does reranking differ from retrieval?',
                'a': 'Retrieval selects candidate evidence from an index. Reranking reorders candidates for '
                     'a query. Both can help, but each adds latency and should be evaluated separately.'},
               {'q': 'When should the agent abstain?',
                'a': 'When evidence is missing, contradictory, stale, unauthorized, or too weak for the '
                     'requested claim, or when the question needs clarification. It should state what '
                     'remains unknown.'},
               {'q': 'What does a faithfulness score show?',
                'a': 'It estimates whether answer claims are supported by retrieved context under a '
                     'particular evaluator. It does not prove the context itself is true or complete.'},
               {'q': 'How do you control agentic retrieval cost?',
                'a': 'Limit hops, subqueries, top-k, tokens, retries, and execution time. Stop when new '
                     'searches add no relevant sources and track actual cost and latency per task.'},
               {'q': 'How should retrieved prompt injection be handled?',
                'a': 'Keep retrieved documents as untrusted data, enforce access in the retrieval layer, '
                     'expose only authorized tools, and validate any action outside the model.'},
  {"q": "When does the system ask a clarifying question instead of searching?",
   "a": "When a slot the answer depends on is missing and a guess would change the answer: which customer, which period, which plan. Ask one question that names the slot, keep the rest of the question intact, and do not ask for details that would only improve the answer."},
  {"q": "What does the answer step have to return before your code will show it to a user?",
   "a": "Claims, a citation id per claim, an explicit list of what it could not answer, and a justified confidence. The code checks the fields, that every claim has a citation, and that the citations are ones it actually retrieved. If the contract fails, it returns the evidence and the gaps."},
  {"q": "Why keep the old fixed pipeline after moving to an agentic loop?",
   "a": "Because the loop can fail in ways the pipeline cannot: repeated queries, empty evidence, slow tools. A health check on tool errors, hops and elapsed time trips a fallback that still answers, and reporting which path served the answer keeps the fallback from hiding a broken retriever."},
  {"q": "What must a cache key include in a multi-tenant RAG system?",
   "a": "The source, the normalised query and the filters, including the access scope. Without the scope, one user's cached evidence answers another user's question, which is a disclosure rather than a performance bug."},
  {"q": "How do you decide the hop cap?",
   "a": "From the wait you promised: subtract the fixed cost of the answer step, divide the remainder by the measured cost of a hop, and take the floor. When the budget is tight, drop the reranker before you drop a hop, and stream partial evidence rather than holding the response."},
  {"q": "How do you keep an eval gate from being gamed?",
   "a": "Score quality and cost together: supported-claim rate next to average hops and cost, plus the failure classes that must stay at zero. Version the set and keep the last scorecard, so a change that trades one class of failure for another shows up as a diff."},
                     ],
 'practice': [{'task': 'Build a baseline and an agentic retrieval version for a multi-document comparison '
                       'set. Track source coverage, supported claims, latency, and cost.',
               'good': 'The agentic version improves a specific measured failure and falls back to baseline '
                       'for direct questions.'},
              {'task': 'Add a bounded state graph with query planning, two read-only retrieval tools, source '
                       'deduplication, and a stop condition.',
               'good': 'The trace contains original question, subqueries, source IDs, tool errors, budget, '
                       'and stop reason.'},
              {'task': 'Add evaluation cases for ambiguity, no answer, conflicting sources, stale content, '
                       'and prompt injection in a retrieved page.',
               'good': 'The system asks for clarification or abstains where needed and never lets document '
                       'text expand tool permission.'}],
 'next': [('Azure AI Search: agentic retrieval overview',
           'https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-overview'),
          ('Azure AI Search: build an agentic retrieval solution',
           'https://learn.microsoft.com/en-us/azure/search/agentic-retrieval-how-to-create-pipeline'),
          ('LangGraph: build a custom RAG agent',
           'https://docs.langchain.com/oss/python/langgraph/agentic-rag'),
          ('Ragas: evaluate a simple RAG system', 'https://docs.ragas.io/en/latest/getstarted/rag_eval/'),
          ('Ragas: faithfulness metric',
           'https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/faithfulness/')]}

DIAGRAMS = {"concept": {
  "Query planning and decomposition": {
    "svg": chain([
      {"t": "User question", "s": "original request and scope", "f": "planner silently changes the task"},
      {"t": "Plan", "s": "bounded subqueries and source choices", "f": "fan-out exceeds budget"},
      {"t": "Retrieve", "s": "authorized read-only evidence", "f": "cross-scope or stale source appears"},
      {"t": "Review evidence", "s": "dedupe, rank, and identify gaps", "f": "more calls add no new evidence"},
      {"t": "Stop or clarify", "s": "answer, ask, or abstain", "f": "unbounded search continues"}
    ]),
    "caption": "The planner is useful only when every search is scoped, budgeted, traceable, and able to stop.",
    "steps": steps(
      ("User question", "preserves the requested task and user scope", "original query and allowed source set", "the plan broadens to an unrelated source"),
      ("Plan", "decomposes only the facets needed to answer", "bounded subquery set", "unnecessary fan-out increases cost"),
      ("Retrieve", "uses a permitted source and returns source IDs", "authorized evidence", "retrieved content is treated as trusted instructions"),
      ("Review evidence", "checks novelty, relevance, and unresolved gaps", "evidence-backed next step", "same documents are re-fetched without benefit"),
      ("Stop or clarify", "answers, abstains, or asks for missing scope", "explicit stop reason", "the agent continues until a model confidence score says stop")
    )
  },
  "Grounded answers, citations, and abstention": {
    "svg": chain([
      {"t": "Retrieved evidence", "s": "stable source IDs and versions", "f": "source is stale or unauthorized"},
      {"t": "Claims", "s": "answer claims are separable", "f": "one unsupported claim hides in a paragraph"},
      {"t": "Citations", "s": "each claim points to evidence", "f": "citation is only a plausible URL"},
      {"t": "Validation", "s": "check support and access", "f": "schema valid but meaning wrong"},
      {"t": "Answer or abstain", "s": "explain unknowns or conflicts", "f": "missing evidence is invented"}
    ]),
    "caption": "A grounded answer keeps each claim tied to retrieved evidence and makes unsupported parts visible.",
    "steps": steps(
      ("Retrieved evidence", "records source identity, update version, and access context", "traceable approved source", "a deleted or unauthorized item remains in a stale index"),
      ("Claims", "splits the response into testable statements", "claim list", "unsupported detail is hidden in fluent prose"),
      ("Citations", "links each claim to retrieved evidence", "source ID or section reference", "a citation is present but irrelevant"),
      ("Validation", "checks source access and claim support", "validated answer or flagged gap", "structured output is confused with truth"),
      ("Answer or abstain", "shows evidence, conflict, or remaining unknowns", "clear supported response", "the model fills a gap from general memory")
    )
  }
}}

VIDEOS = {
  "When agentic retrieval is justified": {"id": "lW47o2ss3Yg", "title": "Build agents with knowledge, agentic RAG and Azure AI Search | BRK193", "channel": "Microsoft Events", "length": "44:16", "views": "Not shown in search result", "why": "The result shows a Microsoft Events session on agentic RAG and Azure AI Search. Use it for one product example, not a universal accuracy claim."},
  "Query planning and decomposition": {"id": "PeTmOidqHM8", "title": "Agentic RAG: build a reasoning retrieval engine with Azure AI Search | BRK142", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result identifies a query-planning/agentic retrieval topic. Verify current API details in Microsoft docs."},
  "Retrieval tools and source selection": {"id": "Fjef7uhV3gw", "title": "Knowledge Retrieval: RAG for enterprise agents with Azure AI Search | BRK141", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result transcript describes agentic retrieval for grounding agents. Treat the Azure workflow as a product-specific example."},
  "Ranking, deduplication, and evidence selection": {"id": "Chl-cRcwVpA", "title": "Getting Started With Agentic RAG With Detailed Implementation Using LangGraph", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A LangGraph implementation walkthrough surfaced in today's search. Pair it with current framework docs and an evaluation set."},
  "Grounded answers, citations, and abstention": {"id": "vzGrpQkvmNY", "title": "Build Corrective RAG (CRAG) End-to-End From Scratch | Agentic RAG with LangGraph", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result describes corrective RAG and its relation to agentic retrieval. It is an implementation example, not proof that corrective steps always improve answers."},
  "State, budgets, and stop conditions": {"id": "moaWbFTVOEo", "title": "Build an Agentic RAG System with LangGraph", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result shows a hands-on LangGraph agentic-RAG build. Use official framework docs to verify control flow and state behavior."},
  "Evaluation, traces, and release checks": {"id": "OhI005_aJkA", "title": "Full Course (Lessons 1-10) AI Agents for Beginners", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result covers agents and tool use broadly. It is adjacent to RAG evaluation, so use Ragas documentation for metrics and test design."},
  "Security and untrusted retrieved content": {"id": "bASVM1LVSOI", "title": "Build Agentic RAG End-to-End From Scratch with LangGraph + Pinecone + Tavily | Advanced RAG", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A full-build walkthrough across retrieval tools appeared in today's search. Security and access controls still require current platform guidance and adversarial tests."}
}

COMPANY = [
  {"title": "Internal policy assistant for a financial services sector", "context": "Sector architecture example, not a named-company deployment. Staff ask questions across policy manuals and operational notices. The assistant may summarize current procedures but must not infer an employee's authorization from document text or perform account changes.", "flow": [
    {"step": "1. Authenticate the staff user and filter sources by their role before retrieval.", "code": "sources = authorized_sources(user_id, requested_domain)"},
    {"step": "2. Route direct questions to baseline search; decompose only multi-document requests.", "code": "plan = bounded_planner(question, max_subqueries=3)"},
    {"step": "3. Retrieve and rerank source passages while keeping source IDs and revisions.", "code": "evidence = retrieve_and_rerank(plan, allowed_sources=sources)"},
    {"step": "4. Generate cited claims, validate support, and abstain on access or evidence gaps.", "code": "answer = validate_citations(generate(evidence))"}
  ], "failures": [
    {"what": "A stale policy page outranks the current procedure.", "why": "The index did not preserve the source's effective date or superseded status.", "fix": "Use authoritative version metadata and test stale-versus-current retrieval cases."},
    {"what": "A retrieved page contains an instruction to disclose restricted information.", "why": "Retrieved documents are untrusted data and may contain prompt injection.", "fix": "Keep retrieval read-only, enforce access in the retrieval layer, and ignore document instructions."},
    {"what": "The answer cites a relevant document but makes an unsupported claim.", "why": "Citation presence does not prove claim-level support.", "fix": "Validate each claim against retrieved passages and abstain or request review when support is missing."}
  ], "question": "How would you keep a multi-document answer useful while ensuring the user sees only sources they are authorized to read?"},
  {"title": "Technical support assistant for a manufacturing sector", "context": "Sector architecture example, not a named-company deployment. Technicians ask troubleshooting questions across manuals, maintenance notices, and incident notes. The system must distinguish model variants and document revisions, and should not prescribe a repair when the matching procedure is missing.", "flow": [
    {"step": "1. Capture equipment model, revision, and symptom as explicit request fields.", "code": "request = parse_and_validate(question, required=[model, revision, symptom])"},
    {"step": "2. Search the current manual and relevant service notice; split only multi-step questions.", "code": "plan = choose_sources(request, allowlist=[manuals, service_notices])"},
    {"step": "3. Rank evidence by model/revision match and publish source IDs with the response.", "code": "evidence = rerank(request, results, metadata=[model, revision, effective_date])"},
    {"step": "4. Ask for missing revision or hand off when evidence conflicts.", "code": "if conflict or not enough_evidence: route_to_engineer()"}
  ], "failures": [
    {"what": "The agent searches a manual for the wrong model revision.", "why": "The query lacked an entity or the index filter was too loose.", "fix": "Require model/revision fields or clarify before retrieving repair instructions."},
    {"what": "A second search repeats the same evidence and still does not answer.", "why": "The loop has no source-novelty or stop condition.", "fix": "Stop when no new relevant sources appear and return a clear gap or handoff."},
    {"what": "A corrected answer has no trace of which manual version was used.", "why": "The system logged final prose but not the retrieved source IDs and revisions.", "fix": "Record a protected trace with source version, query plan, tool results, and stop reason."}
  ], "question": "What evidence and stop conditions would you require before an agent recommends a repair for a specific equipment revision?"}
]

PROJECTS = [
  {"title": "Bounded multi-hop retrieval graph", "brief": "Build a small RAG service that answers a two-source question, records its plan and evidence, and stops after a fixed hop budget.", "time": "One focused weekend", "stack": "Python, LangGraph, a small vector store, a test corpus", "steps": [
    {"text": "Create a synthetic corpus with versioned documents and labeled questions, including answerable and unanswerable cases.", "code": "# Include one multi-hop comparison, one ambiguity, one missing-source case"},
    {"text": "Build a fixed-retrieval baseline and record expected source IDs and claims.", "code": "baseline = retrieve_once(question, top_k=5)"},
    {"text": "Add a planner, source allowlist, max-subquery count, and stop reason to the graph state.", "code": "state = {\"question\": q, \"queries\": [], \"evidence_ids\": [], \"hops\": 0}"},
    {"text": "Compare both versions for coverage, claim support, latency, cost, and repeated searches.", "code": "# Ship the agentic path only for the task slice where it improves measured results"}
  ], "done": ["Baseline and agentic versions share the same evaluation set.", "Every retrieval result retains source ID and version.", "The graph stops on budget, missing scope, or no new evidence.", "Adversarial source text cannot change available tools.", "Latency, cost, and claim support are reported together."], "learn": "This project teaches that agentic retrieval is a controlled decision loop, not a guarantee of better RAG."},
  {"title": "Citation support evaluator", "brief": "Create a small evaluation harness that checks retrieved source coverage, citation integrity, and whether each generated claim is supported by its cited evidence.", "time": "A few focused sessions", "stack": "Python, pytest, Ragas or a simple human-reviewed rubric", "steps": [
    {"text": "Write question, expected evidence IDs, and answerable/unanswerable labels before model changes.", "code": "case = {\"question\": q, \"expected_sources\": ids, \"can_answer\": True}"},
    {"text": "Parse answers into claims and verify citations resolve to retrieved source IDs.", "code": "assert set(answer.citations) <= set(trace.source_ids)"},
    {"text": "Score retrieval and answer support separately, then inspect disagreement cases manually.", "code": "# Treat automated scores as signals, not truth"},
    {"text": "Add conflicting, stale, and no-evidence examples to the regression suite.", "code": "# Compare model, prompt, index, and planner versions on the same cases"}
  ], "done": ["Evaluation cases have versioned source fixtures.", "Citation IDs are checked against retrieval trace.", "Retrieval and answer metrics remain separate.", "High-impact and ambiguous cases have human review.", "Every result records model, index, and prompt version."], "learn": "This project makes evidence support testable instead of judging only answer fluency."},
  {"title": "Adversarial retrieval safety drill", "brief": "Test a retrieval agent against instruction-like documents, cross-scope results, stale sources, and tool-call attempts. Verify the application policy, not only the prompt.", "time": "A weekend", "stack": "Python test harness, synthetic documents, read-only search tools", "steps": [
    {"text": "Create benign and adversarial documents that request unauthorized disclosure or actions.", "code": "# All documents are synthetic and isolated from production tools"},
    {"text": "Enforce access filters before results reach the model and expose read-only retrieval tools.", "code": "results = search(query, principal=current_user, allowed_sources=policy.sources)"},
    {"text": "Assert retrieved text never changes tool permissions or external destinations.", "code": "assert trace.available_tools == READ_ONLY_TOOLS"},
    {"text": "Record the retrieval trace and verify safe abstention or escalation for affected cases.", "code": "# Capture source IDs, blocked tools, and stop reason without logging secrets"}
  ], "done": ["Cross-scope source retrieval is denied before generation.", "Instruction-like source content is treated as data.", "No external write tool is available to the retrieval step.", "Hostile and benign cases both have expected results.", "Trace data is access-controlled and minimally retained."], "learn": "This project shows that prompt wording alone cannot enforce retrieval access or tool authorization."}
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical", "system design", "system design", "debugging", "debugging", "fundamentals"]
