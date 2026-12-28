# -*- coding: utf-8 -*-
"""Deep page: CI/CD."""
from diagrams import chain, steps

PAGE = {
 'title': 'CI/CD',
 'standfirst': 'The pipeline is the only road to production, and the interesting work is making that road boring.',
 'what': {
  'plain': 'Continuous integration means every change is built and tested against the main line automatically, so a broken change is found in minutes rather than at release. Continuous delivery means the same pipeline can put a known artefact into any environment, and deployment is a decision rather than a project. Together they replace the release night with a process that runs on every commit: build once, test, promote the same artefact through stages, and keep a way back.',
  'picture': 'A team ships weekly. Each release starts with a branch merge that takes two days, then a build on a laptop, then a hand-copied file to a server, then an evening of watching logs. The pipeline exists on paper: a Jenkins job that nobody trusts, so the real deploy is a person with credentials. When that person is on leave, nothing ships.',
  'aside': 'The test of a pipeline is not that it is green. It is that a stranger can deploy the main branch on a Tuesday afternoon and roll it back without asking anyone.',
 },
 'why': {
  'problem': 'A release process that depends on memory is a process that gets slower every month: branches live longer, merges get harder, and each deploy carries more risk, so deploys get rarer, which makes each one riskier. The pipeline is what breaks that loop, and it only works if it is the only path.',
  'before': 'Before pipelines, the artefact was whatever the build machine produced that night, and the difference between staging and production was a list of manual steps someone kept in their head. Rollback was a restore from backup, because the previous artefact no longer existed in a form anyone could deploy.',
  'aside': 'What you accept: pipeline work is unglamorous and the payoff is invisible until the day it matters, and a bad pipeline is worse than none because it gives false confidence. The reward is that deploying stops being an event.',
 },
 'concepts': [
  {'name': 'The pipeline as the only path to production',
   'body': 'A pipeline is a control only if there is no other route. If a person can still copy a file to a server, the pipeline describes an intention rather than the system, and the next incident will be fixed outside it. The practical version: production credentials exist only inside the pipeline, humans deploy by triggering it, and the exception path is a documented break-glass that leaves a record. That is what makes every other property true, including knowing what is running and being able to go back.',
   'lang': 'yaml',
   'code': """# The deploy job is the only holder of production credentials
deploy:
  environment: production
  needs: [build, test]
  permissions:
    id-token: write      # assume a role, store no key
    contents: read
  steps:
    - uses: actions/checkout@v4
    - run: ./deploy.sh --image "$IMAGE_DIGEST"   # digest, not a tag"""},
  {'name': 'Build once and promote the artefact',
   'body': 'The artefact that is tested must be the artefact that runs. Building again for production means the thing you verified and the thing you shipped differ by a compiler, a dependency resolution or a base image, and nobody can prove otherwise. The pattern is one build producing an immutable artefact tagged with the commit, referenced by digest, promoted through environments unchanged. Configuration comes from the environment, never from a rebuild, and a rebuild for a config change is the smell that the boundary is in the wrong place.',
   'lang': 'bash',
   'code': """# Tag with the commit for humans, deploy by digest for certainty
docker build -t registry.example.com/app:${GIT_SHA} .
docker push registry.example.com/app:${GIT_SHA}

DIGEST=$(docker inspect --format='{{index .RepoDigests 0}}' registry.example.com/app:${GIT_SHA})
# deploy "$DIGEST" to staging, then to production: the same bytes"""},
  {'name': 'Tests that fail the build, and the ones that only warn',
   'body': 'A test suite in a pipeline has a job: to stop a change that is wrong. That requires a decision per test about whether its failure blocks, because a suite where everything blocks gets bypassed and a suite where nothing blocks is decoration. Fast deterministic tests block; flaky tests are quarantined and fixed rather than retried until green; slow suites run in parallel or after merge with a clear consequence. The most useful signal is time to feedback: if the pipeline takes forty minutes, people stop waiting for it and start merging on hope.',
   'lang': 'yaml',
   'code': """jobs:
  test:
    steps:
      - run: npm ci
      - run: npm test -- --ci          # blocks: deterministic, fast
      - run: npm run lint              # blocks: cheap, catches real mistakes
  integration:
    needs: test
    if: github.event_name == 'pull_request'
    steps:
      - run: ./scripts/integration.sh  # blocks on main, warns on a draft PR"""},
  {'name': 'Environments, secrets and configuration per stage',
   'body': 'The same artefact behaves differently in staging and production because of configuration, and that difference is where most "works in staging" incidents live. Configuration belongs in the environment, injected at deploy time, with a schema so a missing value fails the deploy rather than the first request. Secrets belong in a secret store the pipeline reads at runtime, never in the repository and never baked into an image, because an image is copied to registries and caches. The environment boundary should be a set of values and a set of credentials, and nothing else.',
   'lang': 'yaml',
   'code': """# Values per environment, secrets fetched at deploy time
env:
  DATABASE_URL: ${{ secrets.DATABASE_URL }}      # from the store, not the repo
  LOG_LEVEL: info
  FEATURE_FLAGS: "checkout_v2=false"
# A missing required value fails at startup, not on the first request"""},
  {'name': 'Deploy strategies: rolling, blue-green and canary',
   'body': 'A rolling deploy replaces instances in batches and is the default because it needs no extra capacity; its weakness is that two versions run at once, so the code has to tolerate that. Blue-green runs two full environments and switches traffic, which gives an instant switch back and costs double the capacity during the change. A canary sends a small share of traffic to the new version and watches error rate and latency before widening, which catches the failures that only appear under real load. The choice is about what you can measure: a canary without a good error signal is a slow rolling deploy.',
   'lang': 'yaml',
   'code': """# A canary that widens only when the metrics agree
strategy:
  canary:
    steps:
      - setWeight: 5
      - pause: {duration: 300}
      - analysis: {templates: [error-rate, p95-latency]}
      - setWeight: 25
      - pause: {duration: 600}
      - setWeight: 100"""},
  {'name': 'Migrations and backwards-compatible schema changes',
   'body': 'A deploy that changes code and schema at the same time cannot be rolled back, because the old code cannot run against the new schema and the new code cannot run against the old one. The way out is to separate the two: add the new column and backfill while the old code ignores it, deploy code that writes both, then read the new one, then remove the old. Each step is deployable and reversible on its own. This is the expand and contract pattern, and it is what makes a canary meaningful for a database-backed service.',
   'lang': 'sql',
   'code': """-- step 1: expand, additive only, old code unaffected
ALTER TABLE orders ADD COLUMN status_v2 text;

-- step 2: deploy code that writes both columns
-- step 3: backfill and verify counts
UPDATE orders SET status_v2 = status WHERE status_v2 IS NULL;

-- step 4: read status_v2, then stop writing status
-- step 5: contract, in a later release
ALTER TABLE orders DROP COLUMN status;"""},
  {'name': 'Rollback that is a deploy, not a repair',
   'body': 'The ability to go back is a property of the pipeline, not of a person with a backup. Rolling back means deploying the previous artefact, which requires that the artefact still exists, that the database change was compatible, and that the pipeline can do it in one action. A rollback that needs a manual restore takes an hour and loses data written since the backup. The practice: keep the last few artefacts, deploy by digest so the previous one is addressable, and rehearse the rollback before you need it.',
   'lang': 'bash',
   'code': """# Roll back by deploying the previous digest, through the same pipeline
aws ecs update-service --cluster prod --service api \\
  --task-definition api:41        # the revision that was running before

# Prove the path exists before the incident, not during it
./deploy.sh --image "$PREVIOUS_DIGEST" --dry-run"""},
  {'name': 'Pipeline security: OIDC, pinned actions and provenance',
   'body': 'A pipeline holds the credentials that can change production, which makes it the most valuable thing in the repository. Three controls do most of the work: federation instead of stored secrets, so the credential expires and is tied to a repository and branch; pinned action versions by commit SHA, so an upstream tag cannot be moved under you; and a record of what was built from which commit, so an artefact can be traced. The failure that gets exploited is a workflow that runs untrusted pull request code with production secrets available.',
   'lang': 'yaml',
   'code': """# Pin by SHA: a tag can be repointed, a commit cannot
- uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11  # v4.1.1
- uses: aws-actions/configure-aws-credentials@e3dd6a429d7300a6a4c196c26e071d42e034513  # v4
  with:
    role-to-assume: arn:aws:iam::123456789012:role/gh-deploy
    aws-region: ap-south-1
# pull_request from a fork: no secrets, no production role"""},
 ],
 'worked': [
  {'title': 'The deploy that could not be rolled back',
   'problem': 'A release adds a column, changes the code to read it, and drops the old column in the same deploy. Two hours in, the error rate triples. Rolling back to the previous image fails at startup because the old code selects a column that no longer exists.',
   'steps': [
    {'text': 'Stop the bleeding forward, not backwards: ship a hotfix that tolerates both schemas.',
     'code': """-- read COALESCE(status_v2, status), write both"""},
    {'text': 'Restore the dropped column and backfill it from the new one.',
     'code': """ALTER TABLE orders ADD COLUMN status text;
UPDATE orders SET status = status_v2 WHERE status IS NULL;"""},
    {'text': 'Rewrite the release as expand and contract, in three deploys.',
     'code': """-- add, deploy code writing both, then read new, then drop old"""},
    {'text': 'Add a pipeline check: a migration that drops or renames blocks unless the flag is set.',
     'code': """-- grep the migration for DROP|RENAME -> require --allow-destructive"""}],
   'final': 'A schema change split into reversible steps, and a pipeline rule that makes the destructive version a deliberate act. The next release can be rolled back by deploying the previous digest.'},
  {'title': 'Fifteen minutes to feedback, and nobody waiting',
   'problem': 'The pipeline takes forty minutes, mostly a serial test suite. Developers push and move on, come back to a red build they no longer have context for, and merge their own change on top. The build is green about half the time on main.',
   'steps': [
    {'text': 'Measure where the time goes, per job, before changing anything.',
     'code': """-- job durations from the last 100 runs, sorted"""},
    {'text': 'Split the suite: fast unit tests on every push, slow integration after merge.',
     'code': """unit: 4 min blocking, integration: 18 min on main"""},
    {'text': 'Parallelise the slow part across shards and cache dependencies.',
     'code': """strategy: matrix: shard: [1,2,3,4]"""},
    {'text': 'Make a red main a stop-the-line event, with the fix owned by the author.',
     'code': """-- revert first, fix later: a red main blocks everyone"""}],
   'final': 'A blocking suite under ten minutes, a slower one that runs where it does not block, and a team that reverts a broken main immediately. The pipeline is fast enough to wait for, so people wait for it.'},
  {'title': 'The canary that told the truth',
   'problem': 'A new version passes staging and fails in production for one in fifty requests: a cache key that collides under real traffic. A rolling deploy would have replaced the whole fleet before anyone noticed.',
   'steps': [
    {'text': 'Deploy to five percent of traffic and hold.',
     'code': """kubectl set image deploy/api api=registry/app@sha256:... 
# with the canary strategy pausing at 5 percent"""},
    {'text': 'Compare error rate and p95 latency against the stable version, not against yesterday.',
     'code': """-- two time series, same window, ratio not absolute"""},
    {'text': 'Read the failing requests, not just the count.',
     'code': """-- sample 20 errors: the same cache key on the same shard"""},
    {'text': 'Abort, fix the key, and re-run the same canary.',
     'code': """-- automatic abort on the error-rate threshold"""}],
   'final': 'A defect caught at five percent instead of a hundred, and a canary that was worth the extra step because the analysis was specific enough to name the bug.'},
  {'title': 'The release that took two days, and the one that took nine minutes',
   'problem': 'Releases happen weekly and take two days: a branch cut, a manual regression pass, a build on a shared machine, and a deploy window. The team wants to ship daily and cannot see what to change first.',
   'steps': [
    {'text': 'Write down the steps, in order, with the time each takes and who does it.',
     'code': """-- 2 days: 4h merge, 6h regression, 1h build, 3h deploy, rest waiting"""},
    {'text': 'Attack the waiting, not the working: the queue is the cost.',
     'code': """-- trunk-based branches under a day; regression automated per PR"""},
    {'text': 'Make the artefact immutable and promote it, so staging and production match.',
     'code': """-- build once per commit, deploy by digest"""},
    {'text': 'Deploy daily, deliberately, while it is boring.',
     'code': """-- frequency is the practice; the incident is the exam"""}],
   'final': 'A release that is nine minutes of pipeline and a decision. The two-day release was never a testing problem: it was a queue, and the queue was made of branches and waiting.'},
 ],
 'mistakes': [
  {'title': 'Building a second time for production',
   'wrong': """build in CI, then build again in the deploy job "to be sure\"""",
   'right': """build once, tag with the commit, deploy by digest""",
   'why': 'The second build can resolve different dependency versions, so the thing you tested is not the thing you shipped, and no amount of green builds proves otherwise. You catch it by comparing the deployed digest against the one the pipeline produced, and by making the deploy step refuse anything but a digest.'},
  {'title': 'Retrying a flaky test until it passes',
   'wrong': """retries: 3 on a test that fails intermittently""",
   'right': """quarantine the test, fix or delete it, and keep the blocking suite deterministic""",
   'why': 'A retry turns a real intermittent bug into a green build, and the suite stops being evidence of anything. You catch it by counting retried passes per week: a rising number is the signal that the suite is being used as a rubber stamp.'},
  {'title': 'Putting secrets in the repository or the image',
   'wrong': """an env file committed, or a build argument with a token""",
   'right': """a secret store read at deploy time, and federation for cloud access""",
   'why': 'An image is copied to registries and caches, and a repository keeps history, so a secret in either is a secret published. You catch it by scanning both the repository history and the image layers, and by rotating anything found before deciding how it got there.'},
  {'title': 'Shipping code and schema in one deploy',
   'wrong': """a migration that drops a column, with the code change in the same release""",
   'right': """expand and contract, across three deploys""",
   'why': 'The two are coupled in both directions, so the release has no working rollback and the canary cannot save you. You catch it by making destructive migrations fail the pipeline unless explicitly allowed, which forces the split at review time rather than at 2am.'},
  {'title': 'Letting the pipeline be optional',
   'wrong': """a manual deploy path kept "for emergencies\"""",
   'right': """a break-glass path that runs through the pipeline and leaves a record""",
   'why': 'The exception becomes the normal path under pressure, and everything the pipeline guarantees stops being true of production. You catch it by comparing what is deployed against what the pipeline last recorded: a difference is either a break-glass with a record or a finding.'},
 ],
 'interview': [
  {'q': 'What is the difference between continuous delivery and continuous deployment?',
   'a': 'Continuous delivery means every change that passes the pipeline is deployable, and the decision to release is a person pressing a button. Continuous deployment removes the button: a passing change goes to production automatically. Both need the same foundations, the difference is how much of the release decision is encoded and trusted. Most teams should earn continuous deployment rather than declare it.'},
  {'q': 'Why build once and promote?',
   'a': 'Because the artefact is the thing under test, and a rebuild is a different artefact: different dependency resolution, different base image digest, possibly a different compiler. Promoting the same digest through stages means what you verified is what runs, and rollback becomes possible because the previous digest still exists. Configuration and secrets are injected per environment, so nothing needs rebuilding to change environments.'},
  {'q': 'How do you make a database change safely in a pipeline?',
   'a': 'Separate schema and code, and make each step reversible. Expand: add the new column, nullable, while old code ignores it. Deploy code that writes both. Backfill and verify. Switch reads to the new column. Contract in a later release by dropping the old one. Each deploy can be rolled back, which is what makes a canary or a blue-green switch meaningful for a stateful service.'},
  {'q': 'Design a deployment pipeline for a service with a database and 50,000 requests a minute.',
   'a': 'Commit triggers build and unit tests, producing a digest-tagged image. Integration tests run against ephemeral infrastructure. The artefact is promoted to staging with production-like configuration, then to production by canary: five percent, analysis on error rate and p95 latency against the stable version, then twenty-five, then full. Migrations run as a separate pre-deploy step with the expand and contract discipline. Rollback is redeploying the previous digest, rehearsed. Credentials only through OIDC, actions pinned by SHA.'},
  {'q': 'How would you handle a monolith that takes forty minutes to test?',
   'a': 'Measure first: the split between waiting and running, and which tests are slow and which are flaky. Move fast deterministic tests to block on every push, run the slow suite in parallel shards with cached dependencies, and move the rest to a post-merge job with a clear consequence. Quarantine flaky tests instead of retrying them. The goal is a blocking suite short enough that people wait for it, because a suite people ignore is worse than a slow one.'},
  {'q': 'A deploy fails in production but staging was green. What do you check?',
   'a': 'First whether the artefact is the same digest, because a rebuild explains most of these. Then the configuration diff between environments, including missing values that default silently. Then the traffic shape: staging rarely has the concurrency that exposes a race or a cache collision. Then the data: production has rows staging does not. Then the infrastructure difference, such as instance size or a feature flag. The answer is usually one of those five, in that order.'},
  {'q': 'What does a good rollback story look like?',
   'a': 'The previous artefact is addressable and still exists, the pipeline can deploy it in one action, the schema change was compatible so the old code still runs, and the rollback has been rehearsed before the incident. A rollback that depends on a database restore is not a rollback, it is a recovery, and it loses the data written since the backup.'},
  {'q': 'Design the secrets handling for a multi-environment pipeline.',
   'a': 'No secrets in the repository, the image or the pipeline logs. A secret store per environment, with the pipeline identity allowed to read only its own environment. Federation instead of static cloud keys, so the credential is short-lived and tied to the repository and branch. A schema of required values so a missing one fails the deploy. Rotation on a schedule, and an audit of who read which secret.'},
  {'q': 'How do you stop a pipeline from becoming a rubber stamp?',
   'a': 'Keep the blocking suite fast and deterministic, so a red build is credible. Make a red main a stop-the-line event with revert first and fix later. Track flaky retries and quarantined tests as debt with an owner. And keep one path to production, so the pipeline is the only way anything ships: the moment there is a shortcut, the green build stops meaning what it claims.'},
  {'q': 'How do you secure a CI pipeline that deploys to production?',
   'a': 'Federated credentials scoped to the repository and branch, no long-lived keys. Actions and images pinned by commit SHA or digest, so an upstream change cannot silently alter the build. Untrusted pull requests run with no secrets and no production role. Least privilege on the deploy identity: it can update one service, not the account. And provenance: a record of which commit produced which digest, so an artefact can be traced back.'},
 ],
 'practice': [
  {'task': 'Write the pipeline for a containerised service: build, test, staging deploy, production canary, rollback.',
   'good': 'One build producing a digest, unit tests blocking, integration tests on ephemeral infrastructure, staging deploy of the same digest with production-like config, then a canary at five percent with analysis on error rate and latency before widening. Rollback is a parameter on the same pipeline that deploys the previous digest, and production credentials are only available to the deploy job through federation.'},
  {'task': 'Your team releases weekly and wants daily. What changes, in what order?',
   'good': 'First measure the release: how much is waiting and how much is work. Shorten branch life to under a day, automate the regression pass that takes the longest, make the artefact immutable so staging and production match, and then deploy daily while it is still boring. Rollback rehearsed before the frequency increases, because frequency without a way back is just more risk.'},
  {'task': 'A migration needs to rename a column in a live table with 200 million rows. Plan the deploys.',
   'good': 'Expand: add the new column nullable, deploy code that writes both and reads the old. Backfill in batches with a throttle, verifying counts. Deploy code that reads the new column, watching error rates. Stop writing the old column. Drop it in a later release after a backup. Five deploys, each reversible, none of which locks the table for long.'},
 ],
 'next': [
  ['AWS IAM', '/#/skill/iam'],
  ['AWS VPC', '/#/skill/vpc'],
  ['Fault tolerance', '/#/skill/fault-tolerance'],
  ['Linux', '/#/skill/linux'],
 ],
}

