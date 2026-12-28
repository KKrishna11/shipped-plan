# -*- coding: utf-8 -*-
"""Deep page: Amazon EC2."""
from diagrams import chain, steps

PAGE = {
 'title': 'Amazon EC2',
 'standfirst': 'A virtual machine you rent by the second, where the interesting decisions are the network, the disk and what happens when the host dies.',
 'what': {
  'plain': 'EC2 is virtual servers: you choose an instance type (CPU, memory, network), an AMI (the disk image it boots), a subnet and security groups, and AWS runs it on shared or dedicated hardware. You pay while it runs, and storage is billed separately. Instances live in an Availability Zone, so a zone failure takes them with it. The interesting parts are not launching one: they are the network you put it in, how it gets its identity, how it survives a host failure, and how it is replaced without anyone logging in.',
  'picture': 'A team launches an instance, installs the app by hand, and writes down what they did. Six months later the host fails, the instance is gone, and the only record is a shell history on a disk that no longer exists. The fix is not a bigger instance: it is an image built by code, a launch template, and a replacement that needs no human.',
  'aside': 'The mental shift: an instance is disposable. Anything you cannot rebuild from code in minutes is a liability, and the instance is not where state should live.',
 },
 'why': {
  'problem': 'You need a machine with a specific kernel, a specific network position, or a workload a managed service does not cover. You also need it to come back after a hardware failure without a person, and to be reproducible enough that staging and production are the same thing.',
  'before': 'Before cloud instances, this was a physical server in a rack: weeks of lead time, a capital purchase, and a machine that was special because replacing it was hard. The habit of treating a server as a pet came from that, and it survives long after the constraint is gone.',
  'aside': 'What you accept: you own the operating system, the patching, the hardening and the replacement logic. A managed service takes that away and takes control with it; EC2 gives you control and hands back the pager.',
 },
 'concepts': [
  {'name': 'Instance types, families and the ones that matter',
   'body': 'Instance families are named for their workload: general purpose, compute optimised, memory optimised, storage optimised, accelerated. Within a family the size sets vCPU and memory, and the network and disk bandwidth scale with size in steps that are not always obvious. Two details decide real performance: the network baseline versus burst, and whether the volume is EBS-backed with its own IOPS ceiling. Choosing a size from the vCPU count alone is how people end up with a machine that is CPU-idle and network-throttled.',
   'lang': 'bash',
   'code': """# What is actually available, and what it costs in this region
aws ec2 describe-instance-types --filters Name=current-generation,Values=true \\
  --query 'InstanceTypes[].[InstanceType,VCpuInfo.DefaultVCpus,MemoryInfo.SizeInMiB,NetworkInfo.NetworkPerformance]' \\
  --output table

# The two numbers to read before choosing: network performance and EBS baseline
aws ec2 describe-instance-types --instance-types m7g.large \\
  --query 'InstanceTypes[0].{net: NetworkInfo.NetworkPerformance, ebs: EbsInfo.EbsOptimizedInfo}'"""},
  {'name': 'AMIs, user data and immutable images',
   'body': 'An AMI is the boot image: the operating system and everything baked into it. User data is a script that runs once on first boot, and it is the wrong place for anything slow or fragile, because a failure there produces an instance that is running but useless. The pattern that works is an image built by a pipeline (Packer or EC2 Image Builder) with the application installed, and user data limited to the few things that must differ per environment. Booting a generic image and installing at startup makes every launch a race.',
   'lang': 'bash',
   'code': """# Build the image in CI, not on the instance
packer build -var "app_version=$GIT_SHA" image.pkr.hcl

# Launch from it; user data only for the per-environment facts
aws ec2 run-instances --image-id ami-0abc123 --instance-type m7g.large \\
  --iam-instance-profile Name=app-profile \\
  --user-data file://bootstrap.sh \\
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=api}]'"""},
  {'name': 'Security groups, subnets and the network boundary',
   'body': 'A security group is a stateful firewall attached to an instance: rules allow traffic in and the return traffic is automatic. A subnet decides the route table and whether the instance has a public address. The combination is the whole network design for a small system: a public subnet with a load balancer, private subnets for instances, and a security group that references another group rather than a CIDR range so the rule survives an autoscaling group changing IPs. A rule open to 0.0.0.0/0 on port 22 is the most common finding in a security review.',
   'lang': 'bash',
   'code': """# Allow the app port only from the load balancer's security group, not from a CIDR
aws ec2 authorize-security-group-ingress --group-id sg-app \\
  --ip-permissions IpProtocol=tcp,FromPort=8080,ToPort=8080,UserIdGroupPairs=[{GroupId=sg-alb}]

# Never this, on anything that is reachable from the internet
# --ip-permissions IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=0.0.0.0/0}]"""},
  {'name': 'IAM roles and instance profiles, not access keys',
   'body': 'An instance gets AWS credentials from an instance profile: a role attached to the instance, whose temporary credentials are available to anything on the machine. That is far better than a key in a file, and it is still broad, because anything that can reach the metadata service can assume the role. Scope the policy to the actions the instance needs, and on modern instances require IMDSv2 so a request from a proxy or an SSRF bug cannot trivially fetch credentials.',
   'lang': 'bash',
   'code': """# A role with one narrow permission, attached at launch
aws iam create-role --role-name app-s3-read --assume-role-policy-document file://trust.json
aws iam put-role-policy --role-name app-s3-read --policy-name read-bucket \\
  --policy-document file://read-bucket.json

# Require IMDSv2 so a blind SSRF cannot fetch credentials with a simple GET
aws ec2 modify-instance-metadata-options --instance-id i-0abc123 \\
  --http-tokens required --http-endpoint enabled"""},
  {'name': 'EBS volumes, IOPS and what the disk actually does',
   'body': 'An EBS volume is network storage attached to an instance, and it has its own performance ceiling: a size in GB and a provisioned IOPS and throughput figure. A gp3 volume gives a baseline and lets you raise IOPS independently of size, which is the fix for the classic problem of a small volume that cannot do enough small writes. The volume is tied to an Availability Zone, so it cannot be attached to an instance in another zone, and the snapshot is how you move it. Detach and attach is a network operation, so it is not instant.',
   'lang': 'bash',
   'code': """# A small volume with enough IOPS: size and performance are separate on gp3
aws ec2 create-volume --availability-zone ap-south-1a --size 100 --volume-type gp3 \\
  --iops 6000 --throughput 250 --tag-specifications 'ResourceType=volume,Tags=[{Key=Name,Value=data}]'

# What the volume is actually doing, from the guest
sudo apt-get install -y nvme-cli
sudo nvme list
iostat -xz 1        # await and %util are the two numbers that matter"""},
  {'name': 'Instance store, spot and the workloads that fit them',
   'body': 'Instance store is disk physically attached to the host: fast and free with the instance, and gone if the instance stops or the host fails. Spot instances are spare capacity at a discount with a two minute interruption notice, which makes them right for batch work that can checkpoint and wrong for anything a user is waiting on. Both are ways to trade durability for cost, and both require the workload to be designed for losing its machine rather than to be told not to.',
   'lang': 'bash',
   'code': """# Spot with a capacity-optimised allocation, for a batch job that checkpoints
aws ec2 run-instances --image-id ami-0abc123 --instance-type c7g.xlarge \\
  --instance-market-options '{"MarketType":"spot","SpotOptions":{"SpotInstanceType":"one-time","InstanceInterruptionBehavior":"terminate"}}' \\
  --count 10

# The interruption notice arrives on the metadata service, two minutes ahead
TOKEN=$(curl -sX PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/spot/instance-action"""},
  {'name': 'Launch templates, autoscaling and replacement',
   'body': 'An autoscaling group keeps a number of instances running from a launch template: the AMI, the instance type, the subnets, the security groups and the user data. It replaces instances that fail a health check, which is what makes the fleet self-healing, and it can spread across Availability Zones so a zone failure does not take everything. The launch template is versioned, so a change is a new version and an instance refresh rather than an edit that affects nothing. Without a health check that actually reflects the application, the group happily replaces healthy instances and keeps unhealthy ones.',
   'lang': 'bash',
   'code': """aws autoscaling create-launch-template-version --launch-template-name app \\
  --source-version '$Latest' --launch-template-data '{"ImageId":"ami-0def456"}'

aws autoscaling update-auto-scaling-group --auto-scaling-group-name app-asg \\
  --launch-template 'LaunchTemplateName=app,Version=$Latest'

# Roll the fleet onto the new version, a batch at a time
aws autoscaling start-instance-refresh --auto-scaling-group-name app-asg \\
  --preferences '{"MinHealthyPercentage":90,"InstanceWarmup":120}'"""},
  {'name': 'Getting a shell without SSH, and watching the right metrics',
   'body': 'The modern answer to SSH is SSM Session Manager: no open port, no key pair, an audited session and an IAM policy that decides who can open one. It needs the SSM agent and an instance profile with the right permissions, and it removes the bastion host entirely. For monitoring, the metrics that matter are the ones the guest reports (memory, disk, application latency) through the CloudWatch agent, because the hypervisor metrics cannot see inside the operating system. An instance that is CPU-idle and timing out is invisible without them.',
   'lang': 'bash',
   'code': """# A shell with no inbound port and no key pair
aws ssm start-session --target i-0abc123

# The CloudWatch agent is what reports memory and disk, not the hypervisor
sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \\
  -a fetch-config -m ec2 -s -c file:/opt/aws/amazon-cloudwatch-agent/etc/config.json

# Alarms worth having: status check failures, and the guest metrics the agent sends
aws cloudwatch put-metric-alarm --alarm-name app-status-check \\
  --namespace AWS/EC2 --metric-name StatusCheckFailed --statistic Maximum \\
  --period 60 --evaluation-periods 2 --threshold 1 \\
  --comparison-operator GreaterThanOrEqualToThreshold \\
  --dimensions Name=InstanceId,Value=i-0abc123 --alarm-actions arn:aws:sns:ap-south-1:123:ops"""},
 ],
 'worked': [
  {'title': 'Replacing a hand-built server with an image and a template',
   'problem': 'A production API runs on one instance that was configured by hand over six months. The host fails, and rebuilding it takes a day of archaeology through shell history.',
   'steps': [
    {'text': 'Write the build as code and produce an AMI in CI.',
     'code': """packer build -var "app_version=$GIT_SHA" image.pkr.hcl"""},
    {'text': 'Put the environment-specific facts in user data, not in the image.',
     'code': """#!/bin/bash
echo "ENV=production" > /etc/app/env; systemctl restart app"""},
    {'text': 'Launch from a template in an autoscaling group across two zones.',
     'code': """aws autoscaling create-auto-scaling-group --auto-scaling-group-name app-asg \\
  --launch-template LaunchTemplateName=app --min-size 2 --max-size 4 \\
  --vpc-zone-identifier "subnet-a,subnet-b" --health-check-type ELB"""},
    {'text': 'Kill an instance and watch the group replace it without a person.',
     'code': """aws ec2 terminate-instances --instance-ids i-0abc123
aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names app-asg"""}],
   'final': 'A machine that can be rebuilt in minutes from code, in two zones, replacing itself. The instance stopped being special, which is the whole point.'},
  {'title': 'A volume that was fast enough until it was not',
   'problem': 'A database on a 100 GB gp2 volume was fine until write volume grew, then latency tripled. CPU was at 30 percent and the network was idle.',
   'steps': [
    {'text': 'Check the volume metrics, not the instance metrics.',
     'code': """aws cloudwatch get-metric-statistics --namespace AWS/EBS --metric-name VolumeQueueLength \\
  --dimensions Name=VolumeId,Value=vol-0abc --period 60 --statistics Average"""},
    {'text': 'Recognise the ceiling: gp2 ties IOPS to size.',
     'code': """-- 100 GB gp2 = 300 baseline IOPS, burstable, and the burst ran out"""},
    {'text': 'Move to gp3 and provision IOPS independently of size.',
     'code': """aws ec2 modify-volume --volume-id vol-0abc --volume-type gp3 --iops 6000 --throughput 250"""},
    {'text': 'Confirm from the guest that await and %util came down.',
     'code': """iostat -xz 1"""}],
   'final': 'The volume was the bottleneck, and the fix was a volume type whose performance is a setting rather than a function of size. The instance never needed to be bigger.'},
  {'title': 'Spot instances for a batch job that checkpoints',
   'problem': 'A nightly batch takes four hours on one instance and the bill is dominated by it. Spot would cut the cost by two thirds, but the job has to survive an interruption.',
   'steps': [
    {'text': 'Make the job checkpoint its progress so a restart continues rather than repeats.',
     'code': """-- write the last processed offset to S3 every 1000 records"""},
    {'text': 'Run on spot with a capacity-optimised allocation.',
     'code': """--instance-market-options '{"MarketType":"spot","SpotOptions":{"SpotInstanceType":"one-time"}}'"""},
    {'text': 'Handle the two minute notice by checkpointing and exiting cleanly.',
     'code': """curl -s -H "X-aws-ec2-metadata-token: $TOKEN" \\
  http://169.254.169.254/latest/meta-data/spot/instance-action"""},
    {'text': 'Prove it: interrupt an instance mid-run and check the job resumed from the checkpoint.',
     'code': """-- processed range continues from the stored offset"""}],
   'final': 'Spot is a discount for accepting interruption, and a checkpoint is what turns that from a risk into a retry. The job now costs a third and finishes in the same window.'},
  {'title': 'Closing the SSH port without losing access',
   'problem': 'Instances in private subnets are reached through a bastion with port 22 open to the office range. A security review flags it, and the office range changes every few weeks anyway.',
   'steps': [
    {'text': 'Attach a role with SSM permissions to the instance profile.',
     'code': """aws iam attach-role-policy --role-name app-role \\
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"""},
    {'text': 'Remove the inbound rule and the bastion.',
     'code': """aws ec2 revoke-security-group-ingress --group-id sg-bastion \\
  --protocol tcp --port 22 --cidr 203.0.113.0/24"""},
    {'text': 'Connect through a session instead.',
     'code': """aws ssm start-session --target i-0abc123"""},
    {'text': 'Confirm no instance has port 22 open from the internet.',
     'code': """aws ec2 describe-security-groups --query 'SecurityGroups[?IpPermissions[?FromPort==`22`]]'"""}],
   'final': 'No open port, no key pair, and every session is logged in CloudTrail with an IAM identity behind it. The access got better and the attack surface got smaller.'},
 ],
 'mistakes': [
  {'title': 'Installing the application at boot',
   'wrong': """user-data: git clone ... && pip install ... && start""",
   'right': """an AMI built in CI, with user data only for per-environment facts""",
   'why': 'Boot-time installs make every launch a race against a package registry, and a failure leaves an instance that is running and useless. You catch it as instances that pass the health check late or intermittently, with no application logs at all.'},
  {'title': 'Port 22 open to the world',
   'wrong': """--ip-permissions IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=0.0.0.0/0}]""",
   'right': """SSM Session Manager, with no inbound rule at all""",
   'why': 'An open SSH port is scanned within minutes and is the first finding in every review. You catch it with a scheduled query for security groups with 22 or 3389 open to 0.0.0.0/0, which is a five line check worth automating.'},
  {'title': 'Access keys on the instance',
   'wrong': """export AWS_ACCESS_KEY_ID=AKIA... in a profile file""",
   'right': """an instance profile role, scoped to the actions the app needs""",
   'why': 'Keys on disk leak through backups, logs and image snapshots, and they never expire. You catch it by grepping AMIs and repositories for key patterns, and by looking for long-lived keys in IAM at all.'},
  {'title': 'Sizing from vCPUs alone',
   'wrong': """--instance-type t3.small for a network-heavy service""",
   'right': """check network baseline and EBS throughput for the size""",
   'why': 'Small sizes have burst network and modest EBS ceilings, so a CPU-idle instance can be network-throttled and look like an application problem. You catch it by comparing throughput against the documented baseline for the type, not against the instance CPU graph.'},
  {'title': 'An autoscaling group with no real health check',
   'wrong': """--health-check-type EC2   # only knows if the machine is running""",
   'right': """--health-check-type ELB, so a failing app is replaced""",
   'why': 'An EC2 health check cannot see that the application is broken, so the group keeps a broken instance and replaces healthy ones when they restart. You catch it during an incident where every instance is running and none is serving.'},
 ],
 'interview': [
  {'q': 'What makes an instance disposable?',
   'a': 'That everything it needs is in code: an AMI built by a pipeline, configuration from user data or a parameter store, state in a database or object storage rather than on the local disk, and a launch template an autoscaling group can use to replace it. If rebuilding takes a person and a runbook, the instance is a pet and the next failure is an incident.'},
  {'q': 'How does an instance get AWS credentials?',
   'a': 'From an instance profile: a role attached to the instance, with temporary credentials served by the instance metadata service. It removes long-lived keys from disk, and it is still broad, so the policy should list the actions the instance needs. Requiring IMDSv2 stops a simple server-side request forgery from fetching those credentials with a plain GET.'},
  {'q': 'A service is slow and CPU is at 30 percent. Where do you look?',
   'a': 'At the ceilings that are not CPU: the EBS volume IOPS and throughput, the network baseline for the instance size, and the guest metrics that the hypervisor cannot see, like memory pressure and swap. Then the application itself. A CPU-idle instance that is slow is usually waiting on a disk or a network limit, and the fix is a volume type or a larger size, not more application tuning.'},
  {'q': 'When would you use spot instances?',
   'a': 'For work that can be interrupted and resumed: batch jobs, rendering, CI runners, stateless workers behind a queue. Never for something a user is waiting on. The workload has to checkpoint and handle the two minute interruption notice, and the fleet should be diversified across instance types so a capacity squeeze does not take all of it.'},
  {'q': 'How do you roll out a new AMI without downtime?',
   'a': 'A new launch template version, then an instance refresh with a minimum healthy percentage, so the group replaces instances in batches and waits for them to pass health checks. The application has to tolerate mixed versions during the roll, which usually means backward-compatible database changes and no assumptions about the peer version.'},
  {'q': 'What is the difference between a security group and a network ACL?',
   'a': 'A security group is stateful, attached to an instance, allow-only, and return traffic is automatic. A network ACL is stateless, attached to a subnet, and supports deny rules, so you have to allow both directions explicitly. In practice the security group is the boundary you design, and the ACL is a coarse subnet-level guard.'},
  {'q': 'How do you move a volume to another Availability Zone?',
   'a': 'Snapshot it and create the new volume in the target zone from the snapshot. A volume is bound to one zone, so it cannot be attached across zones, and the snapshot is also the backup mechanism. For a database this means a stop, a snapshot, and a start on the other side, which is why multi-zone designs usually replicate at the application or database level instead.'},
  {'q': 'What monitoring does EC2 give you out of the box, and what does it miss?',
   'a': 'Hypervisor metrics: CPU, network, disk operations, status checks. It misses everything inside the operating system, which is where memory, disk space and application latency live. The CloudWatch agent fills that gap, and without it an instance that is out of memory or has a full disk looks idle from the outside.'},
  {'q': 'How would you give a developer access to a private instance?',
   'a': 'SSM Session Manager: an instance profile with the SSM permissions, no inbound rules, and an IAM policy that says who may start a session. Sessions are logged and there is no key to distribute. A bastion with a restricted CIDR is the older answer and it still needs patching, a key and a rule change every time someone moves.'},
  {'q': 'When is EC2 the wrong choice?',
   'a': 'When a managed service already does the job: a container platform for services, Lambda for event handlers, RDS for a database you do not want to patch at 2am. EC2 is right when you need control of the kernel, a specific network position, a licensed product, or a workload whose shape does not fit a managed runtime. The cost is that you own the operating system and the pager for it.'},
 ],
 'practice': [
  {'task': 'Design the launch path for a stateless API that must survive an AZ failure.',
   'good': 'An AMI built in CI, a launch template with the instance type, security group and instance profile, an autoscaling group across two or three subnets with ELB health checks and a minimum of two instances, and a target group the load balancer health checks. User data carries only the environment name. Then the test is terminating an instance and a zone-level exercise, not a diagram.'},
  {'task': 'A batch job on one instance takes four hours and costs the most in your bill. Reduce it.',
   'good': 'Check whether it is CPU or IO bound before changing the instance type, then split it into shards that run in parallel on spot with checkpointing, a queue of work items and idempotent output writes. Spot with a diversified instance type list plus a checkpoint makes the interruption a retry, and the parallel shards turn four hours into one.'},
  {'task': 'A security review says no SSH. What do you change?',
   'good': 'Attach the SSM core policy to the instance role, remove the inbound 22 rule and the bastion, and give developers an IAM policy for start-session with a condition on the instance tag. Then verify with a scheduled check that no security group allows 22 or 3389 from 0.0.0.0/0, so the rule cannot come back quietly.'},
 ],
 'next': [
  ['AWS S3', '/#/skill/s3'],
  ['AWS Lambda', '/#/skill/lambda'],
  ['AWS VPC', '/#/skill/vpc'],
  ['AWS IAM', '/#/skill/iam'],
 ],
}

