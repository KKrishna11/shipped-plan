from diagrams import chain, steps

PAGE = {
  'title': 'SDLC',
  'standfirst': 'The software development life cycle connects a real need to a maintained service. Learn where requirements, design, tests, security, release, operations, and retirement fit, then use feedback to change the work before risk becomes an incident.',
  'what': {
    'plain': 'The SDLC is a model for organizing software work across its full life, from identifying a need through requirements, design, implementation, verification, release, operation, maintenance, and retirement. Different models arrange sequencing and feedback differently. A software life cycle includes decisions about quality, security, ownership, and evidence, not only coding and testing. Secure development frameworks can be integrated into existing models rather than treated as a separate late phase.',
    'picture': 'A request names a user outcome. The team clarifies acceptance examples, draws the data boundary, implements and tests a change, builds a traceable artifact, releases it with monitoring, then feeds operational evidence back into the next decision. If an external requirement applies, a qualified owner verifies it instead of relying on a generic checklist.',
    'aside': 'A process is useful when it makes risk and feedback visible. A list of phases is not proof that the right checks happened.',
  },
  'why': {
    'problem': 'Without an explicit life-cycle view, teams can miss who owns a requirement, how a design is verified, which artifact went live, or how a released service is maintained.',
    'before': 'A release is not the end of the work. Vulnerabilities, incidents, dependency changes, and user feedback create new requirements. A healthy lifecycle links those signals back to design and prioritization.',
    'aside': 'Keep evidence proportional to risk. The goal is traceable decisions and useful feedback, not documents nobody reads.',
  },
  'concepts': [
    {
      'name': 'Lifecycle models and feedback loops',
      'body': 'A software development life cycle organizes work from a need through design, implementation, verification, release, operation, and change. Waterfall, iterative, incremental, Agile, and DevOps approaches arrange feedback and handoffs differently. No model removes the need to decide scope, risk, quality, release, and maintenance. A diagram with phases is a teaching model, not a promise that every product should complete isolated gates in order. A team can discover requirements, test, and release in small increments while keeping explicit approval and evidence where its domain requires them. Treat security as part of development rather than a final scan. NIST SSDF practices can be integrated into different life-cycle models, and OWASP SAMM is a risk-driven model for improving security practices across a full lifecycle. Choose a process that makes important work visible and gives feedback early enough to change the design. Failure mode and diagnosis: feedback arrives only after a long phase, when assumptions are expensive to change. Map where an assumption first becomes testable and whether a user, operator, or domain owner can inspect the evidence before more work depends on it. Add a small review or experiment at that point. Preserve any genuine approval boundary, but do not use a phase diagram to hide a month of untested uncertainty. A phase name can hide different activities across teams. Define the actual entry and exit evidence for a risky change, then ask where discovery can continue without blocking delivery. Keep a gate only when it protects a real decision or obligation, and record who owns it.',
      'code': r"""Need -> clarify risk -> design -> build -> verify -> release -> operate
       ^                                               |
       +---------------- feedback and change ---------+

For every stage ask: what evidence exists, who uses it, and what can still change?
""",
      'lang': 'text',
    },
    {
      'name': 'Requirements, acceptance examples, and traceability',
      'body': 'A requirement explains a need or constraint. Good requirements are clear enough to make design and test decisions without pretending every detail is known before discovery. Separate user outcomes, functional behavior, non-functional constraints, and assumptions. Turn important behavior into acceptance examples with normal, boundary, and failure cases. Trace high-risk requirements to a design decision, a test, and release evidence. This can be a small link in an issue tracker, not a heavyweight document. Ask who owns the source of truth and who can approve a change. For regulated, safety-sensitive, or contract-bound software, identify applicable requirements with a qualified domain owner; do not assume a generic checklist satisfies a jurisdiction or contract. When evidence changes, update the linked test and acceptance note instead of letting a stale requirement quietly drive code. Failure mode and diagnosis: two readers implement the same request differently because words such as safe, fast, or reliable have no measurable example. Ask the requester to walk through normal, denied, boundary, and failure cases. Link each high-risk example to an automated test or documented review. If an external rule is possible, name the person qualified to confirm it and record the unresolved assumption rather than inventing a threshold. Include constraints that may shape design, such as access boundaries, retention, availability, or response time, but do not invent thresholds. Identify the qualified owner for each external obligation and capture the decision source. Test examples should say what happens when the expected input or permission is missing.',
      'code': r"""Requirement: a user can export their own account data.

Acceptance examples:
- Given a signed-in user, export only that user's data.
- Given an expired session, ask the user to sign in again.
- Given a failed export, do not show a success message.

Trace: requirement -> design -> automated test -> release check
""",
      'lang': 'text',
    },
    {
      'name': 'Architecture, interfaces, and threat modeling',
      'body': 'Design turns a requirement into components, data flows, and boundaries. Keep it small enough to review before implementation, but specific enough to expose security, privacy, availability, and migration risk. A simple diagram can show the user, service, database, external dependency, trust boundaries, and sensitive data crossing them. Threat modeling asks what assets matter, who can act, how the system could be abused or fail, and which controls or tests reduce risk. It is not one-time paperwork: update it when a boundary or data flow changes. Pick an architecture the team can observe and operate. Record important tradeoffs and what would trigger a revisit. Avoid boxes that do not say who owns each interface, what failure is returned, and whether retries are safe. For high-risk decisions, bring security, operations, and domain expertise into review before a design choice becomes expensive to undo. Failure mode and diagnosis: an authorization defect appears after release because the design only showed a happy path. Draw the data flow and mark where identity, privilege, or trust changes. Review one misuse path with a service owner and turn the selected control into a test that crosses the actual API boundary. Revisit the model when a new integration or storage path changes the boundary. A threat list becomes useful when each item maps to a design choice, owner, and verification step. Ask who can cross the boundary, what data they can reach, and what happens when a dependency is compromised. Update the model after changes to identity, storage, or external integrations.',
      'code': r"""User -> web app -> export API -> job queue -> file store
            |           |              |
       session     authz check     expiry policy

Trust boundary: every hop that changes who can read the export
""",
      'lang': 'text',
    },
    {
      'name': 'Version control, review, and change isolation',
      'body': 'Version control makes code and its history reviewable. Small changes reduce interacting decisions and make rollback easier to understand. A branch or pull request is a collaboration boundary, not a substitute for tests. Describe intent, relevant issue, behavior change, and how to check it. Review authorization, data migrations, error paths, logging, and compatibility along with the happy path. Protect secrets from source control and build logs. For an urgent fix, link the incident and the test that would have caught it. Branching strategy depends on deployment model; avoid presenting one flow as universal. Prefer a process that keeps the mainline releasable, runs automated checks, and makes the artifact traceable to the reviewed change. A reviewer should be able to reproduce the important check without hidden machine state. Failure mode and diagnosis: a reviewer cannot tell whether the deployed behavior matches the change because the patch has hidden state or unclear intent. Require the change to name its issue, show the complete diff, and run from a clean checkout using the documented tool versions. Record which revision produced the artifact. A green local run is weak evidence when another developer cannot reproduce it. A small pull request is easier to reason about, but still needs an explicit intent and reproducible checks. Inspect generated files, dependency lock changes, migration scripts, and permissions as part of review. Keep enough history to connect an incident to the change that introduced it.',
      'code': r"""git switch -c fix/export-ownership
git diff --check
git diff --stat
git status --short
npm ci
npm test
npm run lint
""",
      'lang': 'bash',
    },
    {
      'name': 'Builds, tests, and continuous integration',
      'body': 'A build turns reviewed source into an artifact and records whether defined checks passed. Continuous integration runs repeatable checks when changes are proposed or merged. Tests should cover behavior at several boundaries: fast unit checks, interface and database checks, and a smaller number of end-to-end paths. The right mix depends on the product. Make failures actionable by saving logs and naming the failed check; do not hide a red pipeline behind an unexplained retry. Keep a reproducible build environment, pin dependencies where the toolchain supports it, and avoid sensitive values in test output. A green test suite is evidence for scenarios it covers, not proof a release has no defects. Add tests for the failure that motivated a fix, and keep them deterministic. When a test is flaky, record the flake and fix its cause rather than deleting the check. Failure mode and diagnosis: a pipeline is green but the same failure reaches production. Compare the failing behavior with the scenarios CI covers, then add a deterministic check at the closest layer that can reproduce it. Run it from a clean environment and preserve actionable logs. Separate flaky infrastructure from product defects; do not quietly retry a red check until the dashboard turns green. A pipeline should state what it does not prove as well as what it checks. Separate code tests, integration contracts, and deployment verification. If CI depends on an external service or mutable input, record that dependency and make failure signals distinguish infrastructure outages from a product regression.',
      'code': r"""name: verify
on: [pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<verified-full-commit-sha>
      - run: npm ci
      - run: npm test
      - run: npm run lint

# A real workflow pins an action to a verified SHA and adds language setup.
""",
      'lang': 'yaml',
    },
    {
      'name': 'Secure development and software supply chain',
      'body': 'Security belongs throughout the lifecycle. NIST SSDF groups practices around preparing the organization, protecting software, producing well-secured software, and responding to vulnerabilities. OWASP SAMM is risk-driven and covers security practices across a full lifecycle. Turn those ideas into checkable work: threat-model a sensitive flow, validate inputs at boundaries, review access control, scan and update dependencies, protect build credentials, and have a response path for discovered vulnerabilities. Pin or lock build actions and dependencies where practical, use least privilege, and keep secrets out of logs. A scanner result needs triage and a recorded decision, not just a dashboard badge. Do not assume every team needs the same gates. Match controls to risk and applicable obligations, then verify that service owners can respond when evidence changes. Failure mode and diagnosis: a scanner reports a vulnerability and the team either ignores it or blocks every release without a decision. Confirm the affected dependency and artifact, assess reachability and exposure with a knowledgeable owner, and record uncertainty and mitigation. Review the lockfile or action reference for unexpected changes. Keep secrets out of the workflow and use the least permissions the job needs. A secure build workflow is itself part of the system under review. Limit token permissions, scrutinize third-party actions, protect logs, and confirm how secrets are exposed to pull requests. A scanner finding should have a disposition and owner, including an explicit reason when the team accepts a temporary risk.',
      'code': r"""# Example checks, not a full security program
npm audit --omit=dev
npm run test:authz
# Review lockfile changes and keep secrets out of logs
git diff -- package-lock.json

# Record source revision, build artifact, and checks
""",
      'lang': 'bash',
    },
    {
      'name': 'Release, deployment, and rollback',
      'body': 'A release makes a built change available to users; deployment places it in an environment. Teams sometimes use these words differently, so define them in the workflow. Build once and promote the same artifact through environments so the tested binary is the one released. Use a staged rollout or feature flag when it reduces blast radius, and define rollback or forward-fix before traffic depends on the new behavior. Database migrations need care: code rollback is not safe if a schema change destroyed data or old code cannot read the new shape. Keep a compatibility window when old and new versions run together. Use a release checklist only for decisions the team actually needs to make. Record artifact identity, configuration, owner, and verification result so an operator can connect an alert to the code that changed. Failure mode and diagnosis: a release has to be rolled back but old code cannot read the updated schema or data. Before deployment, test compatibility across the overlap where old and new versions may run. Decide whether rollback, disabling a feature, or a forward fix is safe for each data mutation. Rehearse the path in a test environment and record the condition that triggers it. Migration and deployment can overlap old and new application versions. Test a staged schema that both versions can read, and define which write paths are safe to undo. If an action is irreversible, write the forward-fix and recovery procedure before release rather than promising a rollback that cannot work.',
      'code': r"""artifact: immutable build from reviewed commit
precheck: migration works with old and new code
rollout: enable for a small, observable cohort
verify: errors, latency, and task success
rollback: disable the flag or restore prior artifact
""",
      'lang': 'text',
    },
    {
      'name': 'Operate, maintain, and retire software',
      'body': 'The lifecycle continues after release. Operations watches whether the service meets user-facing objectives, responds to incidents, and feeds what it learns into future work. Maintenance includes fixing defects, updating dependencies, adapting to changed interfaces, and removing obsolete behavior. Keep runbooks and dashboards close to the service and test the recovery path. An alert should point to a decision or action, not merely a noisy number. Deprecation needs a migration path, communication to affected users or clients, and a date or condition for removal when appropriate. Retirement includes data retention, access revocation, dependency cleanup, and confirmation that remaining consumers have moved. No generic timetable fits every service; risk and external obligations decide a specific schedule. Treat operational evidence and vulnerability reports as input to requirements and design, not as separate work that never reaches the backlog. Failure mode and diagnosis: an old service is still receiving traffic after its owner believes it was retired, or a runbook refers to a system nobody maintains. Check consumers, credentials, scheduled jobs, DNS or routing, retained data, and dependency ownership before shutdown. Remove access deliberately and verify no traffic remains. Feed an approaching end-of-support date into the backlog early enough for a safe migration. Operations needs a named owner for alerts, runbooks, dependency updates, and eventual retirement. Review whether alerts lead to a useful action, whether the recovery drill still matches current architecture, and whether clients have moved before removing an interface. Retire credentials and scheduled work deliberately.',
      'code': r"""Operational review:
- Which user action is failing, and how do we know?
- What changed in the artifact or configuration?
- Is the rollback or recovery path still tested?
- Which dependency or interface is approaching end of support?
- What work returns to the backlog, and who owns it?
""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A feature request has no testable outcome',
      'problem': "A request says 'make export safer.' Different people interpret safer as a new permission, an audit log, or a download timeout.",
      'steps': [
        {
          'text': 'Ask for the user, asset, and failure the change should prevent. Separate confirmed requirements from assumptions.',
          'code': r"""User: signed-in account owner
Asset: export file with personal data
Risk: another account can request the file
""",
          'lang': 'text',
        },
        {
          'text': 'Write acceptance examples for allowed and denied behavior, then identify the source of authorization truth.',
          'code': r"""Given owner A, request A export -> allowed
Given owner A, request B export -> denied
Given expired session -> require fresh authentication
""",
          'lang': 'text',
        },
        {
          'text': 'Trace the requirement to a test and release check. Bring a domain owner in for applicable legal or retention requirements.',
          'code': r"""Requirement -> authorization test -> audit event check
Unknown obligation -> named owner and follow-up
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A dependency update fails only after deployment',
      'problem': "A package update passes a developer's laptop but the deployment cannot reproduce the build and the rollback artifact is unclear.",
      'steps': [
        {
          'text': 'Compare the lockfile, build image, runtime, and artifact identity between local CI and deployment.',
          'code': r"""git diff -- package-lock.json
node --version
npm ci
npm test
""",
          'lang': 'bash',
        },
        {
          'text': 'Reproduce the build in the same pinned environment used by CI and store the artifact tied to its source revision.',
          'code': r"""# CI records the commit and immutable artifact digest
# Deployment promotes that artifact, not a local folder
""",
          'lang': 'text',
        },
        {
          'text': 'Confirm the previous artifact and migration compatibility before rollback. Record evidence and improve the failing check.',
          'code': r"""Rollback check: old code can read current schema
Follow-up: add runtime-version assertion to CI
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A security finding arrives after release',
      'problem': 'A vulnerability report affects a dependency used by a live service. The team needs a response path, not a generic promise to patch immediately.',
      'steps': [
        {
          'text': 'Confirm the affected component and whether the deployed artifact includes it. A scanner result is not a complete impact analysis.',
          'code': r"""lockfile -> dependency tree -> artifact manifest
service owner confirms deployed revision
""",
          'lang': 'text',
        },
        {
          'text': 'Assess reachable paths, exposure, and mitigation with the security and service owners. Track the decision and uncertainty.',
          'code': 'Record: affected versions, reachable path, severity basis, temporary control, owner',
          'lang': 'text',
        },
        {
          'text': 'Prepare a tested fix, build a traceable artifact, roll it out with monitoring, and verify the response path is closed.',
          'code': r"""CI: tests + dependency check
Release: source revision + artifact + rollout result
Afterward: add regression coverage if it helps
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A green deployment has rising user errors',
      'problem': 'CI passed, but after rollout a key user action fails more often. The team needs to identify the actual artifact, stop further exposure, and choose a safe recovery path.',
      'steps': [
        {
          'text': 'Freeze further rollout and confirm the source revision, artifact, and configuration that are live.',
          'code': 'Record: deployment ID, revision, artifact digest, cohort, configuration change',
          'lang': 'text',
        },
        {
          'text': 'Compare the user-facing signal with its pre-release baseline and locate the affected path.',
          'code': r"""Check: task success, request errors, latency, affected cohort
Do not rely only on process health
""",
          'lang': 'text',
        },
        {
          'text': 'Inspect migrations and data writes before choosing disable, rollback, or forward fix.',
          'code': r"""Question: can old code read current schema and data?
If not, choose a tested forward fix or recovery plan
""",
          'lang': 'text',
        },
        {
          'text': 'Verify recovery, preserve incident evidence, and add a regression check for the observed failure.',
          'code': 'After action: repeat acceptance path, check alerts, link test to incident learning',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Treating the life cycle as one-way waterfall',
      'wrong': 'Requirements are frozen before design, and feedback waits until the final test phase.',
      'right': 'Keep feedback close to work while making risk and approval boundaries explicit.',
      'why': 'Life-cycle models organize work; they do not have to hide uncertainty until late. Iterative delivery can still use traceability, architecture decisions, and controlled approvals where needed. Check whether the current process reveals a missed assumption early enough to change it. Catch it by mapping when each assumption is first tested and counting how long feedback is delayed. A small prototype or early review should make the key risk visible before downstream work depends on it. Add an owner and a review point for each unresolved assumption, then verify the review changed the design or closed the question. A phase label alone is not evidence that the needed feedback happened.',
    },
    {
      'title': 'Writing a requirement that cannot be verified',
      'wrong': 'The export should be secure and fast.',
      'right': 'State whose data can be exported, under which identity, what denial looks like, and how the team checks it.',
      'why': 'An adjective does not tell a developer or tester what outcome counts. Add examples and connect high-risk requirements to a test and release check. Let a qualified domain owner confirm external obligations. Catch it with examples that a tester can run and two readers can agree on. If reviewers cannot predict the result for an edge case, the requirement is not ready for implementation. Ask the requester to resolve the edge case or name the person who can decide it. Link the accepted example to a test so later changes do not quietly redefine the outcome.',
    },
    {
      'title': 'Making security a final scan',
      'wrong': 'The team merges features first, then asks security to approve the whole release at the end.',
      'right': 'Model sensitive flows early, add checks as design and code change, and keep a response path after release.',
      'why': 'A late-only check finds issues when they are expensive to change and can become a gate without a clear owner. Integrate risk-based security through preparation, implementation, verification, and vulnerability response. Catch it by tracing one sensitive value through every service and checking identity at each boundary. Add the denial test at the server, not only at the visible form. Review the model again when a new queue, integration, or storage path appears. A design reviewer should be able to point from the risk to the control and then to a test that proves the intended boundary.',
    },
    {
      'title': 'Rebuilding a different artifact in production',
      'wrong': 'CI tests one folder, then deployment rebuilds from another unrecorded source state.',
      'right': 'Promote the immutable artifact produced from the reviewed revision and retain provenance.',
      'why': "A successful test then says little about what users receive. Record the commit and artifact identity, promote the same build, and verify the deployed revision. Catch it by rebuilding from a clean checkout and comparing artifact metadata with the reviewed revision. Ask another person to reproduce the check without using a developer's private machine state. Keep the command and tool versions in the project notes, and review the full diff for generated or secret-bearing files. If the deployment artifact cannot be tied to the review, pause release until the chain is clear.",
    },
    {
      'title': 'Treating rollback as a button',
      'wrong': 'If deployment fails, restore old code without checking schema or data writes.',
      'right': 'Design compatible migrations, define rollback or forward-fix, and rehearse it before the change is critical.',
      'why': 'Old code may not understand a new schema, and new data may not be reversible. A release plan must include migration compatibility and data recovery, not only a deployment command. Catch it with a deliberate failure, a clean-run check, and a review of secret-safe logs. If rerunning the same commit changes the result, identify the nondeterministic dependency before relying on the green state. Keep the first failure as evidence instead of hiding it with retries. Add a regression check for the defect and confirm the log does not reveal credentials or user data.',
    },
  ],
  'interview': [
    {
      'q': 'What is the SDLC?',
      'a': 'It is a model for organizing software work across need, requirements, design, implementation, verification, release, operation, maintenance, and retirement. Specific models arrange feedback and handoffs differently. It is a framework for decisions, not a fixed universal sequence.',
    },
    {
      'q': 'How do Waterfall and iterative development differ?',
      'a': 'Waterfall usually places more work in sequential phases with handoffs. Iterative approaches deliver and inspect smaller increments, so feedback can change later work sooner. Both still need clear requirements, design, testing, risk decisions, and maintenance.',
    },
    {
      'q': 'How do you make a requirement testable?',
      'a': 'Name the user or system, state behavior and boundary, then add examples for normal, failure, and permission cases. Link high-risk requirements to a design decision, test, and release check.',
    },
    {
      'q': 'What is threat modeling, and when would you do it?',
      'a': 'It is a structured review of assets, actors, trust boundaries, abuse paths, and mitigations. Do it early for sensitive flows and revisit when data boundaries, identity, or architecture changes. It should lead to design decisions and tests.',
    },
    {
      'q': 'What is continuous integration?',
      'a': 'It is frequent integration of changes with repeatable automated checks so failures surface quickly. A green pipeline only covers the scenarios it tests, so keep checks actionable and add coverage for failures that matter.',
    },
    {
      'q': 'How do you know deployed code is the code that passed CI?',
      'a': 'Record source revision and immutable artifact identity, then promote the same artifact through environments. Verify the deployed revision and keep provenance. Avoid rebuilding from a different unrecorded state at deployment.',
    },
    {
      'q': 'How should security fit in a software life cycle?',
      'a': 'Use risk-based practices throughout: prepare ownership and environments, protect code and build systems, produce and verify secure software, and respond to vulnerability reports. NIST SSDF and OWASP SAMM offer models; adapt them to product risk and obligations.',
    },
    {
      'q': 'What makes a release reversible?',
      'a': 'A clear artifact, observable rollout, bounded blast radius, compatible schema changes, and a tested disable, rollback, or forward-fix plan. Data migration and side effects can make code rollback unsafe, so examine them before release.',
    },
    {
      'q': 'How do operations feed back into development?',
      'a': 'Incidents, user outcomes, vulnerability reports, and service health identify risks and missing assumptions. Turn them into owned backlog items, improve tests or runbooks, and check whether the change prevented recurrence.',
    },
    {
      'q': 'When is software ready to retire?',
      'a': 'When owners understand remaining consumers, data retention and export needs, access revocation, dependencies, and support obligations. Confirm migration or replacement and verify the retired service no longer receives traffic or secrets.',
    },
  ],
  'practice': [
    {
      'task': 'Take a small feature request from statement to release note. Write acceptance examples, a design boundary, automated checks, and deployment verification.',
      'good': 'The request has a named user outcome, failure cases, a trace from requirement to test, an artifact tied to a reviewed revision, and evidence that the deployed behavior matches acceptance examples.',
    },
    {
      'task': 'Build a small CI workflow for a sample service. Pin an action to a verified full commit SHA, run tests and lint, and make logs useful without printing secrets.',
      'good': 'The workflow uses least privilege, protects secrets, runs deterministic checks, records the source revision, and fails clearly when a test breaks. The student can explain what a green run does and does not prove.',
    },
    {
      'task': 'Write a safe-release exercise for a schema change and dependency update. Include compatibility, staged verification, rollback or forward-fix, and an operational owner.',
      'good': 'The plan identifies the tested artifact, checks compatibility with old and new code, defines observable signals, states rollback limits, and records who makes the release decision. Start by freezing further rollout rather than assuming that a green pipeline means the user experience is healthy. Verify which artifact and configuration are live, compare the relevant error and task-success signals with the pre-release baseline, and check whether the issue is limited to a cohort. If data writes have changed, inspect compatibility before rollback. Decide whether to disable the feature, roll back code, or fix forward, then add a regression test tied to the observed failure. An additional release drill should include a migration that cannot be reversed automatically. Write down what the old version can still read, whether any new data was written, and who can approve a forward fix. Run the drill against a test database, preserve a copy of the expected state, and verify the application after the recovery action. A clean deployment command is not enough evidence that the service recovered. A final maintenance exercise can retire a test endpoint. Search for known consumers, remove the route behind an announced deprecation path, check logs for remaining traffic, revoke test credentials, and document retained data. The student should explain which observations would delay removal. This connects the final life-cycle phase to real ownership instead of treating the first production deployment as project completion.',
    },
  ],
  'next': [
    ('NIST SSDF, SP 800-218 v1.1', 'https://csrc.nist.gov/pubs/sp/800/218/final'),
    ('OWASP SAMM', 'https://owasp.org/projects/samm'),
    ('GitHub Actions secure use', 'https://docs.github.com/en/actions/reference/security/secure-use'),
    ('GitHub Actions security', 'https://docs.github.com/en/actions/how-tos/secure-your-work'),
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a sensitive-data workflow',
    'context': 'This illustrative scenario is for a product that handles user-provided records. It is not a named company or a claim that one checklist satisfies every legal requirement. A domain owner must confirm actual privacy, retention, and security obligations for the product and jurisdiction.',
    'flow': [
      {
        'step': 'Turn the request into an outcome, boundary, and testable access rules.',
        'code': r"""Actor: authenticated account owner
Data: export of their own records
Acceptance: another account cannot retrieve it
""",
      },
      {
        'step': 'Map the data path and trust boundaries before implementation.',
        'code': r"""Browser -> API -> authorization check -> job -> file store
Review: logs do not expose file contents
Threat: link is guessed, forwarded, or reused after expiry
""",
      },
      {
        'step': 'Build and verify with a source revision and checks for allowed and denied cases.',
        'code': r"""CI: authorization tests + failure handling + lint
Review: access policy, expiry, secret handling
Artifact: tied to reviewed commit
""",
      },
      {
        'step': 'Release with monitoring, owner, and a tested disable or recovery path.',
        'code': r"""Verify: success and denial paths
Watch: export errors and unexpected access
Record: owner, artifact, rollout, rollback condition
""",
      },
    ],
    'failures': [
      {
        'what': 'The feature exports more data than the requester owns.',
        'why': 'Authorization is checked at the screen but not at the service boundary.',
        'fix': 'Enforce ownership at the API and test cross-account denial with a separate identity.',
      },
      {
        'what': 'A signed download link remains usable after the intended window.',
        'why': 'Expiry and revocation were treated as UI details rather than data access design.',
        'fix': 'Define link lifetime and revocation with the domain owner, then test expired, revoked, and reused links.',
      },
      {
        'what': 'A release passes tests but cannot be traced to a reviewed change.',
        'why': 'Deployment rebuilds or copies an artifact without retaining its source revision.',
        'fix': 'Promote an immutable artifact and keep revision, checks, and deployment evidence together.',
      },
    ],
    'question': "Who is accountable for confirming the product's actual data obligations, and which access boundary proves that one user cannot retrieve another user's file?",
  },
  {
    'title': 'Sector deployment pattern: a service dependency update',
    'context': 'This illustrative maintenance workflow is for a web service. It does not name a real vendor or claim a specific vulnerability is present. A team receives a dependency update or security notice and must determine impact, build a fix, and release it with traceability.',
    'flow': [
      {
        'step': 'Identify the deployed artifact and dependency version before deciding scope.',
        'code': r"""Reviewed revision -> lockfile -> build manifest -> deployed artifact
Confirm whether the affected dependency is present
""",
      },
      {
        'step': 'Assess reachable paths and possible mitigations with relevant service owners.',
        'code': r"""Record: affected path, evidence, uncertainty, temporary control, decision owner
Do not treat a scanner badge as impact analysis
""",
      },
      {
        'step': 'Update and test in a reproducible environment; keep changes reviewable.',
        'code': r"""npm ci
npm test
npm audit --omit=dev
git diff --check
""",
      },
      {
        'step': 'Promote the tested artifact, observe rollout, and add a regression check if useful.',
        'code': r"""Release record: source, artifact, checks, owner
Verify: service behavior and error signals
Follow up: patch, response, learning
""",
      },
    ],
    'failures': [
      {
        'what': 'The team updates a package without checking runtime effect.',
        'why': 'A version bump is treated as a complete fix even though compatibility and reachability remain unknown.',
        'fix': 'Reproduce the build, run relevant tests, and document the impact decision with the service owner.',
      },
      {
        'what': 'CI uses a workflow dependency that can change without review.',
        'why': 'A mutable reference can point to changed action code later.',
        'fix': 'Pin to a verified full commit SHA or use the approved dependency lockfile process.',
      },
      {
        'what': 'The old artifact is unavailable when the new rollout fails.',
        'why': 'Artifact retention and rollback were not part of the release plan.',
        'fix': 'Keep a traceable prior artifact and test the disable or rollback path before the change is critical.',
      },
    ],
    'question': 'What evidence links this finding to the live artifact, and how will the team prove the tested fix is the one users receive?',
  },
]

PROJECTS = [
  {
    'title': 'Build a traceable feature slice',
    'brief': 'Create a small feature with a requirement, acceptance examples, design note, tests, and release record. Show the chain from user need to deployed behavior instead of building a large app.',
    'time': 'One weekend',
    'stack': 'Small Node or Python service, CI runner, test framework, issue tracker',
    'steps': [
      {
        'text': 'Write an outcome and examples for normal, denied, and error behavior.',
        'code': r"""Need: owner downloads their own report
Example: another account receives no report data
""",
        'lang': 'text',
      },
      {
        'text': 'Draw the data boundary and name the service enforcing authorization.',
        'code': 'Browser -> API -> ownership check -> report job -> file store',
        'lang': 'text',
      },
      {
        'text': 'Add tests and a CI workflow that records the revision and runs repeatable checks.',
        'code': r"""test: owner can export
test: different owner is denied
workflow: lint, unit tests, artifact metadata
""",
        'lang': 'text',
      },
      {
        'text': 'Deploy to a test environment and compare behavior with acceptance examples.',
        'code': 'Release note: artifact, commit, checks, verification result',
        'lang': 'text',
      },
    ],
    'done': [
      'Requirement, design boundary, and tests are linked.',
      'CI runs the same checks on a clean checkout.',
      'The artifact has a recorded source revision.',
      'The test deployment matches allowed and denied examples.',
    ],
    'learn': 'Traceability is useful when it is lightweight and executable. A linked test and release record connect intent to what the user receives.',
  },
  {
    'title': 'Secure a CI workflow without leaking secrets',
    'brief': 'Create a harmless sample workflow, reduce permissions, pin an action dependency to a verified full SHA, and prove logs do not print a test secret. Use no production credential.',
    'time': '4 to 6 hours',
    'stack': 'GitHub Actions, a sample repository, a small test suite',
    'steps': [
      {
        'text': 'Start with only the permissions the job needs and separate untrusted input from privileged operations.',
        'code': r"""permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
""",
        'lang': 'yaml',
      },
      {
        'text': 'Pin third-party actions to a verified full commit SHA and review the repository source.',
        'code': r"""- uses: actions/checkout@<verified-full-commit-sha>
# Keep the actual verified SHA in the project, not this placeholder
""",
        'lang': 'yaml',
      },
      {
        'text': 'Add a deliberate failing case and confirm the job reports a useful failure.',
        'code': r"""npm ci
npm test
npm run lint
""",
        'lang': 'yaml',
      },
      {
        'text': "Review logs and repository history for secrets, and record the workflow's limits.",
        'code': r"""No production credentials
No secret printed
Record what the workflow does not verify
""",
        'lang': 'text',
      },
    ],
    'done': [
      'Workflow permissions are no broader than required.',
      'Action reference is pinned and source is verified.',
      'A deliberate test failure fails the job clearly.',
      'No secret appears in the workflow log.',
    ],
    'learn': 'CI is part of the software supply chain. A passing job is useful only when its inputs and permissions are understood.',
  },
  {
    'title': 'Practice a release and rollback decision',
    'brief': 'Use a test service with a backward-compatible schema change. Prepare a release record, run staged verification, and rehearse rollback or forward-fix without touching production data.',
    'time': 'One weekend',
    'stack': 'Sample API, local database, test deployment, monitoring dashboard',
    'steps': [
      {
        'text': 'Write the migration and show both old and new code can read the transitional schema.',
        'code': 'Add nullable field -> deploy compatible code -> backfill -> enforce later',
        'lang': 'text',
      },
      {
        'text': 'Build one artifact from a reviewed commit and record its identity.',
        'code': 'Record: revision, build ID, artifact digest, checks',
        'lang': 'text',
      },
      {
        'text': 'Release in a test environment and inspect agreed user-facing signals.',
        'code': 'Check: request errors, task success, migration result, alerts',
        'lang': 'text',
      },
      {
        'text': 'Make a rollback decision using migration state and data effects, then write what evidence would reverse it.',
        'code': r"""Can old code read current schema?
Can new writes be safely retained?
If no, use forward fix or restore plan
""",
        'lang': 'text',
      },
    ],
    'done': [
      'Migration compatibility is demonstrated with old and new code.',
      'Release artifact is traceable to a reviewed revision.',
      'Verification signals are agreed before deployment.',
      'Rollback limits and forward-fix owner are explicit.',
    ],
    'learn': 'Rollback is a system property involving code, schema, data, and operations. A deploy command alone does not make a release reversible.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'debugging',
  'practical',
  'system design',
  'practical',
  'debugging',
  'system design',
  'practical',
]

DIAGRAMS = {
  "concept": {
    'Architecture, interfaces, and threat modeling': {
      "svg": chain([
          {
            't': 'Asset and actor',
            's': 'name the data and who can request it',
            'f': 'fails when ownership is not defined',
          },
          {
            't': 'Trust boundary',
            's': 'show where identity or control changes',
            'f': 'fails when a service trusts an unverified client claim',
          },
          {
            't': 'Abuse path',
            's': 'ask how a feature can be misused or fail',
            'f': 'fails when only the normal flow is reviewed',
          },
          {
            't': 'Control',
            's': 'choose a proportionate design or operation change',
            'f': 'fails when a control has no owner',
          },
          {
            't': 'Test and evidence',
            's': 'verify allowed and denied behavior',
            'f': 'fails when a checklist is never rerun after changes',
          },
        ]),
      "caption": 'A design review follows data across boundaries and ties a risk to a control and a test.',
      "steps": steps(*(('Asset and actor', 'Start with the data, user, and service that matter.', 'This frames the risk in product terms.', 'A risk without an asset or owner is hard to prioritize.'), ('Trust boundary', 'Mark every hop where identity or control changes.', 'The service should enforce its own authorization.', 'Trusting a screen or forwarded link can expose data.'), ('Abuse path', 'Consider a malicious or mistaken request and a service failure.', 'Use realistic failure stories, not only happy-path use.', 'Unreviewed misuse paths become production incidents.'), ('Control', 'Choose a design, test, or operational response.', 'Record an owner and why the choice fits the risk.', 'An orphan control can decay unnoticed.'), ('Test and evidence', 'Turn the important behavior into a repeatable check.', 'A failed test should name the boundary it protects.', 'Evidence must be revisited when the design changes.'))),
    },
    'Release, deployment, and rollback': {
      "svg": chain([
          {
            't': 'Reviewed source',
            's': 'change and revision are known',
            'f': 'fails when the release cannot be tied to a review',
          },
          {
            't': 'Build artifact',
            's': 'repeatable output with provenance',
            'f': 'fails when production rebuilds different code',
          },
          {
            't': 'Pre-release checks',
            's': 'tests and schema compatibility',
            'f': 'fails when old code cannot read migrated data',
          },
          {
            't': 'Staged rollout',
            's': 'bounded exposure and observable signals',
            'f': 'fails when errors have no alert or owner',
          },
          {
            't': 'Recovery choice',
            's': 'disable, roll back, or forward fix',
            'f': 'fails when data effects make code rollback unsafe',
          },
        ]),
      "caption": 'A traceable artifact moves through checks to an observable rollout with a data-aware recovery path.',
      "steps": steps(*(('Reviewed source', 'Start with the exact change and review context.', 'The source revision identifies what should be built.', 'Unreviewed code cannot be explained by a passing test.'), ('Build artifact', 'Create an immutable artifact from that revision.', 'Promote the same artifact between environments.', 'A production rebuild can differ from what CI tested.'), ('Pre-release checks', 'Run relevant tests and check schema compatibility.', 'Include security and migration behavior where risk calls for it.', 'A code rollback can fail after irreversible data changes.'), ('Staged rollout', 'Expose the change in a bounded, observable way.', 'Watch user-facing and service signals.', 'Without ownership, a rising error rate can go unnoticed.'), ('Recovery choice', 'Use evidence to disable, roll back, or fix forward.', 'The path depends on data effects and compatibility.', 'A button is not a recovery plan unless exercised.'))),
    },
  },
}

VIDEOS = {
  'Lifecycle models and feedback loops': {
    'id': 'i-QyW8D3ei0',
    'title': 'Software Development Lifecycle in 9 minutes!',
    'channel': 'Software Automation',
    'length': '9:13',
    'views': '1.3m',
    'why': 'A short life-cycle overview for orientation. Use it to organize the vocabulary, then compare its phases with the risk and feedback model your team actually needs.',
  },
  'Requirements, acceptance examples, and traceability': {
    'id': 'v1UBolhliHI',
    'title': 'How Teams Build and Ship Real Software: The Full Process Explained | Real World Software Development',
    'channel': 'EmbarkX | Real Engineering | Faisal Memon',
    'length': '32:05',
    'views': '3.5k',
    'why': 'A broad process walkthrough that illustrates how teams can move from an idea to shipped software. Use official standards for precise security and lifecycle terms.',
  },
  'Architecture, interfaces, and threat modeling': {
    'id': 'LwcjkBu8Me0',
    'title': 'What Is Software Testing? Types, Methods, and Why It Matters',
    'channel': 'Correlation One',
    'length': '1:24:40',
    'views': '1.3k',
    'why': 'A long-form testing overview that surveys types and purpose. Pair it with hands-on tests for the specific behavior and risk in your own project.',
  },
  'Version control, review, and change isolation': {
    'id': 'UPAeZg14Hto',
    'title': 'Continuous Integration and Continuous Delivery (CI/CD) with GitHub Actions',
    'channel': 'US Research Software Engineer Association',
    'length': '2:01:11',
    'views': '62',
    'why': 'A full workshop on CI and delivery with GitHub Actions. The view count is small, so treat it as a hands-on lesson and verify current syntax in GitHub docs.',
  },
  'Builds, tests, and continuous integration': {
    'id': '2EDWFg6oQNk',
    'title': 'CISSP Domain 8 : Software Development Security (10%)',
    'channel': 'Cyber StrategiX',
    'length': '5:07',
    'views': '23',
    'why': 'A very short security overview with limited reach. Use it only as a starting prompt; NIST SSDF and OWASP SAMM are the stronger references for detailed practices.',
  },
  'Secure development and software supply chain': {
    'id': 'eoaDr5PpT2c',
    'title': 'Continuous Delivery Pipelines: How to Build Better Software Faster • Dave Farley • GOTO 2021',
    'channel': 'Modern Software Engineering',
    'length': '33:18',
    'views': '19k',
    'why': 'A conference talk on delivery pipelines and feedback. It helps explain how a pipeline supports quality; your controls still depend on your product and risk.',
  },
  'Release, deployment, and rollback': {
    'id': 'yqqhrrZK62Q',
    'title': 'Designing a Secure Software Development Lifecycle with DevOps - Mike Long',
    'channel': 'NDC Conferences',
    'length': '48:06',
    'views': '6k',
    'why': 'A conference talk on designing a secure lifecycle for regulated settings. Apply the general design ideas cautiously and confirm actual obligations with a qualified domain owner.',
  },
  'Operate, maintain, and retire software': {
    'id': 'm0a2CzgLNsc',
    'title': 'CI CD Pipeline Using Jenkins | Continuous Integration and Deployment | DevOps Tutorial | Edureka',
    'channel': 'edureka!',
    'length': '32:34',
    'views': '798k',
    'why': 'A long Jenkins pipeline tutorial with a broad CI/CD demonstration. The tool details may age; follow the workflow idea and verify current commands for your chosen platform.',
  },
}

PAGE["concepts"].extend([
 {"name": "Documentation as a lifecycle artefact",
  "body": "Documentation fails in two directions: it is missing when someone needs it, or it exists and is wrong. The lifecycle answer is to keep a small number of documents, each with an owner and a place in the process, and to delete the rest. Four earn their keep. A README that says what the service does, how to run it locally, and who owns it. Architecture decision records, one file per decision, immutable, saying what was decided, what else was considered and why, so the next person does not relitigate a choice whose context is gone. A runbook for the operations that are not obvious, written from the last incident rather than from imagination. And reference documentation generated from the code or the schema, because anything generated cannot drift. The documents that rot are the ones nobody opens: a wiki page describing a design that changed two years ago is worse than nothing, because it is believed. Put the documents next to the code, review them in the same pull request that changes the behaviour, and give each one a date and an owner so a stale page is visible as stale.",
  "code": r"""# docs/adr/0007-session-store.md
# 7. Sessions live in Redis, not in a signed cookie

Date: 2026-11-18
Status: accepted
Owners: platform

## Context
We need sign out everywhere, a device list, and instant revocation on a
password change. A signed cookie cannot be revoked before it expires.

## Decision
Session records live in Redis with a 12 hour TTL. The cookie carries an
opaque identifier only.

## Alternatives
- Signed cookie with a version claim: no revocation without a deny list,
  which is the lookup we were trying to avoid.
- Database table: correct, but adds a query per request on the primary.

## Consequences
Redis becomes a dependency on the login path; it must be highly available.
Losing it signs everyone out, which we accept.

# and the check that keeps the habit: a pull request that changes an
# interface fails if no ADR was added or amended
# git diff --name-only origin/main HEAD | grep -q '^docs/adr/' || exit 1""",
  "lang": "bash"},
 {"name": "Estimation and planning",
  "body": "An estimate is a forecast with a range, and the useful question is never how long will this take but what has similar work actually taken. Three practices move an estimate from a guess to a forecast. Decompose until each piece is something the team has done before, because a task with no precedent has no basis for a number. Use a reference class: pull the last twenty comparable items from the tracker and look at the distribution of their cycle time, which gives a range grounded in your own history rather than in optimism. And communicate the range, not the midpoint, because the midpoint is the number that gets remembered and the tail is the number that ruins the plan. The planning fallacy is systematic, not personal: people underestimate their own work even when they know similar work ran late, so the correction has to be structural, such as a buffer sized from the historical overrun rather than added by feel. Story points are a relative sizing device, useful for forecasting velocity and useless as a promise of days; if a stakeholder needs a date, give them a range from the reference class and say what would change it.",
  "code": r"""import statistics

# the last twenty comparable items, in working days, from your own tracker
cycle_days = [3, 5, 4, 12, 6, 4, 9, 5, 4, 7, 3, 21, 5, 6, 4, 8, 5, 4, 6, 11]

n = len(cycle_days)
ordered = sorted(cycle_days)
def pct(p):
    return ordered[min(n - 1, int(round(p * n)) - 1)]

print("median", statistics.median(cycle_days))     # 5.0
print("p50", pct(0.50), "p80", pct(0.80), "p95", pct(0.95))   # 5 8 12
print("mean", round(statistics.mean(cycle_days), 1))          # 6.6

# the estimate you give: a range, with the assumption attached
print("likely 4-9 days, worst case 21 if it touches billing")
# and the buffer comes from the data: p80 / median = 1.8, not a round 1.25""",
  "lang": "python"},
 {"name": "DORA metrics: four numbers, defined once",
  "body": "The four delivery metrics that have survived scrutiny are deployment frequency, lead time for changes, change failure rate, and time to restore service. They are useful because they are cheap to compute from systems you already have and hard to fake without changing the system. Deployment frequency counts releases to production, not merges. Lead time is the time from commit to running in production, measured per change, and the p50 and p75 are more informative than the mean. Change failure rate is the share of deployments that require a hotfix, a rollback or an incident, and the definition has to be written down or it will drift. Time to restore is from the start of the incident to service restored. Two rules keep them honest. Measure per service rather than per team, so a number can be acted on. And never compare teams: the metrics are for finding a bottleneck in a flow, and the moment they are used for performance review the definitions bend and the data becomes fiction.",
  "code": r"""from dataclasses import dataclass
from datetime import datetime, timedelta

@dataclass
class Deploy:
    commit_at: datetime
    deploy_at: datetime
    failed: bool

def dora(deploys, incidents, window_days=30):
    span = window_days
    freq = len(deploys) / span
    lead = sorted((d.deploy_at - d.commit_at).total_seconds() / 3600 for d in deploys)
    p75 = lead[int(0.75 * (len(lead) - 1))]
    cfr = 100 * sum(d.failed for d in deploys) / len(deploys)
    restore = sorted(incidents)                  # hours to restore, per incident
    return {"deploys_per_day": round(freq, 1), "lead_time_p75_h": round(p75, 1),
            "change_failure_pct": round(cfr, 1), "restore_p50_h": restore[len(restore) // 2]}

base = datetime(2026, 11, 1, 9, 0)
deploys = [Deploy(base + timedelta(days=i), base + timedelta(days=i, hours=3 + i % 4), failed=(i % 9 == 0))
           for i in range(30)]
print(dora(deploys, incidents=[0.5, 1.2, 4.0, 0.8, 2.5]))
# {'deploys_per_day': 1.0, 'lead_time_p75_h': 5.0, 'change_failure_pct': 13.3, 'restore_p50_h': 1.2}""",
  "lang": "python"},
 {"name": "Shift left: the same checks, earlier",
  "body": "A defect found in production costs orders of magnitude more than the same defect found in review, and the difference is not the fix, it is everything around it: the incident, the diagnosis, the customer, the hotfix process, the postmortem. Shifting left means moving each check to the earliest point where it can run and still be accurate. Formatting in the editor, types and lint in a pre-commit hook, unit tests on save, integration tests on the pull request, security scanning on every push, a threat model at design time, and a smoke test in the deploy pipeline before traffic arrives. Two limits keep it honest. Some checks are only accurate in the real environment, such as a migration against production data volumes, so they belong late and must stay there. And every check you add has a cost in developer time, so a check that is slow, flaky or wrong will be skipped or disabled, which is worse than not having it. The measure is not how many checks exist but how many defects are caught before the stage that follows, and how long the whole pipeline takes.",
  "code": r"""# the same three checks at three stages, cheapest first
# 1. editor and pre-commit: formatting, lint, types (seconds)
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks: [{id: ruff}, {id: ruff-format}]

# 2. pull request: tests, dependency audit, secret scan (minutes)
# .github/workflows/verify.yml
#   - run: ruff check .
#   - run: pytest -q --maxfail=1
#   - run: npm audit --omit=dev
#   - run: gitleaks detect --no-git

# 3. deploy pipeline: migration against a production-sized copy, smoke test (tens of minutes)
#   - run: ./scripts/migrate --dry-run --against staging-copy
#   - run: ./scripts/smoke.sh https://staging.example.com

# the rule: a check that is flaky gets fixed or deleted, never retried until green""",
  "lang": "yaml"},
 {"name": "Definition of done",
  "body": "A definition of done is the answer to the question a reviewer should not have to ask. Without one, done means the code merges, and everything else, the tests, the docs, the monitoring, the rollout plan, the accessibility pass, the migration, is discovered later by someone who did not write it. A useful definition is short, specific to the team, and mostly checkable by a machine. Tests that cover the new behaviour and the failure path. A migration that runs forward and back. Logs and a metric that would show the feature failing. A rollout plan with a flag and an owner. Documentation where the next person will look. A security review if the change touches authentication, permissions or personal data. The point of writing it down is that it moves a negotiation from every pull request to once a quarter, and the point of automating the checkable parts is that a checklist in a document is ignored while a failing check is not.",
  "code": r"""done_criteria = {
    "tests": lambda pr: pr.tests_added or pr.tests_updated,
    "migration_reversible": lambda pr: pr.has_migration is False or pr.down_migration,
    "observable": lambda pr: pr.metric or pr.log_line,
    "flag_and_owner": lambda pr: pr.flag_name and pr.owner,
    "docs": lambda pr: pr.docs_updated or pr.docs_not_needed_reason,
    "security_review": lambda pr: (not pr.touches_auth) or pr.security_approved,
}

def is_done(pr):
    failed = [name for name, check in done_criteria.items() if not check(pr)]
    return (not failed), failed

class PR:
    tests_added = True; tests_updated = False; has_migration = True; down_migration = True
    metric = "export_failures_total"; log_line = None; flag_name = "export_v2"
    owner = "platform"; docs_updated = True; docs_not_needed_reason = None
    touches_auth = True; security_approved = False

print(is_done(PR()))
# (False, ['security_review']) -> the one thing that blocks the merge, named""",
  "lang": "python"},
 {"name": "Postmortems that change something",
  "body": "A postmortem is worth writing only if it ends in changes that are made. The blameless rule is not politeness, it is method: if the document names a person as the cause, everyone else stops volunteering the details that explain the system, and the details are the point. A useful structure is short. What happened, in a timeline with timestamps from logs rather than memory. What the impact was, in user terms and numbers. What made it possible, as contributing factors rather than one root cause, because most incidents need several things to line up. What went well, which is how you learn what to keep. And action items, each with an owner, a date and a type: prevent, detect, mitigate or repair. The failure mode is a document with twelve action items, none owned, none tracked, and the same incident a year later. Track the action items in the same backlog as feature work, review the open ones in the operations meeting, and check after three months whether the detection actually got faster.",
  "code": r"""# docs/postmortems/2026-11-14-export-outage.md
# Export outage, 14 November 2026

## Impact
18% of exports failed for 47 minutes. 2,140 requests, no data loss.

## Timeline (UTC)
09:12 first failure in logs   09:19 alert fired   09:31 on call
09:58 cause identified      10:06 rollback started   10:13 recovered

## Contributing factors
- the queue consumer had no timeout on the object store call
- the alert threshold was 5% of requests over 10 minutes
- the runbook did not mention the consumer

## What went well
The rollback flag worked and took four minutes.

## Action items
owner     due         type       action
dbhatt    2026-11-21  prevent    timeout + retry with jitter on the store call
rvenkat   2026-11-21  detect     alert on queue age, not only on error rate
dbhatt    2026-11-28  mitigate   add the consumer to the runbook

# reviewed in the operations meeting every Monday until all three are closed""",
  "lang": "bash"},
 {"name": "Cost of change and technical debt",
  "body": "The cost of a change grows with how much of the system has to be understood to make it safely, and that grows with time unless someone spends effort holding it back. Technical debt is the usual name for the interest: a shortcut that made one change cheaper and every later change in that area more expensive. Two things follow. Debt is not a moral failing and not all of it should be repaid, because some of it is a deliberate loan against a deadline that mattered, and the decision to take it should be recorded so the next person knows it was a choice. And the interest is measurable, roughly: how long a change takes in that area, how often it breaks, how many files a small fix touches, how long a new engineer needs to make their first change there. That measurement is what turns a refactor request from a preference into a case. The practical rule is to spend a fixed share of capacity on the areas with the highest measured interest, chosen by evidence, rather than waiting for a rewrite that never gets funded.",
  "code": r"""import subprocess, statistics

# the interest, measured on the files that change most often
# churn: how many commits touched each file in the last 90 days
out = subprocess.run(["git", "log", "--since=90.days", "--name-only", "--pretty=format:"],
                     capture_output=True, text=True, check=False).stdout   # run inside the repo
churn = {}
for line in out.splitlines():
    if line.strip():
        churn[line] = churn.get(line, 0) + 1

hot = sorted(churn.items(), key=lambda kv: -kv[1])[:5]
print(hot)

# and the other half: how many files a typical change touches
per_commit = [len(l.split()) for l in subprocess.run(
    ["git", "log", "--since=90.days", "--pretty=format:%H", "--shortstat"],
    capture_output=True, text=True, check=False).stdout.split("\n") if "changed" in l]
print("median files per change", statistics.median(per_commit) if per_commit else 0)

# high churn + many files per change = the area where a refactor pays for itself""",
  "lang": "python"}
])