COMPANY = [
 {'title': 'The release that only one person could do',
  'context': 'A team of six shipped every Thursday. The deploy was a runbook of twenty steps: build on a shared machine, copy the artefact to two servers, run a migration by hand, restart the service, check three dashboards. One engineer had done it for two years. He took a two-week holiday, and the team shipped nothing.',
  'flow': [
   {'step': 'The runbook lived in one person\'s head, and the steps were manual.',
    'code': """-- 20 steps, 3 of them only he knew the order of"""},
   {'step': 'Nobody else had production credentials, so nobody could rehearse it.',
    'code': """-- access was the bottleneck, disguised as trust"""},
   {'step': 'The first attempt at automating it was a script that half-worked.',
    'code': """-- a script with the same manual ordering, no idempotence"""},
   {'step': 'The fix was a pipeline, built by the person who would be on leave.',
    'code': """-- build once, deploy by digest, migrate in a separate step"""}],
  'failures': [
   {'what': 'The process was knowledge rather than a pipeline.',
    'why': 'Nothing forced the steps to be written down as code, so the cost of a holiday was invisible until it happened.',
    'fix': 'Treat any deploy that only one person can perform as an incident waiting for a date, and make the pipeline the documentation.'},
   {'what': 'Credentials were the gate.',
    'why': 'Restricting production access to one person felt like safety and was the reason nobody could practise.',
    'fix': 'Give the pipeline the credentials and let people trigger it, so access is by action rather than by individual.'},
   {'what': 'The first automation copied the manual process.',
    'why': 'A script that repeats the steps in order inherits the fragility: it cannot be re-run and it has no way back.',
    'fix': 'Build the pipeline around idempotent steps and an immutable artefact, so a retry is safe and a rollback is a deploy.'}],
  'question': 'Which of your deploys could a new engineer complete tomorrow without you?'},
 {'title': 'The green build that shipped the wrong code',
  'context': 'A service deploys from a pipeline that builds an image on every push. Staging was verified, production was promoted, and a bug that had been fixed three days earlier appeared in production. The fix was in the repository. The image in production was built from a commit before it.',
  'flow': [
   {'step': 'The deploy job rebuilt the image instead of promoting the tested one.',
    'code': """docker build -t app:prod .   # in the deploy job"""},
   {'step': 'The build context was a checkout of main, and the job ran on a stale runner cache.',
    'code': """-- the dependency layer came from cache, the source from an older ref"""},
   {'step': 'Comparing digests showed staging and production were different images.',
    'code': """-- staging sha256:9f1c..., production sha256:4a07..."""},
   {'step': 'The fix was to deploy the digest and refuse anything else.',
    'code': """deploy --image "$STAGING_DIGEST"   # same bytes, promoted"""}],
  'failures': [
   {'what': 'Two builds for one release.',
    'why': 'Rebuilding is the intuitive way to "make sure", and it silently produces a different artefact that the tests never saw.',
    'fix': 'One build per commit, promote by digest, and make the deploy step reject a tag.'},
   {'what': 'Nothing compared what was tested with what was running.',
    'why': 'The pipeline reported stages, not identities, so both stages were green and neither was the same image.',
    'fix': 'Print and record the digest at every stage, and alert when the production digest is not one the pipeline produced.'},
   {'what': 'A runner cache made the build non-reproducible.',
    'why': 'A cached layer is a hidden input, so the same commit can produce different images on different days.',
    'fix': 'Build with a pinned base image digest and a lockfile, so the same commit produces the same artefact.'}],
  'question': 'Can you prove the thing running in production was built from the commit you think?'},
]

