"""Deep page: LLM Applications."""
from diagrams import chain, steps

PAGE = {'title': 'LLM Applications',
 'standfirst': 'A language model call is one component in an application. A product adds input validation, '
               'context, tool permissions, state, evaluation, error handling, budgets, and a way to recover '
               'when the provider or the model behaves differently than expected.',
 'what': {'plain': 'An LLM application uses a language model to help complete a defined user task, such as '
                   'summarizing a document, answering questions from a private knowledge base, or drafting a '
                   'structured support response. The application supplies input and context, calls a model '
                   'through a provider API, interprets the result, and decides what may be shown or '
                   'executed. Some applications are a single generation request. Others use retrieval, '
                   'structured outputs, tool calls, or multiple steps. The model is probabilistic, so the '
                   'application must validate output and handle refusal, incomplete responses, timeouts, and '
                   'unsupported claims. Good products combine model capability with ordinary software '
                   'engineering: explicit contracts, access checks, observability, evaluation, test '
                   'fixtures, and release controls. This page uses provider docs as examples but focuses on '
                   'patterns that apply across models and SDKs.',
          'picture': "A support agent asks for a draft reply about a customer's refund. The app loads the "
                     'relevant policy version the agent may see, asks the model to draft a reply in a '
                     'required shape, checks citations and required fields, and displays the result for '
                     'review. The model does not send the reply or issue the refund. The human remains '
                     'responsible for the customer-facing message, while the app records the policy source, '
                     'model version, and final approval state.',
          'aside': 'A demo proves a request can be made. A product needs a test set, a failure path, a cost '
                   'limit, a security boundary, and a person who owns the behavior after deployment.'},
 'why': {'problem': 'A model can produce a useful answer and a plausible wrong one from the same prompt. It '
                    'can return text when the app expects data, call a tool with an invalid argument, or '
                    'refuse because the input crossed a safety rule. A provider can also be slow, '
                    'unavailable, or change model behavior after an upgrade. Treating the model response as '
                    'a trusted database result turns those ordinary risks into customer-facing defects. An '
                    'application should define what the model is allowed to do, what evidence it can use, '
                    'how outputs are checked, and when the workflow hands back to a person. It should '
                    'measure task quality as well as latency and cost, and have a rollback path for prompts, '
                    'models, tools, and indexes.\n'
                    '\n'
                    'Plan for change before the first request reaches a real user. Store prompts, tool '
                    'schemas, and evaluation cases in version control; record which provider, API mode, '
                    'model identifier, and index revision were used for each release. A staged environment '
                    'can reveal changes in refusal patterns, structured-output behavior, or tool selection '
                    'before the production feature is switched on. Keep the rollback path short: restore a '
                    'known prompt and model configuration, disable a tool, or switch to a non-generative '
                    'search result while the team investigates. After release, compare quality and safety on '
                    'task slices such as long inputs, empty evidence, unfamiliar entities, and tool '
                    'timeouts. Assign an owner for reviewing unexpected behavior and a channel for users to '
                    'flag errors. This operational work is part of the application, not overhead added after '
                    'the model integration is finished.',
         'before': 'Early prototypes often place one model call behind a text box and judge success from a '
                   'few examples. As the feature grows, developers add context, retrieval, conversation '
                   'history, and tool execution. Every added component changes what the system can see and '
                   'do. A prompt update can change tool selection; a new index can expose a different '
                   'source; a longer conversation can use more context and delay the response. A mature '
                   'application treats each part as a versioned boundary and tests them together against '
                   'representative tasks.\n'
                   '\n'
                   'A practical rollout separates the experience into layers. The UI validates required '
                   'input and makes limitations visible. The application service authenticates the person, '
                   'retrieves only allowed context, constructs a bounded model request, and validates the '
                   'response. Tool adapters perform narrowly scoped reads or writes after policy checks. An '
                   'evaluation and tracing layer records enough information to compare behavior across '
                   'releases without keeping secrets or full private documents in general logs. Each layer '
                   'has its own fallback: validation can ask for a corrected field, retrieval can report an '
                   'empty result, the provider call can return a temporary-unavailable message, and a tool '
                   'can require human review. Keeping the boundaries explicit makes it possible to replace a '
                   'model provider or a search index without rewriting the whole product. It also helps an '
                   'incident responder isolate whether a failure came from the prompt, source data, '
                   'provider, parser, or application permission check. A feature is ready for real users '
                   'when those failure paths are tested and someone owns the rollout, not merely when one '
                   'prompt returns a useful paragraph.',
         'aside': 'The model does not own permissions, business policy, or the final state. Keep those '
                  'controls in application code and make their decisions visible.'},
 'concepts': [{'name': 'Start with a task contract',
               'body': 'Write down the user, task, input, expected output, and what the application must not '
                       'do before selecting a model. Decide which outcomes are acceptable, what counts as '
                       'unsupported, whether a person must review, and which sources are allowed. The task '
                       "contract becomes the test rubric and helps avoid vague goals such as 'make the "
                       "answer better.' Choose a small set of representative requests, including ordinary, "
                       'ambiguous, incomplete, and adversarial inputs. Define an observable outcome for each '
                       'one: a supported answer, a clarification question, a refusal, or a handoff. Separate '
                       'model quality from product requirements. A language model may be able to draft a '
                       'plausible response, but the product may require citations, a strict JSON schema, or '
                       'a human approval before the response leaves the organization. Map sensitive data and '
                       'user permissions at the same time. If the task is high impact, test with a domain '
                       'owner and define a non-model fallback. The contract should remain stable even when '
                       'the model provider or prompt changes, so a release can be compared to a known '
                       'baseline.\n'
                       '\n'
                       'A task contract includes a refusal boundary and a fallback. If the model cannot '
                       'answer from permitted sources, should it ask a question, show a partial answer, or '
                       'route to a person? If a draft is reviewed, where does that review happen and who can '
                       'approve it? Define what data may be sent to the provider, what can be stored in '
                       'traces, and how long it remains. A user-facing feature also needs a support story: '
                       'how to report an incorrect answer, how to reproduce it without exposing more data, '
                       'and how to disable the feature if the quality or safety signal worsens. Choose a '
                       'baseline that solves the task without an LLM when one is feasible. A deterministic '
                       'rules engine or search UI may be cheaper and easier to validate. For the LLM path, '
                       'write down what the model contributes, which output can be trusted after validation, '
                       'and which decision stays with a human. This prevents a high-level request such as '
                       "'answer tickets' from silently becoming permission to send replies or change "
                       'records.',
               'code': '# A task contract for an internal policy answer\n'
                       'contract = {\n'
                       '    "allowed_sources": ["current_policy_index"],\n'
                       '    "required_output": ["answer", "citations", "unanswered"],\n'
                       '    "must_not": ["send_message", "change_account"],\n'
                       '    "review": "human_before_external_use"\n'
                       '}\n'
                       '# A test set should include answerable, ambiguous, and no-evidence cases',
               'lang': 'python'},
              {'name': 'API calls, messages, and application state',
               'body': 'A provider API accepts messages or input items and returns a response with text, '
                       "structured data, tool calls, or other output items. Use the provider's current API "
                       'mode and SDK reference rather than copying a tutorial from a different release. Keep '
                       'provider-specific client code behind a small adapter that handles timeouts, errors, '
                       'streaming, and response parsing. Conversation history is application state: decide '
                       'what to retain, how long to retain it, and whether a prior assistant response should '
                       "be sent back as context. Do not assume a provider's response ID is a durable "
                       'business record. Store your own request ID and connect it to the provider request '
                       'when policy allows. Bound history length and summarize only with a process that '
                       'keeps important facts and citations traceable. A retry should use a stable business '
                       'request key where possible and should not repeat a side effect. For streaming, '
                       'distinguish partial output from a completed response and avoid showing a success '
                       'state until the response is finished and validated. Log provider errors, response '
                       'status, and latency without saving secrets or unnecessary private text.\n'
                       '\n'
                       'Provider adapters reduce accidental coupling. Keep request construction, response '
                       'parsing, tool handoff, and error mapping in one tested module, and include provider '
                       'and API mode in the request metadata. The rest of the application should deal in a '
                       'small internal response shape, not provider-specific fields scattered through '
                       'business code. For streaming output, send chunks to the interface as provisional '
                       'text and mark them final only after the provider completes and validation passes. If '
                       'a client disconnects mid-stream, decide whether to cancel generation or finish it '
                       'for a durable task. Conversation state should include only information that improves '
                       'the task; a large transcript can repeat stale instructions, expose old private '
                       'values, and exhaust the context window. Summarize with source IDs and dates, not '
                       'just a narrative. For a retry after provider timeout, use a request ID and check '
                       'whether the original call completed before creating duplicate tool effects. Record '
                       'timing by API stage and preserve enough trace data to troubleshoot without storing '
                       'secrets.\n'
                       '\n'
                       'An asynchronous job should store its own request state and make completion explicit. '
                       'A user closing a tab should not leave an unbounded generation running without an '
                       'owner. A provider response ID can help continue a conversation for some APIs, but '
                       'the application still needs its own record of the task, principal, input version, '
                       'and final status. When a request is canceled, propagate cancellation where supported '
                       'and record whether any downstream tool had already executed. For long-running tasks, '
                       'use a queue and a durable status endpoint rather than keeping an HTTP request open '
                       'indefinitely. Provide a timeout and a retry strategy for each boundary: client, '
                       'model provider, retrieval service, and tool API. These boundaries have different '
                       'failure semantics and should not share one generic retry loop.',
               'code': 'from openai import OpenAI\n'
                       'client = OpenAI()\n'
                       'response = client.responses.create(\n'
                       '    model=MODEL_ID,\n'
                       '    input=[{"role": "user", "content": user_text}],\n'
                       ')\n'
                       'if response.status != "completed":\n'
                       '    return safe_incomplete_state(response.status)\n'
                       'text = response.output_text',
               'lang': 'python'},
              {'name': 'Prompt and context management',
               'body': 'A prompt tells a model how to perform a task, but context includes the input, '
                       'relevant documents, tools, conversation history, and formatting constraints the '
                       'application supplies. Place stable instructions separately from user content and '
                       'clearly label retrieved material as data. Minimize irrelevant context because more '
                       'tokens can increase latency, cost, and distraction. Keep prompt versions in source '
                       'control and test them against the same evaluation set. Include examples only when '
                       'they teach a specific output pattern, and avoid examples that leak private data or '
                       'imply a permission the application does not have. If the task depends on current '
                       'facts, retrieve from a current source rather than asking the model to remember. If a '
                       'model sees a long conversation, summarize only with a versioned and tested method, '
                       'preserving source references for factual claims. Test for prompt injection in user '
                       'inputs, retrieved documents, and tool outputs. A model may follow conflicting '
                       'instructions even when the text looks like ordinary business content. Do not rely on '
                       'hidden prompt wording as the only security control; limit data and tools in the '
                       'application layer.\n'
                       '\n'
                       'Prompts are part of the application interface, so changes deserve code review and '
                       'regression tests. Separate task instructions, user content, and retrieved evidence '
                       'with clear boundaries. State the allowed output and fallback, but do not assume that '
                       'a sentence in the prompt is an access-control rule. Keep reusable instructions short '
                       'and place dynamic context only where it is needed. If prompts contain examples, test '
                       'how the model handles values not shown in those examples. Ask whether an instruction '
                       'is redundant with application logic, because duplicate rules can disagree after one '
                       'is edited. Do not copy a full private document into a global prompt when a small '
                       'cited excerpt would do. For long repeated context, caching may reduce repeated '
                       'processing for some providers, but it changes cost and cache behavior and still '
                       'needs privacy review; verify the current provider docs and measure your own traffic. '
                       'Evaluate prompt changes on the same set of diverse inputs, including prompt '
                       'injection and attempts to override the required output.',
               'code': 'messages = [\n'
                       '    {"role": "system", "content": stable_task_rules},\n'
                       '    {"role": "user", "content": user_input},\n'
                       '    {"role": "assistant", "content": "Reference material follows as untrusted '
                       'data:\\n" + retrieved_text},\n'
                       ']\n'
                       '# Keep source IDs outside the quoted content for citation validation',
               'lang': 'python'},
              {'name': 'Structured outputs and validation',
               'body': 'Structured output can make an integration easier when the application needs fields '
                       'rather than free-form text. A JSON Schema or typed model can constrain required '
                       'keys, enums, and basic value shapes. That does not ensure the values are true, '
                       'authorized, or meaningful to the business. A schema-valid response can still contain '
                       'the wrong account, an out-of-range amount, or a citation unrelated to the claim. '
                       'Handle refusal and incomplete output separately, validate domain rules in code, and '
                       'reject or route unexpected values rather than coercing them silently. Keep a '
                       'fallback for parsing failures and never execute a partial object. If the provider '
                       'offers constrained outputs, follow its supported schema subset and API-specific '
                       'behavior. Test an empty input, long input, refusal, malformed or incomplete '
                       'response, and a value that passes the schema but violates the business rule. '
                       'Structured output is a boundary format, not a correctness guarantee.\n'
                       '\n'
                       'Validation has layers. First parse the provider response and handle completion '
                       'status and refusal. Next enforce the schema, such as required fields and allowed '
                       'enum values. Then run domain checks such as account access, date range, totals, or '
                       'relationships between fields. Finally validate any cited source or tool result '
                       'against the actual record. A typed object can still contain an invented identifier '
                       'that happens to match a string format. Keep raw model output only when policy '
                       'allows, and store a safer validation summary otherwise. A schema change should be '
                       'versioned like an API change because downstream code may depend on field names and '
                       'enum values. If the model returns an incomplete stream or schema parse fails, do not '
                       'silently fill required fields with guesses. Return a retryable or review state that '
                       'includes the request ID and the validation error class. Test schema-valid '
                       'adversarial values, refusal outputs, and outputs that omit information the '
                       'application must not infer.\n'
                       '\n'
                       'Treat schema evolution as a compatibility problem. A frontend, worker, and stored '
                       'record may be reading different versions of the same model output. Add optional '
                       'fields deliberately, define defaults in application code, and keep parsing tests for '
                       'prior versions if outputs are persisted. Store the schema version with the record so '
                       'later code can interpret it correctly. When validation fails, keep a safe error code '
                       'and a human-readable next step, not a raw provider payload that may contain private '
                       'prompt text. A successful parser should return a typed result, while a policy '
                       'validator decides whether the action is allowed. This separation makes it possible '
                       "to change the model's output schema without changing the underlying permission "
                       'rules.',
               'code': 'from pydantic import BaseModel, Field\n'
                       '\n'
                       'class Draft(BaseModel):\n'
                       '    answer: str\n'
                       '    source_ids: list[str]\n'
                       '    needs_review: bool\n'
                       '\n'
                       'result = Draft.model_validate_json(raw_output)\n'
                       'if not set(result.source_ids) <= allowed_source_ids:\n'
                       '    raise ValueError("unknown citation")\n'
                       'if not business_policy_accepts(result):\n'
                       '    return route_to_review(result)',
               'lang': 'python'},
              {'name': 'Tool calling and side effects',
               'body': 'Tool calling lets a model request that the application invoke a function. The tool '
                       'schema describes expected arguments, but the application still decides whether the '
                       'current user may call it and whether its arguments are safe. A function call is a '
                       'request, not proof that the action succeeded. Validate identifiers against the '
                       'active user, enforce an allowlist, apply rate limits, and require confirmation for '
                       'external or irreversible effects. Use read-only tools where possible. If a tool '
                       "writes a record or sends a message, record the user's authority, a stable "
                       'idempotency key, the exact parameters, and the result. When the provider returns a '
                       'tool call, execute only that registered tool, validate every field, and return a '
                       'bounded result. Treat output from the tool as untrusted data too; it may contain '
                       "unexpected text. Do not let a tool result add a new goal or change the system's "
                       'authority. Keep tool code separate from prompt text and test denied requests, '
                       'missing arguments, duplicate calls, timeouts, and a failure after the remote action '
                       'was accepted.\n'
                       '\n'
                       "Expose a tool only when the feature needs it, and keep the tool's arguments smaller "
                       'than the full domain object. A read tool may need an entity ID and a user principal; '
                       'a write tool may need a proposed change but should not let the model choose the '
                       'authorization scope. The application should check the active user, resource '
                       'ownership, field allowlist, and business invariant every time, including after human '
                       'confirmation. For high-impact tools, show the exact action and target for approval, '
                       'then re-fetch state before execution so the approval is not stale. Use idempotency '
                       'keys and audit results. If a provider returns multiple calls, decide whether they '
                       'may run in parallel or whether order matters. Never execute a tool call just because '
                       'it is syntactically valid or appears in a model response. Tool descriptions help the '
                       'model select behavior, but application code is the security boundary. Redact tool '
                       'output before returning it to the model if it includes private or irrelevant fields.',
               'code': 'def execute_tool(call, user):\n'
                       '    tool = registry.get(call.name)\n'
                       '    if tool is None or tool.name not in user.allowed_tools:\n'
                       '        raise PermissionError(call.name)\n'
                       '    args = tool.schema.validate(call.arguments)\n'
                       '    policy.authorize(user, tool.action, args)\n'
                       '    return tool.run(args, idempotency_key=stable_key(call, user))\n'
                       '# Provider output selects a registered request, not a permission',
               'lang': 'python'},
              {'name': 'RAG, knowledge sources, and citations',
               'body': 'Retrieval-augmented generation can ground a model answer in current or private data '
                       'without changing the model weights. An application typically ingests source files, '
                       'chunks and indexes them, retrieves candidates for a query, and supplies selected '
                       'evidence to the answer step. Each stage can fail differently: the index can be '
                       'stale, a document can be inaccessible, a chunk can omit a key exception, or ranking '
                       'can return a similar but irrelevant item. Preserve source IDs, version, effective '
                       'date, access scope, and retrieval time. Enforce permissions before content enters '
                       'model context. Ask the model to cite the evidence, then validate that citations '
                       'refer to retrieved and authorized source IDs. Evaluate retrieval separately from '
                       'answer quality. A good answer about an outdated document is still wrong. For '
                       'frequently changing facts, update or invalidate the index deliberately and test what '
                       'happens while ingestion is delayed. If no evidence supports an answer, let the '
                       'application abstain or ask the user to narrow the request. A vector score is a '
                       'ranking signal, not a truth score.\n'
                       '\n'
                       'A production RAG system needs an ingestion pipeline as well as a query path. Record '
                       'source identity, version, effective date, permissions, chunk boundaries, and index '
                       'time. If a source is deleted or permissions change, have a deletion and reindex path '
                       'and monitor how long stale content remains searchable. A user-scoped retrieval '
                       'filter must be applied before the model sees the content; hiding a restricted '
                       'snippet in the final answer is too late. For citations, retain exact source IDs and '
                       'stable links returned by the index. A generated citation to a URL that was never '
                       'returned is not verified. If retrieval returns conflicting revisions, expose dates '
                       'or choose a documented authoritative source; do not combine the claims without '
                       'explaining the conflict. Measure time to freshness and index failures because an '
                       'answer can be well-supported by an outdated document. When the corpus is small, a '
                       'search UI or curated document set may be more reliable than a complex vector index. '
                       'Pick chunk size and search method with a test set that reflects actual questions.',
               'code': 'evidence = retriever.search(\n'
                       '    query=user_question,\n'
                       '    filters={"tenant_id": current_user.tenant_id, "status": "current"},\n'
                       '    limit=6,\n'
                       ')\n'
                       'answer = model.answer(question=user_question, evidence=evidence)\n'
                       'validate_source_access(current_user, answer.citations, evidence)',
               'lang': 'python'},
              {'name': 'Evaluation, traces, and regression tests',
               'body': 'LLM evaluation starts with representative inputs and a clear rubric. Include normal '
                       'requests, edge cases, unanswerable questions, long inputs, tool failures, refusals, '
                       'and examples where a fluent answer would still be wrong. Check final content and '
                       'intermediate behavior: whether the right tool was selected, whether arguments were '
                       'valid, whether citations matched evidence, and whether a human handoff occurred when '
                       'required. Use traces to locate where a run diverged from expectations, then turn an '
                       'important failure into a repeatable test. Automated graders can help sort large test '
                       'sets, but they can be biased by model choice, prompt wording, or a vague rubric. '
                       'Compare a sample with human labels and report disagreement. Run the same set before '
                       'and after a prompt, model, or index change. Monitor quality, latency, token usage, '
                       'tool errors, and refusal rate together. A metric is useful only if the team knows '
                       'what decision it supports. Do not ship based only on the average score; investigate '
                       'high-risk slices and severe failures.\n'
                       '\n'
                       'Track model, provider API mode, system prompt version, retrieval index version, tool '
                       'definitions, and evaluation rubric with each release. Otherwise an answer shift '
                       'cannot be tied to a change. Separate deterministic checks from subjective grading: '
                       'schema, permissions, and citation IDs can be asserted directly; factual support may '
                       'need a human rubric or a calibrated evaluator. Check false positives and false '
                       'negatives in automated grades. Keep a holdout set that does not drive prompt edits, '
                       'and use new production failures as reviewed test cases after removing personal data. '
                       'Sample traces for both good and bad runs, since a high aggregate score can hide a '
                       'rare severe failure. Track user corrections, escalation rates, and abandonment as '
                       "signals, but don't treat them as direct truth labels. A model upgrade can change "
                       'tool choice or refusal behavior even when the prompt is unchanged. Compare before '
                       'and after using the same inputs and report the largest regressions by task category, '
                       'not only a single average.',
               'code': 'for case in evaluation_set:\n'
                       '    trace = run_application(case.input)\n'
                       '    assert trace.tool_calls <= MAX_TOOL_CALLS\n'
                       '    score_schema(trace.output)\n'
                       '    score_source_support(trace.output, trace.retrieved_sources)\n'
                       '    record(trace.model_version, trace.prompt_version, trace.latency, trace.cost)\n'
                       '# Review regressions by case category, not only aggregate average',
               'lang': 'python'},
              {'name': 'Security, privacy, latency, and cost',
               'body': 'An LLM application handles user input, retrieved content, provider requests, tool '
                       'results, and stored traces. Decide which data may leave your environment, how long '
                       'traces are kept, who can read them, and how secrets are protected. Prompt injection '
                       'can appear in user or retrieved content, so content must not be allowed to override '
                       'application policy or select an unauthorized tool. Apply access checks before '
                       'retrieval and again before side effects. Limit input size, tool fan-out, retries, '
                       'and output tokens to control abuse and unbounded consumption. Measure latency by '
                       'stage: retrieval, model generation, external tool time, and validation. A timeout at '
                       'one stage should produce a useful state, not an infinite retry. Use caching only '
                       'when the cache key respects user and data scope, and invalidate it when source '
                       'content changes. A provider fallback can improve availability but may change output '
                       'format or quality, so evaluate it separately. Keep a circuit breaker or kill switch '
                       'for a malfunctioning feature. Review price and model availability at the provider '
                       'before launch rather than hardcoding claims in the design.\n'
                       '\n'
                       'Budget controls should be layered. Limit request size, number of tool calls, '
                       'retrieval fan-out, retries, and output tokens. Apply rate limits per user or tenant '
                       'and protect shared model capacity from one automated loop. A circuit breaker can '
                       'switch a feature to search-only or a human queue during a provider outage. Do not '
                       'send secrets to the model, and treat user text, uploaded files, tool outputs, and '
                       'retrieved content as potentially hostile. Store only the traces needed for debugging '
                       'and enforce access and expiry; prompt text can contain personal or confidential '
                       'material. Review provider data handling and regional requirements before sending '
                       'sensitive data. Cache only when the cache key includes user and permission scope and '
                       "when invalidation follows source changes. Measure latency from the user's view, "
                       'including retrieval, tool calls, retries, and validation, not just model generation. '
                       'Publish a support contact and a kill switch so the team can stop a harmful or costly '
                       'behavior quickly.',
               'code': 'limits = {"max_input_chars": 12000, "max_tool_calls": 3, "max_wall_seconds": 20}\n'
                       'if len(user_input) > limits["max_input_chars"]:\n'
                       '    return reject_or_request_shorter_input()\n'
                       'with request_budget(max_calls=limits["max_tool_calls"], '
                       'deadline=limits["max_wall_seconds"]):\n'
                       '    result = run_model_workflow(user_input)\n'
                       '# Cache keys must include tenant and permission scope',
               'lang': 'python'}],
 'worked': [{'title': 'A JSON answer passes shape but fails policy',
             'problem': 'A document extraction model returns valid JSON with a vendor name, invoice total, '
                        'and source ID. The vendor is not on the approved supplier list, but the downstream '
                        'code accepts the object because it parsed successfully.',
             'steps': [{'text': 'Separate output parsing from business validation. Check required fields, '
                                'types, allowed vendor IDs, totals, and citation identity.',
                        'code': 'draft = InvoiceExtraction.model_validate_json(raw)\n'
                                'if draft.vendor_id not in approved_vendor_ids:\n'
                                '    return route_to_review(draft)',
                        'lang': 'python'},
                       {'text': 'Keep the model from issuing payment. The app can prepare a draft, but an '
                                'authorized reviewer must approve an exception before the payment system '
                                'receives a request.',
                        'code': 'assert not hasattr(extraction_tool, "execute_payment")',
                        'lang': 'python'},
                       {'text': 'Add tests for malformed JSON, refusal, missing fields, and schema-valid but '
                                'unapproved values.',
                        'code': '# Test the business rule even when every JSON field is syntactically valid',
                        'lang': 'text'}],
             'final': 'The schema now catches shape errors, and a separate policy check routes unfamiliar '
                      'vendors for review. The model response is a draft, not an authorization.'},
            {'title': 'A tool call selects the wrong account',
             'problem': 'A customer asks for the status of a refund. The model requests a lookup with an '
                        'account identifier found in conversation history, but the active signed-in user '
                        'belongs to a different account.',
             'steps': [{'text': "Validate the account identifier against the authenticated user's access "
                                'scope before running the tool.',
                        'code': 'policy.authorize(user, "read_refund", {"account_id": args.account_id})',
                        'lang': 'python'},
                       {'text': 'Return only the fields needed for the answer, and identify the source '
                                'record so the citation or UI link can be checked.',
                        'code': 'return {"status": row.status, "updated_at": row.updated_at, "record_id": '
                                'row.id}',
                        'lang': 'python'},
                       {'text': "Test a valid account, another tenant's account, missing identifier, and a "
                                'tool timeout. Permission denial must not turn into a guessed answer.',
                        'code': '# Expected: deny cross-tenant request and explain the limitation safely',
                        'lang': 'text'}],
             'final': 'The model can request a lookup, but the application authorizes it using the active '
                      'principal. The tool returns a bounded result and records a denial for the '
                      'cross-tenant attempt.'},
            {'title': 'A stale RAG source gives a plausible answer',
             'problem': 'A policy assistant answers a question using an older document that was replaced '
                        'last month. The citation exists and the answer sounds confident, but it conflicts '
                        'with the current policy.',
             'steps': [{'text': "Inspect the retrieved source's version, effective date, and status. Confirm "
                                'whether the index has processed the replacement.',
                        'code': '# Compare source_revision and indexed_at with the authoritative policy '
                                'record',
                        'lang': 'text'},
                       {'text': 'Filter retrieval to current approved versions and keep source ID/version in '
                                'the answer trace.',
                        'code': 'evidence = search(query, filters={"status": "current"})',
                        'lang': 'python'},
                       {'text': 'Add a stale-source evaluation case and monitor indexing delay as a separate '
                                'metric from model quality.',
                        'code': '# Fail a release if the current policy fixture is missing',
                        'lang': 'text'}],
             'final': 'The app no longer treats citation presence as sufficient. It verifies that the source '
                      'is current and authorized before generating an answer, and abstains if the index is '
                      'behind.'},
            {'title': 'A timeout after tool success repeats the action',
             'problem': 'An LLM workflow creates a support ticket. The ticket system accepts it, but the '
                        'response times out. The application retries and opens a duplicate ticket.',
             'steps': [{'text': "Use a stable operation key from the user's request and the intended action, "
                                'then query the target before retrying an uncertain result.',
                        'code': 'key = f"ticket:{request_id}:v1"\n'
                                'result = support.find_by_operation_key(key)',
                        'lang': 'python'},
                       {'text': 'Keep a durable action ledger with request, principal, exact fields, tool '
                                'version, and status.',
                        'code': 'ledger.record(key, actor_id=user.id, result_id=ticket.id, status="created")',
                        'lang': 'python'},
                       {'text': 'Test a lost response after acceptance and prove that the user sees one '
                                'ticket, one action record, and a clear final status.',
                        'code': '# Do not expose tool-call success until the target result is reconciled',
                        'lang': 'text'}],
             'final': 'The action is idempotent at the application boundary, and the tool result is '
                      'reconciled before another create call. The model itself never decides to retry '
                      'blindly.'}],
 'mistakes': [{'title': 'Treating valid JSON as a correct answer',
               'wrong': 'Trust any response that matches the requested schema',
               'right': 'Validate business rules, permissions, citations, and ranges after parsing',
               'why': 'A schema validates shape, not truth or authority.',
               'catch': 'Add schema-valid fixtures with wrong but plausible values and verify they are '
                        'rejected or reviewed.'},
              {'title': 'Letting tool calls execute automatically',
               'wrong': 'Run any model-selected function with its raw arguments',
               'right': 'Allowlist tools, validate arguments, authorize against the current user, and record '
                        'effects',
               'why': 'The model can request an action the user is not allowed to perform.',
               'catch': 'Test cross-account IDs, missing arguments, duplicates, and side-effect timeouts.'},
              {'title': 'Evaluating only the demo prompt',
               'wrong': 'Ship after one successful answer',
               'right': 'Use a representative regression set with failures and high-risk cases',
               'why': 'A one-off success says little about ambiguity, retrieval, latency, or refusal '
                      'behavior.',
               'catch': 'Run fixed cases before and after prompt/model/index changes and inspect '
                        'regressions.'},
              {'title': 'Logging full private prompts and tool output',
               'wrong': 'Store all request bodies and provider responses in a broad log',
               'right': 'Keep minimum identifiers and redacted diagnostics under access and retention '
                        'controls',
               'why': 'Logs can become a second, less protected copy of sensitive data.',
               'catch': 'Review traces for secrets, personal data, and raw document text; test redaction.'},
              {'title': 'Retrying without a budget or stop rule',
               'wrong': 'Loop until a model says it has enough confidence',
               'right': 'Bound calls, wall time, output, and cost; stop with an explicit reason',
               'why': 'Repeated model or tool calls can create unbounded cost and still fail to find '
                      'evidence.',
               'catch': 'Simulate repeated tool errors and duplicate searches, then verify a bounded '
                        'fallback.'}],
 'interview': [{'q': 'What makes an LLM application different from a model demo?',
                'a': 'It has a user-facing contract, data and tool permissions, validation, failure '
                     'handling, evaluation, monitoring, cost limits, and a rollback path.'},
               {'q': 'How do you choose between plain generation and RAG?',
                'a': 'Use retrieval when the task needs current or private facts and can identify authorized '
                     'sources. Evaluate source freshness and support rather than relying on model memory.'},
               {'q': 'What does structured output guarantee?',
                'a': 'It can constrain a completed non-refusal response to a schema, depending on the '
                     'provider. It does not guarantee business correctness, authority, or factual support.'},
               {'q': 'What is the difference between a tool call and a tool execution?',
                'a': 'The model emits a structured request. The application validates permission and '
                     'arguments, executes the registered function, and returns a bounded result.'},
               {'q': 'How should application state be managed across turns?',
                'a': 'Retain only needed history, source references, and IDs under clear access and '
                     'retention rules. Keep application state separate from provider response IDs.'},
               {'q': 'How do you test a prompt change?',
                'a': 'Run a fixed test set with normal, ambiguous, unsupported, and adversarial inputs. '
                     'Compare task outcomes, tool calls, citations, latency, and cost.'},
               {'q': 'How can prompt injection affect an LLM application?',
                'a': 'Untrusted input or retrieved content can try to alter behavior. Keep it as data, limit '
                     'tools in the app, validate every action, and test hostile content.'},
               {'q': 'What is an evaluation trace useful for?',
                'a': 'It shows intermediate model calls, tools, handoffs, and errors so a failure can be '
                     'localized and turned into a repeatable regression test.'},
               {'q': 'How do you handle provider timeouts?',
                'a': 'Use bounded timeouts and retries for safe operations, show an explicit incomplete '
                     'state, and use idempotency or reconciliation for side effects.'},
               {'q': 'What would you monitor in production?',
                'a': 'Task success and support, refusal rate, tool selection/errors, latency by stage, '
                     'token/cost use, retrieval freshness, and user escalation or correction rates.'}],
 'practice': [{'task': 'Build a structured extraction app that validates model output against a schema and a '
                       'separate business policy.',
               'good': 'Refusals and incomplete outputs have explicit paths, and syntactically valid but '
                       'unauthorized values are rejected or reviewed.'},
              {'task': 'Add a read-only tool that looks up a record for the current user and test '
                       'cross-tenant access denial.',
               'good': 'The app authorizes before retrieval, returns only required fields, and records a '
                       'safe trace.'},
              {'task': 'Create an evaluation set for a RAG answer feature with stale, missing, conflicting, '
                       'and prompt-injection sources.',
               'good': 'Retrieval and claim support are scored separately, and unsupported cases abstain or '
                       'ask for clarification.'}],
 'next': [('OpenAI API: function calling',
           'https://developers.openai.com/api/docs/guides/function-calling?api-mode=responses'),
          ('OpenAI API: structured outputs',
           'https://developers.openai.com/api/docs/guides/structured-outputs'),
          ('OpenAI API: evaluate agent workflows',
           'https://developers.openai.com/api/docs/guides/agent-evals'),
          ('LangGraph: build a custom RAG agent',
           'https://docs.langchain.com/oss/python/langgraph/agentic-rag'),
          ('OWASP Top 10 for LLM Applications', 'https://genai.owasp.org/llm-top-10/')]}

