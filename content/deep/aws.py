# -*- coding: utf-8 -*-
"""Deep page: AWS."""

from diagrams import chain, steps

PAGE = {
 "title": "AWS",
 "standfirst": "AWS is a few hundred services behind one API, and almost everything that goes wrong on it is one of four things: a network path that does not exist, a permission that was never granted, a resource that lives in one place when you needed two, or a bill nobody looked at. Learn those four and the console becomes readable.",
 "what": {
  "plain": "AWS is a set of regional data centres you drive entirely through API calls. An account is the billing and security boundary, a region is a geographic cluster of data centres, and an availability zone is one or more isolated data centres inside a region. Every resource you create, from a virtual machine to a bucket to a queue, is an object with an ARN and a policy attached to it. There is no server to log into unless you create one. You describe what you want with an API call, a console click or a Terraform plan, and the service makes it exist.",
  "picture": "A three tier application runs behind a load balancer with two instances in two availability zones and a managed database. A team member tightens a security group and the application starts returning 500s at about a third of requests: the health check passes because it comes from the load balancer, but the application cannot reach the database, because the rule that allowed outbound traffic on 5432 was removed. Nothing in the application changed. One rule in one security group took a third of the capacity out, and the dashboard showed healthy.",
  "aside": "The mental model that pays off is that AWS is an API with defaults, and the defaults are built for convenience rather than safety. A bucket is private until you say otherwise, a security group denies everything until you add a rule, and a database is single-AZ until you pay for two. Knowing the default is most of knowing the service.",
 },
 "why": {
  "problem": "You need servers without buying servers, a database you do not have to patch at midnight, storage that does not run out, and the ability to survive one data centre failing. Doing that yourself means a colo, a purchase order, a network engineer and a year. AWS turns each of those into an API call with a per hour price, which is why almost every company you interview with runs something on it.",
  "before": "Before cloud, capacity was bought in advance and sized for the worst day of the year, so most of it sat idle. A new environment took weeks of procurement. The change AWS made was not virtualisation, which existed: it was that capacity became an API call with a price per minute, so a team could create an environment on a Tuesday and delete it on Wednesday.",
  "aside": "The trade is that you inherit an enormous permission surface and a bill that grows in small increments. Nothing is expensive on its own, and the total arrives at the end of the month. That is why cost and IAM are engineering topics on AWS rather than finance and security topics.",
 },
 "concepts": [
  {"name": "An account, a region, and an API call underneath everything",
   "body": "An AWS account is the boundary for billing and for most permissions. Inside it, a region is a geographic area with its own API endpoint, and an availability zone is an isolated group of data centres inside that region, connected to its siblings by low latency fibre but able to fail independently. Resources are regional: an S3 bucket name is global but the bucket lives in one region, an RDS instance lives in one region, an AMI is per region. Everything you do is an API call signed with credentials, whether it comes from the console, the CLI, a Terraform plan or your application. That matters because the console is not magic: every click is a call you could have made yourself, and every error you see in the console is an error the API returned. The CLI is the honest interface, and `--dry-run` plus `describe` commands are how you check what exists before you change it.",
   "code": r"""aws sts get-caller-identity
# {"UserId": "AROA...:deploy", "Account": "111122223333", "Arn": "arn:aws:sts::111122223333:assumed-role/deploy/ci"}

aws configure list
# NAME  VALUE           TYPE    LOCATION
# region ap-south-1     env     AWS_DEFAULT_REGION

# every region, and which ones are opted in
aws ec2 describe-regions --query 'Regions[].RegionName' --output text

# what is actually running in this region, before you touch anything
aws ec2 describe-instances --filters Name=instance-state-name,Values=running \
  --query 'Reservations[].Instances[].[InstanceId,InstanceType,Placement.AvailabilityZone]' --output table

# the availability zones, and the fact that their names differ per account
aws ec2 describe-availability-zones --query 'AvailabilityZones[].[ZoneName,State]' --output text
# ap-south-1a  available
# ap-south-1b  available
# ap-south-1c  available

# a call that changes nothing, to prove the permission before the real one
aws ec2 run-instances --image-id ami-0abcd1234 --instance-type t3.micro --dry-run
# An error occurred (DryRunOperation): Request would have succeeded, but DryRun flag is set""",
   "lang": "bash"},
  {"name": "VPC: subnets, route tables, and security groups",
   "body": "A VPC is a private network with a CIDR block, divided into subnets, each in one availability zone. A subnet is public or private by virtue of its route table, not by a checkbox: a public subnet has a route to an internet gateway, a private subnet does not. Outbound-only internet access from a private subnet needs a NAT gateway, which lives in a public subnet and costs money per hour plus per gigabyte. Traffic reaching an instance is filtered twice: a network ACL at the subnet boundary, which is stateless and evaluated in order, and a security group on the instance, which is stateful and only has allow rules. Stateful means a reply to an allowed inbound connection is allowed automatically, which is why you never open the ephemeral port range by hand. A security group cannot be referenced by IP if you can reference it by group id instead, and that is how you say 'only the load balancer may talk to the application' without writing an IP anywhere.",
   "code": r"""aws ec2 describe-vpcs --query 'Vpcs[].[VpcId,CidrBlock,IsDefault]' --output table
aws ec2 describe-subnets --filters Name=vpc-id,Values=vpc-0abc \
  --query 'Subnets[].[SubnetId,CidrBlock,AvailabilityZone,MapPublicIpOnLaunch]' --output table
# subnet-0a1  10.0.1.0/24   ap-south-1a  True     <- public: route to igw
# subnet-0b2  10.0.2.0/24   ap-south-1b  False    <- private: route to nat

aws ec2 describe-route-tables --filters Name=vpc-id,Values=vpc-0abc \
  --query 'RouteTables[].[RouteTableId,VpcId,Routes[].DestinationCidrBlock]' --output table

# the rule that decides whether anything works
aws ec2 describe-security-groups --group-ids sg-0abc \
  --query 'SecurityGroups[].IpPermissions[].[IpProtocol,FromPort,ToPort,IpRanges[].CidrIp]' --output json
# [{"IpProtocol":"tcp","FromPort":443,"ToPort":443,"IpRanges":[{"CidrIp":"10.0.0.0/16"}]}]

# reference the load balancer's group, not an IP range
aws ec2 authorize-security-group-ingress --group-id sg-app \
  --source-group sg-alb --protocol tcp --port 8080

# and the check that explains most "cannot reach it" tickets
aws ec2 describe-network-interfaces --filters Name=group-id,Values=sg-app \
  --query 'NetworkInterfaces[].[PrivateIpAddress,SubnetId]' --output text""",
   "lang": "bash"},
  {"name": "EC2, Auto Scaling, and the load balancer in front",
   "body": "An EC2 instance is a virtual machine you pay for by the second while it runs, plus the EBS volumes attached to it, which you pay for whether it runs or not. An AMI is the disk image it boots from, and a launch template is the recipe: image, instance type, security groups, user data, IAM role. An Auto Scaling group keeps a number of instances from that template across subnets, replaces ones that fail a health check, and can scale on CPU, requests per target or a schedule. In front of it, an Application Load Balancer routes by host and path to target groups and checks health on a path you choose. The important detail is that the load balancer's health check is what the ASG reacts to when you attach the target group: an instance that is running but failing its check is replaced, which is what you want, and an instance whose application is broken but whose check returns 200 is kept, which is what bites. Instance store is lost on stop; EBS survives the instance but lives in one availability zone.",
   "code": r"""aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names app-asg \
  --query 'AutoScalingGroups[].[MinSize,MaxSize,DesiredCapacity,AZ][0]'
# [2, 6, 3, ["ap-south-1a","ap-south-1b"]]

aws elbv2 describe-target-health --target-group-arn arn:aws:elasticloadbalancing:...
# {"Target":{"Id":"i-0abc"},"HealthCheckPort":"8080","TargetHealth":{"State":"healthy"}}

# why an instance was replaced, from the scaling activity log
aws autoscaling describe-scaling-activities --auto-scaling-group-name app-asg \
  --query 'Activities[].[StartTime,StatusCode,Cause]' --output table | head -5
# 2026-12-20T03:14Z  Successful  "At 2026-12-20T03:13:58Z an instance was taken out of service
#                              in response to an ELB health check failure."

# the metric that decides scale out, and the alarm that watches it
aws cloudwatch describe-alarms --alarm-name-prefix app-asg \
  --query 'MetricAlarms[].[AlarmName,MetricName,Threshold,ComparisonOperator]' --output table
# app-asg-cpu-high  CPUUtilization  65.0  GreaterThanThreshold

# and the number that surprises people: EBS keeps billing while the instance is stopped
aws ec2 describe-volumes --filters Name=attachment.instance-id,Values=i-0abc \
  --query 'Volumes[].[VolumeId,Size,State]' --output table""",
   "lang": "bash"},
  {"name": "S3: objects, prefixes, and the bucket that leaked",
   "body": "S3 is a key value store where the key is a string that looks like a path. There are no real directories: a prefix is just the part of the key before a slash, and the console draws folders to be kind. A bucket name is globally unique across every AWS account, which is why the names in tutorials are already taken, and the bucket lives in the region you choose. Durability is eleven nines because every object is copied across at least three availability zones inside the region, so S3 is not a backup by itself: a delete is replicated too, which is what versioning and Object Lock are for. Access is decided by the intersection of an identity policy on the caller, a bucket policy on the bucket, and the bucket's Block Public Access settings, with any explicit deny winning. A bucket that 'leaked' is almost never a clever attack: it is Block Public Access turned off plus a bucket policy with a wildcard principal, and the fix is to leave Block Public Access on and grant access through roles.",
   "code": r"""aws s3api get-public-access-block --bucket my-bucket
# {"PublicAccessBlockConfiguration":{"BlockPublicAcls":true,"IgnorePublicAcls":true,
#  "BlockPublicPolicy":true,"RestrictPublicBuckets":true}}

# the four settings that stop the classic leak, on every bucket you own
aws s3control put-public-access-block --account-id 111122223333 \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

# what is actually in the policy, not what the console summary says
aws s3api get-bucket-policy --bucket my-bucket --query Policy --output text | jq '.Statement[] | {Effect,Principal,Action}'
# {"Effect":"Allow","Principal":"*","Action":"s3:GetObject"}   <- this is the leak

# a policy that grants a role instead of the world
# "Principal": {"AWS": "arn:aws:iam::111122223333:role/app-task"}

# versioning, because a delete replicates and a backup in the same bucket does not help
aws s3api put-bucket-versioning --bucket my-bucket --versioning-configuration Status=Enabled
aws s3api list-object-versions --bucket my-bucket --prefix reports/ --max-items 3 \
  --query 'Versions[].[Key,VersionId,IsLatest]' --output table

# and the size question people ask with the console: how big is this prefix
aws s3 ls s3://my-bucket/reports/ --recursive --summarize | tail -2""",
   "lang": "bash"},
  {"name": "IAM roles and policies: who can do what to which resource",
   "body": "A policy is a JSON document with statements, each one an effect, a list of actions, a list of resources as ARNs, and optional conditions. Policies attach to identities, which are users, groups and roles, or to resources, which are buckets, queues and KMS keys. When a request arrives, AWS evaluates the identity policy, the resource policy and any permission boundary or service control policy, and the result is an allow only if something allowed it and nothing denied it, with an explicit deny always winning. A role is an identity you assume rather than a credential you hold: an EC2 instance, a Lambda function or a CI job assumes a role and gets short lived credentials that rotate automatically, which is why long lived access keys in code are the mistake worth avoiding first. Roles also have a trust policy, which is who may assume them, and a confused deputy is what happens when that trust policy says any account can assume it and someone makes your service do their work for them.",
   "code": r"""# what can this role actually do, without trying it in production
aws iam simulate-principal-policy \
  --policy-source-arn arn:aws:iam::111122223333:role/app-task \
  --action-names s3:GetObject s3:PutObject kms:Decrypt \
  --resource-arns arn:aws:s3:::my-bucket/reports/2026.pdf
# s3:GetObject   allowed
# s3:PutObject   implicitDeny
# kms:Decrypt    implicitDeny      <- the call will fail even with the bucket policy

# the trust policy, which is who may assume the role
aws iam get-role --role-name app-task --query 'Role.AssumeRolePolicyDocument.Statement[]' \
  --output json
# {"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}

# a policy that names the resource and the condition, not a wildcard
{
  "Effect": "Allow",
  "Action": ["s3:GetObject"],
  "Resource": "arn:aws:s3:::my-bucket/reports/*",
  "Condition": {"StringEquals": {"aws:PrincipalTag/team": "data"}}
}

# the credential that should not exist in code, and what to look for instead
aws iam list-access-keys --query 'AccessKeyMetadata[].[UserName,AccessKeyId,Status]' --output table
# no users with active keys is the goal: use roles everywhere""",
   "lang": "bash"},
  {"name": "RDS: what a managed database does and does not manage",
   "body": "RDS runs a database engine for you: it patches the host, takes automated backups, and can keep a synchronous standby in a second availability zone. Multi-AZ is availability, not performance: the standby is not readable, and a failover moves the DNS name in about a minute, which is why your application needs to reconnect rather than cache a connection forever. A read replica is a different thing: asynchronous, readable, and possibly seconds behind, which is fine for a report and wrong for a read-your-own-write check. What RDS does not manage is everything above the engine: schema migrations, query plans, index choice, connection pool sizing, and the fact that a parameter group change needs a reboot. Storage autoscaling exists but a full disk still stops writes. Backups are automatic but the retention window defaults to seven days, and a restore creates a new instance with a new endpoint, so the runbook has to include pointing the application at it.",
   "code": r"""aws rds describe-db-instances --db-instance-identifier app-db \
  --query 'DBInstances[].[DBInstanceClass,MultiAZ,AvailabilityZone,AllocatedStorage,MaxAllocatedStorage]'
# [["db.t3.medium",true,"ap-south-1a",100,1000]]

aws rds describe-db-instances --db-instance-identifier app-db \
  --query 'DBInstances[].Endpoint.[Address,Port]'
# [["app-db.abc123.ap-south-1.rds.amazonaws.com",5432]]

# the backups, and the window you did not choose
aws rds describe-db-instances --db-instance-identifier app-db \
  --query 'DBInstances[].[BackupRetentionPeriod,PreferredBackupWindow,LatestRestorableTime]'
# [[7,"18:00-18:30+00:00","2026-12-28T09:12:00Z"]]

# a failover is a reboot, and the endpoint changes underneath you
aws rds reboot-db-instance --db-instance-identifier app-db --force-failover
# failover takes about 60 to 120 seconds: the app must reconnect, not retry forever

# read replicas are asynchronous, and the lag is a number you can watch
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ReplicaLag \
  --dimensions Name=DBInstanceIdentifier,Value=app-db-replica \
  --start-time 2026-12-28T00:00:00Z --end-time 2026-12-28T09:00:00Z --period 300 \
  --statistics Maximum

# a restore is a new instance, with a new endpoint
aws rds restore-db-instance-to-point-in-time --source-db-instance-identifier app-db \
  --target-db-instance-identifier app-db-restored --restore-time 2026-12-28T08:00:00Z""",
   "lang": "bash"},
  {"name": "Lambda: the cold start and the design it forces",
   "body": "A Lambda function runs only when it is invoked. The first invocation after a period of inactivity needs a new execution environment: the platform finds capacity, starts a micro virtual machine, unpacks your code and runs the init code before your handler. That is the cold start, and its length depends on runtime, package size and how much init code you wrote. After that, the environment is reused, so a warm invocation skips all of it, which is why a global database client created outside the handler is a good pattern and a per invocation connection is not. Memory is the only knob you set: CPU scales with it, so a 512MB function gets more CPU than a 128MB one, and the price per millisecond scales with memory, which means a bigger function can be cheaper because it finishes sooner. Timeout is capped at 15 minutes, the payload is capped at 6MB for a synchronous call, and concurrency is capped per account per region, which is why one runaway function can throttle every other function in the account.",
   "code": r"""aws lambda get-function-configuration --function-name report-gen \
  --query '[Runtime,MemorySize,Timeout,Architectures[0]]'
# ["nodejs20.x",512,30,"arm64"]

# what a cold start looks like in the log, and what it costs
aws logs filter-log-events --log-group-name /aws/lambda/report-gen \
  --filter-pattern "REPORT" --max-items 2 \
  --query 'events[].message' --output text
# REPORT RequestId: 8f2c... Duration: 412.33 ms  Billed Duration: 413 ms  Memory Size: 512 MB
#        Max Memory Used: 187 MB  Init Duration: 892.14 ms   <- the cold start

# more memory is more CPU, so a slower function can get cheaper
aws lambda update-function-configuration --function-name report-gen --memory-size 1024
# p95 duration 412ms -> 208ms, billed GB-s 0.21 -> 0.21: same cost, half the latency

# reserved concurrency is a budget you set on purpose
aws lambda put-function-concurrency --function-name report-gen --reserved-concurrent-executions 20
aws lambda get-account-settings --query 'AccountLimit.ConcurrentExecutions'

# the 6MB synchronous payload limit is a design constraint, not a bug
aws lambda invoke --function-name report-gen --payload fileb://big.json out.json
# An error occurred (RequestEntityTooLargeException) when calling the Invoke operation""",
   "lang": "bash"},
  {"name": "CloudWatch, alarms, and the bill nobody watches",
   "body": "CloudWatch is three things in one name: metrics, which are numbers with dimensions that you can graph and alarm on; logs, which are streams of events in log groups with retention you choose; and alarms, which change state and can notify or trigger an action. The default EC2 metrics arrive every five minutes, detailed monitoring is every minute and costs extra, and memory is not included at all unless you install the agent, which is why a memory alarm on a plain EC2 instance is usually missing. On the bill, the pattern is not one expensive resource: it is many small ones that nobody turned off, plus data transfer and NAT gateway processing, which are charged per gigabyte and invisible on a per resource page. Budgets and a billing alarm are the cheapest engineering work on AWS: two resources that turn a surprise into a warning. Tagging is the other half, because a bill you cannot split by team is a bill nobody owns.",
   "code": r"""# the alarm that matters most, and it is free to create
aws budgets create-budget --account-id 111122223333 \
  --budget '{"BudgetName":"monthly","BudgetLimit":{"Amount":"300","Unit":"USD"},
             "TimeUnit":"MONTHLY","BudgetType":"COST"}' \
  --notifications-with-subscribers '[{"Notification":{"NotificationType":"ACTUAL",
     "ComparisonOperator":"GREATER_THAN","Threshold":80},
     "Subscribers":[{"SubscriptionType":"EMAIL","Address":"ops@example.com"}]}]'

# memory is not a default metric: without the agent there is nothing to alarm on
aws cloudwatch list-metrics --namespace AWS/EC2 --query 'Metrics[].MetricName' --output text | tr ' ' '\n' | sort -u | head
# CPUUtilization, NetworkIn, NetworkOut, ... and no MemoryUtilization

# where the money actually goes, by service, not by resource
aws ce get-cost-and-usage --time-period Start=2026-12-01,End=2026-12-28 \
  --granularity MONTHLY --metrics UnblendedCost --group-by Type=DIMENSION,Key=SERVICE \
  --query 'ResultsByTime[].Groups[].[Keys[0],Metrics.UnblendedCost.Amount]' --output table | sort -k2 -r | head -6
# Amazon Elastic Compute Cloud - Compute   412.19
# Amazon Relational Database Service       188.44
# EC2 - Other (NAT, EBS, data transfer)    141.07   <- the line nobody predicts

# retention is a cost and a compliance decision at the same time
aws logs describe-log-groups --query 'logGroups[].[logGroupName,retentionInDays,storedBytes]' --output table
# /aws/lambda/report-gen    never expire   4.2 GB   <- the default is forever""",
   "lang": "bash"},
 ],
}