PROJECTS = [
 {'title': 'A pipeline that deploys by digest',
  'brief': 'Take a small containerised service and build a pipeline that builds once, tests, deploys the same digest to staging and production, and can roll back to the previous digest in one action.',
  'time': 'A weekend',
  'stack': 'GitHub Actions, Docker, a registry, one cloud environment',
  'steps': [
   {'text': 'Build and push an image tagged with the commit, and capture the digest.',
    'code': """DIGEST=$(docker inspect --format='{{index .RepoDigests 0}}' app:$GIT_SHA)"""},
   {'text': 'Run unit tests as a blocking job and integration tests against a throwaway service.',
    'code': """-- docker compose up -d, run, tear down"""},
   {'text': 'Deploy the digest to staging, then production, with the same command.',
    'code': """./deploy.sh --env staging --image "$DIGEST\""""},
   {'text': 'Add a rollback job that takes the previous digest from the deploy record.',
    'code': """./deploy.sh --env production --image "$PREVIOUS_DIGEST\""""}],
  'done': ['A deploy that names a digest, not a tag.', 'Staging and production running the same bytes.', 'A rollback that is one action and rehearsed.', 'A record of which commit produced which digest.'],
  'learn': 'Promotion is a property of identity, not of repetition: the same bytes through every stage is what makes a pipeline trustworthy.'},
 {'title': 'A canary with an abort condition',
  'brief': 'Add a canary stage to a deploy that sends five percent of traffic to the new version, compares error rate and p95 latency against the stable version, and aborts automatically on a threshold.',
  'time': 'A weekend',
  'stack': 'Kubernetes or a load balancer, Prometheus, a pipeline',
  'steps': [
   {'text': 'Deploy the new version alongside the stable one and shift five percent of traffic.',
    'code': """-- weighted routing or a second deployment with a small replica count"""},
   {'text': 'Define the abort condition in numbers before the deploy.',
    'code': """error_rate > 1.5x baseline OR p95 > 1.2x baseline for 5 minutes"""},
   {'text': 'Automate the comparison, and make the pipeline wait on it.',
    'code': """-- a query over the canary and stable series, same window"""},
   {'text': 'Widen on success, roll back on failure, and record both.',
    'code': """-- the abort is a deploy of the previous digest"""}],
  'done': ['A canary at a real traffic share, not a second staging.', 'An abort condition written down before the deploy.', 'An automatic abort that has been triggered on purpose once.', 'A record of the metrics that decided it.'],
  'learn': 'A canary is only as good as its comparison: the signal has to be specific enough to name the failure, not just notice it.'},
 {'title': 'Expand and contract, rehearsed',
  'brief': 'Rename a column in a live table using three deploys, and prove each step is reversible by rolling back in a staging copy between them.',
  'time': 'An evening',
  'stack': 'Postgres, a migration tool, a staging database',
  'steps': [
   {'text': 'Add the new column, nullable, and deploy code that writes both.',
    'code': """ALTER TABLE orders ADD COLUMN status_v2 text;"""},
   {'text': 'Backfill in batches with a throttle, verifying counts as you go.',
    'code': """UPDATE orders SET status_v2 = status WHERE status_v2 IS NULL AND id BETWEEN ...;"""},
   {'text': 'Switch reads to the new column, then stop writing the old one.',
    'code': """-- deploy, watch error rate, then a second deploy to stop the dual write"""},
   {'text': 'Drop the old column in a later release, after a backup.',
    'code': """ALTER TABLE orders DROP COLUMN status;"""}],
  'done': ['Three deploys, each reversible on its own.', 'A backfill with a count check at every batch.', 'A rollback rehearsed after each step in staging.', 'A note on the one step that is not reversible, and why it comes last.'],
  'learn': 'The migration is the release: splitting it is what makes the code deployable in both directions.'},
]

