# -*- coding: utf-8 -*-
"""Deep page: Dynamics 365."""

from diagrams import chain, steps

PAGE = {
 "title": "Dynamics 365",
 "standfirst": "Dynamics 365 is Microsoft's set of business applications that share one data platform. Sales, Customer Service, Field Service and the finance apps are separate products, but they store their data in Dataverse and extend through the same Power Platform tools. Understanding that shared platform is what makes the products predictable, because almost every hard question about a Dynamics implementation is a platform question.",
 "what": {
  "plain": "Each Dynamics 365 app is a model-driven application built on Dataverse, which is a database with a metadata layer: tables, columns, relationships and forms are all defined as metadata, and the app renders from that metadata rather than from hand-written screens. Configuration and customisation are packaged into solutions, which move between environments. Automation runs through Power Automate flows, business rules and plug-ins. Security is role-based over a hierarchy of business units. Because everything is metadata, changes are made by configuration rather than by code, and that is both the appeal and the source of most of its problems.",
  "picture": "A sales team wants a custom field on the opportunity and an approval when a discount passes a threshold. In Dynamics the field is a column added to a table in a solution, the approval is a Power Automate flow triggered on the record update, and the security is a field-level profile so only managers see the margin column. Nothing is deployed as a code change to the product itself, which is why the same request that would take a sprint in a bespoke app takes an afternoon here, and why an unmanaged mess of customisations can accumulate just as fast.",
  "aside": "The mental model: the product is a set of opinions about a business process, and Dataverse is the database underneath with a metadata layer on top. Everything you can change, you change as metadata, in a solution, in an environment.",
 },
 "why": {
  "problem": "Buying a CRM or an ERP means adopting someone else's data model. The value is that the model is already built, tested and integrated with the rest of the suite; the risk is that your process does not fit it, and the gap gets filled with customisations that are hard to move between environments and hard to upgrade. Dynamics is worth understanding as a platform because the difference between a healthy implementation and a swamp is mostly discipline about solutions, environments and what belongs in code.",
  "before": "The predecessor products were separate server installations with their own databases and their own extension models, and integrations between them were bespoke projects. The move to a shared Dataverse and a common Power Platform toolchain changed the question from how do we integrate these systems to what belongs in the shared data model, which is a smaller and more tractable question.",
  "aside": "In an interview, the questions are about the platform: solutions, environments, security roles, and when to write a plug-in instead of a flow. The product features you can look up; the platform rules are what people get wrong.",
 },
 "concepts": [
  {"name": "The app model: Sales, Customer Service, Finance",
   "body": "The Dynamics 365 name covers several apps that share a platform but target different processes. Sales and Customer Service are model-driven apps on Dataverse, built around accounts, contacts, opportunities and cases. Field Service adds work orders and scheduling. The finance and supply chain apps are a different lineage with their own data model, now connected to the same platform surface. The practical consequence is that a first project should name the app and the process it covers, because the data model, the licensing and the extension points differ between them.",
   "code": r'''# the same platform, different process models
# Sales:            account -> opportunity -> quote -> order
# Customer Service: account -> case -> knowledge article -> resolution
# Field Service:    work order -> booking -> resource -> invoice
# the shared spine is the account and contact, in Dataverse''',
   "lang": "text"},
  {"name": "Dataverse: tables, columns and relationships",
   "body": "Dataverse is a relational store where the schema itself is data. A table has columns of specific types, including types that do not exist in a plain SQL database: choice, lookup, customer, regarding. Relationships are one-to-many, many-to-one and many-to-many, and lookups are the columns that carry them. Because the schema is metadata, adding a column is a configuration change that is versioned with the solution, and the same change flows through forms, views and the API without a separate migration.",
   "code": r'''# a custom table in a solution, described as metadata
Table:  new_contract
Columns:
  new_name            Text (primary name)
  new_account         Lookup -> account        (many-to-one)
  new_value           Currency
  new_startdate       Date only
  new_status          Choice: draft | active | expired
Relationship: account 1:N new_contract''',
   "lang": "text"},
  {"name": "Solutions and managed vs unmanaged",
   "body": "A solution is the unit of transport. Every customisation belongs to one, and a solution moves between environments as a zip. An unmanaged solution is the editable form you work in during development. A managed solution is the sealed form you install downstream: it can be updated and uninstalled as a unit, and its components are locked so the target environment cannot drift from what you shipped. The rule that keeps implementations healthy is that development happens in unmanaged solutions in a development environment, and everything that reaches test and production is managed.",
   "code": r'''# export from dev, import downstream
pac solution export --path ./ContractManagement.zip --name ContractManagement --managed
pac solution import --path ./ContractManagement.zip --environment https://contoso-test.crm.dynamics.com

# the publisher prefix matters: it namespaces every component you create
# new_   (or your own prefix)  -- not the default "new" if you share the tenant''',
   "lang": "bash"},
  {"name": "Power Platform: Power Apps and Power Automate",
   "body": "Power Apps builds the interfaces, both model-driven apps that render from Dataverse metadata and canvas apps that are drawn by hand. Power Automate runs flows: a trigger, then actions, with connectors to Dataverse and to hundreds of other services. The judgement call is which tool fits which job. A model-driven app for a process that is already modelled in Dataverse, a canvas app for a task-oriented screen on a phone, a flow for integration and approval, a business rule for validation that must hold regardless of the client, and a plug-in only when the logic must be synchronous and transactional.",
   "code": r'''# flow: triggered by a Dataverse row change, with a condition and an approval
Trigger: When a row is added, modified or deleted  (table: opportunity)
Condition: discount > 20
Action:   Start and wait for an approval -> update the row with the outcome

# business rule: validation that runs in every client, no flow needed
IF discount > 20 AND approver IS EMPTY
THEN show error "Discount over 20% needs an approver"''',
   "lang": "text"},
  {"name": "Security roles, business units and the org model",
   "body": "Dynamics security is role-based and scoped by business unit. A security role grants privileges on tables at a scope: user, business unit, parent-child business unit, or organisation. Users belong to a business unit, and the business unit tree determines what a manager can see. On top of that there are teams, field-level security profiles for individual columns, and hierarchy security for manager visibility. The mistake that costs weeks is designing the business unit tree as an org chart: it is a data-visibility boundary, and moving it later means re-assigning every record.",
   "code": r'''# the scope ladder on one privilege
# User             -> records they own
# Business Unit    -> records owned inside their business unit
# Parent: Child BU -> their BU plus child BUs
# Organisation     -> every record

# and separately, per column:
Field Security Profile "Margins": new_margin = read (managers only)''',
   "lang": "text"},
  {"name": "Plugins, custom APIs and the event pipeline",
   "body": "A plug-in is .NET code that runs inside the platform's event pipeline on create, update, delete or on a custom message, either before the database write or after it. Because it runs in the transaction, a synchronous plug-in that throws rolls the operation back, which is exactly what you want for an invariant and exactly what you do not want for a call to an external service. The rules that keep this healthy: keep plug-ins short, register them on a filtered step so they do not run on every update, never call a slow external API synchronously, and put the real work in a custom API with a clear contract rather than in a forest of step registrations.",
   "code": r'''// registered on: Update of opportunity, filtering attribute "estimatedvalue"
public class RecalculateForecast : IPlugin
{
    public void Execute(IServiceProvider provider)
    {
        var ctx = (IPluginExecutionContext)provider.GetService(typeof(IPluginExecutionContext));
        if (ctx.Depth > 1) return;              // no recursion
        // short, transactional work only: no HTTP calls here
    }
}''',
   "lang": "csharp"},
  {"name": "Integrations: virtual tables, dual-write and the API",
   "body": "There are three broad ways to connect Dynamics to something else. The Web API, an OData endpoint over Dataverse, is the default for anything outside the platform and the right choice for most integrations, with change tracking or webhooks for eventing. Virtual tables expose an external system's data inside Dataverse without copying it, which is right for reference data and wrong for anything you need to query at volume with joins. Dual-write keeps records synchronised between Dataverse and finance and supply chain apps, which solves the cross-app problem at the cost of a mapping you now have to maintain.",
   "code": r'''GET /api/data/v9.2/opportunities?$select=name,estimatedvalue
    &$filter=estimatedvalue gt 100000
    &$expand=parentaccountid($select=name)
Headers:
  OData-Version: 8.0
  Prefer: odata.include-annotations="*"''',
   "lang": "http"},
  {"name": "ALM: environments, pipelines and releases",
   "body": "Application lifecycle management in Dynamics is the discipline of moving a solution through environments. A typical layout is development, test, pre-production and production, each a separate environment, with a build pipeline that exports the managed solution and a release pipeline that imports it and runs the post-deployment steps. Configuration data, connection references and environment variables are what make a solution portable: the solution carries the reference, and the target environment supplies the actual connection. Without that split, a solution that works in test breaks in production because a connection string was baked into a flow.",
   "code": r'''# environment variables carry the differences between environments
new_ApiBaseUrl      = https://api.contoso.com       (per environment)
new_ApiBaseUrl_dev  = https://api-test.contoso.com

# connection references: the solution holds the reference, the environment holds the connection
# then the release pipeline: import solution -> bind connections -> enable flows -> smoke test''',
   "lang": "text"},
 ],
 "worked": [
  {"title": "Add a custom approval without breaking upgrades",
   "problem": "Sales wants an approval when a discount passes twenty percent. The first attempt added a column directly in production, a canvas app with a button, and a flow that emails a manager. It works until the next release, when nobody can tell which parts are custom.",
   "steps": [
    {"text": "Put the column, the flow and the business rule in one unmanaged solution in the development environment, with the publisher prefix set before anything is created.",
     "code": r'''pac solution init --publisher-name Contoso --publisher-prefix cts --output-dir ./ContractApproval'''},
    {"text": "Add the validation as a business rule so it holds in every client, rather than as a flow that only runs if the record was saved a certain way.",
     "code": r'''IF cts_discount > 20 AND cts_approver IS EMPTY
THEN show error "Discount over 20% needs an approver"'''.replace(" "," ")},
    {"text": "Make the approval a flow triggered on the row change, with the condition inside the flow, and write the outcome back to the record so the state lives in data rather than in an email thread.",
     "code": r'''Trigger: row modified (opportunity, filtering attribute cts_discount)
Condition: cts_discount > 20 and cts_approvalstatus is empty
Action: approval -> update row cts_approvalstatus'''.replace(" "," ")},
    {"text": "Export as managed, import into test, and check the solution's components list matches what you intended. A solution that carries an unintended component is how two teams end up overwriting each other.",
     "code": r'''pac solution export --path ./ContractApproval.zip --name ContractApproval --managed
pac solution list   # in the target environment: confirm the version and managed flag'''},
   ],
   "final": "The approval is a solution component, the validation holds in every client, and the state is a column rather than an inbox. The next release can be installed and uninstalled as a unit."},
  {"title": "Split a business unit tree that was designed as an org chart",
   "problem": "Security was set up with a business unit per department and a manager hierarchy that mirrors the reporting line. Two years later, a reorganisation means every record has to move, and users see records from teams they no longer work with.",
   "steps": [
    {"text": "Separate the two concerns: business units decide record visibility, teams and owner teams decide collaboration. Most org charts belong in teams, not business units.",
     "code": r'''# business units: as few as the data visibility rules require
# teams: one per working group, with the members who need shared access
# owner teams: hold records a group owns, rather than a person'''.replace(" "," ")},
    {"text": "Audit who actually sees what before changing anything, by listing roles, their scopes and the users in each business unit.",
     "code": r'''# for each role: privileges x scope; for each user: business unit + roles + teams
# look for the user who can see the whole organisation because of one inherited role'''},
    {"text": "Move records in a controlled way: reassign ownership by a filtered view, in batches, with a check that counts records before and after.",
     "code": r'''# advanced find: owner equals <old BU>, then assign in batches of 500
# verify: count of records owned by the old BU after the run is zero'''},
    {"text": "Add a test user per business unit and assert what they can and cannot open, so the new model is verified by behaviour rather than by reading the role editor.",
     "code": r'''# as a test user in BU-A: open a record in BU-B -> expect no access
# the check that matters is the one that fails when the model is wrong'''},
   ],
   "final": "Visibility follows the data rules rather than the reporting line, reorganisation is a team change instead of a record migration, and access is verified with test users per unit."},
  {"title": "Replace a slow synchronous plug-in with an event",
   "problem": "A plug-in registered on the update of every opportunity calls a pricing service over HTTP to refresh a field. Saves take four seconds, and when the service is down, so is the sales team.",
   "steps": [
    {"text": "Measure first: the plug-in's own duration in the trace log, split by step, so the claim about the HTTP call is evidence rather than suspicion.",
     "code": r'''# plugin trace log: message, primary entity, stage, duration
# the step on Update of opportunity: 3,900 ms average'''},
    {"text": "Keep only the invariant synchronous: if the field must be correct before the save commits, it stays, but nothing that talks to the network does.",
     "code": r'''if (ctx.Stage != 20) return;   // pre-operation only, no external calls'''},
    {"text": "Move the refresh to an asynchronous step or a flow triggered on the change, so a slow or failing service delays a background update instead of a user's save.",
     "code": r'''// register as post-operation, asynchronous
// or: flow on row modified -> call the pricing service -> update the field'''},
    {"text": "Make the write idempotent and bounded, with a retry policy and a visible status column, so a failure is a state a human can see rather than a silent gap.",
     "code": r'''cts_pricingstatus = pending | ok | failed(retries)
# flow retry policy: 3 attempts, exponential, then set failed and notify'''.replace(" "," ")},
   ],
   "final": "Saves return in under a second, an outage in the pricing service becomes a status on a record rather than a blocked sales team, and the synchronous step holds only the invariant."},
  {"title": "Make a solution portable across environments",
   "problem": "A solution built in development imports into test but its flows point at the development API and its connections belong to the developer who built it, so nothing works until someone edits each flow by hand.",
   "steps": [
    {"text": "Replace every hard-coded URL and connection with an environment variable and a connection reference, both of which travel inside the solution.",
     "code": r'''new_ApiBaseUrl      = https://api.contoso.com    (per environment value)
connection reference: cts_shared_office365 -> bound at import time'''},
    {"text": "Add the current values to each environment before the import, so the solution arrives with everything it needs to run.",
     "code": r'''pac env var set --name new_ApiBaseUrl --value https://api-test.contoso.com'''},
    {"text": "Bind connections as a post-import step in the release pipeline, and fail the pipeline if a flow is left turned off.",
     "code": r'''# post-import: bind connection references, enable cloud flows, run a smoke test'''},
    {"text": "Prove portability by importing into a fresh environment with no manual steps, which is the only test that proves it.",
     "code": r'''pac solution import --path ./ContractApproval.zip --environment <fresh-env>
# then: open the app, run one approval, confirm the record updated'''},
   ],
   "final": "The same zip installs into any environment and runs, because the environment supplies the differences. Deployments stop being a person clicking through flows after an import."},
 ],
 "mistakes": [
  {"title": "Customising directly in production",
   "wrong": "Adding columns, editing forms and building flows in the production environment because it is faster and the change is small.",
   "right": "Development in an unmanaged solution in a development environment, then a managed solution promoted through test to production.",
   "why": "Changes made in production are not in a solution, so they are invisible to the next deployment and get overwritten or duplicated. The cost appears months later as a release that silently removes a column someone depends on. Catch it by diffing the default solution's customisations against your solutions: anything in default is drift."},
  {"title": "Designing business units like an org chart",
   "wrong": "A business unit per department and a hierarchy that mirrors management reporting, on the assumption that this makes security easier to reason about.",
   "right": "As few business units as the record visibility rules require, with teams and owner teams for collaboration, and hierarchy security only where manager visibility is genuinely needed.",
   "why": "Business units are a data boundary: moving one means reassigning records, and a reorganisation becomes a migration project. Catch it by asking what happens to a record when the team that owns it is merged: if the answer involves a data move, the boundary is drawn in the wrong place."},
  {"title": "Doing integration work in a synchronous plug-in",
   "wrong": "A plug-in on update that calls an external API and writes the result back, registered synchronously so the user sees the value immediately.",
   "right": "Synchronous steps for invariants only, asynchronous steps or flows for anything that leaves the platform, and a status column so failures are visible.",
   "why": "The plug-in runs inside the transaction, so an external outage becomes a failed save for every user, and a slow API becomes a slow product. Catch it by timing the save with the external service unreachable: if the save fails or hangs, the integration is in the wrong stage."},
  {"title": "Hard-coding environment details in the solution",
   "wrong": "A flow with the test API URL typed into it, a connection owned by one developer, and a hard-coded list of recipients in an email action.",
   "right": "Environment variables for values that differ, connection references for connections, and configuration tables for lists that change.",
   "why": "The solution then only works in the environment it was built in, so every deployment ends with manual edits that nobody records and that the next deployment undoes. Catch it by importing into a fresh environment with no manual steps and seeing whether it runs."},
  {"title": "Treating metadata changes as free",
   "wrong": "Dozens of custom columns, forms and views added per sprint, each individually cheap, until the app takes ten seconds to open a form and nobody knows which of the two hundred columns matter.",
   "right": "A reviewed set of customisations per release, with unused components removed, and the form designed around the process rather than around every request.",
   "why": "Metadata drives rendering and the API payload, so accumulated customisations slow every client and make the data model unreadable. Catch it by counting custom columns per table and form load time per release: both should be reviewed, not just accepted."},
 ],
 "interview": [
  {"q": "What is Dataverse, and how does it differ from a normal database?",
   "a": "It is a relational store where the schema is metadata rather than DDL. Tables, columns, relationships and choices are defined as records, so adding a column is a configuration change that flows automatically into forms, views, the Web API and security. The benefit is that a change is one operation instead of a migration plus a code change; the cost is that everything you change is part of a solution that must be transported and versioned, and that accumulated metadata slows the clients."},
  {"q": "Explain managed and unmanaged solutions.",
   "a": "An unmanaged solution is the editable form, used in development. A managed solution is the sealed form installed downstream: components are locked, updates and uninstall work as a unit, and the target environment cannot drift from what you shipped. The rule is development in unmanaged in a dev environment, and managed everywhere else. Importing unmanaged into production is how a production environment ends up with customisations that no solution owns and no release can reproduce."},
  {"q": "How does security work in Dynamics 365?",
   "a": "Roles grant privileges on tables at a scope: user, business unit, parent-child business unit, or organisation. Users belong to a business unit, and the business unit tree sets the outer boundary of what they can see. Teams share access for groups, field security profiles restrict individual columns, and hierarchy security adds manager visibility on top. The design rule is that business units are a data boundary, not an org chart, because moving records between them later is a migration."},
  {"q": "When do you use a plug-in rather than a Power Automate flow?",
   "a": "A plug-in when the logic must be synchronous and transactional, so that a failure rolls back the write: an invariant, a calculated field that must be right when the save commits. A flow when the work is asynchronous, spans systems, needs an approval, or would fail in a way that should not block the user. Never an external HTTP call in a synchronous plug-in, because an outage becomes a failed save for everyone."},
  {"q": "What is the difference between a model-driven app and a canvas app?",
   "a": "A model-driven app renders from Dataverse metadata: forms, views and navigation come from the tables, so it is fast to build for a modelled process and consistent with the rest of the suite. A canvas app is drawn by hand with a designer, which suits a task-focused screen on a phone, a kiosk, or something that does not map to a table. The common mistake is building a process app in canvas because the designer is more familiar, then rebuilding the forms and security that a model-driven app would have given you."},
  {"q": "How do you move a change from development to production?",
   "a": "As a managed solution exported from a development environment and imported through a release pipeline into test, pre-production and production, with environment variables and connection references carrying the per-environment differences. Post-import steps bind connections, enable flows and run a smoke test. The test of whether it works is an import into a fresh environment with no manual steps."},
  {"q": "How do you integrate an external system with Dynamics 365?",
   "a": "Usually through the Web API, an OData endpoint over Dataverse, with change tracking or webhooks for eventing rather than polling. Virtual tables when you need the external data visible inside the app without copying it, accepting that joins and volume are limited. Dual-write when the other side is a finance or supply chain app on the same platform, accepting that you now maintain a field mapping. Pick by asking whether the data must live in Dataverse or only be visible there."},
  {"q": "A save takes four seconds. How do you find out why?",
   "a": "Turn on the plug-in trace log and read the duration per step for that message and entity, which separates a slow synchronous plug-in from a slow platform operation. Then check the flows that run synchronously on the same event, the business rules, and any rollup or calculated columns that recompute on the change. The usual culprit is a synchronous step calling an external service, and the fix is to move it to an asynchronous step with a visible status."},
  {"q": "How do you keep an implementation upgradeable?",
   "a": "Keep customisations in solutions with a proper publisher prefix, avoid unsupported changes to Microsoft components, prefer configuration and supported extension points over JavaScript hacks on forms, and keep the number of custom columns and plug-in steps under review. Then rehearse an upgrade in a copy of production, because the failure mode is not the upgrade itself but the customisation that assumed a form layout or a field that the new version changed."},
  {"q": "What does a healthy environment strategy look like?",
   "a": "At least development, test and production, each a separate environment with its own data and its own connections, plus a pre-production copy of production for rehearsing releases and upgrades. Solutions flow forward only: nothing is edited in test or production, and a hotfix is a change in development promoted through the same pipeline. Without that, the environment that everyone debugs in becomes the environment of record."},
 ],
 "practice": [
  {"task": "Take one customisation currently living in the default solution and move it into a named solution with your publisher prefix, then export it as managed and import it into a test environment.",
   "good": "The components list in the exported solution is exactly what you intended, the import into a clean environment succeeds without manual steps, and the default solution no longer contains your customisations."},
  {"task": "Write down the security model for one app: business units, roles with scopes, teams and any field security profiles, then test it with a user in each business unit.",
   "good": "Each test user can open what their role and unit allow and cannot open the rest, and the document explains why each business unit exists in terms of data visibility rather than departments."},
  {"task": "Instrument a slow save: enable the plug-in trace log, list every synchronous step on that message and entity, and record the duration of each.",
   "good": "The slow step is named with a number attached, and the fix is a specific change: an asynchronous registration, a filtered step, or an external call moved out of the transaction."},
 ],
 "next": [
  ["Power Platform", "#/skill/power-platform"],
  ["Automation Workflows", "#/skill/automation-workflows"],
  ["CRM Systems", "#/skill/crm-systems"],
  ["Oss Bss", "#/skill/oss-bss"],
 ],
}

