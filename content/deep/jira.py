from diagrams import chain, steps

PAGE = {
  'title': 'Jira',
  'standfirst': 'Jira helps teams organize product, engineering, and service work as visible records with ownership, workflow, search, and history. Learn how to set up a small useful system, diagnose missing or stuck work, and avoid turning configuration into the process itself.',
  'what': {
    'plain': 'Jira is a work management product where teams record work, assign ownership, move items through workflows, search with Jira Query Language, and report progress. Jira Software adds backlogs, boards, sprints, and software delivery tools. Different Jira products and project templates expose different settings, and Atlassian Cloud is moving some interface terms from projects to spaces and issues to work items. Existing APIs and JQL can still use older names. Treat the system as a shared model of work, not as a full description of every decision a team makes.',
    'picture': 'A feature request becomes a work item with an owner, an acceptance example, a status, and a link to a larger goal. A board filter decides which items are visible, a workflow decides which transitions are allowed, and a report summarizes the records it can see. If any one of those layers is misconfigured, the page can look empty or misleading even though the underlying work exists.',
    'aside': "The fastest way to debug Jira is to check the work item, its workflow, the saved filter, and the viewer's permissions separately.",
  },
  'why': {
    'problem': 'As a team grows, commitments and work cross roles, time zones, and systems. A shared tracker can make the current state visible, expose blocked work, and let people ask focused questions without repeatedly reconstructing the plan in meetings.',
    'before': 'Teams often begin with a list or spreadsheet. That works while the scope, roles, and handoffs are simple. As several products or service queues appear, duplicate names, stale statuses, hidden work, and hand-maintained reports make the list harder to trust. Jira adds workflows, filters, permissions, history, and automation, but those tools can also preserve a bad process at a larger scale.',
    'aside': 'Create the minimum fields and transitions needed for a real decision. Add process only when the team can explain what it protects or makes easier.',
  },
  'concepts': [
    {
      'name': 'Jira spaces, work items, and hierarchy',
      'body': r"""A Jira space or project is a container for related work, configuration, people, and reports. An item such as a story, task, bug, or service request records one piece of work. Larger items can group or relate smaller items, but hierarchy is not the same as a dependency: a parent describes structure while a link can describe a relationship such as blocks, relates to, or duplicates. Pick a work type that gives people useful fields and transitions without multiplying nearly identical categories. Give each item a clear outcome, owner, and acceptance example. Atlassian Cloud is rolling out new wording from project to space and issue to work item. Some UI areas and APIs may still use older field names, so check the actual interface and the endpoint version before you write integration logic.

Failure mode and diagnosis: people create several different work types for the same request, so reports and automations split comparable items into separate buckets. Compare the decision each type supports, inspect which fields and transitions actually differ, and merge types when those differences do not matter. If a parent item is not visible on a board, check whether the board filter includes that parent type and whether the view hides completed items. Do not assume a child missing from one board was deleted. Search the item directly, inspect its project or space and parent, then check the board's saved JQL and permissions. Record the intended hierarchy in one example before changing the global model.

Before creating a large hierarchy, define which level supports a decision. A program can group work for planning, but putting every ticket under a large parent makes boards difficult to filter and changes harder to report. Use relationships only when a reader needs to understand how work connects. Keep acceptance criteria close to the work that will be tested, and link supporting design context rather than copying long notes. A tiny example with one parent, two child items, and one dependency can expose whether the proposed hierarchy is useful. Ask a teammate to find the current owner and next action without asking the author.
""",
      'code': r"""# Example relationship model for an online-store change
Initiative: improve order status self-service
Epic: show the latest order status
Story: show status and update time on account page
Task: add a stale-data test
Link: status API blocks the screen only when the source is missing
""",
      'lang': 'text',
    },
    {
      'name': 'Boards, backlogs, and sprint planning',
      'body': r"""A board is a view over work selected by a saved filter. It is not the work itself and it does not own the workflow. A Scrum board organizes a backlog and timeboxed sprints; a Kanban board makes work in progress visible and supports a flow-based policy. A board column is a visual mapping to workflow statuses, and one column can represent more than one status. The backlog can also contain work that is not currently in the active board view. Before changing columns, state what the team is trying to inspect and how items enter and leave the view. A board can span spaces if the filter and permissions allow it, but cross-space views add administrative and visibility questions. Keep a board filter narrow enough to show work the team can act on.

Failure mode and diagnosis: an item exists in search but is not visible on the expected board. Check the board's saved filter and sub-filter, whether its status maps to a visible column, whether a quick or custom filter is active, whether completed work is hidden, and whether the item is still in the backlog. Compare the issue key against the actual JQL result rather than toggling several board settings at once. A team-managed and company-managed board can present different controls, so identify the space type before applying instructions. If a sprint forecast is larger than capacity, review the goal and the selected work, not only a point total. Keep planning honest about uncertainty and leave a path for learning.

A backlog is not the same thing as every possible idea a team has ever recorded. Use ordering to make the next decision visible and archive or close work that no longer matters under the team's policy. Sprint plans can change as the team learns, but preserve a clear goal and make changes visible. On a Kanban board, look for work item age and blocked reasons instead of starting more tasks whenever someone becomes free. If a board includes multiple projects or spaces, verify that the team has permissions to see all of them and that the filter does not silently omit a category.
""",
      'code': r"""# Example board scope, then check it in Jira's issue search
project = STORE AND statusCategory != Done ORDER BY Rank ASC

# A separate personal filter can refine the same space
project = STORE AND assignee = currentUser() AND statusCategory != Done
""",
      'lang': 'jql',
    },
    {
      'name': 'Workflows, statuses, and transitions',
      'body': r"""A workflow defines the statuses a work item can occupy and the transitions that move it between them. A transition can have conditions, validators, or post-functions that shape what a user can do and what happens after the move. Statuses describe state; a board column maps selected statuses into a visual grouping. Company-managed spaces can connect work types to workflows with schemes, while team-managed spaces have a more local workflow configuration. This distinction affects who can change the workflow and which records are affected by an edit. Start with a small lifecycle that expresses real decisions, such as ready, active, review, and complete, and make every transition understandable. A status called Done is not proof that work met the team's quality policy.

Failure mode and diagnosis: an item cannot transition, or it moves to a state that vanishes from the board. Inspect the current workflow, the transition's conditions and required fields, the viewer's permissions, and the board column mapping. If a status was renamed, check whether the saved board still maps that status. Test a workflow change on a small scope and document the transition path before publishing it. Avoid adding a separate status for every person or handoff; that creates administrative detail without improving decisions. When an automation changes status, inspect its actor and audit log as well as the transition rules. A rule may run but still lack permission to perform the transition.

Keep statuses few enough that people can tell what they mean. A status should tell a reader something about the work or a decision, not simply indicate which person is holding it. If review is a real quality checkpoint, define the entry condition, the reviewer action, and how rejected work returns to an active state. If the workflow is shared by several work types, inspect how a change affects each one. Test transitions with a user who has the intended role, because a global administrator can make a process appear usable even when the everyday actor cannot.
""",
      'code': r"""# Draw the lifecycle before editing the workflow
Backlog -> Ready -> In progress -> Review -> Done

Transition questions:
- Who may move this item?
- What evidence or field is required?
- What happens when review finds a defect?
- Which board column shows each status?
""",
      'lang': 'text',
    },
    {
      'name': 'JQL, saved filters, and precise search',
      'body': r"""Jira Query Language lets a user express conditions with fields, operators, values, functions, logical clauses, and optional ordering. It is useful for search, board filters, queue views, and reports. Begin with a narrow scope such as one space or project, then add a status, owner, label, or date condition. Use exact field names and quote values that contain reserved characters or spaces. A query can be valid but still select the wrong records, especially when an OR clause changes the grouping. Validate it in the search interface and inspect a few returned items before saving it as a shared filter. Saved filters have their own access and ownership settings, so sharing a board does not automatically grant every viewer permission to see all underlying work.

Failure mode and diagnosis: the issue search results look right, but a board is missing records or shows too many. Compare the filter's JQL with a direct search, then inspect board sub-filters, status mappings, active quick filters, and permission context. Add parentheses when mixing AND and OR so the intended scope is explicit. Atlassian's current docs say more focused filters can search fewer records and load faster. For an integration, use the JQL parse or validation endpoint, handle pagination as documented for that exact endpoint, and request only needed fields. Do not assume one pagination model applies to all Jira endpoints. Because Cloud terminology is still rolling out, keep existing query terms that the site accepts and test changes against a known set of keys.

For a shared filter, store a short explanation of its purpose and owner near the board or team page. Use `ORDER BY` to help the reader act on the results, but do not assume sorting changes the set of records. A query with `OR` can accidentally remove the scope from one side unless parentheses make the grouping clear. Compare the filter results to a small expected list after any field rename, status change, or project migration. If the filter is saved by an individual who leaves, make sure a maintained team owner can still edit it.
""",
      'code': r"""project = STORE AND statusCategory != Done AND assignee = currentUser()
ORDER BY priority DESC, updated DESC

# Validate the scope with a known issue key before sharing the filter
""",
      'lang': 'jql',
    },
    {
      'name': 'Versions, components, and release coordination',
      'body': r"""Versions or releases group work that a team intends to deliver together; components can group related areas or identify responsible owners in configurations that use them. These are planning signals, not deployment artifacts by themselves. Agree how the team uses release names, dates, and completion criteria, then link work to the version consistently. A release report is only as accurate as the set of items assigned to that version and the permissions of the person reading it. Teams with frequent delivery may use versions to describe a larger product milestone rather than every deploy. Keep a clear link from the release record to the build, test evidence, and notes stored in the system that owns those artifacts.

Failure mode and diagnosis: a release report says work is incomplete even though the change shipped, or it omits a change that customers received. Check the version assignment, status criteria, and actual deployment record separately. A Jira release record should not be used as proof that a deployment occurred. If components have different owners, verify that the component field is populated in a consistent way and that ownership is current. Before changing a version name or archiving it, inspect filters and reports that use it. A small release checklist can connect product work to an artifact without duplicating the entire change log.

A release should have a definition that a developer, tester, and product owner can all understand. It might group work for a planning milestone, but actual deployment, customer availability, and rollback belong to their operational systems. Link a version to code and release evidence instead of duplicating those records in descriptions. If a component is used to route ownership, keep its owner field current and decide whether component leads are notified. A stale component assignment can create a misleading dashboard even when the work item itself is accurate.
""",
      'code': r"""Release: STORE-2026.12
Scope: customer-facing order-status improvements
Check: every included work item has acceptance evidence
Deployment record: link to the release pipeline that owns the deploy
Outcome: monitor stale-status rate and support contacts after release
""",
      'lang': 'text',
    },
    {
      'name': 'Permissions, roles, and work-item security',
      'body': r"""Jira access is a combination of site or app access, space permissions, roles, filter sharing, and, where configured, work-item security. A person may see the space but not a restricted item, or may see a board shell while lacking permission to browse the selected work. Administrators should grant only the roles and actions a person needs. Board administrators, space administrators, global administrators, and ordinary contributors are different responsibilities. Keep access review separate from workflow design so a team does not widen visibility merely to make a board easier to use. For external collaborators, verify their account, site membership, and filter access through an approved process.

Failure mode and diagnosis: one user sees a work item and another does not, or an automation acts with more access than expected. Check the affected user's project or space membership, the browse permission, the item security level, and the saved filter's sharing settings. Use a least-privilege test account to verify both permitted and denied paths. A Jira automation rule also has an actor; the rule can fail if that actor lacks a permission or can change more records than the author intended. Audit recently changed roles and permissions before adding a broad group. Do not paste API tokens into an issue or a public comment. Keep credentials in a secret manager and use scoped tokens.

Permission troubleshooting should be an explicit decision tree: can the user enter the site, open Jira, browse the space, read the saved filter, and see the particular work item? A failure at any layer can make a board look empty. Work-item security can narrow visibility further than the space permission. When testing, use a second account that represents an ordinary teammate rather than an admin. Record why a broad permission was granted and who will review it. Use a sample item without sensitive data when demonstrating the behavior.
""",
      'code': r"""Access review checklist:
- Does the person have site access and the correct Jira app?
- Can they browse this space?
- Is the item restricted?
- Can they view the saved filter and board?
- What actor will an automation use?
- Can a test account confirm both allow and deny cases?
""",
      'lang': 'text',
    },
    {
      'name': 'Automation rules, actors, and audit logs',
      'body': r"""Jira automation connects a trigger to conditions and actions, such as adding a label when a work item enters review or notifying an owner when a due date passes. Rules can reduce repetitive work, but a rule should encode a clear business policy rather than hide an undocumented decision. Add a condition that limits the scope, use a specific actor, and review the audit log after testing. When a rule edits several linked items, make sure it cannot trigger itself indefinitely. If a rule calls an external system, validate the payload, protect credentials, and design retry behavior around safe, repeatable actions. Use one rule for one clear purpose when possible.

Failure mode and diagnosis: a rule says it ran successfully but the expected field did not change, or it repeats the same update. Read the run details in the audit log, confirm the trigger matched the intended item, check smart-value output and actor permissions, and look for a later branch or condition that skipped the action. Test with one sample item before enabling a broad rule. Make changes idempotent, such as setting a field to a value only when it differs, and prevent a status update from re-triggering the same rule without a guard. Check product-specific automation limits and plan details in current docs rather than relying on an old quota. Disable a noisy rule after preserving the audit evidence needed to explain its effect.

A good rule states its trigger, scope, action, actor, and stopping condition. Start with a manual trigger or a small test set, read the audit details, and compare the affected issue keys to the expected keys. For external requests, avoid sending sensitive fields by default, use supported credentials, and set timeouts or retry behavior that cannot duplicate an action. An automation quota or UI label can change, so verify current plan and product behavior before relying on a numeric limit. Disable the rule if it unexpectedly expands its scope, preserve evidence, and fix the condition before turning it back on.
""",
      'code': r"""Rule sketch:
Trigger: work item transitions to Review
Condition: project = STORE and label includes customer-change
Action: add a reviewer and a checklist comment
Guard: if reviewer already set, do not rewrite it
Audit: verify one sample run before enabling broadly
""",
      'lang': 'text',
    },
    {
      'name': 'Jira REST APIs, integrations, and reporting',
      'body': r"""Jira's REST APIs let an integration search, create, update, or transition work items within the caller's permissions and granted scopes. Jira Cloud REST v3 has endpoint-specific request shapes and pagination. Search APIs can accept JQL and a selected field list; other endpoints may use different continuation parameters. Use OAuth for an installed integration where appropriate, keep API tokens out of source control, and request only the data needed for the feature. A report or dashboard is a view over work records, not a separate source of truth. Connect to the deployment system for actual deploy events and to the repository for code review status.

Failure mode and diagnosis: an API integration returns an incomplete result or gets an authorization error. First inspect the HTTP status and response body without logging access tokens. Confirm the tenant base URL, API version, app scopes, user permissions, and whether the issue is hidden by item-level security. Follow the endpoint's pagination token until no page remains and record a count or checkpoint so a partial import is detectable. Use a narrow field selection, and test a known item that the authenticated account can read. For a create or update call, use a dry-run or test project where possible, check the returned key, then read the item back before marking synchronization complete.

An integration is another Jira user with only the permissions and scopes it receives. Keep a mapping from the Jira key to the external record and store the version or timestamp used for the sync. If an endpoint returns a continuation token, follow that endpoint's documented token; do not substitute an offset because another Jira API used one. When an update receives a conflict, fetch the current item and resolve the difference instead of overwriting a user's newer edit. Dashboards should name their time window and scope so a report is not read as a complete record of all work.
""",
      'code': r"""# Example Jira Cloud REST API search; use an approved OAuth token
curl --get "$ATLASSIAN_BASE_URL/rest/api/3/search/jql" \
  -H "Authorization: Bearer $ATLASSIAN_ACCESS_TOKEN" \
  -H "Accept: application/json" \
  --data-urlencode 'jql=project = STORE AND statusCategory != Done ORDER BY updated DESC' \
  --data-urlencode 'maxResults=50'
""",
      'lang': 'bash',
    },
    {
      'name': "Estimation and story points",
      'body': r"""An estimate is a forecast of effort and uncertainty, not a promise of duration. Story points are a relative unit a team defines for itself: pick one small, well-understood item as the reference, then size others by comparison with it rather than by converting hours into a number. The scale only works if it stays coarse, which is why teams use a short sequence such as 1, 2, 3, 5, 8 with a jump beyond that. A point value has no meaning outside the team that assigned it, so comparing two teams' points, or reporting points per developer, produces a number that looks precise and measures nothing.

The useful practice is to estimate the work, then split anything that will not fit in a sprint. A worked case: a checkout coupon feature estimated at 13 is split into apply-a-coupon (3), validation and error states (5), and reporting (3). The split changes the forecast more than the estimate does, because the 13 would have carried a week of hidden discovery. Record the assumption behind the number in the item, such as "assumes the pricing service already exposes coupon codes", so a later reader can see which part of the estimate was a guess.

Failure mode and diagnosis: points drift upward every sprint while throughput does not move, or a manager asks for a date derived from points divided by people. Check whether the reference item changed, whether unfinished work is being re-estimated mid-sprint, and whether the team is including review and testing in its numbers. Keep the reference item visible and re-size only when the shared understanding changed. If a date is needed, derive a range from several sprints of completed work and state the assumptions; never present a single point total as a commitment.

The mistake this prevents: turning an estimate into a target. When a team is held to a point total, the cheapest response is to inflate the numbers, and the forecast loses the only property that made it useful.""",
      'code': r"""# Size against a reference item, and split what will not fit
Reference: "add a coupon field to checkout" = 3 (one endpoint, one screen, known service)

Coupon feature, first pass: 13  -> too large for one sprint, so split:
  STORE-411  apply a coupon code at checkout          3
  STORE-412  validation and error states              5
  STORE-413  coupon usage in the order report         3

# Written into the item, so the next reader sees the guess:
#   assumes the pricing service already exposes coupon lookup

# A forecast is a range from completed work, never a point total divided by people
Sprint 41 completed 29 | Sprint 42 completed 33 | Sprint 43 completed 30
next sprint forecast: 29-33 points, at the same team size and the same definition of done""",
      'lang': "text",
    },
    {
      'name': "Reports: burndown, velocity",
      'body': r"""A burndown chart plots remaining work against time inside one sprint or version, with a straight ideal line drawn from the starting total to zero. The line is arithmetic, not a plan; the useful information is where the actual line departs from it. Work added mid-sprint steps the line up, work removed steps it down, and a line that stays flat for three days usually means items are not being moved to done rather than that nobody is working. A velocity chart plots completed work per sprint, which is a history, not a prediction. Read it over at least three sprints, and read it next to scope: a velocity that jumps because committed scope grew is not an improvement.

A worked case: a team commits 34 points, adds an urgent 8 mid-sprint, and completes 30. The burndown shows a vertical step on day three and a flat run to the end. The diagnosis is not "the team is slow": 30 of 42 delivered means the commitment changed under them, and the fix is a scope rule, such as one reserved slot for unplanned work, rather than a demand for more points.

Failure mode and diagnosis: a chart is empty, or its numbers disagree with the board. Check the sprint dates, whether items were moved to a different sprint after completion, the board's filter and status mapping, and the report's own scope setting, since a report can be limited to a subset of the space. Sub-tasks and items without an estimate usually do not count, which is why a board can look busy while the chart looks flat. Compare the report to a JQL count of the same sprint before believing either.

The mistake this prevents: managing by the chart. Velocity used as a target stops being a measurement; teams either inflate estimates or split work to make the line look right, and the chart keeps drawing a number that no longer describes delivery.""",
      'code': r"""# The two JQL checks that explain most chart surprises, run per sprint
sprint = 41 AND statusCategory = Done            # what the chart counts as complete
sprint = 41 AND status CHANGED AFTER -14d         # scope and status churn inside the sprint
sprint = 41 AND created > -14d                    # work added after the sprint started

# Velocity is a history; read the last three sprints together with scope
Sprint 41: committed 34, added 8, completed 30
Sprint 42: committed 31, added 2, completed 33
Sprint 43: committed 38, added 0, completed 30
plan next sprint at 30-33, and protect one slot for unplanned work""",
      'lang': "jql",
    },
    {
      'name': "Webhooks: events out of Jira",
      'body': r"""A webhook is Jira calling your endpoint when something changes, instead of your integration polling for changes it may miss or fetch twice. You register a URL and a set of events, optionally narrowed by a JQL filter so only matching items produce a call, and Jira posts a JSON body describing the event, the item, the user and, for updates, the changelog of fields that changed. Registration happens in the site administration interface for a site-wide hook, or through the app-facing REST endpoint for an installed app, which is the route that gives a programmatic registration a defined scope and a way to list and delete what it created.

Treat delivery as at-least-once and unordered. A retry after a slow response can arrive twice, a later event can arrive before an earlier one, and a burst of changes produces a burst of calls. So the handler should acknowledge quickly, do the work asynchronously, and be idempotent: key the processed event on the item key plus the changelog identifier or the event timestamp, store that key, and drop a repeat. Because the payload is a snapshot written with the acting user's permissions, a field may be absent rather than empty, and the authoritative state is always one API read away.

Failure mode and diagnosis: events stop arriving, or the same item is processed five times. Check the hook's enabled state and filter, the endpoint's response time and status code, and whether the receiving service silently dropped a payload it could not parse. Log the event identifier and the item key, never the full body with its user data. Verify the request really came from Jira at the network or app layer rather than trusting a header the sender can forge.

The mistake this prevents: using a webhook as a queue. It is a notification that something changed; the change itself is read from the API, which is what keeps the integration correct when a delivery is lost or reordered.""",
      'code': r"""# A registration, and the body a handler receives
POST /rest/api/3/webhook
{
  "url": "https://ops.example.com/hooks/jira",
  "webhooks": [
    { "events": ["jira:issue_updated"], "jqlFilter": "project = STORE AND status = Blocked" }
  ]
}

# Delivered body (trimmed to the fields a handler needs)
{
  "webhookEvent": "jira:issue_updated",
  "timestamp": 1767225600000,
  "issue": { "key": "STORE-411", "fields": { "status": { "name": "Blocked" } } },
  "changelog": { "id": "10421", "items": [{ "field": "status", "fromString": "In progress", "toString": "Blocked" }] },
  "user": { "accountId": "5b10ac8d82e05b22cc7d4ef5" }
}

# Handler contract: 200 fast, then work async; dedupe on key + changelog id
STORE-411 / 10421  -> first delivery, process
STORE-411 / 10421  -> repeat, drop
Then GET /rest/api/3/issue/STORE-411 to read the state the event described""",
      'lang': "json",
    },
    {
      'name': "Integrations: Confluence, Slack, and GitHub",
      'body': r"""Jira is rarely the only system in the loop, and each of the three common neighbours answers a different question. Confluence holds the reasoning: link a page from an item, or embed a live JQL result in a page with the Jira macro, so a requirement has one home and the item carries a link rather than a pasted copy. Slack holds the attention: a notification rule or an automation sends a message when an item is created, blocked or transitioned, and a pasted item link unfurls with its status, which is why a message can be read without opening Jira. GitHub holds the evidence: a branch name, commit message or pull request title that contains an item key links the work to the item through the development panel, and smart commits let a commit message add a comment, log time or transition the item.

A worked case: a bug is reported, an item is created by a form, an automation posts the key to the team channel, a branch named STORE-411-blocked-status is pushed, the pull request title carries the key, the development panel shows the link, and the merge posts a comment through a smart commit. Nothing is retyped, and the item has a record of the code that changed.

Failure mode and diagnosis: a link appears in Jira but not in the chat, or a smart commit changes a status the team did not expect. Check the app's installed state and the space's permissions, whether the key in the branch or message matches exactly (case matters in some integrations), and whether the automation that notifies has a working actor. Read the item's history to see who or what performed the transition. A development panel link proves a branch or pull request exists, not that anything deployed, so deployment evidence still comes from the pipeline.

The mistake this prevents: copying status into a document or a chat message by hand. A copied status is wrong the next day, and readers cannot tell which of the two is current.""",
      'code': r"""# Confluence: one home for the reasoning, one link from the item
Item STORE-411 description ends with:
  Design and edge cases: <Confluence page link>
Page embeds a live JQL macro:  project = STORE AND fixVersion = "2.4" ORDER BY rank

# Slack: a notification rule, not a hand-written message
Automation: trigger "issue transitioned to Blocked" -> action "send Slack message to #store-eng"
Message template: {{issue.key}} is blocked: {{issue.summary}} {{issue.url}}

# GitHub: the key in the branch, the title, and the commit message
branch:   STORE-411-blocked-status
PR title: STORE-411 show blocked status on the account page
commit:   STORE-411 #comment added the stale-data test #time 45m

# The development panel proves a branch or PR exists; deployment evidence comes from CI""",
      'lang': "text",
    },
  ],
  'worked': [
    {
      'title': 'A work item is missing from the expected board',
      'problem': 'A tester can find the item in Jira search, but the team cannot see it on the board. The team is tempted to change the workflow or move the issue immediately.',
      'steps': [
        {
          'text': 'Confirm the key, space or project, work type, current status, assignee, and parent. Check whether the view is a backlog or active board section.',
          'code': r"""project = STORE AND key = STORE-42
# Search directly before changing the board
""",
          'lang': 'jql',
        },
        {
          'text': 'Inspect the board filter and sub-filter, status-to-column mapping, active custom filters, completion hiding, and filter sharing. Record the result before changing one setting.',
          'code': r"""Board filter: project = STORE AND statusCategory != Done
Visible columns: map every active status
Temporary check: clear custom filters and search the item key
""",
          'lang': 'text',
        },
        {
          'text': 'Identify company-managed versus team-managed configuration. Verify permissions and whether the item is still in the backlog before moving it.',
          'code': 'Check: space type, board admin, browse permission, backlog section',
          'lang': 'text',
        },
        {
          'text': 'Change only the cause you found, then retest the same key and a known item that should remain hidden.',
          'code': r"""Expected: STORE-42 appears on the intended view
Guard: unrelated space and completed items stay excluded
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A sprint plan no longer supports the product goal',
      'problem': 'A team has selected many tasks, but a new support signal shows the original user problem has changed. The sprint is already in progress.',
      'steps': [
        {
          'text': 'State the user outcome and what evidence changed. Separate the Sprint Goal from the exact task list.',
          'code': r"""Outcome: shoppers can tell whether an order status is stale
New evidence: source events omit update time for one carrier
""",
          'lang': 'text',
        },
        {
          'text': 'Ask the Product Owner and Developers which work still supports the goal and whether a smaller slice can preserve it.',
          'code': r"""Keep: truthful delayed-state message
Defer: styling polish unrelated to stale data
Test: missing timestamp acceptance example
""",
          'lang': 'text',
        },
        {
          'text': "Update the Sprint Backlog and record a tradeoff rather than silently adding scope. If the goal is no longer valid, use the framework's cancellation path.",
          'code': r"""Decision: protect goal with narrower scope
Owner: name who confirms the source contract
""",
          'lang': 'text',
        },
        {
          'text': 'Review the shipped slice with stakeholders and capture the evidence that should change the next backlog order.',
          'code': r"""Check: users understand age and next action
Follow-up: monitor support questions
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'An automation rule is not updating the intended items',
      'problem': 'The team created an automation to assign a reviewer after a status change. The audit view shows rule runs, but some items remain unassigned.',
      'steps': [
        {
          'text': 'Open one affected run and confirm the trigger, matched item, branch, condition, and smart-value result.',
          'code': r"""Audit sample: item key, trigger time, branch result, action result
Do not copy tokens or private customer details into a debugging comment
""",
          'lang': 'text',
        },
        {
          'text': "Check the rule actor's access and whether the field is available for this work type. A successful trigger does not prove the action was allowed.",
          'code': r"""Check: actor can edit item
Check: reviewer field is on this item type
Check: field context includes this space
""",
          'lang': 'text',
        },
        {
          'text': 'Test a guarded version on one sample item. Make the action idempotent and avoid self-trigger loops.',
          'code': r"""If reviewer is empty, set reviewer
Else, leave the existing value unchanged
""",
          'lang': 'text',
        },
        {
          'text': 'Re-enable only after the sample is correct and the audit log shows one intended action per event.',
          'code': r"""Acceptance: one event -> one valid reviewer update
Monitor: repeated runs and permission failures
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A Jira API sync misses records after the first page',
      'problem': 'A reporting integration imports Jira work but its count is lower than the expected search result. It stops after a single response and has no checkpoint.',
      'steps': [
        {
          'text': 'Capture the endpoint, JQL, permissions, selected fields, returned count, and continuation value. Do not assume every Jira endpoint paginates the same way.',
          'code': r"""GET /rest/api/3/search/jql
Request: jql, maxResults, fields
Inspect: nextPageToken or endpoint-specific paging response
""",
          'lang': 'text',
        },
        {
          'text': 'Follow each page until the endpoint reports no continuation. Store a checkpoint only after each page is parsed successfully.',
          'code': r"""for page in pages:
    validate_response(page)
    persist_records(page)
    checkpoint(page.nextPageToken)
""",
          'lang': 'python',
        },
        {
          'text': 'Compare unique keys and a total count against a direct Jira search using the same user and JQL.',
          'code': r"""Expected: each returned key appears once
Check: issue-level security and saved-filter scope
""",
          'lang': 'text',
        },
        {
          'text': 'Test the sync with a deliberately interrupted page and resume it without dropping or duplicating records.',
          'code': r"""Stop after page 1
Resume from saved continuation
Verify final unique-key count
""",
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Treating the board as the workflow',
      'wrong': 'Add a board column and assume every work item now has that status.',
      'right': 'Update the actual workflow and map the intended statuses into board columns separately.',
      'why': 'A board is a filtered visual view. Statuses and transitions live in the workflow. Detect the mismatch by checking the item status and column mapping, then test both the normal transition and a restricted transition with a sample account.',
    },
    {
      'title': 'Using broad JQL that accidentally leaks or hides work',
      'wrong': 'Save an organization-wide filter without a space or project boundary.',
      'right': 'Scope the query, review the filter sharing settings, and validate expected keys before exposing the board.',
      'why': "JQL can be syntactically valid while selecting unintended records. A filter's share permissions are separate from the board link. Catch it by checking the exact saved filter, its result set, and a least-privilege viewer account.",
    },
    {
      'title': 'Creating a new status for every handoff',
      'wrong': "Add separate workflow states for each person's queue or review habit.",
      'right': 'Use a shared status only when it changes what the team can decide or what the workflow allows.',
      'why': 'Too many statuses make dashboards and automation harder to compare and maintain. Look for states with the same entry, exit, and policy, then simplify only after checking reports and automations that refer to them.',
    },
    {
      'title': 'Automating a decision without an owner or guard',
      'wrong': 'Run a rule across every item and update the field whenever any edit occurs.',
      'right': 'Limit the trigger, name the rule actor, add an idempotent guard, and read the audit log after a test.',
      'why': 'A rule can repeat, overwrite useful state, or fail on permissions while appearing to be configured. Test one item, confirm run details, then monitor failures before increasing scope.',
    },
    {
      'title': 'Treating a Jira release record as deployment evidence',
      'wrong': 'Tell a stakeholder that a version is in production because its Jira release was marked released.',
      'right': "Link Jira's release view to the deployment system and verify the actual environment and artifact.",
      'why': 'Planning records and deployment systems answer different questions. Catch the gap with a release checklist that links each included item to an immutable build or deploy record.',
    },
  ],
  'interview': [
    {
      'q': 'What is the difference between a Jira board, a workflow, and a filter?',
      'a': 'A filter selects work items, a board displays the filtered set, and a workflow defines statuses and transitions. A board column maps selected statuses for a visual view. Diagnose a missing item by checking each layer separately.',
    },
    {
      'q': 'How do you decide whether to use Scrum or Kanban in Jira?',
      'a': "Start from the work's planning and flow needs. Scrum uses Sprints and the Scrum artifacts, while Kanban makes workflow visible, controls WIP, and uses flow measures. Jira supplies views, but the tool choice does not define the method.",
    },
    {
      'q': 'What is a Jira workflow transition?',
      'a': 'A transition moves a work item from one workflow status to another and can have conditions, validators, or actions. Explain which role can use it, what evidence is required, and where the result appears on a board.',
    },
    {
      'q': 'How would you debug JQL that returns an unexpected set?',
      'a': 'Check scope, field names, operators, quoting, and AND/OR grouping. Compare a direct search with a saved board filter, check permissions, and test a known set of keys before sharing it.',
    },
    {
      'q': 'Why can an issue be in Jira search but missing from a board?',
      'a': 'The board is a filtered view. Check its saved JQL and sub-filter, status mapping, active quick/custom filters, hidden completed items, backlog placement, and permissions.',
    },
    {
      'q': 'What makes an automation rule safe to enable broadly?',
      'a': 'A narrow trigger and condition, a known actor with the right permissions, an idempotent action, a test on representative items, and an audit-log check. Include a loop guard when actions can trigger the same rule.',
    },
    {
      'q': 'How do you design a JQL query for a team board?',
      'a': 'Use the smallest relevant scope, add the condition the team needs, order results only when it helps, and test the query against known items. Share the saved filter with the correct audience.',
    },
    {
      'q': 'How should a Jira integration handle search results?',
      'a': "Use an approved auth method and least-required scopes, request only needed fields, follow the endpoint's own pagination model, respect permissions, and checkpoint successful pages so retries are safe.",
    },
    {
      'q': 'How do Jira permissions affect a board or report?',
      'a': 'Visibility depends on site access, space permissions, saved-filter sharing, and any work-item security. Use a test account to verify intended allow and deny cases, rather than widening access to fix a symptom.',
    },
    {
      'q': 'How do you measure delivery without turning Jira metrics into quotas?',
      'a': 'Use the records and reports to support a team conversation about outcome, quality, blocked work, and flow. Treat estimates and throughput as context for planning, not individual performance scores.',
    },
  ],
  'practice': [
    {
      'task': 'Build a small Jira space with five work items, one lightweight workflow, and a board that shows only the active scope.',
      'good': 'Every item has a clear type and acceptance example, each status transition has a reason, the board filter is readable, and one item intentionally hidden by the filter can be diagnosed.',
    },
    {
      'task': 'Write and validate three JQL queries: active work, work assigned to you, and a release view.',
      'good': 'Queries have explicit scope, AND/OR clauses are unambiguous, known keys match expectations, and the saved-filter audience is checked.',
    },
    {
      'task': 'Create a guarded automation rule and a small read-only REST search integration in a test tenant.',
      'good': 'The rule passes a sample test once, the audit log is checked, API credentials are not in source, pagination completes, and the integration reads a known set of items.',
    },
  ],
  'next': [
    ('Jira Cloud spaces and teams', 'https://support.atlassian.com/jira-software-cloud/docs/lead-agile-projects-with-jira-software-cloud/'),
    ('Jira workflows', 'https://support.atlassian.com/jira-software-cloud/docs/what-are-jira-workflows/'),
    ('JQL fields', 'https://support.atlassian.com/jira-software-cloud/docs/jql-fields/'),
    ('JQL board filter examples', 'https://support.atlassian.com/jira-software-cloud/docs/example-jql-queries-for-board-filters/'),
    ('Jira automation', 'https://support.atlassian.com/cloud-automation/docs/jira-cloud-automation/'),
    ('Jira REST API v3', 'https://developer.atlassian.com/cloud/jira/platform/rest/v3/intro/'),
    ('Scrum Guide, 2020', 'https://scrumguides.org/scrum-guide.html'),
    ('Kanban Guide, May 2025', 'https://kanbanguides.org/the-kanban-guide/'),
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: commerce feature delivery',
    'context': 'This is an illustrative teaching case, not a report about a named retailer. A product team is changing the account page so shoppers can see whether an order update is delayed. Work touches the request, API contract, user interface, support language, and deploy signal. Jira is used to coordinate work, while the order system and deployment pipeline remain the sources of truth for their own data.',
    'flow': [
      {
        'step': 'Record the customer outcome and one observable acceptance example before splitting tasks.',
        'code': r"""Outcome: show a reliable order status and its age
Acceptance: missing timestamp displays an honest delayed state
""",
        'lang': 'text',
      },
      {
        'step': 'Link the feature items to one goal and include the API source contract as an explicit dependency.',
        'code': r"""Epic: order status self-service
Story: account view shows status age
Task: add stale-state test
Link: UI depends on source timestamp contract
""",
        'lang': 'text',
      },
      {
        'step': 'Use a small board filter and map the active statuses to columns the team understands.',
        'code': 'project = STORE AND statusCategory != Done ORDER BY Rank ASC',
        'lang': 'jql',
      },
      {
        'step': 'Review the working result and connect the release record to actual deploy evidence and follow-up metrics.',
        'code': r"""Release record: STORE-2026.12
Deploy evidence: link to pipeline artifact
Outcome check: stale-state rate and support questions
""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'The story is visible on the board but cannot transition to review.',
        'why': 'The workflow requires a field or role that the team did not include in its planning example.',
        'fix': 'Inspect the transition validator and actor permissions, then add the missing acceptance evidence or adjust the workflow only if the rule is unnecessary.',
      },
      {
        'what': 'A stakeholder sees the Jira release as proof that the feature reached production.',
        'why': 'The release planning record was confused with a deployment record.',
        'fix': 'Link the release to the pipeline artifact and verify the target environment before reporting completion.',
      },
      {
        'what': 'The board omits the task that carries the API dependency.',
        'why': 'The saved filter or status mapping does not include the item, or an active custom filter narrows the view.',
        'fix': 'Search the key directly, inspect the board JQL and mapping, then retest the same key with known expected inclusions.',
      },
    ],
    'question': 'What evidence shows that the new status view helps a shopper, and which system owns that evidence?',
  },
  {
    'title': 'Sector deployment pattern: support request flow',
    'context': 'This illustrative scenario describes a generic internal support team, not a named organization. The team receives access questions, account incidents, and small improvement requests. Jira helps make intake and waiting visible, but sensitive customer details should remain in approved systems and not be copied into a broadly visible issue.',
    'flow': [
      {
        'step': 'Define request types, entry fields, and what information must not appear in a broad queue.',
        'code': r"""Request: category, impact, safe reference ID, next owner
Do not paste tokens or full payment details
""",
        'lang': 'text',
      },
      {
        'step': 'Use a visible workflow with one explicit start point, review point, and completion rule.',
        'code': r"""New -> Triage -> In progress -> Review -> Complete
Blocked: keep status, record owner and next check
""",
        'lang': 'text',
      },
      {
        'step': "Make the board filter and access model match the team's real audience.",
        'code': r"""Filter: project = HELP AND statusCategory != Done
Check: filter sharing, browse permission, item security
""",
        'lang': 'text',
      },
      {
        'step': 'Review work age and blocked reasons with the team, then change one intake policy at a time.',
        'code': r"""Measure: oldest open work and repeat blockers
Decision: clarify intake fields or rebalance capacity
""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'The queue looks empty for a new team member.',
        'why': 'They can open Jira but do not have the same space, filter, or restricted-item access as the owner.',
        'fix': 'Test with their account and add only the needed role or filter share. Do not make all work public to solve a single access case.',
      },
      {
        'what': 'An automation reassigns a ticket repeatedly.',
        'why': 'The action re-triggers the rule and has no guard for an already assigned item.',
        'fix': 'Add a condition that checks the current value, confirm the rule actor, and test one event with the audit log before enabling it for the queue.',
      },
      {
        'what': 'The issue contains sensitive data copied from another system.',
        'why': 'The intake form encouraged free-text detail without a safe-data policy.',
        'fix': 'Replace sensitive values with an approved reference, restrict or remove the copy, and update the intake guidance with a clear example.',
      },
    ],
    'question': 'Which fields help route a request while keeping its sensitive details in the system that owns them?',
  },
]

PROJECTS = [
  {
    'title': 'Design a small Jira workflow and board',
    'brief': 'Model a small product feature from request to review, with a board view that reflects a real team decision rather than a copied process template.',
    'time': 'One weekend',
    'stack': 'Jira Cloud test space, a six-item sample backlog, one saved JQL filter, a short test checklist',
    'steps': [
      {
        'text': 'Write one outcome and define three work types only if their fields or transition rules differ.',
        'code': r"""Outcome: explain delayed order updates
Types: story, task, bug
""",
        'lang': 'text',
      },
      {
        'text': 'Draw a short workflow and map its statuses to board columns. Explain each transition.',
        'code': 'Backlog -> Ready -> In progress -> Review -> Done',
        'lang': 'text',
      },
      {
        'text': 'Create a scoped board filter and verify one included and one excluded issue key.',
        'code': 'project = STORE AND statusCategory != Done ORDER BY Rank ASC',
        'lang': 'jql',
      },
      {
        'text': 'Test the board with a second account and a missing required field.',
        'code': 'Record expected permissions and blocked transition behavior',
        'lang': 'text',
      },
    ],
    'done': [
      'The workflow has a reason for every status and transition.',
      'The board filter returns the expected test keys.',
      'A second account confirms the access boundary.',
      'A note explains how to diagnose an item missing from the board.',
    ],
    'learn': "A useful Jira setup follows a team's decisions. A board is only a view, and it should not be asked to replace a workflow, permission review, or deployment record.",
  },
  {
    'title': 'Build an automation rule with an audit trail',
    'brief': 'Automate a narrow reviewer assignment without creating loops or overwriting an existing owner. Use only test items and a test Jira space.',
    'time': 'A weekend',
    'stack': 'Jira Cloud automation, test work items, a short rule test matrix',
    'steps': [
      {
        'text': 'State the rule trigger and its business boundary.',
        'code': r"""Trigger: transition to Review
Boundary: project = STORE and label = customer-change
""",
        'lang': 'text',
      },
      {
        'text': 'Add a guard and use a named actor with only the needed permission.',
        'code': r"""If reviewer is empty, assign reviewer
If already assigned, skip action
""",
        'lang': 'text',
      },
      {
        'text': 'Run the rule manually on a sample, then inspect the audit record and the item history.',
        'code': 'Check: one expected action, no loop, no permission error',
        'lang': 'text',
      },
      {
        'text': 'Document the disable path and who owns the rule when its author leaves.',
        'code': r"""Owner: team role
Disable condition: unexpected repeats or broadened scope
""",
        'lang': 'text',
      },
    ],
    'done': [
      'The rule is limited to the intended work type and project.',
      'Repeated test execution does not overwrite a nonempty field.',
      'The audit log explains a successful and a skipped run.',
      'A named role can maintain or disable the rule.',
    ],
    'learn': 'Automation inherits permissions and execution identity. Treat rule behavior as production code with tests, logs, ownership, and a rollback path.',
  },
  {
    'title': 'Create a read-only Jira reporting sync',
    'brief': 'Build a small integration that reads a scoped set of Jira work items, follows the endpoint pagination contract, and reports missing permissions without logging secrets.',
    'time': 'One week',
    'stack': 'Python, Jira Cloud REST API v3, environment-based OAuth token, JSON fixture tests',
    'steps': [
      {
        'text': 'Choose a narrow JQL query and the exact fields the report needs.',
        'code': r"""project = STORE AND statusCategory != Done
Fields: key, summary, status, assignee, updated
""",
        'lang': 'jql',
      },
      {
        'text': 'Call the documented search endpoint with an approved auth method and parse its continuation token.',
        'code': r"""GET /rest/api/3/search/jql
Keep the bearer token in an environment variable
""",
        'lang': 'text',
      },
      {
        'text': 'Persist each page with a checkpoint and retry only when safe.',
        'code': r"""validate -> write records -> save continuation
Never advance the checkpoint before the write succeeds
""",
        'lang': 'text',
      },
      {
        'text': 'Compare a known small result against Jira search as the same authorized user.',
        'code': r"""Check total unique keys and one restricted item
Do not export fields the report does not use
""",
        'lang': 'text',
      },
    ],
    'done': [
      'The token never appears in source code or logs.',
      "The integration follows the endpoint's pagination fields.",
      'A missing permission returns a useful diagnostic.',
      'A restart does not skip or duplicate a page.',
    ],
    'learn': 'A reporting integration is governed by the same visibility and ownership rules as the UI. Narrow scopes and checkpoints make its output explainable.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'practical',
  'fundamentals',
  'practical',
  'debugging',
  'practical',
  'system design',
  'debugging',
  'debugging',
  'fundamentals',
]

DIAGRAMS = {
  "concept": {
    'Workflows, statuses, and transitions': {
      "svg": chain([
          {
            't': 'Work item',
            's': 'has a type, owner, and acceptance example',
            'f': 'fails when the type splits one kind of work into duplicates',
          },
          {
            't': 'Workflow status',
            's': 'describes the current state',
            'f': 'fails when a state has no exit policy',
          },
          {
            't': 'Transition',
            's': 'moves work with conditions and permissions',
            'f': 'fails when the actor lacks required access',
          },
          {
            't': 'Board filter',
            's': 'selects which items are in view',
            'f': 'fails when JQL excludes the expected key',
          },
          {
            't': 'Column mapping',
            's': 'groups statuses for the team',
            'f': 'fails when a status is not mapped or is hidden',
          },
        ]),
      "caption": 'A work item moves through an actual workflow; the board separately decides how those statuses are displayed.',
      "steps": steps(*(('Work item', 'The item records a piece of work and its current fields.', 'Type and scope let filters select the intended work.', 'Similar requests in different types fragment reports.'), ('Workflow status', 'Status reflects a lifecycle state in the workflow.', 'The workflow decides which transitions can be taken.', 'A board column does not create a status.'), ('Transition', 'A transition can require a field, role, or validation.', 'A successful transition updates the actual work item.', 'Permission failures can look like a missing button.'), ('Board filter', 'A saved JQL filter decides which items appear on the board.', 'Test the key in search as the same viewer.', 'A valid query may still exclude the work.'), ('Column mapping', 'Board columns map selected workflow statuses into a visual view.', 'The team uses the view to inspect current work.', 'Unmapped states or hidden filters cause the board to look incomplete.'))),
    },
    'JQL, saved filters, and precise search': {
      "svg": chain([
          {
            't': 'Search intent',
            's': 'define the team question',
            'f': 'fails when the question has no boundary',
          },
          {
            't': 'JQL clause',
            's': 'fields, operators, values, and functions',
            'f': 'fails when AND/OR grouping changes scope',
          },
          {
            't': 'Known result',
            's': 'test representative item keys',
            'f': 'fails when the query matches a surprising set',
          },
          {
            't': 'Saved filter',
            's': 'stores a reusable search',
            'f': 'fails when sharing or ownership is wrong',
          },
          {
            't': 'Board view',
            's': 'adds columns and visual settings',
            'f': 'fails when permissions or mappings hide records',
          },
        ]),
      "caption": 'A scoped query becomes a shared filter and then a board view, subject to each viewer’s permissions.',
      "steps": steps(*(('Search intent', 'Say what work the team needs to see and why.', 'The scope determines which spaces or projects to search.', 'A broad query can expose or mix unrelated work.'), ('JQL clause', 'Compose one condition at a time and add ordering last.', 'A valid clause selects matching work items.', 'Incorrect parentheses change the intended logic.'), ('Known result', 'Test known-in and known-out keys.', 'This confirms the query represents the intended cohort.', 'Syntax success alone does not prove correct meaning.'), ('Saved filter', 'Save and share with the minimum required audience.', 'The board can reuse the filter as its source.', 'Filter ownership can make a view disappear when its owner leaves.'), ('Board view', 'Configure columns and optional custom filters.', 'View settings adapt the selected work to a workflow view.', 'A second filter layer can hide an item that JQL returns.'))),
    },
  },
}

VIDEOS = {
  'Jira spaces, work items, and hierarchy': {
    'id': 'GPOWZSxEslU',
    'title': 'Jira Tutorial for Beginners : Learn Jira in 20 Minutes',
    'channel': 'Kevin Stratvert',
    'length': '19:34',
    'views': '509k',
    'why': "A beginner walkthrough of Jira's core tracking ideas. Use it to recognize the interface, then verify current terminology against your site because Atlassian is changing some labels.",
  },
  'Boards, backlogs, and sprint planning': {
    'id': '9FmUFkkaXSI',
    'title': 'Jira Boards Tutorial: Columns, Settings & Swimlanes Explained',
    'channel': 'RCV Academy',
    'length': '10:17',
    'views': '430',
    'why': 'A focused explanation of boards, columns, and swimlanes. Use a known work item to compare what the filter selects with how the board displays it.',
  },
  'Workflows, statuses, and transitions': {
    'id': 'kZCkPl7ciQQ',
    'title': 'Jira Administration for Cloud - Workflow Management - Module 11',
    'channel': 'NetSoft College of Technology',
    'length': '16:50',
    'views': '17',
    'why': 'A cloud workflow administration lesson. Confirm each transition and permission against your instance before copying a configuration.',
  },
  'JQL, saved filters, and precise search': {
    'id': 'WlDhr4b2FFE',
    'title': 'JIRA Query Language - JQL beginner guide | Jira Guides',
    'channel': 'void-dot-admin',
    'length': '17:16',
    'views': '430',
    'why': 'A JQL introduction with search examples. Pair it with current Jira field documentation and test both expected matches and exclusions.',
  },
  'Versions, components, and release coordination': {
    'id': 'RrWQERpaZMQ',
    'title': 'How To Use Releases In Jira [Step By Step Guide 2026]',
    'channel': 'Tutorials With Charles',
    'length': '3:40',
    'views': '59',
    'why': "A short release-version walkthrough. Treat release planning as separate from deployment and check your team's own release process.",
  },
  'Permissions, roles, and work-item security': {
    'id': 'P1UZpurnNHE',
    'title': 'Jira Admin for Cloud (ACP-120) ep3 | Access, Permissions & Security Part 2',
    'channel': 'Hean Tech',
    'length': '1:01:34',
    'views': '362',
    'why': 'A longer permissions lesson for Jira Cloud. Use it to frame access troubleshooting, then verify controls on your plan and instance.',
  },
  'Automation rules, actors, and audit logs': {
    'id': 'cEI_lSgOVus',
    'title': 'Jira Automation Tutorial for Beginners in 2027 | Reduce Manual Work',
    'channel': 'GRYD․IO',
    'length': '13:58',
    'views': '4.6k',
    'why': 'A practical automation example. Test the trigger, actor permissions, rule scope, and duplicate behavior in a safe project first.',
  },
  'Jira REST APIs, integrations, and reporting': {
    'id': 'yRglBW7YnjA',
    'title': 'JIRA CLOUD REST API + Node.js TUTORIAL - Create, Read, Update, Delete Issues and Projects',
    'channel': 'Horea Porutiu',
    'length': '11:08',
    'views': '14k',
    'why': "A Node.js REST API demonstration. Confirm current endpoint and pagination details in Atlassian's Jira Cloud REST documentation before adapting it.",
  },
}
