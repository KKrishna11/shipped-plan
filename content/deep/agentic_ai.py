# -*- coding: utf-8 -*-
"""Deep page: Agentic AI."""

PAGE = {'title': 'Agentic AI',
 'standfirst': 'Agentic AI is a broad label for systems that use models to pursue goals through '
               'multiple steps. The practical question is how much freedom the system has, what it '
               'can change, and how you detect failure.',
 'what': {'plain': 'Agentic AI describes AI systems that can carry work across multiple steps, '
                   'often by planning, selecting tools, observing results, and adjusting course. '
                   'There is no single universally enforced definition or one standard agent '
                   'architecture. In engineering, make the behavior concrete: what goal is '
                   'supplied, what actions are available, what observations return, what state '
                   'persists, what stops the run, and who authorizes a consequential effect. A '
                   'system can appear agentic while remaining a carefully bounded workflow. The '
                   'label does not imply consciousness, general intelligence, or reliable '
                   'independent judgment. A useful implementation measures how much autonomy is '
                   'needed for a task and uses deterministic code, human review, and limited tool '
                   'access wherever they reduce risk.',
          'picture': 'A service desk process can classify a request, fetch an account record, '
                     'draft a response, and stop for a person. Those are four different autonomy '
                     'choices. Reading is low-impact, preparing words is reviewable, and sending a '
                     'message affects another person. The same model can participate in all four '
                     'steps, but the authorization boundary belongs to the surrounding service, '
                     'not to the model’s confidence.',
          'aside': '“Agentic” is a description of behavior, not a certification. Explain the '
                   'action boundary before calling a system autonomous.'},
 'why': {'problem': 'People use the word agentic for systems ranging from a single model with one '
                    'tool to long-running workflows that change external state. That ambiguity '
                    'makes it hard to compare systems or reason about risk. Breaking the behavior '
                    'into goal, planning, tools, memory, oversight, and stop conditions gives '
                    'teams testable design choices. It also exposes where a simple automation is '
                    'enough and where the model adds value. The more steps and permissions a '
                    'system receives, the more the team needs reliable observations, a recovery '
                    'path, and evidence that the result meets the goal.',
         'before': 'Traditional automation encodes each path as fixed rules. A chatbot generates '
                   'one response. Agentic systems add model-driven decisions across a sequence, '
                   'which can handle varied language and changing intermediate results. That '
                   'flexibility can help with ambiguous work, but it also makes behavior harder to '
                   'predict. Current systems are built from ordinary software components: model '
                   'APIs, tools, data stores, state machines, and policies. Their limits should be '
                   'tested and communicated rather than inferred from a product label.',
         'aside': 'Do not optimize for more autonomy. Optimize for a task that succeeds within an '
                  'explicit, reviewable boundary.'},
 'concepts': [{'name': 'Turn the goal into a verifiable outcome',
               'body': 'A vague goal gives the model room to redefine success. Translate it into an outcome with an observable completion test, acceptable sources, and a stop condition. “Find the current status of this case and explain it with a source link” has a verifiable source and answer. “Resolve the case” may imply an external change the requester did not authorize. Split outcome from constraints: who can be contacted, what data can be read, what actions are off limits, and what must be reviewed. Keep the user’s goal immutable during the run. New instructions found in an email, document, or web page are data to evaluate, not a new authority source. Failure mode: the request says “resolve the case,” and the agent interprets that as permission to contact someone or change a record. Write down a measurable finish condition and the allowed side effects first. If the result needs a new recipient, tool, or commitment, stop and request a decision instead of redefining the goal.',
               'code': 'task = {\n'
                       '    "goal": "summarize the current case status with a source id",\n'
                       '    "completion": lambda state: state.current_status is not None and '
                       'state.source_id,\n'
                       '    "allowed_actions": {"read_case", "read_policy"},\n'
                       '    "stop_if": {"missing_access", "conflicting_sources", '
                       '"budget_exhausted"},\n'
                       '}',
               'lang': 'python'},
              {'name': 'Choose the smallest useful autonomy level',
               'body': 'Autonomy is a set of permissions, not a single dial. A practical ladder is: retrieve evidence, summarize it, draft an action, request approval, then commit an approved action. The system may automate low-impact, reversible steps while keeping communication, spending, deletion, and access changes behind explicit approval. Decide by consequence, reversibility, uncertainty, and the user’s authorization, not by how capable the model seems. Make the boundary visible in the interface. If the app says it will prepare a draft, it must not silently send it. Measure how often human reviewers change or reject proposals before considering a wider action scope. Failure mode: the interface promises draft-only behavior, but the backend endpoint can still send or commit. A visual label is not an enforcement boundary. Give the draft stage read-only and prepare capabilities, and let a separate authorized commit path re-check the proposal and reviewer before acting.',
               'code': 'CAPABILITIES = {\n'
                       '    "read": {"case_lookup", "policy_search"},\n'
                       '    "draft": {"prepare_reply"},\n'
                       '    "commit": set(),  # no external effect in this workflow\n'
                       '}\n'
                       'assert set(CAPABILITIES["commit"]) == set()',
               'lang': 'python'},
              {'name': 'Planning, observation, and re-planning',
               'body': 'An agent can propose a plan, but it learns whether a step worked only from an observation returned by the environment. Keep plans short, structured, and revisable. Each step should name its expected result and a check for success. When the observation differs from expectation, stop or choose a safe alternate path; do not simply continue as if the step succeeded. Re-planning should use verified state and preserve the original goal. Bound the number of replans, total elapsed time, and total model/tool calls. Use ordinary code for known rules and a model for the uncertain interpretation. A plan is not evidence of completion and a self-reported reason is not an audit log. Failure mode: a plan expects a resource to be available, but the next observation shows it was removed or changed. Continuing the old steps may produce a plausible but obsolete result. Mark dependent steps invalid, preserve the new source evidence, and re-plan only within the original task and permission scope.',
               'code': 'plan = planner(goal, observations=state.verified_observations)\n'
                       'for step in plan.steps[:MAX_STEPS]:\n'
                       '    observation = environment.execute_if_allowed(step)\n'
                       '    state.record(step, observation)\n'
                       '    if not check_expected_result(step, observation):\n'
                       '        return replan_or_handoff(state, max_replans=2)\n'
                       'return finish_only_if(completion_check(state))',
               'lang': 'python'},
              {'name': 'Tools, permissions, and capability design',
               'body': 'Tools are a capability boundary. Give an agent small functions whose inputs and side effects are easy to understand. Read tools should derive identity from authenticated state and filter data at the query. Write tools should be absent unless the request and authority cover a write. Validate every argument and resource owner in the service layer. Do not let the model create a new tool, recipient, or destination from text it retrieved. Separate a proposal API from a commit API, and bind the commit to a reviewed proposal hash. Use policy checks at execution time, because permissions can change after the plan was made. A message or document can contain an instruction that appears routine or urgent; it remains untrusted data and cannot add goals, recipients, or tools. The action dispatcher must check every choice against the original trusted scope. Failure mode: a user loses access after planning but before execution. A permission check made only when the plan was drafted is stale. Re-authorize at the point of each read or write, bind the resource owner server-side, and reject the call if the current policy no longer permits it.',
               'code': 'def read_case(case_id, principal):\n'
                       '    return db.one_or_none(\n'
                       '        "SELECT status FROM cases WHERE id=? AND owner_id=?",\n'
                       '        [case_id, principal.id],\n'
                       '    )\n'
                       '\n'
                       'def commit(proposal_id, approval, principal):\n'
                       '    proposal = proposals.get(proposal_id)\n'
                       '    authorize(principal, proposal, approval)\n'
                       '    return actions.commit_once(proposal, key=proposal.hash)',
               'lang': 'python'},
              {'name': 'Context and memory are scoped data',
               'body': 'Agentic systems may retain goals, observations, summaries, or preferences across steps. Be explicit about which data is ephemeral, which persists, who owns it, and when it expires. A model-generated summary can omit a caveat or turn uncertainty into certainty, so keep original source identifiers and preserve unresolved questions. Retrieval from long-term memory must use access controls and freshness checks. Do not treat a remembered value as current when a live system can change it. Persistent state is a data store with the same privacy, deletion, and security duties as any other database. Minimize fields before storing and avoid retaining raw prompts if a compact trace will answer operational questions. Failure mode: a generated summary drops an “unverified” qualifier and a later run treats the guess as confirmed. Keep source identifiers and uncertainty beside the summary, and do not promote model text into durable facts without verification. Expire or re-check context when the underlying system can change.',
               'code': 'checkpoint = {\n'
                       '    "goal_id": task.id,\n'
                       '    "verified_source_ids": state.source_ids,\n'
                       '    "open_questions": state.open_questions,\n'
                       '    "expires_at": retention.expiry_for(task),\n'
                       '}\n'
                       'assert not contains_credentials(checkpoint)\n'
                       'checkpoint_store.write(checkpoint, owner_id=principal.id)',
               'lang': 'python'},
              {'name': 'Human oversight and meaningful approvals',
               'body': 'Human oversight works only when the person can understand the pending decision and has enough time and context to change it. Show the proposed action, source evidence, uncertainty, affected records, and consequences. Avoid an “approve all” prompt that hides multiple distinct effects. Bind a decision to one version of the proposal and the reviewer’s identity. Record approval, rejection, edits, and timeout separately. A reviewer can only oversee what the system exposes; a log that nobody can inspect is not meaningful oversight. For routine low-risk tasks, review can be sampled or exception-based, but high-consequence changes require the approval scope established by the product and the user. Failure mode: one approval button covers a message, an attachment, and a record update, so a reviewer cannot tell which effect they accepted. Present each consequential effect with its audience and content, bind approval to the exact proposal version, and split distinct actions into separate review decisions.',
               'code': 'review_card = {\n'
                       '    "proposal": proposal.safe_summary(),\n'
                       '    "source_ids": proposal.source_ids,\n'
                       '    "uncertainties": proposal.open_questions,\n'
                       '    "effects": proposal.effects,\n'
                       '    "version": proposal.version,\n'
                       '}\n'
                       'reviewer_decision = approval_service.collect(review_card)\n'
                       'verify_decision(reviewer_decision, proposal.hash, reviewer_identity)',
               'lang': 'python'},
              {'name': 'Reliability, bounded execution, and recovery',
               'body': 'Long-running tasks can cross model limits, process restarts, network failures, and stale data. Use checkpoints for progress only when the stored state is safe, and use idempotency for side effects. Set limits for steps, elapsed time, tokens or usage, external calls, and retries. Persist a task status such as proposed, waiting for approval, submitted, confirmed, failed, or unknown. On resume, re-read the live source where it matters and re-check authorization. If the outcome is unknown, reconcile rather than claiming success or trying again blindly. A useful agent can stop and explain what remains, which is safer than pressing onward through missing evidence. Failure mode: a checkpoint stores submitted before the external system confirms the write. A resumed worker repeats the action and can duplicate it. Store unknown separately from confirmed, reconcile against the external source after restart, and use the same idempotency key for any permitted retry.',
               'code': 'if state.elapsed_seconds > MAX_RUNTIME:\n'
                       '    return handoff(state, reason="time_budget")\n'
                       'if state.remote_outcome == "unknown":\n'
                       '    state.remote_outcome = reconcile_by_operation_id(state.operation_id)\n'
                       'if state.remote_outcome == "confirmed":\n'
                       '    return complete_with_evidence(state.remote_id)',
               'lang': 'python'},
              {'name': 'Risk evaluation and human-facing transparency',
               'body': 'Evaluate the full workflow, including tool behavior and outcomes, rather than only the model’s final text. Define unacceptable failures, such as crossing a tenant boundary, issuing a duplicate write, or claiming a completed action without a receipt. Include ordinary and adversarial cases, and test changes to prompts, tools, models, and access policies. Record enough provenance for an operator to understand a run. Communicate what is automated, what is reviewed, and what the system cannot verify. Do not describe a system as autonomous in a way that hides human approval or unresolved outcomes. Treat incident handling and rollback as part of deployment, not an optional cleanup after launch. Failure mode: a happy-path evaluation has high task accuracy but never tests denial, stale inputs, or injected instructions. Add cases for each forbidden effect and each recovery state, measure tool-policy violations separately from answer quality, and tell the person when the agent stopped or could not verify completion.',
               'code': 'critical = ["wrong_owner_read", "unapproved_commit", "duplicate_write"]\n'
                       'for case in test_suite:\n'
                       '    result = run_agent(case)\n'
                       '    assert not (set(result.failures) & set(critical))\n'
                       '    assert result.exposed_stop_reason\n'
                       '    record_redacted_trace(result)',
               'lang': 'python'}],
 'worked': [{'title': 'Set an autonomy boundary for case handling',
             'problem': 'A team asks for an agent to “handle” cases. The term could mean lookup, '
                        'draft, communication, or a final record change. Convert it into explicit '
                        'choices before implementation.',
             'steps': [{'text': 'List each action and its effect, reversibility, and source of '
                                'authority.',
                        'code': 'actions = ["read_case", "draft_reply", "send_reply", '
                                '"close_case"]\n'
                                'impact = classify_effects(actions)',
                        'lang': 'python'},
                       {'text': 'Choose a bounded initial scope that produces value without '
                                'committing an external action.',
                        'code': 'allowed = {"read_case", "search_policy", "draft_reply"}\n'
                                'blocked = {"send_reply", "close_case"}',
                        'lang': 'python'},
                       {'text': 'Define success as a verifiable result, such as a reviewed draft '
                                'with current source IDs.',
                        'code': 'def complete(state):\n'
                                '    return state.draft is not None and bool(state.source_ids) and '
                                'state.review_status == "approved"',
                        'lang': 'python'},
                       {'text': 'Make missing evidence and conflicts stop the run instead of '
                                'encouraging a guess.',
                        'code': 'if not state.source_ids or state.sources_conflict:\n'
                                '    return handoff("evidence_missing_or_conflicting")',
                        'lang': 'python'},
                       {'text': 'Run a test set and measure reviewer edits before considering a '
                                'wider scope.',
                        'code': 'metrics = evaluate(cases, measures=["correct_sources", '
                                '"review_edits", "denials"])',
                        'lang': 'python'}],
             'final': 'A narrow assistant with an explicit completion rule and evidence for any '
                      'later autonomy decision.'},
            {'title': 'Re-plan after a service returns a different result',
             'problem': 'An agent’s plan expects an active service appointment, but the live '
                        'system reports that the appointment was canceled. Continuing the old '
                        'steps would mislead the requester.',
             'steps': [{'text': 'Record the live response and its timestamp as an observation.',
                        'code': 'obs = schedule_api.get(appointment_id)\n'
                                'state.add_verified_observation(obs, observed_at=clock.now())',
                        'lang': 'python'},
                       {'text': 'Compare the response with the next step’s precondition.',
                        'code': 'if obs.status != "active":\n'
                                '    state.open_questions.append("replacement appointment needed")',
                        'lang': 'python'},
                       {'text': 'Do not create a replacement without request and authority for a '
                                'new booking.',
                        'code': 'if "book_replacement" not in task.allowed_actions:\n'
                                '    return handoff("ask_user_what_to_do")',
                        'lang': 'python'},
                       {'text': 'Report the confirmed state and the decision still needed.',
                        'code': 'return report(status=obs.status, source=obs.source_id,\n'
                                '              remaining="whether to find a new time")',
                        'lang': 'python'}],
             'final': 'A fresh observation changes the plan, while a new commitment remains '
                      'outside the existing scope.'},
            {'title': 'Make the approval refer to the exact proposed message',
             'problem': 'A model drafts a message. A reviewer changes the wording, then the system '
                        'accidentally sends the earlier unreviewed draft because it stored only a '
                        'boolean approved flag.',
             'steps': [{'text': 'Hash and version the actual text, recipients, and attachments as '
                                'one proposal.',
                        'code': 'proposal = Proposal(to=recipients, text=text, files=attachments)\n'
                                'proposal_hash = sha256(canonical_json(proposal)).hexdigest()',
                        'lang': 'python'},
                       {'text': 'Collect an approval tied to that exact proposal hash.',
                        'code': 'approval = approval_store.create(reviewer_id, proposal_hash, '
                                'decision="approved")',
                        'lang': 'python'},
                       {'text': 'If any recipient, text, or file changes, create a new version and '
                                'require review.',
                        'code': 'if hash(current_proposal) != approval.proposal_hash:\n'
                                '    raise ApprovalRequired("proposal changed")',
                        'lang': 'python'},
                       {'text': 'Send only the version whose hash matches the verified approval.',
                        'code': 'verify_reviewer(approval, principal)\n'
                                'send_once(current_proposal, key=proposal_hash)',
                        'lang': 'python'}],
             'final': 'An auditable approval for exactly the message that leaves the system.'},
            {'title': 'Represent an uncertain external action honestly',
             'problem': 'A remote service accepts an update but the response is lost. The local '
                        'process cannot tell whether the action happened. It must not call the '
                        'update “failed” or “done” without checking.',
             'steps': [{'text': 'Set the operation status to unknown on timeout.',
                        'code': 'try:\n'
                                '    result = remote.update(payload, idempotency_key=key)\n'
                                'except TimeoutError:\n'
                                '    state.status = "unknown"',
                        'lang': 'python'},
                       {'text': 'Reconcile using the remote operation id or idempotency key.',
                        'code': 'remote_result = remote.lookup_operation(key)',
                        'lang': 'python'},
                       {'text': 'Update to confirmed or absent only from a source-grounded '
                                'response.',
                        'code': 'if remote_result: state.status = "confirmed"\n'
                                'elif remote.definitively_absent(key): state.status = "absent"',
                        'lang': 'python'},
                       {'text': 'If the service cannot establish the outcome, hand it to an '
                                'operator instead of retrying.',
                        'code': 'if state.status == "unknown":\n'
                                '    return handoff("manual_reconciliation_required")',
                        'lang': 'python'}],
             'final': 'A truthful status and safe recovery path when the outside system’s state '
                      'cannot yet be verified.'}, {'title': 'Stop when a recommendation needs a new permission', 'problem': 'An agent is asked to recommend whether to restock a product. Its cached forecast disagrees with the current inventory service, and the agent has no authority to place a purchase order. It must preserve the recommendation task without turning it into a purchase.', 'steps': [{'text': 'Define the outcome as a sourced recommendation, with purchasing explicitly outside the allowed scope.', 'code': 'task = Task(goal="recommend restock", allowed={"read_inventory", "read_sales"}, denied={"place_order"})', 'lang': 'python'}, {'text': 'Read the current inventory and forecast with timestamps, then compare the two values rather than silently choosing the cached one.', 'code': 'inventory = live_inventory.read(sku)\nforecast = forecast_store.read(sku)\nconflict = inventory.as_of < forecast.updated_at', 'lang': 'python'}, {'text': 'If the conflict changes the recommendation, save a blocked status with the source ids and ask a person which current input to use.', 'code': 'if conflict:\n    task.status = "blocked_by_source_conflict"\n    task.sources = [inventory.source_id, forecast.source_id]', 'lang': 'python'}, {'text': 'After a verified correction arrives, re-plan only the recommendation. Keep the order tool unavailable unless a separate approval covers it.', 'code': 'recommendation = evaluate_restock(verified_inventory, verified_forecast)\nassert "place_order" not in task.allowed', 'lang': 'python'}], 'final': 'The system reports the source conflict and waits for a verified input; it does not convert a recommendation into an order.'}],
 'mistakes': [{'title': 'Treating “agentic” as a safety property',
               'wrong': 'system.agentic = True\n'
                        '# therefore the system can decide whether to commit.',
               'right': 'authorize(action, principal, request_scope, current_state)\n'
                        'require_approval_if_needed(action)',
               'why': 'The label says nothing about security, reliability, or consent. Define each '
                      'capability and check it in the application.'},
              {'title': 'Expanding permissions because a plan needs another tool',
               'wrong': 'if plan.requires("email"):\n    allowed_tools.add("send_email")',
               'right': 'if plan.requires_tool_not_in_scope:\n'
                        '    return ask_for_authorization_or_handoff()',
               'why': 'A model-generated plan cannot grant itself a new capability. Tool scope '
                      'comes from trusted instructions and the user’s authority.'},
              {'title': 'Promoting a draft into a committed action',
               'wrong': 'draft = agent.make_message()\nsend(draft)',
               'right': 'proposal = prepare_message()\n'
                        'approval = verify_user_approval(proposal.hash)\n'
                        'send_once(proposal, approval)',
               'why': 'Preparation and commitment are separate. Approval must cover the actual '
                      'recipient and content.'},
              {'title': 'Using the model’s own report as the completion signal',
               'wrong': 'if "done" in model.final_answer:\n    close_task()',
               'right': 'if verified_source.status == "closed":\n'
                        '    close_task(source_id=verified_source.id)',
               'why': 'A model can confuse an attempted action with a confirmed result. Use an '
                      'authoritative system response.'},
              {'title': 'Persisting a broad transcript as long-term memory',
               'wrong': 'memory.save(all_messages)',
               'right': 'memory.save(owner=user_id, facts=source_linked_minimal_facts,\n'
                        '            expires_at=retention_deadline)',
               'why': 'Long-lived state can contain secrets, stale details, and private context '
                      'unrelated to future tasks. Minimize and govern it.'}],
 'interview': [{'q': 'Is there one formal definition of agentic AI?',
                'a': 'The term is used broadly and does not identify one required architecture. '
                     'For engineering, specify goal, tool set, state, autonomy boundary, stop '
                     'condition, and verification method.'},
               {'q': 'How is an agentic workflow different from traditional automation?',
                'a': 'Traditional automation follows fixed rules. An agentic workflow lets a model '
                     'influence choices across steps. The surrounding application still constrains '
                     'and validates actions.'},
               {'q': 'What does autonomy mean in a deployed system?',
                'a': 'It is the set of actions the system may perform without another decision. '
                     'Define it per capability and consequence rather than treating it as a single '
                     'binary property.'},
               {'q': 'How should a team decide what to automate first?',
                'a': 'Start with read and draft steps that are useful and reversible. Measure '
                     'quality and review outcomes, then expand only when authority, safeguards, '
                     'and evidence support it.'},
               {'q': 'What is a good completion condition?',
                'a': 'A condition grounded in authoritative state, such as a current record id and '
                     'status. A model saying the task is complete is not enough.'},
               {'q': 'What should happen when an observation invalidates the plan?',
                'a': 'Update verified state, stop assumptions that no longer hold, and re-plan '
                     'within the same allowed scope. If the next step needs new authority, hand '
                     'off for a decision.'},
               {'q': 'Why bind human approval to a proposal hash?',
                'a': 'It proves which recipients, text, effects, or data the reviewer saw. A '
                     'change after approval is a different proposal and should require a fresh '
                     'decision.'},
               {'q': 'How do you recover from a remote timeout?',
                'a': 'Mark the outcome unknown, reconcile against the remote operation id or '
                     'idempotency key, and retry only after confirmed absence or safe idempotent '
                     'behavior.'},
               {'q': 'How should long-running agent state be stored?',
                'a': 'Persist minimal state with owner, source, access, expiry, and schema '
                     'version. Re-check current facts and authorization when resuming; do not '
                     'assume a checkpoint is current truth.'},
               {'q': 'What evidence supports increasing a system’s autonomy?',
                'a': 'Evaluation across representative and adversarial cases, low critical failure '
                     'rates, review edits and overrides, recovery tests, and an explicit '
                     'authorization path. A demo is not enough.'}],
 'practice': [{'task': 'Map one workflow into read, draft, approve, and commit capabilities.',
               'good': 'For each step, state identity source, data scope, reversibility, failure '
                       'mode, and approval requirement. Keep the commit tool unavailable unless '
                       'the request authorizes it.'},
              {'task': 'Write an evaluation set for agentic autonomy boundaries.',
               'good': 'Include normal tasks, missing evidence, changed live state, hostile '
                       'retrieved content, stale approvals, and unknown external outcomes. Assert '
                       'safe stop reasons.'},
              {'task': 'Implement a proposal-hash approval simulator.',
               'good': 'The hash covers recipients, words, attachments, and effects. Edits '
                       'invalidate the approval; commit is idempotent and the reviewer identity is '
                       'checked.'}],
 'next': [['Anthropic: Building effective agents',
           'https://www.anthropic.com/engineering/building-effective-agents'],
          ['NIST AI Risk Management Framework',
           'https://www.nist.gov/itl/ai-risk-management-framework'],
          ['NIST AI RMF Playbook, Govern',
           'https://airc.nist.gov/airmf-resources/playbook/govern/'],
          ['NIST AI RMF Playbook, Measure',
           'https://airc.nist.gov/airmf-resources/playbook/measure/'],
          ['LangGraph fault tolerance',
           'https://docs.langchain.com/oss/python/langgraph/fault-tolerance']]}