COMPANY = [
  {"title": "Why the business apps converged on one platform",
   "context": "Microsoft's business applications started as separate products with separate servers, databases and extension models. Integrating them was a project per pair, and a customer with sales, service and finance had three data models and three sets of customisations to keep in step.",
   "flow": [
    {"step": "Move the customer-facing apps onto one data platform, so the account and contact are defined once and shared.",
     "code": r'''# one Dataverse organisation
# account, contact -> shared by Sales, Customer Service, Field Service'''},
    {"step": "Make customisation a metadata operation packaged in a solution, so a change can be transported and uninstalled as a unit.",
     "code": r'''pac solution export --managed --name ContractApproval'''},
    {"step": "Expose the same platform through low-code tools, so a business analyst can build a flow or an app without a code deployment.",
     "code": r'''# Power Automate flow on a Dataverse trigger
# Power Apps canvas app over the same tables'''},
   ],
   "failures": [
    {"what": "Customers customised heavily in the default solution, so nobody could say which customisations were theirs and which came with the product.",
     "why": "The default solution is where every change lands if you do not create a solution first, and it is not transportable.",
     "fix": "A publisher and a named solution before the first change, and a periodic diff against the default solution to find drift."},
    {"what": "A single-tenant deployment grew hundreds of custom columns on the account table and form load times became the main complaint.",
     "why": "Each request was individually cheap and nobody reviewed the cumulative cost of metadata on rendering and on the API payload.",
     "fix": "A per-release review of custom components, removal of unused ones, and form design driven by the process rather than by requests."},
   ],
   "question": "What does the shared platform make cheaper, and what new kind of cost does it introduce that separate products did not have?"},
  {"title": "A release pipeline for a CRM implementation",
   "context": "A sales organisation runs Dynamics 365 Sales with custom approvals and an integration to a pricing service. Releases were done by exporting a solution and clicking through the import wizard, then fixing whatever broke, which usually meant editing flows in production.",
   "flow": [
    {"step": "Separate the environments and forbid forward edits: development, test, pre-production and production, with solutions flowing one way.",
     "code": r'''# dev (unmanaged) -> test (managed) -> preprod (managed) -> prod (managed)'''},
    {"step": "Make the solution carry references rather than values, so the target environment supplies its own endpoints and connections.",
     "code": r'''new_ApiBaseUrl (environment variable)
cts_pricing_connection (connection reference)'''},
    {"step": "Automate the pipeline: export managed on merge, import with the environment's variables, bind connections, enable flows, run a smoke test.",
     "code": r'''pac solution export --managed --path out/Sales.zip
pac solution import --path out/Sales.zip --environment $TARGET'''.replace(" "," ")},
    {"step": "Rehearse in a copy of production before each release, because the failures come from customisations that assumed a layout the new version changed.",
     "code": r'''# restore a production copy -> import the candidate solution -> run the smoke test'''},
   ],
   "failures": [
    {"what": "A release imported cleanly but every flow was left turned off, so approvals silently stopped for two days.",
     "why": "Turning flows on was a manual post-import step that depended on someone remembering.",
     "fix": "A post-import step in the pipeline that enables the flows and fails the release if any expected flow is off."},
    {"what": "The pricing integration pointed at the development API in production because the URL was typed into the flow action.",
     "why": "The solution carried a value instead of a reference, so the environment could not supply the difference.",
     "fix": "Environment variables and connection references, plus an import into a fresh environment as the portability test."},
   ],
   "question": "Which parts of a release can be automated, and which still need a human decision that the pipeline should stop for?"},
 ]

