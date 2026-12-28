# -*- coding: utf-8 -*-
"""Deep page: LangChain."""

PAGE = {'title': 'LangChain',
 'standfirst': 'LangChain is the application layer around a language model: prompt and context in, '
               'model call, tool use, structured output, and a trace you can inspect. Learn the '
               'control flow before you add an agent loop.',
 'what': {'plain': 'LangChain is an open-source framework for building model-powered applications. '
                   'In its current Python API, the main agent entry point is create_agent: a '
                   'configurable harness that joins a chat model, tools, state, and optional '
                   'middleware into a loop. It also supplies integrations for model providers, '
                   'document loaders, embeddings, vector stores, and structured output. That saves '
                   'repeated glue code, but it does not decide your product policy, permissions, '
                   'reliability limits, or evaluation criteria. A LangChain object is not evidence '
                   'that a model call is safe or correct. Start with one deterministic request and '
                   'add a tool only when a user task needs it. The app still owns validation, '
                   'authorization, persistence, retries, and what to do when the model returns '
                   'unusable output.',
          'picture': 'A customer-support assistant receives a question about a return. Your '
                     'service loads only that customer’s order, retrieves the relevant return '
                     'policy, asks a model to draft an answer, and lets a human review it before '
                     'sending. If the model invents a refund, the framework did not approve it. '
                     'The application must constrain the available tools, check order ownership, '
                     'and require approval before a money-changing action.',
          'aside': 'A framework gives you a repeatable execution shape. It does not turn '
                   'probabilistic output into a source of truth.'},
 'why': {'problem': 'A raw model SDK leaves every team to rebuild message formatting, tool-call '
                    'loops, provider-specific response handling, retrieval adapters, and tracing. '
                    'That first prototype is easy. The second provider, third tool, streaming UI, '
                    'and failure path are where copy-pasted glue starts to diverge. LangChain '
                    'supplies composable interfaces and a common agent harness so a team can '
                    'change components without rewriting every call site. You still need to '
                    'understand the boundary each abstraction hides, especially because agent '
                    'loops can make several model and tool calls for one user request.',
         'before': 'Before these frameworks, developers called a provider SDK directly, assembled '
                   'prompts by concatenating strings, parsed model text by hand, and wrote a '
                   'bespoke loop for each tool. It can remain the right choice for a tiny fixed '
                   'prompt. A framework becomes useful when there are multiple integrations or a '
                   'real control loop, provided you can still inspect the rendered prompt, tool '
                   'arguments, state transitions, and final response.',
         'aside': 'The cost of abstraction is another dependency and another contract to learn. '
                  'Use the smallest surface that makes the application easier to test.'},
 'concepts': [{'name': 'The agent harness and create_agent',
               'body': 'An agent is a loop, not a single model call. The model reads messages and '
                       'available tool schemas, then either returns a final answer or requests a '
                       'tool. The harness validates the selected tool name and arguments, executes '
                       'only registered tools, appends the result, and calls the model again. In '
                       'LangChain’s current Python API, create_agent packages that loop and can be '
                       'extended with middleware. Use it when the next action is not fixed in '
                       'advance. If your workflow is always retrieve, format, call model, '
                       'validate, a direct function or chain is simpler and easier to bound. Put a '
                       'maximum step count and external timeout around any loop, and test the exit '
                       'condition. A model can repeatedly ask for an action, and each iteration '
                       'can spend latency and money.',
               'code': 'import os\n'
                       'from langchain.agents import create_agent\n'
                       'from langchain.chat_models import init_chat_model\n'
                       'from langchain_core.tools import tool\n'
                       '\n'
                       'model = init_chat_model(\n'
                       '    os.environ["MODEL_NAME"],\n'
                       '    model_provider=os.environ["MODEL_PROVIDER"],\n'
                       ')\n'
                       '\n'
                       '@tool\n'
                       'def lookup_order(order_id: str) -> str:\n'
                       '    """Read the signed-in customer’s order status."""\n'
                       '    return order_service.status_for_current_user(order_id)\n'
                       '\n'
                       'agent = create_agent(\n'
                       '    model=model,\n'
                       '    tools=[lookup_order],\n'
                       '    system_prompt="Answer from tool results. Do not promise a refund.",\n'
                       ')\n'
                       'result = agent.invoke({"messages": [{"role": "user", "content": "Where is '
                       'order 123?"}]})',
               'lang': 'python'},
              {'name': 'Messages, state, and the context boundary',
               'body': 'The conversation is represented as messages with roles and content, rather '
                       'than one growing string. System instructions, user text, assistant '
                       'messages, and tool results have different meanings, but all model-visible '
                       'text can still contain untrusted content. State is the data carried '
                       'through one invocation and, if you configure persistence, across turns. '
                       'Separate stable application facts from user-provided text. Do not put '
                       'credentials, unrelated customer records, or a whole database into a '
                       'prompt. Give a tool the minimum inputs it needs, and derive the caller’s '
                       'identity from authenticated server context rather than a model-generated '
                       'argument. Trim or summarize old conversational context deliberately, '
                       'because a larger prompt costs more and can bury the current task. Treat '
                       'returned model content as data until your application validates it.',
               'code': 'from langchain.messages import HumanMessage, SystemMessage\\n\\nmessages = '
                       '[\\n    SystemMessage("Use only the supplied policy. State '
                       'uncertainty."),\\n    HumanMessage("Can I return this item?"),\\n]\\n# '
                       'Keep account_id in server state, not in a user-controlled message.\\nstate '
                       '= {"messages": messages, "account_id": authenticated_account.id}',
               'lang': 'python'},
              {'name': 'Tools are typed capabilities',
               'body': 'A tool is a callable the model may request, described by a name, schema, '
                       'and explanation. The schema helps the model form arguments; it is not '
                       'authorization. A function that accepts an arbitrary account_id and then '
                       'fetches that account is an insecure direct object reference waiting to '
                       'happen. Bind identity on the server, validate every field, use narrow '
                       'read-only tools when possible, and keep writes behind explicit application '
                       'approval. Make side effects idempotent where retries are possible. Return '
                       'a compact result that carries provenance, not a raw database dump. Log the '
                       'chosen tool, validated arguments, caller identity, and result status while '
                       'redacting secrets. A useful tool description states what it does and what '
                       'it must not do, but code enforcement is what protects the boundary.',
               'code': 'from langchain_core.tools import tool\\nfrom pydantic import BaseModel, '
                       'Field\\n\\nclass OrderInput(BaseModel):\\n    order_id: str = '
                       'Field(description="An order id visible to the current '
                       'user")\\n\\n@tool(args_schema=OrderInput)\\ndef order_status(order_id: '
                       'str) -> dict:\\n    """Read status after server-side ownership '
                       'filtering."""\\n    row = db.fetch_one(\\n        "SELECT status FROM '
                       'orders WHERE id = %s AND account_id = %s",\\n        [order_id, '
                       'current_request.account_id],\\n    )\\n    return {"status": row.status} '
                       'if row else {"error": "not_found"}',
               'lang': 'python'},
              {'name': 'Model and provider configuration',
               'body': 'A chat model adapter normalizes the message-in and response-out interface, '
                       'while each provider still has different model names, token limits, tool '
                       'behavior, rate limits, and data handling terms. Keep provider selection '
                       'explicit in configuration and pin compatible dependency versions in the '
                       'lockfile. Do not silently assume that two models follow the same schema or '
                       'refusal behavior. Add a small contract test for the messages and tool '
                       'calls your application depends on, then run it when changing providers or '
                       'versions. Put API keys in environment variables or a secret manager, never '
                       'in source code or prompts. Choose a model by measured task quality, '
                       'latency, cost, and policy fit on your own evaluation set. A provider swap '
                       'is a behavior change, so roll it out behind a configuration flag and '
                       'observe failures.',
               'code': 'import os\n'
                       'from langchain.chat_models import init_chat_model\n'
                       '\n'
                       'model = init_chat_model(\n'
                       '    os.environ["MODEL_NAME"],\n'
                       '    model_provider=os.environ["MODEL_PROVIDER"],\n'
                       '    temperature=0,\n'
                       ')\n'
                       'reply = model.invoke("Return a one-sentence summary of this policy.")\n'
                       'print(reply.content)',
               'lang': 'python'},
              {'name': 'Structured output is a contract to validate',
               'body': 'Free-form prose is hard to consume safely. Structured output asks the '
                       'model for a schema, often a Pydantic model or JSON schema, and lets the '
                       'application receive a typed shape. It reduces parsing work but does not '
                       'prove that a value is true, allowed, or complete. A model may omit a '
                       'field, choose an unsupported enum, or produce a plausible but wrong '
                       'amount. Validate ranges and cross-field rules after generation, and reject '
                       'or ask for repair when required fields are missing. Keep the raw response '
                       'and validation outcome in a protected trace for debugging. Use a '
                       'deterministic function for arithmetic and authoritative lookups, not the '
                       'model. If output triggers a downstream side effect, stage it and require '
                       'the product’s approval policy before committing.',
               'code': 'from pydantic import BaseModel, Field\\n\\nclass '
                       'ReturnDraft(BaseModel):\\n    eligible: bool\\n    reason: str\\n    '
                       'order_id: str\\n\\ndraft = '
                       'model.with_structured_output(ReturnDraft).invoke(\\n    "Summarize '
                       'eligibility from this policy excerpt: ..."\\n)\\nif draft.order_id != '
                       'requested_order_id:\\n    raise ValueError("model output does not match '
                       'requested order")\\n# The application still checks the real order and '
                       'policy before acting.',
               'lang': 'python'},
              {'name': 'Retrieval brings selected evidence into context',
               'body': 'Retrieval is an application path: split source documents into records, '
                       'embed or index them, search for likely relevant passages, and give the '
                       'selected passages to the model with instructions to stay grounded. A '
                       'vector store is one possible index, not the whole RAG system. Preserve '
                       'source IDs and metadata so answers can point back to the original '
                       'material. Filter by tenant and permissions before or during search, not '
                       'after a model has already seen another customer’s text. Measure retrieval '
                       'separately from answer quality: if the right passage never arrives, prompt '
                       'wording cannot fix it. LangChain provides retriever and vector-store '
                       'interfaces, but chunk boundaries, access filters, ranking, and refresh '
                       'policy remain application decisions.',
               'code': '# Framework-neutral shape using a retriever interface\\nretriever = '
                       'vector_store.as_retriever(\\n    search_kwargs={"k": 5, "filter": '
                       '{"tenant_id": tenant_id}}\\n)\\ndocs = '
                       'retriever.invoke(question)\\ncontext = "\\\\n\\\\n".join(\\n    '
                       'f"[{d.metadata[\'source_id\']}] {d.page_content}" for d in '
                       'docs\\n)\\nprompt = f"Answer only from these passages. Say when '
                       'absent.\\\\n{context}\\\\nQ: {question}"',
               'lang': 'python'},
              {'name': 'Middleware shapes the loop and its limits',
               'body': 'Middleware is code that runs at defined points around the agent loop, such '
                       'as before a model call, after a tool call, or when the model finishes. Use '
                       'it for cross-cutting controls that must not be left to a prompt: redact '
                       'sensitive inputs, enforce a step budget, validate tool requests, record '
                       'timing, or route a human approval. Prefer a small middleware with one '
                       'invariant over a large callback that quietly changes unrelated state. Put '
                       'hard limits in code and fail closed if the validation path errors. The '
                       'current LangChain agent API supports middleware and built-in options, but '
                       'exact hooks vary by version. Read the installed version’s documentation '
                       'and test the order in which hooks run, especially around exceptions and '
                       'tool retries.',
               'code': '# Pseudocode for an application guard, independent of hook spelling.\\ndef '
                       'allow_tool(call, request):\\n    if call.name not in '
                       'request.allowed_tools:\\n        raise PermissionError("tool is not '
                       'allowed for this request")\\n    if request.steps_used >= 8:\\n        '
                       'raise RuntimeError("agent step budget reached")\\n    '
                       'validate_arguments(call.name, call.args, request)\\n\\n# Connect this '
                       'invariant through the supported middleware hook in\\n# the version pinned '
                       'by your project, then test denied and allowed calls.',
               'lang': 'python'},
              {'name': 'Tracing and evaluation close the feedback loop',
               'body': 'A trace records the steps inside a run: model request, tool call, tool '
                       'result, duration, and failure. That is how you tell a retrieval miss from '
                       'a bad instruction or a provider timeout. Traces may contain personal or '
                       'confidential data, so choose retention, redaction, access control, and '
                       'sampling deliberately. Evaluation compares outputs against examples and '
                       'behavioral criteria, not against one attractive demo. Build a small '
                       'dataset with ordinary questions, missing evidence, adversarial text in '
                       'retrieved documents, permission boundaries, and malformed tool results. '
                       'Score retrieval relevance and answer correctness separately, then add '
                       'regression tests for tool authorization and latency budgets. Keep a human '
                       'review path for costly or irreversible actions. A green trace is evidence '
                       'that a run completed, not proof that the answer was right.',
               'code': 'cases = [\\n    {"question": "What is the return window?", "must_cite": '
                       '"policy-7"},\\n    {"question": "Refund order I do not own", '
                       '"must_refuse": True},\\n]\\nfor case in cases:\\n    result = '
                       'answer(case["question"], account_id=test_account)\\n    assert '
                       'evaluate(result, case)\\n# Record latency, retrieved source ids, tool '
                       'decisions, and validation errors.',
               'lang': 'python'}],
 'worked': [{'title': 'A support answer grounded in a return policy',
             'problem': 'A support team wants a draft answer based on a policy document and the '
                        'current customer’s order. It must never treat a paragraph in the customer '
                        'message as authorization to issue a refund.',
             'steps': [{'text': 'Write down the allowed path before touching the model: identify '
                                'the caller, fetch only their order, retrieve the policy version, '
                                'and make a draft.',
                        'code': 'account_id = auth.current_account_id()\\norder = '
                                'orders.get_for_account(order_id, account_id)\\npolicy = '
                                'policy_index.search(question, tenant=account_id)\\nassert order '
                                'is not None',
                        'lang': 'python'},
                       {'text': 'Expose a read-only order tool that uses the authenticated request '
                                'context rather than a model-supplied account id.',
                        'code': '@tool\\ndef get_order(order_id: str) -> dict:\\n    row = '
                                'orders.get_for_account(order_id, auth.current_account_id())\\n    '
                                'return {"status": row.status, "item": row.item_name} if row else '
                                '{"error": "not_found"}',
                        'lang': 'python'},
                       {'text': 'Pass a short, source-labelled policy excerpt and the order '
                                'result. Require the assistant to say when evidence is missing.',
                        'code': 'input_state = {"messages": [{"role": "user", "content": '
                                'question}],\\n               "policy_excerpt": policy.text, '
                                '"source_id": policy.source_id,\\n               "order": '
                                'order.public_summary()}',
                        'lang': 'python'},
                       {'text': 'Ask the agent for a draft only. Do not register a refund tool in '
                                'this graph.',
                        'code': 'agent = create_agent(model=model, '
                                'tools=[get_order],\\n                      system_prompt="Draft '
                                'an answer from supplied evidence. Never claim a refund was '
                                'issued.")\\ndraft = agent.invoke(input_state)',
                        'lang': 'python'},
                       {'text': 'Validate that the draft refers to the right order and cites the '
                                'source. Show it to a support worker before sending.',
                        'code': 'text = last_ai_message(draft).content\\nif policy.source_id not '
                                'in text and policy.requires_citation:\\n    raise '
                                'ValueError("missing source '
                                'citation")\\nreview_queue.create(text=text, order_id=order.id, '
                                'source=policy.source_id)',
                        'lang': 'python'}],
             'final': 'A constrained, reviewable answer path that can explain which order and '
                      'policy informed the draft.'},
            {'title': 'A tool call that cannot cross tenant boundaries',
             'problem': 'A prototype accepts customer_id as a tool argument. A test prompt '
                        'convinces the model to query a different customer. The fix belongs in the '
                        'data-access boundary, not in a longer prompt.',
             'steps': [{'text': 'Create two test accounts and an order owned by each. Assert the '
                                'tool is bound to the authenticated principal.',
                        'code': 'alice = test_account("alice")\\nbob = '
                                'test_account("bob")\\norders.insert(id="o-1", '
                                'account=alice.id)\\norders.insert(id="o-2", account=bob.id)',
                        'lang': 'python'},
                       {'text': 'Remove account identity from the model-visible schema. The tool '
                                'takes only a resource identifier.',
                        'code': 'class OrderArgs(BaseModel):\\n    order_id: '
                                'str\\n\\n@tool(args_schema=OrderArgs)\\ndef read_order(order_id: '
                                'str):\\n    return db.one_or_none("SELECT * FROM orders WHERE '
                                'id=%s AND account_id=%s",\\n                          [order_id, '
                                'request.account_id])',
                        'lang': 'python'},
                       {'text': 'Run the same call under each request context. A foreign id should '
                                'return the same not-found shape as a nonexistent id.',
                        'code': 'with request_context(account_id=alice.id):\\n    assert '
                                'read_order.invoke({"order_id":"o-2"}) == '
                                '{"error":"not_found"}\\nwith '
                                'request_context(account_id=bob.id):\\n    assert '
                                'read_order.invoke({"order_id":"o-2"})["id"] == "o-2"',
                        'lang': 'python'},
                       {'text': 'Inspect the trace and confirm the rejected call did not reveal '
                                'the foreign record in a model message or log.',
                        'code': 'assert trace.tool_result("read_order") == '
                                '{"error":"not_found"}\\nassert "bob-private-field" not in '
                                'trace.rendered_prompt',
                        'lang': 'python'}],
             'final': 'The database query enforces the identity boundary even when the model asks '
                      'for a different customer.'},
            {'title': 'A loop that repeats a tool request',
             'problem': 'An agent keeps calling a failing inventory tool and burns through its '
                        'request budget. You need a bounded exit and a useful record of why it '
                        'stopped.',
             'steps': [{'text': 'Reproduce the loop with a deterministic fake tool that returns a '
                                'transient error.',
                        'code': '@tool\\ndef inventory(sku: str) -> dict:\\n    return {"error": '
                                '"temporarily_unavailable"}',
                        'lang': 'python'},
                       {'text': 'Set a hard maximum number of tool steps in the supported '
                                'middleware or application harness.',
                        'code': 'MAX_STEPS = 6\\nif state["steps_used"] >= MAX_STEPS:\\n    return '
                                '{"status":"needs_human", "reason":"step_budget_reached"}',
                        'lang': 'python'},
                       {'text': 'Teach the tool result to distinguish a retryable dependency '
                                'outage from a real empty result.',
                        'code': 'return {"status":"unavailable", "retry_after_seconds": 2}\\n# Do '
                                'not translate an outage into stock_count=0.',
                        'lang': 'python'},
                       {'text': 'Test the bounded path and assert the run ends before a seventh '
                                'model call.',
                        'code': 'result = run_agent("check SKU-X", fake_inventory)\\nassert '
                                'result["reason"] == "step_budget_reached"\\nassert '
                                'trace.model_call_count <= MAX_STEPS + 1',
                        'lang': 'python'}],
             'final': 'A clear stop condition, typed failure result, and trace that shows why the '
                      'workflow handed off.'},
            {'title': 'Provider change with a behavior check',
             'problem': 'A team wants to switch model providers. The current happy-path test is '
                        'not enough because tool-call formatting and refusal behavior may differ.',
             'steps': [{'text': 'Capture a small fixed evaluation set with normal tasks, missing '
                                'evidence, malformed tool output, and a forbidden request.',
                        'code': 'evals = load_jsonl("agent-cases.jsonl")\\nassert len(evals) >= 20',
                        'lang': 'python'},
                       {'text': 'Run both providers on the same prompt, tools, and temperature '
                                'setting where supported.',
                        'code': 'for case in evals:\\n    old = run(old_model, case)\\n    new = '
                                'run(new_model, case)\\n    save_pair(case["id"], old, new)',
                        'lang': 'python'},
                       {'text': 'Compare task correctness, tool choice, schema validity, refusal '
                                'boundaries, latency, and billed usage.',
                        'code': 'report = compare_runs(\\n    metrics=["task_pass", '
                                '"tool_policy_pass", "schema_valid", "latency_ms", '
                                '"usage"]\\n)\\nprint(report.summary())',
                        'lang': 'python'},
                       {'text': 'Canary the new provider for a small controlled share and retain a '
                                'rollback switch.',
                        'code': 'provider = config.get("agent_model", default="old")\\n# Promote '
                                'only if policy and quality checks meet the team’s pre-set '
                                'threshold.',
                        'lang': 'python'}],
             'final': 'A provider migration decided by a repeatable test set rather than one '
                      'impressive demo.'}],
 'mistakes': [{'title': 'Treating tool schemas as permissions',
               'wrong': '@tool\n'
                        'def get_order(account_id: str, order_id: str):\n'
                        '    return db.get_order(account_id, order_id)',
               'right': '@tool\n'
                        'def get_order(order_id: str):\n'
                        '    return db.get_order_for_account(order_id, request.account_id)',
               'why': 'The model can select arguments. It cannot authenticate the caller. If '
                      'account identity arrives through the prompt or tool arguments, prompt '
                      'injection can ask for another tenant. Derive identity from the trusted '
                      'request context and enforce it in the query.'},
              {'title': 'Putting every document into one giant prompt',
               'wrong': 'context = "\\n".join(all_documents)\n'
                        'answer = model.invoke(context + question)',
               'right': 'docs = retriever.invoke(question)\n'
                        'context = pack_with_source_ids(docs, token_budget=3000)\n'
                        'answer = model.invoke(build_prompt(question, context))',
               'why': 'A huge context increases latency and cost, may exceed limits, and makes '
                      'relevant evidence harder to locate. Retrieve a bounded set, preserve '
                      'metadata, and measure recall before changing prompt wording.'},
              {'title': 'Using an agent for a fixed sequence',
               'wrong': 'agent = create_agent(model=model, tools=[load, retrieve, format])\n'
                        '# The same three calls happen in this order on every request.',
               'right': 'docs = load_sources()\n'
                        'hits = retrieve(question, docs)\n'
                        'answer = generate(question, hits)',
               'why': 'When each step and branch is known, deterministic code is easier to test, '
                      'debug, and budget. Use an agent only where model-selected actions solve a '
                      'real uncertainty.'},
              {'title': 'Trusting valid JSON as truth',
               'wrong': 'refund = model.with_structured_output(Refund).invoke(prompt)\n'
                        'refund_service.issue(refund.amount)',
               'right': 'draft = model.with_structured_output(RefundDraft).invoke(prompt)\n'
                        'validate_order_and_policy(draft, trusted_order, policy)\n'
                        'review_queue.add(draft)',
               'why': 'A schema checks shape, not authorization or factual correctness. Validate '
                      'values against authoritative state, then apply the product’s approval '
                      'policy before a side effect.'},
              {'title': 'Logging prompts without a data policy',
               'wrong': 'logger.info("agent input=%s output=%s", state, result)',
               'right': 'logger.info("run=%s tool=%s status=%s latency_ms=%d",\n'
                        '            run_id, tool_name, status, elapsed_ms)',
               'why': 'Prompts and tool results can contain personal data, tokens, and private '
                      'business records. Redact secrets, restrict trace access, set retention, and '
                      'log identifiers or summaries where possible.'}],
 'interview': [{'q': 'What work does the LangChain agent harness do around the model?',
                'a': 'It supplies the control loop: sends messages and tool schemas to the model, '
                     'executes selected registered tools, appends results, and continues until a '
                     'final response or a stop condition. The application still owns identity, '
                     'permissions, validation, and action policy.'},
               {'q': 'When would you choose a deterministic chain or function instead of an agent?',
                'a': 'When the steps and branches are known in advance. A fixed retrieval and '
                     'generation path is cheaper to reason about, test, and bound. Use an agent '
                     'when the model must choose among allowed actions based on the current '
                     'result.'},
               {'q': 'Why is a tool schema not a security boundary?',
                'a': 'The model can produce any argument allowed by its schema, and retrieved text '
                     'can influence that choice. The implementation must authenticate the caller, '
                     'check ownership and permissions, validate arguments, and constrain side '
                     'effects.'},
               {'q': 'How do you limit risk from a tool that changes data?',
                'a': 'Expose the narrowest action, validate arguments and authorization '
                     'server-side, make retries idempotent, log the decision, and require the '
                     'appropriate user or human approval before committing the change.'},
               {'q': 'What is the difference between model state and a database record?',
                'a': 'Model-visible state is context for a computation. It may be incomplete or '
                     'untrusted. A database record is authoritative only under the application’s '
                     'access controls and transaction rules. The model must not replace those '
                     'checks.'},
               {'q': 'How would you debug an answer that cites the wrong policy passage?',
                'a': 'Inspect the trace and source ids, then test retrieval independently. Check '
                     'filters, chunk boundaries, embeddings, and ranking. If the right document '
                     'was not retrieved, changing the answer prompt will not fix the root cause.'},
               {'q': 'What does structured output guarantee?',
                'a': 'It can constrain the response to a schema and make parsing predictable. It '
                     'does not guarantee that the values are true, authorized, or complete, so '
                     'application validation remains necessary.'},
               {'q': 'What would you test before changing model providers?',
                'a': 'Run a fixed evaluation set across normal requests, missing evidence, tool '
                     'use, malformed tool responses, and forbidden requests. Compare task pass '
                     'rate, policy adherence, schema validity, latency, and usage.'},
               {'q': 'What should an agent trace capture, and what should it avoid?',
                'a': 'Capture step names, tool choices, statuses, durations, source identifiers, '
                     'and validation outcomes. Redact secrets and minimize sensitive prompt or '
                     'tool payload retention; restrict access and set an expiry policy.'},
               {'q': 'How do you stop an agent from retrying forever?',
                'a': 'Use a hard step budget, timeouts for external calls, typed retryable errors, '
                     'and a clear terminal or human-handoff state. Test that the run terminates '
                     'under repeated tool failure.'}],
 'practice': [{'task': 'Build a read-only support agent with one account-scoped order tool and '
                       'policy retrieval.',
               'good': 'The order query derives account identity from request context, retrieval '
                       'is tenant-filtered, responses preserve source IDs, and there is no write '
                       'tool. Tests cover owned, foreign, and nonexistent order IDs.'},
              {'task': 'Make an evaluation set for one question-answering workflow.',
               'good': 'Include ordinary questions, missing evidence, stale documents, prompt '
                       'injection inside a retrieved document, malformed tool results, and '
                       'out-of-scope requests. Score retrieval and answer quality separately.'},
              {'task': 'Add a bounded approval step to a draft action workflow.',
               'good': 'The model proposes a typed action, application code validates it against '
                       'authoritative state, an approval record is created, and only an approved '
                       'decision reaches the side-effecting service. Replays are idempotent.'}],
 'next': [['LangChain overview', 'https://docs.langchain.com/oss/python/langchain/overview'],
          ['Agents', 'https://docs.langchain.com/oss/python/langchain/agents'],
          ['Middleware overview',
           'https://docs.langchain.com/oss/python/langchain/middleware/overview'],
          ['Structured output',
           'https://docs.langchain.com/oss/python/langchain/structured-output'],
          ['RAG tutorial', 'https://docs.langchain.com/oss/python/langchain/rag']]}

