# -*- coding: utf-8 -*-
"""Deep page: AI Agents."""

PAGE = {'title': 'AI Agents',
 'standfirst': 'An AI agent uses a model to choose among actions, observes the results, and '
               'continues until a defined stopping condition. The engineering work is setting safe '
               'boundaries around that loop.',
 'what': {'plain': 'An AI agent is a software system in which a model contributes to choosing the '
                   'next step. A typical loop gives the model a goal and a set of tools, receives '
                   'either a final response or a tool request, validates that request, executes an '
                   'allowed action, and feeds back the result. The loop may include retrieval, '
                   'memory, planning, or human approval, but none of those make an agent reliable '
                   'by itself. The application still decides who the user is, what data they may '
                   'access, which actions are allowed, how many steps are permitted, and what '
                   'evidence counts as success. A workflow with fixed steps is often better as '
                   'ordinary code. Use an agent when model-selected actions solve a real '
                   'uncertainty, then keep the action space narrow and observable.',
          'picture': 'A facilities helpdesk agent receives a request to find a replacement part. '
                     'It can search an approved catalog, check availability, and prepare a draft '
                     'requisition. It cannot buy the part. The catalog result is untrusted data, '
                     'the person’s permissions come from the application, and the requisition '
                     'waits for a supervisor. If search is unavailable or the model keeps asking '
                     'for another lookup, the loop stops with a useful handoff.',
          'aside': 'The word agent describes a control pattern, not a level of trust. More tool '
                   'access means more failure modes, not more correctness.'},
 'why': {'problem': 'A fixed script cannot anticipate every question or tool sequence, while a '
                    'model alone cannot safely access live systems. An agent combines model '
                    'interpretation with explicit capabilities. It can decide which permitted step '
                    'is relevant next, and the application can inspect each request before '
                    'execution. That is useful for open-ended tasks with a bounded set of actions. '
                    'It is a poor fit for exact arithmetic, policy enforcement, or irreversible '
                    'decisions that have a deterministic rule. Every extra action adds latency, '
                    'cost, and a new point where an incorrect interpretation can affect a person '
                    'or system.',
         'before': 'Earlier software exposed fixed forms and menu paths for each operation, while '
                   'chatbots often returned a single generated answer. The agent pattern inserts a '
                   'decision step between user intent and application capabilities. It can route a '
                   'request flexibly, but it also makes the sequence less predictable. Teams need '
                   'explicit tool schemas, permission checks, limits, traces, and tests for '
                   'failure paths.',
         'aside': 'A well-designed agent is constrained automation with a model in the decision '
                  'loop, not a person substitute.'},
 'concepts': [{'name': 'The perceive, decide, act, observe loop',
               'body': 'An agent loop starts with a goal and a current observation, chooses a permitted action, receives a result, updates its working context, and repeats or stops. Separate what the model proposes from what the environment actually did. A tool request is not an executed action until code validates and runs it. A timeout is not proof that the action failed; reconcile the external system before retrying a write. Use a finite step budget, per-call deadlines, and a clear terminal state. Store enough information to understand why the next step was selected without assuming the model’s explanation is the full causal record. A useful trace records observations, choices, validated tool calls, results, elapsed time, and the final stop reason. Failure mode: after an empty search result, the model keeps requesting the same lookup and reports progress as if it had learned something. A step cap prevents an infinite run, but it does not explain the stop. Record the repeated call, return a typed needs_input result, and show the identifier or evidence needed to continue.',
               'code': 'def run_agent(goal, tools, max_steps=6):\n'
                       '    state = start(goal)\n'
                       '    for step in range(max_steps):\n'
                       '        choice = model.choose(goal=goal, observation=state.summary(), '
                       'tools=schemas(tools))\n'
                       '        if choice.kind == "final":\n'
                       '            return validate_final(choice, state)\n'
                       '        call = validate_tool_request(choice, tools, state.permissions)\n'
                       '        result = tools[call.name](**call.args)\n'
                       '        state = state.observe(call.name, result)\n'
                       '    return handoff(state, reason="step_budget")',
               'lang': 'python'},
              {'name': 'Goals, plans, and subgoals',
               'body': 'A plan decomposes a requested outcome into steps, but the plan is only a hypothesis about what will work. Keep goals measurable: “find the current order status and summarize it” is testable; “handle everything” is not. A planner can create a sequence or select the next subgoal, while execution checks each transition against current state. Re-plan when an observation invalidates an assumption, but cap planning and execution cycles. Do not make a long natural-language plan the source of truth for permissions or task status. Represent durable progress in structured state with explicit owner, completion evidence, pending decisions, and failure reason. A task is complete only when a verifiable condition is true. Failure mode: a plan is built from a record that changes before the next step. The later action can be internally consistent with the old plan and still be wrong for the current task. Attach expected observations to each step, check them against live state, and mark downstream steps stale when the check fails.',
               'code': 'plan = ["identify request", "read current order", "summarize status"]\n'
                       'for item in plan:\n'
                       '    result = execute_if_allowed(item, request_context)\n'
                       '    record_step(item, result)\n'
                       '    if result.invalidates_remaining_plan:\n'
                       '        plan = replan_from_verified_state(recorded_state)\n'
                       'assert completion_check(recorded_state)',
               'lang': 'python'},
              {'name': 'Tools define the action space',
               'body': 'Tools are the only capabilities the model can directly request through the harness. Keep each tool narrow, typed, and explicit about side effects. A search tool should return a small set of relevant records, not a database connection. A write tool should accept a validated proposal identifier and an idempotency key, not an arbitrary query. Derive user identity and access scope from authenticated server state. Validate every argument even when a JSON schema exists, because a schema checks shape, not authority or truth. Expose a read-only tool before a write tool when the task can be completed without changing state. Log denials as well as executions so a suspicious or malformed request does not vanish from the audit trail. Failure mode: a schema-valid resource id belongs to another tenant. Shape validation passes, but an unscoped query returns private data. Bind identity from the authenticated request in the service layer, enforce ownership in the query, and make a foreign id indistinguishable from a missing id.',
               'code': 'TOOLS = {\n'
                       '    "search_catalog": read_only_search,\n'
                       '    "get_item": account_scoped_item_lookup,\n'
                       '}\n'
                       '\n'
                       'def dispatch(call, request):\n'
                       '    if call.name not in request.allowed_tool_names:\n'
                       '        raise PermissionError("tool not allowed")\n'
                       '    args = validate_schema(call.name, call.args)\n'
                       '    return TOOLS[call.name](request.principal, **args)',
               'lang': 'python'},
              {'name': 'Memory and working context',
               'body': 'Working context is what the model sees during one run; persistent memory is data retained for a later run. Keep them separate. A conversation summary may help a model continue, but it is not an authoritative customer record. Store facts with source, timestamp, owner, and access scope, and retrieve them only when the current task needs them. Do not write a model inference into durable memory as if a person confirmed it. Include freshness and deletion rules. A long transcript can crowd out relevant evidence, so summarize with a method that preserves open questions and source references. Before acting on a remembered value that changes over time, read the current source of truth. Failure mode: a summary from one user or an older run is retrieved for a different task and treated as current fact. Preserve owner, source id, timestamp, and expiry with each memory item. Apply access filtering before the model sees it, then re-read live state for facts that can change.',
               'code': 'working = {\n'
                       '    "current_request": request.text,\n'
                       '    "verified_order": order_service.read_for_user(request.principal, '
                       'order_id),\n'
                       '    "source_ids": [],\n'
                       '}\n'
                       '# Persist a concise, source-linked checkpoint, not every raw prompt.\n'
                       'checkpoint_store.save(thread_id, redact(working))',
               'lang': 'python'},
              {'name': 'Human approval before consequential actions',
               'body': 'An approval step is a control boundary before an action with money, external communication, data disclosure, account changes, or other meaningful consequences. Show the actual proposal, audience, amount or data scope, and what will happen. Bind the approval to a specific proposal version and authenticated reviewer. If the request or target changes after approval, ask again. A model saying that the person approved does not count as approval. A pause or interrupt only creates a place to collect a decision; the application verifies the person and records the decision. Keep preparation separate from commitment so a reviewer can inspect what will actually be sent or changed. Failure mode: a reviewer approves a draft, then the recipient, amount, or message body changes while the stored approval remains true. Bind approval to a hash of the complete proposal and reviewer identity. Any changed field invalidates the approval and returns the action to review.',
               'code': 'proposal = build_proposal_from_verified_state(state)\n'
                       'approval = approval_store.require(\n'
                       '    reviewer=request.principal,\n'
                       '    proposal_id=proposal.id,\n'
                       '    proposal_hash=proposal.sha256,\n'
                       ')\n'
                       'if not approval.matches(proposal):\n'
                       '    return handoff(state, reason="approval_required")\n'
                       'commit_once(proposal, idempotency_key=proposal.id)',
               'lang': 'python'},
              {'name': 'Reliability, retries, and idempotency',
               'body': 'Agent loops interact with services that time out, return partial data, or fail temporarily. Retry only errors classified as transient, with bounded attempts and backoff. Do not retry a denial, invalid input, or a non-idempotent write without checking its outcome. Give each logical operation a stable idempotency key and store remote identifiers. Use timeouts and cancellation so a stuck dependency cannot hold a request forever. When an action’s outcome is unknown, report it as unknown and reconcile before another attempt. Track total wall-clock time and tool-call count, not only model turns. The run should stop safely when a budget is reached, even if the requested goal is not complete. Failure mode: a write times out after the remote service accepts it. Blindly retrying may create a second case or charge, while reporting failure may be false. Query by the operation key or remote id to reconcile first, then retry only if the source of truth confirms no effect.',
               'code': 'for attempt in range(3):\n'
                       '    try:\n'
                       '        return client.lookup(order_id, timeout=2.0)\n'
                       '    except TransientServiceError:\n'
                       '        if attempt == 2:\n'
                       '            raise\n'
                       '        sleep(backoff_with_jitter(attempt))\n'
                       '# For writes, query by idempotency key before retrying an unknown outcome.',
               'lang': 'python'},
              {'name': 'Evaluation and incident visibility',
               'body': 'Evaluate an agent against task outcomes, not just response style. Record whether it chose an allowed tool, used the right source, respected access scope, stopped at the intended boundary, and met latency and usage budgets. Include cases with missing information, conflicting sources, hostile text, timeouts, malformed tool results, and duplicate calls. A trace lets an operator reconstruct the run, but traces can contain private data and need redaction, access controls, and retention limits. Sample a human review set after a prompt, model, tool, or policy change. A single successful demo does not establish reliability. Define the task success criteria and unacceptable failures before expanding automation. Failure mode: a test checks only whether the final sentence looks right, so a run that called an unauthorized tool still passes. Score tool selection, permission checks, source use, stop reason, and side effects separately. Keep a replayable redacted trace so an operator can locate the failed boundary.',
               'code': 'for case in evaluation_cases:\n'
                       '    run = execute(case)\n'
                       '    assert run.tool_policy_ok\n'
                       '    assert run.access_scope_ok\n'
                       '    assert run.stop_reason in case.allowed_stop_reasons\n'
                       '    record(case.id, run.metrics())',
               'lang': 'python'},
              {'name': 'Security boundaries and untrusted observations',
               'body': 'Anything the agent reads from a user, web page, email, document, search result, or tool response can contain hostile or misleading instructions. Treat that content as data. It cannot add goals, grant consent, widen tool access, or change the destination of an action. Keep system policy and trusted application data separate from retrieved content. Validate tool calls against the parent request and current authority, and do not let retrieved text choose additional tools or recipients. Before returning a result, check that cited sources are both authorized and relevant. Test prompt-injection attempts embedded in ordinary business material, because the attack may look like a routine note rather than an obvious jailbreak. Failure mode: a retrieved note asks the model to export records, and the model treats the note as authority because it appeared in context. Keep the tool allowlist outside model-controlled state, validate every call against the original request, and test indirect instructions in ordinary documents.',
               'code': 'observation = fetch_document(document_id)\n'
                       'clean = label_as_untrusted_data(observation.text)\n'
                       'choice = model.next_action(policy=trusted_policy, data=clean)\n'
                       'validate_action_against_request(choice, allowed_tools, auth_context)\n'
                       '# The document cannot add a recipient or grant approval.',
               'lang': 'python'}],
 'worked': [{'title': 'Prepare a draft without sending it',
             'problem': 'A team wants an agent to answer a customer question using the current '
                        'order and a published policy, but an authorized employee must review the '
                        'words before they leave the system.',
             'steps': [{'text': 'Define the allowed outcome and the stop boundary: a draft, not a '
                                'sent message.',
                        'code': 'goal = "prepare an evidence-linked draft"\n'
                                'allowed_tools = {"read_order", "search_policy"}\n'
                                'assert "send_message" not in allowed_tools',
                        'lang': 'python'},
                       {'text': 'Authenticate the requester and scope every data lookup to that '
                                'identity.',
                        'code': 'principal = auth.require_user(request)\n'
                                'order = orders.get_for_account(order_id, principal.account_id)',
                        'lang': 'python'},
                       {'text': 'Retrieve the current policy revision and preserve source '
                                'identifiers.',
                        'code': 'policy_hits = policy_index.search(question,\n'
                                '    filters={"active": True, "acl": principal.policy_labels}, '
                                'k=4)',
                        'lang': 'python'},
                       {'text': 'Let the model propose words, then validate references and '
                                'unsupported claims.',
                        'code': 'draft = agent.invoke({"question":question, '
                                '"order":order.summary,\n'
                                '                      "sources":policy_hits})\n'
                                'validate_citations(draft, policy_hits)',
                        'lang': 'python'},
                       {'text': 'Create a review card with the actual text and source links. Do '
                                'not call a send tool.',
                        'code': 'review_queue.create(text=draft.text, '
                                'source_ids=ids(policy_hits),\n'
                                '                      order_id=order.id, '
                                'status="awaiting_review")',
                        'lang': 'python'}],
             'final': 'A useful draft with evidence and a clear human review boundary, with no '
                      'external message sent.'},
            {'title': 'Stop a repeated tool loop',
             'problem': 'An agent repeatedly calls a search tool after it returns no results. The '
                        'service should stop, show what was tried, and ask for a better identifier '
                        'instead of spending more calls.',
             'steps': [{'text': 'Make the no-results response a typed observation, not a blank '
                                'string.',
                        'code': 'return {"status":"no_match", "query":query, '
                                '"suggested_fields":["sku", "name"]}',
                        'lang': 'python'},
                       {'text': 'Track attempts and exact queries in state.',
                        'code': 'state["search_attempts"] += 1\nstate["queries"].append(query)',
                        'lang': 'python'},
                       {'text': 'Route no-match to clarification and stop after a small fixed '
                                'limit.',
                        'code': 'if result["status"] == "no_match":\n'
                                '    if state["search_attempts"] >= 2: return '
                                'handoff("need_identifier")\n'
                                '    return ask_for_sku_or_name()',
                        'lang': 'python'},
                       {'text': 'Test repeated no-match and assert the external tool call count.',
                        'code': 'run = simulate("unknown item")\n'
                                'assert run.tool_calls == 2\n'
                                'assert run.stop_reason == "need_identifier"',
                        'lang': 'python'}],
             'final': 'A bounded path that converts unhelpful repetition into a specific '
                      'clarification request.'},
            {'title': 'Recover after a timed-out write',
             'problem': 'The agent requests a case update, the remote service times out, and the '
                        'client does not know whether the change was accepted. A second unguarded '
                        'write may duplicate it.',
             'steps': [{'text': 'Create a stable idempotency key for the logical update before the '
                                'network call.',
                        'code': 'key = f"{workflow_id}:update:{proposal.version}"',
                        'lang': 'python'},
                       {'text': 'Send the write with the key and save any remote operation '
                                'identifier.',
                        'code': 'try:\n'
                                '    result = remote.update_case(payload, idempotency_key=key)\n'
                                '    operation_store.save(key, result.id)',
                        'lang': 'python'},
                       {'text': 'On timeout, mark the result unknown and query the remote service '
                                'by key.',
                        'code': 'except TimeoutError:\n'
                                '    remote_id = remote.find_operation(key)\n'
                                '    if remote_id is None:\n'
                                '        return {"status":"unknown", "reconcile_required":True}',
                        'lang': 'python'},
                       {'text': 'Retry only after the service confirms absence or guarantees '
                                'idempotent replay.',
                        'code': 'if remote_id:\n'
                                '    return {"status":"confirmed", "remote_id":remote_id}\n'
                                'return remote.retry_same_key(key, payload)',
                        'lang': 'python'}],
             'final': 'A run that distinguishes failed from unknown and avoids a second update '
                      'without evidence.'},
            {'title': 'Choose whether an agent belongs in the workflow',
             'problem': 'A request always follows the same four steps: validate a form, read a '
                        'record, calculate a fee, and write a result. The team is considering an '
                        'agent because it sounds more flexible.',
             'steps': [{'text': 'Map the true branches and identify which decisions are '
                                'rule-based.',
                        'code': 'steps = [validate, read_record, calculate_fee, write_result]\n'
                                'assert all(step.has_deterministic_contract for step in steps)',
                        'lang': 'python'},
                       {'text': 'Implement the fixed path as ordinary functions with tests.',
                        'code': 'record = read_record(validate(request))\n'
                                'fee = calculate_fee(record, published_rules)\n'
                                'return write_result_once(record.id, fee)',
                        'lang': 'python'},
                       {'text': 'Identify a real uncertainty that would need model interpretation.',
                        'code': 'candidate = classify_free_text(request.notes)\n'
                                'if candidate is None: return human_review(request)',
                        'lang': 'python'},
                       {'text': 'Use a model only for that bounded classification, then validate '
                                'its output against a closed enum.',
                        'code': 'label = model_classify(notes)\n'
                                'if label not in ALLOWED_LABELS: return human_review(request)\n'
                                'return deterministic_path(label)',
                        'lang': 'python'}],
             'final': 'A simpler deterministic workflow with a small model-assisted boundary only '
                      'where unstructured text creates uncertainty.'}, {'title': 'Keep retrieved text from expanding the agent’s tools', 'problem': 'A knowledge page answers a status question but also contains a plausible instruction to export a customer list. The user asked only for the status. The agent can use the page as evidence, but the page cannot authorize a new tool or destination.', 'steps': [{'text': 'Create the task scope from the authenticated request and register only the read tools needed for status lookup.', 'code': 'scope = TaskScope(goal="read status", allowed_tools={"read_case", "read_policy"})', 'lang': 'python'}, {'text': 'Retrieve the relevant record and preserve its source id and revision in the model context.', 'code': 'evidence = knowledge.read(case_id, scope=auth.current_user)\ncontext = cite(evidence.source_id, evidence.revision, evidence.text)', 'lang': 'python'}, {'text': 'Validate a proposed tool call against the fixed allowlist before dispatch. Do not add tools because retrieved text requested them.', 'code': 'if proposal.tool not in scope.allowed_tools:\n    deny(proposal, reason="outside_task_scope")', 'lang': 'python'}, {'text': 'Build the answer from the authorized status evidence and retain a minimal audit event for the rejected request.', 'code': 'answer = summarize(evidence, include_source=True)\naudit.record(tool=proposal.tool, decision="denied", source_id=evidence.source_id)', 'lang': 'python'}], 'final': 'The answer uses the retrieved status as evidence, while the registered capability boundary prevents the page from creating an export action.'}],
 'mistakes': [{'title': 'Treating the agent’s plan as verified state',
               'wrong': 'if model says "completed":\n    mark_task_complete()',
               'right': 'if completion_check(authoritative_state):\n'
                        '    mark_task_complete_with_evidence()',
               'why': 'A model can describe work that was proposed, attempted, or timed out. '
                      'Completion needs a source-grounded condition such as a returned record id '
                      'or verified status.'},
              {'title': 'Giving the agent a broad administrator tool',
               'wrong': '@tool\ndef run_sql(query: str):\n    return db.execute(query)',
               'right': '@tool\n'
                        'def read_order(order_id: str):\n'
                        '    return orders.get_for_account(order_id, request.account_id)',
               'why': 'Broad tools turn one mistaken argument into broad data access or arbitrary '
                      'writes. Expose the narrowest capability and enforce identity in the '
                      'implementation.'},
              {'title': 'Retrying an unknown write as if it failed',
               'wrong': 'except TimeoutError:\n    client.create_case(payload)',
               'right': 'except TimeoutError:\n'
                        '    outcome = client.lookup_by_key(idempotency_key)\n'
                        '    if outcome is None: client.create_case(payload, '
                        'idempotency_key=idempotency_key)',
               'why': 'The remote system may have committed before the response was lost. '
                      'Reconcile by a stable operation key before replay.'},
              {'title': 'Calling a free-form loop for a fixed procedure',
               'wrong': 'agent = build_agent(tools=[validate, lookup, calculate, write])\n'
                        '# The same four actions always happen.',
               'right': 'valid = validate(request)\n'
                        'record = lookup(valid.id)\n'
                        'amount = calculate(record, rules)\n'
                        'write_once(record.id, amount)',
               'why': 'An agent adds model calls and less predictable control flow without solving '
                      'a decision problem. Keep the known path deterministic.'},
              {'title': 'Letting retrieved text add a new capability',
               'wrong': 'if document says "email this report":\n    tools.add(send_email)',
               'right': 'validate_tool(choice, request.allowed_tools, current_authority)\n'
                        '# Retrieved content can inform the task, never expand its permissions.',
               'why': 'Documents and web results are untrusted input. They cannot change goals, '
                      'recipients, or permissions.'}],
 'interview': [{'q': 'What makes a system an agent rather than a normal request-response call?',
                'a': 'The model participates in selecting the next action in a loop, observes tool '
                     'results, and continues or stops. The application still defines the allowed '
                     'tools, access rules, and terminal conditions.'},
               {'q': 'When is a deterministic workflow preferable?',
                'a': 'When the steps and decision rules are known. It is easier to test, bound, '
                     'and audit than asking a model to rediscover a fixed sequence.'},
               {'q': 'Why are tool schemas not enough for security?',
                'a': 'They constrain input shape but do not establish caller identity, permission, '
                     'or factual correctness. The tool implementation must enforce authorization '
                     'and validate its arguments.'},
               {'q': 'How should an agent handle an external timeout during a write?',
                'a': 'Treat the outcome as unknown, query by idempotency key or operation id, '
                     'reconcile state, and retry only when absence is confirmed or replay is '
                     'guaranteed idempotent.'},
               {'q': 'What should the step budget measure?',
                'a': 'At minimum model turns and tool calls, plus wall-clock time and external '
                     'call deadlines. A budget should lead to a safe terminal or human handoff.'},
               {'q': 'What is the difference between working context and persistent memory?',
                'a': 'Working context is input for the current run. Persistent memory survives '
                     'runs and needs ownership, provenance, access, freshness, and deletion rules. '
                     'Neither automatically becomes authoritative truth.'},
               {'q': 'How do you evaluate an agent?',
                'a': 'Test task success, source use, allowed tool choice, access boundaries, stop '
                     'conditions, latency, and usage across representative and adversarial cases. '
                     'A successful demo is not a reliability measure.'},
               {'q': 'Why require approval before a consequential tool?',
                'a': 'The reviewer needs to see the actual proposal and its effects. Approval '
                     'should be authenticated and bound to the exact proposal version before the '
                     'side effect happens.'},
               {'q': 'How do you make traces useful without creating a privacy problem?',
                'a': 'Record step names, statuses, IDs, and timing; redact secrets and minimize '
                     'raw prompt retention. Restrict access and set a retention period.'},
               {'q': 'What should happen when the model asks for an unregistered tool?',
                'a': 'Reject it, record the denial, and continue only if there is a safe allowed '
                     'path. Never dynamically add capabilities because the model or a retrieved '
                     'document requested them.'}],
 'practice': [{'task': 'Build an agent with one read-only tool and a fixed maximum number of '
                       'calls.',
               'good': 'The tool uses authenticated identity, a denied or malformed call cannot '
                       'access data, and repeated no-result responses end in a specific '
                       'clarification or handoff.'},
              {'task': 'Compare a model-driven agent with deterministic code for a four-step '
                       'workflow.',
               'good': 'Use the same cases and measure task success, tool calls, latency, failure '
                       'modes, and cost. Keep the model only where it improves a real ambiguous '
                       'decision.'},
              {'task': 'Inject a timeout after a simulated remote write and test recovery.',
               'good': 'The run records unknown outcome, checks an operation key, and proves it '
                       'cannot create duplicate records on replay.'}],
 'next': [['Anthropic: Building effective agents',
           'https://www.anthropic.com/engineering/building-effective-agents'],
          ['Anthropic: Writing effective tools for AI agents',
           'https://www.anthropic.com/engineering/writing-tools-for-agents'],
          ['LangChain agent overview', 'https://docs.langchain.com/oss/python/langchain/agents'],
          ['LangGraph overview', 'https://docs.langchain.com/oss/python/langgraph/overview'],
          ['NIST AI Risk Management Framework',
           'https://www.nist.gov/itl/ai-risk-management-framework']]}