PROJECTS = [
  {"title": "A solution with a clean transport story",
   "brief": "Build a small customisation, a table with columns, a business rule and a flow, and prove it installs into a fresh environment with no manual steps.",
   "time": "Two days",
   "stack": "A Dynamics 365 trial environment, the Power Platform CLI, a second environment",
   "steps": [
    {"text": "Create the publisher and the solution first, so every component is created inside it rather than in the default solution.",
     "code": r'''pac solution init --publisher-name Contoso --publisher-prefix cts --output-dir ./Approvals'''},
    {"text": "Add the table, the columns, a business rule and a flow, using environment variables for anything that differs between environments.",
     "code": r'''new_ApiBaseUrl = https://api.contoso.com'''},
    {"text": "Export as managed and import into the second environment with the variable values set beforehand.",
     "code": r'''pac solution export --managed --path ./Approvals.zip --name Approvals
pac solution import --path ./Approvals.zip --environment <fresh>'''},
    {"text": "Run the process end to end in the fresh environment: create a record that breaches the rule, confirm the error, then fix it and confirm the flow fires.",
     "code": r'''# rule: discount > 20 without approver -> error shown
# flow: approval created, status written back to the record'''},
   ],
   "done": ["The solution installs into a fresh environment with no manual steps", "The business rule fires in the app and the flow writes the outcome back", "Every component belongs to a named solution, not the default one"],
   "learn": "A solution is only transportable if it was built as one. The publisher prefix and the environment variables are decisions to make on day one, not after the first failed import."},
  {"title": "A security model you can test",
   "brief": "Design the business units, roles and teams for a two-region sales organisation, then verify with test users rather than by reading the role editor.",
   "time": "One day",
   "stack": "A Dynamics 365 environment with sample data, test users per region",
   "steps": [
    {"text": "Write the visibility rules in one paragraph before touching the configuration: who may see which records, and why.",
     "code": r'''# reps: own records only
# regional managers: their business unit and children
# finance: organisation-wide read on contracts, no write'''},
    {"text": "Create the minimum number of business units those rules require, and use teams for the rest.",
     "code": r'''# BU: North, South  (data boundaries)
# team: "Deal desk" in each BU (collaboration)'''},
    {"text": "Build roles with explicit scopes, and add a field security profile for the columns that only some roles may read.",
     "code": r'''Role "Sales Rep": opportunity read/write at User scope
Field Security "Margin": read for managers only'''},
    {"text": "Create a test user per business unit and assert both the positive and negative cases: they can open their own record, and cannot open the other region's.",
     "code": r'''# user@north: open North opportunity -> ok
# user@north: open South opportunity -> no access'''},
   ],
   "done": ["A written rule set that explains why each business unit exists", "Test users per business unit pass both the positive and negative checks", "Field security hides the restricted columns from non-managers"],
   "learn": "Security is testable behaviour, not a configuration screenshot. Two test users and a negative case catch the change that widens a scope by accident."},
  {"title": "Instrument and fix a slow save",
   "brief": "Find why saving an opportunity takes seconds, prove the cause with the trace log, and move the work to the right stage.",
   "time": "Half a day",
   "stack": "A Dynamics 365 environment with a synchronous plug-in or a slow flow",
   "steps": [
    {"text": "Enable the plug-in trace log and capture one slow save, reading the duration for each registered step on that message and entity.",
     "code": r'''# trace: message=Update entity=opportunity stage=pre-operation duration=3900ms'''},
    {"text": "List every synchronous step on that event, including flows that run synchronously and business rules that recompute.",
     "code": r'''# steps: RecalculateForecast (sync), ApprovalFlow (sync), business rule on discount'''},
    {"text": "Move the external call out of the transaction: asynchronous registration or a flow, with a status column so the outcome is visible.",
     "code": r'''// register post-operation, asynchronous
cts_pricingstatus = pending | ok | failed'''},
    {"text": "Re-measure the save and record the before and after in the ticket, so the change is evidence rather than a feeling.",
     "code": r'''# before: 4,100 ms   after: 480 ms   (trace log, same message and entity)'''},
   ],
   "done": ["The trace log shows the slow step by name and duration", "The save returns in under a second with the external service unreachable", "A failed refresh is a status on the record, not a blocked user"],
   "learn": "The transaction is for invariants. Anything that leaves the platform belongs after it, with a status column so a failure is a state someone can see."},
 ]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical", "practical", "system design", "debugging", "debugging", "system design"]