PAGE["worked"] = [
 {"title": "The instance in the private subnet that cannot reach the internet",
  "problem": "A new worker instance launches in a private subnet, passes its health check, and cannot reach the payment API. It has a public IP disabled on purpose and the security group allows all outbound traffic. From the instance, curl hangs until it times out.",
  "steps": [
   {"text": "Prove where the traffic dies, from the instance, before looking at any console page.",
    "code": r"""# on the instance, via SSM Session Manager (no bastion needed)
curl -sS --max-time 5 https://api.stripe.com/v1/charges -o /dev/null -w '%{http_code}\n'
# curl: (28) Connection timed out after 5002 milliseconds
curl -sS --max-time 3 http://169.254.169.254/latest/meta-data/placement/availability-zone; echo
# ap-south-1b          <- the instance metadata service works, so the host is fine""",
    "lang": "bash"},
   {"text": "Read the subnet's route table. A private subnet needs a route to a NAT gateway; without one, the default route is missing entirely.",
    "code": r"""aws ec2 describe-route-tables \
  --filters Name=association.subnet-id,Values=subnet-0b2 \
  --query 'RouteTables[].Routes[].[DestinationCidrBlock,GatewayId,NatGatewayId,State]' --output table
# 10.0.0.0/16   local                 active
# 0.0.0.0/0                           active      <- destination exists, no target

aws ec2 describe-nat-gateways --filter Name=vpc-id,Values=vpc-0abc \
  --query 'NatGateways[].[NatGatewayId,SubnetId,State]' --output table
# (empty)""",
    "lang": "bash"},
   {"text": "Create the NAT gateway in a public subnet, with an elastic IP, and wait for it to become available.",
    "code": r"""EIP=$(aws ec2 allocate-address --domain vpc --query AllocationId --output text)
aws ec2 create-nat-gateway --subnet-id subnet-0a1 --allocation-id "$EIP" \
  --query 'NatGateway.NatGatewayId' --output text
# nat-0f3c1b2a
aws ec2 wait nat-gateway-available --nat-gateway-ids nat-0f3c1b2a
# about 2 minutes, and it bills per hour from now on""",
    "lang": "bash"},
   {"text": "Point the private route table at it, which is the step people forget after creating the gateway.",
    "code": r"""aws ec2 create-route --route-table-id rtb-0private \
  --destination-cidr-block 0.0.0.0/0 --nat-gateway-id nat-0f3c1b2a
# {"Return": true}

aws ec2 describe-route-tables --route-table-ids rtb-0private \
  --query 'RouteTables[].Routes[].[DestinationCidrBlock,NatGatewayId,State]' --output table
# 0.0.0.0/0  nat-0f3c1b2a  active""",
    "lang":"bash"},
   {"text": "Verify from the instance that it now has egress and still has no ingress, which is the point of the private subnet.",
    "code": r"""curl -sS --max-time 5 -o /dev/null -w '%{http_code}\n' https://api.stripe.com/v1/charges
# 401          <- reached the API, unauthorised without a key: the path works

# and nothing can reach in
aws ec2 describe-security-groups --group-ids sg-worker \
  --query 'SecurityGroups[].IpPermissions'
# []           <- no inbound rules at all""",
    "lang": "bash"},
   {"text": "Make the missing route impossible next time: a check in CI that every private subnet has a default route to a NAT gateway, and one NAT per AZ so an AZ failure does not remove egress.",
    "code": r"""aws ec2 describe-route-tables --query 'RouteTables[?Associations[0].SubnetId!=null].[Associations[0].SubnetId,Routes[?DestinationCidrBlock==`0.0.0.0/0`].NatGatewayId]' \
  --output text
# subnet-0b2  nat-0f3c1b2a
# subnet-0c3  nat-0f3c1b2a     <- same NAT in one AZ: a single point of failure""",
    "lang": "bash"}],
  "final": "A network path proven missing from the instance itself, a gateway and a route added, and the single-AZ NAT called out before it becomes the next incident."},
 {"title": "The bucket that was public for six hours",
  "problem": "A support engineer made a bucket public to share a file with a customer. The file is gone, the customer is happy, and nobody knows whether the bucket is still public. The account has 300 buckets and no central view.",
  "steps": [
   {"text": "Check the account level setting first, because it overrides per bucket intent.",
    "code": r"""aws s3control get-public-access-block --account-id 111122223333
# An error occurred (NoSuchPublicAccessBlockConfiguration): The public access block
# configuration was not found for the specified account.   <- nothing is enforced""",
    "lang": "bash"},
   {"text": "Find every bucket that is currently reachable by an unauthenticated caller, using the policy status rather than a guess.",
    "code": r"""for b in $(aws s3api list-buckets --query 'Buckets[].Name' --output text); do
  s=$(aws s3api get-bucket-policy-status --bucket "$b" --query 'PolicyStatus.IsPublic' --output text 2>/dev/null)
  [ "$s" = "True" ] && echo "PUBLIC $b"
done
# PUBLIC customer-share-2026
# PUBLIC assets-legacy""",
    "lang": "bash"},
   {"text": "Read the statement that made it public, because the fix differs between a bucket policy and an ACL.",
    "code": r"""aws s3api get-bucket-policy --bucket customer-share-2026 --query Policy --output text | jq '.Statement[]'
# {"Effect":"Allow","Principal":"*","Action":["s3:GetObject"],"Resource":"arn:aws:s3:::customer-share-2026/*"}
aws s3api get-bucket-acl --bucket customer-share-2026 --query 'Grants[].[Grantee.Type,Grantee.URI,Permission]' --output table""",
    "lang":"bash"},
   {"text": "Close it at the account level so the next one cannot happen, then fix the bucket itself.",
    "code": r"""aws s3control put-public-access-block --account-id 111122223333 \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

aws s3api delete-bucket-policy --bucket customer-share-2026
aws s3api get-bucket-policy-status --bucket customer-share-2026
# {"PolicyStatus":{"IsPublic":false}}""",
    "lang": "bash"},
   {"text": "Share the file the safe way, with a presigned URL that expires, instead of a public object.",
    "code": r"""aws s3 presign s3://customer-share-2026/report.pdf --expires-in 3600
# https://customer-share-2026.s3.ap-south-1.amazonaws.com/report.pdf?X-Amz-Expires=3600&...
# one object, one hour, no policy change""",
    "lang":"bash"},
   {"text": "Add the detection that would have found it in minutes: CloudTrail on PutBucketPolicy and PutPublicAccessBlock, with an alarm, and a daily check of the same loop above.",
    "code": r"""aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=PutBucketPolicy \
  --start-time 2026-12-28T00:00:00Z --query 'Events[].[EventTime,Username,CloudTrailEvent]' --output text | head -3
# 2026-12-28T04:12:07Z  support-eng  ... "bucketName":"customer-share-2026" ...""",
    "lang": "bash"}],
  "final": "An account level block that makes the mistake impossible, a bucket that is private again, an expiring link instead of a public object, and an alarm on the API call that caused it."},
]

