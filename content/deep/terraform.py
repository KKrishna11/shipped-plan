# -*- coding: utf-8 -*-
"""Deep page: Terraform."""

from diagrams import chain, steps

PAGE = {
 "title": "Terraform",
 "standfirst": "Terraform turns infrastructure into a diff. You describe what should exist, it works out what exists, and it shows you the difference before changing anything. Everything that goes wrong with it goes wrong in the middle of that sentence: the description, the record of what exists, or the approval of the diff.",
 "what": {
  "plain": "You write configuration in HCL: providers, resources, variables, outputs. Terraform reads it, reads a state file that records what it created last time, and compares the two to build a plan. Apply executes the plan through the provider's API, creating, changing or destroying resources, and updates the state. The state is not a cache. It is the mapping between your configuration and real infrastructure, and losing it is the same as losing track of what you own.",
  "picture": "A team manages 300 AWS resources by hand: click, note it in a wiki, hope. A new environment takes two weeks and is never quite the same as the old one. The rewrite is 40 files of HCL and a state file in S3 with locking. Creating a staging environment becomes one command, and the review of a change becomes a plan output that says exactly what will be created, changed and destroyed. The plan is the product. Everything else is bookkeeping.",
  "aside": "The mental model: Terraform does not know what you want, only what you wrote. A resource deleted from the configuration is a resource Terraform will destroy, and it will do that without asking twice if you type yes.",
 },
 "why": {
  "problem": "Infrastructure created by clicking cannot be reviewed, reproduced or audited. A change to a security group is a change nobody can see before it happens, and a second environment is a copy of a copy with the mistakes included. Declarative infrastructure fixes that by making the change a text diff, which can be reviewed by someone who is not the person clicking, and by making a new environment a parameter rather than a project.",
  "before": "Before declarative tools, infrastructure was scripts: a shell script of CLI calls, which is a list of actions and not a description of a state. Running it twice created two of everything, or failed halfway. The declarative turn was the realisation that the useful thing to store is the desired state and a record of what exists, so the tool can compute the steps, and so a failed run can be retried safely.",
  "aside": "In an interview, the questions are about state and about the plan. Anyone can write a resource block. The person who can explain what happens when the state file is lost, or why a plan showing a destroy is a stop sign, has run it for real.",
 },
 "concepts": [
  {"name": "What Terraform does: a graph of resources and a file that records it",
   "body": "A Terraform configuration is a set of resources, and the provider turns each one into API calls. Terraform builds a dependency graph from the references between them, so a subnet is created before the instance that uses it, and resources without a dependency are created in parallel. The graph is why ordering is implicit: you do not write the sequence, you write the references. The other half is the state file, which records the ids the provider returned. Without it, Terraform has no way to know that the resource in the configuration is the resource in the cloud, and the only remaining options are to import everything or to create a second copy. Three consequences follow from that design. Terraform only acts when you run it, so drift accumulates between runs and the next plan is where you discover it. The plan is a diff between three things: the configuration, the state, and what the provider reports when it refreshes. And anything not in the configuration is invisible to Terraform, which is why an object created by hand in the console is either adopted with an import block or silently ignored. The mental model that keeps you out of trouble is that the state is the truth about what Terraform manages, and the configuration is the truth about what it should be.",
   "code": r'''terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.60" }
  }
}

provider "aws" { region = "ap-south-1" }

resource "aws_vpc" "main" {
  cidr_block = "10.0.0.0/16"
  tags = { Name = "main" }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id      # the reference creates the dependency
  cidr_block = "10.0.1.0/24"
}''',
   "lang": "hcl"},
  {"name": "State: the file that is the infrastructure",
   "body": "The state file maps each resource in your configuration to a real object, by id, plus the attributes it had when Terraform last read them. It is how a plan knows that aws_instance.web is i-0abc123 rather than something to create. It also stores the dependency graph, the outputs, and any sensitive value the provider returned, in plain text unless the backend encrypts it. Four rules follow. It must be shared, or two engineers hold different ideas of what exists. It must be locked, or two applies race and one overwrites the other's result. It must be backed up with versioning, because losing it means Terraform offers to create duplicates of everything you already own. And it must be treated as secret, because a database password sits in it in clear text. The operations that save an afternoon are state mv to rename a resource without recreating it, state rm to stop managing something without destroying it, and import to adopt an object that already exists. Editing the file by hand is possible and occasionally necessary, but it is a surgery with no undo, so take a copy first and run a plan immediately after.",
   "code": r'''# the state, in S3 with locking, which is the minimum for a team
terraform {
  backend "s3" {
    bucket         = "acme-tfstate"
    key            = "prod/network/terraform.tfstate"
    region         = "ap-south-1"
    dynamodb_table = "tf-locks"      # locking, so two applies cannot race
    encrypt        = true
  }
}

# inspect it without opening the file
terraform state list
terraform state show aws_instance.web''',
   "lang": "hcl"},
  {"name": "Plan and apply: the diff you approve",
   "body": "A plan is a prediction: what will be created, changed and destroyed, computed from the configuration, the state and a refresh of the real resources. Read it before applying, and read the summary line first, because the symbols matter: a plus is a creation, a tilde is an in place update, a minus with a plus is a replacement, and a plain minus is a destroy. A replacement of a database is an outage, and it appears as an ordinary line in a plan. `-out` saves the plan so the thing you reviewed is the thing that runs, which is the only way an approval means anything. A plan can also be wrong in ways that matter. Values computed at apply time show as known after apply, so a change that depends on them cannot be fully predicted. A provider that does not refresh properly shows no change where there is drift. And a targeted plan applies part of a change set, which is useful in an incident and dangerous as a habit, because it hides the rest of the diff. `-detailed-exitcode` turns the plan into something CI can gate on, and the destroy count is the number a human has to read.",
   "code": r'''terraform plan -out=tfplan
# Plan: 3 to add, 1 to change, 1 to destroy.

terraform show tfplan            # the saved plan, exactly as it will run
terraform apply tfplan           # applies what was reviewed, no recompute

# the line that matters, and it looks like every other line:
# -/+ aws_db_instance.main (must be replaced)
#   ~ engine_version = "15.4" -> "16.1"   # forces replacement''',
   "lang": "bash"},
  {"name": "Resources, providers, variables: the basic vocabulary",
   "body": "A provider is a plugin that talks to one API, versioned and locked in .terraform.lock.hcl. A resource is one object with a type and a local name, and its arguments are the provider's API in HCL. A variable is an input with a type, a default and a description, and it is how one configuration serves several environments; the same variable can be set by a tfvars file, an environment variable, or the command line, and the order of precedence decides which wins. A local is a named expression, which is how you avoid repeating a concatenation five times. A data source reads something that already exists without managing it, which is how you refer to an existing VPC or the current AWS account. An output exposes a value to the caller, which is how a module returns something. Two habits make the vocabulary hold up: pin provider versions and commit the lock file so every machine resolves the same plugin, and put validation on variables, because a typo in an instance type otherwise reaches the provider's API and fails there with a message about an enum rather than about your input.",
   "code": r'''variable "instance_type" {
  type        = string
  default     = "t3.small"
  description = "size for the app instances"
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]
  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "app" {
  count         = 2
  ami           = data.aws_ami.ubuntu.id
  instance_type = var.instance_type
}

output "instance_ids" { value = aws_instance.app[*].id }''',
   "lang": "hcl"},
  {"name": "Modules: reuse without a copy",
   "body": "A module is a directory of configuration with inputs, which are variables, and outputs, which are the values it returns. Calling it is one block, and the same module with different inputs gives you staging and production from one definition. That is the point: a copy of a directory is a fork, and forks drift. Two habits make modules work. Keep them small enough to read, one concern each, rather than one module that creates an entire platform. And version them, from a git tag or a registry, so a change to the module is an upgrade you choose rather than something that arrives with the next plan. A module should not configure its own provider: the caller passes the provider, which is what lets the same module be applied to two accounts or two regions. Test the module by applying it to a throwaway account and asserting the outputs, because a module that plans cleanly and produces a broken network is the most expensive kind of reusable code. And when a module's interface changes, the consumers need a migration path: a moved block for renamed resources, and a documented breaking change in the tag.",
   "code": r'''# modules/service/main.tf  (inputs: name, instance_type, subnet_ids)
module "api" {
  source        = "git::https://github.com/acme/tf-modules//service?ref=v1.4.0"
  name          = "api"
  instance_type = "t3.small"
  subnet_ids    = module.network.private_subnet_ids
}

module "api_staging" {
  source        = "git::https://github.com/acme/tf-modules//service?ref=v1.4.0"
  name          = "api-staging"
  instance_type = "t3.micro"
  subnet_ids    = module.network.private_subnet_ids
}

# one definition, two environments, and an upgrade is a ref change''',
   "lang": "hcl"},
  {"name": "Remote state, locking and environments",
   "body": "Every environment needs its own state, because one state that holds staging and production means one apply can change both. There are three common ways to separate them: a directory per environment with its own backend key, workspaces within one configuration, or a separate repository. The directory approach is the least surprising, because the environment is a path and a plan cannot touch another one by accident. Locking is not optional in a team: S3 with DynamoDB, or the native locking in the newer backends, prevents two applies from reading the same state and writing conflicting results. And state access is an authorisation problem: whoever can read the bucket can read every secret in it, so the bucket policy is part of the security model rather than an afterthought. Two more details decide whether the layout survives. Cross-stack references should go through outputs and a remote state data source, with the consuming stack reading only the outputs it needs, because reading a whole state couples two stacks at every attribute. And workspaces look convenient until someone applies production with the staging workspace selected, which is why the workspace name belongs in the plan output and in the apply gate.",
   "code": r'''infra/
  modules/
  envs/
    staging/backend.tf      key = "staging/terraform.tfstate"
    production/backend.tf   key = "production/terraform.tfstate"

# workspaces instead, if the configuration is genuinely identical
terraform workspace new production
terraform workspace select production
terraform plan           # uses production/terraform.tfstate

# the check that stops an accident: which state am I in?
terraform workspace show && terraform state list | wc -l''',
   "lang": "hcl"},
  {"name": "Structure and practice: how a repository survives a year",
   "body": "The structure that survives is boring: a directory per environment, a modules directory, and no logic in the environment directories beyond wiring modules together. Formatting and validation run in CI, so style is not a review topic. The lock file is committed, so the provider versions are the same for everyone. Resources are named for what they are rather than for their index, so a plan reads as a sentence. And the two refactors that keep a growing repository sane are `moved` blocks, which record that a resource was renamed so Terraform does not destroy and recreate it, and `for_each` over a map, which adds and removes items without renumbering the ones in the middle. Tagging deserves the same discipline: every resource gets the same tags from a local, so cost allocation and ownership questions have an answer. The last habit is the one teams skip: a scheduled plan against production, run daily, so drift is a small diff reviewed in the morning rather than a surprise during an incident.",
   "code": r'''# moved: a rename without a destroy
moved {
  from = aws_instance.web
  to   = aws_instance.app
}

# for_each: adding a key does not disturb the others, unlike count
resource "aws_s3_bucket" "data" {
  for_each = toset(["raw", "curated", "exports"])
  bucket   = "acme-${each.key}"
}

# and the checks that belong in CI
terraform fmt -check -recursive
terraform validate''',
   "lang": "hcl"},
  {"name": "Plan in CI, apply gated: the workflow",
   "body": "The workflow that keeps infrastructure reviewable is: a pull request runs format, validate and a plan against the target environment, and the plan is posted for review. Merging does not apply. An apply is a separate, deliberate action, run from the same saved plan or from the merged commit with an approval, and it holds the lock for its duration. That separation is what makes the plan an approval rather than a preview. The details that matter are the credentials, which should be short lived and scoped per environment, the plan artefact, which must be the one that is applied, and a notification when a plan contains a destroy, because that is the line a human must read. Add a policy step that fails on the things the team has agreed to forbid, and a nightly plan that reports drift without applying it. The failure mode of a CI pipeline without the gate is a merge that applies itself, and the first time it destroys something nobody was watching the diff.",
   "code": r'''# the pipeline shape
# pull request:  fmt -check, validate, plan -out, post the plan as a comment
# merge:         nothing automatic
# apply:         manual trigger, same commit, approval required

terraform init -input=false
terraform plan -input=false -out=tfplan -var-file=envs/production.tfvars
terraform show -json tfplan | jq -r '
  [.resource_changes[] | select(.change.actions | index("delete")) | .address] | .[]'
# any output from that jq is a destroy, and it goes to a person''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The plan that destroyed a database",
   "problem": "A pull request bumps the database engine version from 15.4 to 16.1. The plan says 1 to change, and someone applies it on a Friday. The change is a replacement, the old instance is destroyed, and the restore takes six hours.",
   "steps": [
    {"text": "Read the plan for the replacement symbol, which is the line that means destroy and recreate.",
     "code": r'''terraform plan
# ~ engine_version = "15.4" -> "16.1"   # forces replacement
# -/+ aws_db_instance.main (must be replaced)''',
     "lang": "bash"},
    {"text": "Understand why the provider chose replacement: some arguments can be changed in place and some cannot.",
     "code": r'''# engine_version on RDS can be updated in place if you set it as an
# in place update; a version bump across major versions often cannot, and
# the plan is the only place that tells you which one you are getting''',
     "lang": "hcl"},
    {"text": "Put a guard on the resource, so a plan that would destroy it fails instead of proceeding.",
     "code": r'''resource "aws_db_instance" "main" {
  identifier        = "main"
  engine            = "postgres"
  instance_class    = "db.r6g.large"
  allocated_storage = 200

  lifecycle {
    prevent_destroy = true               # apply errors instead of destroying
    ignore_changes  = [engine_version]   # upgrades are a deliberate, separate change
  }
}''',
     "lang": "hcl"},
    {"text": "Make the upgrade a documented procedure: snapshot, change the version, verify, and only then remove the guard.",
     "code": r'''# 1. snapshot: aws rds create-db-snapshot --db-instance-identifier main \
#      --db-snapshot-identifier main-pre-16-1-2026-11-20
# 2. remove ignore_changes, keep prevent_destroy during the change window
# 3. plan, read it, apply, verify the connection and the schema
# 4. restore prevent_destroy and the ignore_changes for the next cycle''',
     "lang": "bash"},
    {"text": "Add the CI check that flags any plan with a destroy, so the next one is reviewed by a person rather than applied by habit.",
     "code": r'''terraform show -json tfplan | jq -r '
  .resource_changes[]
  | select(.change.actions | index("delete"))
  | "DESTROY \(.address)"' ''',
     "lang": "bash"}],
   "final": "A replacement line found in the plan, a prevent_destroy guard, a documented upgrade procedure, and a CI check that makes every destroy a reviewed decision."},
  {"title": "The state file that was committed to git",
   "problem": "A repository has terraform.tfstate in version control. Two engineers apply on the same afternoon, each overwrites the other's state, and the next plan wants to create 40 resources that already exist. The state file also contains a database password, in plain text, in git history.",
   "steps": [
    {"text": "Stop the bleeding: no more applies until the state is authoritative and shared.",
     "code": r'''# freeze applies, and take a copy of the current state from the last good commit
git show HEAD~5:terraform.tfstate > /tmp/recovered.tfstate''',
     "lang": "bash"},
    {"text": "Move the state to a shared backend with locking, and push the recovered version into it.",
     "code": r'''terraform {
  backend "s3" {
    bucket         = "acme-tfstate"
    key            = "production/terraform.tfstate"
    region         = "ap-south-1"
    dynamodb_table = "tf-locks"
    encrypt        = true
  }
}
terraform init -migrate-state''',
     "lang": "hcl"},
    {"text": "Reconcile the real infrastructure against the recovered state, which is a refresh and a read of the plan, not an apply.",
     "code": r'''terraform refresh
terraform plan          # anything to create that already exists is state drift
# for each one: terraform import <address> <id>''',
     "lang": "bash"},
    {"text": "Remove the state from the repository and rotate every secret it contained.",
     "code": r'''git rm --cached terraform.tfstate
echo '*.tfstate*' >> .gitignore
# the password is in the history: rotate it, then consider rewriting history''',
     "lang": "bash"},
    {"text": "Add the check that prevents a recurrence: CI fails if a state file is tracked.",
     "code": r'''git ls-files | grep -E '\.tfstate' && exit 1 || true''',
     "lang": "bash"}],
   "final": "State recovered from history into an encrypted, locked backend, the real resources imported to match, the file removed and the secrets rotated, and a CI check that a state file cannot be committed again."},
  {"title": "The apply that failed halfway and held the lock",
   "problem": "An apply creates twelve resources, fails on the fifth, and every subsequent run says the state is locked by a user who is not running anything. The team waits an hour for the lock to expire, and the next apply creates duplicates.",
   "steps": [
    {"text": "Read the error, because a failed apply leaves a partial state and a lock that is held by the run's id.",
     "code": r'''terraform apply
# Error: Error acquiring the state lock
# Lock Info: ID: 8f2c1a4e-3b7d-4c1e-9a55-2f0e6d8b9c31, Operation: OperationTypeApply, Who: ci-runner-7''',
     "lang": "bash"},
    {"text": "Confirm nothing is running before unlocking, because force unlocking during a real apply corrupts the state.",
     "code": r'''# check the CI job is finished, then
terraform force-unlock 8f2c1a4e-3b7d-4c1e-9a55-2f0e6d8b9c31''',
     "lang": "bash"},
    {"text": "Read the state to see what was created before the failure, so the next apply does not duplicate it.",
     "code": r'''terraform state list | wc -l      # 4 created, 8 missing
terraform plan                    # the plan should want the remaining 8, and nothing else''',
     "lang": "bash"},
    {"text": "Fix the cause of the failure, which is usually a dependency the configuration assumed rather than declared.",
     "code": r'''# the fifth resource needed a security group that was created by hand
# declare it, or reference the one that exists as a data source
data "aws_security_group" "app" {
  name = "app-sg"
}''',
     "lang": "hcl"},
    {"text": "Make a partial failure safe by design: small states, and resources that can be created independently.",
     "code": r'''# one state per layer: network, data, app
# a failure in app cannot leave the network half built''',
     "lang": "hcl"}],
   "final": "A lock confirmed stale and released, a state read to see what existed, the undeclared dependency made explicit, and the estate split into layers so one failure cannot poison everything."},
  {"title": "The environment that was a copy of a copy",
   "problem": "Staging was created by copying the production directory and changing the names. Six months later the two have diverged: staging has a fix production lacks, production has a security group staging never got, and nobody can say which is correct.",
   "steps": [
    {"text": "Diff the two directories, which is the evidence that a copy is a fork.",
     "code": r'''diff -r envs/production envs/staging | head -40
# 14 differences, of which 9 are not environment names''',
     "lang": "bash"},
    {"text": "Extract the shared part into a module, with the environment differences as inputs.",
     "code": r'''module "platform" {
  source = "../../modules/platform"
  env    = "production"
  size   = "large"
}
module "platform_staging" {
  source = "../../modules/platform"
  env    = "staging"
  size   = "small"
}''',
     "lang": "hcl"},
    {"text": "Move the existing resources into the module's addresses rather than recreating them.",
     "code": r'''moved {
  from = aws_instance.app
  to   = module.platform.aws_instance.app
}
# then terraform plan: it should show no changes, only moves''',
     "lang": "hcl"},
    {"text": "Version the module, so the next change is an upgrade with a plan rather than an edit in one environment.",
     "code": r'''source = "git::https://github.com/acme/tf-modules//platform?ref=v2.0.1"''',
     "lang": "hcl"},
    {"text": "Check the plan for both environments after the refactor, because a move that recreates something is a silent outage.",
     "code": r'''terraform plan -var-file=envs/production.tfvars    # 0 to add, 0 to change, 0 to destroy
terraform plan -var-file=envs/staging.tfvars''',
     "lang": "bash"}],
   "final": "Two environments diffed into 14 differences, the shared part extracted into a versioned module, the resources moved rather than recreated, and a plan showing no changes for either."},
 ],
 "mistakes": [
  {"title": "Keeping state in the repository",
   "wrong": r'''git add terraform.tfstate''',
   "right": r'''# state in an encrypted backend with locking, and *.tfstate in .gitignore''',
   "why": "State contains the mapping from configuration to real ids and the attributes of every resource, including secrets in plain text, so committing it publishes your infrastructure and its passwords to everyone with repository access. It also gives each engineer their own copy, so two applies each overwrite the other and the next plan wants to create things that already exist. You find it as a plan full of creations for resources that are visibly running. Use a shared backend with locking, and treat the bucket as a secret store."},
  {"title": "Using count where for_each belongs",
   "wrong": r'''resource "aws_s3_bucket" "data" {
  count  = length(var.buckets)
  bucket = "acme-${var.buckets[count.index]}"
}''',
   "right": r'''resource "aws_s3_bucket" "data" {
  for_each = toset(var.buckets)
  bucket   = "acme-${each.key}"
}''',
   "why": "With count, resources are addressed by index, so removing the second item from a list renumbers everything after it and Terraform destroys and recreates resources that did not change. With for_each the address is the key, so adding or removing one item disturbs nothing else. You find it as a plan that wants to replace ten buckets because a list entry was removed. Use for_each for anything identified by a name, and count only for identical copies."},
  {"title": "Applying a plan without reading the replacements",
   "wrong": r'''terraform apply -auto-approve''',
   "right": r'''terraform plan -out=tfplan && terraform show tfplan && terraform apply tfplan''',
   "why": "A replacement is printed as a normal line in a plan, and for a database or an instance it means the old object is destroyed and a new one created. An auto-approved apply is a decision made by whoever wrote the change, at the speed of the API, on a line nobody read. You find it as an outage with a plan in the logs that said must be replaced. Save the plan, read the summary and the destroy lines, and gate applies behind a human."},
  {"title": "Changing infrastructure outside Terraform",
   "wrong": r'''# a security group rule added in the console during an incident''',
   "right": r'''# the change made in configuration, planned and applied, or imported first''',
   "why": "Terraform's state is its memory, and a console change is a fact it does not know. The next plan either reverts the change without telling anyone or proposes a replacement to reconcile, and either way the infrastructure and the description have diverged. You find it as a plan that wants to remove a rule that production depends on. Make the change in configuration, and if it must be made by hand in an incident, import it or revert it before the next apply."},
  {"title": "Pinning no versions",
   "wrong": r'''terraform {
  required_providers { aws = { source = "hashicorp/aws" } }
}''',
   "right": r'''terraform {
  required_providers { aws = { source = "hashicorp/aws", version = "~> 5.60" } }
}
# and commit .terraform.lock.hcl''',
   "why": "Without a constraint, init resolves to the newest provider, so a plan run tomorrow uses different code than the plan reviewed today, and a provider release can change a default or a schema under you. You find it as a plan that suddenly wants changes nobody made, or a CI run that fails on an argument that was valid last week. Constrain the version, commit the lock file, and upgrade deliberately with a plan that shows what the upgrade does."},
 ],
 "interview": [
  {"q": "What is the Terraform state file and why does it matter so much?",
   "a": "It maps every resource in the configuration to the real object, by id, plus the attributes Terraform last saw. It is how a plan knows that aws_instance.web is i-0abc123 rather than something to create. Without it, Terraform can only create a second copy or import everything by hand. That is why the state is shared in a remote backend, locked so two applies cannot race, encrypted because it holds secrets, and backed up, because losing it is the difference between a plan and a rebuild of everything you already own."},
  {"q": "Walk me through what happens between writing a resource and the object existing.",
   "a": "Terraform reads the configuration and builds a dependency graph from the references between resources. Init has already fetched the providers, so each resource type knows how to talk to its API. Plan refreshes the real resources named in the state, compares them to the configuration, and produces a set of actions. Apply executes them in graph order, in parallel where there is no dependency, and writes the resulting ids and attributes back to the state. If an apply fails partway, the state reflects what was actually created, which is why a failed apply is recoverable rather than a mess."},
  {"q": "How do you handle multiple environments?",
   "a": "Separate state per environment, because one state means one apply can change both. I prefer a directory per environment with its own backend key, since the environment is then a path and a plan cannot touch another one by accident. The shared parts become a module, and the environment directories are wiring plus variables. Workspaces are fine when the configuration is genuinely identical and the only difference is variables, but they hide which environment you are in, and a workspace typo is a production change. Whichever I use, the environment is visible in the prompt and in the plan."},
  {"q": "A plan shows a resource must be replaced. What do you do?",
   "a": "Stop, and read why. The plan prints the attribute that forced the replacement, and it is usually a field the provider cannot change in place. Then decide whether the replacement is acceptable: for a stateless instance behind a load balancer, it is a rolling change; for a database, it is an outage and needs a procedure with a snapshot. Then add the guard: prevent_destroy on anything with data, and a CI check that lists every destroy in the plan so a human reads it. What I do not do is apply it because the plan was green."},
  {"q": "What is drift and how do you deal with it?",
   "a": "Drift is the difference between what the configuration says and what the real resources are, caused by changes made outside Terraform or by the provider changing something underneath. A plan refreshes and shows it, which is the detection. The fix depends on intent: if the change was legitimate, it belongs in the configuration and the plan should show no changes; if it was an incident workaround, import it or revert it. The permanent answer is a scheduled plan in CI that reports drift, so it is discovered in a report rather than during a deploy."},
  {"q": "When would you use a module, and what makes a module bad?",
   "a": "A module when the same shape of infrastructure appears more than once and should stay identical, which is the environment case and the per-service case. A module is bad when it is too big, because a module that creates a whole platform cannot be understood, tested or partially used; when it has no defaults, so every caller repeats the same twenty arguments; and when it is unpinned, so a change to it arrives in everyone's next plan without a decision. Small, versioned, with documented inputs and outputs."},
  {"q": "How do you keep secrets out of Terraform?",
   "a": "Acknowledge that the state will contain whatever a provider returns, so any secret that ends up in an attribute is in the state. Then: the state lives in an encrypted bucket with access control, secrets are passed in as variables from a secret manager at apply time rather than committed, and values that must not be readable at all are referenced by ARN rather than by value. For anything the provider itself generates, such as a database password, the option is to let the provider manage it and read it from the secret manager rather than from the state."},
  {"q": "How do you review an infrastructure change?",
   "a": "By the plan, not the diff. The HCL diff tells you what someone typed, and the plan tells you what will happen, including replacements, destroys and changes to resources the author did not mention because they are downstream. So the pull request carries the plan output, and the review reads the summary line, then every destroy, then every replacement. Anything with a destroy needs a reason in the description. And the apply runs the saved plan, so what was reviewed is what executes."},
  {"q": "An apply failed halfway and the lock is held. What now?",
   "a": "Confirm nothing is actually running, then force-unlock, because a lock released during a real apply corrupts the state. Then read the state to see what was created before the failure, and run a plan to see what remains. The plan should want the missing resources and nothing else; if it wants to create something that already exists, the state is wrong and that is an import, not an apply. Then fix the cause, which is usually a dependency the configuration assumed rather than declared, and consider splitting the state so a failure cannot leave a layer half built."},
  {"q": "Design the Terraform layout for a company with four environments, three teams and shared networking.",
   "a": "A modules repository, versioned by tag, with network, data and service modules small enough to read. Per environment, a directory with its own backend key, and inside it a layer per concern: network, then data, then services, each its own state so a failure or a blast radius is contained. The network layer is owned by the platform team and referenced by the others through remote state outputs, not copy pasted. Providers pinned with a committed lock file, plan on every pull request, apply gated behind an approval, and a scheduled plan that reports drift. Access to the state bucket scoped per environment, because state access is infrastructure access."},
 ],
 "practice": [
  {"task": "Bring an existing piece of hand-built infrastructure under Terraform without recreating it.",
   "good": "The resources written in configuration, then imported by id one at a time, with a plan that shows no changes once the import is complete. A note of anything the provider returns that cannot be set in configuration. And the proof: a plan with 0 to add, 0 to change, 0 to destroy, which is the only evidence that the description matches reality."},
  {"task": "Take one environment and split it into layered states.",
   "good": "A network state, a data state and a service state, each with its own backend key, and the service layer reading the network's outputs through a remote state data source. A plan for each showing no changes after the split, and a deliberate failure in the service layer that leaves the network untouched."},
  {"task": "Add a destroy guard to a CI plan.",
   "good": "A step that converts the saved plan to JSON and lists every resource with a delete action, failing the job or requiring an approval when the list is not empty. A test where a deliberate destroy appears in the output. And prevent_destroy on the resources where a replacement would be data loss, so the guard exists twice: in review and in the provider."},
 ],
 "next": [
  ["Terraform documentation: state, backends and locking", "https://developer.hashicorp.com/terraform/language/state"],
  ["Terraform documentation: modules and their inputs and outputs", "https://developer.hashicorp.com/terraform/language/modules"],
  ["Terraform documentation: the plan and apply workflow", "https://developer.hashicorp.com/terraform/cli/run"],
  ["Terraform documentation: moved blocks, import and refactoring", "https://developer.hashicorp.com/terraform/language/modules/develop/refactoring"],
 ],
}
COMPANY = [{
 "title": "An environment built by clicking, rebuilt as code",
 "context": "A fintech runs production on AWS, created over three years by whoever was on call. Staging is a smaller copy made by hand. Two engineers can create a new environment and it takes nine days, with a checklist in a document that is out of date. Compliance wants evidence that production changes are reviewed before they happen.",
 "flow": [
  {"step": "Start by importing what exists, because a rewrite that recreates production is not available to you",
   "code": r'''terraform import aws_vpc.main vpc-0a1b2c3d
terraform import aws_db_instance.main prod-db-1
# then plan: every remaining difference is either configuration to write
# or a real difference to accept''',
   "lang": "bash"},
  {"step": "Extract the shared shape into modules, with the environment as an input rather than a copy",
   "code": r'''module "platform" {
  source  = "git::https://github.com/acme/tf-modules//platform?ref=v1.2.0"
  env     = "production"
  size    = "large"
  vpc_id  = module.network.vpc_id
}''',
   "lang": "hcl"},
  {"step": "Move the state to an encrypted, locked backend with one key per environment, before anyone else touches it",
   "code": r'''terraform {
  backend "s3" {
    bucket         = "acme-tfstate"
    key            = "production/terraform.tfstate"
    dynamodb_table = "tf-locks"
    encrypt        = true
  }
}''',
   "lang": "hcl"},
  {"step": "Make the review a plan, and the apply a separate approved action, which is the compliance evidence",
   "code": r'''# pull request: plan posted as a comment, destroy lines flagged
# merge: nothing
# apply: manual, approval required, runs the saved plan''',
   "lang": "bash"},
  {"step": "Rebuild staging from the same modules, which is the test that the code can actually create an environment",
   "code": r'''terraform apply -var-file=envs/staging.tfvars
# nine days of checklist becomes 40 minutes, and the two environments match''',
   "lang": "bash"}],
 "failures": [
  {"what": "The first plan against production wanted to destroy a load balancer nobody had mentioned",
   "why": "The load balancer had been created by hand, was not in the state, and the configuration created a new one with the same name. Terraform planned to create its own and the provider's name collision made the plan read as a replacement, which is a line that looks ordinary.",
   "fix": "Every hand-built resource was imported before the first apply, and the plan was required to show no changes before the team was allowed to change anything. A destroy check in CI now blocks any plan with a delete action until it is approved by name."},
  {"what": "Two engineers applied on the same afternoon and the state lost 30 resources",
   "why": "The state was still local at that point, so each apply read its own file and wrote its own version. The next plan wanted to create resources that existed, and one apply created a duplicate database before it was stopped.",
   "fix": "State moved to S3 with DynamoDB locking the same week, applies restricted to CI with a single concurrency group, and a runbook for the case where a lock is genuinely stale."},
 ],
 "question": "What would you refuse to put under Terraform, and why?",
}, {
 "title": "A platform team's modules, and the day a module upgrade broke everything",
 "context": "A platform team of three maintains modules used by nine product teams. Each team has its own state and calls the shared modules by git ref. A change to the ingress module is merged to main and tagged, and every team is told to upgrade at their own pace.",
 "flow": [
  {"step": "Version modules by tag and never by branch, so an upgrade is a change a team chooses",
   "code": r'''module "ingress" {
  source = "git::https://github.com/acme/tf-modules//ingress?ref=v3.1.0"
}''',
   "lang": "hcl"},
  {"step": "Test a module by applying it in a scratch account, with a plan that must be clean on a second run",
   "code": r'''terraform apply -auto-approve -var-file=test.tfvars
terraform plan -detailed-exitcode    # exit 0 means no changes, which is the test''',
   "lang": "bash"},
  {"step": "Give every module a documented set of inputs with defaults, so a caller is not forced to repeat twenty arguments",
   "code": r'''variable "health_check_path" {
  type        = string
  default     = "/health"
  description = "path the target group checks"
}''',
   "lang": "hcl"},
  {"step": "Publish a changelog with the plan output for an upgrade, so a team can see what the version change does before adopting it",
   "code": r'''# v3.1.0 -> v4.0.0
# plan in the reference environment: 2 to change, 0 to destroy
# breaking: listener_rule_priority is now required''',
   "lang": "bash"},
  {"step": "Keep a reference environment on the newest version, so a module that cannot be applied is found before nine teams find it",
   "code": r'''# one environment always tracks main and runs a nightly plan
# a failing plan there blocks the release tag''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "Nine teams' plans started showing a replacement of their load balancer listeners after an unrelated module change",
   "why": "A team had pinned the module to a branch rather than a tag, so a merge to main arrived in their next plan with no version change and no review. The change itself was reasonable and the delivery was not.",
   "fix": "Branches are no longer an allowed ref, CI fails a plan whose module source does not end in a tag, and the module release now includes the plan output for the reference environment."},
  {"what": "A module upgrade required a manual step that nobody documented, and three teams applied it on a Friday",
   "why": "The new version renamed a resource, so without a moved block Terraform destroyed and recreated it. The changelog mentioned the rename as a note rather than as an action, and the reference environment had been rebuilt from scratch so it never hit the path.",
   "fix": "The module ships moved blocks for every rename, the changelog states whether an upgrade is safe to apply unattended, and the reference environment is a long lived one that upgrades in place rather than being rebuilt."},
 ],
 "question": "How would you decide when a module change is safe to apply unattended and when it needs a human in the loop?",
}]
PROJECTS = [
 {"title": "Import an existing environment into Terraform",
  "brief": "Take infrastructure that exists and bring it under management without recreating it, until a plan shows no changes.",
  "time": "A weekend for a small environment.",
  "stack": "Terraform, one cloud account you can afford to touch, the provider's CLI.",
  "steps": [
   {"text": "List what exists, because the configuration has to describe reality before it can manage it.",
    "code": r'''aws ec2 describe-vpcs --query 'Vpcs[].{id:VpcId,cidr:CidrBlock}'
aws ec2 describe-instances --query 'Reservations[].Instances[].{id:InstanceId,type:InstanceType}\'''',
    "lang": "bash"},
   {"text": "Write the resources, then import each one by id.",
    "code": r'''terraform import aws_vpc.main vpc-0a1b2c3d
terraform import aws_instance.app i-0abc123''',
    "lang": "bash"},
   {"text": "Plan, and for every difference decide: is the configuration wrong, or is the resource wrong?",
    "code": r'''terraform plan
# ~ tags = {} -> { Name = "main" }     configuration was incomplete
# -/+ instance_type = "t3.large" -> "t3.small"   do not apply this by accident''',
    "lang": "bash"},
   {"text": "Stop when the plan is clean, which is the definition of done.",
    "code": r'''terraform plan
# No changes. Your infrastructure matches the configuration.''',
    "lang": "bash"},
  ],
  "done": ["An inventory of existing resources", "Each one imported by id", "A plan with no changes",
           "A note of anything the provider cannot set from configuration", "A remote backend with locking"],
  "learn": "That importing is a slow, boring reconciliation, and that a clean plan is the only proof the description matches reality."},
 {"title": "Split one state into layers",
  "brief": "Take a single large state and split it into network, data and application layers, without destroying anything.",
  "time": "An evening.",
  "stack": "Terraform, a remote backend, terraform state mv.",
  "steps": [
   {"text": "Map the resources into layers, and check the dependencies between them.",
    "code": r'''terraform state list | sed 's/\..*//' | sort | uniq -c
# aws_vpc 1, aws_subnet 3, aws_db_instance 1, aws_instance 6''',
    "lang": "bash"},
   {"text": "Create the new directories with their own backend keys, then move each resource rather than recreating it.",
    "code": r'''terraform state mv -state-out=../data/terraform.tfstate \
  aws_db_instance.main aws_db_instance.main''',
    "lang": "bash"},
   {"text": "Wire the layers together with remote state data sources instead of outputs passed by hand.",
    "code": r'''data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "acme-tfstate"
    key    = "production/network/terraform.tfstate"
    region = "ap-south-1"
  }
}
# vpc_id = data.terraform_remote_state.network.outputs.vpc_id''',
    "lang": "hcl"},
   {"text": "Plan each layer and require no changes, which proves the move did not recreate anything.",
    "code": r'''for d in network data app; do (cd envs/production/$d && terraform plan); done
# each: No changes.''',
    "lang": "bash"},
  ],
  "done": ["A layer map with dependencies", "Each layer in its own state", "Remote state wiring between layers",
           "A clean plan for every layer", "A deliberate failure in one layer that leaves the others untouched"],
  "learn": "That state can be moved without touching real infrastructure, and that a clean plan after the move is the proof."},
 {"title": "A plan gate in CI",
  "brief": "Make a pull request produce a plan, post it for review, and block any plan that destroys something.",
  "time": "A weekend.",
  "stack": "Terraform, a CI system, short lived cloud credentials.",
  "steps": [
   {"text": "Run fmt, validate and a plan on the pull request, with credentials that expire.",
    "code": r'''terraform fmt -check -recursive
terraform init -input=false
terraform plan -input=false -out=tfplan''',
    "lang": "bash"},
   {"text": "Turn the plan into a review artefact, with the summary line first.",
    "code": r'''terraform show -no-color tfplan | head -40 > plan.txt
terraform show -json tfplan | jq -r '
  "\(.resource_changes | length) changes"' >> plan.txt''',
    "lang": "bash"},
   {"text": "Fail the job when the plan contains a destroy, unless the pull request is labelled for it.",
    "code": r'''n=$(terraform show -json tfplan | jq '[.resource_changes[] | select(.change.actions|index("delete"))] | length')
if [ "$n" -gt 0 ] && [ "$ALLOW_DESTROY" != "true" ]; then exit 1; fi''',
    "lang": "bash"},
   {"text": "Make the apply a separate approval that runs the same plan, not a recompute.",
    "code": r'''# apply job: downloads the tfplan artefact from the reviewed run
terraform apply tfplan''',
    "lang": "bash"},
  ],
  "done": ["Plan on every pull request", "The plan posted as a review artefact", "A destroy gate with an explicit override",
           "Apply that consumes the reviewed plan", "Short lived credentials for both jobs"],
  "learn": "That an approval only means something if the thing approved is the thing that runs, which is why the plan is saved."},
]
INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "fundamentals", "practical",
 "practical", "practical", "debugging", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What Terraform does: a graph of resources and a file that records it": {
  "svg": chain([
   {"t": "Configuration", "s": "resources, variables and references in HCL", "f": "fails here: a resource removed from the file is a resource Terraform will destroy"},
   {"t": "Providers", "s": "plugins pinned in the lock file, one per API", "f": "fails here: an unpinned provider changes a default and the plan changes under you"},
   {"t": "State", "s": "the mapping from each resource to a real id", "f": "fails here: local state means two engineers hold two versions of the truth"},
   {"t": "Refresh", "s": "read the real resources and compare", "f": "fails here: a console change appears as drift and gets reverted without a decision"},
   {"t": "Plan", "s": "the actions, with replacements marked", "f": "fails here: a replacement reads like an ordinary line and destroys a database"},
   {"t": "Apply", "s": "execute in graph order, then write the state back", "f": "fails here: a failure partway leaves a partial state and a lock"},
  ]),
  "caption": "The loop from configuration to real infrastructure, and where each step lies to you.",
  "steps": steps(
   ("Configuration", "is the only description of intent, so what is absent from it is a request to remove", "HCL files, reviewed as a diff", "deleting a resource block is a destroy that the diff shows as a small deletion and the plan shows as a real one"),
   ("Providers", "translate resources into API calls, and their versions decide the semantics", "a provider plugin, pinned in .terraform.lock.hcl", "an unpinned provider resolves to the newest release, so a plan run tomorrow can differ from the plan reviewed today"),
   ("State", "records what was created, so the plan can compare rather than guess", "an encrypted remote object with locking", "state held locally by each engineer means two applies each write their own version and the next plan wants to create what already exists"),
   ("Refresh", "reads the real resources, which is how drift is discovered", "current attributes for every managed resource", "a change made in the console is reverted or reconciled by the next apply, and either way it happens without a person deciding"),
   ("Plan", "computes the actions and shows them before anything happens", "a saved plan file, with a summary and per resource changes", "a replacement is one line among many, and for a database or an instance it means the old object is destroyed before the new one exists"),
   ("Apply", "executes in dependency order and updates the state as it goes", "real resources, and a state that matches them", "a failure partway through leaves some resources created and the lock held, and the next run must read the state before it does anything else"),
  ),
 },
 "Resources, providers, variables: the basic vocabulary": {
  "svg": chain([
   {"t": "Provider", "s": "the plugin that talks to one API, pinned by version", "f": "fails here: two providers for the same cloud with different defaults"},
   {"t": "Variable", "s": "an input with a type and a default, the environment's difference", "f": "fails here: a secret passed as a variable ends up in the state"},
   {"t": "Data source", "s": "something that already exists, read but not managed", "f": "fails here: a resource that should be managed is read as data, so it is never fixed"},
   {"t": "Resource", "s": "one object, with the provider's arguments", "f": "fails here: a resource named by index, so removing one renumbers the rest"},
   {"t": "Output", "s": "a value exposed to the caller or to another layer", "f": "fails here: an output that exposes a secret to anyone who can read the state"},
  ]),
  "caption": "The five things in almost every configuration, and the mistake each one invites.",
  "steps": steps(
   ("Provider", "decides which API the resources speak to and which version of its semantics you get", "a plugin, and a version constraint in the configuration", "two provider blocks for the same cloud with different regions or accounts make a resource land somewhere unexpected, and the plan looks normal"),
   ("Variable", "carries the difference between environments without forking the configuration", "a typed input with a default and a description", "a secret passed as a variable is written into the state, which is why secrets belong in a manager and are referenced rather than embedded"),
   ("Data source", "reads something that already exists so a resource can refer to it", "attributes of an object Terraform does not manage", "an object that should be managed but is read as data is never corrected when it drifts, and the configuration appears complete"),
   ("Resource", "is the unit of management, with a local name that is the address in the state", "the real object, tracked by id", "a resource addressed by index in a count means removing an item from the list renumbers everything after it and replaces resources that did not change"),
   ("Output", "exposes a value to another layer or to a person", "a named value in the state", "an output carrying a secret makes the state the place the secret is read from, which widens who needs access to it"),
  ),
 },
}}