COMPANY = [
 {'title': 'The server that took a day to rebuild',
  'context': 'A payments API ran on a single large instance configured over eight months by whoever was on call. It had a cron job, three hand-edited config files, a patched library nobody could name, and a disk with the only copy of an encryption key. The host failed on a Tuesday, and rebuilding it took a full day of archaeology.',
  'flow': [
   {'step': 'The machine was the deployment: nothing could rebuild it.',
    'code': """-- config edited in place, no image, no template, no autoscaling group"""},
   {'step': 'The key existed only on that disk, so a restore was the only path.',
    'code': """-- no snapshot, no secret in a secret store"""},
   {'step': 'The fix was an image built in CI and secrets moved out of the instance.',
    'code': """packer build image.pkr.hcl; aws secretsmanager get-secret-value ..."""},
   {'step': 'The fleet became an autoscaling group across two zones that replaces itself.',
    'code': """--terminate an instance: a new one is running in four minutes"""}],
  'failures': [
   {'what': 'Configuration lived only on the instance.',
    'why': 'A machine that cannot be rebuilt from code is a single point of failure with a long recovery time, and the recovery time is discovered during an incident.',
    'fix': 'Build an AMI in CI, keep configuration in user data or a parameter store, and prove the rebuild by terminating an instance on purpose.'},
   {'what': 'A secret was stored on the disk.',
    'why': 'Anything on the disk ends up in snapshots and backups, and the only copy of a key on one instance makes that instance unrecoverable by design.',
    'fix': 'Secrets in a managed secret store, fetched at boot with an instance role, and rotated without touching the machine.'},
   {'what': 'One instance, one zone, no replacement.',
    'why': 'A single instance has the availability of its host and its zone, and no process to bring it back, so a hardware failure becomes an outage measured in hours.',
    'fix': 'An autoscaling group with a minimum of two instances across zones and an ELB health check, so replacement is automatic.'}],
  'question': 'If this instance disappeared right now, how long until a replacement is serving traffic, and who would do it?'},
 {'title': 'The volume that ran out of burst',
  'context': 'A write-heavy service on a 200 GB gp2 volume was fast for months and then slow every afternoon. CPU sat at 25 percent, the network was idle, and the team spent a week tuning the application before someone looked at the EBS metrics.',
  'flow': [
   {'step': 'gp2 performance is tied to size, and the burst credits ran out under sustained load.',
    'code': """-- 200 GB gp2 = 600 baseline IOPS, bursting to 3000 until credits deplete"""},
   {'step': 'VolumeQueueLength climbed while the instance looked idle.',
    'code': """aws cloudwatch get-metric-statistics --namespace AWS/EBS --metric-name VolumeQueueLength ..."""},
   {'step': 'The fix moved to gp3 with IOPS provisioned independently of size.',
    'code': """aws ec2 modify-volume --volume-id vol-0abc --volume-type gp3 --iops 6000"""},
   {'step': 'The guest confirmed it: await and %util fell within minutes.',
    'code': """iostat -xz 1"""}],
  'failures': [
   {'what': 'The instance was blamed because it was the thing they could see.',
    'why': 'Instance-level CPU and network metrics were healthy, so the bottleneck was invisible until someone looked at the volume, which is a separate service with its own metrics.',
    'fix': 'Watch VolumeQueueLength and the guest iostat alongside the instance metrics, and treat a CPU-idle slow service as a storage or network question.'},
   {'what': 'The volume type was chosen once and never revisited.',
    'why': 'gp2 ties IOPS to size and relies on burst credits, so a workload that grows into sustained load hits a ceiling that was never part of the sizing conversation.',
    'fix': 'Use gp3 where IOPS and throughput are settings, and set them from the measured demand rather than the volume size.'},
   {'what': 'The fix was assumed rather than measured.',
    'why': 'A volume change is easy to make and easy to declare successful without checking the guest, and the metric that proves it is await and util inside the operating system.',
    'fix': 'Record the before and after from iostat, and keep the graph with the change.'}],
  'question': 'Which of your instances are CPU-idle and slow, and what is the volume doing when that happens?'},
]

