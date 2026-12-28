# -*- coding: utf-8 -*-
"""Deep page: GitHub Actions."""

from diagrams import chain, steps

PAGE = {
 "title": "GitHub Actions",
 "standfirst": "GitHub Actions runs code on GitHub's machines when something happens in your repository: a push, a pull request, a tag, a schedule, a comment. It is the default CI for most teams now, and the difference between a pipeline that helps and one that everyone ignores is a handful of decisions about permissions, caching, concurrency and what runs on a pull request from a stranger.",
 "what": {
  "plain": "A workflow is a YAML file in .github/workflows that says when to run, what jobs to run, and what steps each job has. A job gets its own virtual machine, or a container, or a self-hosted runner, and starts from a clean image with your repository checked out only if you ask for it. Steps in a job share that machine and run in order; jobs run in parallel unless you declare needs. The building blocks are actions, either written by GitHub, by a vendor, or by you, and they are fetched by reference at run time. Everything is triggered by an event, and every run has a token, a workspace, logs and a bill.",
  "picture": "A twelve person team with one product repo. Every pull request runs lint, a test matrix over two Node versions, and a build, about four minutes. A merge to main builds a container image, pushes it to the registry tagged with the commit sha, deploys to staging, and waits for one of two people to approve production. The deploy authenticates to AWS with a short lived token from OIDC, so there is no access key in the repository. The whole thing costs about 2,400 minutes a month, and the number the team actually watches is how long a pull request waits for its first check, because that is the number that decides whether people batch their commits.",
  "aside": "The mental model that prevents most incidents: a workflow file is code from your repository, running on a machine you do not own, with a token that has whatever permissions you gave it. Treat every fork pull request as hostile input and every secret as something that will eventually be printed.",
 },
 "why": {
  "problem": "Before CI, integration happened on a developer's laptop and the build was whatever that laptop had installed. Tests ran when someone remembered, the deploy was a wiki page with five manual steps, and the first sign of a broken main branch was a customer. A pipeline moves those checks to a machine that starts clean every time, so the answer to 'does this work' stops depending on who is asking.",
  "before": "Jenkins was the default for a decade: a server you ran, plugins you upgraded, and a Groovy file that only one person understood. Travis CI and CircleCI made it hosted and YAML shaped. GitHub Actions arrived in 2019 with two changes that mattered: the pipeline lives next to the code and is reviewed with it, and the marketplace turned every common task into a reusable action. The cost of that convenience is a supply chain: every action you reference is code you did not write, running with your token.",
  "aside": "The interview version is about tradeoffs. Actions is convenient and tightly coupled to GitHub, generous on public repos and metered on private ones, and its security model is the thing you have to get right, because the default is more permissive than most people assume.",
 },
 "concepts": [
  {"name": "Workflows, jobs and steps: the shape of a run",
   "body": "A workflow has a name, one or more triggers under on, and a map of jobs. Each job declares runs-on, and its steps run in order on that one machine. Jobs are independent by default: they start in parallel on separate runners, with separate filesystems, and a job that needs another one's output has to say so with needs and pass it through an artifact or an output. Steps share the job's workspace, so a checkout in step one is still there in step five, which is why a job is the unit of state and a workflow is the unit of orchestration. Triggers are events plus filters: branches, paths, tags, activity types. Getting the trigger wrong is the most common silent failure, because a workflow that never runs looks exactly like a workflow that passes, and the checks list simply does not show it.",
   "code": r'''name: ci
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
   "lang": "yaml"},
  {"name": "The runner: a fresh machine every time",
   "body": "A GitHub-hosted runner is a virtual machine created for the job and destroyed after it. That is the feature: no leftover state, no drift, no machine that only works because someone installed something in 2022. It is also the cost: every job pays for a checkout, a language install, and a dependency install, and the bill is per minute. The image is not bare: ubuntu-latest comes with a long list of preinstalled tools, and that list changes, which is why a build that depends on a preinstalled version breaks on a date nobody wrote down. The image is also not yours to keep: caching is the only supported way to carry anything between runs, and a self-hosted runner is the only way to keep a machine around, which brings back every problem the hosted runner solved, plus the security question of what untrusted code can do on a box inside your network.",
   "code": r'''jobs:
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
   "lang": "yaml"},
  {"name": "Secrets, tokens and the permissions model",
   "body": "Two things arrive in a workflow that can do damage: the GITHUB_TOKEN, which is created for every run and expires when the run ends, and any secret you have stored. The token's permissions are set at the repository or organisation level and can be narrowed per workflow with a permissions block, which is the single highest value line in most workflow files, because the default has historically been read and write to everything. Secrets are injected as environment variables or as inputs, are masked in logs, and are not passed to workflows triggered by a pull request from a fork, which is the protection that matters most and the one people try to work around. The workaround that breaks everything is pull_request_target: it runs in the context of the base repository, with secrets, and if it checks out the pull request's head and runs a script from it, the attacker's code has your token. Script injection is the other half: an expression like github.event.issue.title interpolated into a run block is attacker controlled text in a shell.",
   "code": r'''permissions:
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
   "lang": "yaml"},
  {"name": "Caching and artifacts, which are not the same thing",
   "body": "A cache is for things you can rebuild and want to avoid rebuilding: node_modules, a pip wheel cache, a Gradle directory, a Docker layer. It is keyed by a string you choose, scoped by branch, limited in size per repository, and evicted when it has not been used for a week, so it is an optimisation and never a correctness mechanism. An artifact is an output you want to keep: a build, a test report, a screenshot, a coverage file. Artifacts are attached to the run, downloadable, visible in the UI, and retained for a configurable number of days. The distinction matters because people use one for the other: caching a build to pass it between jobs works until the cache is evicted and the deploy gets an empty directory, and uploading node_modules as an artifact spends storage and minutes on something a cache does better. The key is the whole design: it has to change when the dependencies change, which means hashing the lockfile, and it must not change when they have not.",
   "code": r'''- uses: actions/cache@v4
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
   "lang": "yaml"},
  {"name": "Matrix builds and reusable workflows",
   "body": "A matrix expands one job definition into many runs: two operating systems by three language versions by two database versions is twelve jobs, in parallel, each with its own runner. include adds a combination and exclude removes one, and fail-fast decides whether the first failure cancels the rest, which is right for a deploy gate and wrong for a compatibility sweep you want the full picture of. A reusable workflow is a whole workflow in another file or another repository, called with workflow_call and given inputs and secrets, which is how twenty repositories share one build instead of copying YAML that drifts. A composite action is the smaller unit: several steps packaged as one action, used inside a job. Both are about one thing, which is that a pipeline copied twenty times is twenty pipelines, and the day the base image changes you find out which teams noticed.",
   "code": r'''jobs:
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
   "lang": "yaml"},
  {"name": "Deploying from Actions: environments, approvals and OIDC",
   "body": "A deploy job is an ordinary job with three extra things. An environment is a named target with its own secrets, protection rules, and history, and a required reviewer on an environment is how a pipeline gets a human gate without a separate tool. A concurrency group is what stops two deploys from the same branch running at once, and cancel-in-progress decides whether the older one is stopped or allowed to finish, which for a deploy should usually be false so a release is never killed halfway. OIDC is the change that removed the access key from the repository: the job asks GitHub for a short lived identity token, the cloud provider exchanges it for temporary credentials scoped to a role that trusts your repository, branch and environment, and nothing long lived exists to leak. The role's trust policy is the security boundary, so a condition on the branch or the environment claim is not optional.",
   "code": r'''jobs:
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
   "lang": "yaml"},
  {"name": "Speed and cost: queue time, minutes and what to cut",
   "body": "Two numbers decide whether a pipeline feels fast: how long a job waits for a runner, and how long it then runs. Queue time is usually zero on GitHub-hosted runners for public repositories and can be minutes at busy hours for private ones. Run time is the part you control, and it is dominated by setup: checkout, language install, dependency install, then the actual work. The fixes are unglamorous and measurable: cache the dependency directory keyed by the lockfile, split the slow job into parallel jobs, run the expensive suite only when relevant paths change, and stop running jobs whose result cannot change the merge decision. Minutes are billed with multipliers, Linux at 1x, Windows at 2x, macOS at 10x, so a matrix that adds macOS to a project that only ships Linux is ten times the cost for a check nobody reads. A self-hosted runner changes the bill and the security model at the same time.",
   "code": r'''# what a run actually spent, per job and per step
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
   "lang": "yaml"},
  {"name": "Debugging a failing run",
   "body": "The log is the first place to look and the last place people look properly: each step expands, and the failing step is not always the one with the red cross, because a step that failed and was allowed to continue hides the cause. gh run view --log-failed prints only the failed steps, which is the fastest way in from a terminal. Rerun with debug logging needs a secret named ACTIONS_STEP_DEBUG set to true, which turns on the runner's verbose output including the resolved context, and that is how you find an expression that evaluated to an empty string. A workflow that does not run at all is a trigger problem: the Actions tab shows nothing, and the answer is almost always a branch filter, a paths filter, a missing workflow_dispatch, or a fork pull request where the workflow has to be approved. Reproducing locally with act, or in a container with the same image, turns a fifteen minute feedback loop into seconds.",
   "code": r'''# from a terminal, the failed steps only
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
   "lang": "yaml"},
 ],
 "worked": [
  {"title": "The pipeline that took forty minutes",
   "problem": "A pull request takes 40 minutes to go green. Developers push, go to lunch, and come back to a failure from a commit they no longer remember. The team's answer is to ask for more runners, which does not help, because the time is not queue time.",
   "steps": [
    {"text": "Measure before changing anything. Per job timings, not a feeling about which step is slow.",
     "code": r'''gh run view 123456789 --json jobs \
  --jq '.jobs[] | {name, started: .startedAt, done: .completedAt}'
# test    08:00:04 -> 08:31:12   (31m)
# build   08:31:14 -> 08:40:02   (9m)
# the test job alone is 31 minutes, and it is one job''',
     "lang": "bash"},
    {"text": "Look inside the slow job. Setup is usually most of it, and it is usually repeated four times because the suite is not split.",
     "code": r'''# from the log, the timestamps of the setup steps
# checkout            4s
# setup-node         12s
# npm ci          2m41s      <- every job pays this
# npm test       27m12s      <- one process, one core
# upload coverage   18s''',
     "lang": "bash"},
    {"text": "Cache the install, split the suite, and stop running the full suite when only docs changed.",
     "code": r'''- uses: actions/cache@v4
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
     "lang": "yaml"},
    {"text": "Prove the change with the same measurement, and check the bill did not go up as much as the time went down.",
     "code": r'''# before: 40m wall clock, 41 job-minutes, 1 serial test job
# after:  6m wall clock, 34 job-minutes (4 shards + cache hits)
# npm ci: 2m41s -> 22s on a cache hit
# the merge queue stops running the full suite twice per PR''',
     "lang": "bash"}],
   "final": "A 40 minute pipeline that is 6 minutes because the time was measured per step, the install was cached, and the suite was sharded, with the same numbers quoted before and after."},
  {"title": "The release that deployed twice",
   "problem": "Two engineers merge within a minute of each other on a Friday. Both deploys run at the same time, each builds an image, each updates the same service, and the service ends up running the older commit while the newer one reports success. Nothing in the pipeline says a deploy is exclusive.",
   "steps": [
    {"text": "Read the runs and confirm the overlap, because a race is only believable with timestamps.",
     "code": r'''gh run list --workflow=deploy.yml --limit 5
# 08:14:02  deploy  main  9c1f2ab  success
# 08:14:31  deploy  main  4b77e10  success
# both finished after 08:19, and the ECS service revision went 41 then 40''',
     "lang": "bash"},
    {"text": "Make the deploy exclusive with a concurrency group, and do not cancel a deploy that is already running.",
     "code": r'''concurrency:
  group: deploy-production
  cancel-in-progress: false      # queue the next one, never kill a live release''',
     "lang": "yaml"},
    {"text": "Make the deploy idempotent, so running it twice with the same commit is a no-op rather than a second release.",
     "code": r'''# tag the image with the commit sha, never with latest
docker build -t $REGISTRY/web:$GITHUB_SHA .
# and let the service converge on that tag
aws ecs update-service --cluster prod --service web \
  --task-definition web:$TASK_DEF --force-new-deployment
# wait for the service to be stable before reporting success
aws ecs wait services-stable --cluster prod --services web''',
     "lang": "bash"},
    {"text": "Put a human gate in front of production, so a Friday merge is a decision and not a reflex.",
     "code": r'''environment:
  name: production
  url: https://app.example.com
# environment protection rule: required reviewers, 1 of 2 named people
# and a wait timer of 5 minutes, which is enough to notice a mistake''',
     "lang": "yaml"}],
   "final": "One deploy at a time, keyed to a commit rather than a moving tag, with a gate that makes a Friday release a choice."},
  {"title": "The token that leaked from a pull request",
   "problem": "A maintainer adds a workflow that labels incoming pull requests and runs a formatting check on them. It uses pull_request_target so it can comment on pull requests from forks. Two weeks later a fork's pull request runs a script that reads the token and the repository secrets and posts them to an external host.",
   "steps": [
    {"text": "Understand why pull_request_target exists and what it gives away. It runs in the base repository's context, with secrets and a read-write token, and the checkout it does by default is the base branch.",
     "code": r'''on: pull_request_target
jobs:
  label:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}   # attacker's code
      - run: npm ci && npm run lint                        # and it executes''',
     "lang": "yaml"},
    {"text": "Reproduce it in a throwaway repository, with a fork that prints its own environment instead of sending anything anywhere.",
     "code": r'''# in the fork's package.json, a postinstall script that prints the env
# "postinstall": "env | grep -E 'TOKEN|SECRET' | head"
# the run log shows GITHUB_TOKEN present and any repository secret in scope''',
     "lang": "bash"},
    {"text": "Fix it properly: split the workflow in two, so the privileged one never runs untrusted code and the unprivileged one never sees a secret.",
     "code": r'''# 1. unprivileged: runs on pull_request, no secrets, runs the code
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
     "lang": "yaml"},
    {"text": "Add the checks that keep it from coming back: pinned actions, a permissions block, and a review rule for workflow files.",
     "code": r'''# pin third party actions to a commit sha, not a tag
- uses: some-org/some-action@8f2c1a9d4b6e5f708192a3b4c5d6e7f8091a2b3c

# and make .github/workflows require review by a second person
# CODEOWNERS: /.github/workflows/ @acme/platform-team''',
     "lang": "bash"}],
   "final": "A privileged workflow that no longer runs fork code, a token scoped to one job, and a review rule on the directory that can grant permissions."},
  {"title": "The cache that pinned an old dependency for a week",
   "problem": "A security patch is merged, the lockfile is updated, and the pipeline still runs the old version for six days. Tests pass. On the seventh day a fresh runner builds without the cache and fails, and the team spends a day looking for a code change that does not exist.",
   "steps": [
    {"text": "Look at the cache key first. A key that does not include the lockfile can never notice a dependency change.",
     "code": r'''# wrong: the key never changes, so the first cache ever written wins
- uses: actions/cache@v4
  with:
    path: node_modules
    key: node-modules''',
     "lang": "yaml"},
    {"text": "Key on the lockfile hash, and cache the download directory rather than the installed tree, so a stale entry cannot silently satisfy npm ci.",
     "code": r'''- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}
    restore-keys: npm-${{ runner.os }}-
- run: npm ci --prefer-offline
# npm ci fails if the lockfile and package.json disagree, which is the check
# that turns a stale cache into an error rather than a mystery''',
     "lang": "yaml"},
    {"text": "Prove the cache cannot mask a change: bump a dependency in a branch and watch the key change in the log.",
     "code": r'''# the log line that tells you which key was used
# Cache restored from key: npm-Linux-9c1f2ab41d...
npm install lodash@latest --package-lock-only
git commit -am "bump lodash"
# next run: npm-Linux-4b77e10c2a...   <- a new key, a fresh cache''',
     "lang": "bash"},
    {"text": "Add a scheduled run with caching disabled, so a poisoned or stale cache is found by the calendar rather than by a customer.",
     "code": r'''on:
  schedule: [{cron: "0 3 * * *"}]     # a nightly run without any cache
env:
  CACHE_BUST: ${{ github.run_id }}    # included in the key, so it always misses''',
     "lang": "yaml"}],
   "final": "A cache key tied to the lockfile, an install command that fails loudly on a mismatch, and a nightly cold build that would have found this in a day."},
 ],
 "mistakes": [
  {"title": "Using pull_request_target with a checkout of the pull request",
   "wrong": r'''on: pull_request_target
steps:
  - uses: actions/checkout@v4
    with: {ref: "${{ github.event.pull_request.head.sha }}"}
  - run: npm test''',
   "right": r'''on: pull_request                     # no secrets, fork code is fine
steps:
  - uses: actions/checkout@v4
  - run: npm test
# and if you need to comment on the PR, do it from a workflow_run job''',
   "why": "pull_request_target runs with the base repository's secrets and a read-write token, and checking out the head means the fork's code executes with them. The attacker does not need to be clever: a postinstall script or a modified test config is enough. You find it in a security review, or after a token has been used from an IP that is not yours. Run untrusted code on pull_request, where secrets are withheld and the token is read-only, and keep privileged follow-up work in a separate workflow that never checks out the fork."},
  {"title": "Storing cloud access keys as repository secrets",
   "wrong": r'''- uses: aws-actions/configure-aws-credentials@v4
  with:
    aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
    aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}''',
   "right": r'''permissions: {id-token: write, contents: read}
- uses: aws-actions/configure-aws-credentials@v4
  with:
    role-to-assume: arn:aws:iam::123456789012:role/gha-deploy-prod
    aws-region: ap-south-1''',
   "why": "A long lived key sits in a secret that anyone with repository admin can read, never expires, and keeps working after the person who created it leaves. It is also the single credential that turns any workflow injection into a cloud breach. You find it by listing access keys and noticing one created in 2021 with no last used date. OIDC exchanges a short lived GitHub identity token for credentials scoped to a role whose trust policy names the repository, branch and environment, so nothing long lived exists to steal."},
  {"title": "No concurrency group on a deploy",
   "wrong": r'''jobs:
  deploy:
    runs-on: ubuntu-latest
    steps: [{run: ./deploy.sh}]''',
   "right": r'''concurrency:
  group: deploy-production
  cancel-in-progress: false''',
   "why": "Two merges in a minute start two deploys, and whichever finishes last wins the cluster while the other one still reports success. The failure is not a red run, it is a green run that shipped the wrong commit, which is worse. You find it by comparing the deployed image tag with the latest commit on main and finding they disagree. A concurrency group serialises the work, and cancel-in-progress false means a running release is never killed halfway through."},
  {"title": "A cache key that never changes",
   "wrong": r'''- uses: actions/cache@v4
  with: {path: node_modules, key: node-modules}''',
   "right": r'''- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}''',
   "why": "A static key restores the first cache ever written and never refreshes, so a dependency upgrade is invisible until the cache is evicted and a cold runner disagrees with every warm one. Caching node_modules also hides a broken lockfile, because the directory is already there. You find it as a build that fails only on a new runner, or as a fix that does not take effect for days. Key on the lockfile hash, cache the download directory rather than the installed tree, and run one scheduled build with no cache at all."},
  {"title": "Leaving the default token permissions in place",
   "wrong": r'''# no permissions block anywhere in the workflow''',
   "right": r'''permissions:
  contents: read
jobs:
  comment:
    permissions:
      contents: read
      pull-requests: write''',
   "why": "The GITHUB_TOKEN defaults to whatever the repository setting says, which in many older repositories is read and write to everything: contents, packages, issues, pull requests, actions. Any step that runs untrusted input then holds a token that can push to the default branch. You find it in a workflow that a compromised action used to commit to main. Set the workflow level to contents: read and grant write per job, and set the repository default to read only so a new workflow is safe before anyone remembers to add the block."},
 ],
 "interview": [
  {"q": "Walk me through what happens between a push and a check appearing on the pull request.",
   "a": "GitHub matches the push against the on triggers of every workflow on the default branch, applies the branch and path filters, and creates a run per matching workflow. Each run gets a GITHUB_TOKEN, a run id and a set of event payload data. Jobs are queued, a runner is provisioned for each one, and the steps run in order: checkout if you asked for it, then your commands and actions. Each job reports a status check back to the commit, and branch protection decides whether the pull request can merge on those checks. If the trigger does not match, nothing appears at all, which is why a missing check is a trigger problem before it is a permissions problem."},
  {"q": "What is the difference between a job and a step, and why does it matter?",
   "a": "A step runs inside a job on the same machine, sharing the filesystem and the environment. A job gets a fresh runner, so nothing survives between jobs except what you pass explicitly through artifacts or outputs. That is why a build in one job needs an upload and a download, and why a checkout has to be repeated in every job. It also decides the failure shape: a step failure fails its job and, by default, stops the remaining steps, while a job failure only stops jobs that need it."},
  {"q": "How do secrets behave on a pull request from a fork?",
   "a": "They are not passed at all. A pull_request run from a fork gets a read-only token and no repository secrets, which is deliberate, because the code is untrusted. A maintainer can approve the run, which allows it to execute but still does not expose secrets. The event that does have secrets is pull_request_target, which runs in the base repository's context, so it must never check out and execute the fork's code. If you need to act on a fork pull request, run the untrusted part on pull_request and do the privileged part in a separate workflow_run job that only reads the result."},
  {"q": "How would you give a workflow access to AWS without storing an access key?",
   "a": "OIDC. The job declares id-token: write, GitHub issues a short lived signed identity token describing the repository, ref and environment, and the AWS credential action exchanges it through STS for temporary credentials scoped to a role. The role's trust policy restricts which repository, branch and environment can assume it, so a fork or a feature branch cannot. Nothing long lived exists, credentials expire within the hour, and revoking access is editing a trust policy rather than rotating a key in twenty places."},
  {"q": "Cache or artifact: which one for a compiled binary that the deploy job needs?",
   "a": "An artifact, because the binary is an output you want to keep and be able to download and inspect, and it must exist for that run. A cache is best effort: it can be evicted, it is scoped by branch, and a miss is supposed to be harmless. Using a cache to pass a build between jobs works until the day it misses and the deploy receives an empty directory. Use the cache for dependency downloads, which are rebuildable, and the artifact for the thing you built."},
  {"q": "A workflow does not run when a pull request is opened. What do you check?",
   "a": "Whether the workflow file exists on the base branch, because pull_request workflows come from the base, not the head. Then the filters: branches, paths, and activity types. Then whether the workflow was disabled or the file has a YAML error, which shows as an invalid workflow rather than a failure. For a fork, the run may be waiting for maintainer approval. The Actions tab showing nothing at all is the signal that it is a trigger problem, because a run that started and failed would be visible."},
  {"q": "How do you stop two deploys from the same branch running at once?",
   "a": "A concurrency group on the deploy job or workflow, with a fixed group name for the environment and cancel-in-progress false so a running release is not killed halfway. That queues the second run behind the first rather than cancelling it. On top of that, make the deploy idempotent and keyed to a commit sha rather than a moving tag, and add an environment with required reviewers so the second one has a human decision in front of it anyway."},
  {"q": "A pipeline takes 40 minutes. How do you find out why, and what do you change first?",
   "a": "Per job and per step timings from the run, not an opinion. Setup is usually the bulk: checkout, language install, dependency install, repeated in every job. The order of fixes is cache the dependency install keyed by the lockfile, split the slow job into shards that run in parallel, skip jobs whose inputs did not change with paths filters, and cancel superseded runs per pull request with a concurrency group. Only then look at runner size, because a bigger runner speeds up the work but not the setup."},
  {"q": "What are the risks of using an action from the marketplace?",
   "a": "It is third party code running with your token, your secrets and network access to your cloud, and a tag is mutable, so the code behind actions/checkout@v4 can change without your repository changing. The mitigations are pinning to a commit sha, preferring actions published by GitHub or a vendor you trust, reading what the action does with its inputs, and keeping the workflow's permissions at the minimum the job needs so a compromised action has as little as possible to take. For internal use, a composite action in your own repository removes the supply chain entirely."},
  {"q": "How would you share one build definition across twenty repositories?",
   "a": "A reusable workflow in a central repository, called with uses and given inputs and secrets, pinned to a tag or a commit so an update is a deliberate change. Inside a repository, the smaller unit is a composite action that packages several steps. Both exist so the definition is written once: twenty copies of a YAML file are twenty pipelines that drift, and the drift is discovered on the day the base image or the token permission changes."},
 ],
 "practice": [
  {"task": "Take a repository with no CI and build a pipeline: lint and test on pull requests with a matrix over two language versions, a build and a container push on merge to main, and a deploy job behind an environment with a required reviewer.",
   "good": "A green pull request check that a reviewer can read, a matrix that actually runs both versions, a container tagged with the commit sha, and a deploy that cannot run without approval. A good answer quotes the run time before and after caching, and shows the permissions block at both levels."},
  {"task": "Make a deploy keyless: create a cloud role that trusts your repository through OIDC, remove the stored access key, and prove that a branch other than main cannot assume the role.",
   "good": "A deploy that works with no long lived secret, a trust policy with a condition on the repo and the environment, and a failed run from a feature branch that shows the denial. A good answer says what the token contains, how long the credentials last, and what revoking access now looks like."},
  {"task": "Break your own pipeline on purpose with a pull request from a fork that tries to read a secret, then fix the workflow so the attempt fails and the check still reports.",
   "good": "A fork pull request whose run has no secrets and a read-only token, a privileged follow-up workflow that acts on the result without running the fork's code, and a note on which trigger you moved and why. A good answer names pull_request_target as the thing not to combine with a checkout of the head."},
 ],
 "next": [
  ("GitHub Actions documentation", "https://docs.github.com/en/actions"),
  ("Security hardening for GitHub Actions", "https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions"),
  ("Configuring OpenID Connect in a cloud provider", "https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect"),
  ("Billing for GitHub Actions, and the minute multipliers", "https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions"),
 ],
}
COMPANY = [{
 "title": "CI and deploys for a twelve person product team",
 "context": "A team of twelve ships a Node and Postgres product from one repository. Two people own the pipeline, nobody owns it full time, and the rule the team agreed on is that a merge to main is a release to staging and a click away from production. The pipeline is the only thing that runs the tests, so its honesty matters more than its speed, and its speed decides whether people push small changes or big ones.",
 "flow": [
  {"step": "Pull requests run the checks that can change the merge decision, and nothing else",
   "code": r'''on:
  pull_request:
    paths-ignore: ["docs/**", "**/*.md", "design/**"]
concurrency:
  group: pr-${{ github.event.pull_request.number }}
  cancel-in-progress: true
permissions:
  contents: read''',
   "lang": "yaml"},
  {"step": "One test job, sharded, with the install cached by lockfile hash, and a report uploaded even when it fails",
   "code": r'''- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('package-lock.json') }}
- run: npm ci --prefer-offline
- run: npx jest --shard=${{ matrix.shard }}/4 --reporters=jest-junit
- uses: actions/upload-artifact@v4
  if: always()
  with: {name: junit-${{ matrix.shard }}, path: reports/junit.xml}''',
   "lang": "yaml"},
  {"step": "A merge to main builds one image, tagged with the commit, and pushes it to the registry",
   "code": r'''on:
  push: {branches: [main]}
jobs:
  image:
    permissions: {contents: read, packages: write}
    steps:
      - uses: actions/checkout@v4
      - uses: docker/login-action@v3
        with: {registry: ghcr.io, username: ${{ github.actor }}, password: ${{ secrets.GITHUB_TOKEN }}}
      - run: docker build -t ghcr.io/acme/web:${{ github.sha }} .
      - run: docker push ghcr.io/acme/web:${{ github.sha }}''',
   "lang": "yaml"},
  {"step": "Staging deploys automatically, production needs a reviewer, and both use the same job with a different environment",
   "code": r'''jobs:
  deploy:
    needs: image
    environment: ${{ inputs.environment }}
    concurrency: {group: deploy-${{ inputs.environment }}, cancel-in-progress: false}
    permissions: {contents: read, id-token: write}
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with: {role-to-assume: ${{ vars.DEPLOY_ROLE }}, aws-region: ap-south-1}
      - run: ./deploy.sh ${{ inputs.environment }} ghcr.io/acme/web:${{ github.sha }}''',
   "lang": "yaml"},
  {"step": "The migrations run as their own step with a lock, because two deploys running migrations at once is how a schema gets half applied",
   "code": r'''- run: |
    pg_advisory_lock=$(psql "$DATABASE_URL" -tAc "select pg_try_advisory_lock(42)")
    if [ "$pg_advisory_lock" != "t" ]; then echo "another migration is running"; exit 1; fi
    npm run migrate
    psql "$DATABASE_URL" -c "select pg_advisory_unlock(42)"''',
   "lang": "bash"},
  {"step": "The numbers the team watches are the pull request time to first check and the failure rate, not the number of runs",
   "code": r'''gh run list --workflow=ci.yml --limit 50 --json conclusion,createdAt,updatedAt \
  --jq '[.[] | select(.conclusion=="failure")] | length'
# weekly: p50 time from opened to first green check, and the flaky test list
# a test that fails 2 percent of the time is a test nobody trusts''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "A repository secret was exfiltrated by a pull request from a fork",
   "why": "The workflow that labelled pull requests used pull_request_target so it could write a comment, and it checked out the pull request's head to run a formatting check. The fork added a postinstall script. The token and the secrets were in scope because the trigger runs in the base repository's context.",
   "fix": "Split it: the formatting check runs on pull_request with no secrets and a read-only token, and a workflow_run job does the labelling with pull-requests: write and never checks out the fork. Add a CODEOWNERS rule on .github/workflows so a change to a trigger needs a second review."},
  {"what": "Two merges in ninety seconds left production on the older commit, with two green deploys",
   "why": "There was no concurrency group on the deploy job, so both runs updated the same service, and the ECS deployment that finished last was the one built from the older commit. Both runs reported success because both commands succeeded.",
   "fix": "A concurrency group per environment with cancel-in-progress false, images tagged by commit sha rather than latest, and a wait for services-stable before the job reports success so a green deploy means the service converged on that image."},
  {"what": "A security patch did not reach production for six days while every run was green",
   "why": "The workflow cached node_modules with a key that never changed. The lockfile was updated and merged, the cache restored the old tree, npm ci never ran because the directory existed, and the only runner that would have noticed was a new one. The nightly scheduled run had been disabled months earlier to save minutes.",
   "fix": "Cache the download directory keyed by the lockfile hash, run npm ci so a mismatch fails loudly, and keep one scheduled cold build a day. The minutes it costs are the cheapest insurance in the pipeline."}],
 "question": "Your pipeline is green and production is running the wrong commit. Which of the three failures above is that, and what would you add first: a concurrency group, a permissions block, or a cache key change?",
}, {
 "title": "A monorepo where CI became the bottleneck",
 "context": "A platform team owns a repository with forty packages, nine services and one workflow file that grew for three years. Every pull request runs every test for every package, so a one line change in a shared library takes 55 minutes and a change in docs takes the same. The team's real problem is not the pipeline, it is that people stopped opening small pull requests because each one costs an hour of waiting, and the reviews got bigger to compensate.",
 "flow": [
  {"step": "Split the monorepo pipeline into a detect job that decides what changed, and jobs that only run for the affected packages",
   "code": r'''jobs:
  changes:
    outputs:
      packages: ${{ steps.filter.outputs.changes }}
    steps:
      - uses: actions/checkout@v4
      - uses: dorny/paths-filter@v3
        id: filter
        with:
          filters: |
            core: ["packages/core/**"]
            api: ["services/api/**", "packages/core/**"]
            web: ["apps/web/**", "packages/ui/**"]''',
   "lang": "yaml"},
  {"step": "A matrix built from that output, so the job list is data rather than forty copy-pasted blocks",
   "code": r'''  test:
    needs: changes
    if: needs.changes.outputs.packages != '[]'
    strategy:
      fail-fast: false
      matrix: {package: ${{ fromJSON(needs.changes.outputs.packages) }}}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npm ci
      - run: npx turbo run test --filter=${{ matrix.package }}...''',
   "lang": "yaml"},
  {"step": "One reusable workflow per concern, called by the repo and by the two sibling repos, so a Node upgrade is one pull request",
   "code": r'''# .github/workflows/node-ci.yml
on:
  workflow_call:
    inputs: {package: {type: string, required: true}}
jobs:
  ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: 22, cache: npm}
      - run: npm ci && npx turbo run test --filter=${{ inputs.package }}...''',
   "lang": "yaml"},
  {"step": "A merge queue, so main is tested with the merge result rather than with each branch separately",
   "code": r'''# branch protection: require the ci check, and enable merge queue
# the queue builds a temporary branch with the pull request merged into main
# two pull requests that pass alone but break together are caught here''',
   "lang": "bash"},
  {"step": "Cache what is expensive and shared, and keep the cache keys per package so one package's bump does not invalidate everything",
   "code": r'''key: turbo-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}-${{ matrix.package }}
restore-keys: |
  turbo-${{ runner.os }}-${{ hashFiles('**/package-lock.json') }}-
  turbo-${{ runner.os }}-''',
   "lang": "yaml"},
  {"step": "Report the pipeline's own numbers weekly, because the cost of CI is paid in people's attention",
   "code": r'''gh run list --limit 100 --json createdAt,updatedAt,conclusion \
  --jq '[.[] | ((.updatedAt|fromdate) - (.createdAt|fromdate))] | (add/length/60)'
# p50 pull request pipeline: 55m -> 9m
# pull requests per week: 31 -> 74, and the median diff got smaller''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The detect job passed for a change that broke three downstream packages",
   "why": "The paths filter listed only the changed package's directory, and the shared library it depended on was not in the filter. The tests that would have caught it never ran, the check went green, and the break was found by a deploy.",
   "fix": "Express the dependency graph in the filter, or let the build tool compute it: turbo, nx and bazel all have an affected command that follows the graph. The filter is a cache of the graph and it drifts, so the graph should be the source of truth."},
  {"what": "Two pull requests passed separately and broke main together, twice in one week",
   "why": "Each pull request was tested against main as it was when the branch was created. Neither added a conflicting dependency on its own, and the combination did. The check on the second pull request was green when it merged.",
   "fix": "A merge queue, which builds the pull request merged with the current main before allowing the merge. It costs more compute and saves the rollback, and it also stops the pattern of re-running CI by hand until it passes."},
  {"what": "The pipeline got slower every month and nobody could say why",
   "why": "Each new package added a step to one job, and the job's checkout, install and cache restore were paid once per step rather than once per job. Nobody measured per-step time, so the growth was invisible until a one line change took an hour.",
   "fix": "Split into jobs by package with a matrix, measure per-step duration on every run and keep it in a dashboard, and set a budget for the p50 pull request time that a change has to justify exceeding."}],
 "question": "Your paths filter says a change is safe and main says otherwise. What is the source of truth for what a change affects, and how would you make the pipeline use it instead of a hand written list?",
}]

PROJECTS = [
 {"title": "A pipeline for a repository that has none",
 "brief": "Take a project with no CI and build the pipeline a small team actually needs: lint and test on pull requests, a build and image push on merge, a deploy behind an approval, and a cache that makes the second run fast. Measure it before and after.",
 "time": "A weekend",
 "stack": "GitHub Actions, a Node or Python project with tests, Docker, GHCR",
 "steps": [
  {"text": "Write the pull request workflow first, with a permissions block and a concurrency group from the start.",
   "code": r'''name: ci
on: {pull_request: {branches: [main]}}
permissions: {contents: read}
concurrency: {group: "pr-${{ github.event.pull_request.number }}", cancel-in-progress: true}
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: {node-version: 22, cache: npm}
      - run: npm ci
      - run: npm test''',
   "lang": "yaml"},
  {"text": "Measure the cold run, then add the cache and measure again, and keep both numbers in the README.",
   "code": r'''# run 1 (cold): npm ci 2m41s, total 3m52s
# run 2 (warm): npm ci 22s,   total 1m11s
- uses: actions/cache@v4
  with:
    path: ~/.npm
    key: npm-${{ runner.os }}-${{ hashFiles('package-lock.json') }}''',
   "lang": "yaml"},
  {"text": "Add the image build on merge, tagged with the commit and nothing else.",
   "code": r'''on: {push: {branches: [main]}}
jobs:
  image:
    permissions: {contents: read, packages: write}
    steps:
      - uses: actions/checkout@v4
      - run: docker build -t ghcr.io/${{ github.repository }}:${{ github.sha }} .
      - run: echo "${{ secrets.GITHUB_TOKEN }}" | docker login ghcr.io -u ${{ github.actor }} --password-stdin
      - run: docker push ghcr.io/${{ github.repository }}:${{ github.sha }}''',
   "lang": "yaml"},
  {"text": "Add the deploy job with an environment, an approval, and no stored cloud key.",
   "code": r'''deploy:
  needs: image
  environment: production
  permissions: {contents: read, id-token: write}
  steps:
    - uses: aws-actions/configure-aws-credentials@v4
      with: {role-to-assume: ${{ vars.DEPLOY_ROLE }}, aws-region: ap-south-1}
    - run: ./deploy.sh ghcr.io/${{ github.repository }}:${{ github.sha }}''',
   "lang": "yaml"}],
 "done": ["A pull request check that fails on a broken test and passes on a fix, both demonstrated",
          "Cold and warm run times recorded, with the cache key explained",
          "An image tagged with the commit sha, and a deploy that cannot run without approval",
          "No long lived cloud credential anywhere in the repository settings"],
 "learn": "That the shape of a workflow is a few decisions, permissions, triggers, state and concurrency, and that the rest is detail. This is also the artefact that answers most CI interview questions."},
 {"title": "A keyless deploy with OIDC",
 "brief": "Take a working deploy that uses a stored cloud access key and remove the key entirely: create a role that trusts your repository through OIDC, condition it on the branch and the environment, and prove that a feature branch cannot assume it.",
 "time": "An evening",
 "stack": "GitHub Actions, AWS (or GCP) free tier, OIDC",
 "steps": [
  {"text": "Create the identity provider and the role trust policy before touching the workflow.",
   "code": r'''{
 "Effect": "Allow",
 "Principal": {"Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"},
 "Action": "sts:AssumeRoleWithWebIdentity",
 "Condition": {"StringEquals": {
   "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
   "token.actions.githubusercontent.com:sub": "repo:acme/web:environment:production"}}}''',
   "lang": "bash"},
  {"text": "Swap the credential step, delete the secrets, and run it.",
   "code": r'''- uses: aws-actions/configure-aws-credentials@v4
  with: {role-to-assume: arn:aws:iam::123456789012:role/gha-deploy-prod, aws-region: ap-south-1}
- run: aws sts get-caller-identity
# "Arn": "arn:aws:sts::123456789012:assumed-role/gha-deploy-prod/GitHubActions"''',
   "lang": "yaml"},
  {"text": "Prove the negative case, which is the part that matters.",
   "code": r'''# run the same job from a feature branch with environment removed
# Error: Not authorized to perform sts:AssumeRoleWithWebIdentity
# the sub claim was repo:acme/web:ref:refs/heads/feature-x, which the policy rejects''',
   "lang": "bash"},
  {"text": "Write down the expiry and the revocation path, because that is what makes it auditable.",
   "code": r'''aws sts get-caller-identity --query Arn
# credentials expire after 1 hour by default (max session duration on the role)
# revoking access = editing the trust policy sub condition, or deleting the role
# no key to rotate, no key in a developer's shell history''',
   "lang": "bash"}],
 "done": ["A deploy with no stored access key, verified by listing the repository secrets",
          "A denied run from a branch the policy does not trust, with the error message quoted",
          "The role's session duration and the revocation path written in the README",
          "A note on what the token contains and which claims the policy checks"],
 "learn": "That keyless deploys are a trust policy problem rather than a tooling problem, and that the negative test is the part that proves the security property."},
 {"title": "A pipeline you can break on purpose",
 "brief": "Build a small pipeline, then write down and demonstrate five ways to break it: a fork pull request trying to read a secret, a cache key that pins an old dependency, two deploys at once, a workflow that never triggers, and a step that fails but does not stop the job. Keep the demonstration in the README.",
 "time": "Two evenings",
 "stack": "GitHub Actions, a throwaway public repository, a second account or a fork for the security case",
 "steps": [
  {"text": "Start with the fork attempt, because it is the one that costs money or data when it is real.",
   "code": r'''# in the fork: a postinstall that prints env
# "postinstall": "env | sort | head -50"
# run on pull_request: no secrets in the environment, token read-only
# run on pull_request_target with a checkout of head: secrets present''',
   "lang": "bash"},
  {"text": "Break the cache and prove a stale key hides a dependency change.",
   "code": r'''key: node-modules            # never changes
npm install lodash@latest --package-lock-only && git commit -am bump
# the run still uses the old tree; a runner with no cache disagrees''',
   "lang": "yaml"},
  {"text": "Race two deploys, then add the concurrency group and race them again.",
   "code": r'''# before: two runs overlap, the older image ends up live
concurrency: {group: deploy-prod, cancel-in-progress: false}
# after: the second run waits, and the last one to finish is the newest commit''',
   "lang": "yaml"},
  {"text": "Make a step fail without failing the job, then find it from the log.",
   "code": r'''- run: npm run lint || true       # the red flag this hides
- run: npm test
# gh run view --log-failed shows only the step that failed the job
# the lint failure is in the log of a step marked success''',
   "lang": "bash"}],
 "done": ["Five broken versions, each with the symptom and the fix in the README",
          "The fork attempt shown twice: once leaking in scope, once blocked",
          "A concurrency group that visibly queues the second deploy",
          "A note on which of the five a reviewer would catch and which only a run would"],
 "learn": "That most CI incidents are one of five known shapes, and that having seen each one makes the log readable instead of intimidating."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "system design",
 "debugging", "practical", "debugging", "system design", "practical",
]

