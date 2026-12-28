# -*- coding: utf-8 -*-
"""Deep page: AWS VPC."""
from diagrams import chain, steps

PAGE = {
 'title': 'AWS VPC',
 'standfirst': 'A network you draw yourself, where every "why can\'t it reach that" question has an answer in one of four tables.',
 'what': {
  'plain': 'A VPC is a private network inside one AWS region, defined by a range of addresses you choose. Inside it you carve subnets, each pinned to one availability zone. A route table decides where traffic from a subnet goes, a security group decides which traffic is allowed to a resource, and a network ACL decides which traffic is allowed into or out of a subnet at all. Nothing reaches the internet unless a route and a gateway say so, and nothing reaches another VPC unless you connect them.',
  'picture': 'A new service goes into a private subnet because that is the secure choice. It deploys, the health check fails, and three people spend an afternoon on it. The subnet has no route to a NAT gateway, so the instance cannot reach the package registry it needs at boot. The network was never broken; it was drawn without the path the workload needed.',
  'aside': 'The habit worth building: when something cannot reach something, ask which of the four tables would have to allow it, and read that table instead of testing changes.',
 },
 'why': {
  'problem': 'The network is the layer where a wrong default is invisible until production. A subnet that is public by accident, a security group open to the world, a route that sends internal traffic out through a NAT: each is a one-line mistake with a blast radius that is hard to see from the application.',
  'before': 'Before VPCs, instances sat in a shared network where the boundary was somebody else\'s problem and every machine could talk to every other machine. That model made a single compromised host a starting point for everything else, and it made "who can reach this database" a question nobody could answer.',
  'aside': 'What you accept: subnets, routes and gateways are more moving parts than a flat network, and the failure mode is a timeout with no error message. The reward is that reachability becomes something you can read off a table.',
 },
 'concepts': [
  {'name': 'CIDR blocks and subnets: the arithmetic that has to be right',
   'body': 'A VPC has a CIDR block, for example 10.0.0.0/16, which is 65,536 addresses. Each subnet takes a slice of it, and the slice cannot overlap another subnet or another connected network. AWS reserves five addresses in every subnet, so a /28 gives eleven usable addresses rather than sixteen. A subnet belongs to exactly one availability zone, which is why a resilient design has at least two subnets per tier. The arithmetic is unglamorous and it is the thing people get wrong, because an overlap with an on-premises range is discovered months later when a VPN is set up.',
   'lang': 'bash',
   'code': """# Plan the ranges before creating anything, and check them for overlap
# 10.0.0.0/16   VPC
# 10.0.1.0/24   private, ap-south-1a   (251 usable)
# 10.0.2.0/24   private, ap-south-1b
# 10.0.11.0/24  public,  ap-south-1a
# 10.0.12.0/24  public,  ap-south-1b

aws ec2 create-subnet --vpc-id vpc-0a1b2c3d --cidr-block 10.0.1.0/24 \\
  --availability-zone ap-south-1a

# An overlap is not rejected at creation: it breaks later, at the VPN
aws ec2 describe-vpcs --query 'Vpcs[].[VpcId,CidrBlock]' --output table"""},
  {'name': 'Route tables, the internet gateway and NAT',
   'body': 'A route table is a list of destination prefixes with a target. A subnet is public when its route table sends 0.0.0.0/0 to an internet gateway, and private when it sends 0.0.0.0/0 to a NAT gateway or has no default route at all. The internet gateway is a VPC-level object; the NAT gateway lives in a public subnet and is what lets private instances make outbound connections without accepting inbound ones. The most common mistake is a private subnet whose route table points at a NAT gateway that sits in a subnet with no route to the internet, which produces a timeout that looks like a firewall.',
   'lang': 'bash',
   'code': """# A private subnet's default route goes to the NAT gateway, not the IGW
aws ec2 create-route --route-table-id rtb-0priv --destination-cidr-block 0.0.0.0/0 \\
  --nat-gateway-id nat-0a1b2c3d

# A public subnet's default route goes to the internet gateway
aws ec2 create-route --route-table-id rtb-0pub --destination-cidr-block 0.0.0.0/0 \\
  --gateway-id igw-0a1b2c3d

# Read the table before you change anything: this is the whole diagnosis
aws ec2 describe-route-tables --route-table-ids rtb-0priv \\
  --query 'RouteTables[].Routes[].[DestinationCidrBlock,GatewayId,NatGatewayId,State]' --output table"""},
  {'name': 'Security groups and network ACLs: two different questions',
   'body': 'A security group is attached to a resource and is stateful: if you allow the request in, the response goes out without a rule. A network ACL is attached to a subnet and is stateless: you need an inbound rule and an outbound rule for the reply, including the ephemeral port range. Security groups are the tool you use daily, because they can reference another security group, which lets you say "the app tier may reach the database" without naming addresses. A network ACL is a coarse boundary for a whole subnet, and the usual production incident is a NACL that blocks the return traffic on ports 1024-65535.',
   'lang': 'bash',
   'code': """# Allow the load balancer's group to reach the app, by group reference
aws ec2 authorize-security-group-ingress --group-id sg-0app \\
  --ip-permissions 'IpProtocol=tcp,FromPort=8080,ToPort=8080,UserIdGroupPairs=[{GroupId=sg-0alb}]'

# The NACL has to allow the reply, or the connection hangs after the handshake
aws ec2 create-network-acl-entry --network-acl-id acl-0a1b2c3d --rule-number 200 \\
  --protocol tcp --rule-action allow --cidr-block 10.0.0.0/16 --port-range From=1024,To=65535 --egress"""},
  {'name': 'VPC peering, Transit Gateway and private connectivity',
   'body': 'Two VPCs talk over a peering connection, which is a point-to-point link that does not route transitively: if A peers with B and B peers with C, A cannot reach C. That property is why peering works for a handful of VPCs and stops working at twenty. A Transit Gateway is a hub that routes between many VPCs and on-premises networks through one attachment each, at the cost of another object to operate. Direct Connect and Site-to-Site VPN bring an on-premises network in, and both need non-overlapping ranges and a route table entry to be reachable. The choice is a graph problem: count the connections you will need in two years.',
   'lang': 'bash',
   'code': """# A peering connection needs an accepter, then routes on BOTH sides
aws ec2 create-vpc-peering-connection --vpc-id vpc-0aaa --peer-vpc-id vpc-0bbb

# Each side adds a route for the other's range
aws ec2 create-route --route-table-id rtb-0aaa --destination-cidr-block 10.1.0.0/16 \\
  --vpc-peering-connection-id pcx-0a1b2c3d

# With a Transit Gateway, each VPC attaches once and the hub routes
aws ec2 create-transit-gateway-vpc-attachment --transit-gateway-id tgw-0a1b2c3d --vpc-id vpc-0aaa \\
  --subnet-ids subnet-0aaa subnet-0bbb"""},
  {'name': 'VPC endpoints: keeping traffic off the internet',
   'body': 'By default, an instance in a private subnet that calls S3 goes out through the NAT gateway to the public S3 endpoint. A gateway endpoint puts a route for the service prefix into the route table, so the traffic stays inside the AWS network and the NAT gateway is not billed for it. An interface endpoint puts an elastic network interface in your subnet for services that do not support gateway endpoints, and it costs per hour and per gigabyte. Endpoint policies narrow what the endpoint can reach, which is the part teams skip: an endpoint that allows every bucket has moved the problem rather than solved it.',
   'lang': 'bash',
   'code': """# A gateway endpoint for S3, with a policy that limits it to one bucket
aws ec2 create-vpc-endpoint --vpc-id vpc-0a1b2c3d --service-name com.amazonaws.ap-south-1.s3 \\
  --route-table-ids rtb-0priv --vpc-endpoint-type Gateway

# Then the route table has a prefix list entry, and NAT traffic for S3 stops
aws ec2 describe-route-tables --route-table-ids rtb-0priv \\
  --query 'RouteTables[].Routes[].[DestinationPrefixListId,GatewayId]' --output table"""},
  {'name': 'DNS inside a VPC: resolver, private zones and the flags',
   'body': 'Every VPC has a resolver at the base of its range plus two, and two attributes decide whether DNS works at all: enableDnsSupport and enableDnsHostnames. Turn the first off and nothing resolves; turn the second off and instances get no DNS name, which breaks endpoints that return hostnames. A private hosted zone answers names only for the VPCs associated with it, which is how internal service names stay internal. The failure that costs the most time is an interface endpoint whose private DNS is enabled, so the public name now resolves to a private address, and a security group that does not allow it.',
   'lang': 'bash',
   'code': """# Both attributes have to be on, or name resolution fails in ways that look like apps
aws ec2 modify-vpc-attribute --vpc-id vpc-0a1b2c3d --enable-dns-support
aws ec2 modify-vpc-attribute --vpc-id vpc-0a1b2c3d --enable-dns-hostnames

# An interface endpoint with private DNS takes over the service's public name
aws ec2 describe-vpc-endpoints --query 'VpcEndpoints[].{svc:ServiceName,dns:PrivateDnsEnabled}' --output table"""},
  {'name': 'Flow logs and Reachability Analyzer: proving the path',
   'body': 'VPC flow logs record accepted and rejected traffic per network interface, with source, destination, ports and the action. They are the only way to answer whether a packet arrived, as opposed to whether the application saw it, and the field that matters most in practice is the action: REJECT tells you a security group or ACL dropped it, and no record at all tells you the packet never got that far. Reachability Analyzer takes a source and a destination and evaluates the route tables, security groups and ACLs to tell you whether a path exists and which component blocks it, which is faster than changing things to see what happens.',
   'lang': 'bash',
   'code': """# Flow logs to CloudWatch, with the fields worth querying
aws ec2 create-flow-logs --resource-type VPC --resource-ids vpc-0a1b2c3d \\
  --traffic-type ALL --log-destination-type cloud-watch-logs \\
  --log-group-name /vpc/flowlogs --deliver-logs-permission-arn arn:aws:iam::123456789012:role/flowlogs

# Was it rejected, or did it never arrive? Filter by the interface and the port
# fields: 2=srcaddr 3=dstaddr 4=srcport 5=dstport 6=protocol 7=packets 12=action"""},
  {'name': 'Designing a two-tier VPC and knowing where the load balancer sits',
   'body': 'The shape that survives contact with production: two or more availability zones, a public subnet per zone holding the load balancer and the NAT gateway, a private subnet per zone holding the application, and a private subnet per zone for the database with no route out at all. The load balancer is the only thing with a public address, the application accepts traffic only from the load balancer security group, and the database accepts traffic only from the application security group. That single chain of group references is what makes the design auditable: to answer who can reach the database, you read one rule.',
   'lang': 'bash',
   'code': """# The chain, expressed as group references rather than addresses
# internet -> sg-alb (443 from 0.0.0.0/0)
# sg-alb   -> sg-app (8080)
# sg-app   -> sg-db  (5432)

aws ec2 describe-security-groups --group-ids sg-0db \\
  --query 'SecurityGroups[].IpPermissions[].UserIdGroupPairs[].GroupId' --output text
# one group id: the application. That is the whole answer."""},
 ],
 'worked': [
  {'title': 'The instance that could not install its packages',
   'problem': 'A service moves to a private subnet and the deploy fails. The health check times out, and the instance log shows the package manager unable to resolve the registry. The subnet is private by design and the security groups are unchanged.',
   'steps': [
    {'text': 'Check the route table attached to that subnet.',
     'code': """aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=subnet-0priv \\
  --query 'RouteTables[].Routes[].[DestinationCidrBlock,NatGatewayId,State]' --output table"""},
    {'text': 'No default route, so nothing leaves the subnet. Create a NAT gateway in the public subnet.',
     'code': """aws ec2 create-nat-gateway --subnet-id subnet-0pub --allocation-id eipalloc-0a1b2c3d"""},
    {'text': 'Add the default route, then re-run the deploy.',
     'code': """aws ec2 create-route --route-table-id rtb-0priv --destination-cidr-block 0.0.0.0/0 \\
  --nat-gateway-id nat-0a1b2c3d"""},
    {'text': 'Confirm with flow logs rather than another guess.',
     'code': """-- REJECT records on port 443 disappear, ACCEPT records appear"""}],
   'final': 'A default route to a NAT gateway, and a note in the runbook: a private subnet without a NAT route cannot install anything, and the error looks like a DNS or registry problem.'},
  {'title': 'The security group that allowed the request and dropped the reply',
   'problem': 'A database accepts a connection from the application subnet and the client hangs after the handshake instead of returning an error. Both security groups look right. The network ACL was added by a compliance change the same week.',
   'steps': [
    {'text': 'Look at flow logs for the database interface and read the action field.',
     'code': """-- 10.0.1.14:51234 -> 10.0.2.9:5432 ACCEPT
-- 10.0.2.9:5432 -> 10.0.1.14:51234 REJECT"""},
    {'text': 'The REJECT on the return path is a stateless rule: find the NACL on the database subnet.',
     'code': """aws ec2 describe-network-acls --filters Name=association.subnet-id,Values=subnet-0db"""},
    {'text': 'Add the outbound rule for the ephemeral port range.',
     'code': """aws ec2 create-network-acl-entry --network-acl-id acl-0db --rule-number 200 \\
  --protocol tcp --rule-action allow --cidr-block 10.0.0.0/16 --port-range From=1024,To=65535 --egress"""},
    {'text': 'Use Reachability Analyzer to prove the path now exists end to end.',
     'code': """aws ec2 create-network-insights-path --source sg-0app --destination sg-0db --protocol tcp"""}],
   'final': 'A NACL rule for the ephemeral ports, and a rule in the change process: any NACL change is reviewed against the return path, because security groups hide the problem until a NACL appears.'},
  {'title': 'A peering connection that only worked one way',
   'problem': 'Two VPCs are peered. The service in VPC A can reach the service in VPC B, and the response never arrives. The peering connection shows as active and both security groups allow the traffic.',
   'steps': [
    {'text': 'Check the route tables on both sides, not just the one you own.',
     'code': """aws ec2 describe-route-tables --filters Name=vpc-id,Values=vpc-0aaa,vpc-0bbb \\
  --query 'RouteTables[].[VpcId,Routes[?DestinationCidrBlock==`10.1.0.0/16`].State]' --output table"""},
    {'text': 'VPC B has no route back to 10.0.0.0/16, so the reply is dropped at its edge.',
     'code': """-- a peering connection is not a route: it is permission to route"""},
    {'text': 'Add the reverse route in every route table that needs it.',
     'code': """aws ec2 create-route --route-table-id rtb-0bbb --destination-cidr-block 10.0.0.0/16 \\
  --vpc-peering-connection-id pcx-0a1b2c3d"""},
    {'text': 'Verify with a connection test from each side, not one.',
     'code': """-- nc -vz from both directions, then check flow logs on both"""}],
   'final': 'Routes on both sides, and the habit of testing both directions. The next peering is checked against a two-sided checklist instead of one side and a hope.'},
  {'title': 'Removing the NAT bill for S3 traffic',
   'problem': 'The NAT gateway bill is larger than the application it serves, and the traffic is almost entirely S3 uploads from private instances. The security team also wants that traffic to stop leaving through the internet path.',
   'steps': [
    {'text': 'Confirm the traffic is S3 by looking at the flow logs for port 443 destinations.',
     'code': """-- dstaddr in the S3 prefix list range, high volume, one direction"""},
    {'text': 'Create a gateway endpoint for S3 and attach the private route tables.',
     'code': """aws ec2 create-vpc-endpoint --vpc-id vpc-0a1b2c3d \\
  --service-name com.amazonaws.ap-south-1.s3 --route-table-ids rtb-0priv --vpc-endpoint-type Gateway"""},
    {'text': 'Narrow the endpoint policy to the buckets the account owns.',
     'code': """{"Effect": "Allow", "Principal": "*", "Action": "s3:*",
  "Resource": ["arn:aws:s3:::app-data", "arn:aws:s3:::app-data/*"]}"""},
    {'text': 'Watch the NAT byte count fall and the endpoint metrics rise.',
     'code': """aws cloudwatch get-metric-statistics --namespace AWS/NATGateway \\
  --metric-name BytesOutToDestination --period 3600 --statistics Sum"""}],
   'final': 'S3 traffic that never leaves the AWS network, a bill that drops by the size of the uploads, and an endpoint policy that would deny a bucket nobody meant to expose.'},
 ],
 'mistakes': [
  {'title': 'Making a subnet public to fix a connectivity problem',
   'wrong': """a default route to the internet gateway, "just for now\"""",
   'right': """a NAT gateway in a public subnet, and a route to it from the private one""",
   'why': 'A public subnet gives every instance in it a route in both directions, which turns a private workload into one with a public path. You catch it by listing subnets whose route table has an internet gateway default route and checking each one against the intended tier, on a schedule rather than after an incident.'},
  {'title': 'Opening a security group to 0.0.0.0/0 on an application port',
   'wrong': """port 8080 open to the world because the health check failed""",
   'right': """ingress from the load balancer security group only, and a health check on that path""",
   'why': 'The fix that makes a health check pass can also make the application reachable from anywhere, and nothing in the application logs will tell you. You catch it by querying for security groups with 0.0.0.0/0 on any port other than 80 and 443, and by referencing groups instead of ranges so the question never arises.'},
  {'title': 'Assuming a peering connection routes transitively',
   'wrong': """A peers with B, B peers with C, so A expects to reach C""",
   'right': """a Transit Gateway, or explicit peering between every pair that needs it""",
   'why': 'Peering is point to point and a shared VPC in the middle does not forward traffic for anyone, so the design quietly stops scaling at the third network. You catch it by drawing the graph when the second peer is added, not when the tenth team asks for a connection.'},
  {'title': 'Leaving a NACL at its default and then adding one rule',
   'wrong': """a deny rule added to a default NACL that allows everything""",
   'right': """a deliberate rule set that includes the return path on ephemeral ports""",
   'why': 'NACLs are stateless, so a rule that looks like it only blocks inbound traffic also breaks replies, and the symptom is a hang rather than an error. You catch it by reading the flow logs for REJECT records on the return direction, and by treating NACL changes as network changes that need the path re-proved.'},
  {'title': 'Putting the database in a subnet with a route to the internet',
   'wrong': """one private subnet for everything, with a NAT route, including the database""",
   'right': """a separate database subnet with no default route at all""",
   'why': 'A database that can reach the internet can exfiltrate, and it can also be reached through any mistake in the other direction. You catch it by listing subnets with a default route and checking which resources live in them: a database in that list is a finding, not a preference.'},
 ],
 'interview': [
  {'q': 'What decides whether a subnet is public or private?',
   'a': 'Its route table. A subnet is public when the route table it is associated with sends 0.0.0.0/0 to an internet gateway; it is private when that route goes to a NAT gateway or does not exist. The subnet itself has no public flag. This is why the same CIDR can be public in one VPC and private in another, and why the answer to "is this subnet public" is a route table read, not a memory.'},
  {'q': 'Difference between a security group and a network ACL?',
   'a': 'A security group is attached to resources, is stateful, and allows by default within what you permit: if the request is allowed in, the reply is allowed out automatically. A network ACL is attached to a subnet, is stateless, and needs rules for both directions including the ephemeral ports. Security groups are the primary control and can reference each other, so you can express tiers. NACLs are a coarse subnet boundary, and most incidents involving them are a missing return-path rule.'},
  {'q': 'How does an instance in a private subnet reach the internet?',
   'a': 'Through a NAT gateway in a public subnet. The private subnet route table has a default route to the NAT gateway, the NAT gateway has an elastic IP, and its own subnet routes to the internet gateway. The instance is not addressable from outside because the NAT only translates outbound connections. The two things that break are a missing default route and a NAT gateway in a subnet that itself has no route out.'},
  {'q': 'Why does a peering connection not scale, and what replaces it?',
   'a': 'Peering is point to point and non-transitive, so the number of connections grows with the square of the number of VPCs and every pair needs routes on both sides. A Transit Gateway is a hub: each VPC attaches once, and the hub routes between attachments, including to a VPN or Direct Connect. The trade is one more object to operate and pay for, against a graph that stays linear.'},
  {'q': 'When would you use a VPC endpoint instead of a NAT gateway?',
   'a': 'For AWS service traffic that should not leave the AWS network. A gateway endpoint for S3 and DynamoDB is free and adds a route; an interface endpoint covers other services at an hourly and per-gigabyte cost. Both remove NAT data charges for that traffic and both can carry an endpoint policy, which is the part that keeps the benefit: an endpoint that allows every bucket has only moved the exposure.'},
  {'q': 'A host cannot reach another host in the same VPC. Walk through it.',
   'a': 'Read the source and destination security groups, then the NACLs on both subnets, then the route tables of both subnets, then whether the destination is listening. Flow logs decide between them quickly: REJECT means a rule dropped it, ACCEPT with no application response means it arrived, and no record at all means it never got there. Reachability Analyzer answers the same question without changing anything.'},
  {'q': 'What are enableDnsSupport and enableDnsHostnames for?',
   'a': 'enableDnsSupport turns on the VPC resolver, without which names do not resolve at all. enableDnsHostnames gives instances a DNS name derived from their address, which some endpoints and services need. They are separate because a VPC can resolve names without publishing them. Interface endpoints with private DNS enabled depend on both, and a failure there looks like a broken application.'},
  {'q': 'How would you design a VPC for a three-tier application?',
   'a': 'At least two availability zones. Per zone: a public subnet for the load balancer and NAT gateway, a private subnet for the application, a private subnet for the database with no default route. Security groups chain by reference, so the internet reaches only the load balancer, the load balancer reaches the app, and the app reaches the database. Flow logs on, endpoints for S3, and the database subnets auditable by the absence of a default route.'},
  {'q': 'How do you connect a VPC to an on-premises network?',
   'a': 'Site-to-Site VPN over the internet, or Direct Connect for a dedicated circuit, terminated at a virtual private gateway or a Transit Gateway. The work is in the addressing: ranges must not overlap, and the on-premises routes have to be propagated or entered explicitly on both sides. For many VPCs, a Transit Gateway with the VPN attached once is the difference between one connection and one per VPC.'},
  {'q': 'What do flow logs not tell you?',
   'a': 'They do not tell you what the application did with the packet, only that it was accepted or rejected at the interface. They also do not capture everything by default: some traffic such as DHCP and instance metadata is excluded, and they are sampled in the sense that aggregation is per interval rather than per packet. So a REJECT is strong evidence about a rule, and an absence of records needs corroboration before you conclude the traffic never left.'},
 ],
 'practice': [
  {'task': 'Design the address plan and subnet layout for a VPC hosting a web app, a worker and a database, across two availability zones.',
   'good': 'One /16 for the VPC, a /24 per subnet, six subnets: public and private per zone for the app tier, and a database subnet per zone with no default route. Ranges chosen to avoid the on-premises 10.0.0.0/8 overlap by using 10.20.0.0/16, and a note on the five reserved addresses per subnet. The load balancer in the public subnets, NAT gateway in one public subnet per zone for zone independence.'},
  {'task': 'A service in a private subnet cannot call an S3 bucket. Diagnose it without changing anything.',
   'good': 'Check the route table for an S3 prefix list entry or a default route to a NAT gateway. Check the security group egress on the instance and the bucket policy for the role. Check whether an interface endpoint with private DNS is in place and whether its security group allows the instance. Then read flow logs to see whether the packets were rejected or never sent, and use Reachability Analyzer to name the blocking component.'},
  {'task': 'You inherit a VPC with a single subnet, everything public, and one security group open on all ports. What is the first week?',
   'good': 'Draw the current graph and the intended one, then move the database first because it is the highest value and the least dependent. Add private subnets, a NAT gateway, and chain security groups by reference so the internet can reach only the load balancer. Add flow logs before the changes so the effect is measurable, and list every resource still in a public subnet at the end of the week as a finding with an owner.'},
 ],
 'next': [
  ['Amazon EC2', '/#/skill/ec2'],
  ['AWS IAM', '/#/skill/iam'],
  ['CI/CD', '/#/skill/ci-cd'],
  ['Fault tolerance', '/#/skill/fault-tolerance'],
 ],
}

