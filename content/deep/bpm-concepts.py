from diagrams import chain, steps

PAGE = {
  'title': 'BPM Concepts',
  'standfirst': 'Business process management connects work across people, decisions, systems, and outcomes. Learn how to scope a process, model it clearly, reason about exceptions, and improve it with evidence instead of adding boxes to a diagram.',
  'what': {
    'plain': 'Business process management is the ongoing work of understanding how an organization produces an outcome, designing how the work should happen, supporting execution, checking results, and improving the process when evidence or needs change. A business process is more than a checklist or software workflow. It has a trigger, inputs, decisions, work, handoffs, outputs, owners, and a customer or operational purpose. BPMN is one standard notation for describing process behavior. It can support communication between business and technical readers, and some BPMN models can be mapped to automation. A diagram is still a model, not proof that the real work follows it or that the system implements it correctly.',
    'picture': 'A membership request arrives through a web form. A person or service checks that required information is present, an authorized role makes a decision, the applicant receives an outcome, and the record moves to its next owner. Some requests need clarification, some are declined, and some wait for an external response. A process map makes the path, decision rules, handoffs, waiting, and exception routes explicit. Process owners can compare observed cases with the intended path, then change a rule, form, role, or system integration. The first question is what outcome the process should reliably produce, not which diagram symbol to draw.',
    'aside': 'A process model is useful when the people doing the work can recognize it, the boundaries are explicit, and each important branch has a real reason.',
  },
  'why': {
    'problem': 'Work crosses roles and software. If each team sees only its own task, customers experience repeated questions, silent queues, duplicated entry, or unclear ownership. BPM gives teams a way to describe the whole path and make change deliberate.',
    'before': 'A flowchart can record activities, but process management also asks who owns the outcome, how the work is measured, which rules govern decisions, where the current path differs from the intended one, and how a change will be checked. A clear process can be manual, partially automated, or executed by software. Modeling does not imply that every step should be automated.',
    'aside': 'Start with a real case and a named outcome. A diagram without a stakeholder, boundary, or validation question is only artwork.',
  },
  'concepts': [
    {
      'name': 'Process boundaries, triggers, inputs, and outcomes',
      'body': r"""A process begins when a defined trigger creates work and ends when an agreed outcome is reached or the case is deliberately handed to another process. The boundary should be wide enough to include the handoffs that shape the customer's result, but narrow enough for the group to validate it. Name the customer, trigger, required inputs, output, owner, and exclusions before selecting symbols. A request can enter through a form, an event, a message, or a manual referral; the trigger is a business fact, not merely the time someone opens a screen. An input may be missing, inconsistent, or late, so state what happens instead of assuming a perfect record. The outcome can be approved, declined, completed, canceled, or safely transferred. A work queue with no terminal state is not a useful process definition. Keep a glossary for terms that teams use differently, such as complete, urgent, or eligible. When the scope changes, record which upstream and downstream process is now included and who can confirm the revised boundary. This prevents a local team from optimizing its own step while making the whole service worse.

Further design and diagnosis: A boundary statement can be tested with a concrete case: what event makes the case count as started, which work is included, and what observable state counts as finished? Ask the receiving role what they need to continue. If there is no recipient or output, the boundary may be a local procedure rather than an end-to-end service. Use one stable case identifier across interview notes and event samples, and keep personal fields out of the modeling exercise unless they are necessary to explain a decision. This makes the model reviewable without turning it into an ungoverned customer-data dump.
""",
      'code': r"""Trigger: request received
Inputs: identity, request details
Outcome: decision sent and case closed or escalated
""",
      'lang': 'text',
    },
    {
      'name': 'Stakeholders, owners, customers, and process architecture',
      'body': r"""A process has people who request, perform, decide, support, and receive the work. The process owner is accountable for the end-to-end result and for making changes visible; that role does not erase the responsibilities of each operational team. A customer can be external or an internal team receiving an output. Map who has authority to make each decision and who supplies the evidence needed for it. A process architecture organizes related processes and their connections, from a high-level value stream to a detailed working procedure. It is a navigation aid, not a universal taxonomy that every organization must copy. Use consistent names and boundaries so two maps do not describe the same process under conflicting titles. A responsibility matrix can clarify handoffs, but it cannot replace a conversation about capacity, escalation, or accountability. Keep process roles separate from software permissions: the diagram may state which role approves a case, while the application must still enforce the authorization rule. Review ownership when teams or systems change. If a process crosses organizations, name the boundary and the party responsible for each response rather than drawing a single lane that hides a contractual handoff.

Further design and diagnosis: When multiple departments own individual steps, write down the decision and outcome owners separately. A process owner may coordinate improvements without having authority to set a legal, financial, or customer policy. Mark who can approve an exception and how an operator escalates a disputed case. If two teams use different words for the same state, document both meanings before creating a shared status. Otherwise a dashboard can appear consistent while teams interpret the status differently. Review role changes as model changes because an activity routed to an obsolete role can become an invisible queue.
""",
      'code': r"""Owner: accountable for outcome
Performer: completes an activity
Customer: receives an output
Decision authority: permitted to choose
""",
      'lang': 'text',
    },
    {
      'name': 'BPMN events, activities, and gateways',
      'body': r"""BPMN flow objects describe behavior. Events represent something that happens and can start, interrupt, or finish a path; activities represent work such as a task or subprocess; gateways control how sequence flows diverge or converge. A gateway is not automatically a human decision. An exclusive decision routes the token along one alternative according to conditions, while a parallel gateway creates or joins concurrent paths. The exact marker and semantics matter, so do not use a diamond as a generic decoration. Give each activity a concise verb-object label and make the event name describe a meaningful occurrence. A start event should communicate why the process begins, and an end event should communicate the business result where that distinction matters. Message events represent communication, timers represent time conditions, and error events represent modeled error handling. Check notation against the standard and against the target execution engine if the model will run. Different products support different implementation features, so a diagram that looks valid is not automatically deployable. Draw the simplest normal path first, then add only the gateways and event behavior needed to answer a real question.

Further design and diagnosis: For a gateway, sketch a small truth table before drawing the branch. List each condition, whether it can overlap another condition, and the result if none is true. A converging gateway also needs a clear join rule: does the next activity wait for every parallel branch, or should one alternative arrive? Avoid drawing a join just because two arrows meet visually. In an executable model, test the deployed behavior with a case for each branch and a case for a missing or conflicting value. In a descriptive model, ask a reader to predict the result before explaining the answer.
""",
      'code': r"""Start event -> Check request -> Exclusive gateway
Complete? yes -> Review -> Approved or declined
Complete? no -> Ask for information
""",
      'lang': 'text',
    },
    {
      'name': 'Pools, lanes, sequence flows, and message flows',
      'body': r"""A pool represents a participant in a collaboration, and lanes divide responsibility within a participant. A sequence flow orders behavior inside one process; a message flow represents communication between separate participants. This distinction matters because a sequence flow should not cross from one participant pool to another. A lane can show who performs an activity, but it does not mean that the person is authorized by the software or that the task is always performed in that order. Use explicit messages when a process sends a request or waits for a response from another participant. If the receiver is outside scope, model the boundary clearly rather than drawing invisible work inside the same pool. Label important handoffs with the information exchanged and the condition that completes the interaction. Too many lanes can make the model hard to read, while too few can hide a queue or decision authority. Split participants only when their interaction or responsibility matters to the analysis. A diagram that shows a message without any response or timeout may conceal an indefinite wait. Validate each line type and route in the modeling tool and in a stakeholder walkthrough before treating the model as a communication contract.

Further design and diagnosis: A pool is a participant boundary, not a synonym for a company department. A lane helps show who performs a step inside the modeled participant, but a lane does not provide the message protocol or permission rule. Name the handoff at the level that matters: request, confirmation, rejection, or clarification. If a response is delayed, show where the case waits and what observation makes it safe to continue. A message flow to a collapsed or black-box participant can show an interaction without claiming knowledge of that participant's internal process.
""",
      'code': r"""Applicant pool -> message: submit request -> Service pool
Service lane: validate -> decide
Service pool -> message: outcome -> Applicant pool
""",
      'lang': 'text',
    },
    {
      'name': 'Rules, data, and decision clarity',
      'body': r"""A process decision should name the question being answered, the evidence used, the rule owner, and the permitted outcomes. Separate the decision table or policy from the flow when many conditions would make the diagram unreadable. A decision table can expose gaps by listing conditions and results; it still needs an accountable owner to confirm the rule. Data objects and data stores can show information used or produced, but they do not define database schemas or access controls. Identify sensitive or authoritative data in a separate design review and avoid copying it into every work system. Distinguish a business fact from a value calculated by a service and from a person's judgment. Record the rule version or effective date when outcomes must be explained later. Test boundary values and conflicting evidence, not only ordinary cases. If a decision can be overridden, show who can do it and what reason is captured. If nobody can describe how a branch is reached, do not invent a condition to complete the drawing; ask the process owner or mark the question unresolved. A readable process model has fewer vague gateways and more explicit decision inputs.

Further design and diagnosis: Decision tables are useful when a diagram would have many conditional arrows. Keep the table tied to a specific version of the policy, and include the unusual rows operators say they encounter. A table with a blank outcome is a surfaced question, not an invitation for the modeler to invent a rule. When the table drives automation, compare the implemented decision against approved examples and capture the policy owner. When it remains explanatory, label it as a reference and say how it is kept current. A tidy table is not a substitute for an owner.
""",
      'code': r"""Decision: Is the request complete?
Conditions: required fields present and valid
Outcomes: continue, request clarification
""",
      'lang': 'text',
    },
    {
      'name': 'Exceptions, waits, escalation, and recovery paths',
      'body': r"""A happy path shows the desired outcome, but a usable process model also explains how important deviations are handled. List likely exceptions with the people doing the work: missing data, conflicting records, delayed external replies, unavailable service, timeout, cancellation, and a denied request. Choose a BPMN event or gateway only when its semantics match the situation. A boundary timer can represent a time condition around work; an error event is not a generic label for every business rejection. A business rejection may be a normal outcome, while a technical failure may require retry, escalation, compensation, or a safe stop. Decide what state is persisted when a process waits and who can see that it is blocked. Retries need limits, idempotent work where appropriate, and a manual route for uncertain outcomes. Do not add every imaginable edge case to the first diagram. Model the failures that affect safety, user experience, cost, or recovery, then refine as incident evidence changes. A subprocess can group detail, but hiding a failure inside an unexpanded subprocess does not make the risk disappear. Validate the exception path with an operator, not only with the diagram author.

Further design and diagnosis: Recovery design should distinguish a business outcome from a technical incident. A request that does not meet a confirmed rule may end in a normal decline; an unavailable database may require a retry, a queue, or a manual continuation. Keep the case identity and outcome visible across retries so the same side effect is not repeated. If reversing work is not possible, document a compensating action and an escalation owner. Never label an error path handled simply because it ends at an end event; check whether the user or next process receives an honest result.
""",
      'code': r"""Work waits for external reply
Timer boundary -> notify owner
No response -> escalate or close under approved policy
""",
      'lang': 'text',
    },
    {
      'name': 'Discovery, current-state and future-state models',
      'body': r"""Process discovery gathers how work actually happens from people, records, system events, observation, and existing procedures. A current-state model should not quietly present an idealized policy as reality. Interview different roles, compare their cases, and label unresolved variations. A future-state model is a proposal: it should describe what changes, what remains, who gains or loses responsibility, and what evidence will show improvement. Use a consistent level of detail for the question being answered. A high-level value stream may show wait stages and handoffs; a detailed BPMN model may describe conditions for an executable workflow. Mixing the two makes a map both crowded and incomplete. Validate a draft with people who run exceptions as well as the happy path. Check if the path can be followed by a new colleague without oral explanation. Record assumptions and decision owners next to the model. When a discovered practice conflicts with a written rule, do not decide which is authoritative by guessing. Capture the mismatch and ask the qualified policy owner. Compare the future process with existing interfaces, data ownership, and operational capacity before scheduling an implementation.

Further design and diagnosis: A current-state model is a statement about observed work over a defined sample, not a claim that every case follows one line. Record the source of the observation, the roles consulted, and exceptions that occur rarely but matter greatly. A policy document can show intended rules while interviews and logs show practice; neither source automatically cancels the other. Validate the difference with the owner who can resolve it. A future-state proposal should show which activity, rule, message, or responsibility changes so reviewers can assess the impact rather than approve a picture in isolation.
""",
      'code': r"""Current state: observe real cases
Gap: mark evidence and unresolved assumptions
Future state: define changes and measurable checks
""",
      'lang': 'text',
    },
    {
      'name': 'Measures, process mining, governance, and improvement',
      'body': r"""Process improvement uses a baseline, a question, and evidence after a change. Choose measures tied to the outcome, such as elapsed time, rework, completion, or a specific quality result, and define the event that starts and ends each measurement. Averages can hide long waits, so inspect distributions and case differences. Do not use throughput alone to claim customer value or to rank individual workers. Process mining can use event logs to discover observed paths, check conformance against a model, or enhance the model with performance information. The event log must have consistent case IDs, activity names, and timestamps; missing or duplicated events can produce a convincing but wrong picture. Logs can contain sensitive data, so minimize fields and review access and retention. Governance assigns an owner, version, change record, and review date to a model. A version change should state what changed and which downstream model or automation might be affected. Treat the diagram as a living artifact only if operators have a way to report drift. After a change, verify the result with the same definitions as the baseline and document external factors that limit the conclusion.

Further design and diagnosis: Process measures need a stable definition before teams compare periods. Define the case population, start event, end event, excluded cases, time zone, and how reopened work is counted. A median and a long-tail view can expose different problems; a single average can hide a small set of severe delays. Event logs may miss work done by phone or in spreadsheets, so recorded paths are only the paths visible to the data source. Process mining can point to where to investigate, but interviews and controlled experiments are needed to understand cause and safe change.
""",
      'code': r"""Baseline -> choose outcome measure -> change one cause -> compare cases
Process mining: discover, compare, explain
""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'Clarifying a request intake process before automating it',
      'problem': 'A service team wants to automate a form because staff repeatedly ask applicants to send missing information, but the exact boundary and completion rule are unclear. A useful validation question is whether the receiving role can act on the outcome using the data and timing shown. Capture a sample case and ask the operator to trace it from receipt to close. If the real case includes an unmodeled queue, add the queue state or state that the model does not cover that work. Keep the map version beside the measure definition so a later comparison uses the right boundary.',
      'steps': [
        {
          'text': 'Name the customer, start trigger, and outcome with the people who handle cases.',
          'code': r"""Customer: applicant
Trigger: request received
Outcome: decision sent or case safely closed
""",
          'lang': 'text',
        },
        {
          'text': 'Walk through several real examples and mark missing-field, conflict, and withdrawal paths.',
          'code': 'For each case, record input, decision, owner, wait, and outcome.',
          'lang': 'text',
        },
        {
          'text': 'Write the completeness decision as conditions and assign a policy owner to confirm it.',
          'code': r"""Complete? required facts present and usable
No: request clarification
Yes: continue review
""",
          'lang': 'text',
        },
        {
          'text': 'Model the normal path and the highest-impact exceptions, then validate with an operator.',
          'code': 'Do not automate until each branch has an owner and expected state.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Separating a message handoff from internal work',
      'problem': "A process map shows a partner's activity inside the service team's lane, making it look as if the service controls when a reply arrives. A message path needs a complete lifecycle. State the sender, recipient, payload meaning, wait state, timeout, and response that resumes work. If the other participant is a black box, do not invent its internal activity. A failed or late message should make the case visible to an owner instead of ending the process as if the partner replied.",
      'steps': [
        {
          'text': 'Identify the participants and the boundary of the process being modeled.',
          'code': r"""Participant A: requesting service
Participant B: external partner
""",
          'lang': 'text',
        },
        {
          'text': 'Use internal sequence flow for work within one process and message flow for communication between participants.',
          'code': r"""A -> send request -> message -> B
B -> reply -> message -> A
""",
          'lang': 'text',
        },
        {
          'text': 'Define what the first participant does while waiting and how a timeout is surfaced.',
          'code': r"""Pending state: awaiting response
Timer: review or escalate
""",
          'lang': 'text',
        },
        {
          'text': 'Ask both owners to confirm the message payload, response meaning, and failure path.',
          'code': 'A diagram is not an API contract until details are agreed.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Adding an exception without drowning the diagram',
      'problem': 'A simple process diagram has grown into a page of branches after every possible failure was added at once. When adding an exception, test both process semantics and operator recovery. Ask what the case state becomes, who receives the alert, whether a retry can duplicate a side effect, and what evidence closes the incident. Keep the event type aligned with BPMN semantics and verify it in the chosen tool. A diagram that looks readable can still encode the wrong join or interrupting behavior.',
      'steps': [
        {
          'text': 'Keep the main desired outcome visible and list exceptions separately by impact and likelihood evidence.',
          'code': 'Exception register: case, effect, owner, existing recovery',
          'lang': 'text',
        },
        {
          'text': 'Choose one high-impact situation and model its response using the correct event or decision semantics.',
          'code': 'Business rejection is a valid outcome, not necessarily a BPMN error event.',
          'lang': 'text',
        },
        {
          'text': 'Use a subprocess or linked procedure when detail belongs at another level.',
          'code': 'Label the collapsed step and preserve its unresolved risks.',
          'lang': 'text',
        },
        {
          'text': 'Walk the path with someone who performs the recovery and check where state is stored.',
          'code': 'No automatic retry without a safe duplicate and timeout policy.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Checking whether a process change improved the outcome',
      'problem': 'A future-state model promises faster handling, but the team has not agreed what clock starts, what counts as completed, or how complex cases differ. A measurement plan should include the data steward or owner of the event source, not just the analyst. Validate how cases are counted, whether timestamps are missing, and whether the same case can reopen. Compare like case groups and note seasonal or policy changes that could explain a difference. Present the observation and possible causes separately so the process owner can decide what to test next.',
      'steps': [
        {
          'text': 'Define a baseline window and the exact event that starts and ends the measure.',
          'code': r"""Start: valid request accepted
End: outcome delivered
""",
          'lang': 'text',
        },
        {
          'text': 'Segment by case type and inspect wait and rework, not only an average duration.',
          'code': 'Compare like cases and note missing timestamps.',
          'lang': 'text',
        },
        {
          'text': 'Change one policy or handoff and record the effective version.',
          'code': 'Keep the existing path available if the change harms users.',
          'lang': 'text',
        },
        {
          'text': 'Compare the same measures after rollout and document confounders and remaining questions.',
          'code': 'A changed diagram alone does not prove a changed process.',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Treating the first request as the whole process',
      'wrong': 'Draw the form submission and call the map complete.',
      'right': 'Follow one case from trigger through outcome, including handoffs and waiting.',
      'why': 'The visible screen is only one activity. A case can fail later at validation, decision, notification, or transfer. Catch this by tracing a real case ID through the system and asking each owner what event marks their start and finish. Add only the boundary steps needed to explain the outcome.',
    },
    {
      'title': 'Using every gateway as a generic decision diamond',
      'wrong': 'Draw a diamond wherever two arrows cross and leave its meaning implicit.',
      'right': 'Select the gateway type whose BPMN semantics match the split or join and label the decision or merge.',
      'why': 'Exclusive, parallel, inclusive, and event-based behavior are not interchangeable. A valid-looking symbol can describe a different token path than the author intended. Catch it by reading the flow aloud, testing each outgoing condition, and checking the exact notation in the standard and target modeler.',
    },
    {
      'title': 'Drawing a partner handoff as an internal sequence flow',
      'wrong': 'Connect an activity in one participant directly to work owned by another pool with a sequence arrow.',
      'right': 'Use participant boundaries and message flow for communication across pools.',
      'why': 'The line type carries meaning. A sequence flow orders steps inside a process, while participants collaborate through messages. Mixing them hides ownership and can make an executable model invalid. Catch it with a pool-by-pool review and a handoff table naming request, reply, timeout, and owner.',
    },
    {
      'title': 'Modeling policy as an unexplained label',
      'wrong': "Write 'check eligibility' and leave the decision inputs and authority unstated.",
      'right': 'Name the question, inputs, permitted outcomes, policy owner, and override path.',
      'why': 'A label cannot tell an operator or developer what evidence supports a decision. Missing conditions lead to inconsistent treatment or invented implementation. Catch it by testing boundary and conflicting cases with the person authorized to define the rule. Keep a decision table when conditions are numerous.',
    },
    {
      'title': 'Treating a cleaner diagram as proof of improvement',
      'wrong': 'Compare the old and new maps visually and conclude the process is faster.',
      'right': 'Agree on measure boundaries, build a baseline, change one cause, and compare observed cases.',
      'why': 'Model structure does not measure elapsed time, rework, or user outcome. Missing timestamps and case mix can distort the result. Catch it by defining start and end events, inspecting distributions and case segments, and documenting what the data cannot establish.',
    },
  ],
  'interview': [
    {
      'q': 'What distinguishes a process from a list of tasks?',
      'a': 'A process connects a trigger and inputs through decisions, work, ownership, handoffs, and an outcome. A task list can omit who receives the output, what happens when a condition fails, or how the result is measured.',
    },
    {
      'q': 'How would you choose the boundary of a process model?',
      'a': 'Start with a named customer outcome and trigger, then trace real cases across the handoffs that affect it. Include the portion needed to answer the question, state exclusions, and confirm the boundary with process owners and downstream recipients.',
    },
    {
      'q': 'When do you use a sequence flow versus a message flow in BPMN?',
      'a': 'Sequence flow orders behavior within one process. Message flow shows communication between separate participants. Use pool boundaries to clarify participants and never use the two line types as interchangeable arrows.',
    },
    {
      'q': 'What does a BPMN gateway represent?',
      'a': 'A gateway controls divergence or convergence of sequence flows. The type matters: an exclusive decision, parallel split, inclusive choice, and event-based choice have distinct semantics. The author should label conditions and verify the intended token behavior.',
    },
    {
      'q': 'How do you represent an external wait?',
      'a': 'Model the participant handoff and the response the process expects. Define the pending state, timeout or reminder behavior, owner, and safe recovery path. Use timer or message events only when they match the business behavior and target engine.',
    },
    {
      'q': 'How do you validate a current-state process map?',
      'a': 'Compare it with real cases, interview different roles, test normal and exception paths, and have operators follow the model without an oral explanation. Label assumptions and policy conflicts instead of silently converting them into facts.',
    },
    {
      'q': 'How do you decide which exceptions to model first?',
      'a': 'Prioritize failures that affect users, safety, recovery, material cost, or repeated operational work. Start with the happy path, then model a selected exception with an owner and state. Add detail when evidence shows it is needed.',
    },
    {
      'q': 'What makes a process performance measure useful?',
      'a': 'It has a defined event boundary, outcome connection, data source, segment, and owner. Compare distributions and like cases, watch for rework and delay, and avoid treating a single aggregate or an individual target as proof of value.',
    },
    {
      'q': 'What can process mining show, and what can it not prove?',
      'a': 'With suitable event logs it can help discover observed paths, check conformance, or enhance a model with performance information. Missing IDs, incomplete events, or biased data can mislead. Mining shows recorded behavior, not automatically the policy, cause, or best design.',
    },
    {
      'q': 'How do you govern changes to a process model?',
      'a': 'Assign an owner, version and review date, record the reason and affected handoffs, verify downstream automation, and communicate the approved change. Recheck the process against observed work so the model does not drift from execution.',
    },
  ],
  'practice': [
    {
      'task': 'Interview two roles about a request process and draw a current-state map with trigger, outcome, wait states, and one exception.',
      'good': 'The map distinguishes observed practice from policy, names the owner of unresolved rules, and can be walked by an operator without extra explanation.',
    },
    {
      'task': 'Create a BPMN collaboration with two participants, one internal decision, a message handoff, and a timeout path.',
      'good': 'Line types and gateway semantics are correct, participants are explicit, and the timeout has an owner and safe next state.',
    },
    {
      'task': 'Propose a process improvement and define a baseline and a follow-up measure.',
      'good': 'Start and end events are defined, case segments are considered, data limitations are named, and the plan checks whether user outcome or rework changed.',
    },
  ],
  'next': [
    [
      'OMG BPMN 2.0.2 specification',
      'https://www.omg.org/spec/BPMN/2.0.2/PDF/',
    ],
    [
      'OMG BPMN overview',
      'https://www.omg.org/bpmn/',
    ],
    [
      'Camunda modeling beyond the happy path',
      'https://docs.camunda.io/docs/components/best-practices/modeling/modeling-beyond-the-happy-path/',
    ],
    [
      'Camunda modeling guidance',
      'https://docs.camunda.io/docs/8.9/components/modeler/reference/modeling-guidance/',
    ],
    [
      'Seven Process Modeling Guidelines',
      'https://www.vdaalst.com/publications/p574.pdf',
    ],
    [
      'Process Mining Manifesto',
      'https://www.vdaalst.com/publications/p658.pdf',
    ],
  ],
}

COMPANY = [
  {
    'title': 'Illustrative sector workflow: regional distribution service',
    'context': 'This example is a generic sector pattern, not a named company. A distribution operation receives replenishment requests from several sites, checks inventory and authority, schedules fulfillment, and reports the result. The process map is for discussion and does not claim to describe an actual organization.',
    'flow': [
      {
        'text': 'Receive a request with a site, item, requested quantity, and needed-by date.',
        'code': 'Create case ID and acknowledge receipt.',
        'lang': 'text',
      },
      {
        'text': 'Check required details and availability against the system that owns inventory.',
        'code': r"""Missing detail -> ask the requester
Available -> continue
Unavailable -> review alternative
""",
        'lang': 'text',
      },
      {
        'text': 'An authorized planner chooses a feasible schedule and records the decision source.',
        'code': 'Do not treat a screen status as permission to override policy.',
        'lang': 'text',
      },
      {
        'text': 'Send confirmed schedule, track completion, and close or escalate the case.',
        'code': 'Capture completion event and unresolved quantity.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A site receives a schedule for a quantity the inventory system could not supply.',
        'why': 'The map hid a separate availability check and treated a requested amount as confirmed stock.',
        'fix': 'Show the authoritative check before scheduling and record confirmed quantity separately from requested quantity.',
      },
      {
        'what': 'A request sits without a visible owner after a missing field is discovered.',
        'why': 'The clarification path has no queue state, due point, or owner.',
        'fix': 'Create an explicit waiting state, assign its owner, and define when the requester is contacted again.',
      },
      {
        'what': 'Two teams each believe the other closed the case.',
        'why': 'The handoff message has no acknowledgment or terminal outcome.',
        'fix': 'Name the receiving role, define a completion signal, and reconcile open cases during process review.',
      },
    ],
    'question': 'Which system owns stock availability, and what event proves the request was fulfilled rather than merely scheduled?',
  },
  {
    'title': 'Illustrative sector workflow: membership enrollment desk',
    'context': 'This is a generic service pattern, not a named association. A prospective member submits a request, staff check the application, an authorized role makes a decision, and the applicant receives a clear next step. The example intentionally leaves organization-specific eligibility policy to an actual owner.',
    'flow': [
      {
        'text': 'Capture the application and establish a case identifier.',
        'code': 'Applicant and request are linked without duplicating unrelated profile fields.',
        'lang': 'text',
      },
      {
        'text': 'Check completeness, then route unresolved information back to the applicant.',
        'code': 'Complete? branch only after the required fields are defined.',
        'lang': 'text',
      },
      {
        'text': 'Route a complete request to a role authorized to apply the current policy.',
        'code': 'Decision and policy revision are recorded.',
        'lang': 'text',
      },
      {
        'text': 'Notify the applicant of the result and keep a visible route for questions.',
        'code': 'Accepted, declined, pending, or withdrawn are distinct states.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'Staff apply different interpretations to similar applications.',
        'why': 'The decision gateway is drawn but its evidence and policy owner are not explicit.',
        'fix': 'Confirm the decision table with the authorized policy owner and test boundary examples.',
      },
      {
        'what': 'An applicant receives a positive confirmation before the decision is final.',
        'why': 'The notification is connected to submission rather than the final decision state.',
        'fix': 'Tie messages to explicit outcome states and verify the state transition before sending.',
      },
      {
        'what': 'A withdrawn request continues through downstream tasks.',
        'why': 'Cancellation is not modeled as an event or a state change that stops work.',
        'fix': 'Define a withdrawal event, stop or compensate pending work safely, and confirm no duplicate notice is sent.',
      },
    ],
    'question': 'What evidence confirms the decision and what is the safe behavior if a withdrawal arrives while the case is waiting?',
  },
]

PROJECTS = [
  {
    'title': 'Map a request-to-outcome service',
    'brief': 'Create a current-state and future-state BPMN collaboration for an intake process, showing owners, decision conditions, messages, waits, and a selected exception.',
    'time': 'One weekend',
    'stack': 'BPMN modeler, short interview notes, sample case log, a validation checklist',
    'steps': [
      {
        'text': 'Define the customer outcome, start event, boundary, and exclusions.',
        'code': 'Name the process owner and downstream recipient.',
        'lang': 'text',
      },
      {
        'text': 'Interview two roles and trace several real cases without assuming the happy path.',
        'code': 'Keep observations separate from policy claims.',
        'lang': 'text',
      },
      {
        'text': 'Draw a BPMN collaboration with separate participants and explicit gateways.',
        'code': 'Use message flow across participants and sequence flow inside a process.',
        'lang': 'text',
      },
      {
        'text': 'Review missing data, external wait, cancellation, and one recovery route.',
        'code': 'Document any unresolved policy decision.',
        'lang': 'text',
      },
      {
        'text': 'Compare the proposed future state with current evidence and define one measure.',
        'code': 'State the event boundaries and data limitations.',
        'lang': 'text',
      },
    ],
    'done': [
      'A person unfamiliar with the interviews can follow the normal and selected exception paths.',
      'Pools, lanes, gateways, sequence flows, and message flows have correct meanings.',
      'Every important decision has an owner and explicit input or a recorded question.',
      'A baseline and post-change measure have clear event boundaries.',
    ],
    'learn': 'BPMN notation only helps when it makes responsibility and behavior clear enough to validate.',
  },
  {
    'title': 'A process decision table with case tests',
    'brief': 'Convert an unclear gateway into a decision table with normal, boundary, missing-data, and conflicting-evidence cases.',
    'time': 'One day',
    'stack': 'Spreadsheet or test script, sample records, policy-owner review',
    'steps': [
      {
        'text': 'Write the decision question and list the candidate inputs.',
        'code': 'Do not invent a threshold or eligibility rule.',
        'lang': 'text',
      },
      {
        'text': 'Ask the authorized owner to confirm outcomes for a small set of cases.',
        'code': 'Mark unknowns rather than guessing.',
        'lang': 'text',
      },
      {
        'text': 'Implement the table as a readable rule or lightweight test fixture.',
        'code': 'Ensure every condition maps to one result or an explicit unresolved state.',
        'lang': 'text',
      },
      {
        'text': 'Review each result with an operator and record the approved rule version.',
        'code': 'Recheck when policy changes.',
        'lang': 'text',
      },
    ],
    'done': [
      'Normal and boundary cases are covered.',
      'Missing and conflicting facts have a defined state.',
      'Rule authority and effective version are recorded.',
      'The decision can be traced from input to process outcome.',
    ],
    'learn': 'A decision table makes ambiguity testable; it does not create authority to decide a policy.',
  },
  {
    'title': 'A flow-measure and process-mining starter',
    'brief': 'Prepare a small event-log model and a safe measurement plan for discovering where cases wait or repeat work.',
    'time': 'One weekend',
    'stack': 'Anonymized event sample, SQL or notebook, process map, privacy review',
    'steps': [
      {
        'text': 'Choose the question and minimal events needed to answer it.',
        'code': 'Case ID, activity, event time, and safe context only.',
        'lang': 'text',
      },
      {
        'text': 'Validate duplicate events, missing IDs, and timestamp order on a fixture.',
        'code': 'Document source and known logging gaps.',
        'lang': 'text',
      },
      {
        'text': 'Compare observed paths with a validated map and inspect wait distributions.',
        'code': 'Do not infer intent from a log event alone.',
        'lang': 'text',
      },
      {
        'text': 'Share an aggregate finding with process owners and record the next experiment.',
        'code': 'Review access, retention, and re-identification risk first.',
        'lang': 'text',
      },
    ],
    'done': [
      'The question and data boundary are explicit.',
      'Data-quality checks detect missing or duplicated events.',
      'The map and log use compatible activity names and case identifiers.',
      'The result separates observed patterns from causal explanation.',
    ],
    'learn': 'Process data can reveal variation, but data quality and privacy shape what the evidence can support.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'fundamentals',
  'practical',
  'system design',
  'debugging',
  'practical',
  'reliability',
  'practical',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'BPMN events, activities, and gateways': {
      "svg": chain([
          {
            't': 'Start event',
            's': 'trigger makes work eligible',
            'f': 'fails when start is vague',
          },
          {
            't': 'Activity',
            's': 'role performs named work',
            'f': 'fails when owner is hidden',
          },
          {
            't': 'Gateway',
            's': 'conditions route or join paths',
            'f': 'fails when semantics are guessed',
          },
          {
            't': 'Exception path',
            's': 'timeout or problem is handled',
            'f': 'fails when work waits forever',
          },
          {
            't': 'Outcome',
            's': 'case ends or transfers safely',
            'f': 'fails when end state is ambiguous',
          },
        ]),
      "caption": 'A token moves from a trigger through work and an explicit decision to a named outcome or a recoverable exception.',
      "steps": steps(*(('Start event', 'A request or signal begins the process.', 'Name the event and required inputs.', 'A form view is not necessarily a complete business trigger.'), ('Activity', 'A role or service performs specific work.', 'Use a verb-object label and responsible lane.', 'A generic step can hide a decision or handoff.'), ('Gateway', 'The token takes one or more paths by defined BPMN semantics.', 'Label conditions and verify split and join behavior.', 'An unlabeled diamond leaves paths ambiguous.'), ('Exception path', 'A message, timer, or error route handles a chosen deviation.', 'Show state, owner, recovery, and safe retry behavior.', 'A missing response can leave the case stuck.'), ('Outcome', 'A named end event or transfer closes the scoped work.', 'Make success, rejection, cancel, or transfer distinct when needed.', 'A drawn endpoint does not prove a user received the result.'))),
    },
    'Pools, lanes, sequence flows, and message flows': {
      "svg": chain([
          {
            't': 'Participant A',
            's': 'owns one process boundary',
            'f': 'fails when outside work is hidden',
          },
          {
            't': 'Internal activity',
            's': 'ordered by sequence flow',
            'f': 'fails when the actor is unclear',
          },
          {
            't': 'Message',
            's': 'crosses a participant boundary',
            'f': 'fails when no response is defined',
          },
          {
            't': 'Participant B',
            's': 'receives request and returns response',
            'f': 'fails when ownership is assumed',
          },
          {
            't': 'Acknowledgment',
            's': 'closes or updates the handoff',
            'f': 'fails when sender assumes completion',
          },
        ]),
      "caption": 'Participants communicate across pools while sequence flow orders work within a process and lanes clarify responsibility.',
      "steps": steps(*(('Participant A', 'The first participant handles its scoped work.', 'A lane can name responsible roles inside it.', 'A pool is not automatically one software service.'), ('Internal activity', 'Sequence flow orders work within a process.', 'Use it for internal behavior.', 'Cross-pool sequence flow misstates collaboration.'), ('Message', 'Message flow shows communication between separate participants.', 'Name the request or reply where useful.', 'A message without timeout can hide indefinite waiting.'), ('Participant B', 'The receiving participant owns its response behavior.', 'Model only the interaction needed for the question.', "The sender cannot claim the receiver's internal steps."), ('Acknowledgment', 'A response or completion event updates the case.', 'Define what is sufficient to move forward.', 'A sent message is not proof the request was handled.'))),
    },
  },
}

VIDEOS = {
  'Process boundaries, triggers, inputs, and outcomes': {
    'id': 'BwkNceoybvA',
    'title': 'Business Process Model and Notation (BPMN) 2.0 Tutorial',
    'channel': 'Lucid Software',
    'length': '12:49',
    'why': 'A beginner overview of BPMN flow objects and collaboration symbols. Pair the visual introduction with the formal notation reference before using a model for automation.',
  },
  'Stakeholders, owners, customers, and process architecture': {
    'id': '6Juh83sxKkQ',
    'title': 'BPMN diagram tutorial',
    'channel': 'Lucid Software',
    'length': '10:16',
    'why': 'A current visual walk-through of basic BPMN building blocks. Use it to orient yourself, then check process boundaries and line semantics in the standard.',
  },
  'BPMN events, activities, and gateways': {
    'id': 'RPE55FWjvKE',
    'title': 'FULL BPMN Training Course for Business Analysts',
    'channel': 'Stefano - The Agile Business Analyst',
    'length': '1:56:27',
    'why': 'A longer course for practicing BPMN notation and analysis as a business analyst. Treat its example conventions as teaching choices, not universal policy.',
  },
  'Pools, lanes, sequence flows, and message flows': {
    'id': 'pObYkvY6C78',
    'title': 'Session 1: BPMN and Maestro Fundamentals',
    'channel': 'UiPath Developers',
    'length': '59:32',
    'why': 'An overview of BPMN concepts in an automation context. Separate general notation from product-specific execution behavior.',
  },
  'Rules, data, and decision clarity': {
    'id': '3ok9NuHBS4A',
    'title': 'BPMN Essentials: BPMN Gateways & and How to Use Them (BPMN 2.0)',
    'channel': 'GEL (by Omniplex Learning)',
    'length': '02:25',
    'why': 'A concise gateway refresher. Use the standard to check exact branching and joining semantics after the quick visual lesson.',
    'views': '3.4K',
  },
  'Exceptions, waits, escalation, and recovery paths': {
    'id': '7arJJDv8E5A',
    'title': 'Avoid This BPMN Gateway Mistake!',
    'channel': 'YAWL User Group',
    'length': '00:19',
    'why': 'A very short gateway warning that can prompt a modeling review. It is not a substitute for checking the intended token flow.',
    'views': '1.8K',
  },
  'Discovery, current-state and future-state models': {
    'id': 'Qtcd4Nu1dGo',
    'title': '[EN] Introduction to BPM (Business Process Management) and BPMN (Business Process Model Notation)',
    'channel': 'Axelor',
    'length': '6:10',
    'why': 'An English introduction that connects business process management with BPMN. Use it to distinguish process improvement from drawing symbols.',
  },
  'Measures, process mining, governance, and improvement': {
    'id': 'TlwvA-uMF24',
    'title': 'How to Use BPMN to Model Business Processes in UiPath | UiPath - BPMN Explained for Beginners',
    'channel': 'Automate with Rakesh',
    'length': '23:35',
    'why': 'A practical modeling walkthrough in an automation tool. Validate tool-specific steps against the current product and keep model semantics separate.',
  },
}

# the eight standard interview concepts the page does not cover
PAGE['concepts'] += [
 {'name': 'Simulation and bottlenecks',
  'body': "A model is a description; a simulation is a prediction, and the difference is the arrival rate and the service time on each activity. Once those two numbers exist, the arithmetic that matters becomes available. Utilisation is arrival rate times service time divided by capacity, and a resource above about eighty percent utilisation produces a queue that grows faster than the extra work suggests, which is the counter-intuitive part interviewers probe. Little's law connects the three numbers: work in progress equals arrival rate times cycle time, so a team holding forty cases at four arrivals a day is looking at a ten day cycle time whether or not anyone is slow. The bottleneck is the activity with the highest utilisation, and improving anything else moves the queue rather than the throughput. Run the simulation before the change, with the arrival rate of the busiest hour rather than the daily average, because an average hides the peak that decides the experience.",
  'code': r'''# utilisation, queue growth and the bottleneck, from arrival rate and service time
RESOURCES = {
    "intake":     {"capacity": 4, "service_min": 25, "arrivals_per_hour": 8},
    "assessment": {"capacity": 2, "service_min": 45, "arrivals_per_hour": 8},
    "approval":   {"capacity": 1, "service_min": 15, "arrivals_per_hour": 8},
}

for name, r in RESOURCES.items():
    offered = r["arrivals_per_hour"] * r["service_min"] / 60      # work arriving, in staff-hours
    utilisation = offered / r["capacity"]
    # M/M/1 waiting time, for a sense of how the queue grows near saturation
    wait_min = (utilisation / (1 - utilisation)) * r["service_min"] if utilisation < 1 else float("inf")
    print(f"{name:11} utilisation {utilisation:5.0%}  expected wait {wait_min:6.1f} min")

bottleneck = max(RESOURCES.items(), key=lambda kv: kv[1]["arrivals_per_hour"] * kv[1]["service_min"]
                 / (60 * kv[1]["capacity"]))
print("bottleneck:", bottleneck[0], "- adding capacity anywhere else moves the queue")''',
  'lang': 'python'},
 {'name': 'RPA versus workflow versus BPM suite',
  'body': "Three tools that all claim to automate a process, and the difference is where the logic lives. RPA drives a user interface: a bot clicks the same buttons a person clicks, which is the fastest way to automate a process with no API and the most brittle thing you can build, because every redesign breaks it. A workflow engine calls services: the steps are activities with typed inputs and outputs, the state is durable, and the process is expressed in code or a DSL. A BPM suite adds the layer above the engine, a model a business analyst can read, a task list for people, forms, rules and monitoring. The selection question is not which is more modern. It is how the work is reachable: no API and no budget for one, RPA. APIs and a developer-owned process, a workflow engine. A process with human approvals, many roles and a business that wants to change the flow without a release, a BPM suite, accepting the licence and the vendor's model. Most large organisations end up with all three, and the failure is running the same process through two of them.",
  'code': r'''# the same step, three ways: the choice is about how the work is reachable
STEP = "check the customer's credit limit"

# 1. RPA: drives the screen, breaks when the screen moves
#    bot.click("#customer-search"); bot.type("#id", customer_id); bot.read("#limit")

# 2. workflow engine: a typed activity, retried, with durable state
@activity.defn
async def check_credit_limit(customer_id: str) -> dict:
    return await credit_service.get_limit(customer_id)          # an API, not a screen

# 3. BPM suite: a modelled task with a role, a form and an SLA
TASK = {"id": "check-credit", "assignee_role": "credit-analyst",
        "form": "credit-check-v3", "sla_hours": 4, "escalate_to": "credit-lead"}

def choose(has_api: bool, human_decision: bool, business_edits_flow: bool) -> str:
    if not has_api: return "rpa"
    if human_decision and business_edits_flow: return "bpm-suite"
    return "workflow-engine"''',
  'lang': 'python'},
 {'name': 'Automation readiness',
  'body': "Before automating a process, four questions decide whether the automation will survive. Is the process stable, meaning it has not changed in three months and is not about to be replaced, because automating a moving target bakes in the current mess. Is the input standard, because a process fed by scanned faxes and free-text emails will spend its budget on exception handling rather than on the happy path. Is the volume worth it, since a task done twice a week by five minutes is four hours a year and a project to save it costs more than it returns. And is there an owner who will maintain it, because an automation without an owner decays into a bot nobody dares turn off. The fifth question is the one teams skip: what happens to the exceptions, since the happy path is usually eighty percent and the remaining twenty is where the people are. A process with a well-understood exception path automates well; one where every case is a judgement call automates the easy part and leaves the queue.",
  'code': r'''# a readiness score that says no, which is the useful output
def readiness(process: dict) -> tuple[int, list[str]]:
    score, notes = 0, []
    if process["months_unchanged"] >= 3: score += 25
    else: notes.append("process changed recently: automate after it settles")
    if process["structured_input_pct"] >= 80: score += 25
    else: notes.append(f"{100 - process['structured_input_pct']}% of inputs are unstructured")
    if process["hours_per_month"] >= 20: score += 25
    else: notes.append(f"only {process['hours_per_month']} hours a month: the return is thin")
    if process.get("owner") and process.get("exception_runbook"): score += 25
    else: notes.append("no owner or no exception runbook: it will decay")
    return score, notes

p = {"months_unchanged": 7, "structured_input_pct": 92, "hours_per_month": 140,
     "owner": "ops-lead", "exception_runbook": None}
score, notes = readiness(p)
print(score, "of 100", "ready" if score >= 75 else "not ready", notes)''',
  'lang': 'python'},
 {'name': 'Human tasks and SLAs',
  'body': "A human task is a work item in a queue with a due date, and the design decisions are about what happens when the date passes. The task needs a role rather than a named person, so absence does not stall the process, and a candidate group with a claim step so two people do not work the same case. It needs a priority that reflects the consequence rather than the arrival order, because a first-in-first-out queue puts the urgent case behind forty routine ones. The SLA is a target with three behaviours attached: a warning before the deadline, an escalation at it, and a recorded breach when it passes, since an SLA nobody measures is a wish. Two failure modes are worth naming. The queue that is measured on average hides the case that waited nine days while the average stayed at two, so measure the tail. And escalation that goes to a person with no capacity adds a second late task to the first, so the escalation target should be someone who can change the priority, not just read it.",
  'code': r'''# a work queue with a due date, a claim step and an escalation that goes somewhere useful
from datetime import datetime, timedelta, timezone

def create_task(case_id: str, role: str, priority: int, sla_hours: int) -> dict:
    now = datetime.now(timezone.utc)
    return {"case_id": case_id, "role": role, "priority": priority,
            "state": "unclaimed", "claimed_by": None,
            "due_at": now + timedelta(hours=sla_hours),
            "warn_at": now + timedelta(hours=sla_hours * 0.75),
            "escalate_to": "duty-manager"}          # someone who can change the priority

def next_task(tasks: list[dict], role: str) -> dict | None:
    mine = [t for t in tasks if t["role"] == role and t["state"] == "unclaimed"]
    # consequence first, arrival second: FIFO puts the urgent case behind forty routine ones
    return min(mine, key=lambda t: (-t["priority"], t["due_at"]), default=None)

def breaches(tasks: list[dict], now: datetime) -> dict:
    late = [t for t in tasks if t["due_at"] < now and t["state"] != "done"]
    waits = sorted((now - t["due_at"]).total_seconds() / 3600 for t in late)
    return {"count": len(late), "worst_hours": round(waits[-1], 1) if waits else 0,
            "median_hours": round(waits[len(waits) // 2], 1) if waits else 0}''',
  'lang': 'python'},
 {'name': 'Lean and six sigma',
  'body': "Lean and Six Sigma are two diagnoses that get applied to the same process and answer different questions. Lean asks where the waste is: waiting, over-processing, rework, handoffs, approvals that change nothing. Its instrument is a value stream map with the process time and the wait time on every step, and the ratio between them is usually the finding, since a process with two hours of work and nine days of elapsed time has a queue problem, not a work problem. Six Sigma asks how much the process varies, because a step that averages four days but ranges from one to twenty cannot be promised to anyone. Its instruments are the control chart and the capability measure, and the target is a defect rate, not a speed. Applied together the sequence matters: reduce the waiting first with Lean, because a process with a huge queue cannot be measured meaningfully, then reduce variation with Six Sigma, then automate the result. Automating before either is the expensive way to make the waste faster.",
  'code': r'''# value stream map: process time against elapsed time, the ratio is the finding
STEPS = [
    {"step": "intake",        "process_h": 0.5, "wait_h": 4},
    {"step": "credit check",  "process_h": 0.25, "wait_h": 26},
    {"step": "underwriting",  "process_h": 1.5, "wait_h": 48},
    {"step": "documentation", "process_h": 0.75, "wait_h": 18},
    {"step": "disbursement",  "process_h": 0.25, "wait_h": 6},
]

process = sum(s["process_h"] for s in STEPS)
elapsed = process + sum(s["wait_h"] for s in STEPS)
print(f"work {process:.2f}h, elapsed {elapsed:.2f}h, flow efficiency {process / elapsed:.1%}")

# and variation, which is the other question: a promise needs a range, not an average
import statistics
durations = [1.0, 1.2, 0.9, 12.0, 1.1, 0.8, 20.0, 1.0]          # days, per case
print("median", statistics.median(durations), "mean", round(statistics.mean(durations), 2),
      "p90", sorted(durations)[int(len(durations) * 0.9) - 1])''',
  'lang': 'python'},
 {'name': 'Case management',
  'body': "Not every process is a route. A case is a piece of work with a goal, a history and an unpredictable path: a claim with an injury, a dispute with three parties, an onboarding with a missing document. Modelling it as a flow chart produces a chart with forty branches that nobody maintains, which is why case management exists as a separate style. The model instead defines the case file, the milestones that must be reached, the tasks that can be raised at any time, and the rules that decide what is allowed next. The person handling it chooses the path, which is the point. What the system provides is the state, the documents, the deadlines and the audit, not the sequence. The design question that decides whether this works is what counts as done: a case with milestones and a closure decision can be managed, and a case with no definition of finished becomes a folder that is never closed and a queue nobody can size.",
  'code': r'''# a case: milestones and allowed actions, not a fixed route
CASE = {
    "id": "claim-2026-00814",
    "goal": "settle or decline the claim",
    "milestones": {
        "reported":        {"done": True,  "at": "2026-12-20T09:12:00+05:30"},
        "assessed":        {"done": False, "due": "2026-12-29"},
        "decision":        {"done": False, "due": "2027-01-05"},
        "paid_or_closed":  {"done": False, "due": "2027-01-10"},
    },
    "documents": ["claim_form.pdf", "photos.zip"],
    "missing": ["repair_quote"],
    "history": [],
}

ALLOWED = {
    "assessed":       ["request_document", "assign_assessor", "escalate"],
    "decision":       ["approve", "decline", "request_second_opinion"],
    "paid_or_closed": ["pay", "close_no_fault"],
}

def allowed_actions(case: dict) -> list[str]:
    current = next((m for m, v in case["milestones"].items() if not v["done"]), None)
    if current is None:
        return []
    if case["missing"]:
        return ["request_document"]                 # blocked on an input, and it says so
    return ALLOWED.get(current, [])

print(allowed_actions(CASE))''',
  'lang': 'python'},
 {'name': 'RACI and responsibility',
  'body': "Every process has a decision that two roles believe they own, and RACI is the cheapest way to find it before it becomes an argument. Responsible does the work, accountable answers for the outcome and is exactly one person per activity, consulted gives input before the decision, informed hears after it. The discipline is in the two constraints: one accountable per row, and no row where everyone is informed and nobody is accountable. In process terms the matrix maps onto the model, so every activity, gateway and human task has a named role, and every handoff between lanes has an accountable owner on each side. Two failure patterns are worth recognising. A matrix with eleven consulted roles is a decision that will take a week. And a matrix that describes the organisation chart rather than the work produces a process where every step crosses three departments, which is a design problem the matrix has merely documented.",
  'code': r'''# one accountable per activity, and the check that catches the matrix nobody owns
RACI = {
    "assess claim":        {"claims-officer": "R", "claims-lead": "A", "finance": "I"},
    "approve settlement":  {"claims-lead": "R", "head-of-claims": "A", "finance": "C", "legal": "C"},
    "pay":                 {"finance": "R", "finance-controller": "A", "claims-officer": "I"},
    "notify customer":     {"claims-officer": "R", "claims-lead": "A"},
}

def audit(raci: dict) -> list[str]:
    problems = []
    for activity, roles in raci.items():
        accountable = [r for r, v in roles.items() if v == "A"]
        if len(accountable) != 1:
            problems.append(f"{activity}: {len(accountable)} accountable, needs exactly 1")
        consulted = [r for r, v in roles.items() if v == "C"]
        if len(consulted) > 3:
            problems.append(f"{activity}: {len(consulted)} consulted, the decision will stall")
    return problems

for p in audit(RACI):
    print("problem:", p)''',
  'lang': 'python'},
 {'name': 'Audit and compliance',
  'body': "A process that touches money, health or personal data has to answer three questions years later: what happened, who decided, and on what evidence. The design decision that makes that possible is to record the events rather than the current state, because a status field tells you where a case is and not how it got there. Each event carries the case id, the actor, the timestamp, the action and the input the decision used, and it is append-only, so a correction is another event rather than an edit. Two further properties make it evidence rather than logging. The record has to be complete for the decisions that matter, which means the model itself names which activities are auditable, since a process that logs everything produces a haystack. And it has to be tamper-evident, with a hash chain or a write-once store, because an audit trail that an administrator can edit answers nothing. Retention follows the regulation, not the storage budget, and a personal data purge has to leave the audit record intact without the personal data in it.",
  'code': r'''# an append-only decision log with a hash chain: evidence, not a status column
import hashlib, json
from datetime import datetime, timezone

class DecisionLog:
    def __init__(self):
        self.events, self.prev = [], "0" * 64

    def record(self, case_id: str, actor: str, action: str, inputs: dict) -> dict:
        event = {"case_id": case_id, "actor": actor, "action": action,
                 "inputs": inputs,                            # what the decision was based on
                 "at": datetime.now(timezone.utc).isoformat(),
                 "prev": self.prev}
        digest = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
        event["hash"] = digest
        self.prev = digest
        self.events.append(event)
        return event

    def verify(self) -> bool:
        prev = "0" * 64
        for e in self.events:
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return False
            prev = e["hash"]
        return True

log = DecisionLog()
log.record("claim-2026-00814", "claims-lead", "approve", {"amount": 42000, "rule": "policy-7.2"})
print("chain intact:", log.verify())''',
  'lang': 'python'},
]