DIAGRAMS = {"concept": {
 "Workflows, jobs and steps: the shape of a run": {
  "svg": chain([
   {"t": "Event", "s": "push, pull request, tag, schedule or a manual dispatch", "f": "fails here: a branch or path filter that does not match means the run never exists"},
   {"t": "Workflow file", "s": "YAML in .github/workflows on the base branch", "f": "fails here: a syntax error shows as an invalid workflow, not a failed one"},
   {"t": "Jobs queued", "s": "each job waits for a runner, in parallel unless needs says otherwise", "f": "fails here: no needs means a deploy can start before its tests finish"},
   {"t": "Runner provisioned", "s": "a fresh VM with an empty workspace and the image's tools", "f": "fails here: state from the previous job is not there, and a preinstalled version changed"},
   {"t": "Steps in order", "s": "checkout, install, run: sharing one filesystem", "f": "fails here: a step that fails stops the rest, unless it was written to continue on error"},
   {"t": "Status checks", "s": "each job reports to the commit, and branch protection reads them", "f": "fails here: a required check that never runs blocks the merge with no error to read"},
  ]),
  "caption": "From an event to a green check, and the six places where a pipeline silently does nothing.",
  "steps": steps(
   ("Event", "decides whether any workflow runs at all, from the event type and its payload", "a push, a pull request, a schedule tick, or a dispatch with inputs", "a paths filter that excludes the changed file means a documentation change and a source change look the same to the pipeline: one runs, one does not, and nobody notices until a broken main"),
   ("Workflow file", "holds the triggers, the jobs and the steps, and is read from the base branch for pull_request events", "a YAML document that GitHub validates before queueing anything", "a workflow added only on the feature branch does not run for its own pull request, which reads as a permissions problem and is a branch problem"),
   ("Jobs queued", "become independent units of work with their own runner and their own timeout", "a queue entry per job, with needs deciding the order", "two jobs with no needs run in parallel, so a deploy that should follow a test starts at the same second and can ship untested code"),
   ("Runner provisioned", "creates a clean machine from an image and drops the job into it", "an empty workspace, a token, and a set of environment variables", "a step that relies on a globally installed tool works until the image changes, and the failure arrives on a day when nothing in the repository changed"),
   ("Steps in order", "run one after another in the same workspace, sharing files and environment", "files on disk, exit codes, and outputs the next step can read", "a step written with a trailing true or continue-on-error hides a real failure, and the job goes green with a broken artifact"),
   ("Status checks", "report pass or fail to the commit so branch protection and reviewers can act on it", "a check run per job, with logs attached", "a required check that never runs leaves a pull request permanently unmergeable with no failing run to click, which is the most confusing state a pipeline can produce"),
  ),
 },
 "Deploying from Actions: environments, approvals and OIDC": {
  "svg": chain([
   {"t": "Merge to main", "s": "the workflow starts with the commit sha as the identity of the release", "f": "fails here: two merges at once start two deploys with no ordering"},
   {"t": "Build and push image", "s": "one image tagged with the sha, pushed to the registry", "f": "fails here: a moving tag such as latest means you cannot say what is deployed"},
   {"t": "Concurrency group", "s": "one deploy per environment at a time, queued not cancelled", "f": "fails here: without it the older run can finish last and win"},
   {"t": "Environment gate", "s": "required reviewers and environment scoped secrets", "f": "fails here: an approval that everyone can give is a formality"},
   {"t": "OIDC token exchange", "s": "GitHub's identity token traded for short lived cloud credentials", "f": "fails here: a trust policy without a sub condition trusts every repository"},
   {"t": "Deploy and verify", "s": "apply, wait for the service to be stable, report the revision", "f": "fails here: a job that reports success before the service converges hides a failed release"},
  ]),
  "caption": "A release from merge to a verified deploy, and the six places where a green run can still ship the wrong thing.",
  "steps": steps(
   ("Merge to main", "creates the run and fixes the commit sha that everything downstream is identified by", "a workflow run with a sha and a ref", "two merges a minute apart create two runs, and without a concurrency group both proceed against the same environment"),
   ("Build and push image", "produces the artifact the deploy will actually run, tagged immutably", "an image in the registry under the commit sha", "tagging with latest means the deploy cannot be traced to a commit, and a rollback is a guess about what latest was an hour ago"),
   ("Concurrency group", "serialises deploys per environment and decides whether the older run is cancelled", "a queue of at most one running deploy per group", "cancel-in-progress true on a deploy kills a release halfway, which is worse than waiting for it to finish"),
   ("Environment gate", "requires the named reviewers and exposes only that environment's secrets", "an approval record, and the environment's own secret set", "an environment with no protection rules is a label, and the first person to merge deploys to production without anyone reading the diff"),
   ("OIDC token exchange", "trades a signed GitHub identity token for temporary cloud credentials scoped to a role", "credentials valid for about an hour, with no long lived secret", "a trust policy that matches any repository, or any branch, lets a fork or a feature branch assume the production role"),
   ("Deploy and verify", "applies the change and waits for the service to report that it converged on the new revision", "a stable service, a revision number, and a health check", "a deploy that reports success right after the API call returns goes green while the rollout is still failing, and the alert arrives from a customer instead"),
  ),
 },
}}