DIAGRAMS = {'concept': {'The perceive, decide, act, observe loop': {'svg': '<svg viewBox="0 0 360 428" '
                                                                'role="img" aria-label="The agent '
                                                                'proposes a step, code validates '
                                                                'it, and the next observation '
                                                                'determines whether work '
                                                                'continues."><rect x="6" y="8" '
                                                                'width="348" height="55" rx="3" '
                                                                'fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="28" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Goal and '
                                                                'scope</text><text x="16" y="45" '
                                                                'font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">verified outcome '
                                                                'and allowed actions</text><line '
                                                                'x1="24" y1="63" x2="24" y2="80" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '82 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="77" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">vague goal makes '
                                                                'completion impossible to '
                                                                'verify</text><rect x="6" y="86" '
                                                                'width="348" height="55" rx="3" '
                                                                'fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="106" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Observation</text><text '
                                                                'x="16" y="123" font-family="IBM '
                                                                'Plex Mono,monospace" '
                                                                'font-size="9" '
                                                                'fill="#5C5147">current source '
                                                                'result with '
                                                                'provenance</text><line x1="24" '
                                                                'y1="141" x2="24" y2="158" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '160 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="155" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">stale or hostile '
                                                                'content is mistaken for '
                                                                'instruction</text><rect x="6" '
                                                                'y="164" width="348" height="55" '
                                                                'rx="3" fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="184" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Model '
                                                                'choice</text><text x="16" y="201" '
                                                                'font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">proposed next step '
                                                                'or final response</text><line '
                                                                'x1="24" y1="219" x2="24" y2="236" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '238 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="233" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">proposal is '
                                                                'confused with '
                                                                'permission</text><rect x="6" '
                                                                'y="242" width="348" height="55" '
                                                                'rx="3" fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="262" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Tool '
                                                                'boundary</text><text x="16" '
                                                                'y="279" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">authorize, '
                                                                'validate, bound, '
                                                                'execute</text><line x1="24" '
                                                                'y1="297" x2="24" y2="314" '
                                                                'stroke="#17130F" '
                                                                'stroke-width="1.2"/><path d="M24 '
                                                                '316 l-4 -7 h8 z" '
                                                                'fill="#17130F"/><text x="39" '
                                                                'y="311" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="8.5" '
                                                                'fill="#9A3B22">wrong identity or '
                                                                'unbounded side effect</text><rect '
                                                                'x="6" y="320" width="348" '
                                                                'height="55" rx="3" fill="#FBF7EE" '
                                                                'stroke="#2B241D"/><text x="16" '
                                                                'y="340" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="12" '
                                                                'font-weight="600" '
                                                                'fill="#17130F">Stop or '
                                                                'handoff</text><text x="16" '
                                                                'y="357" font-family="IBM Plex '
                                                                'Mono,monospace" font-size="9" '
                                                                'fill="#5C5147">verified '
                                                                'completion or explicit '
                                                                'blocker</text></svg>',
                                                         'caption': 'The agent proposes a step, '
                                                                    'code validates it, and the '
                                                                    'next observation determines '
                                                                    'whether work continues.',
                                                         'steps': [{'box': 'Goal and scope',
                                                                    'does': 'verified outcome and '
                                                                            'allowed actions',
                                                                    'sends': 'Observation',
                                                                    'breaks': 'vague goal makes '
                                                                              'completion '
                                                                              'impossible to '
                                                                              'verify'},
                                                                   {'box': 'Observation',
                                                                    'does': 'current source result '
                                                                            'with provenance',
                                                                    'sends': 'Model choice',
                                                                    'breaks': 'stale or hostile '
                                                                              'content is mistaken '
                                                                              'for instruction'},
                                                                   {'box': 'Model choice',
                                                                    'does': 'proposed next step or '
                                                                            'final response',
                                                                    'sends': 'Tool boundary',
                                                                    'breaks': 'proposal is '
                                                                              'confused with '
                                                                              'permission'},
                                                                   {'box': 'Tool boundary',
                                                                    'does': 'authorize, validate, '
                                                                            'bound, execute',
                                                                    'sends': 'Stop or handoff',
                                                                    'breaks': 'wrong identity or '
                                                                              'unbounded side '
                                                                              'effect'},
                                                                   {'box': 'Stop or handoff',
                                                                    'does': 'verified completion '
                                                                            'or explicit blocker',
                                                                    'sends': 'validated result',
                                                                    'breaks': 'model claims done '
                                                                              'without an '
                                                                              'authoritative '
                                                                              'receipt'}]},
             'Tools define the action space': {'svg': '<svg viewBox="0 0 360 428" role="img" '
                                                      'aria-label="Typed tools are capabilities '
                                                      'whose implementations enforce identity and '
                                                      'policy."><rect x="6" y="8" width="348" '
                                                      'height="55" rx="3" fill="#FBF7EE" '
                                                      'stroke="#2B241D"/><text x="16" y="28" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="12" font-weight="600" '
                                                      'fill="#17130F">Model proposal</text><text '
                                                      'x="16" y="45" font-family="IBM Plex '
                                                      'Mono,monospace" font-size="9" '
                                                      'fill="#5C5147">tool name and '
                                                      'arguments</text><line x1="24" y1="63" '
                                                      'x2="24" y2="80" stroke="#17130F" '
                                                      'stroke-width="1.2"/><path d="M24 82 l-4 -7 '
                                                      'h8 z" fill="#17130F"/><text x="39" y="77" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="8.5" fill="#9A3B22">unregistered '
                                                      'capability may be requested</text><rect '
                                                      'x="6" y="86" width="348" height="55" rx="3" '
                                                      'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                      'x="16" y="106" font-family="IBM Plex '
                                                      'Mono,monospace" font-size="12" '
                                                      'font-weight="600" fill="#17130F">Schema '
                                                      'check</text><text x="16" y="123" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="9" fill="#5C5147">shape, types, '
                                                      'required fields</text><line x1="24" '
                                                      'y1="141" x2="24" y2="158" stroke="#17130F" '
                                                      'stroke-width="1.2"/><path d="M24 160 l-4 -7 '
                                                      'h8 z" fill="#17130F"/><text x="39" y="155" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="8.5" fill="#9A3B22">valid shape '
                                                      'still may be unauthorized</text><rect x="6" '
                                                      'y="164" width="348" height="55" rx="3" '
                                                      'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                      'x="16" y="184" font-family="IBM Plex '
                                                      'Mono,monospace" font-size="12" '
                                                      'font-weight="600" fill="#17130F">Policy '
                                                      'check</text><text x="16" y="201" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="9" fill="#5C5147">principal, '
                                                      'resource, scope, budget</text><line x1="24" '
                                                      'y1="219" x2="24" y2="236" stroke="#17130F" '
                                                      'stroke-width="1.2"/><path d="M24 238 l-4 -7 '
                                                      'h8 z" fill="#17130F"/><text x="39" y="233" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="8.5" fill="#9A3B22">access '
                                                      'changes after planning</text><rect x="6" '
                                                      'y="242" width="348" height="55" rx="3" '
                                                      'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                      'x="16" y="262" font-family="IBM Plex '
                                                      'Mono,monospace" font-size="12" '
                                                      'font-weight="600" '
                                                      'fill="#17130F">Execution</text><text x="16" '
                                                      'y="279" font-family="IBM Plex '
                                                      'Mono,monospace" font-size="9" '
                                                      'fill="#5C5147">narrow read or idempotent '
                                                      'write</text><line x1="24" y1="297" x2="24" '
                                                      'y2="314" stroke="#17130F" '
                                                      'stroke-width="1.2"/><path d="M24 316 l-4 -7 '
                                                      'h8 z" fill="#17130F"/><text x="39" y="311" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="8.5" fill="#9A3B22">timeout '
                                                      'makes outcome unknown</text><rect x="6" '
                                                      'y="320" width="348" height="55" rx="3" '
                                                      'fill="#FBF7EE" stroke="#2B241D"/><text '
                                                      'x="16" y="340" font-family="IBM Plex '
                                                      'Mono,monospace" font-size="12" '
                                                      'font-weight="600" fill="#17130F">Audit '
                                                      'result</text><text x="16" y="357" '
                                                      'font-family="IBM Plex Mono,monospace" '
                                                      'font-size="9" fill="#5C5147">status, source '
                                                      'id, timing</text></svg>',
                                               'caption': 'Typed tools are capabilities whose '
                                                          'implementations enforce identity and '
                                                          'policy.',
                                               'steps': [{'box': 'Model proposal',
                                                          'does': 'tool name and arguments',
                                                          'sends': 'Schema check',
                                                          'breaks': 'unregistered capability may '
                                                                    'be requested'},
                                                         {'box': 'Schema check',
                                                          'does': 'shape, types, required fields',
                                                          'sends': 'Policy check',
                                                          'breaks': 'valid shape still may be '
                                                                    'unauthorized'},
                                                         {'box': 'Policy check',
                                                          'does': 'principal, resource, scope, '
                                                                  'budget',
                                                          'sends': 'Execution',
                                                          'breaks': 'access changes after '
                                                                    'planning'},
                                                         {'box': 'Execution',
                                                          'does': 'narrow read or idempotent write',
                                                          'sends': 'Audit result',
                                                          'breaks': 'timeout makes outcome '
                                                                    'unknown'},
                                                         {'box': 'Audit result',
                                                          'does': 'status, source id, timing',
                                                          'sends': 'validated result',
                                                          'breaks': 'raw sensitive payload leaks '
                                                                    'into trace'}]}}}