COMPANY = [
 {'title': 'The private subnet that could not boot',
  'context': 'A team moved a service into private subnets as part of a security review. The deploy pipeline went green, the instances came up, and every instance failed its health check. The service installed its runtime at boot from a package registry, and the private subnet had been created correctly and connected to nothing.',
  'flow': [
   {'step': 'The subnet was private by intent and by route table.',
    'code': """-- no 0.0.0.0/0 entry, so no outbound path"""},
   {'step': 'The instance tried to fetch its packages and timed out.',
    'code': """-- no DNS, no route: the log shows a timeout, not a permission error"""},
   {'step': 'A NAT gateway went into a public subnet, with a route from the private one.',
    'code': """aws ec2 create-route --route-table-id rtb-0priv --destination-cidr-block 0.0.0.0/0 \\
  --nat-gateway-id nat-0a1b2c3d"""},
   {'step': 'The runtime install was baked into the image instead, so boot needed no egress.',
    'code': """-- the NAT stayed for updates, but startup no longer depended on it"""}],
  'failures': [
   {'what': 'The network change and the application change shipped separately.',
    'why': 'Each was correct on its own, and the dependency between them only existed at boot time, which no review looked at.',
    'fix': 'State a subnet\'s egress requirements when it is created, and prove them with a path test before the workload moves.'},
   {'what': 'The failure looked like an application bug.',
    'why': 'A timeout in a log reads as a slow dependency, so the first hour went into the service and not the network.',
    'fix': 'Read the route table and the flow logs first when a new deployment cannot reach anything, before reading the application.'},
   {'what': 'Startup depended on the internet at all.',
    'why': 'A boot that needs to download is a boot that fails whenever egress fails, which makes every network change an availability risk.',
    'fix': 'Bake dependencies into the image and treat boot-time downloads as a bug, not a convenience.'}],
  'question': 'Which of your subnets have no route out, and what does the workload in them do at boot?'},
 {'title': 'The compliance rule that broke the database',
  'context': 'A review required network ACLs on every subnet. The platform team added a set that allowed inbound traffic on the application ports and denied everything else. Within a day, every service that talked to the database started hanging: connections opened, queries never returned, and no error appeared in the database log.',
  'flow': [
   {'step': 'The new ACL allowed the request inbound on 5432.',
    'code': """-- inbound allow, ports 5432 from the app range"""},
   {'step': 'It did not allow the reply outbound on the ephemeral range.',
    'code': """-- stateless: the return path needs its own rule"""},
   {'step': 'Flow logs showed ACCEPT on the request and REJECT on the reply.',
    'code': """-- 10.0.1.14:51234 -> 10.0.2.9:5432 ACCEPT
-- 10.0.2.9:5432 -> 10.0.1.14:51234 REJECT"""},
   {'step': 'An outbound rule for 1024-65535 fixed it, and the review added the return path to the checklist.',
    'code': """-- egress allow tcp 1024-65535 to the VPC range"""}],
  'failures': [
   {'what': 'A stateless control was configured as if it were stateful.',
    'why': 'Everyone learns security groups first, and a NACL looks like the same thing with a different name, so the return path is the rule nobody remembers.',
    'fix': 'Treat every NACL change as a two-direction change, and test a real connection in both directions afterwards.'},
   {'what': 'The change went to a shared subnet with no path test.',
    'why': 'The rule set was reviewed as text, and text cannot show that a reply is dropped.',
    'fix': 'Use Reachability Analyzer or a real connection test before and after, on the path the change affects.'},
   {'what': 'Nothing measured the effect for a day.',
    'why': 'Flow logs were enabled later in the week, so the first evidence was user reports rather than a REJECT count.',
    'fix': 'Turn flow logs on before network changes, not after, so the change has a before and after you can compare.'}],
  'question': 'If a subnet ACL changed tonight, what would tell you within the hour?'},
]

