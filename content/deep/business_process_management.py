from diagrams import chain, steps

PAGE = {
  'title': 'Business Process Management',
  'standfirst': 'Business process management is the discipline of finding how work actually flows, measuring it, and changing it on purpose. Learn to map, mine, simulate and govern a process before you automate a single step.',
  'what': {
    'plain': 'Business process management is a management discipline with a modelling notation attached. The discipline is: describe a process as it really runs, measure it, decide what to change, change it, and keep measuring. The notation is usually BPMN 2.0, a standard for drawing processes with pools, lanes, tasks, gateways and events. Around that sit process mining tools that reconstruct the real process from system logs, simulation tools that predict the effect of a change before you make it, and workflow engines that execute the model. BPM is not a product category, although vendors sell suites in its name.',
    'picture': 'A claims team believes its process takes four days. You export timestamps from the claims system and the document store, reconstruct each claim’s path, and find the real median is nine days with a long tail of thirty. The delay is not in the assessment step everyone blames; it is 2.6 days of waiting for documents to be re-uploaded because the upload failed silently. You fix that one integration, re-run the analysis, and the median drops to five. No new platform, no reorganisation.',
    'aside': 'Most process improvement does not need automation. It needs the measurement that shows where the waiting is, because in almost every process the waiting, not the working, is the cost.',
  },
  'why': {
    'problem': 'Processes grow by accretion. A workaround added in 2019 to satisfy one customer becomes a mandatory step for everyone, and nobody remembers why. Without a model and a measurement, the only available arguments are anecdotes, and the loudest team wins. BPM exists to make the argument empirical: this is the process, this is where the time goes, this is what changes if we remove this step. That is also what makes automation safe, because automating a step you have not measured usually automates the wrong one.',
    'before': 'The vocabulary came from quality management: Shewhart and Deming on variation, Toyota on waste, Hammer and Champy on reengineering in the early 1990s. The notation arrived later, standardised as BPMN by the Object Management Group in 2004 and revised as BPMN 2.0 in 2011. Process mining came out of the process science research community around Eindhoven, with Wil van der Aalst’s work on event logs turning system data into process models. The tools have consolidated; the method has not changed much.',
    'aside': 'The failure mode is a modelling exercise that produces a beautiful diagram nobody uses. A model earns its keep when it is tied to numbers: cycle time, arrival rate, rework rate, cost per case.',
  },
  'concepts': [
    {
      'name': 'Process discovery and the as-is map',
      'body': 'Discovery has three sources and you want all three. What people say they do, which gives you the intent and the exceptions they know about. What the systems record, which gives you the paths and the timings. What the documents say, which gives you the rules the process is supposed to follow. The gaps between the three are where the improvement lives. Map the as-is at the level of detail that answers your question: a five-step map for a management conversation, a twenty-step map with systems and handoffs for an automation decision. Do not model the to-be before you have seen the as-is; that is how processes get designed for a company that does not exist.',
      'code': r"""# as-is map, one line per step, with system and wait time
step,        actor,      system,     work_min, wait_hours
receive,     broker,     email,      5,        0
register,    ops,        policy db,  12,       6.5
assess,      assessor,   claims app, 45,       18.0
approve,     manager,    claims app, 6,        22.4
pay,         finance,    ledger,     8,        30.1""",
      'lang': 'text',
    },
    {
      'name': 'BPMN 2.0: pools, lanes, gateways, and events',
      'body': 'A pool is an organisation; lanes inside it are roles. Tasks are work, gateways are decisions (exclusive for one path, parallel for all, inclusive for some), and events mark starts, ends, timers, messages and errors. Boundary events attach to a task to handle the case where it takes too long or fails. The notation has a small core and a large periphery: stick to the core. A model a business person can read beats a model that is formally complete. Use collaboration diagrams when two organisations are involved, and never mix a message flow inside a pool with a sequence flow.',
      'code': r"""<bpmn:process id="Claims" isExecutable="true">
  <bpmn:startEvent id="start"/>
  <bpmn:sequenceFlow sourceRef="start" targetRef="assess"/>
  <bpmn:userTask id="assess" name="Assess damage"/>
  <bpmn:boundaryEvent id="late" attachedToRef="assess">
    <bpmn:timerEventDefinition><bpmn:timeDuration>P2D</bpmn:timeDuration></bpmn:timerEventDefinition>
  </bpmn:boundaryEvent>
  <bpmn:exclusiveGateway id="amount"/>
  <bpmn:sequenceFlow sourceRef="amount" targetRef="senior">
    <bpmn:conditionExpression>${claim.amount &gt; 5000}</bpmn:conditionExpression>
  </bpmn:sequenceFlow>
</bpmn:process>""",
      'lang': 'xml',
    },
    {
      'name': 'Process mining and event logs',
      'body': 'Process mining reconstructs what happened from event logs. Each row is one event: a case id, an activity, a timestamp, and optionally a resource. From that you get the real paths (a process map, not the designed one), the timings (waiting versus working), the variants (how many distinct paths exist, and how rare the rare ones are), and conformance (where reality departs from the model). The quality of the analysis is entirely the quality of the log: one case id that is reused across systems, one timestamp recorded in local time, and the whole picture is wrong. Clean the log before you believe the map.',
      'code': r"""SELECT case_id, activity, ts, resource
FROM   events
WHERE  ts >= '2026-01-01'
ORDER  BY case_id, ts;

-- the four questions the log answers
-- 1. variants:  SELECT path, count(*) FROM (string_agg(activity, '>' ORDER BY ts) per case) GROUP BY path
-- 2. waiting:   lead time minus sum of activity durations
-- 3. rework:    count of activities that repeat within a case
-- 4. handoffs:  count of distinct resources per case""",
      'lang': 'sql',
    },
    {
      'name': 'Modelling to simulation: cycle time and bottlenecks',
      'body': 'A model becomes useful when it carries numbers. Arrival rate, task duration distribution, resource count, and routing probabilities are enough for a discrete-event simulation, which answers questions a spreadsheet cannot: what happens to cycle time when one more assessor joins, or when a new mandatory check adds four minutes to every case. Little’s law gives the sanity check: the average number of items in the system equals arrival rate times average time in the system. If your model violates it, the model is wrong. Simulate before you automate, because the cheapest fix is often capacity, not software.',
      'code': r"""# simulation inputs, per task
task,        mean_min, sd_min, resources
assess,      45,       20,     3
approve,     6,        2,      1
pay,         8,        3,      1

# arrivals: 40 cases/day, peak 3x between 10:00 and 14:00
# question: cycle time at 40, 55 and 70 cases/day?""",
      'lang': 'text',
    },
    {
      'name': 'RPA vs workflow engines vs BPM suites',
      'body': 'Three tools that are often confused. RPA drives a user interface the way a person would: it clicks and types, which is powerful for systems with no API and brittle for systems that change. A workflow engine executes a process model with durable state, retries and human tasks, and needs APIs or services to call. A BPM suite adds modelling, a business rules engine, analytics and case management on top of a workflow engine. Choose by the constraint: no API means RPA; a long-running process with human steps means a workflow engine; a regulated process with audit and business-owned rules means a suite. Most real programmes use more than one, which is exactly when the boundaries need writing down.',
      'code': r"""constraint                     -> tool
no API, stable legacy screen   -> RPA, with a screenshot check on every run
API available, long-lived      -> workflow engine (Camunda, Temporal, Zeebe)
business owns rules, audit     -> BPM suite (Pega, Appian, ServiceNow)
one-off script, no humans      -> a cron job and a queue, not a platform""",
      'lang': 'text',
    },
    {
      'name': 'Human tasks, SLAs, and escalation',
      'body': 'A human task is a work item with an owner, a form, and a due date. The interesting design is what happens when it is late. A timer boundary event fires an escalation path: reassign, raise priority, notify a supervisor, or continue without the answer. Model the escalation as part of the process, not as an email someone sends when they notice. Service levels should be attached to the promise the customer was given, not to internal convenience, and the escalation should change something real. An escalation that only logs is a metric that makes the team feel monitored and the customer no better served.',
      'code': r"""<bpmn:userTask id="approve" name="Manager approval"/>
<bpmn:boundaryEvent id="escalate" attachedToRef="approve" cancelActivity="false">
  <bpmn:timerEventDefinition><bpmn:timeDuration>PT48H</bpmn:timeDuration></bpmn:timerEventDefinition>
</bpmn:boundaryEvent>
<bpmn:sequenceFlow sourceRef="escalate" targetRef="reassign"/>

<!-- non-interrupting: the original task stays open while the escalation runs -->""",
      'lang': 'xml',
    },
    {
      'name': 'Governance, process ownership, and KPIs',
      'body': 'A process without an owner drifts. The owner is one named person accountable for the end-to-end result, not the manager of one step. Governance is the small set of decisions that keep the process honest: who may change the model, how a change is tested, what the KPI is, and when it is reviewed. Choose few KPIs and choose them from the customer’s side of the process: cycle time from request to resolution, first-time-right rate, cost per case, and the tail rather than the average. Averages hide the cases that generate complaints, so report the ninetieth percentile too.',
      'code': r"""KPI                 definition                              target
cycle_time_p50      request to resolution, business hours   4 days
cycle_time_p90      same, ninetieth percentile              9 days
first_time_right    closed with no rework / all closed      92%
rework_rate         cases with a repeated activity          < 8%
cost_per_case       direct labour + system cost / cases     falling""",
      'lang': 'text',
    },
    {
      'name': 'Automation readiness and exception design',
      'body': 'A step is ready to automate when it is stable (it does not change every month), rules-based (the decision can be written down), digital (the input is not a fax), and volume-sufficient (the saving pays for the maintenance). Readiness is a checklist, not a feeling. Then design the exceptions first, because the happy path is the easy half: what happens when the input is missing, the system is down, the value is out of range, or the outcome needs a human judgement. An automation without an exception path pushes work into a queue nobody owns, and the queue becomes the real process within a quarter.',
      'code': r"""readiness check, per step
[ ] stable for 6 months (no rule change)
[ ] decision documented as a table the business signed
[ ] input available through an API or a reliable export
[ ] volume x handling time > maintenance cost
[ ] exception path designed and owned
[ ] rollback: the manual step can be reinstated in a day""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A four-day process that was really nine',
      'problem': 'A claims manager reports a four-day cycle time. Customers complain about two weeks. Both are describing the same process, from different data.',
      'steps': [
        {
          'text': 'Agree on the definition before arguing about the number. Cycle time from claim received to payment made, in business hours, including waiting. The manager was quoting the assessment step only.',
          'code': r"""definition: cycle_time = paid_at - received_at, business hours
old measure: assess_end - assess_start   (a step, not the process)""",
          'lang': 'text',
        },
        {
          'text': 'Reconstruct the real path from the event log rather than the model. The variants show that 31 percent of claims loop back for documents.',
          'code': r"""variant A: receive > register > assess > approve > pay         54%
variant B: receive > register > assess > request_docs > assess > approve > pay  31%
variant C: 14 other paths                                          15%""",
          'lang': 'text',
        },
        {
          'text': 'Measure waiting versus working inside the loop. The document request waits 2.6 days on average, and the re-assessment itself takes 12 minutes.',
          'code': r"""request_docs -> assess: mean wait 2.6 days, p90 6.1 days
assess (second time): mean 12 minutes""",
          'lang': 'text',
        },
        {
          'text': 'Fix the cause, not the symptom: the upload silently failed for files over 8 MB, so customers re-sent by email and an agent re-keyed them. Fix the limit and the error message.',
          'code': r"""before: 31% of claims enter the loop
after:  6% (files > 8MB now accepted, failures now show an error)""",
          'lang': 'text',
        },
      ],
      'final': 'A process definition everyone shares, a loop removed at its cause, and a median that moved from nine days to five without a new platform.',
    },
    {
      'title': 'Automating a step that made the process slower',
      'problem': 'A team automates the assessment step with RPA and the cycle time gets worse. The automation is faster than the human; the process is slower.',
      'steps': [
        {
          'text': 'Look at the arrival pattern, not just the task time. The automation runs in a batch at 02:00, so every case waits until the batch regardless of when it arrived.',
          'code': r"""human:   assess on arrival, mean 45 min, cases flow continuously
rpa:     batch at 02:00, task 4 min, every case waits 0-24h""",
          'lang': 'text',
        },
        {
          'text': 'Compute the effect with Little’s law instead of arguing: doubling the batch interval doubles the average wait, whatever the task time becomes.',
          'code': r"""W = L / lambda
human:  L ~ 1.2 cases in process, lambda 8/hour -> W ~ 9 min
rpa:    L ~ 60 cases waiting,     lambda 8/hour -> W ~ 7.5 hours""",
          'lang': 'text',
        },
        {
          'text': 'Change the trigger from batch to event: the case enters the queue when the document arrives, and the bot polls every two minutes.',
          'code': r"""trigger: queue item created -> bot picks up within 120s
batch window kept only for the nightly reconciliation""",
          'lang': 'text',
        },
        {
          'text': 'Keep the measurement in place so the next change is judged on the process metric, not the task metric.',
          'code': r"""dashboard: cycle_time_p50, p90, queue depth, bot success rate
review:    weekly, owner is the process owner, not the bot team""",
          'lang': 'text',
        },
      ],
      'final': 'An event-driven bot, a queue that drains continuously, and a metric that measures the customer’s wait rather than the robot’s speed.',
    },
    {
      'title': 'A process model nobody could execute',
      'problem': 'A consultancy delivers a 180-element BPMN model of the onboarding process. The workflow engine team cannot implement it, and the business cannot read it.',
      'steps': [
        {
          'text': 'Split the model by audience. One page for the business: seven steps, the decisions that matter, and the exceptions. One model for the engine: executable, with every gateway condition explicit.',
          'code': r"""business view:   7 tasks, 3 decisions, 4 exceptions
engine view:    21 tasks, 9 gateways, 6 boundary events, typed variables""",
          'lang': 'text',
        },
        {
          'text': 'Make every gateway condition a named rule with a test table, rather than an expression buried in the XML.',
          'code': r"""gateway: docsComplete
  condition: ${docs.identityVerified && docs.addressVerified}
  test: (true,true)->complete (true,false)->request (false,true)->request""",
          'lang': 'xml',
        },
        {
          'text': 'Model the exceptions the business actually sees, with an owner for each, instead of a generic error end event.',
          'code': r"""exceptions: docsRejected, sanctionsHit, duplicateApplication, timeout
each: boundary event -> named path -> owner queue -> SLA""",
          'lang': 'text',
        },
        {
          'text': 'Version the model with the process, and retire the consultancy deck. A model that lives outside the repository is a picture, not a process.',
          'code': r"""repo/processes/onboarding/
  onboarding.bpmn          (executable)
  onboarding.business.md   (the seven-step view, generated)
  decisions/docs-complete.dmn""",
          'lang': 'text',
        },
      ],
      'final': 'Two models for two audiences, generated from one source, with every decision testable and every exception owned.',
    },
    {
      'title': 'A KPI that made the process worse',
      'problem': 'A team is measured on average handling time per case. Handling time falls by 40 percent and customer complaints double.',
      'steps': [
        {
          'text': 'Notice what the metric rewards: closing a case quickly, not resolving it. The cheapest way to lower handling time is to close the case and let the customer call back, which creates a new case with a new clock.',
          'code': r"""before: 1.0 cases per customer, 42 min average handling
after:  1.6 cases per customer, 25 min average handling""",
          'lang': 'text',
        },
        {
          'text': 'Measure the customer’s journey instead: total contact time per resolved issue, including repeats, and the first-time-right rate.',
          'code': r"""contact_time_per_issue = sum(handling) across all cases for one issue
first_time_right      = issues resolved with one contact / all issues""",
          'lang': 'text',
        },
        {
          'text': 'Change the target and the review together: a metric without a review cadence and an owner reverts within two months.',
          'code': r"""target: contact_time_per_issue <= 45 min, first_time_right >= 88%
review: monthly, owner: service manager, with three example issues read aloud""",
          'lang': 'text',
        },
        {
          'text': 'Check the new metric cannot be gamed the same way: it counts repeats, so closing early makes it worse, and it is measured per issue, not per case.',
          'code': r"""gaming check: does the cheapest way to improve this number hurt the customer?
for contact_time_per_issue: no, it includes the repeats""",
          'lang': 'text',
        },
      ],
      'final': 'A metric from the customer’s side of the process, a review that reads real cases, and handling time kept as a diagnostic rather than a target.',
    },
  ],
  'mistakes': [
    {
      'title': 'Modelling the to-be before the as-is',
      'wrong': r"""# two-day workshop, a clean future-state diagram, no data
to_be.bpmn  (14 tasks, all rational, none observed)""",
      'right': r"""# start from the log and the people
as_is.md    (paths, wait times, variants)
to_be.md    (only the changes the data justifies)""",
      'why': 'A future-state model designed without the as-is describes a process for an organisation that does not exist. It misses the workarounds that carry the real exceptions, and the implementation discovers them one at a time.',
    },
    {
      'title': 'Trusting the event log without cleaning it',
      'wrong': r"""SELECT * FROM events ORDER BY ts;   -- local timestamps, reused case ids""",
      'right': r"""-- normalise to UTC, one case id per real case, drop test accounts
SELECT case_id, activity, ts AT TIME ZONE 'UTC' AS ts FROM events WHERE is_test = false;""",
      'why': 'Mixed timezones produce negative durations; a reused case id merges two cases into one impossible path; test accounts create variants that never happen. The map looks authoritative and is wrong.',
    },
    {
      'title': 'Automating the step instead of fixing the wait',
      'wrong': r"""# the slowest task is 45 minutes, so automate it
rpa: assess step, saves 40 min per case""",
      'right': r"""# the process waits 41 hours for documents, so fix the upload
integration fix: saves 2.6 days per case""",
      'why': 'In most processes the working time is a small fraction of the elapsed time. Automating work saves minutes; removing waiting saves days. Measure before choosing what to automate.',
    },
    {
      'title': 'An escalation that only logs',
      'wrong': r"""SLA breach -> write an audit record -> close""",
      'right': r"""SLA breach -> reassign to supervisor queue, raise priority, notify owner""",
      'why': 'An escalation that changes nothing teaches the team that breaches are normal. The escalation must move the work to someone who can act, or remove the constraint that caused the delay.',
    },
    {
      'title': 'A KPI that rewards closing rather than resolving',
      'wrong': r"""target: average handling time per case < 25 minutes""",
      'right': r"""target: contact time per resolved issue < 45 minutes, first time right > 88%""",
      'why': 'Per-case metrics reward closing cases, which is easiest by closing them early and letting the customer call back. Measure the customer’s journey and count the repeats.',
    },
  ],
  'interview': [
    {
      'q': 'How do you start a process improvement without a mandate to buy anything?',
      'a': 'With an event log and a definition. I pick one process, agree what cycle time means with its owner, export the timestamps from the systems involved, and reconstruct the real paths. That produces the waiting time, the rework rate and the variants, which is usually enough to find one fix that needs no new platform. Improvement before tooling is also how you earn the right to spend.',
    },
    {
      'q': 'What is the difference between a task and an event in BPMN, and why does it matter?',
      'a': 'A task is work that is performed; an event is something that happens. Timers, messages and errors are events, and they are how a model expresses waiting, interruption and failure. Confusing the two produces models where a timeout is drawn as a task, which then hides who owns the escalation and how it is measured.',
    },
    {
      'q': 'When is RPA the right tool and when is it a mistake?',
      'a': 'RPA is right when the only way into a system is its user interface and the screen is stable: a legacy application with no API, a vendor portal. It is a mistake when an API exists, when the screen changes monthly, or when the volume is too low to pay for maintenance. Every RPA bot needs a screenshot check and an owner, because a silent failure looks like success.',
    },
    {
      'q': 'A process owner says the process takes four days; the data says nine. What do you do?',
      'a': 'Reconcile the definitions first, because the two numbers usually measure different things: one is a step, the other is end to end, or one counts business hours and the other calendar days. Then show the reconstructed path with the waiting time inside it. Once the owner sees their own process in the data, the conversation moves from defending a number to fixing a loop.',
    },
    {
      'q': 'How do you decide which steps to automate first?',
      'a': 'By the saving and the risk. Volume times handling time gives the saving; stability, rule clarity, input quality and exception complexity give the risk. I rank by saving divided by risk and take the top one, and I always design the exception path before the happy path, because the exceptions are what the manual process was really doing.',
    },
    {
      'q': 'What makes a process KPI useful rather than decorative?',
      'a': 'Three things: it measures the customer’s experience of the process rather than one team’s activity, the cheapest way to improve it does not hurt the customer, and it has an owner and a review cadence with real cases read aloud. I report the ninetieth percentile as well as the median, because averages hide the cases that generate the complaints.',
    },
    {
      'q': 'How would you design the exception path for an automated decision?',
      'a': 'Enumerate the exceptions from the log rather than imagination: missing data, out-of-range values, conflicting records, system timeouts, and cases a human would judge differently. For each, name the owning queue, the information the human needs, and the SLA. Then measure the exception rate, because a 40 percent exception rate means the automation is a router, not a decision.',
    },
    {
      'q': 'What does governance of a process actually consist of?',
      'a': 'A named owner accountable for the end-to-end result, a small set of KPIs with a review rhythm, a change process that tests a model change before it goes live, and a rule about who may edit the model. Without the owner, the process drifts; without the change process, a well-meaning edit breaks an exception nobody remembers.',
    },
    {
      'q': 'How do you model a process that has two organisations in it?',
      'a': 'A collaboration diagram: one pool per organisation, lanes for roles inside each, and message flows between the pools. Sequence flows stay inside a pool, because each organisation controls only its own work. The model then shows the handoffs, which is where the delays and the disagreements live.',
    },
    {
      'q': 'A programme wants to buy a BPM suite to fix a process problem. What do you ask?',
      'a': 'Which step is slow, how do you know, and what have you tried? If nobody can answer with data, the problem is measurement and the suite will make it more expensive. If the answer is a long-running process with human tasks, business-owned rules and an audit requirement, a suite is a reasonable buy. The tool follows the diagnosis.',
    },
  ],
  'practice': [
    {
      'task': 'Map one real process you can observe (a reimbursement, an approval, a support queue) at as-is level with wait times, then name the single largest wait and its cause.',
      'good': 'The map distinguishes working time from waiting, the largest wait is supported by timestamps rather than memory, and the cause is a mechanism (a batch, a handoff, a missing integration) rather than a person.',
    },
    {
      'task': 'Export or fabricate an event log for a small process, then answer four questions from it: variants, waiting time, rework rate, handoffs per case.',
      'good': 'The log is clean (one case id, UTC, test data removed), the four answers are computed rather than estimated, and the candidate can say which of the four they would fix first and why.',
    },
    {
      'task': 'Take an automated step with no exception design and write the exception path: the cases, the owner, the information a human needs, and the metric.',
      'good': 'Every exception is drawn from real cases, each has a named owner and a queue, and the design includes the exception rate that would make the automation not worth keeping.',
    },
  ],
  'next': [
    ['BPMN 2.0 specification (OMG)', 'https://www.omg.org/spec/BPMN/2.0/'],
    ['Camunda BPMN reference', 'https://docs.camunda.io/docs/components/modeler/bpmn/'],
    ['Process Mining: Data Science in Action, Wil van der Aalst', 'https://www.springer.com/gp/book/9783662498507'],
    ['DMN decision model specification', 'https://www.omg.org/spec/DMN/'],
  ],
}

COMPANY = [
  {
    'title': 'An insurer whose claims process was nothing like the manual',
    'context': 'A general insurer has 400 staff handling motor claims across four regional offices. The operations manual describes eleven steps. The claims system, the document store and the payment ledger together record about thirty. The head of claims wants a 20 percent reduction in cycle time and has budget for a platform, which is exactly the situation where measurement first saves money.',
    'flow': [
      {
        'step': 'Agree the definition with the owner, in writing: cycle time from first notification of loss to payment, in business hours, including waiting and rework.',
        'code': r"""cycle_time = paid_at - fnol_at   (business hours, Mon-Sat 09:00-18:00)
segments:   motor own-damage, motor third-party, total loss""",
        'lang': 'text',
      },
      {
        'step': 'Build one event log from three systems, with a single case id from the claims system and every timestamp normalised to UTC. Test accounts and training cases are excluded by rule, not by eye.',
        'code': r"""SELECT claim_id, activity, ts AT TIME ZONE 'UTC' AS ts, actor
FROM   unioned_events
WHERE  is_test = false AND ts >= '2026-01-01'""",
        'lang': 'sql',
      },
      {
        'step': 'Analyse variants before averages. Nineteen paths exist; three of them cover 84 percent of claims, and the longest path accounts for most of the tail.',
        'code': r"""variant 1: fnol > register > assess > approve > pay              61%
variant 2: fnol > register > assess > request_docs > assess > ... 23%
variant 19: total loss path, 14 activities                          2%""",
        'lang': 'text',
      },
      {
        'step': 'Attribute the waiting. Of a nine-day median, 2.6 days is waiting for documents and 1.9 days is the gap between approval and payment, which runs on a nightly batch.',
        'code': r"""waiting_documents   2.6 d
approval_to_payment 1.9 d
assessment_queue    1.4 d
actual_work         0.3 d   (sum of task durations)""",
        'lang': 'text',
      },
      {
        'step': 'Fix in order of size, and re-measure after each change so the attribution stays honest: an upload fix, an intraday payment run, and only then a workflow engine for the assessment queue.',
        'code': r"""change 1: document upload fix        -> median 9.0 -> 6.4 days
change 2: payment run twice daily    -> median 6.4 -> 4.9 days
change 3: workflow for assessment    -> queue wait 1.4 -> 0.6 days""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'The first analysis showed a negative cycle time for 40 claims',
        'why': 'Two systems recorded timestamps in local time without an offset, and one office ran on a different clock during a data migration.',
        'fix': 'Normalise every timestamp to UTC at the source and reject any event whose timestamp precedes its case creation.',
      },
      {
        'what': 'A fix that improved the average and made the tail worse',
        'why': 'The team prioritised easy claims to improve the mean, so complex claims waited longer and the ninetieth percentile rose by two days.',
        'fix': 'Report p50 and p90 together, and set the target on p90 for the segment that generates complaints.',
      },
      {
        'what': 'A workflow engine introduced for a queue that was not the bottleneck',
        'why': 'The loudest complaint came from the assessment team, whose queue was 1.4 days, while the document wait was 2.6 days and invisible.',
        'fix': 'Rank the waits by size from the log before choosing a project, and present the ranking to the owner with the data behind it.',
      },
    ],
    'question': 'When the data shows the biggest win is an integration fix that no team owns, who is accountable for making it happen?',
  },
  {
    'title': 'A permit process with a statutory clock',
    'context': 'A city authority issues building permits. The law sets a decision deadline of 60 calendar days, after which the application is deemed approved. The process involves a completeness check, a technical review, a public notice period and a decision. The authority is measured on the percentage of decisions inside the deadline, currently 71 percent.',
    'flow': [
      {
        'step': 'Define the clock precisely, because the legal deadline is calendar days and the operational reporting uses working days. Both are reported, and the legal one governs.',
        'code': r"""legal_clock:   60 calendar days from a complete application
operational:   working days, excludes public holidays
reporting:     both, with the legal figure first""",
        'lang': 'text',
      },
      {
        'step': 'Model the process as BPMN with the statutory clock as an explicit boundary timer on the review task, so the model and the law agree.',
        'code': r"""<bpmn:boundaryEvent id="deadline" attachedToRef="technicalReview">
  <bpmn:timerEventDefinition><bpmn:timeDate>${application.completeAt + P60D}</bpmn:timeDate></bpmn:timerEventDefinition>
</bpmn:boundaryEvent>""",
        'lang': 'xml',
      },
      {
        'step': 'Find where the days go. The completeness check consumes 9 days of the 60 on average, because it is a manual queue, and the public notice period is fixed at 21 days by law.',
        'code': r"""completeness_check  9.1 d  (manual queue, no SLA)
technical_review    12.4 d (capacity constrained, 3 reviewers)
public_notice       21.0 d (statutory, fixed)
decision_issue      4.2 d  (batch print and post)""",
        'lang': 'text',
      },
      {
        'step': 'Change what is legal to change. The completeness check becomes a checklist the applicant completes with validation, freeing nine days; reviewers get a triage rule so simple applications skip the full review.',
        'code': r"""change 1: validated completeness checklist -> 9.1 d to 1.2 d
change 2: triage rule (DMN) -> 40% of applications need no full review
result:   71% -> 94% inside the statutory deadline""",
        'lang': 'text',
      },
      {
        'step': 'Keep the audit trail the law requires: every decision with the rule applied, the reviewer, and the timestamp, exported monthly and retained for the statutory period.',
        'code': r"""decision_log: application_id, rule_version, reviewer, decided_at, outcome
retention:    7 years, immutable, monthly export with a checksum""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'Applications deemed approved because the clock ran out while waiting for an internal review',
        'why': 'The clock started at submission, but the completeness check sat in a queue that nobody measured, so internal waiting consumed the statutory window.',
        'fix': 'Report the queue time inside the clock, and put the completeness check under an SLA with an owner.',
      },
      {
        'what': 'The triage rule rejected an application that should have been approved',
        'why': 'The decision table had no row for a valid building type added by a bylaw change, and the default row sent it to rejection instead of review.',
        'fix': 'Every decision table needs an explicit otherwise row that routes to human review, and a change control that links bylaw updates to rule updates.',
      },
      {
        'what': 'The published statistics disagreed with the legal record',
        'why': 'Operational reporting used working days and excluded a holiday that the legal clock counted, so two numbers described the same applications differently.',
        'fix': 'Publish both figures with their definitions, and make the legal clock the one that triggers escalation.',
      },
    ],
    'question': 'When the law sets the deadline and the operations team owns the queue, which one governs how the process is changed, and who signs off?',
  },
]

PROJECTS = [
  {
    'title': 'Map, measure and simulate one real process',
    'brief': 'Take a process you can observe, map it at as-is level with wait times, then build a simulation that answers one capacity question.',
    'time': 'A weekend',
    'stack': 'A BPMN modeler (bpmn.io or Camunda Modeler), a spreadsheet, any discrete-event simulator',
    'steps': [
      {
        'text': 'Map the as-is with a table before drawing anything: step, actor, system, work minutes, wait hours. The table is where the insight usually appears.',
        'code': r"""step, actor, system, work_min, wait_hours
request, employee, intranet, 4, 0
approve, manager, email, 3, 19.5
pay, finance, ledger, 6, 26.0""",
        'lang': 'text',
      },
      {
        'text': 'Draw the BPMN model from the table, with lanes per actor and one gateway per real decision, and no element that is not in the table.',
        'code': r"""lanes: employee | manager | finance
tasks: request | approve | pay
gateway: approved? (exclusive)""",
        'lang': 'text',
      },
      {
        'text': 'Simulate one question with real numbers: what happens to cycle time at twice the arrival rate with the same number of approvers.',
        'code': r"""inputs: arrival 20/day and 40/day, approve mean 3 min sd 1, resources 1
output: p50 and p90 cycle time, queue depth at the approver""",
        'lang': 'text',
      },
      {
        'text': 'Check the result against Little’s law and against the observed data, and write down what the model cannot tell you.',
        'code': r"""W = L / lambda:  1.8 items / 0.83 per hour = 2.2 hours
observed:        2.4 hours median
limit:           the model assumes independence; the month-end spike breaks that""",
        'lang': 'text',
      },
    ],
    'done': [
      'A table, a BPMN model and a simulation that agree with each other',
      'The capacity question has a numeric answer with a stated confidence',
      'The model is checked against Little’s law and against observed data',
      'The limits of the model are written down, including what it cannot predict',
    ],
    'learn': 'As-is mapping, BPMN basics, simulation inputs, and the habit of validating a model against arithmetic and observation.',
  },
  {
    'title': 'Mine an event log and write a conformance report',
    'brief': 'Build a small event log, mine it for variants and waiting time, then compare reality with a designed model and report the gaps.',
    'time': 'One evening',
    'stack': 'SQLite or Postgres, SQL, any process mining tool or plain SQL',
    'steps': [
      {
        'text': 'Create the log with the four columns mining needs, and deliberately include the messy realities: a reused id, a local timestamp, a test account.',
        'code': r"""CREATE TABLE events (case_id text, activity text, ts timestamptz, resource text);
-- include: one case id reused across two cases, one ts without offset, one test user""",
        'lang': 'sql',
      },
      {
        'text': 'Clean it, and record every cleaning decision, because the report has to survive someone else re-running it.',
        'code': r"""-- 1. drop test accounts  2. normalise to UTC  3. split the reused case id
-- 4. drop events before case creation, with a count of how many""",
        'lang': 'sql',
      },
      {
        'text': 'Compute variants, waiting time, rework and handoffs, then compare the paths with the designed model and list the deviations.',
        'code': r"""deviation 1: 23% of cases repeat assess after request_docs (model: never)
deviation 2: 4% skip approve entirely (model: mandatory)
deviation 3: p90 handoffs per case = 6 (model: 3)""",
        'lang': 'text',
      },
      {
        'text': 'Write the report with one recommendation tied to the largest deviation, its expected effect and how it would be measured.',
        'code': r"""recommendation: fix the document upload (largest deviation)
expected: -2.6 d median, -5.1 d p90
measure: cycle_time_p50 and p90, weekly, same definition""",
        'lang': 'text',
      },
    ],
    'done': [
      'The cleaning steps are documented and reproducible',
      'Variants, waiting, rework and handoffs are all computed from the log',
      'Deviations from the designed model are listed with their size',
      'One recommendation with an expected effect and a measurement plan',
    ],
    'learn': 'Event log preparation, the four core mining questions, conformance checking, and writing an analysis someone can act on.',
  },
  {
    'title': 'Design the exception path for an automated decision',
    'brief': 'Take a rule-based decision (credit limit, claim triage, permit triage), automate the happy path, and design every exception with an owner and a metric.',
    'time': 'A few hours',
    'stack': 'DMN or a decision table, a queue, a dashboard',
    'steps': [
      {
        'text': 'Write the decision as a table with an explicit otherwise row that routes to human review, never to rejection.',
        'code': r"""1  amount <= 5000  && score > 700  -> approve
2  amount <= 5000  && score > 600  -> review
3  amount > 5000                    -> review
otherwise                           -> review (unknown inputs)""",
        'lang': 'text',
      },
      {
        'text': 'Enumerate the exceptions from real data: missing fields, conflicting records, out-of-range values, timeouts, and the cases a human would judge differently.',
        'code': r"""missing_income_doc, bureau_timeout, id_mismatch, amount_above_cap, manual_override""",
        'lang': 'text',
      },
      {
        'text': 'For each exception, name the queue, the information the human needs, and the SLA. An exception with no owner is a queue nobody drains.',
        'code': r"""missing_income_doc -> DocsQueue, shows application + checklist, SLA 4h
bureau_timeout     -> AutoRetry 3x then RiskQueue, SLA 2h""",
        'lang': 'text',
      },
      {
        'text': 'Instrument the exception rate, because a high rate means the automation is a router; set the threshold at which the rule is revisited.',
        'code': r"""exception_rate target < 15%
if > 25% for two weeks: rule review, not more automation""",
        'lang': 'text',
      },
    ],
    'done': [
      'The decision table has an explicit otherwise row routing to a human',
      'Every exception has an owner, a queue and an SLA',
      'The exception rate is measured and has a review threshold',
      'There is a documented way to reinstate the manual step within a day',
    ],
    'learn': 'Exception-first design, DMN-style decision tables, queue ownership, and the metrics that keep an automation honest.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'practical', 'practical', 'debugging', 'practical',
  'system design', 'system design', 'practical', 'system design', 'fundamentals',
]

DIAGRAMS = {
  'concept': {
    'Process discovery and the as-is map': {
      'svg': chain([
        {'t': 'What people say', 's': 'interviews, the intended process', 'f': 'memory smooths out the workarounds'},
        {'t': 'What systems record', 's': 'timestamps, paths, resources', 'f': 'dirty logs produce a confident wrong map'},
        {'t': 'What documents say', 's': 'policy, law, the manual', 'f': 'the manual describes a process nobody runs'},
        {'t': 'The gaps', 's': 'where the three disagree', 'f': 'a gap dismissed as an exception is usually the cost'},
        {'t': 'As-is map', 's': 'steps, waits, handoffs', 'f': 'modelling detail nobody will use'},
        {'t': 'One question', 's': 'what the map must answer', 'f': 'a map with no question becomes a wall poster'},
      ]),
      'caption': 'Discovery is three sources compared, not one source believed.',
      'steps': steps(
        ('What people say', 'Captures intent and the exceptions people know about.',
         'A description of the process as it is supposed to work.',
         'Interviews alone produce a rationalised process with the workarounds removed.'),
        ('What systems record', 'Supplies paths, timings and resources.',
         'An event log per case, per activity, per timestamp.',
         'A log with reused ids or mixed timezones produces a map that is authoritative and wrong.'),
        ('What documents say', 'Supplies the rules the process must follow.',
         'Policy, law and the operations manual.',
         'The manual usually describes a process that stopped running years ago, which is itself a finding.'),
        ('The gaps', 'Locates the improvement.',
         'A short list of differences with a size attached.',
         'Calling a systemic gap an exception is how a 2.6 day wait stays invisible for years.'),
        ('As-is map', 'States the process at the detail the question needs.',
         'Steps, wait times, handoffs, systems.',
         'Over-modelling produces a diagram nobody reads; under-modelling hides the wait that matters.'),
        ('One question', 'Keeps the map purposeful.',
         'A decision the map supports.',
         'A map built to be complete answers nothing and gets filed.'),
      ),
    },
    'Process mining and event logs': {
      'svg': chain([
        {'t': 'Systems', 's': 'claims app, documents, ledger', 'f': 'a system with no timestamps cannot be mined'},
        {'t': 'Event log', 's': 'case id, activity, timestamp, resource', 'f': 'one reused case id merges two cases'},
        {'t': 'Cleaning', 's': 'UTC, test data out, ids split', 'f': 'skipped cleaning invalidates everything after'},
        {'t': 'Variants', 's': 'the real paths, with counts', 'f': 'averages hide the path that causes the tail'},
        {'t': 'Waiting', 's': 'lead time minus work time', 'f': 'work and wait conflated in one number'},
        {'t': 'Recommendation', 's': 'one change, sized, measurable', 'f': 'a dashboard with no decision attached'},
      ]),
      'caption': 'From system timestamps to a decision, and the point where each step loses the truth.',
      'steps': steps(
        ('Systems', 'Record what happened and when.',
         'Rows with a case reference and a timestamp.',
         'A step performed on paper or in email leaves no trace, so the log shows a gap that looks like waiting.'),
        ('Event log', 'Becomes the evidence base.',
         'One row per event, ordered per case.',
         'A case id reused across two real cases merges them into an impossible path that dominates the analysis.'),
        ('Cleaning', 'Makes the log trustworthy.',
         'UTC timestamps, no test accounts, one id per case.',
         'Un-cleaned logs produce negative durations and phantom variants, and every later number is suspect.'),
        ('Variants', 'Shows how the process actually runs.',
         'Path counts, and the share of cases on each path.',
         'Reporting only the average path hides that a small variant causes most of the delay.'),
        ('Waiting', 'Separates time in the queue from time being worked on.',
         'A decomposition of lead time by activity and by wait.',
         'A single elapsed number per step makes automation look like the answer when capacity is.'),
        ('Recommendation', 'Turns the analysis into one change.',
         'A sized change with a measurement plan.',
         'An analysis that ends in a dashboard transfers the work to nobody and changes nothing.'),
      ),
    },
    'Automation readiness and exception design': {
      'svg': chain([
        {'t': 'Candidate step', 's': 'volume, rule-based, digital input', 'f': 'a step that changes monthly is not ready'},
        {'t': 'Rule written down', 's': 'a table the business signed', 'f': 'a rule in one person’s head automates that person'},
        {'t': 'Happy path', 's': 'the easy 60 percent', 'f': 'shipping only this pushes work into a queue'},
        {'t': 'Exceptions', 's': 'named, owned, with an SLA', 'f': 'a generic error queue nobody drains'},
        {'t': 'Instrumentation', 's': 'exception rate, success rate, cycle time', 'f': 'no measure means no way to notice drift'},
        {'t': 'Rollback', 's': 'manual step restorable in a day', 'f': 'an automation you cannot switch off'},
      ]),
      'caption': 'Readiness is a checklist, and the exceptions are the design.',
      'steps': steps(
        ('Candidate step', 'Passes the readiness questions before any build.',
         'A step that is stable, rules-based, digital and high volume.',
         'Automating an unstable step guarantees maintenance work and an unreliable process.'),
        ('Rule written down', 'Makes the decision explicit and owned.',
         'A table or DMN model the business has signed.',
         'A rule that lives in one experienced person’s head cannot be automated; it can only be copied badly.'),
        ('Happy path', 'Handles the majority case quickly.',
         'An automated decision with a clear outcome.',
         'Automating only the happy path converts a manual process into a queue of exceptions nobody budgeted for.'),
        ('Exceptions', 'Designs the other 20 to 40 percent.',
         'Named paths, owning queues, information a human needs, SLAs.',
         'A single generic error path hides which exception dominates, so it is never fixed.'),
        ('Instrumentation', 'Makes drift visible.',
         'Exception rate, success rate, and the process cycle time.',
         'Without measurement, a rule that quietly stopped matching reality looks like a working automation.'),
        ('Rollback', 'Keeps the manual option alive.',
         'A documented way to reinstate the manual step.',
         'An automation with no rollback turns a bug into an outage with no manual fallback.'),
      ),
    },
  },
}

VIDEOS = {
  'Process discovery and the as-is map': {
    'id': 'fcWDlQWFbrQ', 'title': 'Introduction to Process Mapping',
    'channel': 'Paul Deane', 'length': '25:00', 'views': '264,047',
    'why': 'A patient, practical walk through mapping a real process, including how to interview the people who run it.',
  },
  'BPMN 2.0: pools, lanes, gateways, and events': {
    'id': 'VKTpsS-8-UA', 'title': 'The Only BPMN Tutorial You Will Ever Need To Watch',
    'channel': 'Stefano - The Agile Business', 'length': '22:36', 'views': '775',
    'why': 'Covers events, tasks and gateways in one sitting with a readable model, which is most of what a practitioner needs.',
  },
  'Process mining and event logs': {
    'id': 'S_QR50mv8CU', 'title': 'Conformance Checking and Object Centric Process Mining in Celonis and ProM',
    'channel': 'Wil van der Aalst', 'length': '28:36', 'views': '7,341',
    'why': 'From the researcher who defined the field: how to check reality against a model, with real tools on screen.',
  },
  'Modelling to simulation: cycle time and bottlenecks': {
    'id': 'b_47NV2ibzw', 'title': 'Simulate Processes to Quantify Performance',
    'channel': 'VisualParadigm', 'length': '9:46', 'views': '14,936',
    'why': 'Shows a process simulation producing cycle time and identifying a bottleneck, which is the point of modelling with numbers.',
  },
  'RPA vs workflow engines vs BPM suites': {
    'id': 'M1iPwd0j92Y', 'title': 'RPA VS BPM - One Goal but Two Solutions',
    'channel': 'Technical RPA', 'length': '6:46', 'views': '1,347',
    'why': 'Sets the two approaches side by side with the constraint that decides between them, which is the question that matters.',
  },
  'Human tasks, SLAs, and escalation': {
    'id': 't_4F8fSvAvU', 'title': 'Tutorial: BPMN Boundary Events and How to Use them in Camunda',
    'channel': 'Camunda', 'length': '34:21', 'views': '8,537',
    'why': 'Boundary events are how a late human task is handled in a real model, demonstrated by the people who build the engine.',
  },
  'Governance, process ownership, and KPIs': {
    'id': 'c4_sU7Ozbxw', 'title': 'Process Owners: What, Why, Who, and How',
    'channel': 'JFlinch', 'length': '8:05', 'views': '2,876',
    'why': 'Explains the role that makes a process change stick, which is the part most improvement programmes skip.',
  },
  'Automation readiness and exception design': {
    'id': 'mUn2NlV7ZHI', 'title': 'Exception Handling Best Practices for System Design',
    'channel': 'The Architect’s Notebook', 'length': '7:46', 'views': '312',
    'why': 'A clear treatment of designing the failure path first, which is exactly what an automation needs before launch.',
  },
}
