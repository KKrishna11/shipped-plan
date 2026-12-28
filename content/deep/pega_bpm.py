from diagrams import chain, steps

PAGE = {
  'title': 'Pega BPM',
  'standfirst': 'Pega Platform is a low-code application platform built on case management and rules. Learn how cases move, how rules resolve, how data pages feed a screen, and what actually breaks in a large Pega estate.',
  'what': {
    'plain': 'Pega Platform is an enterprise application platform where you build by composing rules rather than by writing files. A case type describes a piece of work: a claim, a dispute, a loan application. Stages and steps describe how that work moves, with processes and assignments behind each step. Everything else is a rule: a data page that loads customer details, a decision table that chooses a routing queue, a section or a view that renders the screen, an access role that decides who may approve. Rules live in rulesets, rulesets belong to applications, and an application version decides which rules a user actually sees at run time.',
    'picture': 'A customer disputes a card charge. The case enters the Dispute case type at the Intake stage. An assignment asks an agent to confirm the merchant details; a data page fetches the transaction from the card processor. A decision table picks the queue by amount and reason. An SLA gives the agent two days. When the agent submits, the case moves to Investigation, a different work queue, and a different access role becomes relevant. Every one of those pieces is a separate rule, and the case is the only place they are visible together.',
    'aside': 'Pega is unusual among low-code platforms in that the rules are inspectable and inheritable. That is its strength on a large programme and its main source of confusion: a rule you are reading may not be the rule that runs.',
  },
  'why': {
    'problem': 'Large organisations have processes that change monthly, are audited, and involve five departments with different permissions. Writing that as custom code works until the second change, after which every alteration needs a developer, a release and a regression cycle. A platform where a business analyst can change a decision table, where a case history is auditable by default, and where the same engine handles work queues and service levels, is worth a lot in that environment. That is the case for Pega, and it is a real one in banking, insurance, telecom and government.',
    'before': 'Pega started in 1983 as a rules engine and grew into a business process management suite, then into a case management platform, and now into what the vendor calls an AI-powered decisioning and workflow platform. The concepts have been stable for two decades: classes, rules, rulesets, case types, flows. What changed recently is the user interface layer, where the Constellation architecture moved case screens from hand-built sections and harnesses to a model-driven, API-backed front end. That change is the single biggest source of confusion for people learning the platform from older material.',
    'aside': 'The platform rewards a specific skill: knowing where a piece of behaviour lives. Most production incidents in a Pega estate are not logic errors; they are a rule that was expected to apply and did not, because rule resolution chose a different one.',
  },
  'concepts': [
    {
      'name': 'The Pega application stack: rules, classes, and operators',
      'body': 'A rule is identified by its purpose, its applies-to class and its name, for example a decision table named RouteByAmount that applies to the Dispute case class. Rules sit in rulesets, a ruleset has versions, and an application rule assembles an ordered stack of rulesets plus a built-on application it inherits from. A user is represented by an operator record, which belongs to an access group; the access group names the application, the portal and the access roles. That chain decides what a person sees and what they may do. When someone says "the system does not let me approve", the answer is almost always in the access group, not in the flow.',
      'code': r"""Application:  DisputeApp  (built on: PegaRULES, PegaCase)
Rulesets:     DisputeApp:01-02-03   (application rules)
              DisputeInt:01-01      (integration rules)
Access group: DisputeAgents
              Application: DisputeApp
              Portal: DisputePortal
              Roles: DisputeAgent (ARO on Dispute-Work), DisputeViewer
Operator:     A.Kulkarni -> Access group DisputeAgents""",
      'lang': 'text',
    },
    {
      'name': 'Case types, stages, steps, and the case lifecycle',
      'body': 'A case type is a class derived from Work- and a set of stages. Each stage holds processes, each process holds steps, and a step is usually an assignment that appears in someone’s worklist. Stages can be primary, alternate or optional, which is how a case can loop back for more information without restarting. A service level attached to a stage or a step gives it a goal and a deadline, and the platform raises the urgency and can run an escalation flow when the deadline passes. Case history records every transition, which is why the platform fits audited processes: the audit trail is a by-product of the model.',
      'code': r"""Case type: Dispute-Work-CardDispute
Stages:    Intake (primary) -> Investigation (primary) -> Resolution (primary)
           -> MoreInfo (alternate, returns to Investigation)

Intake
  Step: Confirm transaction      (assignment, agent worklist, SLA goal 4h, deadline 2d)
  Step: Attach evidence          (assignment, optional)
  Step: Route by amount          (decision table -> queue)

Investigation
  Step: Assess merchant response (assignment, investigator role)
  Step: Approve or decline       (assignment, privilege DisputeApprove)""",
      'lang': 'text',
    },
    {
      'name': 'Data modelling: properties, data pages, and integrations',
      'body': 'Properties live on classes: .Amount on the case, .CustomerName on a data class. Data pages are named starting with D_ and are the platform’s caching layer for anything that comes from elsewhere. A data page has a scope (thread, requestor, node or application), a structure (page, page list, list), a load type (lookup by key, report definition, or a savable page backed by a data transform), and a data source, which is usually a connector to a REST service or a database. Get the scope wrong and you cache a customer’s balance for every user on the node. Get the refresh strategy wrong and an agent works on stale data for an hour.',
      'code': r"""Data page: D_Customer
  Structure: page        Scope: thread       (never application for personal data)
  Load type: savable     Source: data transform LoadCustomer (calls REST)
  Refresh:  on demand, with a 15 minute staleness check

Data page: D_TransactionsByCard
  Structure: page list   Scope: request
  Load type: report definition on PCORP-Work-Transaction
  Parameters: CardNumber

// reading it from a data transform
.CustomerName = D_Customer.pyLabel""",
      'lang': 'text',
    },
    {
      'name': 'Flows, flow actions, and assignments',
      'body': 'A flow is a diagram of shapes and connectors: assignment, decision, utility, subprocess, and end. A flow action is the rule that pairs a flow with a screen and a set of allowed actions (submit, approve, reject). The assignment shape creates a work item in someone’s worklist; the flow action decides what that person can do with it. Keep flows for orchestration and put decisions in decision rules, because a decision buried in a flow connector is invisible to the business and hard to test. In Constellation applications the same flow rules run, but the UI is generated from views rather than built by hand.',
      'code': r"""Flow: ProcessDispute (on Dispute-Work-CardDispute)
  Start -> [assignment: Confirm transaction]
        -> [decision: Amount > 5000?]
             yes -> [subprocess: SeniorReview]
             no  -> [assignment: Assess merchant response]
        -> [utility: SetStatusResolved]
        -> End

Flow action: ConfirmTransaction
  Flow: ProcessDispute   Assignment: Confirm transaction
  Actions: Submit, SaveForLater
  View: ConfirmTransactionView""",
      'lang': 'text',
    },
    {
      'name': 'Decisioning: when rules, decision tables, and strategies',
      'body': 'Three rule types cover most business logic. A when rule is a boolean expression used in flows, validations and visibility. A decision table maps a set of conditions to a result row and is the most readable form for routing, pricing and eligibility. A decision tree is better when the conditions are hierarchical and you want the logic visible as branches. Decision data rules hold the values the business changes without a release. Above these sits the decisioning engine, with strategies, proposition filters and predictive models, which is a different scale of tool for next-best-action and personalised offers. Do not reach for decisioning when a decision table answers the question.',
      'code': r"""Decision table: RouteByAmount (on Dispute-Work-CardDispute)
  Conditions:  .Amount          .ReasonCode
  Rows:
    1  <= 5000      any              -> Queue: Standard,  SLA 2d
    2  > 5000       any              -> Queue: Senior,    SLA 4h
    3  any          FRAUD            -> Queue: FraudTeam, SLA 1h
  Otherwise: -> Queue: ManualTriage

When rule: IsHighValue
  .Amount > 5000 && .Currency == "INR\"""",
      'lang': 'text',
    },
    {
      'name': 'UI: sections, harnesses, and Constellation',
      'body': 'Older Pega applications build screens from sections (reusable blocks of fields and layout) inside harnesses (the frame around a case, with header, tabs and action area). The Constellation architecture replaces that with model-driven views: a case type has views defined in App Studio, the browser renders them from the platform’s design system, and the front end talks to the case through the DX API. In Constellation you do not edit HTML; you shape data views, fields, forms and landing pages, and you extend the front end with the Constellation SDK when you need a custom experience. Most organisations run a mix during migration, which is why knowing both is still useful.',
      'code': r"""// Constellation: the browser talks to the case through the DX API
GET /prweb/api/application/v2/cases/DIS-1042
{
  "data": { "caseInfo": { "ID": "DIS-1042", "status": "Open-Investigation" },
            "content": { "Amount": 8400, "ReasonCode": "FRAUD" } },
  "uiResources": { "resources": { "views": [ { "type": "Form", "children": [] } ] } }
}

// classic: a section referenced by a harness
pyDefault = "ConfirmTransaction"
Section: ConfirmTransactionSection (on Dispute-Work-CardDispute)
  Layout: dynamic   Fields: .Amount, .MerchantName, .TransactionDate""",
      'lang': 'text',
    },
    {
      'name': 'Security: access groups, roles, and privileges',
      'body': 'Security is layered and each layer answers a different question. The access group says which application and portal an operator gets. Access roles attached to the group grant access to classes through Access of Role to Object rules, which set permissions such as read, write, delete and, crucially, which privileges the role holds. Privileges are named capabilities, checked in flows, buttons and activities, and they are how you make "only a senior investigator can approve over 5,000" enforceable rather than cosmetic. Attribute-based access control adds conditions on property values. Hiding a button is not security; the privilege check on the assignment and on the service is.',
      'code': r"""Access group: DisputeAgents
  Application: DisputeApp     Portal: DisputePortal
  Roles: DisputeAgent (ARO: Dispute-Work read/write, privilege DisputeSubmit)
         DisputeSenior (ARO: Dispute-Work read/write, privileges DisputeSubmit, DisputeApprove)
         DisputeViewer (ARO: Dispute-Work read only)

// in the flow, on the approve assignment
  Privilege: DisputeApprove  (checked server side, not by hiding the button)""",
      'lang': 'text',
    },
    {
      'name': 'Deployment: rule resolution and application versions',
      'body': 'Rule resolution is the algorithm that picks which rule runs: it walks the class hierarchy from the most specific class to the base, then the application’s ruleset stack in order, applying circumstances (property, date, template) and availability, and taking the highest rule version among the candidates. That is powerful and it is why "the rule is there but the system is not using it" is the most common Pega debugging conversation. Deployment packages rules into a product file or a branch, promotes through environments with a pipeline, and each environment may hold different rule versions. Always test rule resolution, not just rule content: a circumstance that fires only for one customer segment is invisible in a demo.',
      'code': r"""Resolution order for RouteByAmount on a CardDispute case:
  1. Applies-to: Dispute-Work-CardDispute  (most specific class wins)
  2. Then Dispute-Work, then Work-, then @baseclass
  3. Within a class: application ruleset stack order (DisputeApp before PegaCase)
  4. Circumstance: a property-circumstanced rule beats the base rule for matching cases
  5. Availability: withdrawn/final rules are skipped or stop the search
  6. Highest rule version among the survivors""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A decision table that fires for the wrong cases',
      'problem': 'A dispute is routed to the Fraud team when the reason code is FRAUD, but every dispute above 5,000 is also going to Fraud. The senior queue is nearly empty and the fraud team is drowning.',
      'steps': [
        {
          'text': 'Read the table the way the engine reads it: first matching row wins, top to bottom, unless the table is configured to evaluate all rows.',
          'code': r"""1  > 5000    any      -> Senior
2  any       FRAUD    -> FraudTeam
// a 8,400 fraud dispute matches row 1 and never reaches row 2""",
          'lang': 'text',
        },
        {
          'text': 'Reorder so the most specific condition is first, and make the ordering explicit in the table description so the next editor does not undo it.',
          'code': r"""1  any       FRAUD    -> FraudTeam, SLA 1h
2  > 5000    any      -> Senior,    SLA 4h
3  <= 5000   any      -> Standard,  SLA 2d""",
          'lang': 'text',
        },
        {
          'text': 'Test the table directly rather than through a case. A decision table has its own test harness, and a unit-level test on the table is seconds instead of minutes.',
          'code': r"""// decision table test cases
Input .Amount=8400 .ReasonCode=FRAUD  -> expect FraudTeam
Input .Amount=8400 .ReasonCode=GOODS  -> expect Senior
Input .Amount=100  .ReasonCode=FRAUD  -> expect FraudTeam""",
          'lang': 'text',
        },
        {
          'text': 'Move the thresholds into decision data so the business can change them without a rule change, and pin the row order with a comment in the rule description.',
          'code': r"""Decision data: DisputeThresholds
  SeniorThreshold = 5000
  FraudQueue      = FraudTeam
// table rows reference the data, not literals""",
          'lang': 'text',
        },
      ],
      'final': 'A table whose order matches its intent, three table-level test cases, and thresholds the business owns.',
    },
    {
      'title': 'A data page that shows one customer another customer’s balance',
      'problem': 'A contact-centre agent reports seeing a balance that belongs to a different customer. It happens under load, in the afternoon, and never in testing.',
      'steps': [
        {
          'text': 'Check the data page scope first. Application or node scope on personal data means one user’s result is served to everyone on that node.',
          'code': r"""Data page: D_Customer
  Scope: node        <-- the bug: cached for every requestor on the node
  Parameters: CustomerId""",
          'lang': 'text',
        },
        {
          'text': 'Change the scope to thread and confirm the parameter is part of the page definition, so the cache key includes the customer.',
          'code': r"""Data page: D_Customer
  Scope: thread
  Parameters: CustomerId (required)
  Load type: savable, refresh if older than 15 minutes""",
          'lang': 'text',
        },
        {
          'text': 'Find out why it only appeared in the afternoon: the stale cache was only populated once a second requestor hit the same node after a restart. Reproduce it with two sessions, not one.',
          'code': r"""Session A (agent 1): opens case for customer 8812 -> D_Customer loaded
Session B (agent 2): opens case for customer 4401 -> served 8812 from node cache""",
          'lang': 'text',
        },
        {
          'text': 'Add the guard that would have caught it: a test that opens two cases in two sessions and asserts the customer names differ, run on every deployment.',
          'code': r"""// integration test against a deployed environment
sessionA.openCase('DIS-1042'); sessionB.openCase('DIS-1043');
assert sessionA.read('.CustomerName') != sessionB.read('.CustomerName');""",
          'lang': 'text',
        },
      ],
      'final': 'Thread-scoped personal data, a reproduced failure, and a two-session test that catches the next cache mistake.',
    },
    {
      'title': 'A rule that exists, is correct, and does not run',
      'problem': 'A new validation rule on the approve step is not firing in UAT, although it works in the development environment. The rule is present, saved and correct.',
      'steps': [
        {
          'text': 'Use the rule resolution trace rather than reading the rule. The trace names the rule that actually ran and the reason the others were skipped.',
          'code': r"""Trace: Rule Resolution for ValidateApprovalLimit
  Candidate Dispute-Work-CardDispute: ValidateApprovalLimit (v01.02.01) -> SELECTED
  Skipped  Dispute-Work: ValidateApprovalLimit (v01.01.01)  -> class less specific""",
          'lang': 'text',
        },
        {
          'text': 'Compare the ruleset stacks between environments. A rule saved in a higher version of the application ruleset in dev does not exist in UAT until the product file carries it.',
          'code': r"""Dev:  DisputeApp:01-02-03 contains the rule
UAT:  DisputeApp:01-02-01 (the rule was never included in the deployed product)""",
          'lang': 'text',
        },
        {
          'text': 'Check circumstance and availability before assuming a deployment problem: a date-circumstanced rule applies only inside its date range, and a withdrawn rule is skipped silently.',
          'code': r"""Circumstance: .Region = "APAC"   -> only applies to APAC cases
Availability: Withdrawn         -> skipped, no error, no warning""",
          'lang': 'text',
        },
        {
          'text': 'Make the class of bug visible in the pipeline: a post-deploy check that asserts the expected rule version is present in each environment, run as part of the release.',
          'code': r"""# release gate
curl -s "$PEGA/api/v1/rules/ValidateApprovalLimit?class=Dispute-Work-CardDispute" \
  | jq '.pxRuleVersion'   # fail the deploy if it is not the version you shipped""",
          'lang': 'bash',
        },
      ],
      'final': 'A trace that names the winning rule, a deployment that carries it, and a release gate that fails when a rule is missing.',
    },
    {
      'title': 'An SLA that escalates to nobody',
      'problem': 'Disputes past their deadline sit in the queue with no escalation. The SLA is configured with a goal and a deadline, and the passed-deadline action does nothing useful.',
      'steps': [
        {
          'text': 'Check where the SLA is attached. A service level on a step only applies while the case is at that step, so a case that moved on carries no timer.',
          'code': r"""Step: Confirm transaction
  Service level: 4h goal / 2d deadline / escalation flow: EscalateDispute""",
          'lang': 'text',
        },
        {
          'text': 'Decide what the escalation must actually do: reassign to a senior queue, raise urgency, and notify. An escalation that only logs is an escalation nobody sees.',
          'code': r"""EscalateDispute (flow)
  1. Set .pyUrgency = max(.pyUrgency, 60)
  2. Route to Queue: Senior, with the original owner recorded in .EscalatedFrom
  3. Send correspondence: EscalationNotice to the queue supervisor""",
          'lang': 'text',
        },
        {
          'text': 'Attach the service level to the stage as well if the promise is about the whole stage, and confirm the case does not reset the timer when it re-enters from an alternate stage.',
          'code': r"""Stage: Investigation
  Service level: 2d goal / 5d deadline  (stage-level, survives step changes)
  Alternate stage: MoreInfo -> returns to Investigation WITHOUT resetting the timer""",
          'lang': 'text',
        },
        {
          'text': 'Test it with a shifted clock in a test environment rather than waiting two days: move the case’s deadline into the past and let the agent run.',
          'code': r"""// in a test environment only
.Deadline = @addDays(CurrentDateTime(), -1)
// then run the SLA agent and assert the queue changed""",
          'lang': 'text',
        },
      ],
      'final': 'An escalation that moves the case, a stage-level promise that survives loops, and a test that proves it in seconds.',
    },
  ],
  'mistakes': [
    {
      'title': 'Personal data on an application-scoped data page',
      'wrong': r"""Data page: D_Customer
  Scope: application
  Parameters: (none)     // first customer loaded wins, for everyone""",
      'right': r"""Data page: D_Customer
  Scope: thread
  Parameters: CustomerId""",
      'why': 'Application and node scope cache one copy for many users. For reference data that is efficient; for customer data it is a data protection incident waiting for a busy afternoon. Scope is a security decision, not a performance tweak.',
    },
    {
      'title': 'Business logic hidden in a flow connector',
      'wrong': r"""Flow connector condition:
  .Amount > 5000 && .ReasonCode != "FRAUD" && .Region == "APAC\"""",
      'right': r"""Decision table: RouteByAmount
  rows with named conditions, tested directly, described in business words""",
      'why': 'A condition on a connector is invisible in the case documentation, cannot be unit tested, and grows into a compound expression nobody can explain. Decision rules are inspectable, testable and changeable by the business.',
    },
    {
      'title': 'Checking a privilege by hiding a button',
      'wrong': r"""// the Approve button is hidden with a visibility condition
Visible when: .pyAccessRole == "DisputeSenior\"""",
      'right': r"""// visibility for usability, privilege for enforcement
Approve assignment: Privilege DisputeApprove
Service that approves: privilege checked server side""",
      'why': 'Anyone can call the service or submit the flow action directly. Visibility is a courtesy; the privilege check is the control. Auditors ask for the latter, and so should you.',
    },
    {
      'title': 'Editing a rule in production without a packaged deployment',
      'wrong': r"""Dev Studio -> open rule -> save in production ruleset""",
      'right': r"""branch -> product file -> pipeline -> environment check -> rule version confirmed""",
      'why': 'A rule edited in production exists in one environment only, is not in source control, and disappears at the next deployment from the pipeline. The next person to debug it will not find it anywhere.',
    },
    {
      'title': 'Assuming the rule you opened is the rule that runs',
      'wrong': r"""// reading Dispute-Work: RouteByAmount and concluding the logic is wrong""",
      'right': r"""// trace rule resolution for this case, then read the rule the trace names""",
      'why': 'Rule resolution picks by class, ruleset stack, circumstance, availability and version. In a mature application the visible rule is often a base rule that a circumstanced or more specific rule overrides for the case in front of you.',
    },
  ],
  'interview': [
    {
      'q': 'Explain how Pega decides which rule to execute.',
      'a': 'It walks the class hierarchy from the most specific applies-to class upward, then follows the application’s ruleset stack order, filters by availability, applies circumstances so a property- or date-circumstanced rule beats the base rule, and finally takes the highest rule version among the candidates. The rule resolution trace shows the winner and why the others were skipped, which is the first thing to open when behaviour does not match the rule you are reading.',
    },
    {
      'q': 'What is the difference between a flow and a case type?',
      'a': 'A case type is the model of the work: its stages, the processes inside them, the data it carries and the service levels that apply. A flow is a specific piece of orchestration with shapes and connectors, usually attached to a process in a stage. A case type can call several flows over its life, and one flow can be reused by more than one case type.',
    },
    {
      'q': 'How do you decide the scope of a data page?',
      'a': 'By who may share the value. Reference data that is the same for everyone can be application or node scope. Anything that depends on the user or the case must be thread or request scope. Then consider refresh: how stale can it be, and what invalidates it. Getting scope wrong is a correctness and privacy bug, so I treat it as a design decision to be recorded, not a default.',
    },
    {
      'q': 'A user cannot see a button in their portal. Walk me through the diagnosis.',
      'a': 'First the access group: which application, portal and roles. Then the Access of Role to Object for the class, to see whether the role has the privilege the button requires. Then the visibility condition on the control or the view. Then whether the case is in a stage where that action is allowed. If it works for one user and not another, compare their access groups before touching any rule.',
    },
    {
      'q': 'What changes when an application moves to Constellation?',
      'a': 'The UI layer changes from hand-built sections and harnesses to model-driven views rendered by the Constellation design system, with the browser talking to the case through the DX API. You shape views, fields and forms in App Studio rather than laying out sections, and custom front ends use the Constellation SDK. Case types, flows, decision rules and data pages keep working, which is why a migration is mostly about the UI layer and the guardrails around it.',
    },
    {
      'q': 'How do you promote changes between environments safely?',
      'a': 'Rules are packaged: a branch merged into the application, or a product file built from a ruleset version, promoted through dev, test, UAT and production by a pipeline. Each environment carries its own rule versions and data, so the deployment must be verified, not assumed: a post-deploy check that the expected rule versions exist, plus the test cases for the decision rules that changed.',
    },
    {
      'q': 'Where would you put a routing rule that the business changes monthly?',
      'a': 'A decision table over decision data, so the logic is visible and the thresholds are data. The table is versioned with the application, the values live in a decision data rule the business can maintain, and the table has its own test cases so a change can be proven without running a case.',
    },
    {
      'q': 'How do you test a Pega application at more than one level?',
      'a': 'Rule level first: decision tables, when rules and data transforms have their own test cases, and those run in seconds. Then case level: run a case through a stage and assert the resulting status, assignments and correspondence. Then integration level against a stubbed or sandboxed service. Then a small number of end-to-end portal tests. The expensive layer is the portal, so it carries the fewest scenarios.',
    },
    {
      'q': 'What is a guardrail warning and how do you handle it?',
      'a': 'Guardrails flag rule configurations that the platform considers risky for upgrades or performance, with a severity and a compliance score. I read the warning as a design question rather than an error: sometimes the pattern is deliberate and gets documented, sometimes it is a shortcut that will cost an upgrade. The score is a useful trend line across a release, not a target to game.',
    },
    {
      'q': 'How would you split a large Pega application so that teams can work in parallel?',
      'a': 'By case type and by ruleset: each team owns a case type or a component application with its own rulesets, built on a shared application that holds the common data model, access roles and integration layers. Branches keep in-flight work separate, and the shared layer changes rarely and under review, so teams merge into their own application without colliding.',
    },
  ],
  'practice': [
    {
      'task': 'Model a leave-request case in App Studio: three stages, one alternate stage for missing information, a two-step approval with a privilege for the approver, and a service level that escalates after two days.',
      'good': 'The case runs end to end in a test environment, the alternate stage returns to the right place without resetting the timer, and the approver privilege is enforced rather than hidden.',
    },
    {
      'task': 'Build a data page that loads a customer from a REST service, choose its scope and refresh, then prove with two sessions that two customers never see each other’s data.',
      'good': 'The scope is justified in writing, the page has a staleness rule, and the two-session test is part of the deployment check rather than a manual step.',
    },
    {
      'task': 'Take a decision that currently lives in a flow connector and move it into a decision table with decision data and three test cases.',
      'good': 'The table reads in business language, the thresholds are data, the connector now has one condition, and the three test cases cover the boundary values.',
    },
  ],
  'next': [
    ['Pega Documentation: case management', 'https://docs.pega.com/bundle/platform/page/platform/case-management/case-management-overview.html'],
    ['Pega Documentation: rule resolution', 'https://docs.pega.com/bundle/platform/page/platform/rule-resolution/rule-resolution-overview.html'],
    ['Pega Community', 'https://community.pega.com/'],
    ['Pega Academy: System Architect', 'https://academy.pega.com/'],
  ],
}