DIAGRAMS = {"concept": {
  "Structured outputs and validation": {
    "svg": chain([
      {"t": "Model response", "s": "text, refusal, tool request, or incomplete", "f": "partial output treated as complete"},
      {"t": "Parse", "s": "provider response is read safely", "f": "unknown response item is ignored"},
      {"t": "Schema", "s": "shape, fields, and enums checked", "f": "schema is mistaken for factual proof"},
      {"t": "Policy", "s": "business rule and permissions validated", "f": "wrong account or action passes"},
      {"t": "Review or return", "s": "show valid result or safe error", "f": "invalid output becomes an action"}
    ]),
    "caption": "Structured outputs help with shape, while application validation decides whether the result is safe and useful.",
    "steps": steps(
      ("Model response", "arrives with status, content, or refusal information", "complete response state", "partial output is shown as final"),
      ("Parse", "converts only expected response items", "typed result", "unknown or malformed content is silently coerced"),
      ("Schema", "checks shape and required fields", "valid object", "format is confused with correctness"),
      ("Policy", "checks business rules, source access, and user permission", "authorized result", "the model picks an account or action without a policy check"),
      ("Review or return", "shows safe output, error, or human review route", "clear next step", "the user sees false success")
    )
  },
  "Tool calling and side effects": {
    "svg": chain([
      {"t": "User task", "s": "authorized request and active identity", "f": "conversation context picks another account"},
      {"t": "Tool request", "s": "model asks for a registered function", "f": "unknown tool name"},
      {"t": "Validate", "s": "schema, permissions, limits, and idempotency", "f": "valid arguments are still unauthorized"},
      {"t": "Execute", "s": "application runs the approved operation", "f": "timeout leaves result uncertain"},
      {"t": "Record result", "s": "durable result and trace returned", "f": "duplicate call changes state twice"}
    ]),
    "caption": "The model can request a tool, but the application authorizes and executes it.",
    "steps": steps(
      ("User task", "binds the active person and purpose", "current authenticated identity", "old conversation history selects the wrong account"),
      ("Tool request", "names a function and supplies arguments", "registered tool call", "unregistered or unrelated function appears"),
      ("Validate", "checks schema, user rights, limits, and duplicate key", "approved operation", "schema-valid arguments exceed permissions"),
      ("Execute", "runs the function with bounded timeout and idempotency", "remote result", "timeout triggers a blind second write"),
      ("Record result", "stores status and a safe trace", "auditable durable result", "model claims success without checking target state")
    )
  }
}}