PROJECTS = [
 {'title': 'An instance you can rebuild in minutes',
  'brief': 'Build an AMI with Packer, launch it from a template into an autoscaling group across two subnets, then terminate an instance and show the group replacing it with no manual step.',
  'time': 'A weekend',
  'stack': 'AWS EC2, Packer, autoscaling, a small web app',
  'steps': [
   {'text': 'Bake the application into an image in CI.',
    'code': """packer build -var "app_version=$GIT_SHA" image.pkr.hcl"""},
   {'text': 'Create a launch template with the profile and security group, not a key pair.',
    'code': """--iam-instance-profile Name=app-profile --security-group-ids sg-app"""},
   {'text': 'Run an autoscaling group across two subnets with ELB health checks.',
    'code': """--health-check-type ELB --min-size 2 --vpc-zone-identifier "subnet-a,subnet-b\""""},
   {'text': 'Terminate an instance and time the replacement.',
    'code': """aws ec2 terminate-instances --instance-ids i-0abc123"""}],
  'done': ['A rebuild that needs no human.', 'Two instances in different zones.', 'A health check that reflects the application, not just the machine.', 'A measured replacement time you can quote.'],
  'learn': 'An instance is disposable when its image, its configuration and its secrets all come from somewhere else.'},
 {'title': 'Find and fix a storage ceiling',
  'brief': 'Put a write-heavy load on a small volume, watch the queue length climb while CPU stays low, then change the volume type and prove the difference from inside the guest.',
  'time': 'An evening',
  'stack': 'EC2, EBS, fio, iostat, CloudWatch',
  'steps': [
   {'text': 'Generate a sustained write load and record iostat before the change.',
    'code': """fio --name=w --rw=randwrite --size=4G --bs=4k --iodepth=32 --runtime=120"""},
   {'text': 'Look at the EBS metrics, not the instance metrics.',
    'code': """VolumeQueueLength, VolumeWriteOps over the same window"""},
   {'text': 'Change the volume type and IOPS.',
    'code': """aws ec2 modify-volume --volume-id vol-0abc --volume-type gp3 --iops 6000"""},
   {'text': 'Re-run the same load and compare await and %util.',
    'code': """iostat -xz 1"""}],
  'done': ['A before and after from the guest.', 'The EBS metric that showed the problem.', 'A volume whose IOPS came from a measurement.', 'A note on why a bigger instance would not have helped.'],
  'learn': 'Storage has its own ceiling, and it is invisible from the instance metrics everyone looks at first.'},
 {'title': 'Close SSH and keep the access',
  'brief': 'Remove the bastion and the port 22 rule, move to SSM Session Manager with an IAM policy per team, and add a scheduled check that no group reopens the port.',
  'time': 'An evening',
  'stack': 'EC2, IAM, SSM, a scheduled Lambda or cron check',
  'steps': [
   {'text': 'Attach the SSM policy to the instance role and confirm the agent is running.',
    'code': """aws ssm describe-instance-information"""},
   {'text': 'Open a session with no inbound rule at all.',
    'code': """aws ssm start-session --target i-0abc123"""},
   {'text': 'Remove the bastion and the 22 rule.',
    'code': """aws ec2 revoke-security-group-ingress --group-id sg-bastion --protocol tcp --port 22 --cidr 203.0.113.0/24"""},
   {'text': 'Add the check that would catch a regression.',
    'code': """aws ec2 describe-security-groups --query 'SecurityGroups[?IpPermissions[?FromPort==`22`]]'"""}],
  'done': ['Sessions working with no open port.', 'An IAM policy that says who can start a session.', 'The bastion deleted.', 'A scheduled check that fails loudly if port 22 reopens.'],
  'learn': 'Access and attack surface are not the same thing: a session with an identity behind it is both safer and more auditable than a key on a port.'},
]