VIDEOS = {
 "What Terraform does: a graph of resources and a file that records it": {
  "id": "l5k1ai_GBDE", "title": "Terraform explained in 15 mins | Terraform Tutorial for Beginners",
  "channel": "TechWorld with Nana", "length": "18:15", "views": "2,277,068",
  "why": "The clearest short explanation of the loop: configuration, state, plan, apply, and why the state file exists at all. Over two million views, and it earns them by explaining the model rather than the syntax.",
 },
 "State: the file that is the infrastructure": {
  "id": "UDBVCzg2IRo", "title": "Managing Terraform State Files",
  "channel": "Spacelift", "length": "15:18", "views": "10,180",
  "why": "Takes state seriously as a subject: what is in it, why it must be shared and locked, and what happens when it is lost. Vendor content, and the treatment of state corruption and recovery is the part that is hard to find elsewhere.",
 },
 "Plan and apply: the diff you approve": {
  "id": "_45W3Z8XWL4", "title": "Terraform Basics",
  "channel": "HashiCorp, an IBM Company", "length": "21:20", "views": "101,787",
  "why": "The vendor's own walk through init, plan and apply on a real configuration, which is the loop this concept is about. Plain, accurate, and it shows the plan output you are supposed to read.",
 },
 "Resources, providers, variables: the basic vocabulary": {
  "id": "SLB_c_ayRMo", "title": "Terraform Course - Automate your AWS cloud infrastructure",
  "channel": "freeCodeCamp.org", "length": "2:20:58", "views": "2,201,146",
  "why": "A full course that builds real AWS infrastructure from the vocabulary up, which is the fastest way to see resources, variables and data sources used together. Over two hours, so use it as a reference for the section you are writing.",
 },
 "Modules: reuse without a copy": {
  "id": "LVgP63BkhKQ", "title": "How to Build Reusable, Composable, Battle tested Terraform Modules",
  "channel": "HashiCorp, an IBM Company", "length": "38:59", "views": "170,074",
  "why": "Module design from the vendor, including inputs, outputs and versioning, which are the decisions that make a module reusable rather than a fork. The most substantial module material here.",
 },
 "Remote state, locking and environments": {
  "id": "YsEdrl9O5os", "title": "4/30 - Terraform State file management with AWS S3 | Remote Backend",
  "channel": "Tech Tutorials with Piyush", "length": "17:25", "views": "22,914",
  "why": "Shows the S3 backend and locking being set up, which is the configuration every team needs and most tutorials skip. Part of a numbered series, and it stands alone as a setup guide.",
 },
 "Structure and practice: how a repository survives a year": {
  "id": "gxPykhPxRW0", "title": "8 Terraform Best Practices that will improve your TF workflow immediately",
  "channel": "TechWorld with Nana", "length": "8:57", "views": "276,071",
  "why": "Eight practices in nine minutes, including naming, file layout and avoiding hardcoded values, which is the discipline this concept is about. Short enough to watch before starting a repository rather than after.",
 },
 "Plan in CI, apply gated: the workflow": {
  "id": "W6nbZnPxUkU", "title": "How I Run Terraform CI/CD (Automated Plan & Apply)",
  "channel": "Josh Geissler", "length": "8:12", "views": "1,187",
  "why": "A working pipeline with a plan on pull request and an apply behind an approval, which is exactly the separation this concept argues for. Under two thousand views, and it is the most concrete version of the workflow I found.",
 },
}