PROJECTS = [
 {'title': 'Build a two-tier VPC by hand, then read it back',
  'brief': 'Create a VPC with two public and two private subnets across two zones, a NAT gateway, an internet gateway, and a bastion-free app instance. Then prove the paths with Reachability Analyzer instead of assuming them.',
  'time': 'An evening',
  'stack': 'AWS CLI, EC2, VPC, Reachability Analyzer',
  'steps': [
   {'text': 'Create the VPC and four subnets, two per zone, with a documented address plan.',
    'code': """aws ec2 create-vpc --cidr-block 10.20.0.0/16"""},
   {'text': 'Create and attach an internet gateway, then a NAT gateway in a public subnet.',
    'code': """aws ec2 create-nat-gateway --subnet-id subnet-0pub1 --allocation-id eipalloc-0a1b"""},
   {'text': 'Write the route tables: public to the IGW, private to the NAT.',
    'code': """aws ec2 create-route --route-table-id rtb-0priv --destination-cidr-block 0.0.0.0/0 \\
  --nat-gateway-id nat-0a1b"""},
   {'text': 'Launch one instance in each tier and prove reachability both ways.',
    'code': """aws ec2 create-network-insights-path --source subnet-0pub1 --destination subnet-0priv1 \\
  --protocol tcp"""}],
  'done': ['Four subnets, each in the right zone.', 'Public subnets with an IGW default route, private with NAT.', 'A path analysis showing internet to public allowed and public to private only on the app port.', 'A one-page address plan you could hand to the next engineer.'],
  'learn': 'The layout is easy to create and the paths are the hard part, and Reachability Analyzer turns a guess into a result.'},
 {'title': 'Cut NAT spend with a gateway endpoint',
  'brief': 'Measure NAT gateway traffic for a workload that uses S3, add a gateway endpoint with a bucket-scoped policy, and show the change in the bill and in the flow logs.',
  'time': 'A couple of hours',
  'stack': 'VPC endpoints, S3, CloudWatch, flow logs',
  'steps': [
   {'text': 'Baseline the NAT bytes out and the top destinations from flow logs.',
    'code': """-- group by dstaddr, sum bytes, filter port 443"""},
   {'text': 'Create the gateway endpoint and attach the private route tables.',
    'code': """aws ec2 create-vpc-endpoint --service-name com.amazonaws.ap-south-1.s3 \\
  --route-table-ids rtb-0priv --vpc-endpoint-type Gateway"""},
   {'text': 'Scope the endpoint policy to the buckets the account owns.',
    'code': """Resource: arn:aws:s3:::app-data, arn:aws:s3:::app-data/*"""},
   {'text': 'Compare the NAT metric and the endpoint metric a day later.',
    'code': """-- BytesOutToDestination down, endpoint bytes up"""}],
  'done': ['A baseline number, not an impression.', 'An endpoint policy that names buckets.', 'A before and after in the same metric.', 'A note on which other services are still crossing the NAT.'],
  'learn': 'Private connectivity is a cost and a security change at once, and both need the same measurement to be believable.'},
 {'title': 'A network audit you can run weekly',
  'brief': 'Write a script that finds subnets with a default route and reports what runs in them, security groups open to the world, and VPCs without flow logs.',
  'time': 'An evening',
  'stack': 'AWS CLI or boto3, a scheduler',
  'steps': [
   {'text': 'List subnets and their route tables, flagging the ones with 0.0.0.0/0 to an IGW.',
    'code': """describe-route-tables, join on association.subnet-id"""},
   {'text': 'List security groups with 0.0.0.0/0 on anything but 80 and 443.',
    'code': """-- IpPermissions with an open range on an unexpected port"""},
   {'text': 'List resources in public subnets by interface.',
    'code': """describe-network-interfaces, join subnet ids"""},
   {'text': 'Report the findings weekly with an owner field.',
    'code': """-- a report someone reads, not a dashboard nobody opens"""}],
  'done': ['A list of public subnets with the resources in them.', 'A list of open security groups with ports.', 'A list of VPCs without flow logs.', 'A weekly delivery that names an owner per finding.'],
  'learn': 'The network drifts by one change at a time, and the audit is what turns drift into a list you can act on.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "system design",
                   "debugging", "practical", "system design", "practical", "debugging"]

DIAGRAMS = {"concept": {
  'CIDR blocks and subnets: the arithmetic that has to be right': {
   'svg': chain([
    {'t': 'Pick a VPC range', 's': '10.20.0.0/16', 'f': 'fails here: a range that overlaps the office network'},
    {'t': 'Slice per zone', 's': 'a /24 in each availability zone', 'f': 'fails here: one zone, so a zone failure takes everything'},
    {'t': 'Reserve five', 's': 'AWS takes the first four and the last', 'f': 'fails here: a /28 sized for exactly 16 hosts'},
    {'t': 'Leave room to grow', 's': 'a bigger block than today', 'f': 'fails here: a range too small to add a subnet later'},
    {'t': 'Write it down', 's': 'one page, before creating', 'f': 'fails here: an undocumented plan nobody can extend'},
   ]),
   'caption': 'The address plan, and the five places it is decided wrongly.',
   'steps': steps(
    ('Pick a VPC range', 'a /16 gives 65,536 addresses', 'a range to slice', 'an overlap with an on-premises network is accepted at creation and breaks the VPN months later: check both sides first'),
    ('Slice per zone', 'each subnet lives in one availability zone', 'a zonal layout', 'a single-zone design survives nothing: two zones minimum for anything that must stay up'),
    ('Reserve five', 'AWS keeps the first four and the last address', 'usable capacity', 'a /28 gives eleven usable addresses, not sixteen: size for what you need plus five'),
    ('Leave room to grow', 'the second subnet is cheaper than a new VPC', 'a plan that extends', 'a /24 per tier fills quietly and a re-address is a migration: leave a factor of four'),
    ('Write it down', 'one page with the ranges and the tiers', 'a document others can use', 'an undocumented plan becomes a mystery the next engineer guesses at: the page is part of the build')),
  },
  'Route tables, the internet gateway and NAT': {
   'svg': chain([
    {'t': 'A subnet has a table', 's': 'one table, many routes', 'f': 'fails here: an implicit main table nobody chose'},
    {'t': 'Default route decides', 's': '0.0.0.0/0 to a target', 'f': 'fails here: no default route, so no outbound path'},
    {'t': 'IGW means public', 's': 'in and out', 'f': 'fails here: a private workload with an IGW route'},
    {'t': 'NAT means outbound only', 's': 'through a public subnet', 'f': 'fails here: a NAT in a subnet with no route out'},
    {'t': 'Read the table first', 's': 'before changing a rule', 'f': 'fails here: a security group edit for a routing problem'},
   ]),
   'caption': 'How a packet leaves a subnet, and the five ways the path is missing.',
   'steps': steps(
    ('A subnet has a table', 'and exactly one is associated', 'a routing decision', 'an unexamined main route table is a hidden default: name and document the association'),
    ('Default route decides', 'where everything unmatched goes', 'a path or nothing', 'no default route means no egress at all, and the symptom is a timeout rather than an error'),
    ('IGW means public', 'traffic both ways', 'a reachable subnet', 'a private workload with an IGW route is exposed: audit public subnets by route table, not by intent'),
    ('NAT means outbound only', 'from a public subnet', 'outbound-only egress', 'a NAT in a subnet that cannot reach the internet gives nothing: check the NAT\'s own route table'),
    ('Read the table first', 'it is the whole diagnosis', 'the answer in one call', 'editing a security group for a routing problem costs an hour: describe-route-tables first')),
  },
}}

VIDEOS = {
 'CIDR blocks and subnets: the arithmetic that has to be right': {'id': 'I_LXaIg6mkM', 'title': 'Understanding CIDR Block in AWS VPC : Classless Interdomain Routing', 'channel': 'Cloud Champ', 'length': '6:11', 'views': '60,515 views', 'why': 'The arithmetic done slowly with real blocks, which is the only way the /16 and /24 relationship sticks.'},
 'Route tables, the internet gateway and NAT': {'id': 'DSkO0ZJ8PxA', 'title': 'Understanding RouteTables in AWS', 'channel': 'CloudWolf AWS', 'length': '5:51', 'views': '13,317 views', 'why': 'Explains the table as a decision list and shows the public and private cases side by side. NAT gets a mention here and a dedicated video in the same channel.'},
 'Security groups and network ACLs: two different questions': {'id': 'Qrg0gsehllY', 'title': 'Security Groups and Network Access Control Lists (ACL)', 'channel': 'Digital Cloud Training', 'length': '15:09', 'views': '5,754 views', 'why': 'Long enough to cover the stateless return-path rule properly, which is the part that breaks production.'},
 'VPC peering, Transit Gateway and private connectivity': {'id': 'a55Iud-66q0', 'title': 'A Deep Dive into AWS Transit Gateway', 'channel': 'LearnCantrill', 'length': '14:02', 'views': '79,185 views', 'why': 'Covers the hub model and why peering stops scaling. Peering itself is a two-minute idea and is described in the page text.'},
 'VPC endpoints: keeping traffic off the internet': {'id': 'CMrFIv3a29w', 'title': 'AWS VPC ENDPOINT | INTERFACE ENDPOINT | GATEWAY ENDPOINT | Simplified Visually', 'channel': 'Pythoholic', 'length': '20:08', 'views': '68,010 views', 'why': 'The clearest diagram of what a gateway endpoint actually adds to a route table, which is the part that makes the cost saving real.'},
 'DNS inside a VPC: resolver, private zones and the flags': {'id': 'qCxfukA50y4', 'title': 'Route 53 Private Hosted Zones Explained: Private DNS for Your VPC (Demo)', 'channel': 'CloudDeepDive', 'length': '11:49', 'views': '17,805 views', 'why': 'A live demo of a private zone resolving inside a VPC. The enableDnsSupport and enableDnsHostnames flags are covered in the page text.'},
 'Flow logs and Reachability Analyzer: proving the path': {'id': '2PQIDssp9ts', 'title': 'AWS VPC Flow Logs: A Step-by-Step Tutorial - Part 21', 'channel': 'Rahul Wagh', 'length': '27:00', 'views': '29,283 views', 'why': 'Sets flow logs up end to end and reads real records, including the action field that decides between a rule and a route.'},
 'Designing a two-tier VPC and knowing where the load balancer sits': {'id': 'ApGz8tpNLgo', 'title': 'How to Create an AWS VPC with Public and Private Subnets', 'channel': 'Be A Better Dev', 'length': '12:40', 'views': '178,042 views', 'why': 'Builds exactly the layout this page argues for, including the NAT gateway and the route tables, so the shape is visible rather than described.'},
}