VIDEOS = {
 "Workflows, jobs and steps: the shape of a run": {
  "id": "R8_veQiYBjI", "title": "GitHub Actions Tutorial - Basic Concepts and CI/CD Pipeline with Docker",
  "channel": "TechWorld with Nana", "length": "32:30", "views": "2,436,925",
  "why": "The video most people learn Actions from, and it earns it: events, jobs, steps, runners and a full pipeline with Docker, in the order the concepts depend on each other. Start here if the YAML still looks like configuration rather than a program.",
 },
 "The runner: a fresh machine every time": {
  "id": "HLKOBM49wFw", "title": "Self-Hosted GitHub Actions Runner (Real CI/CD Setup on Your Own Server)",
  "channel": "LearnwithDevOpsEngineer", "length": "16:18", "views": "4,485",
  "why": "Sets up a runner on a real server, which is the fastest way to see what a hosted runner is doing for you and what you take on when you keep the machine. A small channel, and the contrast with a hosted runner is the point of watching it.",
 },
 "Secrets, tokens and the permissions model": {
  "id": "ZLPAGWYYu28", "title": "Zombie Workflows And Other GitHub Actions Horror Stories - Paul Gerste",
  "channel": "1ns0mn1h4ck", "length": "38:29", "views": "99",
  "why": "A conference talk on exactly the attack class this concept is about, pull_request_target, script injection and workflows that keep running after they should stop. It has under a hundred views on this upload, which is a shame, because it is the clearest explanation of the failures that leak tokens.",
 },
 "Caching and artifacts, which are not the same thing": {
  "id": "LquNKOwvlsY", "title": "Cut GitHub Actions Build Times with Faster Runners and Caching (2027) - Avrea CI Tutorial",
  "channel": "Dan - Smart Tutorials", "length": "9:20", "views": "31,998",
  "why": "Nine minutes on where the time actually goes and what a cache key has to contain to be useful, with before and after timings. It is a vendor framed tutorial, so ignore the product pitch and keep the measurements.",
 },
 "Matrix builds and reusable workflows": {
  "id": "0ahRkhrOePo", "title": "Advanced GitHub Actions: workflows for production grade CI/CD - GitHub Universe 2019",
  "channel": "GitHub", "length": "40:12", "views": "20,877",
  "why": "GitHub's own talk on the features teams reach for once the basics work: matrices, reusable workflows and the patterns behind them. It is from 2019, so check the syntax against the current docs, and the design reasoning has not changed.",
 },
 "Deploying from Actions: environments, approvals and OIDC": {
  "id": "Sdzd4N6L5Hg", "title": "Authenticate GitHub Actions with AWS Using OIDC, No Secrets Needed",
  "channel": "Integrations Ninjas", "length": "17:29", "views": "15,884",
  "why": "The full setup on screen: the identity provider, the role trust policy and the workflow step that replaces a stored access key. It is AWS specific, and the trust policy is the part that transfers to any other cloud.",
 },
 "Speed and cost: queue time, minutes and what to cut": {
  "id": "0PbxpIao_EU", "title": "GitHub Actions Tutorial for Beginners – CI/CD Pipeline from Scratch (2026)",
  "channel": "Thetips4you", "length": "20:39", "views": "19,245",
  "why": "Builds a pipeline end to end with the job structure visible, which is what makes the cost conversation concrete: you can see which steps run on every push and which could be skipped. Recent, and a small channel relative to the big tutorials.",
 },
 "Debugging a failing run": {
  "id": "zuNHYiTcDJs", "title": "Run GitHub Actions Locally with Nektos Act",
  "channel": "Ana's Dev Scribbles", "length": "5:53", "views": "800",
  "why": "Five minutes on act, which runs a workflow on your laptop with the same event payload, so a fifteen minute feedback loop becomes seconds. Under a thousand views, and the single most useful tool for the failure you cannot reproduce by pushing.",
 },
}