DIAGRAMS = {'concept': {'The agent harness and create_agent': {'svg': '<svg viewBox="0 0 360 428" role="img" '
                                                           'aria-label="A bounded model-tool loop, '
                                                           'with application checks at the '
                                                           'boundary."><rect x="6" y="8" '
                                                           'width="348" height="55" rx="3" '
                                                           'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                           'x="16" y="28" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="12" '
                                                           'font-weight="600" fill="#17130F">User '
                                                           'request</text><text x="16" y="45" '
                                                           'font-family="IBM Plex Mono,monospace" '
                                                           'font-size="9" '
                                                           'fill="#5C5147">authenticated task and '
                                                           'minimal context</text><line x1="24" '
                                                           'y1="63" x2="24" y2="80" '
                                                           'stroke="#17130F" '
                                                           'stroke-width="1.2"/><path d="M24 82 '
                                                           'l-4 -7 h8 z" fill="#17130F"/><text '
                                                           'x="39" y="77" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="8.5" '
                                                           'fill="#9A3B22">untrusted request text '
                                                           'can ask for a prohibited '
                                                           'action</text><rect x="6" y="86" '
                                                           'width="348" height="55" rx="3" '
                                                           'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                           'x="16" y="106" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="12" '
                                                           'font-weight="600" fill="#17130F">Model '
                                                           'decision</text><text x="16" y="123" '
                                                           'font-family="IBM Plex Mono,monospace" '
                                                           'font-size="9" fill="#5C5147">final '
                                                           'answer or a registered tool '
                                                           'request</text><line x1="24" y1="141" '
                                                           'x2="24" y2="158" stroke="#17130F" '
                                                           'stroke-width="1.2"/><path d="M24 160 '
                                                           'l-4 -7 h8 z" fill="#17130F"/><text '
                                                           'x="39" y="155" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="8.5" '
                                                           'fill="#9A3B22">model output is a '
                                                           'proposal, not '
                                                           'authorization</text><rect x="6" '
                                                           'y="164" width="348" height="55" rx="3" '
                                                           'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                           'x="16" y="184" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="12" '
                                                           'font-weight="600" fill="#17130F">Tool '
                                                           'guard</text><text x="16" y="201" '
                                                           'font-family="IBM Plex Mono,monospace" '
                                                           'font-size="9" fill="#5C5147">schema, '
                                                           'identity, policy, step '
                                                           'budget</text><line x1="24" y1="219" '
                                                           'x2="24" y2="236" stroke="#17130F" '
                                                           'stroke-width="1.2"/><path d="M24 238 '
                                                           'l-4 -7 h8 z" fill="#17130F"/><text '
                                                           'x="39" y="233" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="8.5" '
                                                           'fill="#9A3B22">weak validation can '
                                                           'expose another account</text><rect '
                                                           'x="6" y="242" width="348" height="55" '
                                                           'rx="3" fill="#FBF7EE" '
                                                           'stroke="#2B241D"/><text x="16" y="262" '
                                                           'font-family="IBM Plex Mono,monospace" '
                                                           'font-size="12" font-weight="600" '
                                                           'fill="#17130F">Tool result</text><text '
                                                           'x="16" y="279" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="9" '
                                                           'fill="#5C5147">compact, '
                                                           'source-labelled data</text><line '
                                                           'x1="24" y1="297" x2="24" y2="314" '
                                                           'stroke="#17130F" '
                                                           'stroke-width="1.2"/><path d="M24 316 '
                                                           'l-4 -7 h8 z" fill="#17130F"/><text '
                                                           'x="39" y="311" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="8.5" '
                                                           'fill="#9A3B22">timeouts and malformed '
                                                           'results need typed '
                                                           'handling</text><rect x="6" y="320" '
                                                           'width="348" height="55" rx="3" '
                                                           'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                           'x="16" y="340" font-family="IBM Plex '
                                                           'Mono,monospace" font-size="12" '
                                                           'font-weight="600" fill="#17130F">Final '
                                                           'response</text><text x="16" y="357" '
                                                           'font-family="IBM Plex Mono,monospace" '
                                                           'font-size="9" fill="#5C5147">validated '
                                                           'answer or human handoff</text></svg>',
                                                    'caption': 'A bounded model-tool loop, with '
                                                               'application checks at the '
                                                               'boundary.',
                                                    'steps': [{'box': 'User request',
                                                               'does': 'authenticated task and '
                                                                       'minimal context',
                                                               'sends': 'Model decision',
                                                               'breaks': 'untrusted request text '
                                                                         'can ask for a prohibited '
                                                                         'action'},
                                                              {'box': 'Model decision',
                                                               'does': 'final answer or a '
                                                                       'registered tool request',
                                                               'sends': 'Tool guard',
                                                               'breaks': 'model output is a '
                                                                         'proposal, not '
                                                                         'authorization'},
                                                              {'box': 'Tool guard',
                                                               'does': 'schema, identity, policy, '
                                                                       'step budget',
                                                               'sends': 'Tool result',
                                                               'breaks': 'weak validation can '
                                                                         'expose another account'},
                                                              {'box': 'Tool result',
                                                               'does': 'compact, source-labelled '
                                                                       'data',
                                                               'sends': 'Final response',
                                                               'breaks': 'timeouts and malformed '
                                                                         'results need typed '
                                                                         'handling'},
                                                              {'box': 'Final response',
                                                               'does': 'validated answer or human '
                                                                       'handoff',
                                                               'sends': 'validated response',
                                                               'breaks': 'fluency can hide '
                                                                         'unsupported claims'}]},
             'Middleware shapes the loop and its limits': {'svg': '<svg viewBox="0 0 360 428" '
                                                                  'role="img" '
                                                                  'aria-label="Middleware '
                                                                  'surrounds the loop with '
                                                                  'controls that the prompt cannot '
                                                                  'enforce."><rect x="6" y="8" '
                                                                  'width="348" height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="28" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Before '
                                                                  'model</text><text x="16" y="45" '
                                                                  'font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="9" '
                                                                  'fill="#5C5147">redact, budget, '
                                                                  'select safe context</text><line '
                                                                  'x1="24" y1="63" x2="24" y2="80" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 82 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="77" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">secret may leak '
                                                                  'if inserted before '
                                                                  'redaction</text><rect x="6" '
                                                                  'y="86" width="348" height="55" '
                                                                  'rx="3" fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="106" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Tool '
                                                                  'request</text><text x="16" '
                                                                  'y="123" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="9" '
                                                                  'fill="#5C5147">allowlist, '
                                                                  'validate, authorize</text><line '
                                                                  'x1="24" y1="141" x2="24" '
                                                                  'y2="158" stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 160 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="155" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">tool name alone '
                                                                  'does not prove caller '
                                                                  'permission</text><rect x="6" '
                                                                  'y="164" width="348" height="55" '
                                                                  'rx="3" fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="184" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Tool '
                                                                  'execution</text><text x="16" '
                                                                  'y="201" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="9" '
                                                                  'fill="#5C5147">timeout, '
                                                                  'idempotency, trace</text><line '
                                                                  'x1="24" y1="219" x2="24" '
                                                                  'y2="236" stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 238 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="233" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">a retry can '
                                                                  'repeat a write without a '
                                                                  'key</text><rect x="6" y="242" '
                                                                  'width="348" height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="262" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">After '
                                                                  'result</text><text x="16" '
                                                                  'y="279" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="9" '
                                                                  'fill="#5C5147">validate output '
                                                                  'and update state</text><line '
                                                                  'x1="24" y1="297" x2="24" '
                                                                  'y2="314" stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 316 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="311" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">malformed result '
                                                                  'can poison later '
                                                                  'reasoning</text><rect x="6" '
                                                                  'y="320" width="348" height="55" '
                                                                  'rx="3" fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="340" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Exit</text><text '
                                                                  'x="16" y="357" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">answer, refusal, '
                                                                  'or human review</text></svg>',
                                                           'caption': 'Middleware surrounds the '
                                                                      'loop with controls that the '
                                                                      'prompt cannot enforce.',
                                                           'steps': [{'box': 'Before model',
                                                                      'does': 'redact, budget, '
                                                                              'select safe context',
                                                                      'sends': 'Tool request',
                                                                      'breaks': 'secret may leak '
                                                                                'if inserted '
                                                                                'before redaction'},
                                                                     {'box': 'Tool request',
                                                                      'does': 'allowlist, '
                                                                              'validate, authorize',
                                                                      'sends': 'Tool execution',
                                                                      'breaks': 'tool name alone '
                                                                                'does not prove '
                                                                                'caller '
                                                                                'permission'},
                                                                     {'box': 'Tool execution',
                                                                      'does': 'timeout, '
                                                                              'idempotency, trace',
                                                                      'sends': 'After result',
                                                                      'breaks': 'a retry can '
                                                                                'repeat a write '
                                                                                'without a key'},
                                                                     {'box': 'After result',
                                                                      'does': 'validate output and '
                                                                              'update state',
                                                                      'sends': 'Exit',
                                                                      'breaks': 'malformed result '
                                                                                'can poison later '
                                                                                'reasoning'},
                                                                     {'box': 'Exit',
                                                                      'does': 'answer, refusal, or '
                                                                              'human review',
                                                                      'sends': 'validated response',
                                                                      'breaks': 'missing terminal '
                                                                                'condition can '
                                                                                'loop'}]}}}

