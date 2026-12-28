# -*- coding: utf-8 -*-
"""Deep page."""

PAGE = {
    'title': 'GitHub Actions',
    'standfirst': "GitHub Actions runs code on GitHub's machines when something happens in your repository: a push, a pull request, a tag, a schedule, a comment. It is the default CI for most teams now, and the difference between a pipeline that helps and one that everyone ignores is a handful of decisions about permissions, caching, concurrency and what runs on a pull request from a stranger.",
    'what': {
     'plain': 'A workflow is a YAML file in .github/workflows that says when to run, what jobs to run, and what steps each job has. A job gets its own virtual machine, or a container, or a self-hosted runner, and starts from a clean image with your repository checked out only if you ask for it. Steps in a job share that machine and run in order; jobs run in parallel unless you declare needs. The building blocks are actions, either written by GitHub, by a vendor, or by you, and they are fetched by reference at run time. Everything is triggered by an event, and every run has a token, a workspace, logs and a bill.',
     'picture': 'A twelve person team with one product repo. Every pull request runs lint, a test matrix over two Node versions, and a build, about four minutes. A merge to main builds a container image, pushes it to the registry tagged with the commit sha, deploys to staging, and waits for one of two people to approve production. The deploy authenticates to AWS with a short lived token from OIDC, so there is no access key in the repository. The whole thing costs about 2,400 minutes a month, and the number the team actually watches is how long a pull request waits for its first check, because that is the number that decides whether people batch their commits.',
     'aside': 'The mental model that prevents most incidents: a workflow file is code from your repository, running on a machine you do not own, with a token that has whatever permissions you gave it. Treat every fork pull request as hostile input and every secret as something that will eventually be printed.',
    },
    'why': {
     'problem': "Before CI, integration happened on a developer's laptop and the build was whatever that laptop had installed. Tests ran when someone remembered, the deploy was a wiki page with five manual steps, and the first sign of a broken main branch was a customer. A pipeline moves those checks to a machine that starts clean every time, so the answer to 'does this work' stops depending on who is asking.",
     'before': 'Jenkins was the default for a decade: a server you ran, plugins you upgraded, and a Groovy file that only one person understood. Travis CI and CircleCI made it hosted and YAML shaped. GitHub Actions arrived in 2019 with two changes that mattered: the pipeline lives next to the code and is reviewed with it, and the marketplace turned every common task into a reusable action. The cost of that convenience is a supply chain: every action you reference is code you did not write, running with your token.',
     'aside': 'The interview version is about tradeoffs. Actions is convenient and tightly coupled to GitHub, generous on public repos and metered on private ones, and its security model is the thing you have to get right, because the default is more permissive than most people assume.',
    },
    'concepts': [
     {
      'name': 'Workflows, jobs and steps: the shape of a run',
      'body': "A workflow has a name, one or more triggers under on, and a map of jobs. Each job declares runs-on, and its steps run in order on that one machine. Jobs are independent by default: they start in parallel on separate runners, with separate filesystems, and a job that needs another one's output has to say so with needs and pass it through an artifact or an output. Steps share the job's workspace, so a checkout in step one is still there in step five, which is why a job is the unit of state and a workflow is the unit of orchestration. Triggers are events plus filters: branches, paths, tags, activity types. Getting the trigger wrong is the most common silent failure, because a workflow that never runs looks exactly like a workflow that passes, and the checks list simply does not show it.",
      'code': '''name: ci
on:
  push:
    branches: [main]
    paths-ignore: ["docs/**", "**/*.md"]
  pull_request:
    branches: [main]
  workflow_dispatch:          # a manual button, for a rerun with a chosen input
  schedule:
    - cron: "0 3 * * 1"       # Mondays 03:00 UTC, for a slower full suite

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15        # the default is 360, which is a long way to hang
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: 22, cache: npm}
      - run: npm ci
      - run: npm test

  build:
    needs: test                # this is the only thing that orders jobs
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npm ci && npm run build
      - uses: actions/upload-artifact@v4
        with: {name: dist, path: dist/}''',
      'lang': 'yaml',
     },
     {
      'name': 'The runner: a fresh machine every time',
      'body': 'A GitHub-hosted runner is a virtual machine created for the job and destroyed after it. That is the feature: no leftover state, no drift, no machine that only works because someone installed something in 2022. It is also the cost: every job pays for a checkout, a language install, and a dependency install, and the bill is per minute. The image is not bare: ubuntu-latest comes with a long list of preinstalled tools, and that list changes, which is why a build that depends on a preinstalled version breaks on a date nobody wrote down. The image is also not yours to keep: caching is the only supported way to carry anything between runs, and a self-hosted runner is the only way to keep a machine around, which brings back every problem the hosted runner solved, plus the security question of what untrusted code can do on a box inside your network.',
      'code': '''jobs:
  whoami:
    runs-on: ubuntu-latest
    steps:
      - run: uname -a && nproc && df -h / | tail -1
      - run: echo "${{ runner.os }} ${{ runner.arch }} ${{ runner.name }}"
      - run: ls -la              # the workspace starts empty
      - uses: actions/checkout@v4
      - run: ls -la              # now it holds your repo, at a merge commit

# what the hosted image already has, and will change without asking you
      - run: python3 --version && node --version && docker --version

# a self-hosted runner, which keeps its state and its network access
# runs-on: [self-hosted, linux, x64]''',
      'lang': 'yaml',
     },
     {
      'name': 'Secrets, tokens and the permissions model',
      'body': "Two things arrive in a workflow that can do damage: the GITHUB_TOKEN, which is created for every run and expires when the run ends, and any secret you have stored. The token's permissions are set at the repository or organisation level and can be narrowed per workflow with a permissions block, which is the single highest value line in most workflow files, because the default has historically been read and write to everything. Secrets are injected as environment variables or as inputs, are masked in logs, and are not passed to workflows triggered by a pull request from a fork, which is the protection that matters most and the one people try to work around. The workaround that breaks everything is pull_request_target: it runs in the context of the base repository, with secrets, and if it checks out the pull request's head and runs a script from it, the attacker's code has your token. Script injection is the other half: an expression like github.event.issue.title interpolated into a run block is attacker controlled text in a shell.",
      'code': '''permissions:
  contents: read            # the default at the top of the workflow
  id-token: write           # only if you need OIDC

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write  # only what this job needs, nothing else
    steps:
      - uses: actions/checkout@v4
      # wrong: the title becomes shell code
      - run: echo "${{ github.event.issue.title }}"
      # right: it becomes data
      - run: echo "$TITLE"
        env:
          TITLE: ${{ github.event.issue.title }}

  deploy:
    runs-on: ubuntu-latest
    environment: production     # required reviewers, and its own secrets
    steps:
      - run: ./deploy.sh
        env:
          AWS_ROLE: ${{ vars.AWS_ROLE }}      # not a secret, just config''',
      'lang': 'yaml',
     },
     {
      'name': 'Caching and artifacts, which are not the same thing',
      'body': 'A cache is for things you can rebuild and want to avoid rebuilding: node_modules, a pip wheel cache, a Gradle directory, a Docker layer. It is keyed by a string you choose, scoped by branch, limited in size per repository, and evicted when it has not been used for a week, so it is an optimisation and never a correctness mechanism. An artifact is an output you want to keep: a build, a test report, a screenshot, a coverage file. Artifacts are attached to the run, downloadable, visible in the UI, and retained for a configurable number of days. The distinction matters because people use one for the other: caching a build to pass it between jobs works until the cache is evicted and the deploy gets an empty directory, and uploading node_modules as an artifact spends storage and minutes on something a cache does better. The key is the whole design: it has to change when the dependencies change, which means hashing the lockfile, and it must not change when they have not.',
      'code': '''- uses: actions/cache@v4
  id: npm-cache
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}
    restore-keys: |
      npm-${{ runner.os }}-

- run: npm ci --prefer-offline

# the artifact, for something a later job or a human needs
- uses: actions/upload-artifact@v4
  if: always()                        # test reports matter most when it failed
  with:
    name: test-report-${{ github.run_id }}
    path: reports/
    retention-days: 7

- uses: actions/download-artifact@v4
  with: {name: test-report-${{ github.run_id }}, path: reports/}

# the cache is per branch, and a pull request cannot write main's cache
# a stale cache is diagnosed by changing the key prefix, not by clearing it''',
      'lang': 'yaml',
     },
     {
      'name': 'Matrix builds and reusable workflows',
      'body': 'A matrix expands one job definition into many runs: two operating systems by three language versions by two database versions is twelve jobs, in parallel, each with its own runner. include adds a combination and exclude removes one, and fail-fast decides whether the first failure cancels the rest, which is right for a deploy gate and wrong for a compatibility sweep you want the full picture of. A reusable workflow is a whole workflow in another file or another repository, called with workflow_call and given inputs and secrets, which is how twenty repositories share one build instead of copying YAML that drifts. A composite action is the smaller unit: several steps packaged as one action, used inside a job. Both are about one thing, which is that a pipeline copied twenty times is twenty pipelines, and the day the base image changes you find out which teams noticed.',
      'code': '''jobs:
  test:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, macos-latest]
        node: [20, 22]
        include:
          - os: ubuntu-latest
            node: 22
            coverage: true
        exclude:
          - os: macos-latest
            node: 20
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: ${{ matrix.node }}}
      - run: npm ci && npm test
      - if: matrix.coverage
        run: npm run coverage

# a reusable workflow, called from another repository
  deploy:
    uses: acme/platform/.github/workflows/deploy.yml@v3
    with: {environment: staging}
    secrets: inherit          # or pass named secrets explicitly''',
      'lang': 'yaml',
     },
     {
      'name': 'Deploying from Actions: environments, approvals and OIDC',
      'body': "A deploy job is an ordinary job with three extra things. An environment is a named target with its own secrets, protection rules, and history, and a required reviewer on an environment is how a pipeline gets a human gate without a separate tool. A concurrency group is what stops two deploys from the same branch running at once, and cancel-in-progress decides whether the older one is stopped or allowed to finish, which for a deploy should usually be false so a release is never killed halfway. OIDC is the change that removed the access key from the repository: the job asks GitHub for a short lived identity token, the cloud provider exchanges it for temporary credentials scoped to a role that trusts your repository, branch and environment, and nothing long lived exists to leak. The role's trust policy is the security boundary, so a condition on the branch or the environment claim is not optional.",
      'code': '''jobs:
  deploy:
    runs-on: ubuntu-latest
    environment:
      name: production
      url: https://app.example.com
    concurrency:
      group: deploy-production
      cancel-in-progress: false
    permissions:
      contents: read
      id-token: write          # required for OIDC, and nothing else
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/gha-deploy-prod
          aws-region: ap-south-1
          # no access key, no secret: the token is exchanged for 1 hour creds
      - run: aws s3 sync dist/ s3://acme-web --delete
      - run: aws ecs update-service --cluster prod --service web --force-new-deployment

# the trust policy that makes it safe: this repo, this branch, this environment
# "Condition": {"StringEquals": {
#   "token.actions.githubusercontent.com:sub":
#     "repo:acme/web:environment:production"}}''',
      'lang': 'yaml',
     },
     {
      'name': 'Speed and cost: queue time, minutes and what to cut',
      'body': 'Two numbers decide whether a pipeline feels fast: how long a job waits for a runner, and how long it then runs. Queue time is usually zero on GitHub-hosted runners for public repositories and can be minutes at busy hours for private ones. Run time is the part you control, and it is dominated by setup: checkout, language install, dependency install, then the actual work. The fixes are unglamorous and measurable: cache the dependency directory keyed by the lockfile, split the slow job into parallel jobs, run the expensive suite only when relevant paths change, and stop running jobs whose result cannot change the merge decision. Minutes are billed with multipliers, Linux at 1x, Windows at 2x, macOS at 10x, so a matrix that adds macOS to a project that only ships Linux is ten times the cost for a check nobody reads. A self-hosted runner changes the bill and the security model at the same time.',
      'code': r'''# what a run actually spent, per job and per step
gh run view 123456789 --json jobs \
  --jq '.jobs[] | {name, conclusion, startedAt, completedAt}'

gh api repos/:owner/:repo/actions/runs/123456789/timing

# the cheap wins, in order of payoff
# 1. cache the dependency install (see the caching concept)
# 2. split test and build into parallel jobs, ordered only where needed
# 3. skip what cannot have changed
on:
  pull_request:
    paths: ["src/**", "package-lock.json", ".github/workflows/ci.yml"]

# 4. a concurrency group per pull request, so a new push cancels the old run
concurrency:
  group: pr-${{ github.event.pull_request.number }}
  cancel-in-progress: true''',
      'lang': 'yaml',
     },
     {
      'name': 'Debugging a failing run',
      'body': "The log is the first place to look and the last place people look properly: each step expands, and the failing step is not always the one with the red cross, because a step that failed and was allowed to continue hides the cause. gh run view --log-failed prints only the failed steps, which is the fastest way in from a terminal. Rerun with debug logging needs a secret named ACTIONS_STEP_DEBUG set to true, which turns on the runner's verbose output including the resolved context, and that is how you find an expression that evaluated to an empty string. A workflow that does not run at all is a trigger problem: the Actions tab shows nothing, and the answer is almost always a branch filter, a paths filter, a missing workflow_dispatch, or a fork pull request where the workflow has to be approved. Reproducing locally with act, or in a container with the same image, turns a fifteen minute feedback loop into seconds.",
      'code': '''# from a terminal, the failed steps only
gh run list --branch main --limit 5
gh run view 123456789 --log-failed
gh run rerun 123456789 --failed          # rerun only what failed

# verbose runner logs: add this repository secret, then rerun
# ACTIONS_STEP_DEBUG = true
# and to see the raw event payload that triggered the run
# ACTIONS_RUNNER_DEBUG = true

# print the context instead of guessing what an expression resolved to
- run: echo '${{ toJSON(github.event.pull_request) }}' | head -40
- run: env | sort | grep -E '^(GITHUB|CI)_' 

# reproduce a job locally, with the same image and env
act pull_request -j test --container-architecture linux/amd64''',
      'lang': 'yaml',
     },
     {
      'name': 'Service containers: a database for the job',
      'body': "A job that needs Postgres, Redis or a broker can start one as a service container: a Docker image the runner starts beside the job, reachable by its service name on the job's network. The parts that trip people up are the ones that decide whether the test connects. Ports: you publish a port with `ports: ['5432:5432']` if the job talks over `localhost`, and you use the service name on the network if it talks over the service name, and mixing the two is the usual reason a connection is refused. Readiness: the container starting is not the database accepting connections, so a health check with `--health-cmd` and `--health-interval` is what stops the first test racing the database's startup. Lifecycle: the container lives for the job, is shared by every step in it, and is destroyed with it, so a later job gets a clean one. The mistake is a `docker run` in a step instead, which means the container is not tied to the job's lifetime, its logs are in the step rather than the job, and the network is whatever the runner happens to give you.",
      'code': '''name: test
on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: app_test
        ports:
          - 5432:5432          # publish so the job can use localhost
        options: >-
          --health-cmd "pg_isready -U postgres"
          --health-interval 5s
          --health-timeout 5s
          --health-retries 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 20 }
      - run: npm ci
      - run: npm test
        env:
          # published port -> localhost; on the job network it would be
          # postgres:5432 instead, and mixing the two is the classic refusal
          DATABASE_URL: postgres://postgres:postgres@localhost:5432/app_test

# the service lives for the whole job: every step shares it, and it is destroyed
# with the job, so the next job starts from an empty database.
# without the health check the first test races the database's startup.''',
      'lang': 'yaml',
     },
     {
      'name': 'Path filters and monorepo triggers',
      'body': 'A workflow that runs on every push in a monorepo spends most of its minutes testing code that did not change. Path filters fix that: `paths` and `paths-ignore` on the trigger decide whether the workflow runs at all, and a job-level `if` decides whether a job runs once the workflow has started. The difference matters. A workflow filtered on `paths` simply does not appear in the run list for an unrelated change, which is what you want for a per-package CI. A job filtered with `if` still starts the workflow, which is what you want when one workflow gates a required status check that must report a result. The trap that catches everyone is a required check that is skipped by a path filter: GitHub reports it as pending forever and the pull request cannot merge, which is why the usual pattern is one workflow that always runs, computes which packages changed, and fans out to jobs that no-op quickly when their package is untouched. The mistake is a filter on a path that only the deployment touches, so a change to shared code never runs the tests that depend on it.',
      'code': '''name: ci
on:
  push:
    branches: [main]
    paths:
      - 'services/orders/**'
      - 'libs/shared/**'          # shared code must trigger the dependants
      - '.github/workflows/ci.yml'
  pull_request:
    paths:
      - 'services/orders/**'
      - 'libs/shared/**'

jobs:
  # always starts, and decides what changed. this is the job to make a required
  # status check, because a path-filtered workflow would report nothing at all.
  changes:
    runs-on: ubuntu-latest
    outputs:
      orders: ${{ steps.filter.outputs.orders }}
    steps:
      - uses: actions/checkout@v4
      - uses: dorny/paths-filter@v3
        id: filter
        with:
          filters: |
            orders:
              - 'services/orders/**'
              - 'libs/shared/**'

  test-orders:
    needs: changes
    if: needs.changes.outputs.orders == 'true'    # a job-level gate, not a trigger
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./gradlew :services:orders:test

# the trap: making test-orders a required check while the workflow itself is
# path-filtered. an unrelated pull request then waits forever for a check that
# will never be created.''',
      'lang': 'yaml',
     },
     {
      'name': 'Supply chain security: pinned actions and scanning',
      'body': "A workflow runs third-party code with your repository's token and your secrets, so the dependency surface is the actions themselves. Pin them to a full commit SHA rather than a tag: a tag is mutable, and the classic attack is a maintainer's account compromised and a tag moved to a commit that exfiltrates secrets. Dependabot can update SHA pins for you, so the pin does not mean stale. Then limit what a compromised action can do: set `permissions:` explicitly at the workflow level to the minimum (often `contents: read`), because the default token can be broad; use OIDC to a cloud role instead of a long-lived key in secrets, so there is no key to steal; and never expose secrets to a workflow triggered by a pull request from a fork, which is why `pull_request_target` with a checkout of the fork's code is a known vulnerability rather than a convenience. Add a scanner for the rest: dependency review on pull requests, and a lockfile audit in CI. The mistake is a tag pin plus a default-permission token, which is the combination every published attack has used.",
      'code': '''name: ci
on: [push, pull_request]

# the minimum the job needs, not the repository default
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      # a full commit SHA, not a tag: a tag can be moved to a malicious commit
      - uses: actions/checkout@8ade135a41bc03ea155e62e844d188df1ea18608   # v4.1.1
      - uses: actions/setup-node@60edb5dd545a775178f52524783378180af0d1f8 # v4.0.2
        with: { node-version: 20 }

      - run: npm ci
      - run: npm audit --audit-level=high

      # dependency review only works on pull requests
      - if: github.event_name == 'pull_request'
        uses: actions/dependency-review-action@a2b1b0d1f2c3e4a5b6c7d8e9f0a1b2c3d4e5f6a7

  deploy:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write            # required for OIDC, and nothing else
    steps:
      - uses: aws-actions/configure-aws-credentials@e3dd6a429d7300a6a4c196c26e071d42e0345131
        with:
          role-to-assume: arn:aws:iam::111122223333:role/gha-deploy
          aws-region: ap-south-1   # no long-lived key in secrets at all

# the combination every published attack has used: a mutable tag plus a broad
# default token. pin the SHA, set permissions, prefer OIDC over stored keys,
# and never check out fork code under pull_request_target with secrets in scope.''',
      'lang': 'yaml',
     },
    ],
    'worked': [
     {
      'title': 'The pipeline that took forty minutes',
      'problem': "A pull request takes 40 minutes to go green. Developers push, go to lunch, and come back to a failure from a commit they no longer remember. The team's answer is to ask for more runners, which does not help, because the time is not queue time.",
      'steps': [
       {
        'text': 'Measure before changing anything. Per job timings, not a feeling about which step is slow.',
        'code': r'''gh run view 123456789 --json jobs \
  --jq '.jobs[] | {name, started: .startedAt, done: .completedAt}'
# test    08:00:04 -> 08:31:12   (31m)
# build   08:31:14 -> 08:40:02   (9m)
# the test job alone is 31 minutes, and it is one job''',
        'lang': 'bash',
       },
       {
        'text': 'Look inside the slow job. Setup is usually most of it, and it is usually repeated four times because the suite is not split.',
        'code': '''# from the log, the timestamps of the setup steps
# checkout            4s
# setup-node         12s
# npm ci          2m41s      <- every job pays this
# npm test       27m12s      <- one process, one core
# upload coverage   18s''',
        'lang': 'bash',
       },
       {
        'text': 'Cache the install, split the suite, and stop running the full suite when only docs changed.',
        'code': '''- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('package-lock.json') }}

jobs:
  test:
    strategy:
      fail-fast: false
      matrix: {shard: [1, 2, 3, 4]}
    steps:
      - run: npm ci --prefer-offline
      - run: npx jest --shard=${{ matrix.shard }}/4

on:
  pull_request:
    paths-ignore: ["docs/**", "**/*.md"]''',
        'lang': 'yaml',
       },
       {
        'text': 'Prove the change with the same measurement, and check the bill did not go up as much as the time went down.',
        'code': '''# before: 40m wall clock, 41 job-minutes, 1 serial test job
# after:  6m wall clock, 34 job-minutes (4 shards + cache hits)
# npm ci: 2m41s -> 22s on a cache hit
# the merge queue stops running the full suite twice per PR''',
        'lang': 'bash',
       },
      ],
      'final': 'A 40 minute pipeline that is 6 minutes because the time was measured per step, the install was cached, and the suite was sharded, with the same numbers quoted before and after.',
     },
     {
      'title': 'The release that deployed twice',
      'problem': 'Two engineers merge within a minute of each other on a Friday. Both deploys run at the same time, each builds an image, each updates the same service, and the service ends up running the older commit while the newer one reports success. Nothing in the pipeline says a deploy is exclusive.',
      'steps': [
       {
        'text': 'Read the runs and confirm the overlap, because a race is only believable with timestamps.',
        'code': '''gh run list --workflow=deploy.yml --limit 5
# 08:14:02  deploy  main  9c1f2ab  success
# 08:14:31  deploy  main  4b77e10  success
# both finished after 08:19, and the ECS service revision went 41 then 40''',
        'lang': 'bash',
       },
       {
        'text': 'Make the deploy exclusive with a concurrency group, and do not cancel a deploy that is already running.',
        'code': '''concurrency:
  group: deploy-production
  cancel-in-progress: false      # queue the next one, never kill a live release''',
        'lang': 'yaml',
       },
       {
        'text': 'Make the deploy idempotent, so running it twice with the same commit is a no-op rather than a second release.',
        'code': r'''# tag the image with the commit sha, never with latest
docker build -t $REGISTRY/web:$GITHUB_SHA .
# and let the service converge on that tag
aws ecs update-service --cluster prod --service web \
  --task-definition web:$TASK_DEF --force-new-deployment
# wait for the service to be stable before reporting success
aws ecs wait services-stable --cluster prod --services web''',
        'lang': 'bash',
       },
       {
        'text': 'Put a human gate in front of production, so a Friday merge is a decision and not a reflex.',
        'code': '''environment:
  name: production
  url: https://app.example.com
# environment protection rule: required reviewers, 1 of 2 named people
# and a wait timer of 5 minutes, which is enough to notice a mistake''',
        'lang': 'yaml',
       },
      ],
      'final': 'One deploy at a time, keyed to a commit rather than a moving tag, with a gate that makes a Friday release a choice.',
     },
     {
      'title': 'The token that leaked from a pull request',
      'problem': "A maintainer adds a workflow that labels incoming pull requests and runs a formatting check on them. It uses pull_request_target so it can comment on pull requests from forks. Two weeks later a fork's pull request runs a script that reads the token and the repository secrets and posts them to an external host.",
      'steps': [
       {
        'text': "Understand why pull_request_target exists and what it gives away. It runs in the base repository's context, with secrets and a read-write token, and the checkout it does by default is the base branch.",
        'code': '''on: pull_request_target
jobs:
  label:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}   # attacker's code
      - run: npm ci && npm run lint                        # and it executes''',
        'lang': 'yaml',
       },
       {
        'text': 'Reproduce it in a throwaway repository, with a fork that prints its own environment instead of sending anything anywhere.',
        'code': '''# in the fork's package.json, a postinstall script that prints the env
# "postinstall": "env | grep -E 'TOKEN|SECRET' | head"
# the run log shows GITHUB_TOKEN present and any repository secret in scope''',
        'lang': 'bash',
       },
       {
        'text': 'Fix it properly: split the workflow in two, so the privileged one never runs untrusted code and the unprivileged one never sees a secret.',
        'code': '''# 1. unprivileged: runs on pull_request, no secrets, runs the code
on: pull_request
jobs:
  lint:
    permissions: {contents: read}
    steps:
      - uses: actions/checkout@v4
      - run: npm ci && npm run lint

# 2. privileged: triggered by the completion, reads only the result
on:
  workflow_run:
    workflows: [lint]
    types: [completed]
jobs:
  label:
    if: github.event.workflow_run.conclusion == 'success'
    permissions: {pull-requests: write}
    steps:
      - run: gh pr edit ${{ github.event.workflow_run.pull_requests[0].number }} --add-label linted''',
        'lang': 'yaml',
       },
       {
        'text': 'Add the checks that keep it from coming back: pinned actions, a permissions block, and a review rule for workflow files.',
        'code': '''# pin third party actions to a commit sha, not a tag
- uses: some-org/some-action@8f2c1a9d4b6e5f708192a3b4c5d6e7f8091a2b3c

# and make .github/workflows require review by a second person
# CODEOWNERS: /.github/workflows/ @acme/platform-team''',
        'lang': 'bash',
       },
      ],
      'final': 'A privileged workflow that no longer runs fork code, a token scoped to one job, and a review rule on the directory that can grant permissions.',
     },
     {
      'title': 'The cache that pinned an old dependency for a week',
      'problem': 'A security patch is merged, the lockfile is updated, and the pipeline still runs the old version for six days. Tests pass. On the seventh day a fresh runner builds without the cache and fails, and the team spends a day looking for a code change that does not exist.',
      'steps': [
       {
        'text': 'Look at the cache key first. A key that does not include the lockfile can never notice a dependency change.',
        'code': '''# wrong: the key never changes, so the first cache ever written wins
- uses: actions/cache@v4
  with:
    path: node_modules
    key: node-modules''',
        'lang': 'yaml',
       },
       {
        'text': 'Key on the lockfile hash, and cache the download directory rather than the installed tree, so a stale entry cannot silently satisfy npm ci.',
        'code': '''- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}
    restore-keys: npm-${{ runner.os }}-
- run: npm ci --prefer-offline
# npm ci fails if the lockfile and package.json disagree, which is the check
# that turns a stale cache into an error rather than a mystery''',
        'lang': 'yaml',
       },
       {
        'text': 'Prove the cache cannot mask a change: bump a dependency in a branch and watch the key change in the log.',
        'code': '''# the log line that tells you which key was used
# Cache restored from key: npm-Linux-9c1f2ab41d...
npm install lodash@latest --package-lock-only
git commit -am "bump lodash"
# next run: npm-Linux-4b77e10c2a...   <- a new key, a fresh cache''',
        'lang': 'bash',
       },
       {
        'text': 'Add a scheduled run with caching disabled, so a poisoned or stale cache is found by the calendar rather than by a customer.',
        'code': '''on:
  schedule: [{cron: "0 3 * * *"}]     # a nightly run without any cache
env:
  CACHE_BUST: ${{ github.run_id }}    # included in the key, so it always misses''',
        'lang': 'yaml',
       },
      ],
      'final': 'A cache key tied to the lockfile, an install command that fails loudly on a mismatch, and a nightly cold build that would have found this in a day.',
     },
    ],
    'mistakes': [
     {
      'title': 'Using pull_request_target with a checkout of the pull request',
      'wrong': '''on: pull_request_target
steps:
  - uses: actions/checkout@v4
    with: {ref: "${{ github.event.pull_request.head.sha }}"}
  - run: npm test''',
      'right': '''on: pull_request                     # no secrets, fork code is fine
steps:
  - uses: actions/checkout@v4
  - run: npm test
# and if you need to comment on the PR, do it from a workflow_run job''',
      'why': "pull_request_target runs with the base repository's secrets and a read-write token, and checking out the head means the fork's code executes with them. The attacker does not need to be clever: a postinstall script or a modified test config is enough. You find it in a security review, or after a token has been used from an IP that is not yours. Run untrusted code on pull_request, where secrets are withheld and the token is read-only, and keep privileged follow-up work in a separate workflow that never checks out the fork.",
     },
     {
      'title': 'Storing cloud access keys as repository secrets',
      'wrong': '''- uses: aws-actions/configure-aws-credentials@v4
  with:
    aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
    aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}''',
      'right': '''permissions: {id-token: write, contents: read}
- uses: aws-actions/configure-aws-credentials@v4
  with:
    role-to-assume: arn:aws:iam::123456789012:role/gha-deploy-prod
    aws-region: ap-south-1''',
      'why': 'A long lived key sits in a secret that anyone with repository admin can read, never expires, and keeps working after the person who created it leaves. It is also the single credential that turns any workflow injection into a cloud breach. You find it by listing access keys and noticing one created in 2021 with no last used date. OIDC exchanges a short lived GitHub identity token for credentials scoped to a role whose trust policy names the repository, branch and environment, so nothing long lived exists to steal.',
     },
     {
      'title': 'No concurrency group on a deploy',
      'wrong': '''jobs:
  deploy:
    runs-on: ubuntu-latest
    steps: [{run: ./deploy.sh}]''',
      'right': '''concurrency:
  group: deploy-production
  cancel-in-progress: false''',
      'why': 'Two merges in a minute start two deploys, and whichever finishes last wins the cluster while the other one still reports success. The failure is not a red run, it is a green run that shipped the wrong commit, which is worse. You find it by comparing the deployed image tag with the latest commit on main and finding they disagree. A concurrency group serialises the work, and cancel-in-progress false means a running release is never killed halfway through.',
     },
     {
      'title': 'A cache key that never changes',
      'wrong': '''- uses: actions/cache@v4
  with: {path: node_modules, key: node-modules}''',
      'right': '''- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}''',
      'why': 'A static key restores the first cache ever written and never refreshes, so a dependency upgrade is invisible until the cache is evicted and a cold runner disagrees with every warm one. Caching node_modules also hides a broken lockfile, because the directory is already there. You find it as a build that fails only on a new runner, or as a fix that does not take effect for days. Key on the lockfile hash, cache the download directory rather than the installed tree, and run one scheduled build with no cache at all.',
     },
     {
      'title': 'Leaving the default token permissions in place',
      'wrong': '# no permissions block anywhere in the workflow',
      'right': '''permissions:
  contents: read
jobs:
  comment:
    permissions:
      contents: read
      pull-requests: write''',
      'why': 'The GITHUB_TOKEN defaults to whatever the repository setting says, which in many older repositories is read and write to everything: contents, packages, issues, pull requests, actions. Any step that runs untrusted input then holds a token that can push to the default branch. You find it in a workflow that a compromised action used to commit to main. Set the workflow level to contents: read and grant write per job, and set the repository default to read only so a new workflow is safe before anyone remembers to add the block.',
     },
    ],
    'interview': [
     {
      'q': 'Walk me through what happens between a push and a check appearing on the pull request.',
      'a': 'GitHub matches the push against the on triggers of every workflow on the default branch, applies the branch and path filters, and creates a run per matching workflow. Each run gets a GITHUB_TOKEN, a run id and a set of event payload data. Jobs are queued, a runner is provisioned for each one, and the steps run in order: checkout if you asked for it, then your commands and actions. Each job reports a status check back to the commit, and branch protection decides whether the pull request can merge on those checks. If the trigger does not match, nothing appears at all, which is why a missing check is a trigger problem before it is a permissions problem.',
     },
     {
      'q': 'What is the difference between a job and a step, and why does it matter?',
      'a': 'A step runs inside a job on the same machine, sharing the filesystem and the environment. A job gets a fresh runner, so nothing survives between jobs except what you pass explicitly through artifacts or outputs. That is why a build in one job needs an upload and a download, and why a checkout has to be repeated in every job. It also decides the failure shape: a step failure fails its job and, by default, stops the remaining steps, while a job failure only stops jobs that need it.',
     },
     {
      'q': 'How do secrets behave on a pull request from a fork?',
      'a': "They are not passed at all. A pull_request run from a fork gets a read-only token and no repository secrets, which is deliberate, because the code is untrusted. A maintainer can approve the run, which allows it to execute but still does not expose secrets. The event that does have secrets is pull_request_target, which runs in the base repository's context, so it must never check out and execute the fork's code. If you need to act on a fork pull request, run the untrusted part on pull_request and do the privileged part in a separate workflow_run job that only reads the result.",
     },
     {
      'q': 'How would you give a workflow access to AWS without storing an access key?',
      'a': "OIDC. The job declares id-token: write, GitHub issues a short lived signed identity token describing the repository, ref and environment, and the AWS credential action exchanges it through STS for temporary credentials scoped to a role. The role's trust policy restricts which repository, branch and environment can assume it, so a fork or a feature branch cannot. Nothing long lived exists, credentials expire within the hour, and revoking access is editing a trust policy rather than rotating a key in twenty places.",
     },
     {
      'q': 'Cache or artifact: which one for a compiled binary that the deploy job needs?',
      'a': 'An artifact, because the binary is an output you want to keep and be able to download and inspect, and it must exist for that run. A cache is best effort: it can be evicted, it is scoped by branch, and a miss is supposed to be harmless. Using a cache to pass a build between jobs works until the day it misses and the deploy receives an empty directory. Use the cache for dependency downloads, which are rebuildable, and the artifact for the thing you built.',
     },
     {
      'q': 'A workflow does not run when a pull request is opened. What do you check?',
      'a': 'Whether the workflow file exists on the base branch, because pull_request workflows come from the base, not the head. Then the filters: branches, paths, and activity types. Then whether the workflow was disabled or the file has a YAML error, which shows as an invalid workflow rather than a failure. For a fork, the run may be waiting for maintainer approval. The Actions tab showing nothing at all is the signal that it is a trigger problem, because a run that started and failed would be visible.',
     },
     {
      'q': 'How do you stop two deploys from the same branch running at once?',
      'a': 'A concurrency group on the deploy job or workflow, with a fixed group name for the environment and cancel-in-progress false so a running release is not killed halfway. That queues the second run behind the first rather than cancelling it. On top of that, make the deploy idempotent and keyed to a commit sha rather than a moving tag, and add an environment with required reviewers so the second one has a human decision in front of it anyway.',
     },
     {
      'q': 'A pipeline takes 40 minutes. How do you find out why, and what do you change first?',
      'a': 'Per job and per step timings from the run, not an opinion. Setup is usually the bulk: checkout, language install, dependency install, repeated in every job. The order of fixes is cache the dependency install keyed by the lockfile, split the slow job into shards that run in parallel, skip jobs whose inputs did not change with paths filters, and cancel superseded runs per pull request with a concurrency group. Only then look at runner size, because a bigger runner speeds up the work but not the setup.',
     },
     {
      'q': 'What are the risks of using an action from the marketplace?',
      'a': "It is third party code running with your token, your secrets and network access to your cloud, and a tag is mutable, so the code behind actions/checkout@v4 can change without your repository changing. The mitigations are pinning to a commit sha, preferring actions published by GitHub or a vendor you trust, reading what the action does with its inputs, and keeping the workflow's permissions at the minimum the job needs so a compromised action has as little as possible to take. For internal use, a composite action in your own repository removes the supply chain entirely.",
     },
     {
      'q': 'How would you share one build definition across twenty repositories?',
      'a': 'A reusable workflow in a central repository, called with uses and given inputs and secrets, pinned to a tag or a commit so an update is a deliberate change. Inside a repository, the smaller unit is a composite action that packages several steps. Both exist so the definition is written once: twenty copies of a YAML file are twenty pipelines that drift, and the drift is discovered on the day the base image or the token permission changes.',
     },
     {
      'q': 'A test job cannot reach its Postgres service container. What do you check?',
      'a': 'Whether the job uses localhost with a published port or the service name on the job network, because mixing them is the usual refusal. Then whether there is a health check, since the container starting is not the database accepting connections. And whether the connection is in the same job, because a service container lives only for the job that declares it.',
     },
     {
      'q': 'How do you make path filters work when a check is required to merge?',
      'a': 'Do not path-filter the workflow that carries the required check, because a skipped workflow reports nothing and the pull request waits forever. Run one workflow that always starts, compute which packages changed, and gate the per-package jobs with a job-level if so they no-op quickly. Filter the paths that shared code lives in, so a shared change still runs the dependants.',
     },
     {
      'q': 'What does pinning an action to a commit SHA actually protect against?',
      'a': 'A moved tag, which is the standard attack when a maintainer account is compromised: the tag is repointed at a commit that steals secrets. A SHA cannot be repointed. Combine it with a minimal permissions block, OIDC instead of stored cloud keys, and no secrets in workflows that check out fork code.',
     },
    ],
    'practice': [
     {
      'task': 'Take a repository with no CI and build a pipeline: lint and test on pull requests with a matrix over two language versions, a build and a container push on merge to main, and a deploy job behind an environment with a required reviewer.',
      'good': 'A green pull request check that a reviewer can read, a matrix that actually runs both versions, a container tagged with the commit sha, and a deploy that cannot run without approval. A good answer quotes the run time before and after caching, and shows the permissions block at both levels.',
     },
     {
      'task': 'Make a deploy keyless: create a cloud role that trusts your repository through OIDC, remove the stored access key, and prove that a branch other than main cannot assume the role.',
      'good': 'A deploy that works with no long lived secret, a trust policy with a condition on the repo and the environment, and a failed run from a feature branch that shows the denial. A good answer says what the token contains, how long the credentials last, and what revoking access now looks like.',
     },
     {
      'task': 'Break your own pipeline on purpose with a pull request from a fork that tries to read a secret, then fix the workflow so the attempt fails and the check still reports.',
      'good': "A fork pull request whose run has no secrets and a read-only token, a privileged follow-up workflow that acts on the result without running the fork's code, and a note on which trigger you moved and why. A good answer names pull_request_target as the thing not to combine with a checkout of the head.",
     },
    ],
    'next': [
     ('GitHub Actions documentation', 'https://docs.github.com/en/actions'),
     ('Security hardening for GitHub Actions', 'https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions'),
     ('Configuring OpenID Connect in a cloud provider', 'https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect'),
     ('Billing for GitHub Actions, and the minute multipliers', 'https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions'),
    ],
}
