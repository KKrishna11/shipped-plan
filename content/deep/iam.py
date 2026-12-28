# -*- coding: utf-8 -*-
"""Deep page: AWS IAM."""
from diagrams import chain, steps

PAGE = {
 'title': 'AWS IAM',
 'standfirst': 'An identity system where every request is a policy evaluation, and the interesting part is which policy said yes.',
 'what': {
  'plain': 'IAM decides who can do what in an AWS account. An identity (a user, a role, or a federated session) carries policies; a resource can carry its own policy; and every API call is evaluated against all of them. A role is an identity that something assumes temporarily, which is why most workloads should use one rather than a key. Policies are JSON documents of allow and deny statements with actions, resources and conditions, and the evaluation rules are strict: an explicit deny wins over everything.',
  'picture': 'A service cannot read a bucket. The engineer adds S3 full access to the instance role, it works, and the ticket is closed. Six months later an audit finds twelve roles with full access to every bucket, and nobody can say which of them needs it, because the policy was written to end an incident rather than to describe a permission.',
  'aside': 'The habit that separates a working IAM setup from a mess: write the policy from the API calls the code actually makes, and let a denied call be a fact you check rather than a surprise you fix by widening the policy.',
 },
 'why': {
  'problem': 'Every call into AWS is authenticated and authorised, so the security of the whole account is a set of policy documents that most teams write once under pressure and never read again. A key in a repository or a wildcard action is not a small mistake: it is the difference between one compromised process and the whole account.',
  'before': 'Before IAM roles and federation, the answer was a user per service with an access key, stored in configuration, rotated by hand if at all. That model produces long-lived credentials everywhere, and the only control is hoping nobody commits them.',
  'aside': 'What you accept: IAM is verbose and its evaluation rules are unforgiving, and the console makes the permissive choice the easy one. The reward is that access becomes a reviewable artefact instead of a set of secrets.',
 },
 'concepts': [
  {'name': 'Users, groups, roles and the difference that matters',
   'body': 'A user is a long-lived identity with credentials: a password, or an access key, or both. A group is a bag of users for attaching policies, and it grants nothing by itself. A role is an identity with no credentials of its own: something assumes it and receives temporary credentials, so access expires and is attributable. For anything that runs code, a role is the right answer, and a user with an access key is a liability with a rotation schedule.',
   'lang': 'bash',
   'code': """# A role for a service, with a trust policy that says who may assume it
aws iam create-role --role-name app-s3-read --assume-role-policy-document '{
  "Version": "2012-10-17",
  "Statement": [{"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"},
                 "Action": "sts:AssumeRole"}]}'

# A user is the thing to avoid for workloads: long-lived credentials by design
aws iam list-users --query 'Users[].[UserName,CreateDate]' --output table"""},
  {'name': 'Policies: allow, deny and the evaluation logic',
   'body': 'Every request is evaluated against identity policies, resource policies, permission boundaries, session policies and service control policies. The rules are: an explicit deny anywhere wins, an allow must come from somewhere, and a permission boundary or an SCP can cap what an allow is worth. That is why a policy that looks correct can still fail: the identity allows it and an SCP denies it, or the boundary does not include it. Reading a failure means finding every layer, not just the policy you wrote.',
   'lang': 'bash',
   'code': """# Why was this call denied? Simulate it rather than guessing
aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::123456789012:role/app \\
  --action-names s3:GetObject \\
  --resource-arns arn:aws:s3:::app-data/reports/2026.csv

# The answer names the decision and the policy that made it
# {"EvalDecision": "implicitDeny", "MatchedStatements": []}"""},
  {'name': 'Resource ARNs and least privilege in practice',
   'body': 'A statement names actions and resources, and the resource is where least privilege actually lives: s3:GetObject on a bucket ARN prefix rather than on all buckets, dynamodb:Query on one table ARN rather than every table. Some actions do not support resource-level permissions, and the policy has to use a wildcard, which is a documented fact rather than laziness. The practical method is to start from the calls the code makes, deny everything else, and widen one action at a time with the denial in the log as the evidence.',
   'lang': 'bash',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow",
     "Action": ["s3:GetObject"],
     "Resource": "arn:aws:s3:::app-data/reports/*"},
    {"Effect": "Allow",
     "Action": ["dynamodb:Query"],
     "Resource": "arn:aws:dynamodb:ap-south-1:123456789012:table/orders"}
  ]
}"""},
  {'name': 'Roles for services: instance profiles, task roles and OIDC',
   'body': 'The mechanism differs by compute type and the principle is the same: the platform gives the workload a role and the workload gets temporary credentials. An EC2 instance uses an instance profile, an ECS task uses a task role, a Lambda function uses an execution role, and a Kubernetes pod uses a service account mapped to a role through OIDC. A CI pipeline running outside AWS uses OIDC federation rather than a stored key, which is the single biggest reduction in credential risk most teams can make.',
   'lang': 'bash',
   'code': """# A GitHub Actions workflow assuming a role with no stored secret
