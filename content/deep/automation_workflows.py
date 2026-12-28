"""Deep page: Automation Workflows."""
from diagrams import chain, steps

PAGE = {'title': 'Automation Workflows',
 'standfirst': 'A workflow connects a trigger, data checks, actions, and a failure path so routine work can '
               'move without a person copying values between systems. The useful part is not the canvas. It '
               'is the contract around retries, approvals, credentials, duplicate events, ownership, and '
               'recovery.',
 'what': {'plain': 'An automation workflow is a sequence or graph of steps that starts from an event, '
                   'schedule, or person and moves data or work between systems. A basic flow might read a '
                   'submitted request, validate fields, route it to an approver, update a record, and notify '
                   'the requester. Products such as Power Automate and n8n provide visual editors and '
                   'connectors, while a custom service or orchestrator gives more control over versioning, '
                   'testing, and runtime behavior. Each tool has its own limits and execution model, so a '
                   'workflow should not be assumed to have the same retry or transaction behavior '
                   'everywhere. Start with the business outcome and its owner, then choose the smallest tool '
                   'that can meet the reliability, security, and audit needs. For a workflow with real '
                   'financial, legal, or access effects, include a clear human decision point and a way to '
                   'stop or reverse unsafe work.',
          'picture': 'A staff member submits a travel request. The flow checks required fields, records the '
                     'request ID, routes it to the correct manager, waits for an explicit decision, updates '
                     'the request state, and tells the employee what happened. If the manager connector '
                     'times out, the workflow should not create a second approval or silently mark the '
                     'request approved. The execution record needs to show whether the approval was created, '
                     'whether the response arrived, and which step owns the next action.',
          'aside': 'A green success badge only says the workflow engine completed its run. It does not prove '
                   'that the right record changed, the right person approved it, or an external system '
                   'accepted the intended result.'},
 'why': {'problem': 'Teams often start with a spreadsheet, a shared mailbox, and a person who copies data '
                    'across two systems. That can work for a small volume, but it becomes slow and hard to '
                    'audit as requests grow. Workflow automation can remove repetitive routing and '
                    'validation, make handoffs visible, and preserve a record of what was attempted. It also '
                    'creates new failure modes: a trigger can fire twice, a connector can be throttled, a '
                    'flow can replay an old event after being re-enabled, a credential can expire, or an '
                    'approval can remain pending after its owner leaves. The workflow needs a business '
                    'owner, an operational owner, a defined failure route, and a safe way to change it.\n'
                    '\n'
                    'Treat each workflow as a small service with an owner, an input contract, and a support '
                    'path. A visual editor can make a flow easy to inspect, but a production change can '
                    'still move sensitive data, create a financial record, or grant access. Keep a short '
                    'runbook with the business owner, technical owner, trigger, connectors, identity, retry '
                    'policy, data retention, and rollback procedure. Review it when the process or identity '
                    'changes, not only when the editor changes.',
         'before': "A macro or script automates one user's steps on one machine. Workflow platforms moved "
                   'that work into shared services with connectors, triggers, approvals, and execution '
                   'history. This makes common cross-system tasks more accessible, but it does not remove '
                   'design work. The team still needs to decide which system owns each record, what counts '
                   'as a duplicate, what happens on a timeout, and whether a person must approve an action. '
                   'Low-code lowers the cost of a first draft, not the cost of a production incident.\n'
                   '\n'
                   'A visual workflow and a general-purpose process orchestrator overlap, but they fit '
                   'different work. A low-code flow is a good fit when the event, connectors, branching, and '
                   'human handoff are well understood and the team needs a quick, reviewable integration. A '
                   'custom service or durable orchestrator is a better fit when state must survive long '
                   'waits, compensation spans many services, throughput or testability is strict, or the '
                   'flow becomes difficult to review on a canvas. Decide who can change each automation and '
                   'how a change is tested before it runs against real records. The choice is not about '
                   'whether low-code is professional enough. It is about whether the platform exposes the '
                   'controls the process needs and whether the owner can support it. If the flow grows, '
                   'extract the complex policy into a tested service while keeping the visual workflow for '
                   'simple intake and notifications.',
         'aside': 'Automate deterministic checks and routing first. Keep judgment, exceptions, and '
                  'high-impact decisions visible to the person who owns them.'},
 'concepts': [{'name': 'Triggers, events, and schedules',
               'body': 'A trigger decides when a workflow run begins. It may react to a webhook or connector '
                       "event, poll a service on a schedule, run at a fixed time, or start from a user's "
                       'button. These modes have different delivery and recovery behavior. A webhook can be '
                       'fast, but the sender may retry when the receiver does not respond. A polling trigger '
                       'can detect changes eventually, but must remember a cursor or timestamp and can '
                       'reread old records after it is turned off or re-enabled. A scheduled flow needs a '
                       'clear timezone and interval boundary. A manual trigger has an initiating person and '
                       'should capture who started it. Before building actions, record the event ID or '
                       "source record key, the trigger's duplicate behavior, and whether missed events can "
                       'be replayed. Filter at the trigger when supported so irrelevant events do not start '
                       'expensive runs. Do not assume that turning a flow off deletes a webhook subscription '
                       'or advances a source cursor. Test start, stop, re-enable, duplicate delivery, and '
                       'backfill separately. A trigger condition is part of the workflow contract, so '
                       'version and review it with the rest of the logic.\n'
                       '\n'
                       'A trigger design review should include both the start condition and the resume '
                       'condition. Ask whether the source delivers an event once, at least once, or with an '
                       'unknown retry schedule. Ask how a workflow recognizes an old event after a '
                       'maintenance window and whether a source cursor advances before or after the run '
                       'finishes. If a trigger polls a modified timestamp, records with equal timestamps or '
                       'late updates may be missed unless the connector provides a stable pagination token. '
                       'If a trigger is a schedule, define the intended timezone and what happens when a '
                       'scheduled run is delayed or skipped. Keep a small list of sample source IDs with '
                       'expected run decisions: new, duplicate, malformed, late, and out of scope. This '
                       'becomes a regression test whenever someone changes a filter. A trigger that starts '
                       'too broadly can exhaust a quota or expose data; a trigger that is too narrow can '
                       'silently skip the work the business expects. Make both failure modes measurable.',
               'code': '# Generic trigger contract\n'
                       'source = "request-created"\n'
                       'key = event["request_id"]\n'
                       'received_at = now_utc()\n'
                       '# Keep source event time and local receipt time distinct\n'
                       '# Record a duplicate policy before running downstream actions',
               'lang': 'python'},
              {'name': 'Branches, conditions, and data shaping',
               'body': 'A workflow graph is not a linear script once it has conditions and parallel '
                       'branches. Each branch should have an explicit input, a decision rule, and an owner '
                       'for unmatched cases. Normalize incoming values before comparing them: timezones, '
                       'empty strings, nulls, currency, and case-sensitive identifiers often differ across '
                       'connectors. Keep the original value for traceability when normalization changes it. '
                       'A condition should be understandable to the process owner, with tests for true, '
                       'false, missing, and malformed inputs. Parallel branches are useful when actions are '
                       'independent, but any join needs a rule for partial failure. If the workflow needs to '
                       'wait for all branches, make that wait explicit. If one failure should stop the whole '
                       'action, use a fail-closed route. Avoid copying a complex rule into several flows; '
                       'centralize shared policy in a versioned function or service when the platform '
                       'supports it. For high-impact decisions, present the rule and evidence rather than '
                       'hiding the decision inside a dense expression or a generated AI step. Save a test '
                       'case for every branch so an innocent edit cannot silently route requests to the '
                       'wrong person.\n'
                       '\n'
                       'Treat a workflow expression like application code even when the platform presents it '
                       'as a dropdown. Test boundary amounts, missing fields, null values, localized '
                       'numbers, and unexpected enum values. If several branches converge, define which '
                       'result wins and whether all parallel branches must finish. A skipped action can mean '
                       'not applicable, failed precondition, or a prior branch already handled the record; '
                       'those are different meanings and should not be collapsed into a generic success. '
                       'Keep transformations small and label intermediate values so an operator can see the '
                       'input and normalized value. Avoid writing a policy threshold in multiple flows; a '
                       'stale copy can route similar requests differently. If a rule is complex enough that '
                       'process owners cannot review it on the canvas, move the decision into a tested '
                       'function or service with a clear version and return reason. Store the policy version '
                       'with the run so a later audit can explain why a request took that branch.',
               'code': '# Normalize before branch selection\n'
                       'amount = parse_decimal(input_value, currency=source_currency)\n'
                       'if amount is None or not request_id:\n'
                       '    route_to_manual_review("missing required data")\n'
                       'elif amount > approval_threshold:\n'
                       '    create_manager_approval(request_id)\n'
                       'else:\n'
                       '    continue_standard_path(request_id)',
               'lang': 'python'},
              {'name': 'Webhooks, polling, and connectors',
               'body': 'A connector is an adapter between a workflow and another service. A webhook delivers '
                       'an event to a callback endpoint, while a polling trigger repeatedly asks the source '
                       'for new or changed items. A connector may hide the API details, but its '
                       'authentication, rate limits, pagination, retry policy, and supported operations '
                       'still matter. A polling trigger needs a durable cursor and a policy for updates that '
                       'arrive late. A webhook receiver should acknowledge promptly, validate the signature '
                       'or shared secret, and enqueue work rather than performing a long multi-step process '
                       'before responding. If the sender retries on timeout, the workflow should treat the '
                       "repeated event as expected. Read the connector's current behavior and test it with a "
                       'development account or a synthetic record. Do not make an unsupported assumption '
                       'that a connector returns all pages, preserves source order, or includes every field '
                       'used in a condition. Store the source record ID and a correlation ID so a support '
                       'person can follow the event from trigger to action. When a connector has no safe '
                       'operation, use a small, reviewed API adapter rather than a chain of brittle UI '
                       'clicks.\n'
                       '\n'
                       'A webhook endpoint should treat the callback as untrusted input. Authenticate the '
                       'sender, validate its event type and signature, cap the body size, and avoid taking a '
                       'destination URL directly from the payload. Acknowledge after the event has been '
                       'durably accepted, not after every slow side effect completes. If the workflow '
                       'platform does not expose the raw callback or stable event ID, document the '
                       "provider's duplicate behavior and build deduplication around the source record key. "
                       'Polling can be safer for a small integration when the provider lacks webhooks, but '
                       'it consumes calls and needs a cursor that survives restarts. Some connectors apply '
                       'hidden throttles or truncate results; compare source and target counts for a bounded '
                       'test window. When using a custom connector, name the request timeout, retry policy, '
                       'page size, error mapping, and owner. A connector is code at a boundary, even when '
                       'its configuration is visual.',
               'code': '# Webhook receiver outline\n'
                       'verify_signature(request.headers, request.body)\n'
                       'event = parse_and_validate(request.body)\n'
                       'if not inbox.insert_if_new(event.source_id):\n'
                       '    return 202  # duplicate already accepted\n'
                       'queue.enqueue(event.source_id)\n'
                       'return 202',
               'lang': 'python'},
              {'name': 'Retries, timeouts, and idempotency',
               'body': 'A retry can help with a temporary network failure, but it can repeat an action that '
                       'already succeeded remotely. A workflow may time out while waiting for a connector '
                       'response even though the service created the record. Retrying with a fresh '
                       'identifier can then create a duplicate approval, payment, or ticket. Use a stable '
                       'operation key based on the logical request and action, and have the receiving system '
                       'reject or return the previous result for a repeated key where possible. Make '
                       'timeouts bounded and retry only failures likely to recover, such as a transient '
                       'network error or an explicit rate-limit response. Do not retry authentication '
                       'failures, validation errors, or a person’s rejection as if they were transient. Use '
                       'an exponential or platform-supported delay and respect service-provided retry '
                       'guidance. For a non-idempotent action, first query the target system for the '
                       "operation's state before submitting again. Log attempt number, operation key, source "
                       'record, and result, but not secrets or full personal payloads. A good test simulates '
                       'a lost response after acceptance, then verifies the final durable state rather than '
                       'only checking that the flow run says successful.\n'
                       '\n'
                       'Idempotency belongs to a logical operation, not a single workflow run. A manual '
                       'rerun, scheduled retry, and webhook redelivery may all be attempts to carry out the '
                       'same action. Derive an operation key from the business request and operation '
                       'version, and keep it unchanged across those attempts. If the target cannot accept an '
                       'idempotency key, store the attempted action in a local ledger and query the target '
                       'using a stable business identifier before creating another record. Do not treat a '
                       '4xx validation response as transient or keep retrying a permission failure. Respect '
                       'a rate-limit response and space retries with jitter so a recovering service is not '
                       'hit by every run at the same time. Track attempt count and elapsed time; a workflow '
                       'that retries for hours without escalation is an unattended queue. The operator needs '
                       'to know which retries are safe and when a human must inspect an uncertain result.',
               'code': '# Stable idempotency key for a logical business action\n'
                       'operation_key = f"approve:{request_id}:v1"\n'
                       'result = target.create_approval(\n'
                       '    request_id=request_id,\n'
                       '    idempotency_key=operation_key,\n'
                       '    timeout_seconds=10,\n'
                       ')\n'
                       '# On uncertain timeout, query by operation_key before retrying',
               'lang': 'python'},
              {'name': 'Approvals and human handoffs',
               'body': 'A human approval is a durable business decision, not just a pause node. The workflow '
                       'should identify the approver from an authoritative role or routing rule, present the '
                       'decision evidence and requested action, and store the response with the approver '
                       'identity, timestamp, and request ID. Define what happens when the approver is '
                       'unavailable, the response expires, the request is changed while pending, or two '
                       'people give conflicting answers. A timeout is not an approval. A reminder can be '
                       'automatic, but changing the approver or auto-approving after a delay needs policy '
                       'from the process owner. Separate approval from execution: after the person approves, '
                       'the workflow can still fail while updating an external system, and the approval '
                       'record should remain visible. For irreversible or high-impact actions, require a '
                       'fresh state check immediately before execution, since the underlying record may have '
                       'changed while waiting. Provide a reject and cancel path, a reassignment path with '
                       'audit history, and a way for the person to see the final result. In a test, prove '
                       'both approval and rejection outcomes, plus the case where the response arrives after '
                       'the request has been canceled.\n'
                       '\n'
                       'A human step needs a service objective just like an API step. Define when a reminder '
                       'is sent, who handles a response after the due date, and which records can be '
                       'reassigned. Store the decision in the record of the request or in a linked approval '
                       "table, rather than relying on the workflow's transient run history as the only "
                       'evidence. A person should see the relevant facts, the consequences of each choice, '
                       'and whether the action will happen immediately after approval. If a workflow can '
                       'update the request while an approval is open, compare the approved version with the '
                       'current version before acting. A cancellation should invalidate any pending action '
                       'and should leave a trace explaining why it stopped. Where two approvals are '
                       'required, record whether they are sequential or independent and how disagreement is '
                       'resolved. These details prevent a canvas from implying a policy that the '
                       'organization has not actually approved.',
               'code': '# State transition example\n'
                       'if approval.status == "approved" and request.version == approval.request_version:\n'
                       '    execute_action(idempotency_key=approval.operation_key)\n'
                       'elif approval.status == "rejected":\n'
                       '    close_request(reason=approval.comment)\n'
                       'else:\n'
                       '    route_to_owner("stale or conflicting approval")',
               'lang': 'python'},
              {'name': 'Errors, compensation, and recovery',
               'body': 'A workflow should say what it does when each step fails, times out, is skipped, or '
                       'returns an unexpected value. Some actions can be retried safely, some should stop '
                       'the path, and some need a compensating action. A compensation is a new business '
                       'operation that reverses or balances an earlier effect; it is not a rollback of the '
                       "external service's history. If inventory was reserved and the later payment failed, "
                       'the workflow may release the reservation, but it should preserve the original '
                       'failure and record the release. Compensation can also fail and need a human repair '
                       'queue. Products such as Power Automate have run-after or error-path controls, while '
                       'n8n supports error workflows and execution review; the exact UI and semantics differ '
                       'by product and release. Keep the primary failure visible if a notification step also '
                       'fails. Store a correlation ID, failing step, error class, attempt count, and safe '
                       'action for an operator. Avoid a broad catch that marks a workflow successful after '
                       'suppressing an error. Test one failure at each external boundary and a failure '
                       'during compensation.\n'
                       '\n'
                       'For each step, write down the error classes that can occur and the response for each '
                       'one. A malformed input may go to manual correction, a temporary outage may retry, a '
                       'rejected business request may stop, and an uncertain external result may need '
                       'reconciliation. A catch-all branch usually loses this distinction. A compensation '
                       'should be safe to run more than once and should reference the original operation. '
                       'Some actions cannot be undone; in that case the recovery plan may be a correction, '
                       'refund, or human repair rather than a rollback. Keep the original error attached to '
                       'the recovery record, even if a later cleanup succeeds. Test a partial path where the '
                       'first action succeeds, the second action fails, and the compensation also times out. '
                       'Operators need a queue of items requiring attention with a clear owner and status, '
                       'not an email with a vague error message. A complete recovery path includes a stop '
                       'switch for the flow if repeated executions could cause more harm.',
               'code': '# Record forward action and compensation separately\n'
                       'reserve_result = inventory.reserve(request_id, operation_key=reserve_key)\n'
                       'try:\n'
                       '    payment.capture(request_id, idempotency_key=payment_key)\n'
                       'except TransientError as exc:\n'
                       '    raise  # bounded retry policy handles only the transient class\n'
                       'except Exception as exc:\n'
                       '    inventory.release(request_id, operation_key=release_key)\n'
                       '    repair_queue.record(request_id, forward_error=str(exc))\n'
                       '    raise',
               'lang': 'python'},
              {'name': 'Credentials, access, and data boundaries',
               'body': 'A workflow runs with some identity: a user connection, service principal, shared '
                       'credential, or platform-managed identity. That choice determines what the flow can '
                       'read and change, so use the narrowest identity that can perform the approved task. A '
                       'personal connection can break when its owner leaves or changes a password; a shared '
                       'service identity can hide who initiated an action if audit metadata is not '
                       "preserved. Store secrets in the platform's credential store or a supported secret "
                       'manager, never in workflow expressions, code nodes, logs, or exported files. Review '
                       'connector permissions, environment access, data-loss prevention controls, and who '
                       'can edit or activate the flow. Keep personal data to the minimum needed for the next '
                       'action, and set execution-history retention to match the business and privacy '
                       'requirements. A broad credential used by many flows makes incident containment '
                       'difficult. Separate development credentials from production credentials, rotate them '
                       'deliberately, and test both permitted and denied actions. Before exposing a webhook '
                       'or model-powered step, treat the payload as untrusted input and validate which '
                       'fields can select destinations or trigger actions.\n'
                       '\n'
                       'Separate three identities in the run: the person who initiated the request, the '
                       'identity the workflow uses to call a connector, and the person or role that approved '
                       'the action. They may be different, and logs should not blur them. Review who can '
                       'edit, publish, run, and inspect execution history. A maker permission that lets '
                       'someone modify a flow can be more powerful than a regular user permission because it '
                       'can change where data is sent. Limit connectors and destinations to the approved '
                       'set, and review environment policies when a flow crosses business systems. '
                       'Credentials should have a known owner, expiry or rotation plan, and documented '
                       'revocation path. If a workflow export can include connection references or sensitive '
                       'expressions, store it in an access-controlled repository and scan it before sharing. '
                       'Apply data minimization at the trigger and each handoff: do not copy the whole '
                       'request into every execution log when an ID and a restricted source link will do.',
               'code': '# Configuration references a named secret, not a copied token\n'
                       'client = ApiClient(credential=secret_store.get("billing-service"))\n'
                       '# Audit the initiating user and approved request separately\n'
                       'log.info("action_started", request_id=request_id, actor_id=actor_id)',
               'lang': 'python'},
              {'name': 'Observability, testing, and release',
               'body': 'A workflow needs an operator who can answer what started it, what data it saw, what '
                       'each action returned, and what is safe to do next. Use a correlation ID from the '
                       'triggering record and pass it to downstream APIs when supported. Track run duration, '
                       'trigger volume, failures by step, retry count, age of pending approvals, and '
                       'duplicate suppression. Execution history is useful for debugging, but it may contain '
                       'sensitive data and may be deleted under a retention setting. Add redaction or store '
                       'only safe identifiers where needed. Test a draft with synthetic records before '
                       'activation, then verify the published version and its connection references in the '
                       'target environment. Keep a versioned export or platform history, and make rollback a '
                       'tested procedure, not a hope. When a flow is edited, compare the changed trigger, '
                       'condition, identity, and side effect, not just the visual layout. A flow that '
                       'succeeds in a manual test can still differ in production because its trigger is '
                       'active, its connection owner is different, or the event arrives twice. Measure the '
                       'business outcome too, such as one request closed or one approval recorded, not only '
                       'run status.\n'
                       '\n'
                       'A useful workflow dashboard answers four questions: how many requests entered, how '
                       'many completed, how old the oldest pending item is, and where failures cluster. Keep '
                       'a per-run trace with the workflow version, trigger ID, correlation ID, and a safe '
                       'outcome code. Compare successful flow runs with business outcomes such as a request '
                       'closed, an approval stored, or a record updated. Run a staged release with synthetic '
                       'data and a test identity, then make a production smoke test that checks the intended '
                       'connection without exposing customer data. If platform version history exists, '
                       'record the version promoted and the version to restore. After release, compare '
                       'trigger volume and branch distribution with a baseline. A sudden drop in runs may be '
                       'a broken trigger rather than lower demand. A sudden jump may be a duplicate replay '
                       'or a bad filter. Keep an explicit owner for each workflow and a review date for '
                       'credentials, data retention, and process policy so the automation does not become '
                       'orphaned when its builder leaves.',
               'code': '# Minimal run record fields\n'
                       '{"flow_version": "v12", "run_id": run_id, "correlation_id": request_id,\n'
                       ' "started_at": started_at, "result": result, "failed_step": failed_step}\n'
                       '# Never log access tokens or full sensitive request bodies',
               'lang': 'python'}],
 'worked': [{'title': 'A repeated webhook creates two support cases',
             'problem': 'A partner sends a new order event. The workflow creates a support case, but its '
                        'callback response times out. The partner retries and a second case appears, making '
                        "the agent's queue look like two customers asked for help.",
             'steps': [{'text': "Find the partner's source event ID in both executions and compare the "
                                'create-case responses. A missing response does not mean the target rejected '
                                'the first request.',
                        'code': '# Filter execution history by source_event_id\n'
                                '# Compare target case IDs and created_at timestamps',
                        'lang': 'text'},
                       {'text': 'Add a durable inbox table keyed by partner event ID, and link the support '
                                'case to that ID with a unique constraint.',
                        'code': 'INSERT INTO received_events(source_id, received_at)\n'
                                "VALUES ('partner-891', now())\n"
                                'ON CONFLICT(source_id) DO NOTHING;',
                        'lang': 'sql'},
                       {'text': 'Return the first case ID for duplicate deliveries and send a fast '
                                'acknowledgement after the event is durably queued.',
                        'code': 'if already_seen(source_id):\n'
                                '    return prior_case_id(source_id)\n'
                                'queue.enqueue(source_id)\n'
                                'return accepted',
                        'lang': 'python'}],
             'final': 'The flow now processes one logical request per partner event. It records duplicates '
                      'for monitoring, returns the existing case reference, and keeps the original event '
                      'payload in a restricted audit store only for the required retention period.'},
            {'title': 'An approval stalls after the manager leaves',
             'problem': 'A travel request is routed to a manager who left the department. The workflow still '
                        'shows running, reminders go to the old address, and the employee cannot tell '
                        'whether the request was rejected or lost.',
             'steps': [{'text': 'Identify whether the approval object exists and which identity is '
                                'responsible. Do not create a second approval just because the waiting run '
                                'is old.',
                        'code': '# Inspect the request ID, approval ID, owner, current status, and age\n'
                                '# Keep the old approval history for audit',
                        'lang': 'text'},
                       {'text': 'Ask the process owner for a valid delegation rule. If policy allows '
                                'reassignment, create an audited reassignment event rather than editing away '
                                'the original owner.',
                        'code': 'record_reassignment(request_id, old_approver, new_approver, reason, actor)',
                        'lang': 'python'},
                       {'text': 'Add an overdue queue and a reminder/escalation path that never treats a '
                                'timeout as approval.',
                        'code': "if age > approval_sla and status == 'pending':\n"
                                '    notify_process_owner(request_id)\n'
                                "    keep_status('pending')",
                        'lang': 'python'}],
             'final': 'The new path escalates to a named process owner after the configured deadline and '
                      'preserves the original approval record. The user sees pending, reassigned, approved, '
                      'rejected, or canceled as separate states.'},
            {'title': 'A retry repeats an external update',
             'problem': 'A flow updates an invoice in an external system. The API applies the change but the '
                        'response is lost, so the automation retries and creates a second adjustment entry.',
             'steps': [{'text': 'Classify the timeout as an uncertain result and query the target by invoice '
                                'ID and operation key before sending another update.',
                        'code': 'result = api.find_adjustment(operation_key)\n'
                                'if result is None:\n'
                                '    api.create_adjustment(operation_key=operation_key)',
                        'lang': 'python'},
                       {'text': 'If the API lacks idempotency support, add a local operation ledger and a '
                                "reconciliation check with the target's durable record.",
                        'code': 'CREATE UNIQUE INDEX one_adjustment_per_operation\n'
                                'ON workflow_operations(operation_key);',
                        'lang': 'sql'},
                       {'text': 'Test timeout before acceptance, timeout after acceptance, and a duplicate '
                                'retry. Do not use a blind retry policy for every connector error.',
                        'code': '# Expected: one adjustment, a visible uncertain state, and a reconciled '
                                'result',
                        'lang': 'text'}],
             'final': 'The flow marks the operation uncertain until it can query the target. A retry uses '
                      'the same key, and a reconciliation report identifies any adjustment that has no '
                      'matching workflow record.'},
            {'title': 'A changed trigger processes old records',
             'problem': 'A polling flow is turned off during maintenance and turned back on after a trigger '
                        'filter changes. It processes records that were created during the outage and sends '
                        'notifications that the team thought were historical.',
             'steps': [{'text': 'Compare the source cursor, trigger type, last successful run, and the '
                                'source records that arrived while the flow was off.',
                        'code': '# Export a bounded list of source IDs between last_success and restart_time',
                        'lang': 'text'},
                       {'text': 'Define whether recovery should catch up historical records, skip them, or '
                                'place them in a review queue. The answer belongs to the process owner.',
                        'code': '# Store a recovery boundary and the approving owner in the change record',
                        'lang': 'text'},
                       {'text': 'Use a test environment and a known set of timestamps to verify trigger '
                                'conditions before publishing the new version.',
                        'code': '# Assert which source IDs start runs, and which are ignored',
                        'lang': 'text'}],
             'final': 'The team now records a restart cursor and recovery choice before enabling a trigger '
                      'change. Old items are either intentionally replayed or intentionally excluded with a '
                      'visible reason.'}],
 'mistakes': [{'title': 'Treating a timeout as proof nothing happened',
               'wrong': 'Retry an external create action with a new request ID',
               'right': 'Query the target or retry with the same idempotency key',
               'why': 'The remote system may have accepted the action while its acknowledgement was lost.',
               'catch': 'Simulate a lost response after acceptance and verify that the retry returns the '
                        'first durable result.'},
              {'title': 'Using a personal connection for a shared production flow',
               'wrong': "Run the flow with the first builder's personal account",
               'right': 'Choose a governed service identity and preserve the initiating user for audit',
               'why': 'The flow can fail when the owner leaves and may have broader access than the process '
                      'needs.',
               'catch': 'Review connection owner, privileges, rotation, and a denied-action test as a '
                        'standard user.'},
              {'title': 'Auto-approving when a deadline passes',
               'wrong': 'Treat no response as approval so the flow can finish',
               'right': "Escalate or leave pending according to the process owner's policy",
               'why': 'A timeout is not a decision, and high-impact work needs an explicit authorization.',
               'catch': 'Test expiration and confirm that no downstream action occurs without the required '
                        'approval record.'},
              {'title': 'Catching every error and marking success',
               'wrong': 'Suppress any connector error and continue to the final success action',
               'right': 'Classify errors and retain the original failure when notifying or compensating',
               'why': 'A failed step can be hidden by a successful notification or cleanup action.',
               'catch': 'Force the primary action and the notification path to fail separately and inspect '
                        'the final state.'},
              {'title': 'Assuming a connector fetched every page',
               'wrong': 'Process only the first API response and mark the run complete',
               'right': 'Check pagination and record a durable cursor before closing the batch',
               'why': 'Some connectors return partial results or limits without raising an error.',
               'catch': 'Use a fixture with more records than one page and reconcile source and target '
                        'counts.'}],
 'interview': [{'q': 'What is the first design question for a workflow?',
                'a': 'What business outcome must change, who owns that result, and what evidence proves it '
                     'happened? The trigger and canvas come after that contract.'},
               {'q': 'How does a webhook differ from polling?',
                'a': 'A webhook pushes an event when it occurs; polling checks periodically. Webhooks need '
                     'prompt acknowledgement and duplicate handling, while polling needs a cursor and a '
                     'catch-up policy.'},
               {'q': 'How do you prevent duplicate runs from creating duplicate records?',
                'a': 'Carry a stable source ID, persist a dedupe or operation key, and make the target write '
                     'idempotent. Test a lost acknowledgement after remote acceptance.'},
               {'q': 'When should a person stay in the workflow?',
                'a': 'When the action requires judgment, authorization, or exception ownership that policy '
                     'assigns to a person. A timeout or missing response is not equivalent to approval.'},
               {'q': 'What is a compensation step?',
                'a': 'A separate business action that reverses or balances an earlier effect after a later '
                     'step fails. It has its own failure path and audit record, not a database rollback '
                     'across services.'},
               {'q': 'Which failures should be retried?',
                'a': 'Only bounded transient failures that are safe to repeat or use an idempotency key. '
                     'Validation errors, authorization failures, and business rejection need a different '
                     'route.'},
               {'q': "Why use a service identity instead of a builder's personal account?",
                'a': 'A governed service identity has a managed lifecycle and scoped privileges. The flow '
                     'should still capture who initiated the action for traceability.'},
               {'q': 'How do you test a trigger?',
                'a': 'Test a normal event, a duplicate, a stale event after restart, a missing field, and a '
                     'source outage. Verify which records start runs and which are intentionally skipped.'},
               {'q': 'What should execution logs include?',
                'a': 'A run ID, correlation ID, workflow version, step outcome, attempt count, and safe '
                     'error class. Avoid tokens and unnecessary personal payloads.'},
               {'q': 'What is needed before deploying a flow?',
                'a': 'A tested change, known identity and connection references, environment-specific '
                     'configuration, rollback method, named owner, and a post-deploy check of the business '
                     'result.'}],
 'practice': [{'task': 'Build a request workflow with a webhook or form trigger, validation, an approval, '
                       'and a durable update. Add a duplicate event and a timeout after acceptance.',
               'good': 'The workflow produces one logical update, keeps approval state separate from '
                       'execution state, and logs a safe correlation ID.'},
              {'task': 'Create an error path for a two-step flow where the second action can fail after the '
                       'first succeeds.',
               'good': 'The original error remains visible, any compensation is separate and audited, and an '
                       'operator can see the next safe action.'},
              {'task': 'Publish a test and production version using separate credentials, then simulate a '
                       'source restart with records that arrived while the trigger was disabled.',
               'good': 'The cursor and catch-up policy are explicit, production credentials are not in the '
                       'export, and the expected source records are reconciled.'}],
 'next': [('Power Automate: robust error handling',
           'https://learn.microsoft.com/en-us/power-automate/guidance/coding-guidelines/error-handling'),
          ('Power Automate: trigger optimization',
           'https://learn.microsoft.com/en-us/power-automate/guidance/coding-guidelines/optimize-power-automate-triggers'),
          ('n8n: handle errors gracefully', 'https://docs.n8n.io/build/flow-logic/handle-errors-gracefully'),
          ('n8n: understand executions',
           'https://docs.n8n.io/build/understand-workflows/understand-executions'),
          ('n8n: create and edit credentials',
           'https://docs.n8n.io/build/understand-workflows/create-and-edit-credentials')]}