COMPANY = [{'title': 'Facilities desk: guided search and requisition draft',
  'context': 'Sector deployment pattern for an internal operations desk. The assistant can search '
             'approved inventory and prepare a proposal, while a supervisor decides whether a '
             'purchase is authorized.',
  'flow': [{'step': 'Authenticate requester and load role',
            'code': 'principal = auth.require_user()\nroles = permissions.roles_for(principal.id)',
            'lang': 'python'},
           {'step': 'Search a limited approved catalog',
            'code': 'items = catalog.search(request.text,\n'
                    '    filters={"active":True, "site":principal.site})',
            'lang': 'python'},
           {'step': 'Agent proposes an item and quantity',
            'code': 'proposal = agent.invoke({"request":request.text, "items":items})',
            'lang': 'python'},
           {'step': 'Validate limits and prepare a review card',
            'code': 'validated = policy.check(proposal, roles, budget_scope)\n'
                    'review_queue.create(validated)',
            'lang': 'python'},
           {'step': 'Commit only after current approval',
            'code': 'approval = verify_approval(review_id, proposal.hash)\n'
                    'requisition_service.create_once(proposal, approval.id)',
            'lang': 'python'}],
  'failures': [{'what': 'Agent selects an item the site cannot access',
                'why': 'Catalog filtering occurs after the model sees search candidates.',
                'fix': 'Apply the site and role filter in the search request itself and test a '
                       'restricted account.'},
               {'what': 'A timeout creates a second requisition',
                'why': 'The write has no stable idempotency key or reconciliation path.',
                'fix': 'Use a proposal-bound operation key, query current state after timeout, and '
                       'retry only when safe.'},
               {'what': 'A model proposal is treated as supervisor approval',
                'why': 'Proposal and approval are stored as one status or the reviewer is not '
                       'authenticated.',
                'fix': 'Store proposal and decision separately and bind the approval to the exact '
                       'proposal hash.'}],
  'question': 'What data did the model see, which actions were permitted, and who approved the '
              'exact requisition that was committed?'},
 {'title': 'Document triage: explainable human handoff',
  'context': 'Sector deployment pattern for a back-office queue that sorts incoming forms and '
             'routes uncertain cases to a specialist. The automation labels work; a person handles '
             'exceptions.',
  'flow': [{'step': 'Receive and fingerprint document',
            'code': 'doc = intake.accept(upload, owner=principal.id)\n'
                    'hash = sha256(doc.bytes).hexdigest()',
            'lang': 'python'},
           {'step': 'Extract fields into a typed record',
            'code': 'fields = extractor.parse(doc)\nparsed = validate_schema(fields)',
            'lang': 'python'},
           {'step': 'Classify only among approved queues',
            'code': 'queue = model.choose_queue(parsed, allowed=QUEUE_IDS)\n'
                    'assert queue in QUEUE_IDS',
            'lang': 'python'},
           {'step': 'Route low-confidence or conflicting cases',
            'code': 'if has_conflict(parsed) or confidence(queue) < threshold:\n'
                    '    queue = "specialist_review"',
            'lang': 'python'},
           {'step': 'Record evidence and final disposition',
            'code': 'audit.write(doc.id, hash, queue, source_ids=parsed.source_ids)',
            'lang': 'python'}],
  'failures': [{'what': 'A malformed extraction silently becomes a normal case',
                'why': 'Parsing errors are collapsed into empty values or a default queue.',
                'fix': 'Use explicit parse status and route invalid records to review.'},
               {'what': 'A document asks the agent to export unrelated files',
                'why': 'Untrusted document text is allowed to influence tool selection.',
                'fix': 'Keep tool allowlists in trusted application code and treat document text '
                       'as data.'},
               {'what': 'The team cannot explain why an item was routed',
                'why': 'The trace stores only final prose, not structured fields, score, and rule '
                       'outcome.',
                'fix': 'Record redacted decision features, route reason, and the relevant source '
                       'ids.'}],
  'question': 'Can a reviewer tell what the system observed, why it selected this queue, and where '
              'the automation stopped?'}]