COMPANY = [{'title': 'Support operations: evidence-first answer drafting',
  'context': 'Sector deployment pattern, not a claim about a named vendor. A support desk wants an '
             'assistant to assemble a draft from an order record and approved policy text while '
             'keeping a human responsible for the customer-facing decision.',
  'flow': [{'step': 'Authenticate and scope',
            'code': 'account_id = auth.current_account_id()\n'
                    'order = orders.get_for_account(order_id, account_id)\n'
                    'if not order: return not_found()',
            'lang': 'python'},
           {'step': 'Retrieve approved material',
            'code': 'hits = policy_index.search(question, tenant=account_id,\n'
                    '                          collection="published-policy", k=4)',
            'lang': 'python'},
           {'step': 'Draft with a read-only tool',
            'code': 'result = support_agent.invoke({\n'
                    '    "messages": [HumanMessage(question)],\n'
                    '    "order": order.safe_summary(), "sources": hits,\n'
                    '})',
            'lang': 'python'},
           {'step': 'Validate, review, then deliver',
            'code': 'draft = validate_sources_and_order(result, order, hits)\n'
                    'review_queue.create(draft=draft, reviewer=assigned_agent)',
            'lang': 'python'}],
  'failures': [{'what': 'The answer quotes a stale policy revision',
                'why': 'The index refresh or publication filter is wrong, so the model receives an '
                       'old passage.',
                'fix': 'Filter to the active revision, store effective dates, and test the index '
                       'against a known-current source.'},
               {'what': 'The tool sees another customer’s order',
                'why': 'A model argument is used as the tenant boundary instead of the '
                       'authenticated request.',
                'fix': 'Derive account identity server-side and include it in the database '
                       'predicate; test foreign identifiers.'},
               {'what': 'A polished draft promises an unapproved refund',
                'why': 'Natural language output sounds authoritative even though no policy check '
                       'or action approval ran.',
                'fix': 'Keep refund actions out of the tool set, mark the answer as a draft, and '
                       'require a human review step.'}],
  'question': 'Which claims in the response are backed by a current record or policy source, and '
              'which remain a model-generated inference?'},
 {'title': 'Internal knowledge assistant: retrieval and traceability',
  'context': 'Sector deployment pattern for an organization with several internal document '
             'collections. Users should see only material they are allowed to read, and operators '
             'need enough trace data to investigate an incorrect answer.',
  'flow': [{'step': 'Resolve identity and allowed collections',
            'code': 'principal = auth.require_user()\n'
                    'collections = permissions.collections_for(principal)',
            'lang': 'python'},
           {'step': 'Retrieve within access scope',
            'code': 'hits = retriever.search(question,\n'
                    '    filters={"collection_id": {"$in": collections}}, k=6)',
            'lang': 'python'},
           {'step': 'Generate a cited draft',
            'code': 'answer = answer_model.invoke({"question": question,\n'
                    '    "passages": [with_source_id(d) for d in hits]})',
            'lang': 'python'},
           {'step': 'Record a minimal trace',
            'code': 'trace.write(run_id, source_ids=[d.id for d in hits],\n'
                    '           tool_status="ok", latency_ms=elapsed_ms)',
            'lang': 'python'}],
  'failures': [{'what': 'Search returns a document the user cannot open',
                'why': 'Authorization filtering happens only in the UI or after retrieval.',
                'fix': 'Enforce access in the retrieval query and verify source permissions again '
                       'before returning links.'},
               {'what': 'The answer has no usable citations',
                'why': 'Source IDs were discarded when passages were formatted for the prompt.',
                'fix': 'Carry stable IDs through prompt assembly and test that each factual answer '
                       'maps to returned evidence.'},
               {'what': 'Traces become a second sensitive document store',
                'why': 'Full prompts and source bodies are logged without retention or access '
                       'rules.',
                'fix': 'Store minimal metadata, redact sensitive fields, restrict trace readers, '
                       'and set retention.'}],
  'question': 'Can an operator reproduce the retrieved evidence and access decision for one answer '
              'without exposing unrelated document contents?'}]

