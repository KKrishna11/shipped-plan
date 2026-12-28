from diagrams import chain, steps

PAGE = {
  'title': 'Confluence',
  'standfirst': 'Confluence is a shared workspace for pages, live collaboration, and team knowledge. Learn how to choose the right content form, organize it so people can find and trust it, manage access safely, and keep useful documentation connected to the work it supports.',
  'what': {
    'plain': 'Confluence is a collaborative workspace organized around spaces and content. Teams use pages for structured information that changes over time, live docs for real-time co-editing, and blog posts for timely updates. Pages can have parents and children, labels, links, files, templates, and version history. Access is controlled at multiple levels, and a page can also connect to Jira work. The product is useful when a team needs to preserve decisions and procedures beyond a meeting or chat. It is not automatically a reliable knowledge base just because it contains many pages.',
    'picture': "A service team maintains an incident runbook in a space for platform operations. A page owner updates it after an incident, adds labels that match the team's vocabulary, and links the page to the Jira follow-up work. A new on-call engineer finds the runbook through search and confirms it is current before using it. The value depends on clear ownership, permission boundaries, a useful page shape, and a review path.",
    'aside': "Choose the content form for the reader's need, then make its owner, audience, and next review visible.",
  },
  'why': {
    'problem': 'Important decisions otherwise disappear into chat, personal notes, ticket comments, and meetings. A shared documentation space helps people see context, reuse known procedures, and understand how an idea changed over time.',
    'before': 'A team can answer the same question repeatedly or make a decision without recording who owns it. Email and chat can preserve a conversation, but they do not automatically create a navigable, maintained reference. Confluence adds structure and collaboration features, but the space still needs an information design and a maintenance habit. Poorly organized pages can be as difficult to use as scattered notes.',
    'aside': 'A helpful page answers one reader question, states its limits, and points to the next action or source of truth.',
  },
  'concepts': [
    {
      'name': 'Spaces, audiences, and information architecture',
      'body': r"""A space is a container for a team, product, program, or knowledge area. A good space has an audience, a purpose, an owner, and a simple path to its most-used content. Pages can be arranged in a parent-child tree, but a tree should reflect how readers search for information rather than mirror every org chart. A small number of spaces with clear access rules can be easier to maintain than a space for every short-lived project. Start from questions readers ask: what is this service, how do I operate it, where is the release process, and who owns a decision? Give the space a useful home page and keep the first level shallow enough to scan. Use labels for cross-cutting themes that do not fit one parent path.

Failure mode and diagnosis: a page exists but new teammates do not know where to find it. Ask a reader who did not create the page to locate it using the space home, page tree, and search. If they choose different words than the author used, fix the title, summary, or labels. A tree with several duplicate branches often signals unclear audience boundaries or missing ownership. Before splitting a space, compare its user groups, permission needs, and maintenance owners. Do not create a new space only because a page has a different topic; create one when the audience, governance, or access boundary is meaningfully different. Make the owner and purpose visible on the space overview.

Give each space a one-sentence charter that distinguishes it from neighboring spaces. State who can maintain the home page, who answers questions about its content, and where archived work should go. If two spaces share most readers and permissions, use a page tree or labels instead of duplicating ownership. If their access boundaries differ, separate them deliberately and test the boundary. A home page should contain routes to common tasks and owners, not just a welcome banner. When a page tree grows, observe where readers stop and reorganize the most-used path before making a large move.
""",
      'code': r"""Space: Platform Operations
Purpose: run and improve shared service infrastructure
Audience: service owners and on-call engineers
Home sections: services, runbooks, incidents, release notes
Owners: named team role and backup
Review rule: check critical runbooks after a material change
""",
      'lang': 'text',
    },
    {
      'name': 'Pages, live docs, and blog posts',
      'body': r"""Confluence offers different content forms for different jobs. A page is a good fit for structured material that should be published, revised, and retained with version history. A live doc supports real-time collaboration where edits become visible without the same publish step. A blog post fits a timely announcement or update. Choose based on how readers will use the content and how much control its publication needs. A draft can collect feedback before publishing a page. If the page is an operational runbook, publish only after checking the procedure, owner, links, and access. If the document is a fast brainstorming surface, live editing can reduce friction, but a stable policy may need a reviewed page instead.

Failure mode and diagnosis: users rely on an unfinished note as if it were an approved procedure. Check whether the content is a draft, live doc, published page, or blog post, and make its state obvious. For an important process, identify who may edit, who reviews a change, and where the authoritative published version lives. A page's version history can show what changed, but it cannot decide whether the change is correct. If a team converts content between forms, verify whether the owner, permissions, links, and audience remain appropriate. Do not confuse a live editing surface with a reviewed page or assume a blog announcement is a durable reference. Keep the canonical page linked from a space or product home.

For content that changes quickly, add a short state label such as draft, current, or retired only when the team has a clear definition for each state. A draft can collect comments, but a review owner should decide when the page is ready to publish. Live docs are suited for simultaneous editing; after a decision emerges, write the durable outcome where later readers will find it. Blog posts are useful for dated announcements, but a lasting procedure should be linked from a page. Put the relevant context on the page itself so a reader does not have to interpret an old announcement without knowing what is still true.
""",
      'code': r"""Content decision:
- Brainstorming with several editors now: live doc
- Runbook that needs review and history: page
- Short dated service announcement: blog post
After a live collaboration, publish or summarize the durable decision in the page that owns it.
""",
      'lang': 'text',
    },
    {
      'name': 'Page trees, labels, and findability',
      'body': r"""A page tree provides a path through related content. Use parent pages as navigation hubs and child pages for focused topics. Keep names specific enough to distinguish an overview, a procedure, and a decision record. Labels help group pages, live docs, or attachments across the tree, and a template can add a standard label to newly created content. Search works best when titles and text use words readers will actually search for. A short introduction can state what the page covers, who it is for, and what is intentionally excluded. Link to related material rather than copying an entire policy into many pages. A copied procedure often becomes stale in one location and correct in another.

Failure mode and diagnosis: search returns several near-duplicate pages and a reader cannot tell which one to use. Compare the title, owner, modification history, labels, and incoming links. Pick a canonical page, update the alternatives with a pointer or archive them after checking their child pages and permissions. Labels should be consistent, not a pile of synonyms that nobody remembers. Use a small controlled vocabulary when cross-space search depends on labels. Before moving a page, inspect links and child relationships. After a structural change, ask a reader to find the important task again without the page URL. If they can only reach it through a saved browser link, the information architecture still needs work.

A page tree can provide a first route, while labels help cross-link topics that belong under different parents. Choose a small label vocabulary and explain it to page authors. Avoid turning labels into a second unowned taxonomy. For each high-traffic page, record a few search phrases that a reader might use and ensure the title or introduction contains them naturally. Track incoming links before changing a title or moving a page. If an old page is still referenced, add a redirecting note or update its incoming references before archiving it.
""",
      'code': r"""Example page labels:
service:payments
content:runbook
status:reviewed
Use labels that answer a search or governance question.
Avoid labels such as: misc, important, new-new, use-this-one
""",
      'lang': 'text',
    },
    {
      'name': 'Templates, page patterns, and useful standards',
      'body': r"""A template is a starting structure for content that repeats a real job. It can prompt a writer for a title, purpose, audience, owner, steps, escalation path, and review date. A template should not turn every page into the same long form. Keep required fields to the information a reader or reviewer needs, and remove sections that consistently stay empty. Use consistent headings so readers know where to find prerequisites, steps, verification, and recovery. If labels are added to a template, new content can inherit them, so choose those labels carefully. Review changes to shared templates because they affect future pages and can change the way teams classify their content.

Failure mode and diagnosis: a team has hundreds of pages created from a template but no one trusts them. Sample pages and see which sections are useful, which are blank, and whether writers can distinguish current process from a placeholder. Interview a few readers about the question they needed answered. Improve the template and update the space guidance, but do not mass-edit pages until you know the change is safe. For technical documentation, separate learning content, task procedures, reference facts, and explanatory context. That helps a user choose a format instead of scanning one giant document for everything. A template should enable good judgment, not replace review by the right owner.

Use template fields that prompt the author to capture details a reader will need later: audience, purpose, prerequisites, steps, expected results, failure recovery, owner, and source of truth. Not every page needs every section. Use example text that teaches the expected level of detail without leaving fake instructions in the published page. If a template applies labels automatically, check whether those labels remain correct for every use. Version a major template change with an explanation and pilot it with one team. When converting existing pages, compare a sample before applying a bulk transformation.
""",
      'code': r"""Runbook template:
Purpose and audience
Prerequisites and access
Detection signals
Steps with expected result after each step
Escalation and rollback
Owner and last reviewed
Remove the rollback section only when the procedure truly has no safe recovery action.
""",
      'lang': 'text',
    },
    {
      'name': 'Version history, review, and ownership',
      'body': r"""A published page's version history helps a reader see how content changed, compare versions, and restore an earlier version when a change was wrong. That is valuable for procedures, product decisions, and technical references. Give important pages an owner who can decide when a review is needed, and name the event that should trigger a review, such as a service migration or a release that changes a workflow. Do not set review dates nobody can meet. Record the source of a fact and whether it is a temporary estimate or a durable rule. Use a page status or review note carefully so an outdated procedure does not look approved merely because it is published.

Failure mode and diagnosis: an engineer follows a procedure that was correct before a recent deployment. Compare the page's last update with the deployment or incident history and identify which step changed. Review the old and new page versions, then confirm the repair with the system owner. A version history is not a substitute for an operational change log. If the page has no owner, ask the team that owns the service to claim it or archive it only after checking incoming links and inherited access. Test a restored version with the current system, because old content may no longer match the present interface or permissions. Capture the review decision in a brief note.

Version history helps with review and recovery but is not a substitute for a change rationale. Add a short change note for a meaningful update and link it to the incident, release, or decision that caused it. When comparing versions, check tables, embedded links, macros, and screenshots as well as prose. Restoring an older version can undo a newer fix or leave an obsolete procedure in place. After restore, ask a service owner to verify the current interface and permissions. For policies, maintain a review trigger based on a real change rather than an arbitrary date nobody owns.
""",
      'code': r"""Review record:
Page: account-status runbook
Owner: service team role
Trigger: any change to status-source contract
Reviewed against: deployed API behavior and a test account
Decision: keep, revise, or retire with a reason
""",
      'lang': 'text',
    },
    {
      'name': 'Permissions, restrictions, and safe sharing',
      'body': r"""Confluence access can be controlled at global, space, and content levels. The exact role-based permission interface may depend on whether a site has enabled the newer roles model; if a setting is not visible, follow the site's current administration path rather than assuming the feature is missing. A viewer who cannot open a page may lack space access even when the page has no restriction. A page restriction can narrow access, but it should not be used as a substitute for an intentional space-level audience. Before sharing a link, decide who should be able to see the page and whether attachments, linked content, and child pages have the same boundary. For sensitive procedures, avoid copying secrets or personal data into the page.

Failure mode and diagnosis: a reader can open a parent page but not a child, or an archived page becomes visible to a wider group. Check global access, space roles, page restrictions, inherited permissions, and the audience of any linked file. Atlassian's current guidance notes that archiving can interact with inherited restrictions; set an explicit restriction before archiving if the parent context was the control. Restoring a deleted item can also affect inherited permissions and its old position in the tree. Use a second account to test the intended view and edit paths. Do not widen access merely to make a link work. If the audience changes, update the owner and the page's sharing policy before circulating the link.

A restriction is useful only when the content needs a smaller audience than the space. Before adding one, identify which roles need to read, comment, or edit and confirm the plan supports that configuration. A link to a restricted page does not make it visible to a teammate. For files and embedded links, check the destination's own permissions. Before archive, move, copy, or restore, inspect whether access was inherited from a parent. Test with an account that should be denied as well as one that should be allowed. Do not use public links for internal content unless the owner explicitly approves the audience.
""",
      'code': r"""Access test matrix:
Viewer: can read the intended runbook
Editor: can update page content but cannot change space roles
Owner: can review access and page lifecycle
Unaffiliated account: cannot read restricted content
Repeat after a page move, archive, or restore.
""",
      'lang': 'text',
    },
    {
      'name': 'Jira links, Smart Links, and decision context',
      'body': r"""Confluence pages and Jira work items can point to one another. A design page may link to the issue that implements a decision; an incident page may link to the follow-up work. Smart Links can render references in a richer view when the reader has access to the referenced item. Keep a concise explanation beside the link so the page is still useful when the embed cannot render or a viewer lacks permission. Link to the authoritative record rather than pasting a private ticket into many pages. A Jira work item can track an action, while Confluence preserves the reasoning, procedure, or reference needed by a broader team. Decide which system owns each detail.

Failure mode and diagnosis: a reader sees a blank or inaccessible embedded item and cannot tell whether it is a permissions issue or a stale link. Open the target directly with the same account, verify the page or work item still exists, and check access at both levels. Keep a fallback summary and owner on the Confluence page. When work is complete, update or archive the documentation deliberately rather than deleting an audit trail. Avoid duplicate status tables copied from Jira unless there is a clear need and a freshness mechanism. An embed is a navigation aid, not proof that a linked decision is still current.

A linked Jira item is valuable when it keeps status and task assignment in Jira while the page preserves the reasoning or procedure. Include a short summary so the page still makes sense if the reader cannot open the item. If a Jira issue is renamed, moved, or restricted, verify the Smart Link and target permissions. Avoid copying a board table into a page unless there is an explicit freshness plan. For a project decision, show the question, evidence, decision owner, and links to the implementation and test; keep the current work state in the tracker.
""",
      'code': r"""Design decision page:
Decision: display source update time beside order status
Rationale: readers need to distinguish current from delayed data
Jira link: implementation story and test task
Owner: product service team
Check: link opens for the intended reader role
""",
      'lang': 'text',
    },
    {
      'name': 'Confluence REST API v2 and content automation',
      'body': r"""Confluence REST API v2 supports space and page operations for integrations. API results are permission-aware, and list operations use cursor-based pagination. A successful HTTP response does not prove that an integration retrieved every page or that a body format matches the next tool. Request only the page data the job needs, preserve the returned page ID and version, and do not overwrite a newer revision using stale content. An integration should use an approved authentication method and the required scopes, then respect user and space permissions. Do not put long-lived tokens into a page, macro, or client-side script.

Failure mode and diagnosis: an export or index job quietly misses content after its first response. Check the cursor and `hasMore` or `next` link, compare the result count with a known search, and identify whether inaccessible pages were intentionally filtered by permissions. For a write, read the current page version before updating and compare it after the call; handle a version conflict rather than forcing an overwrite. Keep body conversion explicit, such as storage format or Atlassian Document Format where supported, and test with a page containing links, tables, and macros. Maintain a repair log for content that cannot be converted. A page integration should be scoped to a clear use and should not export every page by default.

For API reads, record the authenticated identity, space IDs, page IDs, and versions so the index can be explained. Cursor pagination requires a loop that follows the next cursor and stops only when the API says there is no more data. Keep API body format explicit when a downstream parser expects storage markup or another supported representation. Treat a version conflict as a signal to reread, not a prompt to force the old body over the current page. A content export should have a defined audience, retention period, and deletion path, and should not fetch restricted content by using a more privileged account than the intended reader.
""",
      'code': r"""# Illustrative Confluence Cloud REST API v2 listing
curl --get "$CONFLUENCE_BASE_URL/wiki/api/v2/spaces" \
  -H "Authorization: Bearer $CONFLUENCE_ACCESS_TOKEN" \
  -H "Accept: application/json" \
  --data-urlencode 'limit=25'

# Follow the cursor or next link returned by the endpoint.
""",
      'lang': 'bash',
    },
  ],
  'worked': [
    {
      'title': 'An on-call page exists but nobody can find it',
      'problem': 'A new engineer searches for a service recovery step and sees several near-duplicate pages with similar titles.',
      'steps': [
        {
          'text': 'Ask a reader unfamiliar with the page to locate the procedure using the space home, tree, and search. Note the exact terms they try.',
          'code': r"""Reader query: restart payment-event consumer
Expected canonical page: payment-event runbook
""",
          'lang': 'text',
        },
        {
          'text': 'Compare titles, page owners, labels, modified dates, and incoming links. Select one authoritative page and mark the others as outdated or related.',
          'code': r"""Canonical: current operational steps
Duplicate: add a link to the canonical page, then archive only after checking access and children
""",
          'lang': 'text',
        },
        {
          'text': 'Add a short purpose statement and labels using words readers know. Keep copied procedures out of duplicate pages.',
          'code': r"""Purpose: recover event processing safely
Labels: service:payments, content:runbook
""",
          'lang': 'text',
        },
        {
          'text': 'Test findability with a second reader and confirm the owner knows when the procedure must be reviewed.',
          'code': r"""Check: reader finds page without a direct URL
Owner: team role
Review trigger: source contract changes
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A page was archived and the access boundary changed',
      'problem': 'A nested procedure was archived to clean up the tree, then a maintainer noticed it no longer inherits the same restriction from its parent.',
      'steps': [
        {
          'text': 'Confirm the page, its parent, and its current audience before restoring or moving it.',
          'code': 'Check: page ID, parent page, space, current restrictions, linked files',
          'lang': 'text',
        },
        {
          'text': 'Set an explicit view restriction if the content must remain limited, then test with an authorized and unauthorized account.',
          'code': r"""Allowed: service operators
Denied: general space viewers
Check page and attachments separately
""",
          'lang': 'text',
        },
        {
          'text': 'Restore the page into an appropriate tree location and verify its links and child pages.',
          'code': r"""Restore: correct space and parent
Verify: incoming links, child pages, labels, inherited access
""",
          'lang': 'text',
        },
        {
          'text': 'Record why the archive changed visibility and update the cleanup checklist for future moves.',
          'code': r"""Checklist: review inherited permissions before archive
Owner: space admin role
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A template produces pages that do not help readers',
      'problem': 'Every new project page starts with a long template, but most sections remain empty and teams skip the review fields.',
      'steps': [
        {
          'text': 'Sample pages created from the template and ask readers which sections support a decision or action.',
          'code': r"""Keep: purpose, owner, decision, next step
Question: which section changes a reader decision?
""",
          'lang': 'text',
        },
        {
          'text': 'Separate learning, task steps, reference, and explanatory context so the template has a clear reader job.',
          'code': r"""Tutorial: learn a skill
How-to: complete a task
Reference: exact fields and rules
Explanation: why the design works this way
""",
          'lang': 'text',
        },
        {
          'text': 'Remove empty sections and review default labels or statuses that every future page will inherit.',
          'code': r"""Template change: remove unused detail
Label check: remove stale or overly broad categories
""",
          'lang': 'text',
        },
        {
          'text': 'Pilot the new template with one team before editing old pages in bulk.',
          'code': r"""Pilot: one space, one content owner, two new pages
Decision: keep, adjust, or stop
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A content sync misses pages after its first API response',
      'problem': 'A reporting job creates an index of the first batch of Confluence pages but silently omits later pages.',
      'steps': [
        {
          'text': 'Check the page cursor and whether the sync account can access the space.',
          'code': r"""GET /wiki/api/v2/pages?space-id=123&limit=25
Inspect: Link next URL or cursor metadata
""",
          'lang': 'text',
        },
        {
          'text': 'Follow the documented cursor until the API reports no next page and record the last successful cursor.',
          'code': r"""fetch page -> validate -> save results -> store next cursor
Stop if response validation fails
""",
          'lang': 'text',
        },
        {
          'text': 'Compare the exported IDs with a small known set and report intentionally inaccessible pages separately.',
          'code': r"""Expected IDs: pages visible to the sync account
Do not treat denied pages as empty content
""",
          'lang': 'text',
        },
        {
          'text': 'For updates, read the current version and avoid overwriting a newer revision with an old export.',
          'code': r"""Current version: read before write
Conflict: preserve newer page and queue review
""",
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Treating a live doc like a reviewed knowledge page',
      'wrong': 'Put a stable operational procedure in a live collaboration doc and assume readers know when it is final.',
      'right': 'Use a page when publication state and version history matter; label drafts and move durable outcomes into the canonical page.',
      'why': 'Live docs are useful for real-time co-editing, while pages are suited to structured content published and updated over time. Check the content type, owner, publication state, and review evidence before someone relies on a procedure.',
    },
    {
      'title': 'Creating spaces to mirror every short-lived project',
      'wrong': 'Create a new space whenever a project starts, even when its audience and access rules are unchanged.',
      'right': 'Organize a small number of spaces around a durable audience, ownership model, or access boundary, and use page trees and labels for topics.',
      'why': 'Too many spaces fragment navigation and administration. Ask who will maintain the space after the project ends and whether its permissions differ. Archive a space only after checking links, children, and ownership.',
    },
    {
      'title': 'Assuming a page restriction replaces space access',
      'wrong': 'Add or remove a page restriction without checking the space role assigned to the viewer.',
      'right': 'Diagnose global, space, and content-level access separately with accounts that represent the intended audience.',
      'why': 'A page without a restriction may still be unavailable because the viewer lacks space permission. Some plans or sites may not have every restriction feature. Verify the actual instance and test both allowed and denied views.',
    },
    {
      'title': 'Archiving inherited content without checking its audience',
      'wrong': 'Archive a nested page because it looks old, without checking parent restrictions or child pages.',
      'right': 'Check inherited permissions, incoming links, child pages, and the intended audience before archive or move.',
      'why': 'Archiving can change which parent context governs access. Restoring from trash can also affect inherited permissions and tree location. Use an explicit restriction when needed and verify with a second account.',
    },
    {
      'title': 'Letting a template substitute for content ownership',
      'wrong': 'Add a review-date field to every page and treat the filled date as proof the information is correct.',
      'right': 'Name an owner, a real review trigger, and a way to confirm the content against the current system.',
      'why': 'Templates make structure repeatable but cannot validate a procedure. Sample completed pages, remove unused fields, and review high-risk steps against their source of truth.',
    },
  ],
  'interview': [
    {
      'q': 'When would you choose a Confluence page, live doc, or blog post?',
      'a': 'Use a page for structured material that should be published and maintained with version history, a live doc for real-time co-editing, and a blog post for a timely update. Choose the format based on the task and review needs of the intended reader.',
    },
    {
      'q': 'How do spaces and page trees work together?',
      'a': 'A space provides a purpose, audience, and access boundary. Parent and child pages provide a navigable path within it. Use labels for cross-cutting search rather than building an excessively deep or duplicated tree.',
    },
    {
      'q': 'How would you improve findability in a large space?',
      'a': 'Start with reader search terms, clear titles, concise summaries, useful labels, and a small number of navigation hubs. Identify duplicate pages and choose a canonical owner. Test with someone who did not create the content.',
    },
    {
      'q': 'What are the risks of using templates?',
      'a': 'A template can spread stale labels or unnecessary fields across many pages. Keep it small, tied to a real repeatable task, pilot changes, and verify that default labels, owners, and review prompts are useful.',
    },
    {
      'q': 'How would you investigate why someone cannot see a page?',
      'a': 'Check global permissions, the space role, page restrictions, and access to linked files. Use the same account to test the parent and child. Do not widen the audience until you know which boundary blocked access.',
    },
    {
      'q': 'What is the difference between archiving and deleting content?',
      'a': 'Archive removes content from the active tree while preserving a recovery path. Delete moves content to trash until it is purged. Before either action, check children, incoming links, inherited permissions, and the impact on readers.',
    },
    {
      'q': 'How do you keep a runbook trustworthy?',
      'a': 'Name an owner and a change-triggered review, explain expected results after each step, link to the service that owns operational facts, and test the procedure against the current system. A published status alone is not validation.',
    },
    {
      'q': 'How do labels help, and how can they hurt?',
      'a': 'Labels group pages and attachments across the tree. A small shared vocabulary helps search; synonyms, one-off labels, and labels inherited from a poor template create noise. Review a sample of results before standardizing labels.',
    },
    {
      'q': 'How would you sync Confluence pages to another system?',
      'a': 'Use the API with the correct authentication and scopes, respect permissions of the authenticated caller, follow cursor-based pagination, track page IDs and versions, and handle updates without overwriting a newer edit.',
    },
    {
      'q': 'How can Confluence connect to Jira without duplicating status?',
      'a': 'Link the page to the Jira item or use an appropriate Smart Link, but keep a short explanatory summary for readers who lack access. Let Jira own task state and Confluence own the durable decision or procedure.',
    },
  ],
  'practice': [
    {
      'task': 'Build a small support knowledge space with a home page, three runbooks, one decision log, labels, and named content owners.',
      'good': 'A new reader can find each page from the home or search, labels are consistent, access is tested with a second account, and each runbook names a review trigger.',
    },
    {
      'task': 'Take one messy page and separate its tutorial, procedure, reference, and explanation needs into focused pages.',
      'good': 'Each page has one reader goal, titles describe that goal, cross-links point to a canonical source, and the parent page gives a useful route through them.',
    },
    {
      'task': 'Prototype a read-only Confluence API index that handles permissions and cursor pagination.',
      'good': 'The job requests only needed fields, follows the next cursor, records page ID and version, distinguishes inaccessible pages from empty pages, and resumes after interruption.',
    },
  ],
  'next': [
    ('Create and manage written content', 'https://support.atlassian.com/confluence-cloud/docs/create-edit-and-publish-a-page/'),
    ('Confluence permissions and restrictions', 'https://support.atlassian.com/confluence-cloud/docs/what-are-confluence-cloud-permissions-and-restrictions/'),
    ('Space permissions and roles', 'https://support.atlassian.com/confluence-cloud/docs/what-are-space-permissions'),
    ('Use labels to organize content', 'https://support.atlassian.com/confluence-cloud/docs/use-labels-to-organize-your-content/'),
    ('Archive content safely', 'https://support.atlassian.com/confluence-cloud/docs/archive-pages/'),
    ('Confluence REST API v2', 'https://developer.atlassian.com/cloud/confluence/rest/v2/intro/'),
    ('Diataxis documentation framework', 'https://diataxis.fr/'),
    ('Google guide to organizing large docs', 'https://developers.google.com/tech-writing/two/large-docs'),
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: platform operations knowledge base',
    'context': 'This illustrative example describes a generic platform team with on-call engineers, not a named company. The team owns services that change over time and needs pages that help a new operator diagnose an alert, perform a safe action, and find the service owner. Confluence stores the runbook and review history; monitoring and incident systems remain authoritative for live state.',
    'flow': [
      {
        'step': 'Create a space home that explains which service teams and procedures belong there.',
        'code': r"""Home: service map, on-call entry point, escalation policy
Owner: platform team role
""",
        'lang': 'text',
      },
      {
        'step': 'Use a short runbook template with prerequisites, steps, expected output, and rollback.',
        'code': r"""Step: pause the consumer
Expected: queue growth stops
Rollback: resume after source health is confirmed
""",
        'lang': 'text',
      },
      {
        'step': 'Link the runbook to the monitoring dashboard and follow-up Jira work without copying secrets or incident data.',
        'code': r"""Link: monitoring view
Link: follow-up issue
Safe reference: incident ID, not a credential
""",
        'lang': 'text',
      },
      {
        'step': 'Review the page after a service change and test access and findability with a new operator.',
        'code': r"""Check: current interface matches steps
Check: intended readers can see page and attachments
""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'An on-call engineer follows an outdated recovery step.',
        'why': 'The page has no owner or change-triggered review, so a service change did not update the instructions.',
        'fix': 'Assign a service-owner role, add a review trigger to deployment work, and verify each expected result in a test environment.',
      },
      {
        'what': 'A restricted child runbook appears available after an archive move.',
        'why': 'The page inherited its access boundary from its parent, and the move changed that context.',
        'fix': 'Check inherited restrictions before moving or archiving, add an explicit restriction when needed, and test with an authorized and unauthorized account.',
      },
      {
        'what': 'Search returns three versions of the same procedure.',
        'why': 'Teams copied steps into incident notes and project pages instead of linking the canonical runbook.',
        'fix': 'Choose one owner, label it clearly, and replace duplicate procedures with a short link and context.',
      },
    ],
    'question': 'Which team owns the operational truth, and what event makes this page due for review?',
  },
  {
    'title': 'Sector deployment pattern: product launch decisions',
    'context': 'This illustrative scenario is a generic product organization preparing a customer-facing release. Teams need an overview of decisions, a place to collect feedback, and a durable record of what shipped. It does not assert any actual company process or legal requirement.',
    'flow': [
      {
        'step': 'Use a live collaboration doc to collect early ideas, then identify the decisions that must remain durable.',
        'code': r"""Working notes: customer problem and open questions
Decision owner: product role
""",
        'lang': 'text',
      },
      {
        'step': 'Publish a page with the decision, rationale, audience, and links to the Jira work that implements it.',
        'code': r"""Decision: change order status copy
Rationale: clarify delayed events
Jira: implementation and test items
""",
        'lang': 'text',
      },
      {
        'step': 'Apply labels that support navigation and confirm the page permissions match its intended readers.',
        'code': r"""Labels: product:orders, content:decision
Access: product and service owners
""",
        'lang': 'text',
      },
      {
        'step': 'After release, update the outcome and archive obsolete notes only after checking links and inherited access.',
        'code': r"""Result: user test and support signal
Old draft: archive after validating child content and audience
""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A live collaboration document is cited as final approval.',
        'why': 'The team never moved the decision into a published, owned record.',
        'fix': 'Publish a concise decision page with its owner and version history, and link the live doc only as working context.',
      },
      {
        'what': 'An old launch page is archived and the restricted audience changes.',
        'why': 'The page depended on inherited parent permissions that were not checked before archiving.',
        'fix': 'Set or verify content restrictions, inspect links and child pages, and test whether the archived page is visible to the intended group.',
      },
      {
        'what': 'A release page contains copied Jira status values that are out of date.',
        'why': 'The page became a second status database without a sync or owner.',
        'fix': 'Link to the Jira work, keep only the decision context in Confluence, and name which system owns each fact.',
      },
    ],
    'question': 'What should remain in the durable decision page, and what should stay live in Jira or the deployment system?',
  },
]

PROJECTS = [
  {
    'title': 'Build an on-call runbook set',
    'brief': 'Create three small runbooks for a fictional service and test that a new operator can find and follow each one safely.',
    'time': 'A weekend',
    'stack': 'Confluence test space, synthetic service data, an issue tracker for follow-ups',
    'steps': [
      {
        'text': 'Create a purpose-built space home with a service map and named owners.',
        'code': r"""Purpose: run common maintenance tasks
Audience: on-call and service owners
""",
        'lang': 'text',
      },
      {
        'text': 'Create one page for a normal operation, one for a known failure, and one decision record.',
        'code': 'Each step includes a check and expected result',
        'lang': 'text',
      },
      {
        'text': 'Add labels and links, then test findability with a reader who did not write the pages.',
        'code': r"""Search term: queue is growing
Expected result: one current runbook
""",
        'lang': 'text',
      },
      {
        'text': 'Verify restrictions and review triggers, then revise the page based on the test.',
        'code': r"""Access: correct reader and editor roles
Review: service contract or release change
""",
        'lang': 'text',
      },
    ],
    'done': [
      'A reader can find all three pages from the space home or search.',
      'Each runbook has prerequisites, expected results, and an escalation path.',
      'The intended reader and editor permissions are tested.',
      'Each page has a named owner and real review trigger.',
    ],
    'learn': 'Runbooks are useful when people can find them, trust their state, and verify the results of each step. A template alone cannot provide those guarantees.',
  },
  {
    'title': 'Create a product decision trail',
    'brief': 'Practice moving from a collaborative exploration note to a durable product decision, then connect the decision to work and the result.',
    'time': 'One week',
    'stack': 'Confluence, Jira test space, a small feedback log',
    'steps': [
      {
        'text': 'Collect a question and open assumptions in a live doc with the right collaborators.',
        'code': r"""Question: how should delayed order status appear?
Assumption: timestamp can be missing
""",
        'lang': 'text',
      },
      {
        'text': 'Publish a page with the decision, evidence, owner, and open follow-up.',
        'code': r"""Decision: show status age and a truthful delay message
Owner: product team role
""",
        'lang': 'text',
      },
      {
        'text': 'Link the Jira implementation and test items instead of copying their status.',
        'code': 'Jira: story, API contract, accessibility test',
        'lang': 'text',
      },
      {
        'text': 'Update the outcome after a test and preserve version history.',
        'code': r"""Result: test task completion and support feedback
Next decision: keep, revise, or stop
""",
        'lang': 'text',
      },
    ],
    'done': [
      'The live doc is clearly working context, not the final record.',
      'The page names a decision owner and the evidence used.',
      'Jira owns task status while Confluence preserves rationale.',
      'A follow-up outcome is recorded after the test.',
    ],
    'learn': 'A durable decision record keeps rationale and ownership near the work without becoming a second task tracker.',
  },
  {
    'title': 'Build a permission-aware Confluence page index',
    'brief': 'Prototype a read-only integration that indexes page metadata for an approved test user and handles pagination without exporting bodies it does not need.',
    'time': 'One week',
    'stack': 'Python, Confluence REST API v2, test space, local JSON store',
    'steps': [
      {
        'text': 'Request only the metadata needed for the index and use an approved scoped authentication method.',
        'code': 'Fields: page ID, title, space, version, labels, updated time',
        'lang': 'text',
      },
      {
        'text': 'Follow the cursor or next link on every page of results.',
        'code': 'fetch -> validate -> save -> follow next cursor',
        'lang': 'text',
      },
      {
        'text': 'Keep content denied to the caller distinct from content that is empty.',
        'code': r"""Denied: record access outcome, do not publish body
Empty: record only when a visible page has no indexed body
""",
        'lang': 'text',
      },
      {
        'text': 'Test restart behavior and compare known visible pages with a direct search.',
        'code': r"""Checkpoint: last completed cursor
Check: unique page IDs and versions
""",
        'lang': 'text',
      },
    ],
    'done': [
      'The integration requests only approved metadata fields.',
      'Cursor-based pagination retrieves every visible test page.',
      'A restart does not skip or duplicate page IDs.',
      'A permission error is not confused with an empty page.',
    ],
    'learn': 'A content index must respect source-system access rules. The reader identity and page version are part of the data contract.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'debugging',
  'debugging',
  'practical',
  'system design',
  'practical',
  'practical',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Page trees, labels, and findability': {
      "svg": chain([
          {
            't': 'Space purpose',
            's': 'sets audience and ownership',
            'f': 'fails when nobody knows who maintains it',
          },
          {
            't': 'Home page',
            's': 'gives a useful entry route',
            'f': 'fails when important links are buried',
          },
          {
            't': 'Parent page',
            's': 'groups focused child content',
            'f': 'fails when the tree mirrors an org chart only',
          },
          {
            't': 'Focused page',
            's': 'answers one reader question',
            'f': 'fails when title and scope are unclear',
          },
          {
            't': 'Labels and links',
            's': 'connect topics across paths',
            'f': 'fails when labels multiply or links go stale',
          },
        ]),
      "caption": 'Readers move from a space purpose to a page, while labels and links connect topics across the tree.',
      "steps": steps(*(('Space purpose', 'Define which audience and knowledge area belong here.', 'The home page can set expectations and ownership.', 'A space without an owner becomes stale.'), ('Home page', 'Offer a short route to frequent tasks and service owners.', 'Readers start from a clear point.', 'A decorative home page with no useful links sends people back to search.'), ('Parent page', 'Group child pages around a reader task or product area.', 'The tree helps browse related information.', 'An org chart can be a poor guide to a task.'), ('Focused page', 'Answer one question with scope, owner, and next action.', 'The title and summary make the page searchable.', 'A page with several unrelated jobs is hard to reuse.'), ('Labels and links', 'Use a small vocabulary for cross-tree topics.', 'Readers can search across parent paths.', 'Synonyms and duplicate pages make search results noisy.'))),
    },
    'Permissions, restrictions, and safe sharing': {
      "svg": chain([
          {
            't': 'Global access',
            's': 'controls who can use the site',
            'f': 'fails when app access is assumed',
          },
          {
            't': 'Space role',
            's': 'grants baseline actions in a space',
            'f': 'fails when the reader lacks space view access',
          },
          {
            't': 'Page restriction',
            's': 'narrows content audience where supported',
            'f': 'fails when the feature is unavailable or inherited context changes',
          },
          {
            't': 'Linked file',
            's': 'has its own audience and owner',
            'f': 'fails when its access differs from the page',
          },
          {
            't': 'Reader test',
            's': 'verifies allowed and denied paths',
            'f': 'fails when only the page author checks access',
          },
        ]),
      "caption": 'Global, space, and content permissions combine to determine what a reader can actually see.',
      "steps": steps(*(('Global access', 'Confirm the reader can use the Confluence site.', 'The user can reach spaces they are allowed to view.', 'A direct URL cannot grant site access.'), ('Space role', 'Check the role or legacy permission at the space level.', 'The reader can view or edit the space as intended.', 'Space access may be missing even when the page has no restriction.'), ('Page restriction', 'Use a page restriction only where a narrow audience is required.', 'Content is visible to the intended group.', 'The current plan and role model may change which controls are available.'), ('Linked file', 'Verify the page and its attachment share the intended audience.', 'Readers can use the linked material without opening access too widely.', 'A file or embed can have a separate permission boundary.'), ('Reader test', 'Use accounts that represent authorized and unauthorized readers.', 'The observed page matches the sharing decision.', 'Testing only as an admin hides real access failures.'))),
    },
  },
}

VIDEOS = {
  'Spaces, audiences, and information architecture': {
    'id': 'mLGtJqP6KSU',
    'title': 'How to create space and page in Confluence (Full Tutorial) (2026 Tutorial)',
    'channel': 'Easytorial',
    'length': '3:34',
    'views': '224',
    'why': 'A short space and page setup tour. Use the current site to confirm which layout and controls your Confluence plan exposes.',
  },
  'Pages, live docs, and blog posts': {
    'id': 'kaNPNbAT-as',
    'title': 'Getting Started in Confluence | Confluence | Atlassian',
    'channel': 'Atlassian',
    'length': '2:46',
    'views': '355k',
    'why': "Atlassian's introductory Confluence overview. Use it to orient yourself to pages, then check current editing behavior in your workspace.",
  },
  'Page trees, labels, and findability': {
    'id': 'IJmVM0D8Y-0',
    'title': 'Quick Search - Learn Atlassian Confluence #35',
    'channel': 'Seibert Group (English)',
    'length': '0:55',
    'views': '2.4k',
    'why': 'A quick search tip. Combine it with a sensible page title, small label vocabulary, and maintained page ownership.',
  },
  'Templates, page patterns, and useful standards': {
    'id': '1djpF2C_bmw',
    'title': 'How To Create Custom Templates In Confluence [Easy Setup]',
    'channel': 'SmartMoneyTutorials',
    'length': '2:50',
    'views': '504',
    'why': 'A custom template walkthrough. Test the template with a real reader task and remove fields that do not help the author or reader.',
  },
  'Version history, review, and ownership': {
    'id': '2vfwJJ5s8mE',
    'title': 'How to Restore Confluence Page (2026 Restore Tour)',
    'channel': 'Tutorials At Desk',
    'length': '3:34',
    'views': '13',
    'why': 'A focused page restore demonstration. Compare its steps with current version-history controls before relying on restoration for recovery.',
  },
  'Permissions, restrictions, and safe sharing': {
    'id': 'OiTPzrgBzUE',
    'title': 'Role-based Access Control in Confluence Cloud',
    'channel': 'Stiltsoft',
    'length': '3:59',
    'views': '241',
    'why': 'An access-control overview for Confluence Cloud. Confirm role availability and effective permissions on the actual plan and instance.',
  },
  'Jira links, Smart Links, and decision context': {
    'id': '1-07JpsPMuk',
    'title': 'How to use Jira & Confluence together | Atlassian',
    'channel': 'Atlassian',
    'length': '44:43',
    'views': '134k',
    'why': "Atlassian's longer Jira and Confluence integration lesson. Use it to connect decisions to tracked work, not as a substitute for ownership.",
  },
  'Confluence REST API v2 and content automation': {
    'id': 'xOBaiKBde7w',
    'title': 'How to Use the Confluence API (2026 Template Pass)',
    'channel': 'Tutorials At Desk',
    'length': '4:22',
    'views': '178',
    'why': "A current Confluence API example. Verify API version, auth scopes, and pagination in Atlassian's REST API v2 documentation before using code.",
  },
}

# the two standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Mentions, watching and notifications",
  "body": "Confluence is a notification system wearing a wiki, and most of the complaints about it are complaints about the notification defaults. A mention notifies the person by email and in the app, and it also creates a task if it is assigned, which is the difference between a request and a reference. Watching is the other mechanism: watch a space, a page or a blog, and every change notifies you, which is useful for a page you own and noise for a space with forty contributors. Two habits keep it workable. Watch the pages you are responsible for rather than the spaces you are interested in, because a space watch on an active space produces an email per edit and people stop reading all of them. And use mentions deliberately, since a mention is an interruption and a page that mentions nine people for information has taught nine people to filter the notifications, which is how a real request gets missed. For a decision that matters, a mention plus a task beats a paragraph everyone was expected to read.",
  "code": r'''# the API side of the same rules: mention deliberately, watch the pages you own
import requests

BASE = "https://acme.atlassian.net/wiki/rest/api"
AUTH = ("bot@acme.com", API_TOKEN)

def comment_with_mentions(page_id: str, text: str, account_ids: list[str]) -> dict:
    """A mention is an interruption: name only the people who must act."""
    if len(account_ids) > 3:
        raise ValueError("more than three mentions is a broadcast, use a page update instead")
    body = text + " " + " ".join(f'<ri:user ri:account-id="{a}" />' for a in account_ids)
    return requests.post(f"{BASE}/content", auth=AUTH, timeout=10, json={
        "type": "comment",
        "container": {"id": page_id, "type": "page"},
        "body": {"storage": {"value": f"<p>{body}</p>", "representation": "storage"}},
    }).json()

def watch(page_id: str) -> None:
    """Watch the page, not the space: a space watch is an email per edit."""
    requests.post(f"{BASE}/content/{page_id}/watches", auth=AUTH, timeout=10,
                  json={"watching": True})''',
  "lang": "python"},
 {"name": "Guest access and external sharing",
  "body": "Confluence can share a page or a space with people outside the organisation, and the decision that matters is which of the two mechanisms you allow. A guest is an account with access to specific spaces, which is auditable and revocable and costs a licence. A public link is a URL that works for anyone, which is convenient and permanent until someone remembers to turn it off. Most organisations allow guests and disable public links, because a public link to a page containing a customer list is one accidental paste from being an incident. Three controls make guest access safe: guest accounts are scoped to the spaces they need rather than to the site, the space permissions are reviewed when the engagement ends rather than when someone notices, and a quarterly report lists every guest and what they can see. The other half is the content itself, since a page written for internal readers usually contains something a client should not see, so an external-facing page is best written as one rather than redacted afterwards.",
  "code": r'''# the audit that keeps guest access from becoming permanent: who can see what, and until when
import requests

BASE = "https://acme.atlassian.net/wiki/rest/api"
AUTH = ("bot@acme.com", API_TOKEN)
DOMAIN = "acme.com"

def guests_with_access(space_key: str) -> list[dict]:
    perms = requests.get(f"{BASE}/space/{space_key}/permission", auth=AUTH, timeout=10).json()
    out = []
    for entry in perms.get("results", []):
        for subject in entry.get("subjects", {}).get("user", {}).get("results", []):
            email = subject.get("email", "")
            if email and not email.endswith(f"@{DOMAIN}"):
                out.append({"space": space_key, "email": email,
                            "operation": entry.get("operation", {}).get("operation"),
                            "review_by": subject.get("guest_review_by")})
    return out

def public_links(space_key: str) -> int:
    pages = requests.get(f"{BASE}/content", auth=AUTH, timeout=10,
                         params={"spaceKey": space_key, "expand": "metadata.properties"}).json()
    return sum(1 for p in pages.get("results", [])
               if p.get("metadata", {}).get("properties", {}).get("public-link"))

for key in ("CLIENTACME", "CLIENTBETA"):
    for row in guests_with_access(key):
        print(row)
    print(key, "public links:", public_links(key))''',
  "lang": "python"},
]