DIAGRAMS = {"concept": {
  "Solutions and managed vs unmanaged": {
   "svg": chain([
    {"t": "Development", "s": "Unmanaged solution, editable", "f": "Changes made outside a solution, in the default one"},
    {"t": "Export", "s": "Sealed zip with a version", "f": "Exported unmanaged and imported downstream"},
    {"t": "Test", "s": "Managed import plus environment values", "f": "Values baked into the solution, so it only fits dev"},
    {"t": "Production", "s": "Managed import, connections bound", "f": "Manual post-import edits nobody records"},
    {"t": "Upgrade", "s": "New version replaces the old as a unit", "f": "Components drifting because two solutions own them"},
   ]),
   "caption": "One direction only: unmanaged in development, managed everywhere else, with the environment supplying whatever differs.",
   "steps": steps(
    ("Build in development", "Components created inside a named solution", "An unmanaged solution", "A change lands in the default solution and cannot be transported"),
    ("Export", "The solution is sealed with a version", "A managed zip", "An unmanaged zip goes downstream and stays editable"),
    ("Install in test", "Environment variables and connections are supplied", "A running solution", "A hard-coded URL means it only works where it was built"),
    ("Release", "The same zip reaches production", "A deployed change", "A manual edit after import that the next release undoes"),
    ("Upgrade", "A new version replaces the old as a unit", "An updated solution", "Two solutions own the same component and neither can be removed"),
   )},
  "Plugins, custom APIs and the event pipeline": {
   "svg": chain([
    {"t": "User save", "s": "A create or update arrives", "f": "Every update triggers every step, unfiltered"},
    {"t": "Pre-operation", "s": "Synchronous, inside the transaction", "f": "An HTTP call here blocks the save"},
    {"t": "Database write", "s": "The record is committed", "f": "Recursion, because the step updates the same record"},
    {"t": "Post-operation", "s": "Synchronous or asynchronous steps", "f": "Synchronous work that should have been a flow"},
    {"t": "Failure", "s": "A throw rolls back the transaction", "f": "An external outage becomes a failed save for everyone"},
   ]),
   "caption": "The event pipeline runs inside the transaction until you make a step asynchronous. What you put there decides whether an outage is a background delay or a broken product.",
   "steps": steps(
    ("Save arrives", "A create or update on a table", "An event", "An unfiltered step runs on every update of every record"),
    ("Pre-operation", "Synchronous validation and defaults", "A modified target", "A network call inside the transaction"),
    ("Commit", "The row is written", "A stored record", "A step that updates the same row and recurses"),
    ("Post-operation", "Synchronous or asynchronous follow-up", "A completed operation", "Slow work registered synchronously"),
    ("Handle failure", "Throw to roll back, or record a status", "A rolled-back save or a visible state", "An outage becomes a failed save with no status to inspect"),
   )},
  },
}

