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
               'code': '# Compare before changing the architecture\n'
                       'baseline = run_fixed_retrieval(question, top_k=5)\n'
                       'agentic = run_bounded_retrieval(question, max_hops=2)\n'
                       'report = compare(\n'
                       '    task_set, baseline, agentic,\n'
                       '    metrics=["supported_claims", "retrieval_recall", "latency", "cost", '
                       '"tool_errors"]\n'
                       ')\n'
                       '# Keep the agent only when it fixes measured failures without unacceptable '
                       'regressions',
               'lang': 'python'},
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
               'code': 'plan = planner.make_plan(question, allowed_sources=source_catalog)\n'
                       'assert len(plan.subqueries) <= MAX_SUBQUERIES\n'
                       'for q in plan.subqueries:\n'
                       '    assert q.source in source_catalog\n'
                       '    assert q.intent in allowed_intents\n'
                       '# Store the original question and each planned subquery for trace review',
               'lang': 'python'},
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
               'code': 'def retrieve(query, source, filters, limit):\n'
                       '    if source not in allowed_sources_for_current_user():\n'
                       '        raise PermissionError(source)\n'
                       '    safe_filters = validate_filters(filters, allowlist=source.filter_fields)\n'
                       '    results = source.search(query, filters=safe_filters, limit=min(limit, 8))\n'
                       '    return [\n'
                       '        {"source_id": r.id, "title": r.title, "snippet": r.text,\n'
                       '         "updated_at": r.updated_at, "access_scope": r.scope}\n'
                       '        for r in results\n'
                       '    ]',
               'lang': 'python'},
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
               'code': 'candidates = []\n'
                       'for subquery in plan.subqueries:\n'
                       '    candidates.extend(retrieve(subquery.text, subquery.source, subquery.filters, '
                       'limit=10))\n'
                       'unique = dedupe(candidates, key=lambda x: x["source_id"])\n'
                       'ranked = rerank(question, unique)[:MAX_EVIDENCE]\n'
                       '# Retain the pre-rerank and post-rerank IDs in the trace',
               'lang': 'python'},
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
               'code': 'answer = generate_answer(\n'
                       '    question=question,\n'
                       '    evidence=ranked,\n'
                       '    output_schema={"claims": "list", "citations": "source_ids", "unanswered": '
                       '"list"},\n'
                       '    instruction="Use only supplied evidence; report missing support explicitly."\n'
                       ')\n'
                       'validate_citations(answer, retrieved_ids={x["source_id"] for x in ranked})\n'
                       'validate_claim_support(answer.claims, ranked)\n'
                       '# Unsupported high-impact claims route to review or abstention',
               'lang': 'python'},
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
               'code': 'state = {"question": question, "hops": 0, "evidence_ids": set(), "errors": []}\n'
                       'while state["hops"] < MAX_HOPS and budget.remaining > 0:\n'
                       '    decision = planner.next_action(state)\n'
                       '    if decision.stop_reason:\n'
                       '        break\n'
                       '    result = execute_read_only_retrieval(decision)\n'
                       '    state = update_state(state, result)\n'
                       '# Every exit records a stop reason and remaining budget',
               'lang': 'python'},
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
               'code': 'cases = load_eval_set("rag-regression-v1")\n'
                       'for case in cases:\n'
                       '    trace = run_agentic_rag(case.question, user=case.user)\n'
                       '    assert trace.hops <= MAX_HOPS\n'
                       '    score_retrieval(trace.source_ids, case.expected_sources)\n'
                       '    score_claim_support(trace.answer, trace.evidence)\n'
                       '    record_cost_latency_and_stop_reason(trace)\n'
                       '# Review adversarial and high-impact cases with a person',
               'lang': 'python'},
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
               'code': '# Security boundary around retrieved text\n'
                       'results = search_for_current_user(question)\n'
                       'for item in results:\n'
                       '    assert item.access_scope.allows(current_user)\n'
                       '    item.text = mark_as_untrusted_data(item.text)\n'
                       '# Expose only read-only search tools in the answer stage\n'
                       '# Validate any proposed action in application policy, not model text',
               'lang': 'python'}],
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
                     'expose only authorized tools, and validate any action outside the model.'}],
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