# (the trust policy allows the repo and branch, not a key)
aws iam create-role --role-name gh-deploy --assume-role-policy-document '{
  "Version": "2012-10-17",
  "Statement": [{"Effect": "Allow",
    "Principal": {"Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"},
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {"StringEquals": {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com"},
                  "StringLike": {"token.actions.githubusercontent.com:sub": "repo:org/repo:ref:refs/heads/main"}}}]}'"""},
  {'name': 'Cross-account access and trust policies',
   'body': 'Cross-account access needs two things: the trusting account role must have a trust policy naming the other account, and the calling identity must be allowed to assume it. That is a common failure: the trust policy is right and the caller lacks sts:AssumeRole, or the other way round. A trust policy is also an authorisation surface, so a wildcard principal in one is an open door; scope it to an account, a role, or a federated subject, and use ExternalId for third parties so a confused-deputy attack is not trivial.',
   'lang': 'bash',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"AWS": "arn:aws:iam::444455556666:role/partner-reader"},
    "Action": "sts:AssumeRole",
    "Condition": {"StringEquals": {"sts:ExternalId": "the-agreed-value"}}
  }]
}

# And in the calling account, the identity needs permission to assume it
# "Action": "sts:AssumeRole", "Resource": "arn:aws:iam::111122223333:role/shared-reader"
"""},
  {'name': 'Permission boundaries and service control policies',
   'body': 'A permission boundary is a managed policy attached to an identity that caps what its identity policies can allow: the effective permission is the intersection. It is how you let a team create roles with boundaries without letting them create an administrator. A service control policy does the same at the organisation level across accounts, and it applies to the root user too. Both are guardrails that do not grant anything, and both surprise people who expect an allow to be an allow.',
   'lang': 'bash',
   'code': """# A boundary that caps a team to the services their service uses
aws iam create-policy --policy-name team-boundary --policy-document '{
  "Version": "2012-10-17",
  "Statement": [{"Effect": "Allow",
    "Action": ["s3:*", "dynamodb:*", "logs:*", "sqs:*"], "Resource": "*"}]}'

# An SCP that denies leaving the organisation and disabling CloudTrail, everywhere
{
  "Version": "2012-10-17",
  "Statement": [{"Effect": "Deny",
    "Action": ["organizations:LeaveOrganization", "cloudtrail:StopLogging"], "Resource": "*"}]
}"""},
  {'name': 'Access keys, rotation and the end of long-lived credentials',
   'body': 'An access key is a permanent credential until it is deleted or rotated, and it works from anywhere on the internet. Most real incidents in AWS start with one: committed to a repository, pasted into a chat, baked into an image, or left in a CI variable. The work is to find them, replace each with a role or federation, and then make creating one hard: an SCP that denies iam:CreateAccessKey for everyone but a break-glass role is a strong, simple control.',
   'lang': 'bash',
   'code': """# Find keys and their age: anything over 90 days is a finding
aws iam list-users --query 'Users[].UserName' --output text | tr '\\t' '\\n' | while read u; do
  aws iam list-access-keys --user-name "$u" \\
    --query "AccessKeyMetadata[?Status=='Active'].[UserName,AccessKeyId,CreateDate]" --output text
done

# Deny creating new keys except for the one break-glass role
{"Effect": "Deny", "Action": "iam:CreateAccessKey", "Resource": "*",
 "Condition": {"ArnNotEquals": {"aws:PrincipalArn": "arn:aws:iam::123456789012:role/break-glass"}}}"""},
  {'name': 'Auditing: CloudTrail, Access Analyzer and the questions to ask',
   'body': 'CloudTrail records who called which API, from where, with what result, and it is the only way to answer "who deleted that" or "did this key get used". Access Analyzer finds resources shared outside the account, unused permissions, and policies that grant more than the recorded activity needs. The questions worth asking on a schedule are: which keys were used in the last 90 days, which roles have never been assumed, which buckets are public, and which policies contain a wildcard action on a wildcard resource.',
   'lang': 'bash',
   'code': """# Was this key ever used? An unused key is a liability with no upside.