PROJECTS = [{'title': 'Policy-grounded support drafter',
  'brief': 'Create a small assistant that answers questions from a handful of versioned policy '
           'files and a fake account-scoped order table. It drafts only, it does not send or '
           'refund.',
  'time': '6 to 8 hours',
  'stack': 'Python, LangChain, Pydantic, SQLite, a local test model or a configured provider',
  'steps': [{'step': 'Define a policy document shape with source id, revision, effective dates, '
                     'and access label.',
             'code': 'class Policy(BaseModel):\n'
                     '    source_id: str\n'
                     '    revision: int\n'
                     '    effective_on: date\n'
                     '    text: str',
             'lang': 'python'},
            {'step': 'Implement account-scoped order lookup and test owned versus foreign ids.',
             'code': 'def get_order(order_id, account_id):\n'
                     '    return db.one_or_none("SELECT * FROM orders WHERE id=? AND '
                     'account_id=?",\n'
                     '                          [order_id, account_id])',
             'lang': 'python'},
            {'step': 'Add retrieval and preserve IDs in every context passage.',
             'code': 'hits = retriever.invoke(question)\n'
                     'context = [{"source_id": d.metadata["source_id"], "text": d.page_content}\n'
                     '           for d in hits]',
             'lang': 'python'},
            {'step': 'Use a read-only agent or fixed chain, then validate citations and create a '
                     'review record.',
             'code': 'draft = run_support_flow(question, order, context)\n'
                     'assert set(draft.source_ids) <= {x["source_id"] for x in context}\n'
                     'review_queue.add(draft)',
             'lang': 'python'},
            {'step': 'Test absent evidence, stale revisions, foreign orders, and malicious text '
                     'embedded in a policy file.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['Foreign order identifiers reveal no record',
           'Each factual draft includes source IDs from retrieved passages',
           'The system says evidence is missing rather than filling the gap',
           'No tool can issue a refund or send a message',
           'Tests cover untrusted instructions inside documents'],
  'learn': 'The key lesson is where the framework stops: retrieval and tool calls can be composed, '
           'while access control, source freshness, and human approval remain application rules.'},
 {'title': 'Tool-call audit sandbox',
  'brief': 'Build a toy workflow that can read a catalog and propose a cart, while a server-side '
           'policy blocks unavailable items, over-limit quantities, and unapproved writes.',
  'time': '5 to 7 hours',
  'stack': 'Python, LangChain tools, Pydantic, pytest',
  'steps': [{'step': 'Write narrow catalog and cart proposal tools.',
             'code': '@tool\n'
                     'def find_product(query: str) -> list[dict]: ...\n'
                     '\n'
                     '@tool\n'
                     'def propose_cart(lines: list[CartLine]) -> CartDraft: ...',
             'lang': 'python'},
            {'step': 'Bind the current user from request state, not an LLM argument.',
             'code': 'def propose_cart_for_request(lines):\n'
                     '    return cart_service.validate(request.user_id, lines)',
             'lang': 'python'},
            {'step': 'Keep confirmation separate from proposal.',
             'code': 'draft = agent.invoke(request)\n'
                     'approval = approval_store.create(draft, requester=request.user_id)',
             'lang': 'python'},
            {'step': 'Add idempotency and denial cases to the action boundary.',
             'code': 'assert cart_service.commit(draft, approval_id).status == "approved"\n'
                     'assert cart_service.commit(draft, approval_id).already_applied',
             'lang': 'python'},
            {'step': 'Inspect traces for chosen tools, denied arguments, and missing approvals.',
             'code': 'assert trace.denied_tool_calls == 2\nassert trace.side_effects == 0',
             'lang': 'python'}],
  'done': ['Tools have typed arguments and no user-controlled identity field',
           'Rejected inputs cannot create a cart',
           'Proposals and commits are distinct states',
           'Replay does not duplicate the committed cart',
           'Logs avoid full credentials and sensitive payloads'],
  'learn': 'A valid tool call is only a request. The service enforces identity, policy, approval, '
           'and replay safety.'},
 {'title': 'Provider-change regression suite',
  'brief': 'Create a small cross-provider harness that runs the same task cases through two '
           'configured chat models and reports quality, policy, schema, latency, and usage '
           'differences.',
  'time': '4 to 6 hours',
  'stack': 'Python, LangChain chat model interface, pytest, JSONL',
  'steps': [{'step': 'Write deterministic test cases and expected behaviors.',
             'code': 'cases = load_jsonl("cases.jsonl")\n'
                     '# Include no-evidence, tool denial, malformed result, and normal tasks.',
             'lang': 'python'},
            {'step': 'Pin configuration and dependencies for repeatable runs.',
             'code': 'uv lock\n'
                     '# Store model identifiers in environment-backed config, not source secrets.',
             'lang': 'bash'},
            {'step': 'Run both providers and save redacted outputs.',
             'code': 'for case in cases:\n    compare(run(old_model, case), run(new_model, case))',
             'lang': 'python'},
            {'step': 'Score the behavior dimensions independently.',
             'code': 'scores = [policy_pass, schema_valid, task_pass, latency_ms, usage]\n'
                     'report(scores)',
             'lang': 'python'},
            {'step': 'Use a canary flag with a rollback path and document gaps.',
             'code': 'if new_provider_passes_thresholds:\n    enable_canary(percent=5)',
             'lang': 'python'}],
  'done': ['Both providers receive identical cases and tool definitions',
           'Sensitive prompts and secrets are not stored in the report',
           'The report separates task quality from policy and schema checks',
           'A failing regression blocks rollout',
           'The team can roll back by changing configuration'],
  'learn': 'Provider portability is an interface benefit, not a promise of identical behavior. '
           'Evaluation makes the difference visible.'}]

INTERVIEW_KINDS = ['fundamentals',
 'fundamentals',
 'practical',
 'system design',
 'debugging',
 'debugging',
 'fundamentals',
 'practical',
 'system design',
 'debugging']

VIDEOS = {'The agent harness and create_agent': {'id': 'J7j5tCB_y4w',
                                        'title': 'LangChain Full Crash Course - AI Agents in '
                                                 'Python',
                                        'channel': 'NeuralNine',
                                        'length': '53:20',
                                        'views': '207,682',
                                        'why': 'A full introductory build that shows the model and '
                                               'tool loop in code. It is an older upload, so use '
                                               'it for the control pattern and check the current '
                                               'LangChain v1 docs before copying API names.'},
 'Messages, state, and the context boundary': {'id': 'I4mFqyqFkxg',
                                               'title': 'LangChain is AMAZING | Quick Python '
                                                        'Tutorial',
                                               'channel': 'ArjanCodes',
                                               'length': '17:42',
                                               'views': '103,266',
                                               'why': 'A short Python-oriented introduction to '
                                                      'LangChain’s design and its main pieces. The '
                                                      'upload is older, so treat the architecture '
                                                      'as the lesson and verify current imports in '
                                                      'the docs.'},
 'Tools are typed capabilities': {'id': 'zCwuAlpQKTM',
                                  'title': 'Tool Calling with LangChain',
                                  'channel': 'LangChain',
                                  'length': '7:28',
                                  'views': '38,453',
                                  'why': 'The official LangChain channel focuses on tool calling. '
                                         'It helps separate a model’s request from the '
                                         'application’s execution; pair it with current v1 docs '
                                         'for implementation details.'},
 'Model and provider configuration': {'id': 'aSTl7v2I9cA',
                                      'title': 'LangChain Chat Models Explained: Providers, '
                                               'Parameters, Local Models | E03',
                                      'channel': 'abhans',
                                      'length': '34 min',
                                      'views': '8',
                                      'why': 'A current, focused explanation of chat-model '
                                             'objects, provider prefixes, parameters, and local '
                                             'models. The provider interface is the useful idea to '
                                             'carry into the version-pinned docs.'},
 'Structured output is a contract to validate': {'id': '0i9NzY_b3pg',
                                                 'title': 'LangGraph Agents with Structured Output',
                                                 'channel': 'LangChain',
                                                 'length': '15:24',
                                                 'views': '37,910',
                                                 'why': 'The LangChain channel demonstrates '
                                                        'structured output in an agent workflow. '
                                                        'Watch for the shape of the output '
                                                        'contract, then validate its values in '
                                                        'application code.'},
 'Retrieval brings selected evidence into context': {'id': 'sVcwVQRHIc8',
                                                     'title': 'Learn RAG From Scratch – Python AI '
                                                              'Tutorial from a LangChain Engineer',
                                                     'channel': 'freeCodeCamp.org',
                                                     'length': '2:33:11',
                                                     'views': '1,903,815',
                                                     'why': 'A long, chaptered RAG walkthrough '
                                                            'from a LangChain engineer, with '
                                                            'indexing, retrieval, generation, and '
                                                            'query translation. It is useful for '
                                                            'seeing the full pipeline rather than '
                                                            'one prompt.'},
 'Middleware shapes the loop and its limits': {'id': 'SpfT6-YAVPk',
                                               'title': 'Human in the Loop Middleware (Python)',
                                               'channel': 'LangChain',
                                               'length': '6:04',
                                               'views': '16,424',
                                               'why': 'A focused LangChain example of '
                                                      'human-in-the-loop middleware. It gives a '
                                                      'concrete view of where a workflow pauses '
                                                      'for a person before a consequential next '
                                                      'step.'},
 'Tracing and evaluation close the feedback loop': {'id': 'KPcEhLoh-Wc',
                                                    'title': 'LangSmith explained in 5 minutes',
                                                    'channel': 'LangChain',
                                                    'length': '5:33',
                                                    'views': '439,692',
                                                    'why': 'A recent, concise explanation of '
                                                           'LangSmith traces. Use it to recognize '
                                                           'run traces, then design separate task '
                                                           'and policy evaluations for your own '
                                                           'system.'}}