PAGE["concepts"].extend([
 {"name": "Declarative infrastructure and desired state",
  "body": "Declarative means you describe the end state and the tool works out the steps. Terraform reads the configuration, reads the state, refreshes the real objects, and computes the smallest set of API calls that turns one into the other. That is why the same configuration can be applied twice with no effect the second time, which is the property a provisioning script does not have: a shell script that creates a bucket fails the second time or creates a second bucket, and every script accumulates conditionals until it becomes a program nobody can reason about. The cost of the model is that Terraform is not a controller. Kubernetes reconciles continuously; Terraform reconciles when you run it, so a resource changed by hand stays changed until the next plan, and a resource deleted by hand is recreated on the next apply rather than instantly. Two practical consequences. Anything that must be enforced continuously belongs in a policy or a controller, not in Terraform. And the configuration has to describe the whole object, because a declarative tool does not know what you meant to leave alone unless you tell it with ignore_changes.",
  "code": r"""# imperative: a script that only converges the first time
# aws s3 mb s3://acme-reports        # fails the second time, or makes a second bucket

# declarative: the same file describes the state, and apply is idempotent
resource "aws_s3_bucket" "reports" {
  bucket = "acme-reports"
}

resource "aws_s3_bucket_versioning" "reports" {
  bucket = aws_s3_bucket.reports.id
  versioning_configuration {
    status = "Enabled"
  }
}

# first apply: creates both. second apply: no changes.
# a hand deletion of the bucket: the next plan offers to create it again.
# a hand change to versioning: the next plan offers to set it back.""",
  "lang": "hcl"},
 {"name": "Provisioners, and why to avoid them",
  "body": "A provisioner runs a script on a machine during create or destroy. It looks convenient and it breaks the model in four ways: the script is not part of the state, so Terraform cannot tell whether it ran or what it changed; a failure leaves the resource created and marked tainted, which means destroy and recreate; it runs only at create time, so nothing re-runs it when the machine changes; and it needs network access and credentials on the instance, which is a security decision made by accident. The alternatives are better in every case that matters. For bootstrapping, user_data or cloud-init, which the provider manages and the instance runs once. For anything longer, build an image with Packer and start from it, so the machine is identical every time and the build is a pipeline step. For configuration that must be maintained, a configuration management tool or a system that pulls its config. For one-off commands against an existing instance, a session manager rather than a provisioner. Keep provisioners for the last resort they are documented as, and if you use one, use `on_failure = fail` so a broken script fails the apply instead of leaving a half-configured machine that looks healthy.",
  "code": r"""# the pattern that looks fine and is not: a script in the resource
resource "aws_instance" "app" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"

  provisioner "remote-exec" {
    inline = ["apt-get update", "systemctl start app"]   # runs once, never again
  }
}

# the alternative: the instance boots from an image that already works
resource "aws_instance" "app" {
  ami           = data.aws_ami.app.id     # built by Packer in the pipeline
  instance_type = "t3.small"
  user_data     = file("cloud-init.yaml") # first boot only, and it is in the state
}

# and if a provisioner is genuinely the last resort, fail loudly
#   provisioner "local-exec" { command = "./register.sh"
#     on_failure = fail }""",
  "lang": "hcl"},
 {"name": "Multi-account and multi-region patterns",
  "body": "Separate accounts are the strongest isolation boundary a cloud offers, and Terraform's shape follows from that: one state per account and environment, and a provider that assumes a role in that account. The configuration stays one repository, with a directory per environment that sets the role and region, so a plan against production cannot touch staging because it cannot authenticate to it. Multi-region is the same idea with provider aliases: one provider block per region, aliased, and each resource says which one it uses. Two rules keep this readable. Modules take the provider from the caller rather than configuring their own, so the same module can be applied to two regions or two accounts. And cross-account references go through outputs and remote state, with the consuming stack reading only the outputs it needs, because reading a whole state couples the stacks at every attribute. The guardrails belong above the configuration: organisation-level policies that deny the things no account should do, budget alerts per account, and a naming convention that puts the account and region in every tag so a bill or an alert can be traced back to a plan.",
  "code": r"""# one provider per account and region, assumed from a role in that account
provider "aws" {
  alias  = "prod_ap_south"
  region = "ap-south-1"
  assume_role { role_arn = "arn:aws:iam::111122223333:role/terraform" }
}

provider "aws" {
  alias  = "prod_eu_west"
  region = "eu-west-1"
  assume_role { role_arn = "arn:aws:iam::111122223333:role/terraform" }
}

module "api" {
  source    = "../../modules/service"
  providers = { aws = aws.prod_ap_south }
  name      = "api"
}

module "api_eu" {
  source    = "../../modules/service"
  providers = { aws = aws.prod_eu_west }
  name      = "api-eu"
}

# and the rule: a module never declares its own provider, it receives one""",
  "lang": "hcl"},
 {"name": "Policy as code",
  "body": "A plan is a machine readable description of what is about to happen, which makes it the right place to enforce the rules a team has agreed on. Policy as code turns those rules into a check that runs on every plan: no public buckets, no unencrypted volumes, every resource tagged with an owner, no instance type above the agreed size, no deletion of a database without an approval label. The tools differ, Open Policy Agent with conftest, Checkov, tfsec, or a vendor's own policy engine, but the shape is the same: `terraform show -json tfplan` produces the document, the policy engine evaluates it, and a violation fails the pipeline before anything is applied. Three rules make this useful rather than decorative. Policies must be reviewed like code, with a reason and an owner. Every policy needs an escape hatch that is explicit and logged, or people will work around the whole pipeline. And start with a handful of rules that would have prevented real incidents, because a hundred generic rules produce a wall of warnings that everyone learns to scroll past.",
  "code": r"""# policy/deny_public_bucket.rego  (Open Policy Agent)
package terraform

import input.resource_changes

deny[msg] {
  rc := resource_changes[_]
  rc.type == "aws_s3_bucket_public_access_block"
  rc.change.after.block_public_acls == false
  msg := sprintf("%s allows public ACLs", [rc.address])
}

deny[msg] {
  rc := resource_changes[_]
  rc.type == "aws_instance"
  not rc.change.after.tags.Owner
  msg := sprintf("%s has no Owner tag", [rc.address])
}

# in the pipeline, against the saved plan
# terraform show -json tfplan > plan.json
# conftest test plan.json --policy policy/""",
  "lang": "hcl"},
 {"name": "Cost estimation before the apply",
  "body": "Terraform changes the bill as well as the infrastructure, and the plan is the only place where the change is visible before it is paid for. Cost estimation tools read the plan and price the resources in it, which turns an infrastructure pull request into a number a reviewer can see: this change adds about this much a month, or removes it. The number is an estimate, and the two reasons it is wrong are worth knowing: usage-based resources, where the price depends on traffic or storage that the plan does not know, and anything with a free tier or a committed-use discount. So use it for direction and for the outliers, not for accounting. What makes it work in practice is tags, because a bill can only be attributed to a team or a service if every resource carries the tag that says so, and a plan that adds a resource without tags is a cost that will be unattributed within a month. Pair the estimate with a budget alert per account, so the thing that actually catches a runaway is a threshold rather than a review.",
  "code": r"""# the plan becomes a cost diff in the pull request
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
infracost breakdown --path plan.json --format table

# what a reviewer sees
# + aws_instance.app         $15.33/mo  (t3.small, on demand, ap-south-1)
# + aws_db_instance.main    $182.50/mo  (db.r6g.large, 200 GB gp3)
# ~ aws_ebs_volume.data      +$8.00/mo  (100 -> 200 GB)
# Monthly cost change: +$205.83

# and the part the estimate cannot know: usage-based lines are marked
# "usage-based" and priced from the last month's actuals, not from the plan.

# the tags that make the bill attributable
# default_tags { tags = { Owner = "platform", Service = "api", Env = "prod" } }""",
  "lang": "bash"},
 {"name": "Provider authentication with OIDC",
  "body": "Long lived access keys in CI are the most common way a cloud account leaks: they sit in a secret store, they are copied to a laptop once, and they are valid until someone remembers to rotate them. The alternative is workload identity federation: the CI provider issues a signed token describing the job, the cloud provider trusts that issuer for a specific repository and branch, and the job exchanges the token for credentials that last an hour. In GitHub Actions the job asks for an id token, the AWS action assumes a role with a trust policy that checks the repository and the ref, and Terraform then runs with short lived credentials and no secret in the repository at all. The trust policy is the security boundary, so it has to be narrow: the audience, the repository, and the branch or environment that is allowed to assume the role. A trust policy that accepts any token from the issuer is the same as a public role. One role per environment, and the production role only assumable from the protected environment, is the shape that survives an audit.",
  "code": r"""# the workflow: no secret, just a token the job is allowed to mint
permissions:
  id-token: write          # required to request the OIDC token
  contents: read

jobs:
  plan:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::111122223333:role/tf-plan
          aws-region: ap-south-1
      - run: terraform init && terraform plan -out=tfplan

# the trust policy that makes it safe: this repo, this branch, this audience
# Condition:
#   StringEquals: { token.actions.githubusercontent.com:aud: sts.amazonaws.com }
#   StringLike:   { token.actions.githubusercontent.com:sub: repo:acme/infra:ref:refs/heads/main }""",
  "lang": "yaml"},
 {"name": "Lifecycle rules: prevent_destroy, ignore_changes, create_before_destroy",
  "body": "Three lifecycle arguments each prevent a specific kind of accident, and each has a cost. `prevent_destroy` makes an apply fail if the plan would destroy the resource, which is the right guard on a database, a bucket with data, or a DNS zone. It does not stop a replacement, so pair it with a habit of reading the replacement symbol, and remember that removing the guard is itself a change that needs review. `ignore_changes` tells Terraform not to act on an attribute that something else manages, such as an autoscaling group's desired count or an image tag updated by a deploy pipeline; the cost is that the configuration no longer describes that attribute, and a real drift in it is invisible. `create_before_destroy` reverses the default order so a replacement creates the new object first and destroys the old one after, which is what you need for a certificate or an instance behind a load balancer, and what you cannot use when the name must be unique. `replace_triggered_by` is the newer and sharper tool: it recreates a resource when a specific other resource changes, which is how you force an instance to be replaced when its launch template changes without touching the instance resource by hand.",
  "code": r"""resource "aws_db_instance" "main" {
  identifier        = "main"
  engine            = "postgres"
  instance_class    = "db.r6g.large"
  allocated_storage = 200
  lifecycle {
    prevent_destroy = true            # an apply fails rather than deleting the database
  }
}

resource "aws_autoscaling_group" "app" {
  desired_capacity = 4
  lifecycle {
    ignore_changes = [desired_capacity]   # the autoscaler owns this, not Terraform
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.app.id
  instance_type = "t3.small"
  lifecycle {
    create_before_destroy = true          # new instance healthy before the old one goes
  }
}

# recreate the instance when the launch template changes, without touching it by hand
resource "aws_instance" "worker" {
  launch_template { id = aws_launch_template.worker.id }
  lifecycle {
    replace_triggered_by = [aws_launch_template.worker.latest_version]
  }
}""",
  "lang": "hcl"}
])