PAGE["worked"].extend([
 {"title": "AccessDenied on a call that worked yesterday",
  "problem": "A service reads objects from S3 through an IAM role. It worked for three weeks. This morning a third of requests fail with AccessDenied, the rest succeed, and nothing was deployed. The role policy has s3:GetObject on the bucket, which is the part everyone checks first.",
  "steps": [
   {"text": "Get the exact error from the service's logs, including the API call and the key, because AccessDenied has three different causes with three different fixes.",
    "code": r"""aws logs filter-log-events --log-group-name /ecs/api --filter-pattern "AccessDenied" --max-items 3 \
  --query 'events[].message' --output text | head -5
# AccessDenied: Access Denied status code: 403, request id: 8F2C, host id: ...
# operation: GetObject, key: reports/2026-12.pdf, bucket: my-bucket""",
    "lang":"bash"},
   {"text": "Reproduce it with the role's own identity, so the answer comes from the service rather than from reading JSON.",
    "code": r"""aws sts assume-role --role-arn arn:aws:iam::111122223333:role/app-task \
  --role-session-name debug --query 'Credentials.[AccessKeyId,SecretAccessKey,SessionToken]' --output text
export AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=... AWS_SESSION_TOKEN=...
aws s3api get-object --bucket my-bucket --key reports/2026-12.pdf /tmp/x.pdf
# An error occurred (AccessDenied) when calling the GetObject operation: Access Denied""",
    "lang":"bash"},
   {"text": "Ask IAM what it thinks, which separates an identity policy problem from a resource or KMS problem in one call.",
    "code": r"""aws iam simulate-principal-policy --policy-source-arn arn:aws:iam::111122223333:role/app-task \
  --action-names s3:GetObject kms:Decrypt \
  --resource-arns arn:aws:s3:::my-bucket/reports/2026-12.pdf \
                 arn:aws:kms:ap-south-1:111122223333:key/9c1f-44
# s3:GetObject  allowed
# kms:Decrypt   implicitDeny      <- the bucket is encrypted with a customer managed key""",
    "lang":"bash"},
   {"text": "Confirm the object's encryption, because a KMS key policy is a separate permission that no S3 policy grants.",
    "code": r"""aws s3api head-object --bucket my-bucket --key reports/2026-12.pdf \
  --query '[ServerSideEncryption,SSEKMSKeyId]'
# ["aws:kms","arn:aws:kms:ap-south-1:111122223333:key/9c1f-44"]

aws kms get-key-policy --key-id 9c1f-44 --policy-name default --query Policy --output text | jq '.Statement[] | {Effect,Principal}'
# {"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::111122223333:root"}}""",
    "lang":"bash"},
   {"text": "Grant the role decrypt on that key, scoped by the encryption context, and nothing wider.",
    "code": r"""{
  "Effect": "Allow",
  "Action": ["kms:Decrypt", "kms:GenerateDataKey"],
  "Resource": "arn:aws:kms:ap-south-1:111122223333:key/9c1f-44",
  "Condition": {"StringEquals": {"kms:ViaService": "s3.ap-south-1.amazonaws.com"}}
}
# the key policy must also allow the account, which it does, or the grant is not enough""",
    "lang":"bash"},
   {"text": "Explain why it was intermittent: objects written before the encryption change were readable, and only the new ones failed.",
    "code": r"""aws s3api list-objects-v2 --bucket my-bucket --prefix reports/ --query 'Contents[].[Key,LastModified]' --output text | head -4
# reports/2026-11.pdf   2026-12-01T09:12:00Z
# reports/2026-12.pdf   2026-12-27T22:04:00Z    <- written after the key was switched on
# the old objects were SSE-S3, the new ones SSE-KMS: a third of the bucket was affected""",
    "lang":"bash"}],
  "final": "A permission failure traced to a second permission nobody thought of, fixed at the key with a condition, and the intermittent pattern explained by which objects were written when."},
 {"title": "The Lambda that timed out, then cost more after the fix",
  "problem": "A report generator runs as a Lambda behind an API. It times out at 3 seconds for about one request in twenty, and the ones that work take 2.4 seconds. The team raises the timeout to 30 seconds, the errors stop, and the monthly bill goes up by 40 percent.",
  "steps": [
   {"text": "Read the duration distribution from the logs, not from the console's average, because an average hides the tail.",
    "code": r"""aws logs filter-log-events --log-group-name /aws/lambda/report-gen --filter-pattern "REPORT" --max-items 20 \
  --query 'events[].message' --output text | awk '{print $7, $12}' | sort -n | tail -5
# Duration: 2380 ms  Init Duration: 891.2 ms
# Duration: 2411 ms  Init Duration: 902.7 ms
# the slow ones all have an Init Duration: they are cold starts""",
    "lang":"bash"},
   {"text": "Confirm the cold start share: invocations per hour against init durations tells you how often it happens and why.",
    "code": r"""aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name Invocations \
  --dimensions Name=FunctionName,Value=report-gen --start-time 2026-12-27T00:00:00Z \
  --end-time 2026-12-28T00:00:00Z --period 3600 --statistics Sum --query 'Datapoints[].Sum'
# 41, 12, 9, 8, 11, ... one burst an hour: the function goes cold between bursts""",
    "lang":"bash"},
   {"text": "Fix the cause rather than the symptom: more memory gives more CPU, and a smaller bundle shortens the unpack.",
    "code": r"""aws lambda update-function-configuration --function-name report-gen --memory-size 1024
# Duration 2411 ms -> 1180 ms, Init Duration 891 ms -> 640 ms
# billed GB-s: 0.512*2.4 = 1.23  vs  1.024*1.18 = 1.21   <- faster and the same price""",
    "lang":"bash"},
   {"text": "Remove the cold start from the user's path for the endpoints that must be fast, and leave the rest alone.",
    "code": r"""aws lambda put-provisioned-concurrency-config --function-name report-gen \
  --qualifier live --provisioned-concurrent-executions 2
# 2 warm environments, about 9 USD a month at 1024MB, and p99 drops to 1.2s
# the trade: you pay for them whether or not anyone calls""",
    "lang":"bash"},
   {"text": "Check what the fix did to the bill with the numbers, per function, not per account.",
    "code": r"""aws ce get-cost-and-usage --time-period Start=2026-12-01,End=2026-12-28 \
  --granularity MONTHLY --metrics UnblendedCost --filter \
  '{"Dimensions":{"Key":"SERVICE","Values":["AWS Lambda"]}}' \
  --group-by Type=TAG,Key=aws:lambda:function --query 'ResultsByTime[].Groups[].[Keys[0],Metrics.UnblendedCost.Amount]' --output table""",
    "lang":"bash"},
   {"text": "Put the alert on the cause: p99 duration and throttles, not on the error count after the timeout was already raised.",
    "code": r"""# alarm: p99 Duration > 2000 ms for 10 minutes
# alarm: Throttles > 0 for 5 minutes
# alarm: Errors > 1% of Invocations over 15 minutes
aws cloudwatch put-metric-alarm --alarm-name report-gen-p99 --namespace AWS/Lambda \
  --metric-name Duration --extended-statistic p99 --threshold 2000 --comparison-operator GreaterThanThreshold \
  --evaluation-periods 2 --period 300 --statistic Average --dimensions Name=FunctionName,Value=report-gen""",
    "lang":"bash"}],
  "final": "A timeout diagnosed as a cold start instead of a slow function, a memory change that bought speed at the same price, and the bill change measured per function rather than assumed."},
])