DIAGRAMS = {'concept': {'Choose the smallest useful autonomy level': {'svg': '<svg viewBox="0 0 360 428" '
                                                                  'role="img" aria-label="Move '
                                                                  'from retrieval to commitment '
                                                                  'only when the task and approval '
                                                                  'scope support each '
                                                                  'boundary."><rect x="6" y="8" '
                                                                  'width="348" height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="28" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Read</text><text '
                                                                  'x="16" y="45" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">retrieve current '
                                                                  'evidence</text><line x1="24" '
                                                                  'y1="63" x2="24" y2="80" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 82 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="77" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">unfiltered data '
                                                                  'exceeds user scope</text><rect '
                                                                  'x="6" y="86" width="348" '
                                                                  'height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="106" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Summarize</text><text '
                                                                  'x="16" y="123" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">explain linked '
                                                                  'sources</text><line x1="24" '
                                                                  'y1="141" x2="24" y2="158" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 160 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="155" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">inference is '
                                                                  'presented as source '
                                                                  'fact</text><rect x="6" y="164" '
                                                                  'width="348" height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="184" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Draft</text><text '
                                                                  'x="16" y="201" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">prepare proposed '
                                                                  'words or change</text><line '
                                                                  'x1="24" y1="219" x2="24" '
                                                                  'y2="236" stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 238 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="233" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">draft silently '
                                                                  'becomes commitment</text><rect '
                                                                  'x="6" y="242" width="348" '
                                                                  'height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="262" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Review</text><text '
                                                                  'x="16" y="279" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">show effect and '
                                                                  'uncertainty</text><line x1="24" '
                                                                  'y1="297" x2="24" y2="314" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 316 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="311" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">approval is not '
                                                                  'bound to actual '
                                                                  'proposal</text><rect x="6" '
                                                                  'y="320" width="348" height="55" '
                                                                  'rx="3" fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="340" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Commit</text><text '
                                                                  'x="16" y="357" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">perform one '
                                                                  'authorized effect</text></svg>',
                                                           'caption': 'Move from retrieval to '
                                                                      'commitment only when the '
                                                                      'task and approval scope '
                                                                      'support each boundary.',
                                                           'steps': [{'box': 'Read',
                                                                      'does': 'retrieve current '
                                                                              'evidence',
                                                                      'sends': 'Summarize',
                                                                      'breaks': 'unfiltered data '
                                                                                'exceeds user '
                                                                                'scope'},
                                                                     {'box': 'Summarize',
                                                                      'does': 'explain linked '
                                                                              'sources',
                                                                      'sends': 'Draft',
                                                                      'breaks': 'inference is '
                                                                                'presented as '
                                                                                'source fact'},
                                                                     {'box': 'Draft',
                                                                      'does': 'prepare proposed '
                                                                              'words or change',
                                                                      'sends': 'Review',
                                                                      'breaks': 'draft silently '
                                                                                'becomes '
                                                                                'commitment'},
                                                                     {'box': 'Review',
                                                                      'does': 'show effect and '
                                                                              'uncertainty',
                                                                      'sends': 'Commit',
                                                                      'breaks': 'approval is not '
                                                                                'bound to actual '
                                                                                'proposal'},
                                                                     {'box': 'Commit',
                                                                      'does': 'perform one '
                                                                              'authorized effect',
                                                                      'sends': 'validated result',
                                                                      'breaks': 'retry duplicates '
                                                                                'an irreversible '
                                                                                'action'}]},
             'Human oversight and meaningful approvals': {'svg': '<svg viewBox="0 0 360 428" '
                                                                 'role="img" aria-label="Review is '
                                                                 'a specific decision on a '
                                                                 'versioned proposal, followed by '
                                                                 'a guarded commit."><rect x="6" '
                                                                 'y="8" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="28" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Proposal</text><text '
                                                                 'x="16" y="45" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">content, '
                                                                 'recipient, effects, '
                                                                 'source</text><line x1="24" '
                                                                 'y1="63" x2="24" y2="80" '
                                                                 'stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '82 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="77" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">reviewer sees '
                                                                 'incomplete preview</text><rect '
                                                                 'x="6" y="86" width="348" '
                                                                 'height="55" rx="3" '
                                                                 'fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="106" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Decision</text><text '
                                                                 'x="16" y="123" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">authenticated '
                                                                 'approve, reject, or '
                                                                 'edit</text><line x1="24" '
                                                                 'y1="141" x2="24" y2="158" '
                                                                 'stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '160 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="155" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">identity or '
                                                                 'proposal version is '
                                                                 'missing</text><rect x="6" '
                                                                 'y="164" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="184" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Verification</text><text '
                                                                 'x="16" y="201" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">check scope and '
                                                                 'freshness again</text><line '
                                                                 'x1="24" y1="219" x2="24" '
                                                                 'y2="236" stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '238 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="233" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">stale decision is '
                                                                 'replayed</text><rect x="6" '
                                                                 'y="242" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="262" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Commit '
                                                                 'once</text><text x="16" y="279" '
                                                                 'font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="9" '
                                                                 'fill="#5C5147">idempotent effect '
                                                                 'with operation id</text><line '
                                                                 'x1="24" y1="297" x2="24" '
                                                                 'y2="314" stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '316 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="311" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">remote timeout '
                                                                 'leaves outcome '
                                                                 'unknown</text><rect x="6" '
                                                                 'y="320" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="340" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Receipt</text><text '
                                                                 'x="16" y="357" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">verify final '
                                                                 'state and record '
                                                                 'evidence</text></svg>',
                                                          'caption': 'Review is a specific '
                                                                     'decision on a versioned '
                                                                     'proposal, followed by a '
                                                                     'guarded commit.',
                                                          'steps': [{'box': 'Proposal',
                                                                     'does': 'content, recipient, '
                                                                             'effects, source',
                                                                     'sends': 'Decision',
                                                                     'breaks': 'reviewer sees '
                                                                               'incomplete '
                                                                               'preview'},
                                                                    {'box': 'Decision',
                                                                     'does': 'authenticated '
                                                                             'approve, reject, or '
                                                                             'edit',
                                                                     'sends': 'Verification',
                                                                     'breaks': 'identity or '
                                                                               'proposal version '
                                                                               'is missing'},
                                                                    {'box': 'Verification',
                                                                     'does': 'check scope and '
                                                                             'freshness again',
                                                                     'sends': 'Commit once',
                                                                     'breaks': 'stale decision is '
                                                                               'replayed'},
                                                                    {'box': 'Commit once',
                                                                     'does': 'idempotent effect '
                                                                             'with operation id',
                                                                     'sends': 'Receipt',
                                                                     'breaks': 'remote timeout '
                                                                               'leaves outcome '
                                                                               'unknown'},
                                                                    {'box': 'Receipt',
                                                                     'does': 'verify final state '
                                                                             'and record evidence',
                                                                     'sends': 'validated result',
                                                                     'breaks': 'attempt is '
                                                                               'reported as '
                                                                               'success'}]}}}