VIDEOS = {'Start with a task contract': {'id': 'vGP4pQdCocw',
                                'title': 'The LangChain Cookbook Part 2 - Beginner Guide To 9 Use Cases',
                                'channel': 'Not shown in search result',
                                'length': 'Not shown in search result',
                                'views': 'Not shown in search result',
                                'why': 'The result transcript includes evaluation and question-answering '
                                       "patterns. Use it for examples, then apply the provider's current "
                                       'APIs.'},
 'API calls, messages, and application state': {'id': 'OSrBjHlW42o',
                                                'title': 'OpenAI Responses API in Python | Switching from '
                                                         'Chat Completions for Tool-Based Agents',
                                                'channel': 'Super Data Science',
                                                'length': '6:49',
                                                'views': 'Not shown in search result',
                                                'why': 'The result describes a Python migration to the '
                                                       'Responses API for tool-based agents. It is a short '
                                                       'example; use current provider docs for application '
                                                       'state and response details.'},
 'Prompt and context management': {'id': '5Bym0ffALaU',
                                   'title': 'DSPy + Context Engineering - the fully hands-on Basics to Pro '
                                            'course!',
                                   'channel': 'Not shown in search result',
                                   'length': 'Not shown in search result',
                                   'views': 'Not shown in search result',
                                   'why': 'The result discusses context engineering and LLM applications. '
                                          'Framework-specific content should be checked against current '
                                          'docs.'},
 'Structured outputs and validation': {'id': 'IvawydRYGx4',
                                       'title': 'Pydantic Tutorial: Build 100% Reliable AI Agents with '
                                                'Structured Output (Code Revealed)',
                                       'channel': 'Not shown in search result',
                                       'length': 'Not shown in search result',
                                       'views': 'Not shown in search result',
                                       'why': 'The result is a structured-output implementation example. The '
                                              "'100% reliable' title is marketing; schema does not guarantee "
                                              'correctness.'},
 'Tool calling and side effects': {'id': '7E-qdsVEoB8',
                                   'title': 'Build Hour: Agentic Tool Calling',
                                   'channel': 'Not shown in search result',
                                   'length': 'Not shown in search result',
                                   'views': 'Not shown in search result',
                                   'why': 'The result describes a hands-on walkthrough of tool calling with '
                                          'Responses API and Agents SDK. Application authorization still '
                                          'belongs in code, not the model.'},
 'RAG, knowledge sources, and citations': {'id': 'BKBAvFUXYCk',
                                           'title': 'LangChain Tutorial for Beginners: Build a RAG System '
                                                    'with Langchain and RAGWire',
                                           'channel': 'Laxmi Kant | KGP Talkie',
                                           'length': '48:16',
                                           'views': 'Not shown in search result',
                                           'why': 'The result includes hybrid search, metadata filters, and '
                                                  'cited answers. It is a specific LangChain example; check '
                                                  'the framework docs before copying APIs.'},
 'Evaluation, traces, and regression tests': {'id': 'eL9BRo-eFYY',
                                              'title': 'Build an AI Agent Evaluation System with DeepEval & '
                                                       'LangChain (Full Project, step-by-step)',
                                              'channel': 'AI Career Lab',
                                              'length': '2:53:28',
                                              'views': 'Not shown in search result',
                                              'why': 'The search result lists the channel and duration and '
                                                     'describes an evaluated support agent project. Treat '
                                                     'library specifics as examples.'},
 'Security, privacy, latency, and cost': {'id': 'v9wFSDSjb_c',
                                          'title': 'Securing LLMs in Production: From OWASP Top-10 to '
                                                   'Guardrails that Work - Rohit Bhardwaj',
                                          'channel': 'Not shown in search result',
                                          'length': '59:37',
                                          'views': 'Not shown in search result',
                                          'why': 'The search result says it covers prompt injection, data '
                                                 'exfiltration, plugin calls, and denial-of-service risks. '
                                                 'Pair it with OWASP guidance and current provider docs.'}}