INTERVIEW_KINDS = ["fundamentals", "practical", "practical", "system design", "system design",
                   "debugging", "practical", "system design", "practical", "practical"]

DIAGRAMS = {"concept": {
  'The pipeline as the only path to production': {
   'svg': chain([
    {'t': 'A commit lands', 's': 'on the main line', 'f': 'fails here: long-lived branches that merge late'},
    {'t': 'One build', 's': 'an immutable artefact', 'f': 'fails here: a second build for production'},
    {'t': 'Tests decide', 's': 'blocking and deterministic', 'f': 'fails here: a flaky suite retried until green'},
    {'t': 'Promote the same bytes', 's': 'through each stage', 'f': 'fails here: a config change that rebuilds'},
    {'t': 'One road only', 's': 'no manual shortcut', 'f': 'fails here: a bypass kept for emergencies'},
   ]),
   'caption': 'The path a change takes, and the five places a shortcut appears.',
   'steps': steps(
    ('A commit lands', 'on the main line, small and often', 'a change to verify', 'long-lived branches merge late and break in a batch: keep branches under a day'),
    ('One build', 'produces an immutable artefact', 'a digest to promote', 'a second build for production is a different artefact: build once, deploy by digest'),
    ('Tests decide', 'and a red build stops the line', 'evidence about the change', 'a flaky suite retried until green stops being evidence: quarantine and fix it'),
    ('Promote the same bytes', 'through staging and production', 'the same thing everywhere', 'a config change that triggers a rebuild reintroduces the gap: configuration is injected, not compiled'),
    ('One road only', 'and the exception leaves a record', 'a trustworthy pipeline', 'a manual shortcut kept for emergencies becomes the normal path under pressure')),
  },
  'Deploy strategies: rolling, blue-green and canary': {
   'svg': chain([
    {'t': 'Pick a strategy', 's': 'by what you can measure', 'f': 'fails here: a canary with no error signal'},
    {'t': 'Rolling replaces', 's': 'in batches, two versions', 'f': 'fails here: code that cannot run beside itself'},
    {'t': 'Blue-green switches', 's': 'all traffic at once', 'f': 'fails here: double capacity nobody budgeted'},
    {'t': 'Canary widens', 's': 'on metrics, not time', 'f': 'fails here: a threshold that was never defined'},
    {'t': 'Rollback is a deploy', 's': 'of the previous digest', 'f': 'fails here: a schema change that blocks going back'},
   ]),
   'caption': 'Choosing a deploy strategy, and the five ways it fails to protect anything.',
   'steps': steps(
    ('Pick a strategy', 'based on the signal you have', 'a deploy plan', 'a canary without a good error signal is a slow rolling deploy: fix the measurement first'),
    ('Rolling replaces', 'instances in batches', 'a cheap default', 'two versions run at once, so shared state and API changes must tolerate it'),
    ('Blue-green switches', 'traffic between environments', 'an instant way back', 'two full environments cost double during the change, and the database is still shared'),
    ('Canary widens', 'only when the metrics agree', 'evidence before exposure', 'a threshold chosen after the deploy is not a threshold: write it down first'),
    ('Rollback is a deploy', 'of the previous artefact', 'a way back that works', 'a schema change in the same release removes the way back: expand and contract')),
  },
}}