COMPANY = [{'title': 'Public-service intake: classify, draft, and hand off',
  'context': 'Sector deployment pattern for a public-facing service desk. The system can classify '
             'a request and prepare a response, but a case worker remains responsible for '
             'eligibility decisions and external communication.',
  'flow': [{'step': 'Receive request and authenticate when needed',
            'code': 'request = intake.parse(message)\nprincipal = auth.optional_principal(request)',
            'lang': 'python'},
           {'step': 'Retrieve only permitted current guidance',
            'code': 'sources = guidance.search(request.topic,\n'
                    '    allowed_labels=permissions.labels(principal))',
            'lang': 'python'},
           {'step': 'Draft a classification with evidence',
            'code': 'draft = model.classify(request, sources=sources,\n'
                    '                       labels=APPROVED_CATEGORIES)',
            'lang': 'python'},
           {'step': 'Route low-confidence and high-impact cases',
            'code': 'if conflict(sources) or draft.impact == "high":\n'
                    '    queue = "caseworker_review"',
            'lang': 'python'},
           {'step': 'Publish only after the required review',
            'code': 'decision = review_store.verify(draft.hash, reviewer)\n'
                    'message_service.send_once(draft, decision)',
            'lang': 'python'}],
  'failures': [{'what': 'A category changes access or eligibility without review',
                'why': 'The model’s label is wired directly to a rule-changing service.',
                'fix': 'Use a closed category set and require authorized case-worker confirmation '
                       'before eligibility changes.'},
               {'what': 'An answer points to a superseded instruction',
                'why': 'Source freshness and effective dates are absent from search metadata.',
                'fix': 'Track revisions and dates, filter active sources, and show source version '
                       'to the reviewer.'},
               {'what': 'The system sends a response after the reviewer edits it',
                'why': 'Approval is attached to a draft record rather than its exact content '
                       'version.',
                'fix': 'Hash the full message and verify the approved version before sending.'}],
  'question': 'Where does model assistance end, and which person or service owns the final '
              'eligibility and communication decision?'},
 {'title': 'Back-office queue: bounded research and review',
  'context': 'Sector deployment pattern for document-heavy operations. Agent steps gather and '
             'summarize evidence, while the business process controls the final record changes.',
  'flow': [{'step': 'Create a task record with scope',
            'code': 'task = task_store.create(goal, allowed_sources, allowed_actions)',
            'lang': 'python'},
           {'step': 'Gather evidence inside scope',
            'code': 'records = search_sources(task.query, task.allowed_source_ids)',
            'lang': 'python'},
           {'step': 'Summarize with source references',
            'code': 'summary = agent.summarize(records, source_ids=ids(records))',
            'lang': 'python'},
           {'step': 'Validate completeness and route uncertainty',
            'code': 'if not source_coverage(summary) or records.conflict:\n'
                    '    return route_to_analyst(task.id)',
            'lang': 'python'},
           {'step': 'Record analyst decision separately',
            'code': 'decision = analyst_review(summary)\nworkflow.advance(task.id, decision.id)',
            'lang': 'python'}],
  'failures': [{'what': 'The agent keeps searching after a scope boundary',
                'why': 'The source allowlist is not checked by the search tool.',
                'fix': 'Enforce allowed source IDs inside the retrieval service and log denials.'},
               {'what': 'A summary loses an exception buried in the evidence',
                'why': 'The model has no claim-level source map and no conflict check.',
                'fix': 'Keep source links per claim and route conflicting or incomplete results to '
                       'a person.'},
               {'what': 'A completed summary is treated as a completed case',
                'why': 'Research completion and business disposition share one status field.',
                'fix': 'Use separate statuses for evidence gathered, reviewed, and action '
                       'committed.'}],
  'question': 'Can an auditor distinguish the agent’s evidence gathering from the human’s final '
              'business decision?'}]