DIAGRAMS = {"concept": {
  "Triggers, events, and schedules": {
    "svg": chain([
      {"t": "Source event", "s": "webhook, poll, schedule, or user start", "f": "trigger replays stale records"},
      {"t": "Validate", "s": "check identity, shape, and required fields", "f": "bad input enters an action path"},
      {"t": "Deduplicate", "s": "use stable source and operation keys", "f": "same source event creates another action"},
      {"t": "Execute", "s": "perform the approved side effect", "f": "timeout hides an uncertain result"},
      {"t": "Observe", "s": "record outcome, owner, and next action", "f": "green run has no business evidence"}
    ]),
    "caption": "A robust workflow makes trigger recovery and duplicate delivery part of the design.",
    "steps": steps(
      ("Source event", "starts the flow through a specific trigger mode", "source ID and time", "polling and webhook behavior are treated as identical"),
      ("Validate", "rejects malformed or unauthorized input", "validated fields and actor", "missing values become implicit defaults"),
      ("Deduplicate", "records the logical event and operation", "stable operation key", "retry creates a new action"),
      ("Execute", "changes the target only after policy checks", "durable target result", "uncertain timeout is retried blindly"),
      ("Observe", "makes the business outcome and repair step visible", "run and correlation identifiers", "execution state is mistaken for business completion")
    )
  },
  "Approvals and human handoffs": {
    "svg": chain([
      {"t": "Request", "s": "store submitted data and version", "f": "approval lacks a stable record"},
      {"t": "Route", "s": "resolve an authorized approver", "f": "personal owner or stale manager"},
      {"t": "Decision", "s": "record explicit approve or reject", "f": "timeout becomes approval"},
      {"t": "Recheck", "s": "confirm request has not changed", "f": "stale approval changes new data"},
      {"t": "Act and notify", "s": "run effect and show final state", "f": "approval exists but effect failed"}
    ]),
    "caption": "An approval and the action it authorizes are separate durable states.",
    "steps": steps(
      ("Request", "saves request ID, version, and submitted evidence", "immutable request reference", "the request changes without invalidating a pending approval"),
      ("Route", "selects an approver from an owned policy", "authorized person or group", "a departed employee's personal connection remains the route"),
      ("Decision", "records an explicit response with actor and time", "auditable decision", "silence or expiration is treated as approval"),
      ("Recheck", "confirms the approved version is still current", "matching request version", "the action uses stale evidence"),
      ("Act and notify", "executes the operation and records its result", "final business state", "notification is sent even though the action failed")
    )
  }
}}