PAGE["mistakes"] = [
 {"title": "Long lived access keys in code or CI",
  "wrong": r"""AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
# in .env, in a CI secret, in a Docker image, in a repo once""",
  "right": r"""# CI assumes a role through OIDC, EC2 and Lambda assume a role through an instance profile
aws sts assume-role-with-web-identity --role-arn arn:aws:iam::111122223333:role/ci \
  --role-session-name build-412 --web-identity-token "$OIDC_TOKEN"
# credentials that expire in an hour and cannot be copied out of a repository""",
  "why": "A static key never expires, works from anywhere, and is often more permission than the job needs. Keys leak through a git history, a log line, a screenshot or a dependency, and the first you hear about it is a bill for instances you did not launch. You find it with a key audit, or from AWS support after the abuse. Use roles everywhere, OIDC for CI, a permission set for humans, and if a key must exist, rotate it on a schedule and treat the last-used date as the signal to delete it."},
 {"title": "Security groups open to the world",
  "wrong": r"""aws ec2 authorize-security-group-ingress --group-id sg-db \
  --protocol tcp --port 5432 --cidr 0.0.0.0/0
# the database is now reachable from every address on the internet""",
  "right": r"""aws ec2 authorize-security-group-ingress --group-id sg-db \
  --protocol tcp --port 5432 --source-group sg-app
# only the application's own group, and the database in a private subnet with no route in""",
  "why": "0.0.0.0/0 on a database port is the single most common way an AWS account gets compromised: scanners find it in minutes and the credential is often the default. It also quietly makes the private subnet pointless. You find it with a periodic check of every rule whose source is 0.0.0.0/0, which is a few lines with the CLI. Reference security groups instead of CIDR blocks, keep data stores in private subnets, and allow only the load balancer to reach the application on its port."},
 {"title": "One availability zone for everything",
  "wrong": r"""# instances, database and NAT gateway all in ap-south-1a
aws ec2 run-instances --subnet-id subnet-0a1 ...       # one AZ
aws rds create-db-instance --multi-az false ...        # one AZ
aws ec2 create-nat-gateway --subnet-id subnet-0a1 ...  # one AZ""",
  "right": r"""# two subnets in two AZs, an ASG across both, Multi-AZ database, one NAT per AZ
aws autoscaling create-auto-scaling-group --vpc-zone-identifier "subnet-0a1,subnet-0b2" ...
aws rds create-db-instance --multi-az ...
# and an ALB with targets in both subnets""",
  "why": "Everything in one AZ is a working system with a single point of failure that nobody sees until the AZ has a bad hour, and then the whole product is down while other teams barely notice. It is also invisible in a diagram that does not show AZs. You find it in a postmortem, or by listing the AZ of every resource and noticing they are all the same letter. Spread the ASG across subnets in at least two AZs, make the database Multi-AZ, put one NAT gateway per AZ, and check the AZ of anything you create by hand."},
 {"title": "Treating S3 as a backup",
  "wrong": r"""aws s3 cp --recursive /data s3://my-bucket/data
# no versioning, no Object Lock, one bucket, in the same account""",
  "right": r"""aws s3api put-bucket-versioning --bucket my-bucket --versioning-configuration Status=Enabled
aws s3api put-object-lock-configuration --bucket my-bucket \
  --object-lock-configuration '{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"COMPLIANCE","Days":30}}}'
# and a second copy in another account or another region""",
  "why": "S3 is durable, not a backup: a delete, a ransomware overwrite or a bad script replicates as reliably as a write, and a bucket in the same account can be deleted by the same credentials that got compromised. Versioning protects against overwrite and delete for the retention you set; a copy in another account protects against the account. You find it the day someone runs a recursive delete, which is a real thing that happens. Turn on versioning, use Object Lock where the data matters, and copy to a separate account or region with its own credentials."},
 {"title": "No budget, no alarm, no tags",
  "wrong": r"""# a NAT gateway, three idle instances, a load balancer with no targets,
# 4TB of logs with no retention, and an EBS volume from a deleted instance""",
  "right": r"""aws budgets create-budget ... --notifications-with-subscribers ... # at 50, 80, 100 percent
aws logs put-retention-policy --log-group-name /aws/lambda/report-gen --retention-in-days 30
# and every resource tagged with team and env, enforced by a tag policy""",
  "why": "The bill is made of small resources nobody turned off, plus per gigabyte charges for NAT processing, data transfer and log storage that no single page makes obvious. Without a budget alarm you learn about it at the end of the month, and without tags you cannot tell which team owns the line. You find it as a bill that grows 15 percent a month with no matching growth in traffic. Set a budget with notifications, set log retention on every group, tag everything at creation, and look at cost by service once a month as an engineering task rather than a finance one."},
]

PAGE["interview"] = [
 {"q": "A request arrives at a public subnet. Walk me through every hop to the application.",
  "a": "DNS resolves to the load balancer's name, which resolves to addresses in the load balancer's subnets. The internet gateway routes the packet into the VPC, the subnet's route table says the target is local, the load balancer's security group allows 443 from the world, and the listener forwards to a target group. The target group sends it to an instance's private IP on the container port, where the instance's security group allows traffic only from the load balancer's group. The instance's operating system then handles it, and the response goes back through the same path because security groups are stateful."},
 {"q": "Security group versus network ACL?",
  "a": "A security group sits on the instance or ENI, is stateful, and only has allow rules, so a reply to an allowed connection is allowed automatically. A network ACL sits on the subnet, is stateless, has allow and deny rules evaluated in order, and needs the return traffic allowed explicitly. In practice you write security groups and leave the default ACL alone, because the ACL is the wrong level to reason about a service. The ACL is useful when you need a subnet wide block that a security group cannot express."},
 {"q": "IAM user versus role. Why do services get roles?",
  "a": "A user is an identity with long lived credentials. A role is an identity that is assumed, and assuming it returns temporary credentials that expire. A service gets a role because the credentials are delivered by the platform and rotate automatically, so there is nothing to store in a repository or a config file, and the permissions can be scoped to that one workload. The trust policy decides who may assume the role, which is the part people forget to tighten."},
 {"q": "Bucket policy versus identity policy. Which one decides?",
  "a": "Both are evaluated, plus any permission boundary, service control policy and KMS key policy. The result is an allow only if at least one policy allows it and nothing explicitly denies it. So an identity policy granting s3:GetObject is not enough if the bucket policy or the KMS key policy does not also allow it, which is why an AccessDenied can survive a policy that looks correct. Block Public Access is a separate layer that can override a policy that would otherwise allow public access."},
 {"q": "How does an Auto Scaling group decide to scale, and how do you stop it flapping?",
  "a": "It scales on a target tracking policy, a step policy or a schedule, evaluated against a CloudWatch metric, with a cooldown and warmup that stop it reacting to its own actions. Target tracking on average CPU or requests per target is the usual default. Flapping comes from thresholds too tight for the metric's noise, a cooldown shorter than the instance boot time, or a health check that fails during warmup. Scale on a metric that leads demand rather than lags it, set a cooldown longer than the boot, and use a step policy for large jumps."},
 {"q": "Multi-AZ versus a read replica?",
  "a": "Multi-AZ is a synchronous standby in another availability zone with automatic failover, for availability: you cannot read from it, and a failover moves the endpoint in about a minute. A read replica is asynchronous and readable, for scaling reads, and can be promoted manually. Multi-AZ does not help with read load, and a read replica does not protect you from an AZ failure unless you promote it. Most production setups have both: Multi-AZ for the writer and one or more replicas for reporting."},
 {"q": "What is a Lambda cold start, and how do you reduce its impact?",
  "a": "It is the first invocation in a new execution environment: the platform provisions the sandbox, downloads the code and runs the init outside your handler, which adds hundreds of milliseconds to several seconds depending on runtime and package size. You reduce it with a smaller bundle, a faster runtime, more memory which buys more CPU, init code that is cheap, and provisioned concurrency for the paths that must be fast. What you should not do is raise the timeout and call it fixed, because the latency is still there, you have just stopped failing on it."},
 {"q": "A service gets AccessDenied intermittently. How do you debug it?",
  "a": "Get the exact operation and resource from the logs, then reproduce it with the workload's own role using assume-role, so you are testing the real identity. Then ask IAM with simulate-principal-policy for the specific action and resource ARN, which separates an identity policy gap from a resource policy or KMS gap. Intermittent usually means it depends on which object or which path: objects written before an encryption change, a prefix covered by one policy statement and not another, or a key rotated mid-flight. CloudTrail gives the deny reason for the exact call."},
 {"q": "Design a three tier application that survives an availability zone failure.",
  "a": "Two or three public subnets, one per AZ, with an ALB and a security group that allows only 443 from the world. Application instances in private subnets across the same AZs in an Auto Scaling group with a launch template, behind a target group whose health check is a real readiness path. The database is RDS Multi-AZ in a database subnet group spanning the AZs, reachable only from the application's security group. Each AZ gets its own NAT gateway so egress survives. Static assets in S3 with Block Public Access on and served through CloudFront. Then the test is a drain of one AZ with a load generator running, and the number you report is failed requests."},
 {"q": "How do you keep the AWS bill from surprising you?",
  "a": "A budget with notifications at 50, 80 and 100 percent of expected spend, and a billing alarm as a second signal. Log retention set on every log group, because the default is forever. Tags on everything at creation with a tag policy to enforce them, so cost can be split by team and environment. A monthly look at cost by service, with attention to the lines that grow without traffic: NAT gateway processing, data transfer, idle load balancers, unattached EBS volumes, and snapshots from instances that no longer exist. And a rule that anything created for a test has an owner and a deletion date."},
]

