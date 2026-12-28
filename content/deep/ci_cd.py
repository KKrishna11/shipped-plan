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
   'body': "A pipeline is a control only if there is no other route to production. If a person can still copy a file onto a server, the pipeline is a suggestion, and the first incident will be fixed by the person who took the shortcut rather than by the process. Making it the only route is a permissions decision, not a tooling one: no human has write access to production, the deploy identity belongs to the pipeline, and every change to production is a commit that produced a run. That also makes the audit trivial, since the question who deployed this becomes a link to a run rather than an interview. Two exceptions have to be designed rather than discovered: the break-glass path for an outage, which should be an explicit role with an alert on its use, and the data fix, which should be a job in the same pipeline rather than a query run by hand in a console nobody logged.",
   'code': r'''# the only identity that can change production is the pipeline's, and it is assumable only by the pipeline
resource "aws_iam_role" "deploy" {
  name = "gh-deploy"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com" }
        StringLike   = { "token.actions.githubusercontent.com:sub" = "repo:acme/orders:ref:refs/heads/main" }
      }
    }]
  })
}

# break-glass: a role a human can assume only with an approval, and it pages when used
resource "aws_iam_role" "break_glass" {
  name                 = "prod-break-glass"
  max_session_duration = 3600
  assume_role_policy   = jsonencode({ Version = "2012-10-17", Statement = [{
    Effect    = "Allow"
    Principal = { AWS = "arn:aws:iam::111122223333:role/oncall" }
    Action    = "sts:AssumeRole"
  }] })
}''',
   'lang': 'hcl'},
  {'name': 'Build once and promote the artefact',
   'body': "The artefact that is tested must be the artefact that runs, and the way that fails is a pipeline that builds again for each environment, which means the thing that reached production was compiled after the tests and by a machine with different cache state. The fix is structural: one build step produces an immutable artefact with a version that is the commit, every later stage downloads that artefact by version, and nothing rebuilds. That gives three properties for free. A rollback is a redeploy of a known artefact rather than a rebuild of old code against new dependencies. A staging test is meaningful because it ran the same bytes. And the artefact can be signed and its provenance recorded, which is what supply-chain checks look for. The one thing to watch is the build's own nondeterminism, a dependency resolved from a floating range or a base image pulled as latest, because that turns one artefact into a different one on the next build and the version number stops meaning anything.",
   'code': r'''# build once, tag with the commit, and promote the same digest everywhere
name: ci
on: { push: { branches: [main] } }
jobs:
  build:
    runs-on: ubuntu-latest
    outputs: { digest: ${{ steps.push.outputs.digest }} }
    steps:
      - uses: actions/checkout@v4
      - id: push
        run: |
          IMAGE=ghcr.io/acme/orders
          docker build -t "$IMAGE:$GITHUB_SHA" .
          docker push "$IMAGE:$GITHUB_SHA"
          echo "digest=$(docker inspect --format='{{index .RepoDigests 0}}' "$IMAGE:$GITHUB_SHA")" >> "$GITHUB_OUTPUT"
  deploy_staging:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - run: |
          # the digest, not the tag: the tag can be moved, the digest cannot
          kubectl set image deploy/orders orders=${{ needs.build.outputs.digest }} -n staging
          kubectl rollout status deploy/orders -n staging --timeout=120s''',
   'lang': 'yaml'},
  {'name': 'Tests that fail the build, and the ones that only warn',
   'body': "A test suite in a pipeline has one job: to stop a change that is wrong. That requires a decision per test about whether a failure blocks the merge, and the decision is about confidence rather than about the test's name. Unit tests and contract tests block, because a failure means the code is wrong. A flaky end-to-end test that fails one run in five blocks nothing useful and trains people to re-run, so it should be quarantined, fixed, or moved to a nightly job rather than retried in the pipeline. Linters and coverage thresholds warn by default, because a coverage number is a weak signal and a lint rule that blocks a hotfix teaches people to disable the linter. The rule that keeps the suite trusted is that a red pipeline means a real problem, and the way to keep it is to delete or quarantine the tests that are not, deliberately and with a date, rather than letting them sit there teaching everyone to ignore the colour.",
   'code': r'''# one decision per suite, written down where the pipeline reads it
name: test
on: [pull_request]
jobs:
  unit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - run: pytest -q tests/unit --maxfail=1        # blocks: a failure is a wrong answer
  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pytest -q tests/contract                # blocks: the client would break
  lint:
    runs-on: ubuntu-latest
    continue-on-error: true                          # warns: never blocks a hotfix
    steps:
      - uses: actions/checkout@v4
      - run: ruff check .
  e2e:
    runs-on: ubuntu-latest
    continue-on-error: true                          # quarantined until it stops flaking
    steps:
      - uses: actions/checkout@v4
      - run: npx playwright test --grep @journey''',
   'lang': 'yaml'},
  {'name': 'Environments, secrets and configuration per stage',
   'body': "The same artefact behaves differently in staging and production because of configuration, and that difference is where most deploy incidents live: a missing variable, a wrong endpoint, a secret from the wrong account. Three rules reduce it. Configuration lives outside the artefact and is versioned as infrastructure, so the diff of a change to production is reviewable. Secrets are fetched at deploy time from a secret manager by the pipeline's identity, never stored in the repository or in a pipeline variable that a viewer can read. And the environments differ only in values, not in shape, so a variable that exists in staging and not in production is a failure the pipeline catches by comparing the two schemas rather than the first request that reads it. The pattern that catches the rest is a startup check in the application that fails fast when a required variable is missing, so a bad deploy dies in the rollout rather than at the first customer.",
   'code': r'''# configuration per environment, compared before the deploy rather than after the incident
import os, sys

REQUIRED = {
    "DATABASE_URL", "REDIS_URL", "STRIPE_KEY", "SENTRY_DSN", "FEATURE_CHECKOUT_V2",
}

def check_env(env: dict, strict: bool = True) -> list[str]:
    missing = sorted(REQUIRED - set(env))
    if strict and missing:
        sys.exit(f"missing configuration: {', '.join(missing)}")
    return missing

# in the app: fail at startup, not at the first request that needs the variable
def require(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set")      # the rollout fails, the customers do not
    return value

if __name__ == "__main__":
    print("staging missing:", check_env(os.environ, strict=False))
    print("database:", require("DATABASE_URL").split("@")[-1])   # host only, never the password''',
   'lang': 'python'},
  {'name': 'Deploy strategies: rolling, blue-green and canary',
   'body': "Three ways to move traffic from the old version to the new, and the choice is about how bad a bad version is. A rolling deploy replaces instances in batches and needs no extra capacity, which is why it is the default; its weakness is that both versions serve traffic at once, so a schema change or a cache format change has to be compatible in both directions. Blue-green runs the new version alongside the old and flips the router, which gives an instant rollback and costs double the capacity during the deploy. A canary sends a small share of traffic to the new version and watches the error rate and the latency before moving the rest, which is the only strategy that catches a bug that appears under real traffic rather than in a test. The rule that makes any of them work is that the rollback decision is automated: a canary without an alarm that reverts is just a slow deploy.",
   'code': r'''# a canary that reverts itself, so the decision is not a person watching a dashboard
apiVersion: flagger.app/v1beta1
kind: Canary
metadata: { name: orders, namespace: prod }
spec:
  targetRef: { apiVersion: apps/v1, kind: Deployment, name: orders }
  progressDeadlineSeconds: 120
  service:
    port: 80
  analysis:
    interval: 30s
    threshold: 2                 # two failed checks and it rolls back
    maxWeight: 50
    stepWeight: 10               # 10, 20, 30, 40, 50, then promote
    metrics:
      - name: request-success-rate
        thresholdRange: { min: 99 }
        interval: 30s
      - name: request-duration
        thresholdRange: { max: 300 }     # p99 in milliseconds
        interval: 30s
    webhooks:
      - name: load-test
        url: http://loadtester.prod/run
        timeout: 30s''',
   'lang': 'yaml'},
  {'name': 'Migrations and backwards-compatible schema changes',
   'body': "A deploy that changes code and schema at the same time cannot be rolled back, because the old code cannot run against the new schema. The way out is the expand and contract pattern: add the new column or table in one deploy while the old code ignores it, write to both in a second deploy while the read still uses the old one, switch the read in a third, and drop the old column in a fourth, weeks later. Each step is compatible with the version before and after it, which is what makes a rollback safe at any point. The other half is the migration's own mechanics: it has to be idempotent, it has to run before the new code needs it, and on a large table it has to be online, since a lock on a table with fifty million rows is an outage that the deploy caused. Two rules worth writing down: no migration that drops or renames in the same release as the code that stops using it, and every migration tested against a copy of production data at production size.",
   'code': r'''-- expand and contract, in four releases, each compatible with the one before it

-- release 1: add the column, nullable, no default that rewrites the table
ALTER TABLE orders ADD COLUMN total_minor BIGINT;
UPDATE orders SET total_minor = ROUND(total * 100) WHERE total_minor IS NULL;  -- batched, in chunks

-- release 2: the code writes both columns, reads the old one
--   INSERT INTO orders (..., total, total_minor) VALUES (..., ?, ?)

-- release 3: the code reads total_minor and stops writing total
-- release 4, after a rollback window: the old column goes
ALTER TABLE orders DROP COLUMN total;

-- the check that a migration is safe to run while the app is live
SELECT relname, n_live_tup, pg_size_pretty(pg_total_relation_size(relid)) AS size
FROM pg_stat_user_tables
WHERE relname = 'orders';''',
   'lang': 'sql'},
  {'name': 'Rollback that is a deploy, not a repair',
   'body': "The ability to go back is a property of the pipeline, not of a person with a backup. Rolling back means deploying the previous artefact, which is why build-once and immutable tags matter: the previous version still exists, unchanged, and the command is the same command with an earlier version. Three things have to be true for that to work. The database change is backward compatible, or the rollback is a data loss rather than a revert. The configuration is versioned with the artefact, since a rollback that keeps the new configuration is a half rollback. And the decision is rehearsed, because the first time a team rolls back should not be during an incident. The distinction worth keeping sharp is rollback versus roll-forward: a bad deploy is a rollback, a bad data migration is usually a roll-forward with a fix, and knowing which one you are in is the first question in the incident channel.",
   'code': r'''#!/usr/bin/env bash
# rollback is the same pipeline, pointed at the previous version, and it is rehearsed
set -euo pipefail

current="$(kubectl get deploy orders -n prod -o jsonpath='{.spec.template.spec.containers[0].image}')"
previous="$(kubectl rollout history deploy/orders -n prod --revision="$(( $(kubectl rollout history deploy/orders -n prod | tail -2 | head -1 | awk '{print $1}') ))")"

echo "current:  $current"
echo "rolling back to the previous revision"
kubectl rollout undo deploy/orders -n prod
kubectl rollout status deploy/orders -n prod --timeout=120s

# prove it: the version endpoint reports the commit, and the error rate settles
curl -fsS https://api.example.com/version
kubectl logs -n prod deploy/orders --since=2m | grep -c '"level":"error"' || true''',
   'lang': 'bash'},
  {'name': 'Pipeline security: OIDC, pinned actions and provenance',
   'body': "A pipeline holds the credentials that can change production, which makes it the most valuable thing in the repository and the usual way in. Four controls cover most of the risk. No long-lived cloud keys: the pipeline federates through OIDC, assumes a role scoped to the environment, and the trust policy restricts it to a branch and a repository. Third-party actions pinned to a commit SHA rather than a tag, because a tag can be moved and a compromised action runs with your token. The token's permissions declared explicitly and kept minimal, since a workflow that does not need write access should not have it. And provenance recorded, so the artefact carries a signed statement of which repository, commit and workflow built it, which is what lets you answer whether the thing in production came from the code you reviewed. The gap to watch is a pull request workflow that runs untrusted code with a secret available, which is the classic way a fork reads your tokens.",
   'code': r'''name: deploy
on: { push: { branches: [main] } }

permissions:
  contents: read
  id-token: write          # only what OIDC needs, nothing more

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    steps:
      # pinned to a commit SHA: a tag can be moved under you
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - uses: aws-actions/configure-aws-credentials@e3dd6a429d7300a6a4c196c26e071d42e034513
        with:
          role-to-assume: arn:aws:iam::111122223333:role/gh-deploy
          aws-region: ap-south-1
      - name: build with provenance
        run: |
          docker buildx build --provenance=true --sbom=true \
            --tag "$IMAGE:$GITHUB_SHA" --push .
      # a pull_request workflow must never have secrets: forks can read them
      # on: pull_request with no secrets and no id-token: write''',
   'lang': 'yaml'},
  {'name': 'Quality gates and coverage',
   'body': "A quality gate is a rule the pipeline enforces about what may merge, and the ones worth having are few. Tests pass, the contract check passes, the build produces an artefact, and the coverage of changed lines does not fall, which is stricter and more useful than a total coverage number because it asks whether the new code is tested rather than whether the old code is. A total coverage threshold is easy to satisfy with tests that assert nothing, and it punishes a team for deleting dead code. Two additions make a gate useful rather than annoying: a security scan on dependencies with a threshold that means something, and a check that the migration is reversible. Everything else, style, complexity, a lint rule, belongs in the editor and in review, because a gate that blocks a hotfix on a formatting rule teaches people to bypass gates.",
   'code': r'''# gates that mean something, and a coverage rule about the change rather than the repo
name: gate
on: [pull_request]
jobs:
  gate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - run: pip install -r requirements.txt -r requirements-dev.txt
      - name: tests
        run: pytest -q --cov=app --cov-report=xml
      - name: coverage of changed lines only
        run: |
          pip install diff-cover
          diff-cover coverage.xml --compare-branch=origin/main --fail-under=80
      - name: dependencies with known vulnerabilities
        run: pip-audit --strict --ignore-vuln GHSA-xxxx-xxxx-xxxx   # an explicit, dated exception
      - name: migration is reversible
        run: |
          alembic upgrade head && alembic downgrade -1 && alembic upgrade head''',
   'lang': 'yaml'},
  {'name': 'Feature flags and decoupling deploy from release',
   'body': "Deploying and releasing are two different events, and separating them is what makes a pipeline safe for a team that ships often. The deploy puts code in production with the new path off; the release turns it on for a percentage, a cohort or one customer. That decoupling gives three things: a bad change is switched off in seconds without a rollback, a feature can be tested on production traffic before it is announced, and a long-lived branch stops being necessary because unfinished work can ship behind a flag. The cost is debt, because a flag is a branch in the code that nobody deletes. The discipline that keeps it manageable is a default that is safe when the flag service is unreachable, an owner and a removal date on every flag, and a test that fails when a flag has been at one hundred percent for more than a release cycle.",
   'code': r'''# the flag lifecycle, enforced: every flag has an owner, a default and a removal date
FLAGS = {
    "checkout_v2":     {"owner": "payments", "default": False, "remove_by": "2027-02-01", "rollout": 10},
    "search_rerank":   {"owner": "search",   "default": False, "remove_by": "2027-03-15", "rollout": 0},
    "new_invoice_pdf": {"owner": "billing",  "default": True,  "remove_by": "2027-01-10", "rollout": 100},
}

import datetime, sys

def stale(flags: dict, today: datetime.date) -> list[str]:
    """Flags at 100 percent past their date are dead code with a switch attached."""
    return [name for name, f in flags.items()
            if f["rollout"] == 100 and datetime.date.fromisoformat(f["remove_by"]) < today]

def enabled(flags: dict, name: str, user_id: str, service_ok: bool) -> bool:
    f = flags.get(name)
    if f is None:
        return False
    if not service_ok:
        return f["default"]                  # the flag service is down: ship the shipped behaviour
    return hash(f"{name}:{user_id}") % 100 < f["rollout"]

print("stale flags:", stale(FLAGS, datetime.date(2027, 1, 15)))
print("enabled for user:", enabled(FLAGS, "checkout_v2", "u_88", service_ok=True))''',
   'lang': 'python'},
  {'name': 'Approvals and manual gates',
   'body': "A manual approval is a deliberate slow point, and the ones worth having are the ones where a person has information the pipeline does not: a change to a pricing rule that needs a commercial owner, a migration on a large table that needs a database engineer, a deploy during a freeze. The approval should be attached to the environment rather than to a person's memory, so the pipeline waits at the gate instead of someone announcing in a channel that they will deploy at four. Two failure modes are worth designing against. An approval that everyone can give is an approval nobody owns, so name the group and require one of them. And an approval that is granted automatically by a bot, because the button was the only way to make the pipeline green, is worse than no gate, since it produces a record of a decision nobody made. Keep the gates few, put the reason next to each one, and review them quarterly.",
   'code': r'''# the gate belongs to the environment, with a named approver and a reason
name: release
on:
  workflow_dispatch:
    inputs:
      reason: { description: "why this release now", required: true }

jobs:
  prod:
    runs-on: ubuntu-latest
    environment:
      name: production          # GitHub holds the required reviewers and the wait timer
      url: https://api.example.com
    steps:
      - name: record the approval
        run: |
          echo "approved by ${{ github.actor }} for: ${{ inputs.reason }}" | tee approval.txt
      - name: deploy
        run: ./deploy.sh --version "${{ github.sha }}"
      - name: freeze check
        run: |
          # a code freeze is a rule the pipeline can read, not a message in a channel
          if [ -f .freeze ] && [ "$(cat .freeze)" = "true" ]; then
            echo "release freeze in effect"; exit 1
          fi''',
   'lang': 'yaml'},
  {'name': 'Infrastructure as code in the pipeline',
   'body': "If the infrastructure is created by hand, the pipeline deploys an application into a world it does not describe, and the first environment rebuild is an archaeology project. Infrastructure as code in the pipeline means the same flow as the application: a plan on the pull request that a reviewer reads, an apply on merge by the pipeline's identity, and state that is locked and stored remotely. The properties that matter are that the plan is reviewed as part of the change, that the apply runs with the same identity every time rather than a person's credentials, and that a drift detection job runs on a schedule, because the console will be used during an incident and the code will no longer be the truth. Two habits keep it safe: a plan that shows no changes when nothing changed, which is the sign the code actually describes the world, and destructive changes flagged separately, since a plan that deletes a database reads like every other plan line.",
   'code': r'''# plan on the pull request, apply on merge, and detect drift on a schedule
name: infra
on:
  pull_request: { paths: ["infra/**"] }
  push: { branches: [main], paths: ["infra/**"] }

jobs:
  plan:
    runs-on: ubuntu-latest
    permissions: { id-token: write, contents: read, pull-requests: write }
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with: { role-to-assume: arn:aws:iam::111122223333:role/tf-plan, aws-region: ap-south-1 }
      - working-directory: infra
        run: |
          terraform init -input=false
          terraform plan -input=false -out=tfplan -no-color | tee plan.txt
          grep -E 'will be (created|destroyed|replaced)' plan.txt || echo "no changes"
      - name: apply on main only
        if: github.ref == 'refs/heads/main'
        working-directory: infra
        run: terraform apply -input=false -auto-approve tfplan''',
   'lang': 'yaml'},
  {'name': 'Ephemeral and preview environments',
   'body': "A preview environment is a full deployment of a branch, with its own URL and its own data, created when the pull request opens and destroyed when it merges. It changes review from reading a diff to using the thing, which is worth the cost for anything with a user interface or an integration, and it is the only way a product owner can approve a change before it reaches staging. The cost is real: every environment needs compute, a database and secrets, so the pattern that works is one shared cluster with a namespace or a schema per branch, seeded with a small deterministic dataset, and a hard rule that preview environments are deleted after a few days. Two failure modes are common. Preview environments that point at shared production-like data, which turns a preview into a data leak. And preview environments that nobody deletes, which is a slow bill and a slow cluster.",
   'code': r'''# one namespace per pull request, seeded, with a TTL that deletes it
name: preview
on:
  pull_request: { types: [opened, synchronize, reopened, closed] }

jobs:
  up:
    if: github.event.action != 'closed'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: |
          NS="preview-pr-${{ github.event.number }}"
          kubectl create namespace "$NS" --dry-run=client -o yaml | kubectl apply -f -
          kubectl -n "$NS" create secret generic db --from-literal=url="$PREVIEW_DB_URL" \
            --dry-run=client -o yaml | kubectl apply -f -
          helm upgrade --install orders ./chart -n "$NS" \
            --set image.tag="${{ github.sha }}" --set seed.demoData=true
          kubectl -n "$NS" annotate namespace "$NS" ttl-hours=72 --overwrite
          echo "https://pr-${{ github.event.number }}.preview.example.com" >> "$GITHUB_STEP_SUMMARY"
  down:
    if: github.event.action == 'closed'
    runs-on: ubuntu-latest
    steps:
      - run: kubectl delete namespace "preview-pr-${{ github.event.number }}" --ignore-not-found''',
   'lang': 'yaml'},
  {'name': 'DORA metrics and deployment frequency',
   'body': "Four numbers describe how a delivery process is doing: deployment frequency, lead time from commit to production, change failure rate, and time to restore. They are useful because they are hard to game in isolation: shipping more often raises the first and exposes a high failure rate, and a low failure rate achieved by shipping rarely shows up in the third and fourth. Measure them from the pipeline rather than from a survey, since every deploy is already an event with a timestamp and every incident has a start and an end. Two cautions. The numbers describe a system, not people, and using them to rank teams produces smaller batches and hidden failures rather than better delivery. And the direction matters more than the absolute value, because a team at weekly deploys with a low failure rate is doing better than one at hourly deploys that breaks production twice a day.",
   'code': r'''# the four numbers, from events the pipeline and the incident tool already record
from datetime import datetime, timedelta

deploys = [datetime(2026, 12, 1, 9), datetime(2026, 12, 1, 14), datetime(2026, 12, 2, 11),
           datetime(2026, 12, 2, 16), datetime(2026, 12, 4, 10)]
commits = {datetime(2026, 12, 1, 9): datetime(2026, 11, 30, 17),   # deploy time -> first commit
           datetime(2026, 12, 1, 14): datetime(2026, 12, 1, 10),
           datetime(2026, 12, 2, 11): datetime(2026, 12, 1, 9),
           datetime(2026, 12, 2, 16): datetime(2026, 12, 2, 12),
           datetime(2026, 12, 4, 10): datetime(2026, 12, 3, 15)}
incidents = [(datetime(2026, 12, 2, 12), datetime(2026, 12, 2, 13, 10))]

days = 7
print("deployment frequency:", round(len(deploys) / days, 2), "per day")
lead = [(d - commits[d]).total_seconds() / 3600 for d in deploys]
print("lead time, median hours:", round(sorted(lead)[len(lead) // 2], 1))
print("change failure rate:", round(100 * len(incidents) / len(deploys), 1), "%")
restore = [(end - start).total_seconds() / 60 for start, end in incidents]
print("time to restore, minutes:", [round(r) for r in restore])''',
   'lang': 'python'},
  {'name': 'Pipeline as code',
   'body': "A pipeline defined in a user interface is a pipeline that cannot be reviewed, tested or reproduced, and the first time it matters is when it breaks and nobody knows what changed. Pipeline as code puts the definition in the repository next to the code it builds, so a change to the build is a pull request with a diff, a reviewer and a history. It also makes the pipeline reusable: a shared workflow or a template for the common build, test and deploy steps, with the per-repository part small enough to read. Two habits make it work in practice. Test the pipeline itself on a branch before merging, using a manual trigger and a dry-run flag, because a broken pipeline definition blocks everyone. And keep the definition small, since a five-hundred-line pipeline file with conditions for every service is a program nobody reviews, and the fix is to move the logic into a script the pipeline calls.",
   'code': r'''# the pipeline file is small; the logic lives in scripts that can be run locally
name: build
on:
  push: { branches: [main] }
  pull_request:
  workflow_dispatch:            # so the pipeline can be tested on a branch

jobs:
  build:
    uses: acme/ci/.github/workflows/python-service.yml@v3     # the shared template
    with:
      service: orders
      python: "3.12"
      run_migrations: true
    secrets: inherit

  # and the step that would otherwise be forty lines of shell inside the yaml
  verify:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: ./scripts/verify.sh --service orders --sha "$GITHUB_SHA"''',
   'lang': 'yaml'},
  {'name': 'Notifications and deploy observability',
   'body': "A deploy is an event that changes production, so it belongs in the same timeline as the metrics and the errors. That means a deploy marker on the dashboards, a message in the channel that owns the service with the version, the change and the person, and a link to the run. Without it, every incident starts with a debate about whether the deploy was related, and the answer is usually visible in one graph if the deploy was marked. The other half is the noise budget: a channel that announces every green build is a channel nobody reads, so notify on failures and on production deploys, and keep the success notifications in the pipeline's own history. Two additions pay for themselves quickly: the deploy marker in the APM tool, so a latency change correlates with a version, and a check after five minutes that compares the error rate and the p99 against the previous hour and posts the result in the same thread.",
   'code': r'''# a deploy marker plus a post-deploy check, posted once, in the thread that matters
import time
import requests

def post_deploy_check(base_url: str, version: str, window_minutes: int = 5) -> dict:
    time.sleep(window_minutes * 60)
    errors = requests.get(f"{base_url}/internal/metrics/errors", params={"window": "5m"}).json()
    latency = requests.get(f"{base_url}/internal/metrics/latency", params={"window": "5m"}).json()
    before = requests.get(f"{base_url}/internal/metrics/baseline", params={"window": "1h"}).json()

    verdict = {
        "version": version,
        "error_rate": errors["rate"],
        "error_rate_before": before["error_rate"],
        "p99_ms": latency["p99"],
        "p99_ms_before": before["p99"],
    }
    verdict["ok"] = (errors["rate"] <= before["error_rate"] * 1.5 and latency["p99"] <= before["p99"] * 1.3)
    return verdict

def announce(webhook: str, verdict: dict) -> None:
    icon = "white_check_mark" if verdict["ok"] else "rotating_light"
    requests.post(webhook, json={"text": (
        f":{icon}: deploy {verdict['version']}: errors {verdict['error_rate']:.2%} "
        f"(was {verdict['error_rate_before']:.2%}), p99 {verdict['p99_ms']}ms "
        f"(was {verdict['p99_ms_before']}ms)")})''',
   'lang': 'python'},
  {'name': 'Smoke tests after deploy',
   'body': "A smoke test is the smallest set of checks that proves a deployment is alive and doing its job, and it runs against the deployed environment rather than against a mock. It should be a handful of requests: the health endpoint, one read that touches the database, one write that is safe to repeat, and one call to the most important dependency. The point is to catch the class of failure the unit tests cannot see, a missing environment variable, a migration that did not run, a security group that blocks the new pod, and to catch it in a minute rather than in the first customer's error report. Two rules keep it useful. Make the write idempotent or clean up after itself, because a smoke test that leaves data behind is a support ticket per deploy. And run it as part of the pipeline with the ability to fail the deploy, since a smoke test that reports and continues is a dashboard rather than a gate.",
   'code': r'''# the smoke test that runs after the deploy and fails the pipeline
import sys
import uuid
import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://api.example.com"

def check(name: str, ok: bool, detail: str = "") -> bool:
    print(("PASS " if ok else "FAIL ") + name + (" " + detail if detail else ""))
    return ok

def main() -> int:
    results = []
    health = requests.get(f"{BASE}/healthz", timeout=5)
    results.append(check("health", health.status_code == 200, str(health.status_code)))

    listing = requests.get(f"{BASE}/v1/products", params={"limit": 1}, timeout=5)
    results.append(check("read path", listing.status_code == 200 and "items" in listing.json()))

    key = f"smoke-{uuid.uuid4()}"
    write = requests.post(f"{BASE}/v1/carts", json={"key": key}, timeout=5)
    results.append(check("write path", write.status_code == 201))
    if write.status_code == 201:
        cleanup = requests.delete(f"{BASE}/v1/carts/{key}", timeout=5)   # leave nothing behind
        results.append(check("cleanup", cleanup.status_code == 204))

    return 0 if all(results) else 1

sys.exit(main())''',
   'lang': 'python'},
  {'name': 'Trunk-based development',
   'body': "Trunk-based development means everyone commits to one branch, at least daily, and any change that cannot be finished in a day ships behind a flag rather than in a branch. It is the practice that makes the rest of the pipeline worth having, because a long-lived branch is a merge conflict deferred, a test suite that runs against code nobody has integrated, and a review that cannot reason about the interaction between two changes. The requirements are unglamorous and all necessary: fast tests, so a commit gets a verdict in minutes; a feature flag system, so unfinished work can merge; small pull requests, so a review is a conversation rather than an afternoon; and a pipeline that can deploy any commit, so main is always releasable. The failure mode is a team that adopts the branch model without the flags and the tests, and ends up with a broken main and a culture of re-running the pipeline until it goes green.",
   'code': r'''# the checks that make a shared trunk safe: small changes, fast feedback, always releasable
from datetime import datetime, timedelta

def trunk_health(pull_requests: list[dict], pipeline_minutes: float) -> dict:
    stale = [pr for pr in pull_requests if (datetime.now() - pr["opened_at"]) > timedelta(days=1)]
    large = [pr for pr in pull_requests if pr["changed_lines"] > 400]
    return {
        "open_prs": len(pull_requests),
        "older_than_a_day": len(stale),
        "over_400_lines": len(large),
        "pipeline_minutes": pipeline_minutes,
        "trunk_ok": not stale and not large and pipeline_minutes <= 15,
    }

prs = [{"opened_at": datetime.now() - timedelta(hours=3), "changed_lines": 120},
       {"opened_at": datetime.now() - timedelta(hours=30), "changed_lines": 640}]
print(trunk_health(prs, pipeline_minutes=11))

# and the rule that goes with it: a change that cannot finish today ships behind a flag
# FLAG: checkout_v2 owner=payments default=false remove_by=2027-02-01''',
   'lang': 'python'},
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