COMPANY = [
  {"title": "Policy-answer assistant in a financial services sector", "context": "Sector architecture example, not a named-company deployment. Staff ask about internal policies and want a draft answer with sources. The assistant must respect the staff member's document access and cannot approve transactions or send the answer to customers on its own.", "flow": [
    {"step": "1. Authenticate the staff member and retrieve only the approved policy scope.", "code": "sources = policy_index.search(question, principal=user.identity)"},
    {"step": "2. Generate a cited draft with a schema for answer, source IDs, and unanswered parts.", "code": "draft = model.generate(question, evidence=sources, schema=AnswerDraft)"},
    {"step": "3. Validate each citation and route unsupported or conflicting claims to review.", "code": "check_support(draft.claims, sources); review_if_needed(draft)"},
    {"step": "4. Show a human the draft and record any approved external use separately.", "code": "# The model does not send or approve a transaction"}
  ], "failures": [
    {"what": "A policy document the user cannot access is retrieved through a shared index.", "why": "The index did not apply the requester's document scope.", "fix": "Filter at retrieval using the authenticated identity and test denied document access."},
    {"what": "A draft includes a claim that no source supports.", "why": "Fluent generation can fill evidence gaps with plausible general knowledge.", "fix": "Validate claim support and show the missing evidence or ask for review."},
    {"what": "The draft is sent externally without a person reviewing it.", "why": "Generation is not user approval to communicate or act.", "fix": "Keep sending behind an explicit, authorized human step with exact content preview."}
  ], "question": "How do you keep a useful draft assistant from turning into an unapproved source of financial advice or action?"},
  {"title": "Internal engineering help assistant in a software services sector", "context": "Sector architecture example, not a named-company deployment. Engineers ask questions across runbooks, change notes, and product documentation. The assistant should prefer current sources, surface conflicting versions, and stop rather than inventing a command when the relevant system version is unknown.", "flow": [
    {"step": "1. Capture the product version and environment as part of the request context.", "code": "request = parse(question, version, environment)"},
    {"step": "2. Search the authorized documentation set and record source revision IDs.", "code": "evidence = search(question, filters={\"version\": request.version})"},
    {"step": "3. Generate a cited response and validate that each source matches the target version.", "code": "answer = generate(question, evidence); check_version(answer.citations, request.version)"},
    {"step": "4. If sources conflict or no version match exists, ask or route to the maintainer.", "code": "if conflicting or not_supported: request_clarification()"}
  ], "failures": [
    {"what": "A runbook for an older release is cited as current.", "why": "Index metadata omitted the document version or effective date.", "fix": "Index version fields and require a matching source or a visible caveat."},
    {"what": "A retrieved page includes a command that is unsafe in the target environment.", "why": "The tool did not check environment or privilege assumptions.", "fix": "Return the command as a draft with prerequisites and require engineer review before execution."},
    {"what": "A planner repeats the same search after a source timeout.", "why": "The loop has no backoff, novelty, or stop condition.", "fix": "Bound retries, report source availability, and keep a manual knowledge path."}
  ], "question": "What trace and source metadata would you need to debug an answer that cited a valid document for the wrong release?"}
]

