from diagrams import chain, steps

PAGE = {
  'title': 'App Development',
  'standfirst': 'App development connects a user need to a working, testable, secure release. Learn how to shape a thin slice across screens, data, network, accessibility, quality, and operations without assuming one framework fits every app.',
  'what': {
    'plain': 'An application is a set of user-facing flows and system behaviors that run in a web browser, on a mobile device, or across several environments. Development covers more than coding screens: a team discovers a problem, models data and state, chooses architecture, builds interfaces, integrates services, tests, protects data, ships a release, and learns from production. Web, native Android, native iOS, and cross-platform apps share design questions but have different APIs, permission models, distribution rules, and accessibility techniques.',
    'picture': 'A user opens a task app on a phone with a weak network. The app must show a useful state, protect local data, explain a permission request, send a safe API request when connectivity returns, and handle a release update. A developer can split this into a visible flow, a domain rule, a data boundary, tests, and telemetry. The right architecture is the smallest one that makes the next change understandable and testable.',
    'aside': 'State your target platform and supported conditions before presenting code. A native app policy is not a universal web rule.',
  },
  'why': {
    'problem': 'People rely on apps to complete tasks quickly and predictably across devices and network conditions. A useful app must protect the information behind the screen, report failures in a way users can act on, and remain maintainable as behavior grows.',
    'before': 'A prototype may store everything in one view and work on one developer device. That hides permission denial, poor network, different screen sizes, stale data, process restart, accessibility needs, release signing, and support diagnostics. App development adds boundaries and tests so a feature survives real use.',
    'aside': 'A demo that works once is not a release plan. Define a user outcome and a way to verify it.',
  },
  'concepts': [
    {
      'name': 'User needs, scope, and a thin usable slice',
      'body': r"""Start by identifying the user, the task they need to complete, the context, and the evidence that would show success. A feature request is not automatically a user problem. Observe current steps, data sources, accessibility needs, and failure conditions, then write a testable outcome. A thin slice crosses the necessary layers but keeps scope small: one screen, one domain rule, one network or local-data path, and one test flow. Separate must-have behavior from future ideas and state which platform and devices the first release supports. Failure mode and diagnosis: a team builds several screens but users cannot complete the task. Compare the implementation with the original workflow, check each decision point and error message, and test with a person who did not build the app. A measurable outcome might be successful form completion or fewer failed sessions, not simply button taps. Keep unknowns explicit and use a prototype or experiment to resolve them before committing to a large architecture.

A useful discovery artifact is a task map, not only a list of screens. Mark the entry point, decisions, data, external dependencies, and what the user does when something goes wrong. Convert each step into an acceptance example that can be tested. Keep the first slice narrow enough to validate the riskiest assumption, such as whether a network API has the data or whether a user can complete a form with assistive technology. Scope a release by supported platforms and device sizes. If no result can change a product decision, do not collect it as an event metric.

A thin slice is not a throwaway prototype; it is the smallest version that exercises the important boundary and teaches the team something. Include a real screen, real state transition, and the service or local store that owns the data. Define what would make the slice unacceptable before building it. If usability, data availability, or platform policy is the largest unknown, choose a test that resolves that uncertainty. Avoid promising a launch date until the assumptions are visible. A small end-to-end slice can expose integration risk earlier than a polished static mockup.
""",
      'code': r"""User: field technician
Task: record a site visit offline
Outcome: saved note syncs once after reconnect
Acceptance: duplicate tap does not create duplicate visit
""",
      'lang': 'text',
    },
    {
      'name': 'Architecture, UI, domain, and data boundaries',
      'body': r"""Architecture describes which parts own state and decisions, and how they communicate. A common pattern separates user interface and transient view state from domain rules and data sources such as a local store or remote API. Android's recommended architecture is a platform example; web apps and iOS apps have their own conventions. Keep business rules testable without a full screen, inject dependencies at boundaries, and avoid letting a UI component talk to a database schema directly. Start with a simple arrangement and add layers only when they clarify ownership, testing, or change isolation. Failure mode and diagnosis: a small screen change breaks networking and storage because every view owns its own request state. Draw the data flow, identify who creates each object, and move one rule behind a tested interface. Too many layers also cost time, so remove abstractions that do not reduce coupling. Use a dependency map, a small integration test, and a change scenario to decide if the design is helping.

Architecture should make the direction of dependencies visible. A screen can render a state and raise an intent; a domain layer can apply a rule; a repository can choose local or remote storage. Avoid putting a universal repository abstraction in front of every API if it adds no test value. Use dependency injection or another explicit composition method where it helps substitute a fake service. Map the main data flow and one error path. When code becomes hard to test, identify the coupled decision and move that one decision behind a seam instead of rewriting the whole app.

Choose architecture by change pressure. If several views need the same business rule, centralize that rule behind a testable boundary. If the app is a single flow with stable data, a few clear modules may be better than a large framework. Make ownership of navigation, state, network calls, and persistence explicit. Keep dependency direction consistent so domain logic can run without a device or production server. When an abstraction adds indirection without enabling a test or safer change, remove it. Architecture should make the next modification easier, not serve as a diagram detached from code.
""",
      'code': r"""UI -> use case -> repository interface
Repository -> local store or remote API
UI observes result state; domain tests do not need a device
""",
      'lang': 'text',
    },
    {
      'name': 'UI state, navigation, forms, and accessibility',
      'body': r"""A screen should represent meaningful states such as loading, success, empty, validation error, permission denied, and offline. Navigation should preserve a user's task context and allow recovery from an interruption. Forms need clear labels, validation that does not erase valid input, and an explanation of what can be fixed. Accessible interactions include focus order, sufficient text/target behavior, semantic labels, and compatibility with assistive technology; details differ by platform, and web content has its own WCAG criteria. Failure mode and diagnosis: a screen looks correct in a screenshot but cannot be completed with a keyboard or screen reader. Test the full flow using the platform's accessibility tools and representative input modes. Check contrast, focus visibility, text scaling, localization, and error announcements. Do not rely on color alone or place essential information only in a toast. Make destructive choices confirmable and give users a path back.

List every visible state before implementing a screen: loading, empty, success, invalid input, permission denied, offline, retrying, and conflict. Each state should preserve the information the user entered when safe. Navigation should be robust to the app being backgrounded or the page refreshed. Make error text actionable, associate input labels with controls, and provide focus order, text scaling, and semantic names for assistive technology. Test on at least one narrow and one larger layout, plus keyboard/screen reader flows. A visual mockup cannot prove that the control is reachable.

Accessibility belongs in acceptance criteria, not a final visual pass. Check labels, focus order, text resizing, contrast, touch target behavior, and announcements for state changes. A form error should be associated with the field and preserve the entered value when safe. Respect motion preferences and avoid communicating state only through color. Test with the platform's screen reader and keyboard or switch input. A component library can help consistency, but it cannot prove the actual flow is usable. Keep web WCAG criteria distinct from native platform techniques and record which environments were tested.
""",
      'code': r"""State = loading | empty | ready | saving | saved | error
Keep form values when validation fails
Name buttons by action, not icon shape
""",
      'lang': 'text',
    },
    {
      'name': 'Networking, authentication, persistence, and offline behavior',
      'body': r"""An app may call remote APIs, store a limited local cache, or combine both. Define who owns each piece of data, how fresh it must be, which requests can be retried, and what the user sees when connectivity is lost. Authentication proves an identity within a chosen protocol; authorization decides access to each resource. Keep tokens and secrets out of logs, analytics, and source control. Use secure platform storage for sensitive credentials when available and minimize retained data. Offline support should specify conflict resolution, expiry, and sync status rather than presenting stale data as current. Failure mode and diagnosis: a saved action silently disappears after the app is closed. Trace the request from UI to queue and durable storage, then test process termination, reconnect, duplicate submissions, token expiry, and a server conflict. Use timeouts, bounded retries, and idempotency where appropriate. Never retry a non-idempotent write blindly after an ambiguous timeout.

A request can fail before it reaches the server, time out after the server completed it, or succeed while the response is lost. Classify those cases before retrying. Persist only the local data needed for the task, define its expiry and deletion behavior, and show a sync timestamp or pending state. The API should enforce authorization even if the UI hides a button. Avoid storing a long-lived token in an unprotected preference file. Test token expiry, revoked permission, version conflict, airplane mode, and process kill. In a local-first flow, make the outbox durable and keep an explicit conflict resolution rule.

Offline design should make freshness visible. A local cache can support read-only browsing while disconnected, but a queued write needs a stable operation identity and a conflict rule. Decide if the app uses last-write-wins, merge, or a user-mediated review; do not hide the choice inside a retry loop. Clear stale data on sign-out when policy requires it. Include server version, sync time, and pending status where helpful. Test a crash between local save and request, a response lost after server success, account change, and a revoked session. Those cases reveal whether the outbox is durable and safe.
""",
      'code': r"""client action -> durable outbox -> sync attempt -> server result
Show: pending, synced, conflict, needs attention
Store credentials only in approved secure storage
""",
      'lang': 'text',
    },
    {
      'name': 'Testing strategy, devices, and release confidence',
      'body': r"""Tests give evidence for scenarios, not proof that no defect exists. Unit tests should cover small domain rules; component or integration tests check seams such as API parsing and persistence; end-to-end tests cover a few critical user journeys. Manual testing adds device, language, size, and assistive-technology variations that automation may miss. Include offline/slow network, permissions denied, expired session, app process restart, upgrade, and invalid input. Keep tests repeatable and diagnose flaky tests instead of hiding them with retries. Failure mode and diagnosis: all unit tests pass but release users cannot sign in. Check the test pyramid, environment configuration, auth flow, network contract, and test accounts. Add a test at the boundary that failed and include representative device/OS combinations. A release checklist should identify artifact version, signing, migrations, rollout cohort, monitoring, and rollback/forward-fix conditions. Platform review is not equivalent to quality or security verification.

Testing starts from risk and behavior. A unit test is fast for a domain rule but cannot replace an API contract test or a real device permission flow. Keep a small end-to-end suite for critical journeys, and use manual checks for platform behaviors that are difficult to simulate. Test different screen sizes, OS versions, languages, network modes, and assistive technologies in proportion to the audience. Flaky tests are noise until their cause is understood; record the failure and isolate timing or environment dependence. A test should fail for a reason a developer can act on.

A test strategy is a set of confidence checks for the app's risks. Test pure validation and state rules quickly, then API parsing, persistence, permissions, and a small number of critical end-to-end flows. Choose real devices based on OS versions, screen sizes, and accessibility needs in the audience. Use test doubles for deterministic error cases but keep one integration test against the real contract. Keep fixtures privacy-safe. When a test flakes, record whether timing, network, locale, or device state changed; an unexplained retry can conceal a real bug.
""",
      'code': r"""Test layers:
unit: pricing/state rule
integration: API and local persistence
end-to-end: sign-in -> complete task -> recover from error
""",
      'lang': 'text',
    },
    {
      'name': 'Privacy, permissions, and application security',
      'body': r"""Minimize the data an app collects and request a permission when the user can understand its purpose. Treat every client as untrusted: a mobile or web app can be inspected, modified, or replayed. Enforce authorization on the server, validate inputs, protect session tokens, keep secrets out of distributed bundles, and avoid logging sensitive records. Secure transport and storage require platform-aware choices. Use threat modeling to name assets, actors, trust boundaries, and abuse cases before adding controls. OWASP ASVS and MASVS provide verification references; they do not automatically certify a product. Failure mode and diagnosis: private data is visible to a different account or in analytics logs. Test object-level authorization with two accounts, inspect telemetry payloads, review local storage, and check permission denial paths. Revoke overbroad access and remove secrets from logs/build artifacts. Do not ask for all device permissions at startup just in case. Explain the feature that needs access and preserve a usable path when it is denied.

Model a threat boundary for every sensitive asset: identity, session, location, photos, payment references, and user-generated data. Minimize collection, ask for permissions in context, and explain a denial path. Validate data on the server and apply object-level authorization. Encrypt transport and use platform-supported storage for secrets where appropriate, but do not claim a client is trustworthy because it is signed. Review telemetry for user data, and assess SDKs that receive event fields. ASVS and MASVS are verification references; choose controls for the app's actual threats and platform.

Privacy starts with a data inventory: what is collected, why, where it is stored, who receives it, and when it expires. Keep analytics events to what can change a product or reliability decision. Ask for location, contacts, camera, or photo access only at the moment a feature needs it and explain the choice. A client-side check can improve the interface but the server must still protect the object. Review third-party SDKs, crash reports, and support logs for accidental personal content. Build a denial path and a deletion path, and test them using a separate account.
""",
      'code': r"""Asset: session token
Boundary: app -> API
Controls: least privilege, server authorization, protected storage, redacted logs
Test: request another user's record
""",
      'lang': 'text',
    },
    {
      'name': 'Performance, crashes, and user outcome monitoring',
      'body': r"""Performance includes time to first useful content, responsiveness to input, memory/battery use, and network cost. Measure user-facing behavior with a defined context and privacy-safe telemetry. Track crash-free sessions, failed operations, slow requests, and task completion rather than collecting every tap by default. Sampling and redaction should be deliberate. A performance optimization is useful only when it improves the measured path without changing correctness. Failure mode and diagnosis: the team sees a rising crash count but cannot connect it to a release or affected flow. Record app version, platform, safe error category, and a trace or correlation ID that does not reveal user data. Compare the affected cohort and reproduce a known flow. Add a regression test and verify the fixed build under the same conditions. For offline apps, measure sync delay and conflict resolution in addition to screen speed. Monitoring helps an operator investigate; it does not replace user support or privacy review.

Performance indicators should connect to user impact. Track cold start, response latency, failed sync, crash rate, and task completion with clear definitions. Tag results with app version and platform, sample carefully, and redact sensitive values. Optimize the measured slow path instead of caching every screen. A fast response with stale data can be worse than a slightly slower truthful state. For offline use, measure time-to-sync and conflict rate. When the signal changes after a release, compare the cohort and restore the same workflow in a controlled environment before attributing cause.

Observability needs a baseline and a question. A crash rate may rise because of a specific release, a device family, or an API outage; group signals by safe dimensions and compare the affected cohort. Tie a trace or correlation ID across the client and server without putting tokens or user text in the ID. Define a slow-operation threshold and a user outcome, such as a saved task, before optimizing. If you sample, understand which events can be missed. Use a rollback or pause decision when data integrity or user safety is at risk, not only when a chart looks bad.
""",
      'code': r"""Release: 1.4.2
Signal: sync failures rose after rollout to 20%
Check: platform, API status, queue depth, redacted error class
Action: pause rollout if data loss risk appears
""",
      'lang': 'text',
    },
    {
      'name': 'Builds, signing, distribution, and release operations',
      'body': r"""A release turns reviewed source into an artifact, combines it with environment configuration, distributes it to a cohort, and checks the result. Native app signing and store submission are platform-specific; a web release has different packaging and rollback mechanics. Build reproducibly where possible and record commit, dependency versions, artifact identity, and migration behavior. Use staged rollout when supported and watch error, latency, and task-success signals. Define a rollback or forward-fix path before user data depends on a new schema. Failure mode and diagnosis: the submitted build passes local tests but the production build cannot reach the API. Compare bundle configuration, signing, environment endpoints, permissions, min OS/browser support, and the exact artifact hash. Verify the release in a test channel and monitor the first cohort. Keep secrets in deployment configuration, not in the package. Store policies and review requirements change, so confirm the latest platform documentation before submission.

A release pipeline separates source change, build artifact, environment config, distribution, and runtime observation. Native distribution includes signing and store-specific validation; web delivery may use a CDN and staged deployment. Record the exact artifact and migration behavior, test on a non-production channel, and define a rollback threshold. If a schema or local database migration is not reversible, prefer an expand-and-contract plan or a forward-fix path. Track crash and task-success signals after release. A review approval from a store does not prove accessibility or security, and a successful CI run does not prove production behavior.

Release operations include more than upload. Verify the artifact, environment configuration, signing, API compatibility, migration behavior, permissions, store disclosure, and support contact. A staged rollout can limit exposure where the platform supports it, but define what signal stops expansion. If an app migrates local data, retain a recovery or forward-fix path. Test an install, update, and rollback or reinstall on representative devices. Keep build metadata and crash signals tied to the release version. Confirm current store guidelines at submission time instead of relying on an old tutorial.
""",
      'code': r"""Source -> build artifact -> signed release -> test cohort -> monitored rollout
Config belongs to the environment; release record names artifact and checks
""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A user abandons a multi-step onboarding flow',
      'problem': 'People complete the first screen but stop before the account is useful.',
      'steps': [
        {
          'text': 'Map the task, required fields, and the decision that each step supports.',
          'code': 'Separate necessary data from optional personalization.',
          'lang': 'text',
        },
        {
          'text': 'Add loading, validation, retry, and saved states without clearing entered values.',
          'code': 'Test invalid email and an interrupted request.',
          'lang': 'text',
        },
        {
          'text': 'Run a keyboard/screen-reader walkthrough and test text scaling.',
          'code': 'Check focus and error announcement.',
          'lang': 'text',
        },
        {
          'text': 'Measure task completion and failure categories, not raw keystrokes.',
          'code': 'Keep analytics data minimal.',
          'lang': 'text',
        },
        {
          'text': 'Observe one user attempt and list the step, decision, data, and failure recovery. Turn each into an acceptance check before estimating implementation.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'An offline note syncs twice after reconnect',
      'problem': 'A field worker saves a visit note with no network, then sees duplicates later.',
      'steps': [
        {
          'text': 'Persist a client-generated operation ID and pending status locally.',
          'code': 'Keep the note recoverable after process termination.',
          'lang': 'text',
        },
        {
          'text': 'Send through a bounded retry and server idempotency check.',
          'code': 'Do not treat timeout as proof the server did nothing.',
          'lang': 'text',
        },
        {
          'text': 'Model synced, conflict, and needs-attention states in the UI.',
          'code': "Preserve the user's entered note.",
          'lang': 'text',
        },
        {
          'text': 'Test duplicate tap, reconnect, app restart, and a server conflict.',
          'code': 'Verify one canonical record.',
          'lang': 'text',
        },
        {
          'text': 'Draw the UI, domain, and data boundary for one feature. Move one pure rule into a unit-tested use case and keep the interface simple.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A crash rises after a staged release',
      'problem': 'Crash reports increase for one OS/device cohort after a new build.',
      'steps': [
        {
          'text': 'Compare artifact version, platform, crash class, rollout cohort, and user task.',
          'code': 'Avoid exporting personal content to logs.',
          'lang': 'text',
        },
        {
          'text': 'Reproduce the failing path on a representative test device.',
          'code': 'Check configuration, migration, and permission state.',
          'lang': 'text',
        },
        {
          'text': 'Pause rollout if user data or core task completion is at risk.',
          'code': 'Keep the decision tied to an observable threshold.',
          'lang': 'text',
        },
        {
          'text': 'Ship a regression test and verify the same signal improves.',
          'code': 'Keep the first failure as evidence.',
          'lang': 'text',
        },
        {
          'text': 'Use a network call that times out after a server write. Verify the operation ID, persisted pending state, safe retry, and user-visible resolution.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A photo permission is requested before the user needs it',
      'problem': 'New users see a broad permission prompt before they understand its purpose.',
      'steps': [
        {
          'text': 'Map the feature that needs the photo and the minimum required access.',
          'code': 'Offer an alternate path when access is denied.',
          'lang': 'text',
        },
        {
          'text': 'Ask in context with a short reason and respect the OS permission result.',
          'code': 'Do not loop the prompt after denial.',
          'lang': 'text',
        },
        {
          'text': 'Test denied, limited, revoked, and granted states.',
          'code': 'Confirm no sensitive photo data enters analytics.',
          'lang': 'text',
        },
        {
          'text': 'Review platform policy and app privacy disclosures before release.',
          'code': 'Keep platform-specific requirements separate.',
          'lang': 'text',
        },
        {
          'text': 'Roll out to a test cohort and compare crashes, latency, and the target user task against a baseline; pause if an agreed failure threshold is crossed.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Building screens before defining the user outcome',
      'wrong': 'Add pages and buttons because the feature request names them.',
      'right': 'Describe the user, task, starting state, success evidence, and failure path first.',
      'why': 'A screen count does not establish task success. Catch it by observing one user attempt and tracking where state, permissions, or language block completion. Ask a user to complete the task without coaching. Record which decision or error recovery they cannot understand, then update the acceptance example.',
    },
    {
      'title': 'Letting every screen own its own network state',
      'wrong': 'Put API calls, caching, and business rules in each UI component.',
      'right': 'Keep a clear boundary for state and data access and test the domain decision independently.',
      'why': 'Duplicated request logic drifts and becomes hard to test. Draw one data-flow diagram and trace a single failure through UI, domain, and data layers. Test the core rule with a fake repository and one integration contract. Remove a layer if it adds no isolation or test value.',
    },
    {
      'title': 'Treating offline as a cache toggle',
      'wrong': 'Show the last stored value without saying whether it is current.',
      'right': 'Define freshness, queued writes, conflict behavior, and a user-visible sync state.',
      'why': 'Stale data can cause the wrong action. Catch it by testing app restart, reconnect, duplicate requests, and a conflict with newer server state. Use a restart and reconnect test to verify the pending state and conflict. Do not label stale content as current.',
    },
    {
      'title': "Testing only on the developer's device",
      'wrong': 'Release after a successful run on one phone and screen size.',
      'right': 'Test representative platforms, sizes, permissions, network conditions, and assistive technology.',
      'why': 'Runtime and accessibility behavior vary. Catch it with a risk-based device matrix and a short set of automated boundary tests plus manual flow checks. Add one test for the failing device/platform boundary and reproduce it on a representative form factor. Do not hide the defect by retrying a flaky suite.',
    },
    {
      'title': 'Logging too much to debug a failure',
      'wrong': 'Send raw request bodies, tokens, or user text to analytics.',
      'right': 'Use redacted error categories, correlation IDs, and safe operational context.',
      'why': 'Diagnostic convenience can expose private data. Catch it by inspecting emitted events and built bundles before release and testing account separation. Inspect logs, analytics payloads, local storage, and build artifacts before release. Replace sensitive fields with safe categories and correlation IDs.',
    },
  ],
  'interview': [
    {
      'q': 'How do you turn a broad feature request into an app plan?',
      'a': 'Identify the user and task, observe the current workflow, define an outcome and acceptance examples, and then build a thin slice across UI, data, tests, and recovery.',
    },
    {
      'q': 'How would you structure a growing app?',
      'a': 'Keep UI state, domain rules, and data access boundaries clear. Start with the smallest structure that makes changes and tests understandable, and add abstractions only when they earn their cost.',
    },
    {
      'q': 'What UI states should a network-backed screen handle?',
      'a': 'At minimum loading, success, empty, validation error, permission denied, offline/timeout, and retry or conflict where relevant. Preserve user input and explain the next action.',
    },
    {
      'q': 'How do you design offline behavior?',
      'a': 'Choose which data is safe to cache, define freshness and sync status, persist pending writes, and resolve conflicts. Test process restart, duplicate retries, and reconnect.',
    },
    {
      'q': 'What is a balanced testing strategy?',
      'a': 'Use unit tests for domain rules, integration tests for seams such as API/storage, and a smaller set of end-to-end flows. Add device, network, and accessibility checks based on risk.',
    },
    {
      'q': 'How do you protect an app session token?',
      'a': 'Avoid source and analytics logs, use platform-appropriate secure storage, send it only over the intended channel, and enforce authorization on the server for every resource.',
    },
    {
      'q': 'How do you ask for a sensitive device permission?',
      'a': 'Request it when a user reaches the feature that needs it, explain why, ask for the minimum scope, and preserve a usable fallback after denial.',
    },
    {
      'q': 'Which app metrics would you monitor after release?',
      'a': 'Crash-free sessions, latency, failed operations, sync delay, and completion of a defined user task, tied to a release cohort and safe error categories.',
    },
    {
      'q': 'What should a release record contain?',
      'a': 'Reviewed commit, artifact identity, environment configuration boundary, tests, signing/distribution channel, rollout cohort, migration risk, and rollback or forward-fix condition.',
    },
    {
      'q': 'How do you design for accessibility across platforms?',
      'a': 'Use platform guidance for semantics, focus, text sizing, and assistive technology, then verify with actual device tools. WCAG is a web standard; mobile-native techniques may differ.',
    },
  ],
  'practice': [
    {
      'task': 'Build a small app flow with loading, empty, error, saved, and retry states for one real task.',
      'good': 'Each state tells the user what happened and what to do next, and a test covers the success and error paths.',
    },
    {
      'task': 'Add a local outbox for one offline-safe write and make reconnect processing idempotent.',
      'good': 'A process restart and duplicated event do not lose or duplicate the canonical record; conflicts are visible.',
    },
    {
      'task': 'Prepare a release checklist for a staged mobile or web deployment, including privacy and rollback checks.',
      'good': 'The checklist names platform-specific steps, artifact/config identities, smoke tests, telemetry, and the condition to stop rollout.',
    },
  ],
  'next': [
    [
      'Android app architecture guide',
      'https://developer.android.com/topic/architecture',
    ],
    [
      'MDN Progressive Web Apps',
      'https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps',
    ],
    [
      'OWASP Application Security Verification Standard',
      'https://asvs.owasp.org/',
    ],
    [
      'W3C WCAG 2.2',
      'https://www.w3.org/TR/WCAG22/',
    ],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: field-service scheduling app',
    'context': 'This illustrative case describes a generic maintenance service, not a named company. Technicians use a mobile app to view assigned visits, record notes when offline, and sync them after connectivity returns. Dispatch and identity systems remain separate authorities. Use a fictional schedule and synthetic learner account. Keep identity authority outside the illustrative client unless a verified integration is explicitly in scope.',
    'flow': [
      {
        'text': 'Show the next assigned visit with a clear time and source freshness.',
        'code': 'Display last synced time.',
        'lang': 'text',
      },
      {
        'text': 'Allow a note to be saved locally with a unique operation ID.',
        'code': 'Pending -> syncing -> synced or conflict',
        'lang': 'text',
      },
      {
        'text': 'Sync with the server when network returns and reconcile the assignment version.',
        'code': 'No blind duplicate POST after timeout.',
        'lang': 'text',
      },
      {
        'text': 'Monitor safe error classes and release cohort to catch data-loss risk.',
        'code': 'Do not send note text to analytics.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'Two copies of a visit note appear after reconnect.',
        'why': 'The app retried a write after an ambiguous timeout without idempotency.',
        'fix': 'Use a stable operation ID and verify the canonical server record before retrying.',
      },
      {
        'what': 'A technician cannot finish a task on a small screen.',
        'why': 'Controls and labels were reviewed only in one device mode.',
        'fix': 'Test focus, text scaling, keyboard, and assistive technology on representative devices.',
      },
      {
        'what': 'Support cannot identify which version lost sync state.',
        'why': 'Logs omit release and safe operation context or include only a raw exception.',
        'fix': 'Record build/cohort, correlation ID, sync state, and redacted error category; keep private note contents out.',
      },
    ],
    'question': 'Which system owns visit assignment, and how does the app show a pending note without claiming it is saved remotely?',
  },
  {
    'title': 'Sector deployment pattern: education course planner',
    'context': 'This illustrative case describes a generic education app, not a named school or institution. Learners save a weekly schedule, see reminders, and use an accessible web or mobile interface across devices. Course records and identity are managed by separate systems. Define a single release decision owner and the measured signals. A rollout should stop for data-loss risk even if the app remains installable.',
    'flow': [
      {
        'text': 'Model courses and schedule rules independently of screen layout.',
        'code': 'Course ID, time, locale, reminder preference',
        'lang': 'text',
      },
      {
        'text': 'Render a day/week view with clear empty and conflict states.',
        'code': 'Keyboard and screen reader path included.',
        'lang': 'text',
      },
      {
        'text': 'Store the user preference and sync through an authorized API.',
        'code': 'Avoid collecting unrelated profile data.',
        'lang': 'text',
      },
      {
        'text': 'Release to a test cohort and watch completion, crash, and sync signals.',
        'code': 'Use privacy-safe event names.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A reminder appears at the wrong time after travel.',
        'why': 'The app stores a display string instead of a time-zone-aware schedule rule.',
        'fix': 'Store a defined local schedule/time-zone policy and test a time-zone change and daylight transition.',
      },
      {
        'what': 'A course conflict warning is missed by a screen reader.',
        'why': 'The message is only communicated by color or a transient animation.',
        'fix': 'Expose a semantic status, announce the conflict, and test with assistive technology.',
      },
      {
        'what': "A release duplicates a learner's saved schedule.",
        'why': 'Migration or sync replay created records twice.',
        'fix': 'Use stable identifiers, idempotent migration, and a restore/replay test before rollout.',
      },
    ],
    'question': 'Which task-success and accessibility checks must pass before a schedule reminder is sent?',
  },
]

PROJECTS = [
  {
    'title': 'A local-first task app',
    'brief': 'Build a small task app that can save a task without network and sync safely when connectivity returns.',
    'time': 'Two weekends',
    'stack': 'Flutter or React Native, local persistence, mock API, test runner',
    'steps': [
      {
        'text': 'Define the task fields and state transitions before drawing screens.',
        'code': 'draft -> saved locally -> syncing -> synced or conflict',
        'lang': 'text',
      },
      {
        'text': 'Build one screen with loading, empty, error, and saved states.',
        'code': 'Keep labels and validation accessible.',
        'lang': 'text',
      },
      {
        'text': 'Persist a stable operation ID and queue offline writes.',
        'code': 'Do not store credentials in plain app state.',
        'lang': 'text',
      },
      {
        'text': 'Test duplicate taps, app restart, reconnect, and server conflict.',
        'code': 'Verify one canonical task.',
        'lang': 'text',
      },
      {
        'text': 'Add redacted metrics for sync failure and task completion.',
        'code': 'No task text in analytics.',
        'lang': 'text',
      },
    ],
    'done': [
      'A task survives process restart while offline.',
      'A retried request does not create a duplicate task.',
      'A conflict is visible and recoverable.',
      'A keyboard/screen-reader walkthrough can create and edit a task.',
    ],
    'learn': 'Offline behavior is a data consistency contract, not merely cached UI. An offline task persists after process restart and syncs once; duplicate submission and conflict are visible and recoverable.',
  },
  {
    'title': 'A secure API-backed directory app',
    'brief': 'Build a searchable directory client with login, role-aware results, pagination, and one accessible detail flow.',
    'time': 'One weekend',
    'stack': 'React Native or web client, mock REST API, secure token storage',
    'steps': [
      {
        'text': 'Define the API contract and object-level permission rules.',
        'code': 'Use two sample accounts with different access.',
        'lang': 'text',
      },
      {
        'text': 'Build search, loading/empty/error, and pagination states.',
        'code': 'Use a stable cursor if the API provides one.',
        'lang': 'text',
      },
      {
        'text': "Store session credentials using the platform's recommended secure mechanism.",
        'code': 'Never ship a privileged server key in the app.',
        'lang': 'text',
      },
      {
        'text': 'Test authorization denial, token expiry, and a network retry.',
        'code': 'Do not repeat a write blindly.',
        'lang': 'text',
      },
      {
        'text': 'Inspect logs and analytics for sensitive fields.',
        'code': 'Keep error categories and correlation IDs only.',
        'lang': 'text',
      },
    ],
    'done': [
      "An account cannot read another user's restricted record.",
      'A screen remains usable when the API returns no results or an error.',
      'Credentials do not appear in source, build bundle, or logs.',
      'The core directory flow works with keyboard/assistive technology.',
    ],
    'learn': 'Client UI can improve usability, but the server remains the authority for access decisions. Two test accounts demonstrate object-level authorization; tokens and private records do not appear in bundles, logs, or analytics.',
  },
  {
    'title': 'A tested release pipeline for a small app',
    'brief': 'Prepare a build-to-release workflow with repeatable tests, a pilot cohort, and a clear rollback/forward-fix decision.',
    'time': 'A weekend',
    'stack': 'GitHub Actions or equivalent CI, test suite, staging channel, release notes',
    'steps': [
      {
        'text': 'Build an artifact from a reviewed commit and record dependency versions.',
        'code': 'Separate secrets and environment config.',
        'lang': 'text',
      },
      {
        'text': 'Run unit, integration, accessibility, and critical end-to-end checks.',
        'code': 'Keep one representative offline/reconnect case.',
        'lang': 'text',
      },
      {
        'text': "Sign/package using the selected platform's current release steps.",
        'code': 'Do not copy store-specific rules across platforms.',
        'lang': 'text',
      },
      {
        'text': 'Release to a test cohort and monitor crashes, latency, and task completion.',
        'code': 'Define a pause threshold.',
        'lang': 'text',
      },
      {
        'text': 'Exercise rollback or forward-fix in staging with a data migration case.',
        'code': 'Keep the previous artifact identity.',
        'lang': 'text',
      },
    ],
    'done': [
      'The release can be tied to a source commit and artifact identity.',
      'A smoke-test report names the tested platform and conditions.',
      'A cohort metric and pause threshold are defined.',
      'The recovery plan accounts for data that cannot be rolled back safely.',
    ],
    'learn': "A release process is part of the app's architecture because config, data migrations, and rollback shape what users experience. The release artifact ties to a commit and has test results, a staged cohort, monitoring thresholds, and a rehearsed recovery plan.",
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'system design',
  'practical',
  'system design',
  'debugging',
  'security',
  'reliability',
  'practical',
  'system design',
  'reliability',
]

DIAGRAMS = {
  "concept": {
    'Architecture, UI, domain, and data boundaries': {
      "svg": chain([
          {
            't': 'User action',
            's': 'intent and input',
            'f': 'fails when the task is not understood',
          },
          {
            't': 'UI state',
            's': 'loading, ready, error, saved',
            'f': 'fails when transitions are implicit',
          },
          {
            't': 'Domain rule',
            's': 'validate and decide next action',
            'f': 'fails when logic lives only in a screen',
          },
          {
            't': 'Data boundary',
            's': 'local store, API, or both',
            'f': 'fails when auth and retries are mixed',
          },
          {
            't': 'Observed outcome',
            's': 'success, pending, conflict, error',
            'f': 'fails when telemetry leaks private data',
          },
        ]),
      "caption": 'A user action crosses the interface, domain rule, and data boundary, then returns a state the UI can explain.',
      "steps": steps(*(('User action', 'A person tries to complete a task.', 'The app names the input and starting condition.', 'A vague feature request can miss the real decision.'), ('UI state', 'The view shows what the app knows now.', 'The user can see loading and recovery choices.', 'A spinner alone can hide an error or stale value.'), ('Domain rule', 'A testable use case decides what the input means.', 'The rule returns a result the view can render.', 'Business logic hidden in UI handlers is hard to test.'), ('Data boundary', 'The repository chooses local or remote source and handles auth.', 'State returns with version/freshness when needed.', 'A timeout may not mean the server did nothing.'), ('Observed outcome', 'The app records a safe result category and release context.', 'The team can detect a regression.', 'Raw user content or tokens in logs expose private data.'))),
    },
    'Builds, signing, distribution, and release operations': {
      "svg": chain([
          {
            't': 'Need and acceptance',
            's': 'user outcome and testable example',
            'f': 'fails when success is only screen count',
          },
          {
            't': 'Reviewed source',
            's': 'change and tests are known',
            'f': 'fails when the build is not tied to review',
          },
          {
            't': 'Build artifact',
            's': 'reproducible package and config boundary',
            'f': 'fails when secret config is bundled',
          },
          {
            't': 'Pilot release',
            's': 'limited cohort and rollback plan',
            'f': 'fails when migration cannot move back',
          },
          {
            't': 'Production signals',
            's': 'crashes, latency, task completion',
            'f': 'fails when telemetry is too broad or missing',
          },
        ]),
      "caption": 'A reviewed source becomes a tested artifact, then a limited rollout is watched against user and system signals.',
      "steps": steps(*(('Need and acceptance', 'Start with the task and observable outcome.', 'The example guides a thin vertical slice.', 'A feature request can describe implementation, not user value.'), ('Reviewed source', 'Build from a reviewed change with relevant tests.', 'The source revision is traceable.', 'A local-only build has no reproducible review evidence.'), ('Build artifact', 'Record the package and its environment configuration.', 'The same artifact can be tested and distributed.', 'Secret configuration must not be shipped in the package.'), ('Pilot release', 'Start with a cohort or safe distribution channel where supported.', 'The team can pause before a broad failure.', 'Data migrations may make a code rollback unsafe.'), ('Production signals', 'Watch task success, error classes, crashes, and latency.', 'The next decision uses user impact and system evidence.', 'Overcollection can create privacy risk without better diagnosis.'))),
    },
  },
}

VIDEOS = {
  'User needs, scope, and a thin usable slice': {
    'id': '4ustZu8J1lI',
    'title': 'Mobile App Development – Full Overview',
    'channel': 'Jameson Saunders',
    'length': '4:54',
    'views': '582',
    'why': 'A short overview to orient yourself to mobile app work. Use the rest of the page for platform distinctions, testing, accessibility, and release details.',
  },
  'Architecture, UI, domain, and data boundaries': {
    'id': 'Nism7uG2QpU',
    'title': "Google's Recommended App Architecture Explained (Android & iOS)",
    'channel': 'Andrey Tech',
    'length': '9:21',
    'views': '3.5k',
    'why': "A platform-specific architecture explanation. Compare the boundaries with Android's current guide and adapt only the ideas that fit your stack.",
  },
  'UI state, navigation, forms, and accessibility': {
    'id': 'XCifkDC0yXA',
    'title': 'React Native Crash Course 2026 - Build a Complete Mobile App',
    'channel': 'Traversy Media',
    'length': '1:38:35',
    'views': '229k',
    'why': 'A full React Native build with UI and navigation examples. It is one framework choice, not a universal app architecture prescription.',
  },
  'Networking, authentication, persistence, and offline behavior': {
    'id': 'Ulhn_Pp5bMo',
    'title': 'Build an Offline First App using Flutter, Node, Bloc, Express, TypeScript, Docker and PostgreSQL!',
    'channel': 'Rivaan Ranawat',
    'length': '6:00:06',
    'views': '50k',
    'why': 'A long Flutter offline-first build. Use it to see persistence and sync decisions, then test the idempotency and conflict behavior your app actually needs.',
  },
  'Testing strategy, devices, and release confidence': {
    'id': 'RDY6UYh-nyg',
    'title': 'Flutter Testing For Beginners - The Ultimate Guide',
    'channel': 'Robert Brunhage',
    'length': '13:04',
    'views': '67k',
    'why': 'A Flutter testing overview. Translate the test boundaries to your chosen stack and include device, network, and accessibility checks.',
  },
  'Privacy, permissions, and application security': {
    'id': 'B_lk9u3Sk3w',
    'title': 'What Is Mobile App Security Testing? An Introduction to Mobile AppSec',
    'channel': 'NowSecure',
    'length': '9:26',
    'views': '139',
    'why': "An introduction to mobile app security testing from NowSecure. Pair it with MASVS/ASVS and threat-model the app's own data and permissions.",
  },
  'Performance, crashes, and user outcome monitoring': {
    'id': 'tbK_rZ90FFw',
    'title': 'Mobile Application Monitoring 101 with Lazar Nikolov',
    'channel': 'Android Worldwide',
    'length': '28:09',
    'views': '343',
    'why': 'A mobile monitoring overview focused on Sentry. Use it for crash and performance concepts; keep telemetry minimal and privacy-safe.',
  },
  'Builds, signing, distribution, and release operations': {
    'id': 'pYb0-U653hs',
    'title': 'How to Publish Flutter Apps: Step-by-Step App Store + Google Play Tutorial',
    'channel': 'DevVibe',
    'length': '8:17',
    'views': '10k',
    'why': 'A Flutter distribution walkthrough across stores. Treat store submission mechanics as platform-specific and confirm current signing and review rules.',
  },
}

# the four standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Push notifications",
  "body": "A push notification is a message to a service, not to a device: the app registers a device token with APNs or FCM, your backend stores the token against the user, and the send is a request to the platform that may or may not reach a phone that may or may not show it. Treat delivery as best effort, because that is what it is. Ask for the permission at the moment the user understands what it buys, never on first launch, and offer a way to turn categories off rather than one master switch. The token is not stable: it changes on reinstall, restore and some OS updates, so refresh it on every launch and delete the tokens the platform reports as unregistered. The payload is small and mostly a routing instruction: an id, a type, a deep link, and enough text for the lock screen. Put the sensitive content behind a fetch rather than in the payload, since a notification sits on a lock screen. On Android, route through notification channels so a user can silence one kind of message without silencing all of them.",
  "code": r'''// client: register, refresh, and send the token to your backend
import messaging from '@react-native-firebase/messaging';

async function registerForPush(sendTokenToBackend) {
  const status = await messaging().requestPermission();          // ask when it makes sense
  if (status !== messaging.AuthorizationStatus.AUTHORIZED) return null;

  const token = await messaging().getToken();
  await sendTokenToBackend(token);                               // store per device

  messaging().onTokenRefresh((next) => sendTokenToBackend(next)); // tokens rotate

  messaging().onMessage(async (remote) => {
    // foreground: the OS does not show it, so the app decides
    showInAppBanner(remote.notification.title, remote.data.deepLink);
  });
}

// server: a small payload that routes, and nothing sensitive on a lock screen
const payload = {
  token,
  notification: { title: 'Order shipped', body: 'Arriving Thursday' },
  data: { type: 'order', id: 'ord_01J8X4', deepLink: 'app://orders/ord_01J8X4' },
  android: { priority: 'high', notification: { channelId: 'orders' } },
};''',
  "lang": "javascript"},
 {"name": "Deep links",
  "body": "A deep link is a URL that opens a screen inside the app rather than a page in a browser, and there are three ways to do it. A custom scheme (myapp://orders/42) is the easiest and the least safe, because any app can register the same scheme and receive the link. A verified link, Universal Links on iOS and App Links on Android, uses an https URL that the OS only opens in your app after it has fetched a file from your domain proving ownership, which is the version to ship. Deferred deep links handle the case where the app is not installed: the link goes to the store, the install happens, and the app reads the pending link on first launch, which needs a fingerprinting or attribution service because the OS will not do it for you. In code, the work is a router that maps a URL to a screen with parameters, one place that handles a link whether it arrived cold, warm or from a notification, and a fallback to the web page when the app cannot route it.",
  "code": r'''// one router for cold start, warm start and notification taps
import { Linking } from 'react-native';

const ROUTES = [
  { pattern: /^https:\/\/app\.example\.com\/orders\/([A-Za-z0-9_]+)$/,
    screen: 'OrderDetail', params: (m) => ({ id: m[1] }) },
  { pattern: /^https:\/\/app\.example\.com\/c\/([a-z0-9-]+)$/,
    screen: 'Collection', params: (m) => ({ slug: m[1] }) },
];

export function route(url, navigate) {
  const clean = url.split('?')[0];
  for (const r of ROUTES) {
    const m = clean.match(r.pattern);
    if (m) return navigate(r.screen, r.params(m));
  }
  return navigate('WebFallback', { url });          // never a dead end
}

// cold start: the app was launched by the link
Linking.getInitialURL().then((url) => url && route(url, navigate));

// warm start: the app was already running
Linking.addEventListener('url', ({ url }) => route(url, navigate));''',
  "lang": "javascript"},
 {"name": "Feature flags and remote config",
  "body": "A feature flag decouples deploy from release, which is the property that makes mobile development bearable: you ship the code on the store schedule and turn it on when it is safe. Four kinds earn their keep. A release flag hides unfinished work behind a default of off. A kill switch turns a misbehaving feature off without a store review. An experiment flag splits traffic by a stable hash of the user id, so a user stays in one arm. A permission flag gates a feature by plan or role. The discipline that keeps this from collapsing is lifecycle: every flag has an owner, a default that is safe when the config service is unreachable, and a removal date, because a codebase with two hundred live flags is a codebase where nobody can tell what is on. Evaluate on the client for UI and on the server for anything that costs money or protects data, since a client flag is a suggestion a modified app can ignore. Cache the config, and always have the offline path defined.",
  "code": r'''// a flag service with a safe default and a stable per-user bucket
const DEFAULTS = { new_checkout: false, checkout_v2_pct: 0 };

export async function loadFlags(userId) {
  try {
    const res = await fetch(`${CONFIG_URL}/flags?env=${ENV}`, { cache: 'no-store' });
    return { ...DEFAULTS, ...(await res.json()) };      // defaults win if the service is down
  } catch {
    return DEFAULTS;                                    // offline: the shipped behaviour
  }
}

export function inRollout(flag, userId, pct) {
  let h = 0;
  for (const ch of `${flag}:${userId}`) h = (h * 31 + ch.charCodeAt(0)) % 1000;
  return h < pct * 10;                                  // same user, same arm, every launch
}

// usage: the flag decides presentation, the server decides money
const flags = await loadFlags(user.id);
if (flags.new_checkout && inRollout('new_checkout', user.id, flags.checkout_v2_pct)) {
  return <NewCheckout />;
}
return <Checkout />;''',
  "lang": "javascript"},
 {"name": "Platform guidelines (HIG, Material)",
  "body": "Every platform has a design language and a set of behaviours users have already learned, and a cross-platform app that ignores both feels foreign on both. The parts that matter most are not visual. Back navigation: Android has a system back gesture and a hardware back button, and an app that intercepts it without a way out traps the user. Permission prompts: iOS requires a purpose string and rejects vague ones at review, and Android wants the request tied to a visible action. Type and spacing scales that respect the system font size setting, because a user who set larger text did it because they need it. Touch targets around 44 points on iOS and 48 dp on Android, which is bigger than most designers draw. Dark mode as a real theme rather than an inverted filter. And the platform's own accessibility APIs, labels, roles and focus order, which are also what the screen reader uses. Sharing the business logic across platforms is right; sharing the navigation chrome is how an app ends up feeling wrong on both.",
  "code": r'''// platform behaviours behind one interface, so the screens stay shared
import { Platform, BackHandler, AccessibilityInfo } from 'react-native';

export const chrome = {
  touchTarget: Platform.select({ ios: 44, android: 48, default: 48 }),

  // Android owns back; iOS expects a visible control and an edge swipe
  useBackHandler(onBack) {
    if (Platform.OS !== 'android') return () => {};
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      onBack();
      return true;                       // handled, so the app does not exit
    });
    return () => sub.remove();
  },

  // respect the system font scale instead of hard-coding a size
  scaled(base) {
    const factor = PixelRatio.getFontScale();
    return Math.min(base * factor, base * 1.6);   // a ceiling, so layouts do not break
  },

  announce(message) {
    AccessibilityInfo.announceForAccessibility(message);   // the same path a screen reader uses
  },
};''',
  "lang": "javascript"},
]
