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
   'body': 'A user is a long-lived identity with credentials: a password, or an access key, or both. A group is a bag of users for attaching policies, and it grants nothing by itself. A role is an identity with no credentials of its own: something assumes it and receives temporary credentials, so access expires and is attributable. For anything that runs code, a role is the right answer, and a user with an access key is a liability with a rotation schedule. The distinction that catches people out is what a group can do for a role: nothing. Groups only hold users, so a policy attached to a group never reaches a role, and a team that runs entirely on roles gets no benefit from groups at all. The second distinction is attribution: a role session is assumed by a principal you can name in a log, which is why "who did this" has an answer at all.',
   'lang': 'bash',
   'code': """# A role for a service, with a trust policy that says who may assume it
aws iam create-role --role-name app-s3-read --assume-role-policy-document '{
  "Version": "2012-10-17",
  "Statement": [{"Effect": "Allow", "Principal": {"Service": "ec2.amazonaws.com"},
                 "Action": "sts:AssumeRole"}]}'

# A user is the thing to avoid for workloads: long-lived credentials by design
aws iam list-users --query 'Users[].[UserName,CreateDate]' --output table"""},
  {'name': 'Policies: allow, deny and the evaluation logic',
   'body': 'Every request is evaluated against identity policies, resource policies, permission boundaries, session policies and service control policies. The rules are: an explicit deny anywhere wins, an allow must come from somewhere, and a permission boundary or an SCP can cap what an allow is worth. That is why a policy that looks correct can still fail: the identity allows it and an SCP denies it, or the boundary does not include it. Reading a failure means finding every layer, not just the policy you wrote. The order is fixed and it is not the order of your document: an explicit deny is evaluated before any allow, and allows are not ranked, so a later statement does not override an earlier one. Two policies that each look permissive can therefore combine into a denial, and the only reliable answer to "why was this denied" is a simulation that names the layer that decided.',
   'lang': 'bash',
   'code': """# Why was this call denied? Simulate it rather than guessing
aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::123456789012:role/app \\
  --action-names s3:GetObject \\
  --resource-arns arn:aws:s3:::app-data/reports/2026.csv

# The answer names the decision and the policy that made it
# {"EvalDecision": "implicitDeny", "MatchedStatements": []}"""},
  {'name': 'Resource ARNs and least privilege in practice',
   'body': 'A statement names actions and resources, and the resource is where least privilege actually lives: s3:GetObject on a bucket ARN prefix rather than on all buckets, dynamodb:Query on one table ARN rather than every table. Some actions do not support resource-level permissions, and the policy has to use a wildcard, which is a documented fact rather than laziness. The practical method is to start from the calls the code makes, deny everything else, and widen one action at a time with the denial in the log as the evidence. An ARN is also where a typo is silent: a policy scoped to arn:aws:s3:::app-data/report/* grants nothing and reads as correct in review. Copy the ARN from the resource rather than from memory, and keep the bucket and the objects in separate statements, because ListBucket applies to the bucket while GetObject applies to the keys inside it.',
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
   'body': 'The mechanism differs by compute type and the principle is the same: the platform gives the workload a role and the workload gets temporary credentials. An EC2 instance uses an instance profile, an ECS task uses a task role, a Lambda function uses an execution role, and a Kubernetes pod uses a service account mapped to a role through OIDC. A CI pipeline running outside AWS uses OIDC federation rather than a stored key, which is the single biggest reduction in credential risk most teams can make. What to check in each case is the trust policy rather than the permission policy: an instance profile, a task role and a pod identity all fail the same way when the trust relationship names the wrong service principal or the wrong account. Code that works on a laptop and fails in the cluster is usually a trust or an environment question, because the process is asking for credentials and receiving a different identity than the one it had locally.',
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
   'body': 'Cross-account access needs two things: the trusting account role must have a trust policy naming the other account, and the calling identity must be allowed to assume it. That is a common failure: the trust policy is right and the caller lacks sts:AssumeRole, or the other way round. A trust policy is also an authorisation surface, so a wildcard principal in one is an open door; scope it to an account, a role, or a federated subject, and use ExternalId for third parties so a confused-deputy attack is not trivial. The trace for a failure is short and worth learning: the caller sts:AssumeRole, then the session own call, then the resource policy if there is one. CloudTrail records the assume in the trusting account and the resource call in the resource account, so a failure that appears in neither log never got past the SDK.',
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
   'body': 'A permission boundary is a managed policy attached to an identity that caps what its identity policies can allow: the effective permission is the intersection. It is how you let a team create roles with boundaries without letting them create an administrator. A service control policy does the same at the organisation level across accounts: it applies to every principal in a member account, including that account root user, and it does not apply to the management account at all. Both are guardrails that do not grant anything, and both surprise people who expect an allow to be an allow.',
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
   'body': 'An access key is a permanent credential until it is deleted or rotated, and it works from anywhere on the internet. Most real incidents in AWS start with one: committed to a repository, pasted into a chat, baked into an image, or left in a CI variable. The work is to find them, replace each with a role or federation, and then make creating one hard: an SCP that denies iam:CreateAccessKey for everyone but a break-glass role is a strong, simple control. The inventory is the first step and the last: keys with their age and last use, sorted by risk, with a written rule for what counts as unused. A key nobody has used in ninety days is a candidate for deactivation, which is reversible, and deletion comes later, once the last use is old enough to be evidence.',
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
   'body': 'CloudTrail records who called which API, from where, with what result, and it is the only way to answer "who deleted that" or "did this key get used". Access Analyzer finds resources shared outside the account, unused permissions, and policies that grant more than the recorded activity needs. The questions worth asking on a schedule are: which keys were used in the last 90 days, which roles have never been assumed, which buckets are public, and which policies contain a wildcard action on a wildcard resource. The audit is only worth running if each finding has an owner and a date attached to it, because a finding nobody owns becomes a dashboard nobody reads, which is worse than no dashboard: it looks like control.',
   'lang': 'bash',
   'code': """# Was this key ever used? An unused key is a liability with no upside.
aws iam get-access-key-last-used --access-key-id AKIAIOSFODNN7EXAMPLE

# Unused permissions, generated from real CloudTrail activity
aws accessanalyzer start-policy-generation --policy-generation-details '{
  "principalArn": "arn:aws:iam::123456789012:role/app"}'

# The crude but effective sweep for the worst policies
aws iam list-policies --scope Local --query 'Policies[].Arn' --output text | tr '\\t' '\\n' | while read p; do
  aws iam get-policy-version --policy-arn "$p" --version-id "$(aws iam get-policy --policy-arn "$p" --query 'Policy.DefaultVersionId' --output text)" \\
    --query 'PolicyVersion.Document' --output json | grep -q '"Action": "\\*"' && echo "$p"
done"""},
  {'name': 'The policy document: what each field does, and the two that surprise people',
   'body': 'A policy is a JSON document with a version and a list of statements. Each statement carries an optional Sid for readability, an Effect of Allow or Deny, one or more actions, one or more resources, and an optional condition. An action is service:Operation, and a wildcard inside the name is a real wildcard: s3:Get* matches every read action in S3, which is wider than it reads. The resource is an ARN, and that is where a permission is actually scoped. Two fields surprise people. NotAction and NotResource invert the match, so a statement with NotAction allows everything except the action named, which is almost never how a reviewer reads it. The version string is the policy language version rather than a schema you choose per statement, and 2012-10-17 is the current one. A document that fails to parse is almost always a trailing comma or a missing statement list, and the API rejects the whole document instead of ignoring the bad statement.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadReportsOverTls",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::app-data/reports/*",
      "Condition": {"Bool": {"aws:SecureTransport": "true"}}
    },
    {
      "Sid": "NeverOpenABucketToTheWorld",
      "Effect": "Deny",
      "Action": ["s3:PutBucketPolicy", "s3:PutBucketAcl"],
      "Resource": "*"
    }
  ]
}"""},
  {'name': 'Condition keys that do the real work',
   'body': 'Conditions are where a policy stops being a list of nouns and becomes a rule. The keys worth knowing are aws:SecureTransport for TLS, aws:RequestedRegion for where a call lands, aws:PrincipalOrgID for anything that must stay inside the organisation, aws:PrincipalTag and aws:ResourceTag for attribute based access, aws:SourceVpc and aws:SourceVpce for calls that must arrive through a private endpoint, and aws:CalledVia for calls a service makes on your behalf. Operators matter as much as keys: StringEquals, StringLike, ArnLike, Bool, NumericLessThan, DateGreaterThan, Null, and the IfExists variants, which are how a condition also matches a principal where the key is absent. A condition on an allow narrows it; a condition on a deny creates a guardrail that survives the next allow someone adds. Two keys are weaker than they look. aws:SourceIp is not a boundary once traffic arrives through a proxy or a VPC endpoint, and aws:userid is an opaque identifier rather than a name.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {"Sid": "OnlyInsideTheOrganisation", "Effect": "Deny", "Action": "*", "Resource": "*",
     "Condition": {"StringNotEquals": {"aws:PrincipalOrgID": "o-example123"}}},
    {"Sid": "OnlyInMumbai", "Effect": "Deny", "Action": "*", "Resource": "*",
     "Condition": {"StringNotEquals": {"aws:RequestedRegion": "ap-south-1"}}}
  ]
}"""},
  {'name': 'Identity policies and resource policies are two different doors',
   'body': 'An identity policy is attached to a principal: a user, a role, a group. A resource policy is attached to the resource and names the principals it trusts. In the same account either one can grant access, which is why a bucket policy naming a role works even when the role itself has no S3 permission. Across accounts both sides have to allow: the resource policy names the other account principal, and the caller identity policy allows the action. A resource policy is also the only way to grant anonymous access, because Principal can be a wildcard, and that is exactly how a bucket becomes public. Some services are resource policy first and barely work without one: S3, SQS, SNS, KMS, Lambda permissions and Secrets Manager all have a resource side that decides who may call them, so an identity policy alone is half an answer.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowTheAnalyticsRoleInAnotherAccount",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::222233334444:role/analytics"},
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::app-data"
    },
    {
      "Sid": "AllowTheAnalyticsRoleToReadObjects",
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::222233334444:role/analytics"},
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::app-data/reports/*"
    }
  ]
}"""},
  {'name': 'KMS key policies: why s3:GetObject is not enough',
   'body': 'An encrypted object needs two permissions, and the second one is the one that gets forgotten. s3:GetObject lets the caller read the object; kms:Decrypt on the key lets it unwrap the data key that decrypts the bytes. The key policy is the root of trust for a KMS key. The default key policy contains a statement that delegates to IAM policies in the account, and removing that statement is how a key becomes usable only by the principals the key policy names directly. Grants are the other mechanism, and services create them on your behalf. The failure is distinctive once you have seen it: S3 returns AccessDenied with a KMS error code, and CloudTrail shows a Decrypt event that failed. Server side encryption with S3 managed keys never produces this, because the key belongs to the service, which is why a team can go a year without meeting a key policy and then lose an afternoon to one.',
   'lang': 'json',
   'code': """{
  "Sid": "LetTheReportJobUseThisKey",
  "Effect": "Allow",
  "Principal": {"AWS": "arn:aws:iam::111122223333:role/report-job"},
  "Action": ["kms:Decrypt", "kms:GenerateDataKey"],
  "Resource": "*"
}"""},
  {'name': 'Temporary credentials: STS, session duration and chaining',
   'body': 'AssumeRole returns an access key, a secret key, a session token and an expiry. The token is what makes the credential temporary, and every request signed with it carries the token. The default duration is one hour, capped by the role maximum session duration, which can be raised to twelve hours. Chaining, which means using one role credentials to assume another role, is capped at one hour regardless of the setting. SDKs refresh credentials for you when they come from a provider chain: an instance profile, a task role, a web identity token, an SSO session. Hand rolled refresh is where expiry bugs come from, so let the SDK own it. A session policy can narrow a session below what the role allows, which is how a service hands a job a narrower credential than the role it assumed.',
   'lang': 'python',
   'code': """import boto3

ROLE_ARN = "arn:aws:iam::111122223333:role/report-job"


def s3_as_role(session_name, seconds=3600):
    sts = boto3.client("sts")
    creds = sts.assume_role(
        RoleArn=ROLE_ARN,
        RoleSessionName=session_name,
        DurationSeconds=seconds,
    )["Credentials"]
    print("expires at", creds["Expiration"].isoformat())
    return boto3.client(
        "s3",
        aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],
        aws_session_token=creds["SessionToken"],
    )


if __name__ == "__main__":
    client = s3_as_role("report-job-local")
    page = client.list_objects_v2(Bucket="app-data", Prefix="reports/")
    for obj in page.get("Contents", []):
        print(obj["Key"], obj["Size"])"""},
  {'name': 'The root user, and how to make it almost unusable',
   'body': 'The root user is the account itself, not an administrator inside it. It can do things no other principal can: close the account, change the account name or email, change the support plan, and restore access when an identity policy denies everything. It is not constrained by service control policies, so a guardrail that stops an administrator does not stop root. That combination is why the standard advice is blunt: no access keys on root, MFA on root, the password stored somewhere a human cannot paste it from a chat, and root used only for the handful of tasks that require it. Everything an engineer needs day to day belongs in a role. An access key on the root user is the worst credential in an AWS account, because nobody can scope it down and nobody but root can revoke it.',
   'lang': 'bash',
   'code': """# the two numbers that describe how exposed the root user is
aws iam get-account-summary \\
  --query 'SummaryMap.{rootKeys:AccountAccessKeysPresent,rootMfa:AccountMFAEnabled}'

# after hardening, the answer is {"rootKeys": 0, "rootMfa": 1}
# and the password plus the MFA device live somewhere a person cannot paste them from"""},
  {'name': 'MFA for people, and MFA for specific calls',
   'body': 'MFA on the console session and MFA on an API call are two different facts. A person who signs in with MFA has a session where aws:MultiFactorAuthPresent is true. A long lived access key, and a role session assumed without MFA, do not carry the key at all. To require MFA for sensitive calls, deny when the key is false using BoolIfExists, because that operator also matches a principal where the key is missing; the plain Bool operator quietly does nothing for a missing key, which is the classic silent failure. A caller that needs to pass such a policy gets an MFA session from GetSessionToken with the device serial number and a code, or assumes a role whose trust policy requires MFA. Both produce temporary credentials with the flag set, and both expire, which is the part that makes the policy worth having.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SensitiveActionsNeedMfa",
      "Effect": "Deny",
      "Action": ["iam:*", "organizations:*", "s3:DeleteBucket"],
      "Resource": "*",
      "Condition": {"BoolIfExists": {"aws:MultiFactorAuthPresent": "false"}}
    }
  ]
}"""},
  {'name': 'Federation instead of users: SAML, OIDC and Identity Center',
   'body': 'People should not have IAM users. They should sign in to an identity provider and exchange that sign in for a role session. Three shapes cover almost everything: SAML 2.0 for a corporate provider, OIDC for providers and for workloads such as a CI system, and IAM Identity Center for workforce access across many accounts through permission sets. The trust policy is where the control lives, and the subject condition is the part that matters: a repository and a branch for a pipeline, a group or an audience for a workforce provider. Without a tight subject condition, a token from another project can assume the same role, which turns a federation setup into a wildcard principal with extra steps. The other half is lifecycle: when someone leaves, access ends at the provider, which is a property an IAM user can never give you.',
   'lang': 'bash',
   'code': """# a CI job exchanges its OIDC token for a role session; nothing is stored
export ROLE=arn:aws:iam::111122223333:role/gh-deploy
export TOKEN_FILE=/tmp/oidc-token.jwt

aws sts assume-role-with-web-identity \\
  --role-arn "$ROLE" \\
  --role-session-name "build-${GITHUB_RUN_ID}" \\
  --web-identity-token "$(cat "$TOKEN_FILE")" \\
  --query 'Credentials.{key:AccessKeyId,expires:Expiration}' --output json"""},
  {'name': 'Tags and ABAC: one policy instead of a list of ARNs',
   'body': 'Attribute based access control replaces a list of resources with a rule about them. Tag the principals with a team, tag the resources with a team, and write one statement that compares the two. The policy then covers every resource the team creates, without an edit per bucket or table. Three things have to be true for it to work. Tag keys are consistent, because a typo in a tag is a silent denial. Tags are set at creation, which is what aws:RequestTag and aws:TagKeys conditions on the create calls enforce. And the tags that drive access are protected, so a team cannot retag a resource into someone else namespace. Session tags from an identity provider arrive as aws:PrincipalTag, which is how the same rule covers federated people. The failure mode is quiet: an untagged resource is denied, which is the correct default and a surprise the first time a new bucket is unreadable.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SameTeamOnly",
      "Effect": "Allow",
      "Action": ["dynamodb:GetItem", "dynamodb:Query", "dynamodb:PutItem"],
      "Resource": "arn:aws:dynamodb:ap-south-1:111122223333:table/*",
      "Condition": {
        "StringEquals": {"aws:ResourceTag/team": "${aws:PrincipalTag/team}"}
      }
    }
  ]
}"""},
  {'name': 'The confused deputy, and what ExternalId actually prevents',
   'body': 'When a vendor assumes a role in your account on your behalf, the role has to know which customer the call is for. Without that, the vendor process can be tricked into using your role for another customer request, which is the confused deputy problem. The identifier is sts:ExternalId, a value the vendor generates per customer that only you and they know. It is not a secret in the cryptographic sense; it is a value a third party who can start the assume call cannot guess. Put it in a condition on the trust policy, scope the principal to the vendor account or to a specific role in it, and give each customer their own role rather than one role with a wildcard principal. Review these by hand, because Access Analyzer flags a wildcard principal but not a trust policy that names the right account and forgets the identifier.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {"AWS": "arn:aws:iam::999988887777:role/vendor-agent"},
      "Action": "sts:AssumeRole",
      "Condition": {"StringEquals": {"sts:ExternalId": "tenant-42-c1f4e2b8"}}
    }
  ]
}"""},
  {'name': 'Guardrails: the denies that hold against future allows',
   'body': 'An allow grants one thing. A deny removes one thing from every allow that will ever exist, which makes it the right shape for a guardrail. Keep the set small and each one named: no leaving the organisation, no disabling of the audit and detection services, no public bucket policies, no unencrypted uploads, no plain HTTP, no new access keys. Put the organisation wide ones in a service control policy and the role specific ones in a permission boundary, so a role created next year inherits the limit without anyone remembering. Every deny needs a test that proves it denies and a test that proves the legitimate path still works, because a deny with a typo in the action name silently does nothing, and a deny with the wrong condition silently blocks a deployment at the worst possible moment. Treat a new deny as a change with a rollback plan, not as a comment inside a policy.',
   'lang': 'json',
   'code': """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "NoUnencryptedUploads",
      "Effect": "Deny",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::app-data/*",
      "Condition": {"StringNotEquals": {"s3:x-amz-server-side-encryption": "aws:kms"}}
    },
    {
      "Sid": "NoPlainHttp",
      "Effect": "Deny",
      "Action": "*",
      "Resource": "*",
      "Condition": {"Bool": {"aws:SecureTransport": "false"}}
    }
  ]
}"""},
  {'name': 'Policy as code, and testing a policy before it ships',
   'body': 'A policy written in the console exists in one account and nowhere else, which means it cannot be reviewed, diffed, or rebuilt after a disaster. Write policies in the repository next to the resource they belong to, generate them from the infrastructure tool policy document type where the tool has one, and review a change with someone who understands the workload. Three checks pay for themselves before merge: validate the document for errors, simulate the specific call the service makes and read the decision, and confirm that an action which should stay denied is still denied. Keep the simulation input in the test, because it doubles as documentation of what the service is allowed to do. What you are buying is not tidiness. It is the ability to answer what this role could do last Tuesday, and the ability to rebuild the account from the repository.',
   'lang': 'bash',
   'code': """# the policy lives in the repo next to the service that uses it
aws accessanalyzer validate-policy \\
  --policy-type IDENTITY_POLICY \\
  --policy-document file://policy/reports-read.json \\
  --query 'findings[].[findingType,issueCode,learnMoreLink]' --output table

# the call the service actually makes, and the decision it gets
aws iam simulate-principal-policy \\
  --policy-source-arn arn:aws:iam::111122223333:role/report-job \\
  --action-names s3:GetObject s3:PutObject \\
  --resource-arns arn:aws:s3:::app-data/reports/2026.csv \\
  --query 'EvaluationResults[].[EvalActionName,EvalDecision]' --output table"""},
  {'name': 'Policy size limits, and why the answer is another role',
   'body': 'Policy documents have documented size limits: a managed policy is capped at 6,144 characters, an identity can carry a limited number of managed policies, and a trust policy has its own smaller cap. When a team approaches the limit the first instinct is to collapse actions into wildcards, which is the exact moment the permission stops being reviewable. The structural answer is usually better: split one large role into roles with one job each, or move a block that several roles share into a managed policy attached to all of them. AWS managed policies are a convenient starting point and a poor contract, because AWS can widen them between your deploys, so copy the statements you need into a policy you own. A policy that has to be three documents long is telling you the workload is doing three jobs.',
   'lang': 'bash',
   'code': """# how close is each local policy to the documented size limit
aws iam list-policies --scope Local --query 'Policies[].[PolicyName,Arn]' --output text |
while read -r name arn; do
  version=$(aws iam get-policy --policy-arn "$arn" --query 'Policy.DefaultVersionId' --output text)
  size=$(aws iam get-policy-version --policy-arn "$arn" --version-id "$version" \\
    --query 'PolicyVersion.Document' --output json | wc -c)
  printf '%-40s %6s bytes\n' "$name" "$size"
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
     'code': """aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::123456789012:role/reporting \\
  --action-names s3:DeleteObject --resource-arns arn:aws:s3:::app-data/reports/x.csv"""}],
   'final': 'A policy built from observed calls, a resource prefix instead of a wildcard, and a recorded simulation. The next audit reads one statement instead of a wildcard.'},
  {'title': 'A denial that made no sense',
   'problem': 'A developer has an identity policy allowing s3:PutObject on a bucket and still gets AccessDenied. The policy is attached, the bucket exists, and nothing in the console explains it.',
   'steps': [
    {'text': 'Simulate the call and read the decision, not the policy.',
     'code': """aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::123456789012:role/dev \\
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
     'code': """aws iam get-access-key-last-used --access-key-id AKIAIOSFODNN7EXAMPLE   -- then delete"""}],
   'final': 'No stored secret, a credential that expires in an hour, and a trust policy that ties the role to one repo and branch. The biggest single credential risk in most accounts removed in one change.'},
  {'title': 'Finding the keys that should not exist',
   'problem': 'An account has been running for years. Nobody knows how many access keys exist, which are used, or which belong to people who left.',
   'steps': [
    {'text': 'List every active key with its age and last use.',
     'code': """-- for each user: AccessKeyId, CreateDate, and get-access-key-last-used"""},
    {'text': 'Separate the used from the unused: the unused ones are pure liability.',
     'code': """-- last used 200 days ago, or never"""},
    {'text': 'Deactivate rather than delete first, and watch for breakage for a week.',
     'code': """aws iam update-access-key --access-key-id AKIAIOSFODNN7EXAMPLE --status Inactive"""},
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
  {'title': 'Reading a NotAction statement as a narrow one',
   'wrong': '{"Effect": "Allow", "NotAction": "iam:*", "Resource": "*"}  // reads as "this excludes IAM"',
   'right': """{"Effect": "Allow", "Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::app-data/reports/*"}""",
   'why': 'NotAction allows everything except the named actions, so that statement grants the whole account minus IAM, which is close to administrator. You catch it by reading the statement as a negation out loud, and by preferring an explicit action list with a deny for the thing you actually want to exclude.'},
  {'title': 'Using Bool for an MFA condition',
   'wrong': """"Condition": {"Bool": {"aws:MultiFactorAuthPresent": "false"}}""",
   'right': """"Condition": {"BoolIfExists": {"aws:MultiFactorAuthPresent": "false"}}""",
   'why': 'When the key is absent, which is the case for a long lived access key, a Bool condition evaluates to false and the deny never fires, so the guardrail protects exactly the sessions that already had MFA. You catch it by testing the policy with an access key rather than with your own MFA session.'},
  {'title': 'Expecting an identity policy to open a bucket in another account',
   'wrong': """add s3:GetObject to the caller role and assume the read will work""",
   'right': """also add a bucket policy naming arn:aws:iam::222233334444:role/analytics""",
   'why': 'Across accounts both doors have to open, and the error looks identical to a missing identity permission. You catch it by checking the resource policy first when the caller is in a different account, because that is the half nobody wrote.'},
  {'title': 'Debugging a KMS denial as an S3 problem',
   'wrong': """AccessDenied on GetObject -> widen the S3 policy -> still denied""",
   'right': """grant kms:Decrypt on the key policy or a grant for the same principal""",
   'why': 'An encrypted object needs the object permission and the key permission, and S3 reports both as an access denial on the object. You catch it by looking for a failed Decrypt event in CloudTrail next to the failed GetObject, which names the service that actually said no.'},
  {'title': 'Caching assumed credentials until they expire',
   'wrong': """write the keys to a file at deploy time and read them for the life of the host""",
   'right': """use the SDK provider chain, or refresh before Expiration""",
   'why': 'A job that outlives its session fails with ExpiredToken partway through, which reads like a permissions bug and is a clock bug. You catch it by logging the expiry next to the work, and by never storing a session token anywhere that does not refresh it.'},
  {'title': 'Using the root user for day to day work',
   'wrong': """an access key on root, in a CI variable, because it always works""",
   'right': """a role assumed through OIDC, with root kept for the tasks only root can do""",
   'why': 'Root cannot be scoped down, is not stopped by an SCP, and cannot be revoked by an administrator. You catch it with the account summary check and with an organisation level deny on access keys, so the next one cannot be created.'},
  {'title': 'Treating console MFA as MFA on the API call',
   'wrong': """the engineer signs in with MFA, so the CLI must be covered""",
   'right': """GetSessionToken with a device code, or a role whose trust policy requires MFA""",
   'why': 'The flag lives on the session, not on the person, so a CLI session from a long lived key has no MFA at all. You catch it by printing the identity with get-caller-identity and simulating the sensitive action with the credentials the person actually uses.'},
  {'title': 'A loose subject condition in a federation trust policy',
   'wrong': """"StringLike": {"token.actions.githubusercontent.com:sub": "repo:org/*"}""",
   'right': """"StringEquals": {"token.actions.githubusercontent.com:sub": "repo:org/repo:ref:refs/heads/main"}""",
   'why': 'Any repository in the organisation, including one a contractor can push to, can assume the role. You catch it by reading the sub condition as the question "who exactly can get a token for this?" and by listing what matches the pattern.'},
  {'title': 'Tagging after the fact and expecting ABAC to work',
   'wrong': """write the tag based policy, then create resources and tag them later""",
   'right': """enforce tags at creation with aws:RequestTag and aws:TagKeys on the create actions""",
   'why': 'An untagged resource is denied by design, so the first untagged bucket looks like a broken policy. You catch it by denying the create call without the tag, which fails loudly at the moment the resource is made rather than quietly at the moment it is read.'},
  {'title': 'Trusting a vendor role without an ExternalId',
   'wrong': """"Principal": {"AWS": "arn:aws:iam::999988887777:role/vendor-agent"} with no condition""",
   'right': """the same principal plus "Condition": {"StringEquals": {"sts:ExternalId": "tenant-42-c1f4e2b8"}}""",
   'why': 'A vendor process that handles many customers can be confused into using your role for someone else request, and the log shows the vendor, not the mistake. You catch it by asking, for every third party trust, which value proves the call was meant for this tenant.'},
  {'title': 'Shipping a deny without testing the legitimate path',
   'wrong': """add a deny for the action a report mentioned, push, and find out in production""",
   'right': """prove it denies the bad call and that the deploy role still passes, before merge""",
   'why': 'A typo in an action name makes a deny do nothing, and an over-broad condition blocks the very pipeline that ships the fix. You catch it with two simulations in the same test: one call that must be denied, one that must be allowed.'},
  {'title': 'Calling an AWS managed policy least privilege',
   'wrong': """attach a broad AWS managed policy because it has the service name in it""",
   'right': """write the policy from the calls the code makes, and own it""",
   'why': 'Managed policies are written to cover every customer, they change on the vendor schedule, and a name is not a scope. You catch it by generating a policy from CloudTrail activity and comparing it with what is attached, then replacing rather than adding.'},
  {'title': 'Fitting a policy to the size limit with wildcards',
   'wrong': """"Action": "s3:*", "Resource": "*" to make the document fit""",
   'right': """split the workload into roles, or share one managed policy across them""",
   'why': 'The limit is a signal that the role is doing too many jobs, and the wildcard deletes the information a reviewer needs. You catch it by checking document size in review and treating a near-limit policy as a design question rather than a formatting problem.'},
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
  {'q': 'What does the version field in a policy mean, and what does NotAction do?',
   'a': 'The version is the policy language version, and 2012-10-17 is the current one; it is not a schema chosen per statement. NotAction inverts the match: the statement applies to every action except the named ones, so it grants almost everything and reads as if it granted almost nothing. That is why a review should read a negative statement out loud before approving it.'},
  {'q': 'Which condition keys do you reach for first?',
   'a': 'aws:SecureTransport for TLS, aws:PrincipalOrgID to keep a policy inside the organisation, aws:RequestedRegion for data residency, aws:PrincipalTag and aws:ResourceTag for attribute based rules, and aws:SourceVpce when a call must arrive through a private endpoint. I put them on denies where possible, because a deny holds against the next allow someone adds, and I use the IfExists operators when a key may be missing.'},
  {'q': 'When do you need a resource policy as well as an identity policy?',
   'a': 'Across accounts, always: both sides have to allow. For anonymous access, only a resource policy can grant it. For services that are resource policy first, such as S3, SQS, KMS and Secrets Manager, the resource side decides who may call at all. In the same account either one can grant access, which is why a bucket policy that names a role works even when the role has no S3 permission.'},
  {'q': 'A role has s3:GetObject on the object and still gets AccessDenied. Why?',
   'a': 'The object is encrypted with a customer managed KMS key and the role lacks kms:Decrypt on that key, so the read fails at the key rather than at the object. I would look for a failed Decrypt event in CloudTrail beside the failed GetObject, then grant the key permission in the key policy or a grant rather than widening S3.'},
  {'q': 'What does AssumeRole give you, and how long does it last?',
   'a': 'An access key, a secret key, a session token and an expiry. The default is one hour, capped by the role maximum session duration, which can be raised to twelve hours; a role assumed with another role credentials, which is chaining, is capped at one hour. The SDK provider chain refreshes it, so nothing I write should be storing a session token and hoping.'},
  {'q': 'What can root do that an administrator cannot?',
   'a': 'Close the account, change the account name, email or support plan, and restore access when a policy denies everything. Root is also outside service control policies, so an organisation guardrail does not stop it. That is why root has no access keys, has MFA, and is used only for the tasks that require it.'},
  {'q': 'How do you require MFA for an API call?',
   'a': 'Deny the sensitive actions when aws:MultiFactorAuthPresent is false, using BoolIfExists so a principal without the key is caught too. The caller then gets an MFA session from GetSessionToken with a device code, or assumes a role whose trust policy requires MFA. A plain Bool operator is the trap: it skips exactly the long lived credentials the guardrail exists for.'},
  {'q': 'Why federate instead of creating IAM users?',
   'a': 'Federation removes long lived credentials and puts the lifecycle at the identity provider: when someone loses access there, they lose it everywhere. It also gives one sign-in and an attributable session. The control that matters is the subject condition in the trust policy, because a loose pattern turns federation into a wildcard principal with extra steps.'},
  {'q': 'How does ABAC scale where a list of resource ARNs does not?',
   'a': 'One statement compares aws:PrincipalTag with aws:ResourceTag, so a new resource is covered the moment it is tagged and no policy edit is needed. It only works with discipline: consistent tag keys, tags enforced at creation with aws:RequestTag, and protection on the tags that drive access. The failure is quiet, because an untagged resource is simply denied.'},
  {'q': 'What is the confused deputy problem, and what does ExternalId fix?',
   'a': 'A third party that acts for many customers can be tricked into using your role for another customer request, because the role itself cannot tell the requests apart. ExternalId is a per-tenant value that only you and the vendor know, checked in a condition on the trust policy, so a request that was not meant for you fails. I would also scope the principal to the vendor role and give each customer their own role.'},
  {'q': 'Which denies would you put in an SCP on day one?',
   'a': 'No leaving the organisation, no disabling CloudTrail, GuardDuty or the security services, no public bucket policies or ACLs, no unencrypted uploads, no plain HTTP, and no new access keys outside a break-glass role. Each one gets a test that proves it denies and a test that proves the normal deploy still works, because a guardrail with a typo does nothing at all.'},
  {'q': 'How do you review a policy change?',
   'a': 'In the repository, next to the resource, with a diff a person can read. Then validate the document, simulate the calls the service actually makes, and prove that an action which should stay denied is still denied. If the change adds an allow, I want to know which call needed it, because the denial that prompted it is the evidence for the permission.'},
  {'q': 'What do you do when a policy hits the size limit?',
   'a': 'Treat it as a design signal. A role that needs three documents is usually a role doing three jobs, so split it, or move the shared block into a managed policy attached to several roles. The one thing I would not do is collapse actions into wildcards to make the document fit, because that removes the information the next reviewer needs.'},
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
    'code': """aws iam update-access-key --access-key-id AKIAIOSFODNN7EXAMPLE --status Inactive"""},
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
                   "practical", "practical", "practical", "practical", "system design",
                   "fundamentals", "practical", "practical", "debugging", "fundamentals",
                   "fundamentals", "practical", "system design", "system design", "system design",
                   "practical", "practical", "practical"]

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