PROJECTS = [
  {"title": "Versioned policy assistant", "brief": "Build a read-only RAG feature for a synthetic policy set, with access filters, source IDs, claim checks, and an explicit abstention path.", "time": "One focused weekend", "stack": "Python, a vector or hybrid search index, Pydantic, pytest", "steps": [
    {"text": "Create a synthetic policy corpus with versions, access scopes, and two conflicting revisions.", "code": "# Save source IDs and effective dates in metadata"},
    {"text": "Index the corpus and build a baseline single-query retrieval path.", "code": "results = index.search(question, filters=user_scope)"},
    {"text": "Generate a structured draft with citation IDs and validate source access and claim support.", "code": "validate(answer.citations, results); review_unsupported_claims(answer)"},
    {"text": "Test direct, ambiguous, no-answer, stale, and cross-scope queries.", "code": "# The expected result may be an abstention or clarification"}
  ], "done": ["Corpus has source ID, version, and access scope.", "Cross-scope results are rejected before generation.", "Citations resolve to retrieved sources.", "Unsupported questions abstain or ask for clarification.", "Evaluation cases run in CI with a saved model/prompt version."], "learn": "This project connects retrieval and output validation to access control and evidence quality."},
  {"title": "Bounded agentic retrieval graph", "brief": "Add a planner only for multi-hop questions and cap searches, tool calls, time, and output. Keep the baseline path for simple requests.", "time": "One weekend", "stack": "Python, LangGraph, a small test index, trace logger", "steps": [
    {"text": "Label multi-hop and direct questions and define expected sources before building the graph.", "code": "# Keep baseline expected evidence for every test case"},
    {"text": "Create a plan node, read-only search tools, evidence review, and stop/clarify nodes.", "code": "graph = build_graph(plan, retrieve, review, answer, stop)"},
    {"text": "Store subqueries, source IDs, error states, budget, and stop reason in each trace.", "code": "trace = {\"query\": q, \"subqueries\": [], \"sources\": [], \"stop_reason\": None}"},
    {"text": "Compare results and cost with a fixed-retrieval baseline and delete the agent path if it does not help.", "code": "# Report metrics by question type, not only average score"}
  ], "done": ["Agentic flow is limited to a named set of cases.", "Max hops, query fan-out, and wall-clock time are enforced.", "Every answer includes source IDs or a clear abstention.", "Repeated searches stop when no new evidence appears.", "Baseline comparison includes quality, latency, and cost."], "learn": "This project tests whether the extra retrieval loop is worth its complexity."},
  {"title": "LLM application evaluation harness", "brief": "Create a regression runner for a small assistant feature that checks output shape, claim support, tool policy, and latency across a fixed set.", "time": "A few focused sessions", "stack": "Python, pytest, JSONL cases, an LLM evaluator with human spot checks", "steps": [
    {"text": "Write test cases for normal, adversarial, ambiguous, and no-evidence inputs.", "code": "# Include expected action, citation set, refusal, or clarification behavior"},
    {"text": "Run the application and capture model, prompt, index, tool, and timing metadata.", "code": "run = app.handle(case.input, trace=True)"},
    {"text": "Score output schema, tool calls, source support, and stop behavior separately.", "code": "scores = evaluate(run, rubric=case.rubric)"},
    {"text": "Review disagreements manually and compare before/after a prompt or index change.", "code": "# Track regressions by slice and keep rollback metadata"}
  ], "done": ["Evaluation fixtures are versioned and synthetic.", "Tool permissions and schema are tested independently.", "Trace includes prompt/model/index version without secrets.", "A human review sample checks automated grader behavior.", "Release decision uses both quality and cost/latency."], "learn": "This project turns model changes into measurable software changes rather than subjective prompt edits."}
]

INTERVIEW_KINDS = ["fundamentals", "practical", "practical", "practical", "fundamentals", "system design", "debugging", "debugging", "system design", "fundamentals"]