PAGE["practice"] = [
 {"task": "Build a VPC from scratch with the CLI or Terraform: two public subnets, two private, one NAT per AZ, and no inbound access to the private subnets. Prove egress works and ingress does not.",
   "good": "A route table per subnet showing the default route, a security group on the private instances with no inbound rules, and a curl from an instance that reaches the internet and a curl from outside that cannot reach the instance. A good answer names what each subnet is for and shows the NAT cost as part of the design."},
 {"task": "Deploy a two AZ application with an ALB, an Auto Scaling group and RDS Multi-AZ, then remove one AZ from the target group while a load generator runs.",
   "good": "Zero failed requests during the drain, the ASG replacing capacity in the surviving AZ, and the RDS endpoint unchanged. A good answer shows the health check path that made it work and what would have failed if the health check had been a shallow ping."},
 {"task": "Take a Lambda with a cold start problem and cut its p99 latency in half, with the billed duration before and after.",
   "good": "The REPORT lines quoted before and after, the memory change and its effect on both duration and cost, and a decision about provisioned concurrency with the monthly price written down. A good answer separates the cold start from the warm duration instead of reporting one average."},
]

PAGE["next"] = [
 ("AWS documentation, getting started", "https://docs.aws.amazon.com/index.html"),
 ("Amazon VPC user guide", "https://docs.aws.amazon.com/vpc/latest/userguide/"),
 ("IAM policy evaluation logic", "https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html"),
 ("AWS Well-Architected Framework", "https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html"),
]

COMPANY = [
 {"title": "Six engineers running a product on AWS",
  "context": "A product team of six runs a three tier application on one AWS account, with staging and production separated by VPC and by naming rather than by account. Terraform owns the infrastructure, CI deploys through a role, and the database is RDS Postgres with Multi-AZ. The application is ordinary: an API behind an ALB, a worker on a queue, static assets in S3 behind CloudFront. Their incidents are the standard AWS set, and every one of them is a default nobody changed.",
  "flow": [
   {"step": "Networking is written once and reviewed: VPC, two public and two private subnets across two AZs, one NAT per AZ, and a security group chain that only ever references group ids.",
    "code": r"""resource "aws_security_group_rule" "app_from_alb" {
  type                     = "ingress"
  from_port                = 8080
  to_port                  = 8080
  protocol                 = "tcp"
  security_group_id        = aws_security_group.app.id
  source_security_group_id = aws_security_group.alb.id
}
# no cidr_blocks in the whole file except the ALB's 443 from 0.0.0.0/0""",
    "lang":"bash"},
   {"step": "Compute is a launch template plus an Auto Scaling group across both private subnets, with the ALB health check as the thing the group reacts to.",
    "code": r"""resource "aws_autoscaling_group" "app" {
  vpc_zone_identifier = [aws_subnet.private_a.id, aws_subnet.private_b.id]
  min_size = 2
  max_size = 8
  target_group_arns = [aws_lb_target_group.app.arn]
  health_check_type = "ELB"
}
# an instance that is running but failing the target group check is replaced""",
    "lang":"bash"},
   {"step": "Every workload has a role with a narrow policy, and nobody has an access key. CI assumes a role through OIDC, EC2 through an instance profile.",
    "code": r"""{
  "Effect": "Allow",
  "Action": ["s3:GetObject", "s3:PutObject"],
  "Resource": "arn:aws:s3:::app-assets/*",
  "Condition": {"Bool": {"aws:SecureTransport": "true"}}
}
# and the bucket policy allows the same role, not the world""",
    "lang":"bash"},
   {"step": "Data is RDS Multi-AZ with a parameter group in code, automated backups with 14 day retention, and a restore that is rehearsed once a quarter.",
    "code": r"""resource "aws_db_instance" "app" {
  engine            = "postgres"
  multi_az          = true
  backup_retention_period = 14
  deletion_protection = true
  storage_encrypted = true
  # the endpoint changes on failover, so the app reconnects instead of caching a socket
}""",
    "lang":"bash"},
   {"step": "Cost and alarms are part of the stack: a budget, a billing alarm, log retention on every group, and a monthly review of the lines that grow without traffic.",
    "code": r"""resource "aws_budgets_budget" "monthly" {
  budget_type  = "COST"
  limit_amount = "400"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  notification {
    comparison_operator = "GREATER_THAN"
    threshold           = 80
    threshold_type      = "PERCENTAGE"
    notification_type   = "ACTUAL"
  }
}""",
    "lang":"bash"},
  ],
  "failures": [
   {"what": "A third of production requests returned 500 for twenty minutes after a security group change",
    "why": "Someone tightened the application's egress rules and removed the rule allowing the database port to the database's group. The ALB health check only touched the application's own health path, which did not query the database, so every instance stayed healthy while a third of requests failed.",
    "fix": "A readiness path that checks the database, so an instance that cannot reach it leaves the target group; a plan review that shows security group diffs explicitly; and an alarm on 5xx rate rather than only on unhealthy hosts."},
   {"what": "AccessDenied on S3 from one service, after an unrelated change to encryption",
    "why": "New objects were encrypted with a customer managed KMS key, and the service role had s3:GetObject but not kms:Decrypt. Objects written before the change still worked, which made it look intermittent and made the bucket policy look correct.",
    "fix": "kms:Decrypt scoped to the key with a kms:ViaService condition, a policy check in CI using simulate-principal-policy for the actions the service actually calls, and an alarm on 403 rate from the service."},
   {"what": "A monthly bill 60 percent above forecast, with no change in traffic",
    "why": "A load test environment was left running: two NAT gateways, four instances, an idle ALB and a 2TB log group with no retention. None of it was individually large, and none of it was tagged, so nobody could say which environment it belonged to.",
    "fix": "Tags enforced at creation, a budget with notifications, log retention set in the module so no group defaults to forever, and a weekly report of resources with no owner tag."},
  ],
  "question": "Which of those three would your infrastructure code have caught before production, and which one needs an alarm rather than a review?",
 },
 {"title": "A two person startup that moved off a single server",
  "context": "A two person team ran the product on one VPS for two years. They moved to AWS in a week: an EC2 instance, a managed database, and S3 for uploads. It is not a sophisticated architecture and it does not need to be. The move removed the 3am disk-full page, and it introduced a permission model, a bill, and a set of defaults that nobody on the team had met before.",
  "flow": [
   {"step": "Lift and shift first: one instance, the same code, an Elastic IP, and the database moved to RDS in the same region with a snapshot restore.",
    "code": r"""aws ec2 import-snapshot --description "vps disk" --disk-container file://containers.json
aws ec2 create-volume --snapshot-id snap-0abc --availability-zone ap-south-1a
aws ec2 attach-volume --volume-id vol-0abc --instance-id i-0abc --device /dev/sdf""",
    "lang":"bash"},
   {"step": "Put the instance in a private subnet behind an ALB and reach it with Session Manager, so there is no open SSH port to defend.",
    "code": r"""aws ssm start-session --target i-0abc
# no key pair, no bastion, no port 22 rule, and every session in CloudTrail""",
    "lang":"bash"},
   {"step": "Move uploads to S3 with Block Public Access on and presigned URLs for download, which removes the disk that used to fill.",
    "code": r"""aws s3control put-public-access-block --account-id 111122223333 \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3 presign s3://app-uploads/$KEY --expires-in 900""",
    "lang":"bash"},
   {"step": "Replace the cron on the box with a scheduled Lambda and an EventBridge rule, so a reboot does not silently stop the nightly job.",
    "code": r"""aws events put-rule --name nightly-report --schedule-expression "cron(30 1 * * ? *)"
aws events put-targets --rule nightly-report \
  --targets '[{"Id":"report","Arn":"arn:aws:lambda:ap-south-1:111122223333:function:report-gen"}]'""",
    "lang":"bash"},
   {"step": "Set the two guard rails a small team needs: a budget alarm, and a backup that has been restored once.",
    "code": r"""aws budgets create-budget ... --notifications-with-subscribers ...
aws rds describe-db-snapshots --db-instance-identifier app-db --query 'DBSnapshots[0].[DBSnapshotIdentifier,SnapshotCreateTime]'
# and one restore into a throwaway instance, with the row counts checked""",
    "lang":"bash"},
  ],
  "failures": [
   {"what": "The site went down for eleven minutes when the only instance's availability zone had a problem",
    "why": "Everything, the instance and the database, was in one AZ. There was no standby, no second instance, and the Elastic IP pointed at an address that no longer had a host.",
    "fix": "RDS Multi-AZ, a second instance in another AZ behind the load balancer with a health check, and an AMI so a replacement can be launched without a rebuild. The AZ failure was rare; the single point of failure was not."},
   {"what": "An access key from a laptop script was used to launch mining instances overnight",
    "why": "The deployment script had a long lived key with broad permissions, stored in a file in the home directory. It was copied into a public gist while asking for help, and the key was still active three months later.",
    "fix": "Delete the key, use an SSO permission set for humans and a role for CI, add a billing alarm, and enable CloudTrail with an alarm on RunInstances in a region the team does not use."},
   {"what": "The nightly job stopped running for two weeks and nobody noticed",
    "why": "The cron lived on the instance. An instance replacement removed it, and the job's output went to a log nobody read, so the absence of a report was not visible.",
    "fix": "The job moved to EventBridge and Lambda, with a CloudWatch alarm on invocation count being zero for 25 hours, which turns a silent absence into a page."},
  ],
  "question": "With two people and a week of work, which of these fixes would you do first, and which would you deliberately leave undone?",
 },
]

