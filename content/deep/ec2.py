# -*- coding: utf-8 -*-
"""Deep page: Amazon EC2."""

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
     {
      'name': 'Instance types, families and the ones that matter',
      'body': 'Instance families are named for their workload: general purpose, compute optimised, memory optimised, storage optimised, accelerated. Within a family the size sets vCPU and memory, and the network and disk bandwidth scale with size in steps that are not always obvious. Two details decide real performance: the network baseline versus burst, and whether the volume is EBS-backed with its own IOPS ceiling. Worked example: a `t3.small` has a network baseline of a fraction of a gigabit and bursts above it, so an instance that is CPU-idle at 15 percent can still be network-throttled and show slow responses with no CPU signal; moving to `m6i.large` raises the baseline and the symptom disappears. The same trap exists on disk: an instance type caps the EBS bandwidth, so a volume provisioned for 16,000 IOPS delivers less than that on a small instance. Choosing a size from the vCPU count alone is how people end up with a machine that is CPU-idle and network-throttled. The mistake is scaling the instance up to fix latency without checking which of the three ceilings, CPU, network or EBS, the workload is actually hitting.',
      'lang': 'bash',
      'code': r"""# What is actually available, and what it costs in this region
aws ec2 describe-instance-types --filters Name=current-generation,Values=true \
  --query 'InstanceTypes[].[InstanceType,VCpuInfo.DefaultVCpus,MemoryInfo.SizeInMiB,NetworkInfo.NetworkPerformance]' \
  --output table

# The two numbers to read before choosing: network performance and EBS baseline
aws ec2 describe-instance-types --instance-types m7g.large \
  --query 'InstanceTypes[0].{net: NetworkInfo.NetworkPerformance, ebs: EbsInfo.EbsOptimizedInfo}'""",
     },
     {
      'name': 'AMIs, user data and immutable images',
      'body': 'An AMI is the boot image: the operating system and everything baked into it. User data is a script that runs once on first boot, and it is the wrong place for anything slow or fragile, because a failure there produces an instance that is running but useless. The pattern that works is an image built by a pipeline (Packer or EC2 Image Builder) with the application installed, and user data limited to the few things that must differ per environment. Worked example: an instance that installs a 400 MB package set at boot takes four minutes to become useful and fails entirely when the package mirror is slow, and an autoscaling group that adds capacity during a spike is adding instances that are useless for four minutes; the same application baked into an AMI boots in 30 seconds and the user data only writes a config file with the environment name. Booting a generic image and installing at startup makes every launch a race. The mistake is a user data script that runs a package manager and does not fail the instance when it errors, so the group reports healthy instances that never installed the application.',
      'lang': 'bash',
      'code': r"""# Build the image in CI, not on the instance
packer build -var "app_version=$GIT_SHA" image.pkr.hcl

# Launch from it; user data only for the per-environment facts
aws ec2 run-instances --image-id ami-0abc123 --instance-type m7g.large \
  --iam-instance-profile Name=app-profile \
  --user-data file://bootstrap.sh \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=api}]'""",
     },
     {
      'name': 'Security groups, subnets and the network boundary',
      'body': "A security group is a stateful firewall attached to an instance: rules allow traffic in and the return traffic is automatic. A subnet decides the route table and whether the instance has a public address. The combination is the whole network design for a small system: a public subnet with a load balancer, private subnets for instances, and a security group that references another group rather than a CIDR range so the rule survives an autoscaling group changing IPs. Worked example: an application group that allows 5432 only from the database group's id keeps working when the database is replaced, while a rule allowing 5432 from 10.0.1.0/24 breaks the moment the database moves subnet or the range is reused by something else. A rule open to 0.0.0.0/0 on port 22 is the most common finding in a security review, and it is a finding even when the key pair is strong. The mistakes are a private subnet with a route to an internet gateway, which makes it public in effect, and a default security group that allows all traffic between its members, which quietly becomes the path between services nobody meant to connect.",
      'lang': 'bash',
      'code': r'''# Allow the app port only from the load balancer's security group, not from a CIDR
aws ec2 authorize-security-group-ingress --group-id sg-app \
  --ip-permissions IpProtocol=tcp,FromPort=8080,ToPort=8080,UserIdGroupPairs=[{GroupId=sg-alb}]

# Never this, on anything that is reachable from the internet
# --ip-permissions IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=0.0.0.0/0}]''',
     },
     {
      'name': 'IAM roles and instance profiles, not access keys',
      'body': 'An instance gets AWS credentials from an instance profile: a role attached to the instance, whose temporary credentials are available to anything on the machine. That is far better than a key in a file, and it is still broad, because anything that can reach the metadata service can assume the role. Scope the policy to the actions the instance needs, and on modern instances require IMDSv2 so a request from a proxy or an SSRF bug cannot trivially fetch credentials. Worked example: an instance that can read one S3 prefix and write one queue is a policy with two statements; the same instance with `s3:*` is a credential that turns an SSRF into a data breach, which is exactly the shape of the well-known incidents where a request to 169.254.169.254 returned a token. IMDSv2 requires a PUT to get a session token before the GET, which a naive SSRF cannot do. The mistakes are a shared role across services, so a compromise of the least important one grants everything, and a role policy that grows by copy-paste until it is administrator access with extra steps.',
      'lang': 'bash',
      'code': r'''# A role with one narrow permission, attached at launch
aws iam create-role --role-name app-s3-read --assume-role-policy-document file://trust.json
aws iam put-role-policy --role-name app-s3-read --policy-name read-bucket \
  --policy-document file://read-bucket.json

# Require IMDSv2 so a blind SSRF cannot fetch credentials with a simple GET
aws ec2 modify-instance-metadata-options --instance-id i-0abc123 \
  --http-tokens required --http-endpoint enabled''',
     },
     {
      'name': 'EBS volumes, IOPS and what the disk actually does',
      'body': 'An EBS volume is network storage attached to an instance, and it has its own performance ceiling: a size in GB and a provisioned IOPS and throughput figure. A gp3 volume gives a baseline and lets you raise IOPS independently of size, which is the fix for the classic problem of a small volume that cannot do enough small writes. Worked example: a 100 GB gp2 volume gets 300 IOPS, which is 300 small random reads a second, and a database that needs 3,000 stalls on it while the instance sits at low CPU; the same 100 GB as gp3 with 3,000 provisioned IOPS costs about the same as the larger volume you would have bought to get the IOPS, without the wasted capacity. The volume is tied to an Availability Zone, so it cannot be attached to an instance in another zone, and the snapshot is how you move it. Detach and attach is a network operation, so it is not instant. The mistake is sizing for capacity when the workload is IOPS-bound, and the related one is a burst-balance volume that runs out of credit at exactly the traffic peak.',
      'lang': 'bash',
      'code': r'''# A small volume with enough IOPS: size and performance are separate on gp3
aws ec2 create-volume --availability-zone ap-south-1a --size 100 --volume-type gp3 \
  --iops 6000 --throughput 250 --tag-specifications 'ResourceType=volume,Tags=[{Key=Name,Value=data}]'

# What the volume is actually doing, from the guest
sudo apt-get install -y nvme-cli
sudo nvme list
iostat -xz 1        # await and %util are the two numbers that matter''',
     },
     {
      'name': 'Instance store, spot and the workloads that fit them',
      'body': "Instance store is disk physically attached to the host: fast and free with the instance, and gone if the instance stops or the host fails. Spot instances are spare capacity at a discount with a two minute interruption notice, which makes them right for batch work that can checkpoint and wrong for anything a user is waiting on. Both are ways to trade durability for cost, and both require the workload to be designed for losing its machine rather than to be told not to. Worked example: a video transcode fleet on spot with a checkpoint per chunk loses a two minute notice, requeues the chunk and continues, and costs a fraction of on-demand; the same fleet running an API that a customer is waiting on returns 500s every time capacity is reclaimed, which on a busy day is several times an hour. The two-minute notice arrives through the instance metadata and a CloudWatch event, so the handler has to exist before the fleet is worth running on spot. The mistake is spot for a stateful service with a database on instance store, which loses data on the first reclamation, and the related one is a spot fleet with no capacity diversification, so one instance type's shortage takes the whole fleet.",
      'lang': 'bash',
      'code': r'''# Spot with a capacity-optimised allocation, for a batch job that checkpoints
aws ec2 run-instances --image-id ami-0abc123 --instance-type c7g.xlarge \
  --instance-market-options '{"MarketType":"spot","SpotOptions":{"SpotInstanceType":"one-time","InstanceInterruptionBehavior":"terminate"}}' \
  --count 10

# The interruption notice arrives on the metadata service, two minutes ahead
TOKEN=$(curl -sX PUT "http://169.254.169.254/latest/api/token" -H "X-aws-ec2-metadata-token-ttl-seconds: 60")
curl -s -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/spot/instance-action''',
     },
     {
      'name': 'Launch templates, autoscaling and replacement',
      'body': "An autoscaling group keeps a number of instances running from a launch template: the AMI, the instance type, the subnets, the security groups and the user data. It replaces instances that fail a health check, which is what makes the fleet self-healing, and it can spread across Availability Zones so a zone failure does not take everything. The launch template is versioned, so a change is a new version and an instance refresh rather than an edit that affects nothing. Worked example: updating the template's AMI and then wondering why nothing changed is the most common autoscaling confusion, because running instances keep their old version until an instance refresh replaces them, which is also the moment to set a minimum healthy percentage so the refresh does not take the service down. Without a health check that actually reflects the application, the group happily replaces healthy instances and keeps unhealthy ones: an EC2 health check only sees the hypervisor, so an instance whose process has died stays in service until an ELB health check is used. The mistake is a refresh with 0 percent healthy minimum, which is a rolling outage performed by the platform.",
      'lang': 'bash',
      'code': r"""aws autoscaling create-launch-template-version --launch-template-name app \
  --source-version '$Latest' --launch-template-data '{"ImageId":"ami-0def456"}'

aws autoscaling update-auto-scaling-group --auto-scaling-group-name app-asg \
  --launch-template 'LaunchTemplateName=app,Version=$Latest'

# Roll the fleet onto the new version, a batch at a time
aws autoscaling start-instance-refresh --auto-scaling-group-name app-asg \
  --preferences '{"MinHealthyPercentage":90,"InstanceWarmup":120}'""",
     },
     {
      'name': 'Getting a shell without SSH, and watching the right metrics',
      'body': "The modern answer to SSH is SSM Session Manager: no open port, no key pair, an audited session and an IAM policy that decides who can open one. It needs the SSM agent and an instance profile with the right permissions, and it removes the bastion host entirely. For monitoring, the metrics that matter are the ones the guest reports (memory, disk, application latency) through the CloudWatch agent, because the hypervisor metrics cannot see inside the operating system. Worked example: an instance that is CPU-idle, has 40 percent of its disk used by the hypervisor's view and is timing out because a log partition is full is invisible until the CloudWatch agent reports disk usage per mount; the same is true of memory, which EC2 does not report at all without the agent. An instance that is CPU-idle and timing out is invisible without them. The mistakes are a bastion host kept just in case with a 0.0.0.0/0 rule, and an alarm on CPU only, which is the metric that least often explains an outage.",
      'lang': 'bash',
      'code': r'''# A shell with no inbound port and no key pair
aws ssm start-session --target i-0abc123

# The CloudWatch agent is what reports memory and disk, not the hypervisor
sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
  -a fetch-config -m ec2 -s -c file:/opt/aws/amazon-cloudwatch-agent/etc/config.json

# Alarms worth having: status check failures, and the guest metrics the agent sends
aws cloudwatch put-metric-alarm --alarm-name app-status-check \
  --namespace AWS/EC2 --metric-name StatusCheckFailed --statistic Maximum \
  --period 60 --evaluation-periods 2 --threshold 1 \
  --comparison-operator GreaterThanOrEqualToThreshold \
  --dimensions Name=InstanceId,Value=i-0abc123 --alarm-actions arn:aws:sns:ap-south-1:123:ops''',
     },
     {
      'name': 'Placement groups: the network topology you choose',
      'body': 'A placement group tells EC2 how to place instances relative to each other, and the three strategies are a trade between latency and resilience. Cluster puts instances on the same rack and network switch for the lowest latency and highest throughput, at the cost that a rack failure takes all of them. Spread places them on distinct hardware, which caps the group at seven instances per Availability Zone but survives a single hardware failure. Partition divides the group into partitions on separate racks, up to seven per zone, which is the shape for a distributed database that already replicates and wants a guarantee that its replicas are not on one switch. Worked example: an HPC job that needs 100 Gbps between nodes belongs in a cluster group, and a Kafka or Cassandra fleet belongs in a partition group so losing a rack loses at most one replica per partition. The mechanics to know: an instance can be in only one group, the group has to be created before the instances, and a cluster group cannot span Availability Zones. The mistake is a cluster group for a replicated database, which concentrates the failure the replication was meant to survive.',
      'code': r'''# a partition placement group for a replicated store: seven partitions, one
# per rack, so losing a rack loses at most one replica of each partition
aws ec2 create-placement-group \
  --group-name orders-cassandra \
  --strategy partition \
  --partition-count 7 \
  --tag-specifications 'ResourceType=placement-group,Tags=[{Key=Name,Value=orders-cassandra}]'

# spread the instances across partitions explicitly
for i in 0 1 2 3 4 5 6; do
  aws ec2 run-instances \
    --image-id ami-0abc1234 \
    --instance-type m6i.xlarge \
    --count 1 \
    --placement "GroupName=orders-cassandra,PartitionNumber=$i" \
    --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=orders-cassandra-$i}]"
done

# the three strategies, and what each is for:
#   cluster    same rack and switch: lowest latency, one rack failure takes all
#   spread     distinct hardware, max 7 instances per AZ: small critical fleets
#   partition  up to 7 partitions per AZ on separate racks: replicated stores
#
# the rules: one group per instance, the group is created first, and a cluster
# group cannot span Availability Zones.
# the mistake: a cluster group for a replicated database, which concentrates the
# failure the replication exists to survive.''',
      'lang': 'bash',
     },
     {
      'name': 'Patching and image pipelines',
      'body': "An EC2 fleet does not patch itself, and the two ways to patch it are fundamentally different. Patching in place, with SSM Patch Manager or a configuration management tool, applies updates to running instances on a schedule; it is fast to adopt and it accumulates drift, because each instance's history depends on when it was launched. Rebuilding the image, with a pipeline that produces a new AMI on a schedule and an instance refresh that replaces the fleet, gives you a known-good artefact, a rollback that is a version number, and no drift; it costs a build pipeline and a refresh discipline. The mature answer is both: a base image rebuilt weekly with the OS patches, and in-place patching only for the window between builds. Worked example: a fleet built from a nine-month-old AMI has nine months of CVEs and no record of which instance got which emergency patch; the same fleet rebuilt weekly and refreshed has a version per week, and rolling back is pointing the launch template at last week's AMI. The mechanics that make it work are an AMI retention policy, because images are cheap but not free, and a refresh that respects a minimum healthy percentage. The mistake is patching in place and calling it done, which is a fleet of instances with different software and no artefact to test.",
      'code': r'''# the pipeline, in three steps: build an image, keep a few, replace the fleet
#
# 1. build: EC2 Image Builder or Packer produces an AMI on a schedule
aws imagebuilder start-image-pipeline-execution \
  --image-pipeline-arn arn:aws:imagebuilder:ap-south-1:111122223333:image-pipeline/weekly-base

# 2. keep a known set: deregister images older than the last five
aws ec2 describe-images \
  --owners self \
  --filters 'Name=name,Values=orders-base-*' \
  --query 'sort_by(Images,&CreationDate)[:-5].[ImageId]' \
  --output text | tr '\t' '\n' | while read -r ami; do
    aws ec2 deregister-image --image-id "$ami"
  done

# 3. replace: a new launch template version, then a refresh with a floor
aws ec2 create-launch-template-version \
  --launch-template-name orders \
  --source-version '$Latest' \
  --launch-template-data '{"ImageId":"ami-0new1234"}'

aws autoscaling start-instance-refresh \
  --auto-scaling-group-name orders \
  --preferences '{"MinHealthyPercentage":90,"InstanceWarmup":120}'

# what the pipeline buys: a known-good artefact, a rollback that is a version
# number, and no drift between instances.
# what in-place patching costs: every instance has its own history, and there is
# nothing to test before it reaches production.
# the mistake: patching in place and calling it done.''',
      'lang': 'bash',
     },
     {
      'name': 'IPv6 and tenancy: the settings that change the network',
      'body': 'Two instance settings change the network more than they look. IPv6: a VPC can be dual-stack, so a subnet assigns IPv6 addresses and an instance can have a globally routable address with no NAT gateway, which removes a hop and a cost for egress-heavy workloads, at the cost that the address is public and the security group becomes the only boundary. Tenancy: `default` shares hardware, `dedicated` runs the instance on hardware dedicated to your account, and a Dedicated Host gives you the physical host with its sockets and cores for licensing. Worked example: a workload that ships a terabyte a day out has a real NAT gateway bill on IPv4, and the same workload on a dual-stack subnet with IPv6 egress and an egress-only internet gateway removes the NAT hop and its per-gigabyte charge; a per-socket licensed database needs a Dedicated Host, because the licence counts sockets and shared tenancy cannot tell you which. The rules that bite: an instance cannot change tenancy after launch, an IPv6 address needs the subnet and the route table and the security group all to allow it, and a dedicated instance still shares the host with other instances of yours. The mistake is dual-stack turned on for the subnet and the security group left as IPv4-only, which produces an instance that is reachable over one protocol and silently not the other.',
      'code': r'''# a dual-stack subnet, an egress-only gateway, and an instance with both families
aws ec2 create-subnet \
  --vpc-id vpc-0abc \
  --cidr-block 10.0.1.0/24 \
  --ipv6-cidr-block 2600:1f18:abcd:1200::/64 \
  --availability-zone ap-south-1a

aws ec2 create-egress-only-internet-gateway --vpc-id vpc-0abc

aws ec2 run-instances \
  --image-id ami-0abc1234 \
  --instance-type m6i.large \
  --subnet-id subnet-0def \
  --ipv6-address-count 1 \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=egress-heavy}]'

# tenancy: default, dedicated, or a dedicated host for per-socket licensing
aws ec2 run-instances \
  --image-id ami-0abc1234 \
  --instance-type m6i.large \
  --placement Tenancy=dedicated \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=licensed-db}]'

# what each setting changes:
#   IPv6 dual-stack   a globally routable address, no NAT hop, egress-only
#                     gateway for outbound; the security group is the boundary
#   dedicated         hardware dedicated to your account, tenancy fixed at launch
#   dedicated host    the physical host, sockets and cores, for per-socket licences
#
# the mistake: a dual-stack subnet with an IPv4-only security group, which
# produces an instance reachable over one protocol and not the other.''',
      'lang': 'bash',
     },
    ],
    'worked': [
     {
      'title': 'Replacing a hand-built server with an image and a template',
      'problem': 'A production API runs on one instance that was configured by hand over six months. The host fails, and rebuilding it takes a day of archaeology through shell history.',
      'steps': [
       {
        'text': 'Write the build as code and produce an AMI in CI.',
        'code': 'packer build -var "app_version=$GIT_SHA" image.pkr.hcl',
       },
       {
        'text': 'Put the environment-specific facts in user data, not in the image.',
        'code': '''#!/bin/bash
echo "ENV=production" > /etc/app/env; systemctl restart app''',
       },
       {
        'text': 'Launch from a template in an autoscaling group across two zones.',
        'code': r'''aws autoscaling create-auto-scaling-group --auto-scaling-group-name app-asg \
  --launch-template LaunchTemplateName=app --min-size 2 --max-size 4 \
  --vpc-zone-identifier "subnet-a,subnet-b" --health-check-type ELB''',
       },
       {
        'text': 'Kill an instance and watch the group replace it without a person.',
        'code': '''aws ec2 terminate-instances --instance-ids i-0abc123
aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names app-asg''',
       },
      ],
      'final': 'A machine that can be rebuilt in minutes from code, in two zones, replacing itself. The instance stopped being special, which is the whole point.',
     },
     {
      'title': 'A volume that was fast enough until it was not',
      'problem': 'A database on a 100 GB gp2 volume was fine until write volume grew, then latency tripled. CPU was at 30 percent and the network was idle.',
      'steps': [
       {
        'text': 'Check the volume metrics, not the instance metrics.',
        'code': r'''aws cloudwatch get-metric-statistics --namespace AWS/EBS --metric-name VolumeQueueLength \
  --dimensions Name=VolumeId,Value=vol-0abc --period 60 --statistics Average''',
       },
       {
        'text': 'Recognise the ceiling: gp2 ties IOPS to size.',
        'code': '-- 100 GB gp2 = 300 baseline IOPS, burstable, and the burst ran out',
       },
       {
        'text': 'Move to gp3 and provision IOPS independently of size.',
        'code': 'aws ec2 modify-volume --volume-id vol-0abc --volume-type gp3 --iops 6000 --throughput 250',
       },
       {
        'text': 'Confirm from the guest that await and %util came down.',
        'code': 'iostat -xz 1',
       },
      ],
      'final': 'The volume was the bottleneck, and the fix was a volume type whose performance is a setting rather than a function of size. The instance never needed to be bigger.',
     },
     {
      'title': 'Spot instances for a batch job that checkpoints',
      'problem': 'A nightly batch takes four hours on one instance and the bill is dominated by it. Spot would cut the cost by two thirds, but the job has to survive an interruption.',
      'steps': [
       {
        'text': 'Make the job checkpoint its progress so a restart continues rather than repeats.',
        'code': '-- write the last processed offset to S3 every 1000 records',
       },
       {
        'text': 'Run on spot with a capacity-optimised allocation.',
        'code': '--instance-market-options \'{"MarketType":"spot","SpotOptions":{"SpotInstanceType":"one-time"}}\'',
       },
       {
        'text': 'Handle the two minute notice by checkpointing and exiting cleanly.',
        'code': r'''curl -s -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/spot/instance-action''',
       },
       {
        'text': 'Prove it: interrupt an instance mid-run and check the job resumed from the checkpoint.',
        'code': '-- processed range continues from the stored offset',
       },
      ],
      'final': 'Spot is a discount for accepting interruption, and a checkpoint is what turns that from a risk into a retry. The job now costs a third and finishes in the same window.',
     },
     {
      'title': 'Closing the SSH port without losing access',
      'problem': 'Instances in private subnets are reached through a bastion with port 22 open to the office range. A security review flags it, and the office range changes every few weeks anyway.',
      'steps': [
       {
        'text': 'Attach a role with SSM permissions to the instance profile.',
        'code': r'''aws iam attach-role-policy --role-name app-role \
  --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore''',
       },
       {
        'text': 'Remove the inbound rule and the bastion.',
        'code': r'''aws ec2 revoke-security-group-ingress --group-id sg-bastion \
  --protocol tcp --port 22 --cidr 203.0.113.0/24''',
       },
       {
        'text': 'Connect through a session instead.',
        'code': 'aws ssm start-session --target i-0abc123',
       },
       {
        'text': 'Confirm no instance has port 22 open from the internet.',
        'code': "aws ec2 describe-security-groups --query 'SecurityGroups[?IpPermissions[?FromPort==`22`]]'",
       },
      ],
      'final': 'No open port, no key pair, and every session is logged in CloudTrail with an IAM identity behind it. The access got better and the attack surface got smaller.',
     },
    ],
    'mistakes': [
     {
      'title': 'Installing the application at boot',
      'wrong': 'user-data: git clone ... && pip install ... && start',
      'right': 'an AMI built in CI, with user data only for per-environment facts',
      'why': 'Boot-time installs make every launch a race against a package registry, and a failure leaves an instance that is running and useless. You catch it as instances that pass the health check late or intermittently, with no application logs at all.',
     },
     {
      'title': 'Port 22 open to the world',
      'wrong': '--ip-permissions IpProtocol=tcp,FromPort=22,ToPort=22,IpRanges=[{CidrIp=0.0.0.0/0}]',
      'right': 'SSM Session Manager, with no inbound rule at all',
      'why': 'An open SSH port is scanned within minutes and is the first finding in every review. You catch it with a scheduled query for security groups with 22 or 3389 open to 0.0.0.0/0, which is a five line check worth automating.',
     },
     {
      'title': 'Access keys on the instance',
      'wrong': 'export AWS_ACCESS_KEY_ID=AKIA... in a profile file',
      'right': 'an instance profile role, scoped to the actions the app needs',
      'why': 'Keys on disk leak through backups, logs and image snapshots, and they never expire. You catch it by grepping AMIs and repositories for key patterns, and by looking for long-lived keys in IAM at all.',
     },
     {
      'title': 'Sizing from vCPUs alone',
      'wrong': '--instance-type t3.small for a network-heavy service',
      'right': 'check network baseline and EBS throughput for the size',
      'why': 'Small sizes have burst network and modest EBS ceilings, so a CPU-idle instance can be network-throttled and look like an application problem. You catch it by comparing throughput against the documented baseline for the type, not against the instance CPU graph.',
     },
     {
      'title': 'An autoscaling group with no real health check',
      'wrong': '--health-check-type EC2   # only knows if the machine is running',
      'right': '--health-check-type ELB, so a failing app is replaced',
      'why': 'An EC2 health check cannot see that the application is broken, so the group keeps a broken instance and replaces healthy ones when they restart. You catch it during an incident where every instance is running and none is serving.',
     },
    ],
    'interview': [
     {
      'q': 'What makes an instance disposable?',
      'a': 'That everything it needs is in code: an AMI built by a pipeline, configuration from user data or a parameter store, state in a database or object storage rather than on the local disk, and a launch template an autoscaling group can use to replace it. If rebuilding takes a person and a runbook, the instance is a pet and the next failure is an incident.',
     },
     {
      'q': 'How does an instance get AWS credentials?',
      'a': 'From an instance profile: a role attached to the instance, with temporary credentials served by the instance metadata service. It removes long-lived keys from disk, and it is still broad, so the policy should list the actions the instance needs. Requiring IMDSv2 stops a simple server-side request forgery from fetching those credentials with a plain GET.',
     },
     {
      'q': 'A service is slow and CPU is at 30 percent. Where do you look?',
      'a': 'At the ceilings that are not CPU: the EBS volume IOPS and throughput, the network baseline for the instance size, and the guest metrics that the hypervisor cannot see, like memory pressure and swap. Then the application itself. A CPU-idle instance that is slow is usually waiting on a disk or a network limit, and the fix is a volume type or a larger size, not more application tuning.',
     },
     {
      'q': 'When would you use spot instances?',
      'a': 'For work that can be interrupted and resumed: batch jobs, rendering, CI runners, stateless workers behind a queue. Never for something a user is waiting on. The workload has to checkpoint and handle the two minute interruption notice, and the fleet should be diversified across instance types so a capacity squeeze does not take all of it.',
     },
     {
      'q': 'How do you roll out a new AMI without downtime?',
      'a': 'A new launch template version, then an instance refresh with a minimum healthy percentage, so the group replaces instances in batches and waits for them to pass health checks. The application has to tolerate mixed versions during the roll, which usually means backward-compatible database changes and no assumptions about the peer version.',
     },
     {
      'q': 'What is the difference between a security group and a network ACL?',
      'a': 'A security group is stateful, attached to an instance, allow-only, and return traffic is automatic. A network ACL is stateless, attached to a subnet, and supports deny rules, so you have to allow both directions explicitly. In practice the security group is the boundary you design, and the ACL is a coarse subnet-level guard.',
     },
     {
      'q': 'How do you move a volume to another Availability Zone?',
      'a': 'Snapshot it and create the new volume in the target zone from the snapshot. A volume is bound to one zone, so it cannot be attached across zones, and the snapshot is also the backup mechanism. For a database this means a stop, a snapshot, and a start on the other side, which is why multi-zone designs usually replicate at the application or database level instead.',
     },
     {
      'q': 'What monitoring does EC2 give you out of the box, and what does it miss?',
      'a': 'Hypervisor metrics: CPU, network, disk operations, status checks. It misses everything inside the operating system, which is where memory, disk space and application latency live. The CloudWatch agent fills that gap, and without it an instance that is out of memory or has a full disk looks idle from the outside.',
     },
     {
      'q': 'How would you give a developer access to a private instance?',
      'a': 'SSM Session Manager: an instance profile with the SSM permissions, no inbound rules, and an IAM policy that says who may start a session. Sessions are logged and there is no key to distribute. A bastion with a restricted CIDR is the older answer and it still needs patching, a key and a rule change every time someone moves.',
     },
     {
      'q': 'When is EC2 the wrong choice?',
      'a': 'When a managed service already does the job: a container platform for services, Lambda for event handlers, RDS for a database you do not want to patch at 2am. EC2 is right when you need control of the kernel, a specific network position, a licensed product, or a workload whose shape does not fit a managed runtime. The cost is that you own the operating system and the pager for it.',
     },
     {
      'q': 'Cluster, spread or partition placement group?',
      'a': 'Cluster for the lowest latency between tightly coupled nodes, accepting that one rack failure takes them all. Spread for a small critical fleet, up to seven instances per Availability Zone on distinct hardware. Partition for a replicated store, so losing a rack loses at most one replica per partition.',
     },
     {
      'q': 'Patch in place or rebuild the image?',
      'a': 'Rebuild on a schedule for the base image, so every instance comes from a known artefact, rollback is a version number and there is no drift; patch in place only for the window between builds. Patching in place alone leaves a fleet of instances with different software and nothing to test before production.',
     },
     {
      'q': 'What changes when a subnet is dual-stack?',
      'a': 'Instances get globally routable IPv6 addresses, outbound traffic can use an egress-only internet gateway instead of a NAT gateway, and the security group becomes the only boundary because there is no NAT. Tenancy is separate and fixed at launch: dedicated hardware, or a Dedicated Host for per-socket licensing.',
     },
    ],
    'practice': [
     {
      'task': 'Design the launch path for a stateless API that must survive an AZ failure.',
      'good': 'An AMI built in CI, a launch template with the instance type, security group and instance profile, an autoscaling group across two or three subnets with ELB health checks and a minimum of two instances, and a target group the load balancer health checks. User data carries only the environment name. Then the test is terminating an instance and a zone-level exercise, not a diagram.',
     },
     {
      'task': 'A batch job on one instance takes four hours and costs the most in your bill. Reduce it.',
      'good': 'Check whether it is CPU or IO bound before changing the instance type, then split it into shards that run in parallel on spot with checkpointing, a queue of work items and idempotent output writes. Spot with a diversified instance type list plus a checkpoint makes the interruption a retry, and the parallel shards turn four hours into one.',
     },
     {
      'task': 'A security review says no SSH. What do you change?',
      'good': 'Attach the SSM core policy to the instance role, remove the inbound 22 rule and the bastion, and give developers an IAM policy for start-session with a condition on the instance tag. Then verify with a scheduled check that no security group allows 22 or 3389 from 0.0.0.0/0, so the rule cannot come back quietly.',
     },
    ],
    'next': [
     [
      'AWS S3',
      '/#/skill/s3',
     ],
     [
      'AWS Lambda',
      '/#/skill/lambda',
     ],
     [
      'AWS VPC',
      '/#/skill/vpc',
     ],
     [
      'AWS IAM',
      '/#/skill/iam',
     ],
    ],
}