COMPANY = [
  {
    'title': 'A bank dispute application on Pega, run by three teams',
    'context': 'A retail bank runs card disputes on Pega Platform: roughly 40,000 cases a month across three contact-centre sites. One team owns the case type, one owns integrations to the card processor and the general ledger, one owns the reporting and correspondence. Access groups separate agents, senior investigators and fraud analysts. Regulatory reporting requires a complete case history for seven years, which is one reason the platform was chosen.',
    'flow': [
      {
        'step': 'A dispute arrives from the mobile app or from a call. The service that creates the case validates the transaction reference against the processor before the case exists, so no case is opened for a transaction that cannot be found.',
        'code': r"""POST /prweb/api/application/v2/cases
{ "caseTypeID": "Dispute-Work-CardDispute",
  "content": { "TransactionRef": "TXN-88123", "Amount": 8400, "ReasonCode": "FRAUD" },
  "processID": "pyStartCase" }""",
        'lang': 'json',
      },
      {
        'step': 'The Intake stage asks an agent to confirm merchant details. The view is a Constellation form over a data page that loads the merchant from a reference service, thread-scoped so nothing is shared between cases.',
        'code': r"""Data page: D_Merchant  scope thread  parameters MerchantId
  source: REST connector GetMerchant, 15 minute staleness""",
        'lang': 'text',
      },
      {
        'step': 'Routing is a decision table over amount and reason code, with thresholds held in decision data so risk can move them without a deployment.',
        'code': r"""1  any      FRAUD  -> FraudTeam     SLA 1h
2  > 5000   any    -> SeniorQueue    SLA 4h
3  <= 5000  any    -> StandardQueue  SLA 2d""",
        'lang': 'text',
      },
      {
        'step': 'Investigation raises a request to the processor through an integration that is idempotent by transaction reference, because a retry after a timeout must not open a second chargeback.',
        'code': r"""POST /chargebacks  { "transactionRef": "TXN-88123", "reason": "FRAUD" }
// header: Idempotency-Key = TransactionRef
// on timeout: retry with the same key, never a new one""",
        'lang': 'text',
      },
      {
        'step': 'Every transition writes case history, and a nightly export sends the closed cases to the regulatory archive. A missing history entry is a reportable incident, so the export asserts completeness before it acknowledges.',
        'code': r"""History: Create -> Intake.Confirm -> Route -> Investigate -> Resolve
Export: cases closed yesterday, with full history, checksum per case
Assert: exported count == closed count, else the job fails loudly""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'An agent saw a merchant address that belonged to another case',
        'why': 'The merchant data page was application-scoped with the merchant id as a parameter, so the first load served every case on the node.',
        'fix': 'Thread scope, a required parameter, and a two-session test in the deployment check.',
      },
      {
        'what': 'A duplicate chargeback was raised for one transaction',
        'why': 'The processor timed out, the integration retried, and the retry created a new request instead of reusing the original idempotency key.',
        'fix': 'Key the request on the transaction reference and make the integration reject a second submission for the same reference.',
      },
      {
        'what': 'Fraud queue breached its one-hour promise for a week',
        'why': 'The decision table rows were reordered during a change to add a new reason code, and the high-value row moved above the fraud row.',
        'fix': 'Table-level test cases for each queue, run on every deployment, plus the row order written into the rule description.',
      },
    ],
    'question': 'When risk wants a threshold lowered immediately and the release train runs weekly, who owns the decision data and how is the change audited?',
  },
  {
    'title': 'An insurer rebuilding claims intake on Constellation',
    'context': 'A general insurer moves claims intake from a twenty-year-old classic Pega application to Constellation. Claims arrive from a broker portal, a mobile app and a call centre. The old application has 900 sections, 40 harnesses and a queue of upgrade work nobody wants to fund. The rebuild keeps the case types and decision rules and replaces the UI layer.',
    'flow': [
      {
        'step': 'Inventory before rebuilding. Every section and harness is mapped to a view, a landing page, or nothing, because about a third of the classic UI exists for a process the business stopped running years ago.',
        'code': r"""900 sections -> 210 kept as views
  40 harnesses -> 12 landing pages + 6 case views
  ~300 sections -> dead, no cases in 18 months""",
        'lang': 'text',
      },
      {
        'step': 'Case types are re-shaped in App Studio with explicit stages, and the approval step gets a privilege check rather than a hidden button, because the audit finding on the old system was exactly that.',
        'code': r"""Stage: Assessment
  Step: Assess damage        (assignment, role Assessor)
  Step: Approve settlement   (assignment, privilege ClaimApprove, limit from decision data)""",
        'lang': 'text',
      },
      {
        'step': 'Decision rules move across unchanged where possible, with the test cases imported from the old suite so the new application proves the same behaviour on day one.',
        'code': r"""Decision table: RouteClaim  (same rows, same thresholds)
Test cases: 42 imported, 3 deliberately changed (documented)""",
        'lang': 'text',
      },
      {
        'step': 'The custom front end for brokers keeps its own screen and calls the DX API for case data, so the broker experience does not have to look like the agent experience.',
        'code': r"""GET /prweb/api/application/v2/cases/CLM-2231
// broker front end renders its own layout from the response content""",
        'lang': 'text',
      },
      {
        'step': 'A guardrail score is tracked per sprint and a warning budget is agreed with the platform team, so the rebuild does not recreate the technical debt it was meant to remove.',
        'code': r"""Sprint 4: score 78, 12 warnings (all deliberate, documented)
Gate: no new warning above severity 2 without a written reason""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'The new intake screen was slower than the old one',
        'why': 'Each view field triggered its own data page refresh, so a form with fourteen fields made fourteen service calls.',
        'fix': 'Load one page per view, refresh on the page not the field, and measure the number of service calls per screen as a test.',
      },
      {
        'what': 'A settlement above the assessor’s limit was approved',
        'why': 'The limit was enforced by hiding the approve button for junior assessors, and the broker front end called the service directly.',
        'fix': 'Privilege plus a server-side limit check in the flow, with the limit read from decision data.',
      },
      {
        'what': 'Two sprints lost to a ruleset version mismatch',
        'why': 'The broker front end was pointed at an environment whose application version did not include the new case type, so every call returned a not-found error that looked like a network problem.',
        'fix': 'A deployment check that asserts the application version and case type exist, called before the front end is switched over.',
      },
    ],
    'question': 'Who signs off that a rebuilt screen is equivalent to the old one: the business owner of the process, or the platform team that can see the guardrails?',
  },
]

PROJECTS = [
  {
    'title': 'A leave-request application in App Studio',
    'brief': 'Build a case type for leave requests with an approval step, a policy-driven limit, a service level and an alternate stage for missing information. Prove each rule with the platform’s own test features.',
    'time': 'One weekend',
    'stack': 'Pega Platform trial instance, App Studio, decision table, data page',
    'steps': [
      {
        'text': 'Create the case type with three primary stages and one alternate stage, and give the approval step a privilege so only approvers can submit it.',
        'code': r"""Case: Leave-Work-Request
  Stages: Request -> Approval -> Completed
  Alternate: MoreInfo -> returns to Approval
  Approval step: privilege LeaveApprove""",
        'lang': 'text',
      },
      {
        'text': 'Put the policy in a decision table over decision data: days allowed by leave type and grade, so HR can change the numbers without a rule change.',
        'code': r"""1  Annual   <= 20  any     -> AutoApprove
2  Annual   > 20   any     -> ManagerApprove
3  Sick     any    any     -> AutoApprove
Otherwise                 -> ManagerApprove""",
        'lang': 'text',
      },
      {
        'text': 'Add a service level to the Approval stage with a two-day goal, and an escalation that reassigns to the manager’s manager rather than just logging.',
        'code': r"""SLA on stage Approval: goal 2d, deadline 3d
Escalation flow: reassign to .Manager.Manager, urgency 60, notify""",
        'lang': 'text',
      },
      {
        'text': 'Test the table at rule level and the case at case level, then prove the escalation by moving the deadline into the past in a test environment.',
        'code': r"""Table cases: 3 (auto, manager, sick)
Case test: submit -> approve -> completed, with history asserted
Escalation test: .Deadline = @addDays(CurrentDateTime(), -1)""",
        'lang': 'text',
      },
    ],
    'done': [
      'The case runs end to end with the approval privilege enforced server side',
      'Policy values live in decision data, not in the table',
      'The escalation reassigns the case and is proven by a test with a shifted deadline',
      'The alternate stage returns without resetting the stage timer',
    ],
    'learn': 'Case modelling, decision tables over data, privileges as enforcement, and testing at rule level instead of only through a case.',
  },
  {
    'title': 'A customer-onboarding case with one REST integration',
    'brief': 'Integrate a case with a REST service through a data page and a connector, choose scope and refresh deliberately, and prove isolation between two sessions.',
    'time': 'A weekend',
    'stack': 'Pega Platform, a mock REST service, two browser sessions',
    'steps': [
      {
        'text': 'Define the data page with the parameters first, and write down the scope decision and its reason in the rule description.',
        'code': r"""D_CustomerProfile  structure page  scope thread  parameters CustomerId
  reason: personal data, never shared between cases""",
        'lang': 'text',
      },
      {
        'text': 'Build the connector with a simulation so the case can be developed without the service, then switch the simulation off in the test environment only.',
        'code': r"""Connector: GetCustomerProfile  GET /customers/{CustomerId}
  simulation: 200 with fixture 8812
  timeout: 5s, retries: 1, idempotent GET""",
        'lang': 'text',
      },
      {
        'text': 'Map the response through a data transform, and validate the required fields so a missing name fails at the boundary rather than three screens later.',
        'code': r"""Data transform: MapCustomerProfile
  .Name    = pxResponse.name
  .Segment = pxResponse.segment
  assert .Name != ""  // else raise a validation error on the data page""",
        'lang': 'text',
      },
      {
        'text': 'Prove isolation and staleness: two sessions must see two customers, and a page older than the refresh window must reload.',
        'code': r"""session A: case 8812 -> "Asha R"
session B: case 4401 -> "Vikram S"      (not Asha)
after 16 minutes: reload, new value observed""",
        'lang': 'text',
      },
    ],
    'done': [
      'The connector has a simulation for development and a real endpoint for test',
      'The data page is thread-scoped with a required parameter and a refresh rule',
      'A missing field fails at the boundary with a clear error',
      'Two sessions prove no data leaks, and staleness is demonstrated',
    ],
    'learn': 'Data page design, connectors and simulation, data transforms as a mapping boundary, and the two-session test every Pega team should have.',
  },
  {
    'title': 'A rule-resolution lab',
    'brief': 'Build a tiny application with the same rule name at three class levels, a circumstanced version and two rule versions, then predict and trace which one runs for each case.',
    'time': 'A few hours',
    'stack': 'Pega Platform, rule resolution trace, three test cases',
    'steps': [
      {
        'text': 'Create one decision table at Work-, one at the case class, and one circumstanced on a property, with visibly different results so the winner is obvious.',
        'code': r"""Work-:                 Route -> "base"
Dispute-Work-CardDispute: Route -> "case-class"
Circumstanced (.Region=APAC): Route -> "apac\"""",
        'lang': 'text',
      },
      {
        'text': 'Write the prediction before running: for a non-APAC card dispute, the case-class rule wins because class specificity comes before circumstance for a non-matching case.',
        'code': r"""prediction: case-class
then run with .Region = "APAC": prediction changes to apac""",
        'lang': 'text',
      },
      {
        'text': 'Run each case with the trace on, and record which candidate was selected and why the others were skipped. This is the habit that prevents most Pega debugging time.',
        'code': r"""Trace output:
  CardDispute: Route (v01.02.01) SELECTED
  Work-: Route (v01.01.01) skipped: class less specific
  APAC circumstance: not applicable for .Region=EMEA""",
        'lang': 'text',
      },
      {
        'text': 'Add a second version of the case-class rule, withdraw the old one, and observe what changes: the highest version wins, and a withdrawn rule is skipped without an error.',
        'code': r"""v01.02.01 available  -> selected
v01.01.01 withdrawn  -> skipped silently""",
        'lang': 'text',
      },
    ],
    'done': [
      'Predictions were written down before each run and checked against the trace',
      'The lab shows class specificity, circumstance, version and availability in one place',
      'A withdrawn rule is proven to fail silently rather than loudly',
      'The candidate can explain the resolution order without notes',
    ],
    'learn': 'Rule resolution as a mechanism rather than folklore, and the trace as the first tool to reach for.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'fundamentals', 'practical', 'debugging', 'system design',
  'system design', 'practical', 'practical', 'debugging', 'system design',
]

DIAGRAMS = {
  'concept': {
    'The Pega application stack: rules, classes, and operators': {
      'svg': chain([
        {'t': 'Operator', 's': 'the person signing in', 'f': 'no access group means no application at all'},
        {'t': 'Access group', 's': 'application, portal, roles', 'f': 'the right role on the wrong portal looks like a permissions bug'},
        {'t': 'Application', 's': 'ordered ruleset stack + built-on', 'f': 'a ruleset missing from the stack hides whole features'},
        {'t': 'Ruleset version', 's': 'holds the rules at a version', 'f': 'the rule you edited lives in a version nobody deployed'},
        {'t': 'Rule', 's': 'purpose + applies-to class + name', 'f': 'two rules with the same name on different classes'},
        {'t': 'Case at run time', 's': 'the only place the stack is visible together', 'f': 'behaviour that no single rule explains'},
      ]),
      'caption': 'How a person becomes a running case, and where each link in the chain can hide the truth.',
      'steps': steps(
        ('Operator', 'Identifies the person and their access group.',
         'A session bound to one application and portal.',
         'An operator with no access group cannot start the application, and the error reads like an outage.'),
        ('Access group', 'Binds the application, the portal and the roles.',
         'The application a session runs and the roles that apply.',
         'A correct role on a portal that does not expose the case type produces a permissions complaint that is really a portal choice.'),
        ('Application', 'Assembles the rulesets in the order rules resolve.',
         'An ordered stack with a built-on application underneath.',
         'A ruleset missing from the stack makes an entire feature invisible while its rules still exist in the system.'),
        ('Ruleset version', 'Holds rules at a specific version per environment.',
         'The exact set of rule versions available at run time.',
         'A rule saved into a new version that was never deployed exists in one environment only, which is the classic UAT surprise.'),
        ('Rule', 'Defines one piece of behaviour for one class.',
         'A resolved rule chosen for this case and this context.',
         'Two rules with the same name on different classes look identical in a search result and behave differently.'),
        ('Case at run time', 'Composes all of it into a visible behaviour.',
         'Status, assignments, and history for one case.',
         'When behaviour matches no single rule you can find, it is resolution: circumstance, inheritance or a withdrawn rule.'),
      ),
    },
    'Data modelling: properties, data pages, and integrations': {
      'svg': chain([
        {'t': 'Case', 's': 'needs customer and transaction data', 'f': 'a page property copied instead of referenced'},
        {'t': 'Data page D_', 's': 'named, parameterised, scoped', 'f': 'application scope on personal data'},
        {'t': 'Load type', 's': 'lookup, report, or savable', 'f': 'a savable page with no refresh rule'},
        {'t': 'Source', 's': 'REST connector or report definition', 'f': 'no timeout means a hung screen'},
        {'t': 'Data transform', 's': 'maps the response onto properties', 'f': 'missing fields pass silently as blank'},
        {'t': 'View', 's': 'renders the mapped properties', 'f': 'one refresh per field floods the service'},
      ]),
      'caption': 'The path from a case screen to a service, and the six decisions that make it fast or wrong.',
      'steps': steps(
        ('Case', 'Holds the data the work needs.',
         'Properties the view can read.',
         'Copying a whole page onto the case instead of referencing it makes every case stale the moment the source changes.'),
        ('Data page D_', 'Caches and loads data under a name and parameters.',
         'A page or page list, keyed by its parameters.',
         'Application scope on customer data serves one person’s record to everyone on the node.'),
        ('Load type', 'Chooses how the page is produced.',
         'A lookup by key, a report definition, or a savable page.',
         'A savable page with no refresh rule returns data from hours ago with no visible sign.'),
        ('Source', 'Reaches the outside system.',
         'A response, or a typed error.',
         'A connector with no timeout turns one slow service into a room full of frozen screens.'),
        ('Data transform', 'Maps the response to properties and validates.',
         'Populated properties, or a clear validation error.',
         'Unmapped required fields render blank, and the failure appears three screens later as a validation problem.'),
        ('View', 'Shows the data to a person.',
         'A form with fields bound to properties.',
         'A refresh bound to each field makes fourteen calls per screen and turns a form into a load test.'),
      ),
    },
    'Deployment: rule resolution and application versions': {
      'svg': chain([
        {'t': 'Rule saved', 's': 'in a ruleset version, in one environment', 'f': 'saved into a version not in the stack'},
        {'t': 'Branch', 's': 'isolates in-flight work', 'f': 'two branches editing the same rule'},
        {'t': 'Product or merge', 's': 'packages the change', 'f': 'a dependency left out of the package'},
        {'t': 'Pipeline', 's': 'dev to test to UAT to production', 'f': 'a skipped environment hides a data difference'},
        {'t': 'Resolution at run time', 's': 'class, stack, circumstance, version', 'f': 'a withdrawn rule skipped silently'},
        {'t': 'Verification', 's': 'rule versions asserted after deploy', 'f': 'no check means you learn from a user'},
      ]),
      'caption': 'A rule’s journey to production, and the point where each step can lose it.',
      'steps': steps(
        ('Rule saved', 'Creates a new rule version in a ruleset version.',
         'A versioned rule available in that environment.',
         'Saving into a ruleset version the application does not list means the rule exists and never runs.'),
        ('Branch', 'Keeps in-flight work separate from the deployed application.',
         'An isolated set of changes ready to merge.',
         'Two branches editing the same rule produce a merge that keeps one change and silently drops the other.'),
        ('Product or merge', 'Carries the change and its dependencies.',
         'A package that can be imported elsewhere.',
         'A package missing a dependent data transform imports cleanly and fails at run time.'),
        ('Pipeline', 'Promotes through environments in order.',
         'The same rules in each environment, with their own data.',
         'Skipping an environment hides the difference between a rule that works and a rule that works with this data.'),
        ('Resolution at run time', 'Picks the winning rule for the case.',
         'One rule, chosen by class, stack, circumstance and version.',
         'A withdrawn or date-circumstanced rule is skipped without a warning, which looks exactly like a missing rule.'),
        ('Verification', 'Confirms the expected version is live.',
         'A deployment that fails when a rule is absent.',
         'Without this check, the first person to notice is a user in production, and the report is "the button does nothing".'),
      ),
    },
  },
}

VIDEOS = {
  'The Pega application stack: rules, classes, and operators': {
    'id': 'v9zb3pjef0A', 'title': 'What is Pega and its scope?',
    'channel': 'TechRide with PK', 'length': '10:35', 'views': '110,137',
    'why': 'The most-watched plain introduction to what the platform is and how rules, classes and applications relate.',
  },
  'Case types, stages, steps, and the case lifecycle': {
    'id': 'nyHCuzClxPs', 'title': 'Pega Case stages, Processes & steps',
    'channel': 'TechRide with PK', 'length': '17:46', 'views': '16,444',
    'why': 'Walks the case lifecycle in App Studio with stages, processes and steps, which is the model this page describes.',
  },
  'Data modelling: properties, data pages, and integrations': {
    'id': '-fcglMXejyE', 'title': '7. Data Pages in PEGA - Pega Basics Series',
    'channel': 'Nikita Kanoria', 'length': '19:52', 'views': '6,974',
    'why': 'Explains data page scope, load type and source with a worked example, the decisions that cause the worst bugs.',
  },
  'Flows, flow actions, and assignments': {
    'id': 'WefaDqkpoi0', 'title': 'Pega 8.7 Tutorial: Flows & Flow Actions',
    'channel': 'Danny Learns Pega', 'length': '9:46', 'views': '2,313',
    'why': 'Shows flow shapes and flow actions inside a real application build, so the vocabulary lands in context.',
  },
  'Decisioning: when rules, decision tables, and strategies': {
    'id': 'KNo1iV7LQdQ', 'title': 'PEGA Decision Rules: Decision Tables vs Decision Trees Explained',
    'channel': 'Harsha Trainings Pega', 'length': '6:13', 'views': '14,554',
    'why': 'Draws the line between decision tables and decision trees with interview-level clarity, including when each is wrong.',
  },
  'UI: sections, harnesses, and Constellation': {
    'id': 'nwCLArceqMc', 'title': 'Pega Constellation Architecture | Deep Dive',
    'channel': 'Harsha Trainings Pega', 'length': '46:22', 'views': '2,263',
    'why': 'A long but accurate tour of the Constellation architecture, DX API and what changed from sections and harnesses.',
  },
  'Security: access groups, roles, and privileges': {
    'id': '0sCgFcqTjO8', 'title': 'Pega Security - Access Group / Access Role / Access Role to Object / Privilege',
    'channel': 'Pega Techie Chapters', 'length': '29:36', 'views': '4,700',
    'why': 'Covers the exact chain this page describes, including ARO and privileges, which is where most permission bugs live.',
  },
  'Deployment: rule resolution and application versions': {
    'id': 'aQfO0z282Q4', 'title': 'Rule Resolution in PEGA',
    'channel': 'Learn With Krishna', 'length': '17:00', 'views': '3,244',
    'why': 'Walks the resolution order step by step, the mechanism behind most "the rule is there but it does not run" problems.',
  },
}

# keep the when-rule sample readable (the trailing quote must not be escaped)
for _c in PAGE['concepts']:
    _c['code'] = _c['code'].replace('"INR\\"', '"INR"')
BODIES = {
 0: "A Pega application is built from rules, and every rule has a name, a class it applies to, a ruleset and a version. Rules are not code files: they are rows in a database, edited in a designer, and assembled at runtime by rule resolution, which picks the most specific rule that matches the class and the circumstances. That is the whole architecture and it explains most of the behaviour people find strange. Changing behaviour is often adding a rule at a more specific class rather than editing an existing one, which is powerful and produces a system where the effective behaviour of a screen is the result of a chain of rules nobody can see in one place. The class hierarchy is the other half: a work class inherits from a parent, and an abstract class holds shared behaviour, so where a rule sits in the hierarchy decides who gets it. Rulesets are the unit of packaging and versioning, and an application is a stack of rulesets with versions pinned, which is how the same platform holds several applications that share a foundation. The mistake people make is editing a rule in a production ruleset to fix one screen, when the same rule is inherited by twenty case types and the change is invisible until a different team reports it.",
 1: "A case is the unit of work, and its life is a set of stages, each with steps, each with an assignment to a user or a service. The stages are the visible phases, intake, verification, fulfilment and so on, and they appear in the case life cycle that the business reviews, so they should be named in the language of the business rather than the system. The steps are the work inside a stage, and an assignment is the thing that creates a task in someone's worklist or calls an automation. Then the parts that decide whether a case design survives contact with operations. A stage can be optional, can be revisited, can have an alternate path for an exception, and can run a process at entry or exit, which is where a case type turns into a flow chart nobody can follow if it is overused. The case data lives in the case, so a stage transition is a change of state and an audit point, and the history is what the business asks for when a case is late. Service level agreements are attached at the case and at the step, which is how a deadline becomes a visible escalation rather than a report. The mistake people make is modelling every variation as its own case type, so the business ends up with forty case types that differ in one step and a support team that cannot tell which one to use.",
 2: "A Pega data model is a set of properties, and the properties live on classes rather than on tables, with a persistence mapping underneath that decides where the value is stored. That abstraction is convenient and it hides the cost: a property that is not exposed and not persisted looks free, and a data page that is loaded per case is a query per case. Data pages are the caching and access layer, configured with a scope that decides how long they live, requestor, thread, or node, and with a source that can be a connector, a report definition or a lookup. The scope is the decision that matters, because a requestor scoped page is per session and a thread scoped one is per interaction, and a page with the wrong scope either refetches constantly or serves stale data to the wrong person. Then the integration side, where a data page is also the shape you expose to the rest of the system, so the property names become an API contract whether you meant them to or not. The mistake people make is a data page with node scope holding customer data, which every requestor on that node then shares, and the first symptom is a customer seeing someone else's details.",
 3: "A flow is the executable part of a case, and in modern Pega most of the case is a stage with steps while flows handle the parts that need branching, looping and sub processes. A flow action is the screen and the processing for one assignment, and the flow decides what happens after it, which is why the flow action and the flow are edited together or the case ends in a shape nobody planned. Then the rules that keep a flow maintainable. Keep the flow to the decisions and put the work in activities, data transforms and decision rules, because a flow with thirty shapes is a diagram that only its author can read. Use sub processes for a piece that is reused, and a case wide flow for the parts that must run regardless of the stage path. Route assignments to a workbasket or a work group rather than to a named person, since a named person is a holiday away from a stalled case. Then the debugging reality: a case that will not move is usually a flow action with a validation error, an assignment routed to nobody, or a decision rule returning a shape that does not exist. The mistake people make is putting business logic in the flow shape rather than in a decision rule, which makes it untestable and invisible to the business analyst who owns the rule.",
 4: "Decisioning is where the business rules live, and Pega gives you several forms for different shapes of decision. A when rule is a single condition, and it is the right tool when the answer is yes or no and the expression is short. A decision table is a list of rows with conditions and results, evaluated in order, which is the right tool for a rate, a limit or an eligibility list, because the business can read and change it. A decision tree is a nested set of branches, which is the right tool when the decision is genuinely hierarchical and the table would be sparse. Then the parts that decide whether the business can own it: the rules should be in a ruleset the business can change without a deploy, the values should be data rather than literals in an expression, and every rule should have a test case that shows what it returns for the inputs that matter. The trap is a decision table with overlapping rows, where the first match wins and the business believes the later row applies, which is the most common source of a wrong price. The mistake people make is encoding a policy as a long when expression, which nobody can review, instead of a table with one row per policy clause.",
 5: "The UI in Pega is sections and harnesses, and the split is the thing to understand. A harness is the frame of a case screen, the header, the navigation and the layout, and a section is a piece of content that can be reused inside it. The same section can appear in a harness, in a flow action and in a portal, which is what makes reuse possible and what makes a change to a section ripple through every screen that uses it. Then the modern shift, since Constellation moves the rendering to a React based front end and the platform serves a page definition rather than generated HTML. That changes the skill set: the layout is no longer pixel controlled in the same way, custom components are built as DX components and registered with the platform, and a lot of the old tricks with sections and custom styles stop being available. The behaviour that still matters is the same: keep the section small, keep the validation in the rule rather than in the field, and use the standard harness for the standard case so the accessibility and the mobile behaviour come for free. The mistake people make is building a bespoke harness for every case type, so a platform upgrade becomes a rewrite of screens that never needed to be custom.",
 6: "Pega security is layered, and the layers are easy to confuse. Authentication decides who you are, through an access group that names an authentication service, which can be SAML, OIDC, LDAP or the platform's own. The access group also names the application, the ruleset stack and the portal, so it is the object that ties a user to a way of working rather than just a set of permissions. Authorisation is roles and privileges: a role grants access to a class or a set of rules, and a privilege is a named check that a flow or a button can test, which is how a specific action is gated without a whole role. Then the data level, which is where the leaks live, since attribute based access control can filter rows by property, and a report or a data page that bypasses it returns everything. The auditing is the last layer, and it is the one an auditor asks for: who changed which case, who opened which record, and what the access group was at the time. The mistake people make is granting a role at the application level because the screen needed it, which gives every user of that application the capability rather than the handful who needed it.",
 7: "Deployment in Pega is about rule resolution and application versions rather than about compiling and shipping files. A ruleset has versions, an application has a version that pins the rulesets, and a change moves through a pipeline as a product file that is imported into the next environment. The mechanics that matter: a rule that exists in a higher ruleset version wins, so the same rule name can exist in several versions and only one is effective; a data transform or a section that is overridden at a more specific class wins for that class; and a ruleset that is not in the application's stack is not used at all, however present it looks in the designer. That is why a change that works in development can do nothing in production, because the production application pins an earlier ruleset version. Then the operational side: a product file that is imported idempotently, a rollback that is a version change rather than a file restore, and a smoke test of the case types that matter after each import. The mistake people make is editing a rule directly in production to fix an incident, which creates a difference between the repository and the running system that the next deployment silently overwrites.",
}

for index, body in BODIES.items():
    PAGE["concepts"][index]["body"] = body

C = []

C.append({
 "name": "Performance and guardrails",
 "lang": "text",
 "body": "Pega performance problems are almost always one of four things, and the platform's guardrails exist to keep you away from all four. A data page with the wrong scope, which either refetches on every interaction or holds data for the whole node. A flow that loads a list by iterating and reading per row, which is the N+1 in a platform that will happily do it. A report definition over a class hierarchy that scans every subclass because the filter is on a property that lives on the parent. And a UI section that renders a repeating grid with a when rule per cell, so a hundred rows become thousands of rule evaluations. The guardrails are the platform's own warnings on these: a warning on a data page scope, a warning on a long running activity, a warning on a flow with too many shapes, and a performance report from the designer that lists the rules taking the most time. Then the measurement, because a Pega case is a chain of rule evaluations and the useful profile is per rule rather than per request, which is what the alert log and the performance tooling give you. The mistake people make is tuning the database when the case is slow because of a data page that reloads on every assignment, which is a configuration change rather than a query change.",
 "code": """# where the time actually goes, in a Pega application
# 1. the alert log, per requestor, for the slow interactions
grep -i "PEGA00" prpc.log | awk '{print $NF}' | sort | uniq -c | sort -rn | head

# 2. the guardrail warnings on the rules that are used most
#    Designer > Dev Studio > Tools > Guardrails, filtered to the application ruleset
#    look for: data page scope warnings, long running activities, flow complexity

# 3. a data page with the wrong scope, which is the most common cause
#    Thread  -> reloaded every interaction, correct for per interaction data
#    Requestor -> per session, correct for the logged in user
#    Node  -> shared by everyone on the node, correct only for reference data
SELECT pzPVStream FROM pr_data_admin WHERE pyRuleName = 'D_CustomerList';

# 4. the report definition that scans the hierarchy
#    filter on a property that lives on the parent class, so every subclass is read
#    fix: move the property down, or use a dedicated reporting class

# 5. the query behind it, from the database rather than from the platform
SELECT sql_id, executions, ROUND(elapsed_time/1e6, 1) AS seconds, sql_text
FROM v$sql
WHERE sql_text LIKE '%PR_DATA%'
ORDER BY elapsed_time DESC FETCH FIRST 10 ROWS ONLY;""",
})

C.append({
 "name": "Upgrade paths",
 "lang": "text",
 "body": "A Pega upgrade is a project with three separate risks: the platform version, the application's own customisations, and the data. The platform upgrade itself is a documented procedure, usually a new installation with the database migrated and the rules imported, rather than an in place patch, and the version you are going to has a supported path from the version you are on, which is the first thing to check because skipping major versions is often not supported. The customisation risk is the one that surprises teams: a rule that overrode a standard rule may now conflict with a new standard rule, and the guardrails that list overridden and deprecated rules are the work list. The data risk is the schema, since the platform's own tables change between versions and the application's custom tables do not, so a custom table that joined a platform table needs checking. Then the process that makes it survivable: a copy of production restored into a staging environment, the upgrade applied there, the case types smoke tested end to end, and the overridden rules reviewed one by one. Do it on a cadence rather than as a one off, because the cost grows with the gap. The mistake people make is postponing the upgrade for years and then discovering that the supported path requires two intermediate upgrades and that half the customisations are on rules the platform has since replaced.",
 "code": """# the checks that make an upgrade a project rather than a gamble
# 1. the supported path from the current version, from the platform's own guide
#    going 8.4 -> 8.8 usually means 8.4 -> 8.6 -> 8.8, not a direct jump

# 2. the rules that override a standard rule, which is the real work list
#    Designer > Configure > Application > Inventory, or the guardrail report:
SELECT pyRuleName, pyClassName, pxInsName
FROM pr4_rule_vw
WHERE pyRulesetName NOT LIKE 'Pega-%'
  AND pyRuleName IN (SELECT pyRuleName FROM pr4_rule_vw WHERE pyRulesetName LIKE 'Pega-%');

# 3. custom tables that reference platform tables, which change between versions
SELECT table_name, column_name, referenced_table_name
FROM all_constraints
WHERE constraint_type = 'R' AND referenced_table_name LIKE 'PR_%';

# 4. the data migration, rehearsed on a restored copy
#    pg_restore / RMAN restore into staging, then run the upgrade there first
#    and record the duration, because the production window depends on it

# 5. the smoke test that has to pass before the window closes
#    create a case, move it through every stage, run one report, one integration""",
})

C.append({
 "name": "Cloud and cost",
 "lang": "text",
 "body": "Pega is priced by named users and by capacity, and the shape of the bill follows the shape of the deployment rather than the amount of code. On Pega Cloud the platform runs as a managed service with a fixed number of environments, a background processing tier and a database tier, and the costs that grow are the number of environments, the storage of the case data and the volume of the background jobs. The decisions that move the number are the ones to make early: how many environments the pipeline needs, since a full stack per developer is the largest single line, how long case history is retained, since Pega keeps a lot of history and every case is a row plus attachments, and how much of the work runs in the background tier rather than in the request. Then the architectural choices that show up in the bill months later: a data page that reloads on every interaction is CPU, an attachment stored in the database is storage and backup time, and a report definition run on demand by fifty users is the background tier doing the same query fifty times. The licensed user count is the other axis, and it is a commercial decision, so the useful engineering contribution is a clear picture of who actually needs a named user versus who could use a case portal or an integration account. The mistake people make is sizing for the pilot, then discovering that the production case volume, the history retention and the background jobs multiply the cost in a way no code change can undo.",
 "code": """# where a Pega Cloud bill actually goes, and the levers on each line
# licensed users        named user count, by persona and by access group
SELECT pyAccessGroupName, COUNT(*) AS users
FROM data_admin_operator
GROUP BY pyAccessGroupName
ORDER BY users DESC;

# environments          a full stack per developer is the largest single line
#                       share one dev environment, keep staging and production separate

# case data and storage: every case is a row, and every attachment is bytes
SELECT COUNT(*) AS cases,
       ROUND(SUM(pzPVSize) / 1024 / 1024, 1) AS case_data_mb
FROM pc_work;

SELECT ROUND(SUM(pzPVSize) / 1024 / 1024 / 1024, 2) AS attachments_gb
FROM pc_data_workattach;

# background processing: the jobs that run when nobody is watching
SELECT pyJobName, pyNextRunTime, pySchedule
FROM pr_sys_appschedule
WHERE pyEnabled = 'true';

# and the retention policy, which is the cheapest lever on the storage line
#    case type by case type: resolved cases older than N months purged
SELECT pxObjClass, COUNT(*) AS resolved
FROM pc_work
WHERE pyStatusWork = 'Resolved-Completed'
GROUP BY pxObjClass
ORDER BY resolved DESC;""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "A node scoped data page holding customer data",
  "wrong": "The data page that loads a customer record is left at node scope, so every requestor on that node shares one copy and a customer sees the previous customer's details.",
  "right": "Requestor or thread scope for anything that belongs to a person, and node scope only for reference data that is identical for everyone.",
  "why": "Scope is the lifetime and the audience of the cache. A page scoped to the node is shared by every session on it, which is a data leak rather than a performance setting.",
 },
 {
  "title": "Editing a rule directly in production",
  "wrong": "A rule is changed in the production designer to fix an incident, so the running system differs from the repository and the next deployment overwrites the fix.",
  "right": "Fix it in the development ruleset, move it through the pipeline as a product file, and keep the production system read only for rules.",
  "why": "Rule resolution reads from the database, so an edit in production takes effect immediately and leaves no record in version control. The next import silently reverts it.",
 },
])

PAGE["interview"].extend([
 {"q": "What decides which rule Pega actually uses?",
  "a": "Rule resolution: the most specific match on the class hierarchy, then the ruleset and version in the application's stack, then the circumstances. A rule that is present in the designer but not in the application's ruleset stack is never used, which is why a change can work in development and do nothing in production when the application pins an earlier version."},
 {"q": "How do you keep a case type maintainable as it grows?",
  "a": "Name the stages in the language of the business, keep the work in decision rules and data transforms rather than in flow shapes, route assignments to workbaskets or work groups rather than to named people, and model a variation as a condition rather than as a new case type, so the business is not choosing between forty near identical case types."},
 {"q": "Where do Pega performance problems usually come from?",
  "a": "A data page with the wrong scope, a per row read inside a flow, a report definition that scans a whole class hierarchy because the filter is on a parent property, and a repeating grid with a when rule per cell. The guardrail report points at all four, and the alert log tells you which interaction is slow."},
 {"q": "What is the real work in a Pega upgrade?",
  "a": "The overridden rules. The platform upgrade is a documented procedure, but every rule that overrides a standard rule is a potential conflict with the new version, and the guardrail inventory is the list. Add the supported version path, a restored production copy, and an end to end smoke test of the case types that matter."},
 {"q": "What drives a Pega Cloud bill?",
  "a": "Licensed users, the number of environments, case data and attachment storage, and background processing volume. The engineering levers are environment consolidation, a retention policy per case type, data pages with the right scope, and attachments stored outside the case database. The user count is commercial, so the engineering job is a clear picture of who needs a named user."},
])

INTERVIEW_KINDS.extend(["fundamentals", "practical", "debugging", "practical", "practical"])