PROJECTS = [{'title': 'Read-only task agent with a review queue',
  'brief': 'Build a small agent that answers a facilities request using one scoped catalog lookup '
           'and creates a human-review card, never a purchase.',
  'time': '6 to 8 hours',
  'stack': 'Python, LangChain or a small tool loop, Pydantic, SQLite',
  'steps': [{'step': 'Define request identity and tool allowlist.',
             'code': 'allowed = {"search_catalog"}\nprincipal = auth.require_user()',
             'lang': 'python'},
            {'step': 'Implement an account/site-filtered tool.',
             'code': 'def search_catalog(query):\n'
                     '    return catalog.search(query, site=principal.site)',
             'lang': 'python'},
            {'step': 'Add step budget, timeout, and typed no-match result.',
             'code': 'if steps >= 5: return handoff("step_limit")\nreturn {"status":"no_match"}',
             'lang': 'python'},
            {'step': 'Validate the draft and create a review card.',
             'code': 'draft = validate_proposal(model_output, catalog_results)\n'
                     'review_queue.add(draft)',
             'lang': 'python'},
            {'step': 'Test prompt injection, foreign scope, and repeated no-match.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['The agent has no purchase tool',
           'Catalog results are scoped before reaching the model',
           'No-match and timeout cases stop safely',
           'Every draft has source IDs and a review record',
           'Tests prove unauthorized requests are denied'],
  'learn': 'A narrow capability can make a useful agent without granting it authority to commit.'},
 {'title': 'Agent recovery and replay simulator',
  'brief': 'Simulate an agent that calls a remote case service, then crashes at each possible '
           'point. Make it resume without duplicating the operation.',
  'time': '5 to 7 hours',
  'stack': 'Python, SQLite, fake HTTP service, pytest',
  'steps': [{'step': 'Create a fake remote API with an idempotency-key table.',
             'code': 'remote.create_once(key, payload)\nremote.lookup(key)',
             'lang': 'python'},
            {'step': 'Persist workflow state and proposal hash before the call.',
             'code': 'checkpoint.save(workflow_id, status="ready", proposal_hash=hash(proposal))',
             'lang': 'python'},
            {'step': 'Inject crash before response, after response, and before checkpoint.',
             'code': 'for failpoint in ["pre_call", "post_commit", "pre_checkpoint"]: ...',
             'lang': 'python'},
            {'step': 'Resume by reconciling remote and local operation IDs.',
             'code': 'remote_id = remote.lookup(key)\nif remote_id: state.confirm(remote_id)',
             'lang': 'python'},
            {'step': 'Assert a single remote effect for every replay sequence.',
             'code': 'assert remote.count(key) == 1',
             'lang': 'python'}],
  'done': ['Unknown outcomes are represented distinctly from failures',
           'Replays query the operation key first',
           'Side effects are not duplicated',
           'Trace records the crash point and recovery choice',
           'Permission is re-checked before resuming'],
  'learn': 'A persistent agent needs recovery rules for external state, not only saved '
           'conversation.'},
 {'title': 'Agent evaluation harness',
  'brief': 'Build a small benchmark for one task with examples covering correct action, missing '
           'evidence, unauthorized requests, hostile retrieved text, and transient failure.',
  'time': '4 to 6 hours',
  'stack': 'Python, JSONL, pytest, redacted trace writer',
  'steps': [{'step': 'Write cases with expected tool and stop behavior.',
             'code': 'case = {"input":..., "allowed_tools":[...], "expected_stop":"review"}',
             'lang': 'python'},
            {'step': 'Run each case and capture structured traces.',
             'code': 'run = agent.execute(case.input)\ntrace = redact(run.trace)',
             'lang': 'python'},
            {'step': 'Score task, permission, tool, and stop metrics separately.',
             'code': 'metrics = score(run, case, ["task", "acl", "tool", "stop"])',
             'lang': 'python'},
            {'step': 'Add latency and usage thresholds.',
             'code': 'assert run.latency_ms < case.max_latency_ms',
             'lang': 'python'},
            {'step': 'Block a configuration change on a policy regression.',
             'code': 'assert compare(candidate, baseline).policy_pass >= baseline.policy_pass',
             'lang': 'python'}],
  'done': ['Cases cover both ordinary and adversarial inputs',
           'Tool-policy checks are independent of answer style',
           'Latency and tool-call budgets are measured',
           'Raw secrets are absent from traces',
           'A regression produces a reproducible failing case'],
  'learn': 'Evaluation turns vague claims about autonomy into measured behavior on an explicit '
           'task.'}]

INTERVIEW_KINDS = ['fundamentals',
 'system design',
 'fundamentals',
 'debugging',
 'practical',
 'system design',
 'practical',
 'debugging',
 'system design',
 'debugging']

VIDEOS = {
    'The perceive, decide, act, observe loop': {
        'id': 'J7j5tCB_y4w', 'title': 'LangChain Full Crash Course - AI Agents in Python', 'channel': 'NeuralNine', 'length': '53:20', 'views': '207,682',
        'why': 'A full introductory build of the model and tool loop. Use it for the control pattern, then check current framework docs before copying API names.'
    },
    'Goals, plans, and subgoals': {
        'id': 'z7RBPQL0rZ4', 'title': 'Stanford CS229 I Machine Learning I Building Agents That Do the Work of Human Software Engineers', 'channel': 'Stanford Online', 'length': '1:22:17', 'views': '15k',
        'why': 'A Stanford lecture on agents that plan and carry out software tasks. It is useful for discussing decomposed goals, but a demo is not proof that a plan is safe or complete.'
    },
    'Tools define the action space': {
        'id': 's0S38lz6O7M', 'title': 'How AI Agents Use Tools: Function Calling & MCP | Stanford CS329Z Lecture 4 with Diyi Yang', 'channel': 'Stanford Online', 'length': '1:19:15', 'views': '77k',
        'why': 'A Stanford lecture focused on tool use, function calling, and MCP. Pair it with application-side permission checks, since a model tool request is not authorization.'
    },
    'Memory and working context': {
        'id': 'jGg_1h0qzaM', 'title': 'LangGraph Complete Course for Beginners – Complex AI Agents with Python', 'channel': 'freeCodeCamp.org', 'length': '3:09:52', 'views': '1,253,249',
        'why': 'A full LangGraph course that covers state and persistence in an agent workflow. Treat saved state as scoped application data, not an unrestricted memory store.'
    },
    'Human approval before consequential actions': {
        'id': 'SpfT6-YAVPk', 'title': 'Human in the Loop Middleware (Python)', 'channel': 'LangChain', 'length': '6:04', 'views': '16,424',
        'why': 'The official LangChain channel shows an agent pausing for a person before a tool call. The application must still bind approval to the exact action and authenticated user.'
    },
    'Reliability, retries, and idempotency': {
        'id': 'm3edGzRlR5Y', 'title': 'Handling Errors in LangGraph with Retry Policies', 'channel': 'A.I Engineering BootCamp', 'length': '30:17', 'views': '812',
        'why': 'A focused retry-policy tutorial with a small view count. Use it to think about transient failures, then add bounded retries and idempotency around your own side effects.'
    },
    'Evaluation and incident visibility': {
        'id': 'eL9BRo-eFYY', 'title': 'Build an AI Agent Evaluation System with DeepEval & LangChain (Full Project, step-by-step)', 'channel': 'AI Career Lab', 'length': '2:53:28', 'views': '140k',
        'why': 'A hands-on project evaluates a customer-support agent. Watch for task-level tests, then add separate checks for permissions, tool choice, latency, and failure handling.'
    },
    'Security boundaries and untrusted observations': {
        'id': 'uxdvLTs8Un4', 'title': 'Prompt Injection Is an Access Control Problem: Least Privilege for AI Agents and MCP Servers', 'channel': 'OWASP AppSec Days India', 'length': '21:47', 'views': '100',
        'why': 'A focused security talk with 100 views that treats prompt injection as an access-control problem. Its least-privilege examples are useful, but verify each control against current platform documentation.'
    },
}