PROJECTS = [
 {"title": "A VPC you built by hand, then in code",
  "brief": "Build a two AZ VPC with public and private subnets, one NAT gateway per AZ, and a security group chain that never uses a CIDR block for internal traffic. Then write the same thing in Terraform and destroy it, twice.",
  "time": "A weekend",
  "stack": "AWS CLI, Terraform, an EC2 instance per subnet for testing",
  "steps": [
   {"text": "Build it with the CLI first, so you meet every object and its dependency order.",
    "code": r"""aws ec2 create-vpc --cidr-block 10.0.0.0/16
aws ec2 create-subnet --vpc-id vpc-0abc --cidr-block 10.0.1.0/24 --availability-zone ap-south-1a
aws ec2 create-internet-gateway && aws ec2 attach-internet-gateway --vpc-id vpc-0abc --internet-gateway-id igw-0abc
aws ec2 create-nat-gateway --subnet-id subnet-public-a --allocation-id eipalloc-0abc"""},
   {"text": "Prove the split: egress from a private instance works, ingress does not, and the two subnets have different route tables.",
    "code": r"""curl -sS --max-time 5 -o /dev/null -w '%{http_code}\n' https://example.com   # from the private instance
aws ec2 describe-route-tables --query 'RouteTables[].[RouteTableId,Routes[].DestinationCidrBlock]' --output text"""},
   {"text": "Write the Terraform version with modules, and make the NAT per AZ explicit rather than a count of one.",
    "code": r"""module "vpc" {
  source               = "terraform-aws-modules/vpc/aws"
  cidr                 = "10.0.0.0/16"
  azs                  = ["ap-south-1a", "ap-south-1b"]
  private_subnets      = ["10.0.1.0/24", "10.0.2.0/24"]
  public_subnets       = ["10.0.101.0/24", "10.0.102.0/24"]
  enable_nat_gateway   = true
  one_nat_gateway_per_az = true
}"""},
   {"text": "Destroy and re-apply, twice, because the second apply is where the state and the drift show up.",
    "code": r"""terraform apply -auto-approve && terraform destroy -auto-approve
terraform apply -auto-approve      # should be identical, and no resources replaced"""},
   {"text": "Add the two checks that make it reviewable: no 0.0.0.0/0 on any port except 443 to the ALB, and every private subnet has a NAT route.",
    "code": r"""# tflint or a simple checkov rule in CI
# and a test: aws ec2 describe-route-tables | jq for the default route per private subnet"""}],
  "done": ["A VPC built by hand and then reproduced exactly in code.",
           "A private instance with egress and no ingress, proven with two curls.",
           "One NAT gateway per AZ, with the cost written down.",
           "terraform destroy leaves nothing behind, and a second apply creates the same thing."],
  "learn": "That VPC objects have a dependency order you cannot guess, and that the second apply is the test of whether the code describes the network or just creates it once."},
 {"title": "An app that survives losing an AZ",
  "brief": "Deploy a two AZ application: ALB, Auto Scaling group, RDS Multi-AZ, one NAT per AZ. Then take an AZ out of service while a load generator runs and prove zero failed requests.",
  "time": "Two weekends",
  "stack": "Terraform or the CLI, an ALB, an ASG, RDS Postgres, hey or k6",
  "steps": [
   {"text": "Deploy with the ASG across both private subnets and the ALB across both public ones, with a health check on a real readiness path.",
    "code": r"""health_check { path = "/readyz"  matcher = "200"  interval = 15  healthy_threshold = 2 }
# and the app returns 503 from /readyz while it cannot reach the database"""},
   {"text": "Make the database Multi-AZ and confirm the standby exists, because a checkbox that did not apply is common.",
    "code": r"""aws rds describe-db-instances --db-instance-identifier app-db \
  --query 'DBInstances[].[MultiAZ,AvailabilityZone,SecondaryAvailabilityZone]'
# [[true,"ap-south-1a","ap-south-1b"]]"""},
   {"text": "Start the load generator and record the baseline, then remove one AZ from the target group.",
    "code": r"""hey -z 300s -c 40 https://api.example.com/health > before.txt &
aws elbv2 deregister-targets --target-group-arn $TG --targets Id=i-0abc
# or: aws autoscaling detach-instances, or a simulated AZ failure"""},
   {"text": "Watch the ASG replace capacity and the database stay up, and read the failure count, not the console.",
    "code": r"""aws autoscaling describe-scaling-activities --auto-scaling-group-name app-asg \
  --query 'Activities[].[StartTime,Description]' --output text | head -3
grep -E "Status code distribution" -A6 after.txt"""},
   {"text": "Write down what would have failed without each piece, so the design has reasons rather than checkboxes.",
    "code": r"""# without Multi-AZ: failover would be a restore, not a minute
# without one NAT per AZ: private subnets in the failed AZ lose egress
# without a readiness path: the ALB keeps sending traffic to a broken instance"""}],
  "done": ["Zero failed requests across the AZ removal, or a number you can explain.",
           "The ASG replaces capacity in the surviving AZ within its warmup.",
           "The RDS endpoint is unchanged and the application reconnects.",
           "Each design choice has a sentence saying what it prevented."],
  "learn": "That multi-AZ is a set of decisions rather than a checkbox, and that a readiness check which does not test the dependency is the hole in most two AZ designs."},
 {"title": "Cut a Lambda cold start in half",
  "brief": "Take a Lambda with a visible cold start, measure it properly, and cut p99 latency with the billed duration before and after. Decide whether provisioned concurrency is worth the monthly price, with the number written down.",
  "time": "A weekend",
  "stack": "AWS Lambda, CloudWatch Logs, a small load generator, the AWS CLI",
  "steps": [
   {"text": "Measure the split between cold and warm, from the REPORT lines rather than an average.",
    "code": r"""aws logs filter-log-events --log-group-name /aws/lambda/report-gen --filter-pattern "REPORT" \
  --query 'events[].message' --output text | grep -c "Init Duration"
# 47 cold starts out of 900 invocations in 24 hours"""},
   {"text": "Shrink the bundle and move init work out of the handler, then measure again.",
    "code": r"""# before: 34MB zip including dev dependencies and a bundled chrome
# after:  6.1MB, esbuild with --minify --external:@aws-sdk/*
# Init Duration 891ms -> 410ms"""},
   {"text": "Raise memory, because CPU scales with it, and compare the price as well as the duration.",
    "code": r"""# 512MB: 2.41s  = 1.23 GB-s per call
# 1024MB: 1.18s = 1.21 GB-s per call
# faster and the same cost, which is the case people do not expect"""},
   {"text": "Add provisioned concurrency for the one endpoint that must be fast, and price it.",
    "code": r"""aws lambda put-provisioned-concurrency-config --function-name report-gen \
  --qualifier live --provisioned-concurrent-executions 2
# 2 x 1024MB x 730 hours: about 9 USD a month, p99 1.2s -> 0.35s"""},
   {"text": "Write the comparison and the decision, including the case against provisioned concurrency.",
    "code": r"""# decision: provisioned concurrency on /reports (user facing), none on the nightly batch
# because the batch's latency is invisible and the 9 USD buys nothing there"""}],
  "done": ["Cold start share measured, not estimated, with the log query kept.",
           "p99 latency halved with the billed duration per call recorded before and after.",
           "A written decision on provisioned concurrency with its monthly cost.",
           "An alarm on p99 duration and throttles so the next regression is visible."],
  "learn": "That Lambda performance is bundle size, memory and init code, and that the cheapest fix is usually a smaller package rather than a bigger timeout."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "practical", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "VPC: subnets, route tables, and security groups": {
  "svg": chain([
   {"t": "The internet", "s": "a client with no idea what a VPC is", "f": "fails here: DNS points at an address the VPC does not own, or at a private IP"},
   {"t": "Internet gateway", "s": "the VPC's only door to and from the internet", "f": "fails here: no route to the IGW, so a public subnet is not public at all"},
   {"t": "Route table of the subnet", "s": "decides where traffic from this subnet goes", "f": "fails here: 0.0.0.0/0 with no target, which is the missing NAT gateway"},
   {"t": "Security group on the target", "s": "stateful allow rules on the instance or load balancer", "f": "fails here: the rule allows the wrong source, or the port is the container's, not the listener's"},
   {"t": "Instance and container", "s": "the process listening on the port the target group expects", "f": "fails here: the app binds 127.0.0.1, so the health check from the ALB never connects"},
   {"t": "Response path", "s": "back out through the same stateful rules", "f": "fails here: the client timed out before the response, and the request is retried into a second instance"},
  ]),
  "caption": "Six hops between a client and your process, and what each one looks like when it is wrong.",
  "steps": steps(
   ("The internet", "resolves your name and opens a connection to whatever address DNS returned", "a TCP connection attempt to the ALB's public address", "a DNS record still pointing at an old elastic IP means the request never enters the VPC, and nothing in AWS logs will show it"),
   ("Internet gateway", "translates between the public address and the private address of the load balancer", "the packet, now inside the VPC", "a subnet with no route to the gateway is private regardless of what the console calls it, and the connection times out rather than being refused"),
   ("Route table", "picks a target for the destination, longest prefix first", "the next hop, either local, a gateway, or a NAT", "a private subnet with no default route has no egress at all, and the instance looks broken while the network simply has no path"),
   ("Security group", "allows or denies the packet by port, protocol and source, and remembers the connection", "an allowed packet, and a stateful entry for the reply", "an egress rule removed by a well meaning change breaks the reply path, and only the traffic that needs that port fails"),
   ("Instance and container", "accepts the connection on the port the process bound to", "the HTTP request to the application", "an app bound to 127.0.0.1 accepts nothing from the load balancer, which shows up as an unhealthy target with a connection refused in the target group"),
   ("Response path", "returns through the same NAT or gateway mapping for that connection", "the response bytes to the client", "a request that outlives the idle timeout of the load balancer is closed mid-flight, and the client retries into another instance without knowing why"),
  ),
 },
 "IAM roles and policies: who can do what to which resource": {
  "svg": chain([
   {"t": "Caller with a role", "s": "an instance profile, a Lambda execution role, or an assumed role", "f": "fails here: no credentials at all, so the call fails before any policy is read"},
   {"t": "STS session", "s": "temporary credentials with an expiry and a session name", "f": "fails here: the session expired mid job, which looks like an intermittent permission error"},
   {"t": "The API request", "s": "a signed call naming an action and a resource ARN", "f": "fails here: the resource ARN is in a different account or region than the role expects"},
   {"t": "Policy evaluation", "s": "identity, resource, boundary, SCP and session policies are all checked", "f": "fails here: one explicit deny anywhere wins over every allow"},
   {"t": "KMS and other second gates", "s": "the key policy, or the bucket policy, must also allow it", "f": "fails here: s3:GetObject is allowed and kms:Decrypt is not, so the object is unreadable"},
   {"t": "Allow or deny", "s": "the response, and a CloudTrail record with the reason", "f": "fails here: the app logs AccessDenied with no detail and the reason is only in CloudTrail"},
  ]),
  "caption": "An API call from a role to a resource, and the six gates it passes before it is allowed.",
  "steps": steps(
   ("Caller with a role", "presents temporary credentials obtained by assuming a role, from an instance profile or a web identity token", "a signed request and a session identity", "a workload with no role attached has no credentials, and the error is about credentials rather than permission, which is a different fix"),
   ("STS session", "binds those credentials to a role, a session name and an expiry", "credentials valid for between fifteen minutes and twelve hours", "a long running batch job outlives its session and starts failing partway through, which reads as a flaky permission problem"),
   ("The API request", "names one action and one resource ARN, which must match the policy exactly", "a signature over the request", "a policy on arn:aws:s3:::bucket/reports/* does not cover arn:aws:s3:::bucket/reports, and the trailing slash is the bug"),
   ("Policy evaluation", "combines identity, resource, permission boundary, service control and session policies", "an allow only if one policy allows and none denies", "an explicit deny in a service control policy cannot be overridden by any identity policy, and it is invisible from the role's own page"),
   ("KMS and other second gates", "checks the key policy or bucket policy that governs the resource itself", "the decrypted object, or a second denial", "s3:GetObject allowed plus kms:Decrypt denied produces AccessDenied from S3, which points at the wrong service entirely"),
   ("Allow or deny", "returns the response, and CloudTrail records the call with an error code and message", "the data, or a 403 with a request id", "the application logs the status code and not the message, so the one field that says which gate failed never reaches you"),
  ),
 },
}}