VIDEOS = {
  "Triggers, events, and schedules": {"id": "TEYTbsZCrzE", "title": "Microsoft Power Automate | FULL COURSE for Beginners [2026]", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The search result transcript explains automated, manual, and scheduled starts. Use it for orientation and the current Microsoft docs for trigger behavior."},
  "Branches, conditions, and data shaping": {"id": "uqdfGNKM5Os", "title": "Power Automate Approval Workflows Explained! Build Smart Flows Fast", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result description includes conditional approval outcomes and updating a source record. Verify product-specific settings in current docs."},
  "Webhooks, polling, and connectors": {"id": "W93n4QcxOH0", "title": "Workato - Triggers (Polling and Dynamic)", "channel": "Niyaz Ahmed", "length": "56:36", "views": "839", "why": "The search result gives the channel, length, and views and says it covers polling and dynamic triggers. Its product examples are Workato-specific, while the trigger concepts transfer."},
  "Retries, timeouts, and idempotency": {"id": "sCdpuYyg5FA", "title": "Build Production-Ready Power Automate Flows | Error Handling Complete Course", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The search result describes API calls, retry policies, try-catch, logging, and an automated payroll example. Use the Microsoft docs for current behavior."},
  "Approvals and human handoffs": {"id": "K85VD6Yw11M", "title": "Power Automate Approvals Complete Course | Build a Real-World Approval Workflow (2026)", "channel": "CoyLix", "length": "52:29", "views": "Not shown in search result", "why": "The result includes channel, date, and runtime and describes a training-request approval workflow. Treat the mechanics as platform examples, not a policy template."},
  "Errors, compensation, and recovery": {"id": "Sfm3-TBi-e0", "title": "Basic Error Handling in Power Automate!", "channel": "Pragmatic Works", "length": "23:23", "views": "Not shown in search result", "why": "The result lists failure cases and a recovery walkthrough. It pairs with current documentation for how each action's run-after behavior works."},
  "Credentials, access, and data boundaries": {"id": "zZ2MStKEUR4", "title": "How to Import, Export, and Debug n8n Workflows (Beginner Tutorial)", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The result focuses on importing, exporting, activating, and debugging workflows. Use n8n's credential docs for secret-handling details."},
  "Observability, testing, and release": {"id": "oeEWjfJkD4I", "title": "Test & Production Deployment in n8n - n8n Builders Berlin", "channel": "n8n", "length": "30:46", "views": "Not shown in search result", "why": "The result identifies the channel and runtime and describes enterprise test and production deployment. Pair it with the platform's current execution-history docs."}
}

COMPANY = [
  {"title": "Travel request approvals in a professional services sector", "context": "Sector example, not a named company deployment. A services team handles travel requests that need a manager decision, a budget check, and a confirmation to the requester. A manager's silence must not turn into authorization, and a policy change must not silently alter an approval already in flight.", "flow": [
    {"step": "1. Accept the request and store an immutable request ID and version.", "code": "request_id = save_request(form_data, submitted_by=actor_id)"},
    {"step": "2. Validate budget and resolve the approver from a maintained role map.", "code": "policy = lookup_policy(request.cost_center, request.amount)"},
    {"step": "3. Create one approval operation using a stable key and wait for an explicit response.", "code": "approval = create_once(request_id, policy.approver)"},
    {"step": "4. Recheck request version, apply approved result, or record rejection/cancel.", "code": "if approval.approved and request.version == approval.version: execute()"}
  ], "failures": [
    {"what": "Approver does not respond before the requested travel date.", "why": "A pending wait can look like success if only run status is monitored.", "fix": "Escalate to a process owner and keep the request pending until an authorized decision exists."},
    {"what": "An approval is returned twice after a connector timeout.", "why": "A retry can create duplicate decisions or downstream reservations.", "fix": "Persist the approval's operation key and return the existing approval for repeated requests."},
    {"what": "The request changes while approval is pending.", "why": "A decision may no longer apply to the new date or amount.", "fix": "Bind approval to the request version and require a fresh decision after a material change."}
  ], "question": "How would you keep an approval auditable when the approver changes or the request is edited during the wait?"},
  {"title": "Invoice intake and exception routing in a distribution sector", "context": "Sector example, not a named company deployment. An operations team receives supplier invoices by email, extracts a few fields, checks vendor and purchase-order references, and routes exceptions to staff. The automation should reduce rekeying without approving payment based only on a model's extraction.", "flow": [
    {"step": "1. Capture the document reference and source message ID, not a public download URL.", "code": "event = intake.store(file_id, message_id)"},
    {"step": "2. Extract candidate fields and validate totals, vendor ID, and purchase-order match.", "code": "fields = extract(document); validation = compare_to_ledger(fields)"},
    {"step": "3. Route low-confidence or mismatched invoices to a human queue.", "code": "if validation.has_exception: review_queue.add(event.id)"},
    {"step": "4. Require an authorized approval before the payment system receives a command.", "code": "payment_request = create_after_approval(invoice_id)"}
  ], "failures": [
    {"what": "An unreadable invoice is treated as a valid zero-value record.", "why": "An absent or malformed field is not the same as zero.", "fix": "Validate types and totals, then send uncertain extraction to manual review."},
    {"what": "A model-generated vendor value selects a payment destination.", "why": "Untrusted document text can influence an external action.", "fix": "Resolve vendor identity against the approved master data and require human confirmation for exceptions."},
    {"what": "A retry sends the same invoice to payment twice.", "why": "The first remote acceptance may have been acknowledged late.", "fix": "Use an invoice-operation key, query payment state, and reconcile before retrying."}
  ], "question": "Which parts of invoice intake are safe to automate, and which evidence must a person check before payment?"}
]

PROJECTS = [
  {"title": "Idempotent webhook intake", "brief": "Build a small webhook receiver that validates a signed event, stores its source ID, queues the work, and safely returns the prior result for a retry.", "time": "A weekend", "stack": "Python FastAPI, SQLite or Postgres, local queue, synthetic events", "steps": [
    {"text": "Write a schema for event ID, source, received time, actor, and payload checksum. Keep sensitive fields out of operational logs.", "code": "CREATE TABLE inbox(source_id TEXT PRIMARY KEY, received_at TEXT, status TEXT);"},
    {"text": "Validate signature and required fields, persist the event, then acknowledge quickly.", "code": "verify_signature(headers, body); insert_if_new(source_id); queue.enqueue(source_id)"},
    {"text": "Make the target action idempotent using an operation key, and simulate a lost acknowledgement.", "code": "target.create_once(operation_key=f\"case:{source_id}\")"},
    {"text": "Add a bounded retry, dead-letter report, and replay tool with an expected count.", "code": "# Re-drive only after checking existing target state"}
  ], "done": ["Duplicate requests are recognized by stable source ID.", "Signature or equivalent authentication is checked.", "Target action is idempotent across a lost response.", "Failure records show an owner and next action.", "Replay is bounded and reports expected versus actual results."], "learn": "This project teaches webhook delivery, uncertainty, and idempotency at a real external boundary."},
  {"title": "Approval flow with versioned decisions", "brief": "Create a request workflow with a human approval, an explicit rejection path, reassignment, expiration, and a record version check before execution.", "time": "One or two focused sessions", "stack": "Power Automate or n8n, synthetic form records, separate test and production connections", "steps": [
    {"text": "Write the request state machine before drawing the flow: submitted, pending, approved, rejected, canceled, and action-failed.", "code": "# Expiration stays pending or escalates; it never means approved"},
    {"text": "Bind the approval to request ID and version, and store actor, time, comment, and action result.", "code": "approval = {\"request_id\": rid, \"request_version\": version, \"decision\": status}"},
    {"text": "Test duplicate responses, stale request edits, approver reassignment, and connector timeouts.", "code": "# Assert one action for an approved matching version and none for stale decisions"},
    {"text": "Add pending-age monitoring and a documented process-owner escalation path.", "code": "# Report request id, pending age, current approver, and safe next step"}
  ], "done": ["State transitions and policy owner are documented.", "Approval and execution results are separate states.", "A stale approval cannot execute a changed request.", "No response never implies approval.", "An operator can find pending work without reading secrets or full payloads."], "learn": "This project shows how a human handoff stays auditable inside an automated workflow."},
  {"title": "Workflow release and recovery drill", "brief": "Build a small cross-system flow, test it in a separate environment, export or version the change, and practice restoring the previous version after a faulty trigger change.", "time": "A few evenings", "stack": "n8n or Power Automate, versioned configuration, synthetic API", "steps": [
    {"text": "List the trigger, connectors, service identity, environment variables, data retention, and side effects.", "code": "# Keep a release manifest with workflow version and connection names"},
    {"text": "Run tests for a normal event, invalid event, rate limit, duplicate, and stale event after restart.", "code": "# Store input IDs and expected outcomes as fixtures"},
    {"text": "Promote through test and production using separate credentials and a named approver.", "code": "# Verify target identity and connection references before activation"},
    {"text": "Break a trigger condition in test, detect it, roll back, and reconcile the missed events.", "code": "# Record rollback time, replay boundary, and source-target count"}
  ], "done": ["The release artifact can be reviewed and compared.", "Development and production credentials are separate.", "Trigger, retry, and error routes are tested.", "A rollback has a confirmed path and recovery boundary.", "The business result is checked after release, not just run status."], "learn": "This project turns workflow changes into a controlled release rather than an in-place edit."}
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical", "debugging", "system design", "system design", "debugging", "fundamentals"]

# the four standard interview concepts the page does not cover
PAGE['concepts'] += [
 {'name': 'Concurrency and locking',
  'body': "Two runs of the same workflow touching the same record is the most common way an automation corrupts data, and it usually arrives through retries rather than through volume: the first attempt is slow, a second starts, and both write. The defences are layered. Make every action idempotent with a key derived from the event, so a duplicate run writes the same result instead of a second one. Serialise per entity, by partitioning the queue on the customer or order id so one entity never has two workers, which is the cheapest fix and the one most platforms support. Where serialisation is not possible, take a lock: a row in the database with a unique constraint on the entity and an expiry, or a Redis key with a short TTL, acquired before the read and released after the write. Then set the platform's own concurrency limit per workflow, because a burst of five hundred events is a burst of five hundred runs unless you say otherwise. A lock without an expiry becomes a deadlock the first time a worker dies.",
  'code': r'''-- a lock that cannot leak: unique row per entity, expiry, released in the same transaction
BEGIN;

INSERT INTO workflow_locks (entity, owner, expires_at)
VALUES ('order:4412', :run_id, now() + interval '5 minutes')
ON CONFLICT (entity) DO UPDATE
  SET owner = EXCLUDED.owner, expires_at = EXCLUDED.expires_at
  WHERE workflow_locks.expires_at < now()          -- steal an expired lock, never a live one
RETURNING owner;

-- no row returned means someone else holds it: stop, the event will be retried
UPDATE orders SET status = 'shipped', shipped_at = now() WHERE id = 4412;

DELETE FROM workflow_locks WHERE entity = 'order:4412' AND owner = :run_id;

COMMIT;''',
  'lang': 'sql'},
 {'name': 'Batch versus event-driven',
  'body': "The same job can be triggered by a schedule or by an event, and the choice decides your latency, your cost and your failure modes. A scheduled batch sweeps everything that changed since the last run: simple, cheap per run, easy to make idempotent, and it cannot react faster than its interval. An event trigger reacts in seconds and costs per event, which is cheap at low volume and expensive at high volume, and it brings ordering, duplicates and bursts that a batch never had to think about. Most systems end up with both: events for the path a user is waiting on, a nightly sweep for reconciliation, and the sweep is also the backfill and the repair tool when events were missed. Two questions settle a new workflow. How long can the other side wait, which decides whether a schedule is acceptable at all. And what happens to an event that was dropped, which decides whether you need the sweep regardless. A workflow with no reconciliation path assumes its trigger never fails, and every trigger eventually fails.",
  'code': r'''# the sweep that makes the event path safe: same handler, driven by a query
from datetime import datetime, timedelta, timezone

def run_sweep(db, handler, lookback_hours=48):
    """Re-process anything that should have been handled and was not."""
    since = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
    rows = db.execute("""
        SELECT o.id
        FROM orders o
        LEFT JOIN shipments s ON s.order_id = o.id
        WHERE o.paid_at >= %s AND s.id IS NULL
          AND o.status = 'paid'
        ORDER BY o.paid_at
        LIMIT 500
    """, (since,)).fetchall()

    for (order_id,) in rows:
        handler(order_id)        # the same idempotent function the event calls
    return len(rows)

# and the event path, for the latency the user actually sees
def on_order_paid(event):
    handler(event["order_id"])   # keyed on the order, so a duplicate is a no-op''',
  'lang': 'python'},
 {'name': 'Cost of runs',
  'body': "Automation platforms price per operation, per task, per run or per minute, and the shape of a workflow decides which of those dominates. A poll every minute is 43,200 executions a month for a workflow that might do nothing, which is how a cheap tool becomes a line item. Fan-out multiplies: one run that loops over two hundred rows and calls an API for each is two hundred operations, and the same work batched into one call is one. Retries multiply too, so a failing step with five retries costs six times what the slide said. The controls are unglamorous and effective. Trigger on events rather than on time where the source supports it. Batch inside the run instead of fanning out. Cache lookups that do not change within a day. Cap the retries and route the exhausted ones to a queue rather than to more retries. Then measure cost per successful run, not cost per month, because that number tells you whether the workflow is getting more expensive or just busier.",
  'code': r'''# cost per successful run, which is the number a monthly bill hides
import json

PRICES = {"task": 0.00025, "api_call": 0.0001, "retry": 0.00025, "minute": 0.002}

def run_cost(run: dict) -> float:
    return (run["tasks"] * PRICES["task"]
            + run["api_calls"] * PRICES["api_call"]
            + run["retries"] * PRICES["retry"]
            + run["minutes"] * PRICES["minute"])

runs = json.load(open("runs.json"))
ok = [r for r in runs if r["status"] == "success"]
total = sum(run_cost(r) for r in runs)
per_success = total / max(1, len(ok))
print(f"{len(runs)} runs, {len(ok)} successful, {total:.2f} total, {per_success:.4f} per success")

# the loop that fans out is the usual culprit: batch it into one call
def handle_all(rows, api):
    return api.bulk_update([{"id": r["id"], "state": "synced"} for r in rows])   # one call''',
  'lang': 'python'},
 {'name': 'Monitoring and alerting',
  'body': "A workflow fails in three ways and only one of them is loud. The loud one is a run that errors, which the platform shows and nobody reads unless it pages someone. The quiet one is a run that succeeds and does the wrong thing, which needs a business check, a count of records written, a value that should be in a range, and that check is the one worth building first. The silent one is no run at all: the trigger stopped, the credential expired, the source stopped sending, and there is nothing to show because nothing happened. Alert on absence explicitly, with a freshness check per workflow, since a dashboard of failures cannot display a missing row. Then make the alert useful: the workflow name, the run id, the input that failed and a link to the log, because an alert that says something failed costs the responder ten minutes before they can start. Keep a dead letter list that a person can inspect and replay, and keep run history long enough to answer when did this last work.",
  'code': r'''# freshness per workflow: the failure that shows up as nothing at all
from datetime import datetime, timedelta, timezone

EXPECTED = {
    "sync_orders":  timedelta(minutes=15),
    "daily_report": timedelta(hours=26),
    "sync_payouts": timedelta(hours=2),
}

def check_freshness(db, alert):
    now = datetime.now(timezone.utc)
    for name, window in EXPECTED.items():
        row = db.execute("SELECT max(started_at) FROM runs WHERE workflow = %s AND status = 'success'",
                         (name,)).fetchone()
        last = row[0] if row else None
        if last is None or now - last > window:
            alert(f"{name} has not succeeded within {window} "
                  f"(last success: {last or 'never'})")   # absence, alerted on purpose

def check_volume(db, alert, workflow, min_rows, max_rows):
    written = db.execute("SELECT count(*) FROM runs WHERE workflow = %s "
                         "AND started_at > now() - interval '1 day'", (workflow,)).fetchone()[0]
    if not min_rows <= written <= max_rows:
        alert(f"{workflow} wrote {written} rows, outside {min_rows}-{max_rows}")   # silent wrongness''',
  'lang': 'python'},
]