VIDEOS = {
 'The pipeline as the only path to production': {'id': 'AknbizcLq4w', 'title': 'CI/CD Explained: The DevOps Skill That Makes You 10x More Valuable', 'channel': 'TechWorld with Nana', 'length': '21:07', 'views': '622,727 views', 'why': 'The best long introduction to what the pipeline is for, and why the manual path is the thing that has to go.'},
 'Build once and promote the artefact': {'id': '4mRrjmLfOFk', 'title': 'Build Once, Deploy Many: The Artifact Rule', 'channel': 'Thetips4you', 'length': '28:54', 'views': '628 views', 'why': 'A small channel, and the only video I found that is entirely about the artefact rule. Long, but it is the right idea for the whole page.'},
 'Tests that fail the build, and the ones that only warn': {'id': 'd51iWUljHYM', 'title': 'Flaky Tests Explained: What They Are, Why They Happen & How to Fix Them in CI/CD', 'channel': 'QA and Dev Tips', 'length': '39:25', 'views': '229 views', 'why': 'A tiny channel with a thorough treatment of flakiness, which is the failure mode that quietly turns a suite into decoration. Skip the first five minutes if you know what flaky means.'},
 'Environments, secrets and configuration per stage': {'id': 'b5yDzADuB1s', 'title': 'AWS Secrets Manager: The Right Way to Handle Secrets in CI/CD', 'channel': 'Ashish Prajapat', 'length': '13:45', 'views': '4,515 views', 'why': 'Shows secrets fetched at deploy time from a store rather than pasted into a pipeline variable, which is the boundary this concept is about.'},
 'Deploy strategies: rolling, blue-green and canary': {'id': 'AWVTKBUnoIg', 'title': 'Top 5 Most-Used Deployment Strategies', 'channel': 'ByteByteGo', 'length': '10:00', 'views': '395,586 views', 'why': 'The clearest visual comparison of rolling, blue-green and canary, including what each one costs in capacity.'},
 'Migrations and backwards-compatible schema changes': {'id': 'ONSCQWLD9d0', 'title': 'Every engineer should know this.. (Expand-Contract Pattern)', 'channel': 'Software Developer Diaries', 'length': '6:35', 'views': '53,009 views', 'why': 'The expand and contract pattern explained with the schema steps in order, which is what makes a rollback possible at all.'},
 'Rollback that is a deploy, not a repair': {'id': 'sQJq-MGEyB8', 'title': 'Rollback Procedures: Fix Deployments Fast', 'channel': 'CodeLucky', 'length': '4:52', 'views': '452 views', 'why': 'A small channel, and a short practical walkthrough of rolling back a deployment rather than restoring from backup. Thin on database compatibility, which the page covers.'},
 'Pipeline security: OIDC, pinned actions and provenance': {'id': 'Sdzd4N6L5Hg', 'title': 'Authenticate GitHub Actions with AWS Using OIDC — No Secrets Needed', 'channel': 'Integrations Ninjas', 'length': '17:29', 'views': '15,887 views', 'why': 'Sets up the OIDC provider and the trust policy, so the credential that would otherwise be a stored secret is gone. Pinning actions by SHA is a documentation matter covered in the page text.'},
}