VIDEOS = {
 "An account, a region, and an API call underneath everything": {
  "id": "0hlZvybbaGk", "title": "AWS Global Infrastructure Overview - Regions, Availability Zones, Edge Locations and more",
  "channel": "Digital Cloud Training", "length": "6:15", "views": "43K",
  "why": "Six minutes that draws regions, availability zones and edge locations, which is the geography every design decision sits on. Small channel at 43K, and it is the fastest way to stop confusing a region with a data centre.",
 },
 "VPC: subnets, route tables, and security groups": {
  "id": "tD9vDv0uyI8", "title": "AWS - VPC Demo, Public & Private Subnets, Route Tables, Internet & NAT Gateways",
  "channel": "knowledgeindia - LearnCloud", "length": "14:46", "views": "466K",
  "why": "A full build on camera: subnets, an internet gateway, a NAT, the route tables that make the difference, and an instance tested from both sides. It is a decade old, and the primitives it demonstrates have not changed, which is why it still has 466K views.",
 },
 "EC2, Auto Scaling, and the load balancer in front": {
  "id": "fwfkSxb1T-s", "title": "AWS EC2 Auto Scaling : Step By Step Tutorial ( Part - 10)",
  "channel": "Rahul Wagh", "length": "30:50", "views": "118K",
  "why": "Thirty minutes that builds a launch template, an ASG and a load balancer, then kills an instance to show the replacement. The step by step order is the reason it is worth the length.",
 },
 "S3: objects, prefixes, and the bucket that leaked": {
  "id": "xFzJw6wJ8eY", "title": "Amazon S3 Access Control - IAM Policies, Bucket Policies and ACLs",
  "channel": "Digital Cloud Training", "length": "19:44", "views": "102K",
  "why": "It shows the three access mechanisms side by side and what happens when they disagree, which is exactly the confusion behind a public bucket. Five years old and still the clearest on bucket policy versus IAM policy.",
 },
 "IAM roles and policies: who can do what to which resource": {
  "id": "_ZCTvmaPgao", "title": "AWS IAM Core Concepts You NEED to Know",
  "channel": "Be A Better Dev", "length": "21:40", "views": "358K",
  "why": "Twenty one minutes on users, groups, roles, policies and the evaluation logic, with the console open and the JSON read line by line. The 358K views are why it is the default recommendation.",
 },
 "RDS: what a managed database does and does not manage": {
  "id": "rM_c7K0-tC0", "title": "AWS Relational Database Service RDS Masterclass | AWS RDS Full Course | RDS Zero to Hero | AWS Demo",
  "channel": "Tech With Yeshwanth", "length": "1:32:11", "views": "152K",
  "why": "Ninety minutes, and it covers Multi-AZ, read replicas, snapshots and parameter groups with the console open, which is the full surface a managed database has. Long, and the only one here that shows a failover.",
 },
 "Lambda: the cold start and the design it forces": {
  "id": "BhQh9QZdiKQ", "title": "AWS Lambda Function Execution and Cold Start",
  "channel": "Be A Better Dev", "length": "13:16", "views": "27K",
  "why": "It draws the execution environment lifecycle and then measures a cold start, which is the distinction most tutorials skip by only showing a warm invoke. Small channel at 27K views.",
 },
 "CloudWatch, alarms, and the bill nobody watches": {
  "id": "Yxl7e88cTAQ", "title": "Basics of Amazon CloudWatch and CloudWatch Metrics | AWS Tutorials for Beginners",
  "channel": "Tiny Technical Tutorials", "length": "11:00", "views": "102K",
  "why": "Eleven minutes on metrics, dimensions, dashboards and alarms, which is the vocabulary you need before a bill or an incident makes sense. It does not cover cost, so pair it with the budgets commands on this page.",
 },
}