aws iam get-access-key-last-used --access-key-id AKIA...

# Unused permissions, generated from real CloudTrail activity
aws accessanalyzer start-policy-generation --policy-generation-details '{
  "principalArn": "arn:aws:iam::123456789012:role/app"}'

# The crude but effective sweep for the worst policies
aws iam list-policies --scope Local --query 'Policies[].Arn' --output text | tr '\\t' '\\n' | while read p; do
  aws iam get-policy-version --policy-arn "$p" --version-id "$(aws iam get-policy --policy-arn "$p" --query 'Policy.DefaultVersionId' --output text)" \\
    --query 'PolicyVersion.Document' --output json | grep -q '"Action": "\\*"' && echo "$p"
done"""},
 ],
 'worked': [
  {'title': 'A service that could read every bucket',
   'problem': 'A reporting service could not read its data. The fix that shipped was S3 full access on its instance role. An audit six months later found the role could read, write and delete every bucket in the account.',
   'steps': [
    {'text': 'Find the calls the service actually makes, from CloudTrail.',
     'code': """-- filter CloudTrail by the role and look at the distinct events and resources"""},
    {'text': 'Write the policy from that list, on the narrowest resources.',
     'code': """{"Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::app-data/reports/*"}"""},
    {'text': 'Deploy it and let the denials show what was missed, instead of pre-widening.',
     'code': """-- AccessDenied in the logs for one action -> add that action only"""},
    {'text': 'Simulate the policy before and after to record what changed.',
     'code': """aws iam simulate-principal-policy --policy-source-arn arn:...:role/reporting \\
  --action-names s3:DeleteObject --resource-arns arn:aws:s3:::app-data/reports/x.csv"""}],
   'final': 'A policy built from observed calls, a resource prefix instead of a wildcard, and a recorded simulation. The next audit reads one statement instead of a wildcard.'},
  {'title': 'A denial that made no sense',
   'problem': 'A developer has an identity policy allowing s3:PutObject on a bucket and still gets AccessDenied. The policy is attached, the bucket exists, and nothing in the console explains it.',
   'steps': [
    {'text': 'Simulate the call and read the decision, not the policy.',
     'code': """aws iam simulate-principal-policy --policy-source-arn arn:...:role/dev \\
  --action-names s3:PutObject --resource-arns arn:aws:s3:::app-data/out/x.json"""},
    {'text': 'Look for a layer above the identity: a boundary, an SCP, or a bucket policy deny.',
     'code': """-- EvalDecision implicitDeny with MatchedStatements: [] -> the allow is capped"""},
    {'text': 'Check the boundary and the organisation policy for the action.',
     'code': """aws iam get-role --role-name dev --query 'Role.PermissionsBoundary'"""},
    {'text': 'Fix the layer that is actually denying, not the policy that already allows.',
     'code': """-- add the action to the boundary, or move the role out of the SCP scope"""}],
   'final': 'An allow is not an allow when a boundary or an SCP caps it, and simulate-principal-policy is the only fast way to see which layer decided.'},
  {'title': 'Replacing a CI key with OIDC',
   'problem': 'A CI pipeline deploys with an access key stored in the CI provider secrets. It has never been rotated, and it can do anything in the account.',
   'steps': [
    {'text': 'Create the OIDC provider and a role whose trust policy names the repo and branch.',
     'code': """--sub condition: repo:org/repo:ref:refs/heads/main"""},
    {'text': 'Give the role only the deploy permissions, not administrator.',
     'code': """{"Action": ["ecs:UpdateService", "ecr:PutImage"], "Resource": "*"}   -- scoped where possible"""},
    {'text': 'Change the pipeline to assume the role, then delete the stored key.',
     'code': """permissions: id-token: write; aws-actions/configure-aws-credentials@v4 with role-to-assume"""},
    {'text': 'Confirm the old key is gone and unused.',
     'code': """aws iam get-access-key-last-used --access-key-id AKIA...   -- then delete"""}],
   'final': 'No stored secret, a credential that expires in an hour, and a trust policy that ties the role to one repo and branch. The biggest single credential risk in most accounts removed in one change.'},
  {'title': 'Finding the keys that should not exist',
   'problem': 'An account has been running for years. Nobody knows how many access keys exist, which are used, or which belong to people who left.',
   'steps': [
    {'text': 'List every active key with its age and last use.',
     'code': """-- for each user: AccessKeyId, CreateDate, and get-access-key-last-used"""},
    {'text': 'Separate the used from the unused: the unused ones are pure liability.',
     'code': """-- last used 200 days ago, or never"""},
    {'text': 'Deactivate rather than delete first, and watch for breakage for a week.',
     'code': """aws iam update-access-key --access-key-id AKIA... --status Inactive"""},
    {'text': 'Delete, and add the SCP that stops new ones being created casually.',
     'code': """Deny iam:CreateAccessKey except for the break-glass role"""}],
   'final': 'A list with ages and last use, keys deactivated before deletion, and a control that stops the problem coming back. The audit answer is now a query, not an investigation.'},
 ],
 'mistakes': [
  {'title': 'Granting full access to unblock an incident',
   'wrong': """{"Action": "s3:*", "Resource": "*"}   -- "we will tighten it later\"""",
   'right': """{"Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::app-data/reports/*"}""",
   'why': 'The temporary grant outlives the incident and becomes invisible because nothing breaks. You catch it with a scheduled query for policies containing a wildcard action on a wildcard resource, reviewed monthly, rather than by hoping someone remembers.'},
  {'title': 'A wildcard principal in a trust policy',
   'wrong': """{"Principal": {"AWS": "*"}, "Action": "sts:AssumeRole"}""",
   'right': """a named account or role, plus sts:ExternalId for third parties""",
   'why': 'Anyone in any account can assume the role, which is an open door with a log line. You catch it with Access Analyzer, which flags resources shared outside the account, and by reading trust policies as part of review.'},
  {'title': 'Long-lived access keys for services',
   'wrong': """an access key in CI secrets, never rotated""",
   'right': """a role assumed through OIDC, or an instance or task role""",
   'why': 'A key is a permanent credential that works from anywhere, and it ends up in a repository, a log or a screenshot eventually. You catch it by listing active keys with their last-used date: a key that is used daily by a pipeline is a key that should be a role.'},
  {'title': 'Debugging a denial by widening the policy',
   'wrong': """AccessDenied -> add "*" -> it works -> move on""",
   'right': """simulate-principal-policy, find the layer, fix that layer""",
   'why': 'Widening fixes the symptom and destroys the information: the next denial is now indistinguishable from a missing permission you just granted. You catch it by making simulation the first step in the runbook, not the last.'},
  {'title': 'Forgetting the boundary when granting a team the ability to create roles',
   'wrong': """a team that can create roles with any policy attached""",
   'right': """iam:CreateRole with the permissions-boundary condition, so no role exceeds the boundary""",
   'why': 'Anyone who can create a role and attach a policy can grant themselves administrator, so the boundary is what makes delegated role creation safe. You catch it by attempting it: create a role as a team member and check whether you can attach an admin policy.'},
 ],
 'interview': [
  {'q': 'What is the difference between a user and a role?',
   'a': 'A user is a long-lived identity with credentials that do not expire: a password, an access key, or both. A role has no credentials of its own; an identity assumes it and receives temporary credentials, so access expires and every use is attributable to whoever assumed it. For anything that runs code, a role is the right answer and a user with a key is a liability with a rotation schedule.'},
  {'q': 'Walk through how a request is authorised.',
   'a': 'AWS collects every applicable policy: identity policies, resource policies, permission boundaries, session policies, and any SCP in the organisation. An explicit deny anywhere wins. Otherwise an allow must exist, and a boundary or an SCP can cap what that allow is worth. So a call can be denied by a policy you never looked at, which is why simulating the request is faster than reading policies.'},
  {'q': 'What is least privilege in practice, not in principle?',
   'a': 'Start from the calls the code makes, from CloudTrail or from the service documentation, and grant those actions on the narrowest resources that work: a bucket prefix, a specific table, a queue ARN. Deploy it, and let the denials show what you missed, adding one action at a time. Some actions do not support resource-level permissions, and that is documented, so a wildcard there is a fact rather than laziness.'},
  {'q': 'Why is a permission boundary useful?',
   'a': 'It caps what an identity policy can allow, so you can let a team create roles without letting them create an administrator. The effective permission is the intersection of the identity policy and the boundary, which means an allow is not enough on its own. It is the standard way to delegate IAM management safely in a multi-team account.'},
  {'q': 'How does cross-account access work?',
   'a': 'Two grants: the trusting account role has a trust policy naming the caller, and the calling identity has permission to call sts:AssumeRole on that role. Missing either produces AccessDenied that looks like the other. For third parties, add an ExternalId condition so a confused-deputy attack is not trivial, and scope the trust to an account or a role rather than a wildcard principal.'},
  {'q': 'How do you remove long-lived credentials from a CI pipeline?',
   'a': 'OIDC federation: create an identity provider for the CI system, a role whose trust policy names the repository and branch, and let the pipeline assume it with a short-lived token. No secret is stored, the credential expires in an hour, and the trust policy is the access control. Then delete the old key and confirm it is unused.'},
  {'q': 'What does CloudTrail give you that IAM does not?',
   'a': 'A record of what actually happened: who called which API, from which address, with which result. IAM describes what is allowed; CloudTrail is the evidence. It is the only way to answer who deleted a resource, whether a leaked key was used, or which permissions a role needs, which is why policy generation from activity starts there.'},
  {'q': 'A key was committed to a public repository. What do you do first?',
   'a': 'Deactivate the key, not delete it: deactivation is reversible if something depends on it, and it stops use immediately. Then look in CloudTrail for what it did while it was exposed, from which addresses, and whether it created new users, roles or keys. Then rotate anything the key could reach, and only then work out how it got there.'},
  {'q': 'How would you give a team their own account to work in?',
   'a': 'A separate account in the organisation, joined to the same identity provider so people sign in once, with an SCP that denies the actions nobody should take anywhere: leaving the organisation, disabling CloudTrail, creating access keys. Access to other accounts through cross-account roles rather than shared users. That is the structure that keeps blast radius and billing separable.'},
  {'q': 'What IAM mistakes do you look for in a review?',
   'a': 'Wildcard actions on wildcard resources, wildcard principals in trust policies, access keys on users that are used by services, policies attached directly to users instead of roles, unused roles and keys, and public buckets or shares. Then the control question: is there a boundary or an SCP that would stop the next one, or does the account depend on everyone remembering?'},
 ],
 'practice': [
  {'task': 'Write the IAM setup for a service that reads one bucket, writes one table and logs to CloudWatch, deployed from GitHub Actions.',
   'good': 'A task or instance role with three scoped statements: GetObject on the bucket prefix, PutItem and Query on the table ARN, and the log group actions on its ARN. A separate deploy role trusted through GitHub OIDC with the repo and branch in the sub condition, holding only the deploy actions. No access keys anywhere, and a boundary on both roles so a mistake cannot exceed the service surface.'},
  {'task': 'An engineer says a call is denied and the policy looks right. Walk through the diagnosis.',
   'good': 'Simulate the principal and the action on the resource, and read the decision: explicitDeny names the policy, implicitDeny with no matched statements means no allow reached it. Then check the boundary, the SCP, and any resource policy or KMS key policy that also has to allow it. Fix the layer that denied, and record the simulation output in the ticket.'},
  {'task': 'You inherit an account with years of keys and wildcard policies. What is the first week?',
   'good': 'Inventory: active keys with age and last use, roles never assumed, policies with wildcard actions, and resources shared externally. Then stop the bleeding: an SCP denying new access keys except for a break-glass role, and deactivation of keys unused for 90 days. Then replace the highest-risk keys with roles, one at a time, watching CloudTrail for the denial that proves the change.'},
 ],
 'next': [
  ['AWS VPC', '/#/skill/vpc'],
  ['Amazon EC2', '/#/skill/ec2'],
  ['AWS CloudWatch', '/#/skill/cloudwatch'],
  ['CI/CD', '/#/skill/ci-cd'],
 ],
}