VIDEOS = {
 "The app model: Sales, Customer Service, Finance": {"id": "DJGBUmdspfg", "title": "What is Dynamics 365", "channel": "Microsoft Dynamics 365", "length": "1:15", "views": "12,643", "why": "The vendor's own one-minute framing of what the products are, useful for the vocabulary before anything else. Short by design, so treat it as the map rather than the territory."},
 "Dataverse: tables, columns and relationships": {"id": "txn5RU-v5hw", "title": "Introduction to Dynamics 365 CRM & Core Concepts | Functional & Technical Consultants", "channel": "JV UNIVERSE", "length": "52:19", "views": "31,591", "why": "A long session covering the data model and core concepts from both a functional and a technical angle, which is the combination this platform actually needs."},
 "Solutions and managed vs unmanaged": {"id": "Xo-TvZ9N3BM", "title": "Solutions in Power Platform | ALM, Power Apps, flows & Environments", "channel": "Reza Dorrani", "length": "26:39", "views": "203,845", "why": "The clearest explanation of solutions, environments and what belongs in a solution, from the most widely watched creator in this space."},
 "Power Platform: Power Apps and Power Automate": {"id": "l_u4kjoIziA", "title": "Microsoft Business Apps - Overview of Dynamics 365 & the Power Platform", "channel": "Dani Kahil", "length": "12:39", "views": "12,546", "why": "Connects the apps to the low-code tools on the same platform, which is the relationship most people take months to understand."},
 "Security roles, business units and the org model": {"id": "lETvKaO6wFQ", "title": "Master Dynamics 365 Sales: The Ultimate Beginner to Pro Setup Guide (2025)", "channel": "Pragmatic Works", "length": "1:01:20", "views": "10,699", "why": "A full setup walkthrough that includes the security model as it is actually configured, which is more useful than a diagram of scopes."},
 "Plugins, custom APIs and the event pipeline": {"id": "8bcpT8nyEBM", "title": "Dynamics 365 Plugins | Convert C# Code Plugin + Debugging Tips | Step-by-Step | Part 3", "channel": "Sunilhelpline", "length": "56:50", "views": "161", "why": "A small channel with a low view count, but it walks through writing, registering and debugging a plug-in, which is the part that is hard to learn from docs alone."},
 "Integrations: virtual tables, dual-write and the API": {"id": "a_q2vFbyfIQ", "title": "Introduction to Virtual Tables in Dataverse", "channel": "Microsoft Community Learning", "length": "14:44", "views": "2,727", "why": "Explains virtual tables concretely, which is the integration option people misapply most: right for reference data, wrong for volume."},
 "ALM: environments, pipelines and releases": {"id": "yEG7nmM-Lb8", "title": "Power Platform ALM - Environments and Solutions Explained", "channel": "Pragmatic Works AI Academy", "length": "29:31", "views": "1,006", "why": "Walks the environment strategy and the managed/unmanaged flow as one process rather than two separate topics."},
}