# the seven standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Messaging: SQS, SNS and EventBridge",
  "body": "Three services, three shapes, and choosing wrongly is a redesign. SQS is a queue: one message, one consumer, polled, with a visibility timeout that hides a message while it is being processed and a dead letter queue for the ones that keep failing. Standard queues are at least once and unordered; FIFO queues give ordering per message group and deduplication, at a lower throughput. SNS is a topic: one publish, many subscribers, push delivery to queues, Lambdas, HTTP endpoints or phones. EventBridge is a bus with rules: publishers put events with a source and detail type, rules match on the event content and route to targets, and the schema registry documents what the events look like. The judgement is about coupling. A queue couples one producer to one consumer group and is the right choice for work. A topic fans out and is the right choice for notification. A bus is for routing between services by content, and it is the right choice when the producer should not know who cares. The classic pattern is a topic fanning into queues, so each consumer has its own buffer and its own retry policy.",
  "code": r'''import json
import boto3

sqs = boto3.client("sqs", region_name="ap-south-1")
sns = boto3.client("sns", region_name="ap-south-1")
events = boto3.client("events", region_name="ap-south-1")

# a queue with a dead letter queue and a redrive policy
dlq = sqs.create_queue(QueueName="orders-dlq")["QueueUrl"]
q = sqs.create_queue(QueueName="orders", Attributes={
    "VisibilityTimeout": "60",
    "RedrivePolicy": json.dumps({"deadLetterTargetArn": sqs.get_queue_attributes(
        QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"],
        "maxReceiveCount": "5"})})["QueueUrl"]

# fan-out: one publish, every subscriber gets its own copy
topic = sns.create_topic(Name="orders-placed")["TopicArn"]
sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=sqs.get_queue_attributes(
    QueueUrl=q, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"])

# content-based routing on a bus, so the producer never names its consumers
events.put_rule(Name="orders-high-value", EventBusName="default",
                EventPattern=json.dumps({"source": ["acme.orders"],
                                         "detail-type": ["order.placed"],
                                         "detail": {"total_minor": [{"numeric": [">", 100000]}]}}),
                Targets=[{"Id": "review", "Arn": q}])

sns.publish(TopicArn=topic, Message=json.dumps({"order_id": "ord_01J8X4", "total_minor": 129900}))''',
  "lang": "python"},
 {"name": "The Well-Architected framework",
  "body": "The framework is six questions asked about a workload: operational excellence, security, reliability, performance efficiency, cost optimisation and sustainability. Each has pillars, each pillar has design principles and best practices, and the useful part is not the document but the review: a team walks its own workload against the questions, records the risks it accepts, and comes back in six months. The output that matters is a short list of high-risk items with an owner, not a score. Two habits make a review worth the afternoon. Bring the architecture diagram and the last three incidents, because the incidents show which pillar is actually weak. And separate the trade-offs explicitly, since almost every improvement moves cost: multi-region raises reliability and spend, caching raises performance and complexity, a managed service lowers operational load and raises the per-unit price. A team that can say which trade-off it chose and why is doing the review properly, and a team that scores itself green on all six has done a checklist.",
  "code": r'''# a review that produces risks and owners, not a score
REVIEW = [
    {"pillar": "reliability", "question": "What happens when the primary AZ fails?",
     "finding": "single-AZ RDS, 40 minute restore from snapshot", "risk": "high",
     "owner": "platform", "action": "multi-AZ instance, RTO 5 min", "due": "2027-01-31"},
    {"pillar": "cost", "question": "What is the cost per request?",
     "finding": "one NAT gateway per AZ, 60 percent of network spend", "risk": "medium",
     "owner": "platform", "action": "VPC endpoints for S3 and DynamoDB", "due": "2027-02-15"},
    {"pillar": "security", "question": "Who can read the customer bucket?",
     "finding": "three roles have s3:* on the account", "risk": "high",
     "owner": "security", "action": "scope to prefix and actions", "due": "2027-01-15"},
]

def summary(review):
    high = [r for r in review if r["risk"] == "high"]
    print(f"{len(review)} findings, {len(high)} high, {len({r['owner'] for r in review})} owners")
    for r in high:
        print(f"  {r['pillar']:12} {r['finding'][:60]:62} -> {r['action']} ({r['owner']})")

summary(REVIEW)''',
  "lang": "python"},
 {"name": "CI/CD pipelines",
  "body": "A pipeline on AWS is a sequence of steps with an artifact between each one: build and test, produce an immutable artifact, deploy to an environment, verify, promote. The specific services matter less than the properties. Credentials come from a role the pipeline assumes, never from a long-lived key in a variable, which is what OIDC federation from GitHub Actions or a CodePipeline service role gives you. The artifact is versioned and immutable, so the thing that reached production can be identified later. The deploy is a strategy, not a copy: rolling with health checks, blue-green with a shift and a rollback, or canary with alarms that trigger the rollback automatically. Environments are separate accounts or at least separate stacks, and production is behind an approval that a person actually reads. The verification step is the one teams skip: a smoke test against the deployed URL and an alarm watch for five minutes, which turns a bad deploy into a two minute incident instead of a two hour one.",
  "code": r'''# GitHub Actions to AWS with OIDC: no stored keys, one role per environment
name: deploy
on: { push: { branches: [main] } }
permissions: { id-token: write, contents: read }

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production            # approvals live here
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::111122223333:role/gh-deploy
          aws-region: ap-south-1
      - run: |
          aws s3 cp dist/ s3://acme-artifacts/${{ github.sha }}/ --recursive
      - name: deploy with a canary and automatic rollback
        run: |
          aws deploy create-deployment \
            --application-name orders --deployment-group-name prod \
            --revision revisionType=S3,s3Location={bucket=acme-artifacts,key=${{ github.sha }}/app.zip,bundleType=zip} \
            --deployment-config-name CodeDeployDefault.ECSLinear10PercentEvery1Minutes
      - name: verify before promoting
        run: |
          for i in $(seq 1 30); do curl -fsS https://api.example.com/healthz && break || sleep 10; done
          aws cloudwatch wait alarm-state-exists --alarm-names orders-5xx''',
  "lang": "yaml"},
 {"name": "Route 53 and CloudFront",
  "body": "Route 53 is DNS with health checks and routing policies: simple, weighted for a canary, latency-based to send a user to the nearest region, failover with a health check on the primary, and geolocation for data residency. Use an alias record for an AWS target rather than a CNAME, because an alias is answered from the zone itself, costs nothing to query and follows the target if its address changes. CloudFront is the cache in front: a distribution has origins, and behaviours that match a path pattern and decide the cache policy, the TTLs, the allowed methods, and whether to forward headers, cookies and query strings. The mistake that costs the most is forwarding everything, because a cache key that includes every header caches nothing and every request goes to the origin. Set the cache key to what actually varies the response, use origin request policies for what the origin needs but the cache should ignore, and invalidate deliberately, since an invalidation is a request to refetch and not a fix for a bad TTL.",
  "code": r'''import boto3

r53 = boto3.client("route53", region_name="us-east-1")
cf = boto3.client("cloudfront", region_name="us-east-1")

# latency routing across two regions, with an alias to the load balancer in each
r53.change_resource_record_sets(HostedZoneId=ZONE_ID, ChangeBatch={"Changes": [{
    "Action": "UPSERT",
    "ResourceRecordSet": {"Name": "api.example.com", "Type": "A",
        "SetIdentifier": "ap-south-1", "Region": "ap-south-1",
        "AliasTarget": {"HostedZoneId": "ZP97RAFLXTNZK", "DNSName": "dualstack.orders-1.elb.amazonaws.com",
                        "EvaluateTargetHealth": True}}}]})

# a cache policy that keys on the query string that matters, not on every header
policy = cf.create_cache_policy(CachePolicyConfig={
    "Name": "api-v1", "DefaultTTL": 60, "MaxTTL": 300, "MinTTL": 0,
    "ParametersInCacheKeyAndForwardedToOrigin": {
        "EnableAcceptEncodingGzip": True,
        "HeadersConfig": {"HeaderBehavior": "none"},              # headers do not vary the cache
        "CookiesConfig": {"CookieBehavior": "none"},
        "QueryStringsConfig": {"QueryStringBehavior": "whitelist",
                               "QueryStrings": {"Quantity": 1, "Items": ["currency"]}}}})["CachePolicy"]

print(policy["Id"], "cache policy created")''',
  "lang": "python"},
 {"name": "The shared responsibility model",
  "body": "AWS secures the cloud; you secure what you put in it. The line moves with the service type, and knowing where it sits for each service is the whole point. On EC2 you own the guest operating system, its patches, its firewall rules and everything above. On RDS you own the schema, the users, the network access and the encryption choice, while AWS patches the engine and the host. On Lambda you own the code, its permissions and its dependencies, and AWS owns the runtime and the host entirely. On S3 you own the bucket policy, the object ACLs and the data, and AWS owns the storage fleet. The failures that make the news are almost always on your side of the line: a public bucket, an over-permissive role, an unpatched instance, a key in a repository. Two practical consequences. Compliance artifacts are shared too, so AWS provides the certifications for the infrastructure and you provide the evidence for your own controls. And the model is why a managed service is not automatically secure: it moves the work, it does not remove it.",
  "code": r'''# where the line sits, written down per service so nobody assumes
RESPONSIBILITY = {
    "ec2":  {"aws": ["hypervisor", "host", "network", "physical"],
             "you": ["guest OS patches", "security groups", "app", "data"]},
    "rds":  {"aws": ["host", "engine patches", "backups infrastructure"],
             "you": ["schema", "db users", "security groups", "encryption choice", "data"]},
    "lambda": {"aws": ["runtime", "host", "scaling"],
               "you": ["code", "dependencies", "execution role", "env config", "data"]},
    "s3":   {"aws": ["storage fleet", "durability"],
             "you": ["bucket policy", "block public access", "encryption choice", "data"]},
}

def audit(service: str, controls: dict) -> list[str]:
    """Which of your side of the line has no evidence attached yet."""
    mine = RESPONSIBILITY[service]["you"]
    return [c for c in mine if not controls.get(c)]

print("gaps on rds:", audit("rds", {"schema": True, "db users": True, "security groups": False,
                                    "encryption choice": True, "data": True}))''',
  "lang": "python"},
 {"name": "Multi-account strategy",
  "body": "One account for everything is the configuration that makes an incident unbounded: one set of limits, one blast radius, one bill nobody can attribute. The usual structure is an organisation with accounts per environment and per workload, grouped into organisational units so a policy can be applied to a group rather than to each account. Three pieces do the work. Service control policies set the ceiling on what any principal in an account can do, including the root user, which is how you forbid a region, block public buckets or require encryption across a whole unit. Central logging collects CloudTrail, VPC flow logs and Config findings into a dedicated account that no workload can write to or delete from, so the evidence survives the incident. And cross-account roles with a trust policy replace shared users: a person or a pipeline assumes a role in the target account, and the access is logged where it happened. A landing zone or Control Tower sets this up; the part that needs judgement is the account boundaries, which should follow ownership and data sensitivity rather than the org chart of the month.",
  "code": r'''# an SCP that holds across an OU, including the root user
import json

DENY = {
    "Version": "2012-10-17",
    "Statement": [
        {"Sid": "NoPublicBuckets", "Effect": "Deny",
         "Action": ["s3:PutBucketPublicAccessBlock", "s3:PutBucketAcl"],
         "Resource": "*",
         "Condition": {"StringEquals": {"s3:x-amz-acl": ["public-read", "public-read-write"]}}},
        {"Sid": "NoLeavingTheRegion", "Effect": "Deny", "Action": "*", "Resource": "*",
         "Condition": {"StringNotEquals": {"aws:RequestedRegion": ["ap-south-1", "us-east-1"]}}},
        {"Sid": "NoDisablingAudit", "Effect": "Deny",
         "Action": ["cloudtrail:StopLogging", "cloudtrail:DeleteTrail", "config:DeleteConfigurationRecorder"],
         "Resource": "*"},
    ],
}

org = boto3.client("organizations", region_name="us-east-1")
policy = org.create_policy(Name="baseline", Type="SERVICE_CONTROL_POLICY",
                           Content=json.dumps(DENY))["Policy"]["PolicyId"]
org.attach_policy(PolicyId=policy, TargetId="ou-abc1-workloads")''',
  "lang": "python"},
 {"name": "Monitoring and tracing (X-Ray)",
  "body": "CloudWatch tells you that a service is slow; X-Ray tells you which hop made it slow. A trace is a request with a trace id, made of segments, one per service, each with subsegments for the calls it made: a database query, an HTTP call, an SNS publish. The id travels in a header, so the trace follows the request across Lambda, API Gateway, ECS and the SDK calls in between, and the service map draws the dependencies with latency and error rates on each edge. Sampling decides the cost: you cannot trace every request at volume, so the default samples a percentage and always keeps the interesting ones, errors and slow requests. Instrument the edges you own, propagate the header, and add annotations for the business keys you will want to filter on, such as customer tier or endpoint, since annotations are indexed and metadata is not. OpenTelemetry is the portable version of the same model, and the choice between it and the native agent is about lock-in rather than capability.",
  "code": r'''from aws_xray_sdk.core import xray_recorder, patch_all

patch_all()          # wraps boto3, requests and the common frameworks

@xray_recorder.capture("charge_card")
def charge_card(order_id: str, amount_minor: int) -> dict:
    sub = xray_recorder.current_subsegment()
    sub.put_annotation("order_id", order_id)          # indexed: usable in filters
    sub.put_metadata("amount", {"minor": amount_minor, "currency": "INR"})  # not indexed

    with xray_recorder.capture("stripe.authorize"):
        result = gateway.authorize(order_id, amount_minor)   # the HTTP call is its own subsegment

    sub.put_annotation("authorized", result["ok"])
    return result

def handler(event, context):
    with xray_recorder.capture("checkout"):
        return charge_card(event["order_id"], event["total_minor"])

# the trace header is what makes one request one trace across services
# X-Amzn-Trace-Id: Root=1-5759e988-bd862e3fe1be46a994272793;Sampled=1''',
  "lang": "python"},
]