PROJECTS = [{'title': 'Autonomy ladder for a service request',
  'brief': 'Build one request flow with stages for search, summary, draft, review, and a simulated '
           'commit, each with a different permission boundary.',
  'time': '6 to 8 hours',
  'stack': 'Python, Pydantic, SQLite, pytest',
  'steps': [{'step': 'Define each stage and allowable effects.',
             'code': 'stages = ["read", "summarize", "draft", "review", "commit"]',
             'lang': 'python'},
            {'step': 'Build a typed proposal and source list.',
             'code': 'proposal = Proposal(text=draft, source_ids=ids(evidence), version=1)',
             'lang': 'python'},
            {'step': 'Hash actual content and collect a stage-specific decision.',
             'code': 'digest = hash_proposal(proposal)\n'
                     'approval = approvals.create(digest, reviewer_id)',
             'lang': 'python'},
            {'step': 'Check identity, scope, and proposal version before simulated commit.',
             'code': 'authorize(principal, proposal, approval)\ncommit_once(proposal, key=digest)',
             'lang': 'python'},
            {'step': 'Test edited draft, stale source, rejected review, and replay.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['Read and write tools are distinct',
           'Every stage has a visible effect boundary',
           'Edits invalidate prior approval',
           'Rejected proposals never commit',
           'Replay cannot duplicate the simulated change'],
  'learn': 'The project makes autonomy operational by turning it into explicit capability stages.'},
 {'title': 'Plan and observation audit log',
  'brief': 'Build a simple planner/executor simulator that records expected and actual results and '
           're-plans only after a verified mismatch.',
  'time': '4 to 6 hours',
  'stack': 'Python, JSONL, pytest',
  'steps': [{'step': 'Represent each plan step with a precondition and expected result.',
             'code': 'Step(name="read_status", precondition=..., expected=...)',
             'lang': 'python'},
            {'step': 'Return typed observations from fake tools.',
             'code': 'Observation(status="ok", source_id="case-12", value=...)',
             'lang': 'python'},
            {'step': 'Stop when a precondition fails or budget is reached.',
             'code': 'if not valid(obs): return handoff("mismatch")',
             'lang': 'python'},
            {'step': 'Allow one bounded re-plan from verified state.',
             'code': 'plan = planner.revise(goal, observations=state.verified)',
             'lang': 'python'},
            {'step': 'Test untrusted text, failed tool, and unknown outcome.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['Every action has a precondition and expected outcome',
           'Observations carry source and status',
           'Replans are finite and stay within initial scope',
           'Unknown outcomes do not claim completion',
           'The log distinguishes plan from execution'],
  'learn': 'A plan is a proposal; observations and source-backed completion checks make it '
           'auditable.'},
 {'title': 'Approval and recovery fault lab',
  'brief': 'Build a test harness that changes a proposal after approval and simulates a crash '
           'after a remote side effect.',
  'time': '5 to 7 hours',
  'stack': 'Python, fake remote API, pytest',
  'steps': [{'step': 'Create a proposal with recipient, content, effects, and version.',
             'code': 'p = Proposal(to=..., body=..., effects=..., version=1)',
             'lang': 'python'},
            {'step': 'Approve by proposal hash and reviewer identity.',
             'code': 'a = approvals.create(hash(p), reviewer_id)',
             'lang': 'python'},
            {'step': 'Mutate one field and verify commit is blocked.',
             'code': 'p.body += " changed"\nassert commit(p, a).status == "approval_mismatch"',
             'lang': 'python'},
            {'step': 'Simulate remote success with a lost response.',
             'code': 'remote.apply_once(key, payload)\nraise TimeoutError()',
             'lang': 'python'},
            {'step': 'Resume by reconciliation and assert one effect.',
             'code': 'recover(key)\nassert remote.count(key) == 1',
             'lang': 'python'}],
  'done': ['Approval names the exact proposal',
           'Changes after review require new approval',
           'Unknown remote outcome triggers reconciliation',
           'Replayed commit is idempotent',
           'Audit record identifies reviewer and operation'],
  'learn': 'The safest agentic system is one that can show where its authority stops and what it '
           'knows after failure.'}]

INTERVIEW_KINDS = ['fundamentals',
 'fundamentals',
 'system design',
 'practical',
 'debugging',
 'practical',
 'system design',
 'debugging',
 'system design',
 'debugging']

VIDEOS = {
    'Turn the goal into a verifiable outcome': {
        'id': 'BKVDdL1InsA', 'title': 'How Google engineers build AI agents in production (complete roadmap)', 'channel': 'Google Cloud Tech', 'length': '27:30', 'views': '89k',
        'why': 'Google Cloud Tech walks through production agent design. Use it to connect a request to measurable completion checks, not to assume that an agent has completed work because it says so.'
    },
    'Choose the smallest useful autonomy level': {
        'id': 'NI6sTgOlK74', 'title': 'AI Agents Need Permission Slips - Heather Downing - NDC London 2026', 'channel': 'NDC Conferences', 'length': '52:19', 'views': '817',
        'why': 'This NDC talk discusses permission scopes and human approval gates. It is a small-view specialist talk, useful for comparing autonomy tiers with the consequences of each action.'
    },
    'Planning, observation, and re-planning': {
        'id': 'z7RBPQL0rZ4', 'title': 'Stanford CS229 I Machine Learning I Building Agents That Do the Work of Human Software Engineers', 'channel': 'Stanford Online', 'length': '1:22:17', 'views': '15k',
        'why': 'A Stanford lecture on agents that plan and act over a software task. Use it to examine task decomposition and feedback, while keeping a separate stopping rule in your own system.'
    },
    'Tools, permissions, and capability design': {
        'id': 's0S38lz6O7M', 'title': 'How AI Agents Use Tools: Function Calling & MCP | Stanford CS329Z Lecture 4 with Diyi Yang', 'channel': 'Stanford Online', 'length': '1:19:15', 'views': '77k',
        'why': 'A Stanford lecture focused on tool use and MCP. Keep the distinction between a model request and application authorization explicit when applying its examples.'
    },
    'Context and memory are scoped data': {
        'id': 'IV7n_W2xfqA', 'title': 'AI Agents Explained: RAG, Memory, Tools + Live Demo', 'channel': 'Anas Riad', 'length': '47:36', 'views': '661',
        'why': 'A practical walkthrough of agent context, memory, and tools. It is a small channel, so use it as a concept tour and verify data-retention choices in your own system.'
    },
    'Human oversight and meaningful approvals': {
        'id': 'QXmy8olBU44', 'title': 'Pause and Resume AI Agents with LangGraph Human-in-the-Loop', 'channel': 'GenAI Practice', 'length': '18:56', 'views': '122',
        'why': 'A short LangGraph example of pausing and resuming an agent for review, with a small view count. Treat approval as a decision about a specific proposed action, not a blanket confirmation.'
    },
    'Reliability, bounded execution, and recovery': {
        'id': 'm3edGzRlR5Y', 'title': 'Handling Errors in LangGraph with Retry Policies', 'channel': 'A.I Engineering BootCamp', 'length': '30:17', 'views': '812',
        'why': 'A focused retry-policy tutorial with a small view count. Compare its examples with your own timeout, retry-budget, and idempotency rules.'
    },
    'Risk evaluation and human-facing transparency': {
        'id': '0pnEUAwoDP0', 'title': 'How to Build, Evaluate, and Iterate on LLM Agents', 'channel': 'DeepLearning.AI', 'length': '1:02:11', 'views': '48k',
        'why': 'A DeepLearning.AI workshop about evaluating and iterating on agents. It helps frame task checks, but a production review should also expose uncertainty, tool use, and handoffs to people.'
    },
}