COMPANY = [
 {'title': 'The wildcard that ended an incident',
  'context': 'A reporting service could not read its data at 11pm. The engineer on call added S3 full access to the instance role, the report ran, and the ticket closed with "fixed". Eight months later a security review found that role could read, write and delete every bucket in the account, including the backups, and nobody could say which parts it actually used.',
  'flow': [
   {'step': 'The incident fix was a wildcard action on a wildcard resource.',
    'code': """{"Action": "s3:*", "Resource": "*"}"""},
   {'step': 'Nothing ever narrowed it, because nothing broke.',
    'code': """-- no review, no ticket, no expiry"""},
   {'step': 'The audit started from CloudTrail and found the calls the service really made.',
    'code': """-- GetObject on one prefix, ListBucket on one bucket, nothing else"""},
   {'step': 'The replacement policy was scoped, and denials were watched for a week.',
    'code': """{"Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::app-data/reports/*"}"""}],
  'failures': [
   {'what': 'A temporary grant became permanent by default.',
    'why': 'Nothing in the process ever revisits a permission that works, so an incident fix is indistinguishable from a design decision a year later.',
    'fix': 'Give every widened permission an owner and an expiry, and review wildcard policies on a schedule rather than after the next audit.'},
   {'what': 'The permission was written without knowing the calls.',
    'why': 'Under pressure the fastest policy is the widest one, and the information about what the service needs was available the whole time in CloudTrail.',
    'fix': 'Read the last 90 days of activity for the role and write the policy from the distinct actions and resources it actually used.'},
   {'what': 'The role could delete the backups.',
    'why': 'A wildcard resource makes no distinction between the data the service needs and the data that exists to recover from a mistake.',
    'fix': 'Scope to a bucket and a prefix, and keep backup buckets out of every policy that does not explicitly need them.'}],
  'question': 'Which of your roles can delete something it has never read?'},
 {'title': 'The key that was in the repository for nine hours',
  'context': 'A developer committed a config file with an access key, pushed to a public repository, and deleted the commit twenty minutes later. A scanner found the key within minutes of the push. Nine hours after the commit, the account had four new IAM users, two new roles with administrator access, and a bill for compute in three regions.',
  'flow': [
   {'step': 'The key was a long-lived user credential with broad permissions.',
    'code': """-- an admin user with an access key in a config file"""},
   {'step': 'Deleting the commit did not revoke anything: the key was still active.',
    'code': """aws iam list-access-keys --user-name deploy"""},
   {'step': 'The response was deactivation first, then a CloudTrail review of what it did.',
    'code': """aws iam update-access-key --access-key-id AKIA... --status Inactive"""},
   {'step': 'The structural fix was OIDC in CI and an SCP that stops new keys being created.',
    'code': """Deny iam:CreateAccessKey except for the break-glass role"""}],
  'failures': [
   {'what': 'The key existed at all.',
    'why': 'A permanent credential in a file is one mistake away from public, and the mistake is a git push, which happens thousands of times a day.',
    'fix': 'Roles and federation for everything that runs code, so there is no key to commit.'},
   {'what': 'The first response was to rewrite history.',
    'why': 'Removing the commit removes the secret from the repository and not from the internet: forks, caches and scanners already have it, and the credential is still valid.',
    'fix': 'Deactivate the key first, then investigate with CloudTrail, then clean the repository.'},
   {'what': 'The key had more permission than the task needed.',
    'why': 'Broad permission turns a leaked credential from a nuisance into an account takeover, because the attacker inherits everything the key could do.',
    'fix': 'Scope every credential to the actions it needs, so a leak is a bounded incident rather than an emergency.'}],
  'question': 'If a key from your account were published right now, what could it do before you deactivate it?'},
]