INTERVIEW_KINDS = ["fundamentals", "system design", "practical", "system design", "practical",
                   "system design", "practical", "practical", "practical", "system design"]

DIAGRAMS = {"concept": {
  'Instance types, families and the ones that matter': {
   'svg': chain([
    {'t': 'Pick a family', 's': 'general, compute, memory, storage', 'f': 'fails here: a family chosen by habit rather than by the workload'},
    {'t': 'Pick a size', 's': 'vCPU, memory, network baseline', 'f': 'fails here: a size that is network-throttled while CPU is idle'},
    {'t': 'Check the ceilings', 's': 'EBS IOPS and throughput', 'f': 'fails here: a volume limit that looks like an application problem'},
    {'t': 'Run the workload', 's': 'and measure inside the guest', 'f': 'fails here: hypervisor metrics that cannot see memory or disk space'},
    {'t': 'Resize or redesign', 's': 'with the number that was short', 'f': 'fails here: a bigger instance for a problem a volume type would fix'},
   ]),
   'caption': 'How an instance type is chosen, and the five places the sizing goes wrong.',
   'steps': steps(
    ('Pick a family', 'matches the workload shape to CPU, memory or IO', 'a candidate family', 'choosing by habit hides the real constraint: the workload tells you which resource runs out first'),
    ('Pick a size', 'sets vCPU, memory and the network baseline', 'a machine with ceilings', 'a small size has burst network, so a CPU-idle instance can be throttled on throughput: compare against the documented baseline'),
    ('Check the ceilings', 'reads EBS IOPS and throughput for the type', 'a storage budget', 'a volume limit looks like an application problem: iostat and VolumeQueueLength are what separate them'),
    ('Run the workload', 'produces metrics the hypervisor cannot see', 'guest numbers for memory and disk', 'without the CloudWatch agent an out-of-memory instance looks idle: install it before the incident'),
    ('Resize or redesign', 'fixes the resource that was actually short', 'a larger size or a different volume', 'a bigger instance for a volume problem costs more and changes nothing: resize after the measurement')),
  },
  'Launch templates, autoscaling and replacement': {
   'svg': chain([
    {'t': 'Build the image', 's': 'in CI, versioned', 'f': 'fails here: an image built by hand once and never rebuilt'},
    {'t': 'Publish a template', 's': 'AMI, type, subnets, profile', 'f': 'fails here: a template with a key pair and no instance profile'},
    {'t': 'The group launches', 's': 'across zones, at a minimum size', 'f': 'fails here: one zone, so a zone failure takes the fleet'},
    {'t': 'Health checks run', 's': 'ELB, not just the machine', 'f': 'fails here: an EC2 check that cannot see a broken app'},
    {'t': 'An instance dies', 's': 'and is replaced automatically', 'f': 'fails here: no warm-up, so a new instance fails its first check'},
   ]),
   'caption': 'From an image to a self-healing fleet, and the five settings that decide whether it heals.',
   'steps': steps(
    ('Build the image', 'bakes the application into an AMI', 'a versioned image', 'a hand-built image cannot be rebuilt: the pipeline is what makes replacement possible at all'),
    ('Publish a template', 'captures AMI, type, subnets, profile and user data', 'a versioned launch template', 'a key pair and no instance profile means keys on disk: use a role and SSM for access'),
    ('The group launches', 'keeps a minimum running across zones', 'instances in more than one AZ', 'one zone means a zone failure takes everything: spread subnets and set a minimum of two'),
    ('Health checks run', 'ELB checks the application, not the host', 'replacement decisions', 'an EC2 health check keeps a broken app and replaces a healthy restart: use the load balancer check'),
    ('An instance dies', 'is replaced by the group', 'a new instance, automatically', 'no warm-up means the new instance fails its first checks and gets replaced again: set the warm-up to the boot time')),
  },
}}