PROJECTS = [
 {'title': 'A policy written from observed calls',
  'brief': 'Take a role with broad permissions, read its last 90 days of activity, write a scoped policy from the distinct actions and resources, deploy it, and handle the denials.',
  'time': 'An evening',
  'stack': 'AWS IAM, CloudTrail, Access Analyzer',
  'steps': [
   {'text': 'List the distinct actions and resources the role actually used.',
    'code': """-- CloudTrail events filtered by the role: eventName and resources[]"""},
   {'text': 'Write the policy with those actions on those resource ARNs.',
    'code': """{"Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::app-data/reports/*"}"""},
   {'text': 'Deploy and watch for AccessDenied for a week.',
    'code': """-- each denial is one missing action, added on evidence"""},
   {'text': 'Simulate the dangerous calls to prove they are denied now.',
    'code': """simulate-principal-policy --action-names s3:DeleteObject"""}],
  'done': ['A policy with no wildcard action.', 'A simulation showing the old dangerous calls denied.', 'A week of logs with no unexpected denials.', 'A note on the actions that had to stay wildcard, and why.'],
  'learn': 'Least privilege is a measurement, not a principle: the data about what a role needs already exists.'},
 {'title': 'A deploy pipeline with no stored secret',
  'brief': 'Replace a CI access key with GitHub OIDC, scoped to one repository and branch, holding only the deploy actions, and prove the old key is deleted and unused.',
  'time': 'An evening',
  'stack': 'AWS IAM, GitHub Actions, ECR and ECS or S3',
  'steps': [
   {'text': 'Create the OIDC provider and a role with a trust policy naming the repo and branch.',
    'code': """sub: repo:org/repo:ref:refs/heads/main"""},
   {'text': 'Give the role the deploy actions only.',
    'code': """ecr:PutImage, ecs:UpdateService, iam:PassRole on one role ARN"""},
   {'text': 'Change the workflow to assume it and delete the stored secret.',
    'code': """permissions: id-token: write"""},
   {'text': 'Confirm the old key is gone and was unused.',
    'code': """get-access-key-last-used, then delete-access-key"""}],
  'done': ['A deploy that needs no stored credential.', 'A trust policy that a different repo cannot satisfy.', 'The old key deleted, with its last use recorded.', 'A note on what the role can do if the workflow is compromised.'],
  'learn': 'Federation replaces a secret with a policy, and the policy is reviewable in a way a stored secret never is.'},
 {'title': 'An account key inventory you can run weekly',
  'brief': 'Write a script that lists every active access key with age and last use, flags anything over 90 days or unused, and outputs a report you can act on.',
  'time': 'An evening',
  'stack': 'AWS CLI or boto3, a scheduler',
  'steps': [
   {'text': 'Enumerate users and their active keys.',
    'code': """list-users, then list-access-keys per user"""},
   {'text': 'Join last-used data and compute age.',
    'code': """get-access-key-last-used -> LastUsedDate, or never"""},
   {'text': 'Flag the findings with a rule, not a judgement.',
    'code': """age > 90 days OR never used -> finding"""},
   {'text': 'Run it on a schedule and route the findings somewhere a person reads.',
    'code': """-- a weekly report, not a dashboard nobody opens"""}],
  'done': ['A list with age and last use for every key.', 'A rule that decides what is a finding.', 'A report that arrives weekly.', 'A deactivation step for the findings that stay untouched for two weeks.'],
  'learn': 'An unused key is a liability with no upside, and the inventory is what turns that into a decision.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "system design",
                   "practical", "practical", "practical", "practical", "system design"]

DIAGRAMS = {"concept": {
  'Users, groups, roles and the difference that matters': {
   'svg': chain([
    {'t': 'Something needs access', 's': 'a service, a person, a pipeline', 'f': 'fails here: a user with a key created because it is the shortest path'},
    {'t': 'A role is created', 's': 'with a trust policy', 'f': 'fails here: a wildcard principal, so anyone can assume it'},
    {'t': 'The identity assumes it', 's': 'and gets temporary credentials', 'f': 'fails here: no permission to sts:AssumeRole, so it fails like a missing policy'},
    {'t': 'Policies cap it', 's': 'identity, boundary, SCP', 'f': 'fails here: a boundary that does not include the action'},
    {'t': 'Credentials expire', 's': 'and the access is attributable', 'f': 'fails here: a key that never expires, so nothing is attributable'},
   ]),
   'caption': 'How access is granted without a permanent secret, and the five places it goes wrong.',
   'steps': steps(
    ('Something needs access', 'identifies a workload or a person', 'a candidate identity', 'a user with an access key is the shortest path and the longest liability: a role is the default answer'),
    ('A role is created', 'declares who may assume it in a trust policy', 'an assumable identity', 'a wildcard principal opens the role to every account: scope it to an account, a role or a federated subject'),
    ('The identity assumes it', 'exchanges its identity for temporary credentials', 'a session with an expiry', 'without sts:AssumeRole the caller is denied and it looks like a policy problem: check both sides of the trust'),
    ('Policies cap it', 'limit what the session can do', 'an effective permission', 'a boundary or an SCP that does not include the action caps the allow: simulate to find the layer'),
    ('Credentials expire', 'so a leak has a clock on it', 'attributable access', 'a permanent key never expires, so a leak is permanent: replace it with federation')),
  },
  'Policies: allow, deny and the evaluation logic': {
   'svg': chain([
    {'t': 'A request arrives', 's': 'an action on a resource', 'f': 'fails here: the action name is wrong, so nothing matches'},
    {'t': 'Denies are checked', 's': 'explicit deny wins', 'f': 'fails here: a deny in an SCP nobody remembers'},
    {'t': 'Allows are collected', 's': 'identity, resource, session', 'f': 'fails here: an allow on the wrong resource ARN'},
    {'t': 'Boundaries cap it', 's': 'the intersection decides', 'f': 'fails here: an allow that the boundary excludes'},
    {'t': 'The call runs or fails', 's': 'and the log records why', 'f': 'fails here: widened by wildcard, so the reason is lost'},
   ]),
   'caption': 'One request through the policy engine, and the five reasons a correct-looking policy fails.',
   'steps': steps(
    ('A request arrives', 'names an action and a resource', 'an authorisation question', 'a wrong action name matches nothing: the console and the docs disagree more often than people expect'),
    ('Denies are checked', 'and an explicit deny ends the evaluation', 'a decision', 'a deny in an SCP or a bucket policy is invisible from the identity policy: check every layer'),
    ('Allows are collected', 'from identity, resource and session policies', 'a possible allow', 'an allow on the wrong ARN looks right in review: the resource is where least privilege lives'),
    ('Boundaries cap it', 'intersect with the allow', 'the effective permission', 'a boundary that excludes the action caps a valid allow: simulate-principal-policy names the layer'),
    ('The call runs or fails', 'and CloudTrail records it', 'evidence', 'widening to a wildcard destroys the reason: the next denial is indistinguishable from a missing permission')),
  },
}}

VIDEOS = {
 'Users, groups, roles and the difference that matters': {'id': 'PjKvwxTTSUk', 'title': 'Overview of Users, Groups, Roles and Policies | AWS IAM', 'channel': 'Digital Cloud Training', 'length': '7:40', 'views': '77,410 views', 'why': 'The cleanest short walk through the four nouns, including why a role is the answer for anything that runs code.'},
 'Policies: allow, deny and the evaluation logic': {'id': 'qsF6Kauh2J4', 'title': 'IAM Policy Evaluation Series: AWS IAM policy language explained | Amazon Web Services', 'channel': 'Amazon Web Services', 'length': '38:35', 'views': '8,900 views', 'why': 'Long, and worth it: the official explanation of the policy language and how a request is evaluated, from the people who wrote the engine.'},
 'Resource ARNs and least privilege in practice': {'id': 'hAk-7ImN6iM', 'title': 'UPDATED - AWS Identity and Access Management (IAM) Basics | AWS Tutorials For Beginners', 'channel': 'Tiny Technical Tutorials', 'length': '19:09', 'views': '96,840 views', 'why': 'Adjacent rather than exactly on ARNs: a hands-on basics walkthrough that shows policies written against real resources, which is where ARN scoping becomes concrete.'},
 'Roles for services: instance profiles, task roles and OIDC': {'id': 'TlCuOjviOhk', 'title': 'IAM Roles on EC2 Instances Tutorial', 'channel': 'Stephane Maarek', 'length': '4:34', 'views': '57,369 views', 'why': 'Covers the instance profile case in four minutes. It does not cover OIDC federation, so pair it with the CI/CD page for that half.'},
 'Cross-account access and trust policies': {'id': 'yvSwNz5G5xk', 'title': 'Cross-account access with roles - AWS SCS-C03', 'channel': 'Cybr', 'length': '7:18', 'views': '3,268 views', 'why': 'Shows both grants that have to line up, the trust policy and the caller permission, which is the usual reason cross-account access fails.'},
 'Permission boundaries and service control policies': {'id': 'JCNqMWv2ooo', 'title': 'IAM permissions boundaries - AWS SCS-C03', 'channel': 'Cybr', 'length': '6:58', 'views': '2,251 views', 'why': 'Explains the intersection idea with a worked example. SCPs are covered next to it in the same series rather than in this video.'},
 'Access keys, rotation and the end of long-lived credentials': {'id': 'P6YzgELSJAA', 'title': 'IAM Key Rotation Automation', 'channel': 'Borrowed Cloud', 'length': '12:55', 'views': '11,831 views', 'why': 'Takes rotation seriously enough to automate it, which is the honest answer: rotation by hand does not happen.'},
 'Auditing: CloudTrail, Access Analyzer and the questions to ask': {'id': 'SJQSWeogUWs', 'title': 'How to use IAM Access Analyzer policy generation | Amazon Web Services', 'channel': 'Amazon Web Services', 'length': '5:33', 'views': '12,912 views', 'why': 'Policy generation from observed activity, which is the single most useful auditing move: it turns CloudTrail history into a scoped policy.'},
}