VIDEOS = {
 'Instance types, families and the ones that matter': {'id': '4gQ5SOfBUm4', 'title': 'AWS EC2 Instance types Explained | AWS SAA C03', 'channel': 'Cloud Champ', 'length': '8:51', 'views': '19,037 views', 'why': 'Walks the families by letter and says what each one is for, which is the only part of the catalogue worth memorising.'},
 'AMIs, user data and immutable images': {'id': 'njY4DGnKgyw', 'title': 'Amazon EC2 User Data Tutorial', 'channel': 'Stephane Maarek', 'length': '5:37', 'views': '53,446 views', 'why': 'Short and precise on user data: what runs, as whom, when, and how to read the log when it silently fails.'},
 'Security groups, subnets and the network boundary': {'id': 'uYDT2SsHImQ', 'title': 'AWS Security Groups Simply Explained: A Step-by-Step Tutorial for Beginners', 'channel': 'Tiny Technical Tutorials', 'length': '7:56', 'views': '38,275 views', 'why': 'Shows stateful rules in the console and why an outbound rule is the one people forget. Subnets get a mention, VPC covers them properly.'},
 'IAM roles and instance profiles, not access keys': {'id': '2m4_AdKbSY4', 'title': 'Create IAM Role and Attach it to the EC2 Instance', 'channel': 'Tech With Otabek', 'length': '3:46', 'views': '14,411 views', 'why': 'The four-minute version of the right answer: create the role, attach it, and stop putting keys on the box.'},
 'EBS volumes, IOPS and what the disk actually does': {'id': 'PRdShBP3adA', 'title': 'AWS EBS Volume Types Explained | gp2 vs gp3 vs io1 vs io2 | SSD Storage in AWS', 'channel': 'CloudFolks HUB English', 'length': '9:54', 'views': '252 views', 'why': 'A small channel, and the best free comparison of the volume types I found. The IOPS and throughput numbers are the part to take notes on.'},
 'Instance store, spot and the workloads that fit them': {'id': 'QA38h8zeFB4', 'title': 'Amazon EBS vs. Instance Store - Your Ultimate Guide!', 'channel': 'Cloud Vikings', 'length': '19:37', 'views': '2,908 views', 'why': 'Covers the durability difference properly, which is the whole decision. Spot interruptions are covered in the autoscaling video next door.'},
 'Launch templates, autoscaling and replacement': {'id': 'km1EgYWKNf4', 'title': 'EC2 Auto Scaling, launch configurations and templates', 'channel': 'Digital Cloud Training', 'length': '9:49', 'views': '22,923 views', 'why': 'Shows a template and a group end to end, including why replacement rather than repair is the model.'},
 'Getting a shell without SSH, and watching the right metrics': {'id': 'f5daHmVGyC8', 'title': 'How to connect to an EC2 instance without a key pair / Access EC2 with the AWS SSM Session Manager', 'channel': 'Dennis Traub', 'length': '4:10', 'views': '15,218 views', 'why': 'Session Manager set up in four minutes, which removes the key pair, the open port and the bastion in one change.'},
}
