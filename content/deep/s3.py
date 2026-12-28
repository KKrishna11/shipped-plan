# -*- coding: utf-8 -*-
"""Deep page: Amazon S3."""

from diagrams import chain, steps

PAGE = {
 "title": "Amazon S3",
 "standfirst": "S3 is a key value store for bytes with an HTTP interface, sold on durability and priced on the details. There are no directories, no rename and no partial writes, so the design work is in the key naming, the access path and the lifecycle rules that decide what the bill looks like in a year. The object model is small, and every surprise comes from forgetting it. Learn the object model once and the rest is arithmetic.",
 "what": {
  "plain": "Amazon Simple Storage Service stores objects inside buckets. An object is the bytes plus a key, some metadata and a content type, and the key is the entire path as one string. You write with a PUT, read with a GET, and list with a prefix. There is no server to size and no limit you will reach at a normal scale: a bucket holds effectively unlimited objects and a single object can be five terabytes. What you pay for is storage by class, requests by type, retrieval when a class charges for it, and bytes that leave. There is no server to patch and no capacity to plan, which is the whole attraction.",
  "picture": "Think of a warehouse with a single flat shelf and a label on every box. You can put a box on the shelf and take it off by label, quickly and from anywhere. You cannot rename a box in place, you cannot edit a corner of one, and listing the shelf by label prefix is a different operation from finding a box. S3 is that shelf, and the label is the design. Design the label well and the rest follows.",
  "aside": "The one property that shapes everything else: an object is immutable. A change is a new object replacing the old one, which is why versioning is cheap to turn on and why a rename is a copy and a delete. That single property explains versioning, replication, multipart and the cost of a rename. That immutability is also what makes replication and versioning straightforward: there is nothing to reconcile.",
 },
 "why": {
  "problem": "Files have to live somewhere that survives a disk failure, scales past one machine and can be served from many. A filesystem on a server fails all three tests the moment there are two servers, and a database is an expensive place to put megabytes of bytes it will never query. Object storage separates the bytes from the compute, which is what lets both scale on their own. The fix is architectural rather than a tuning exercise, which is why it is worth doing before the traffic arrives. Object storage answers that by making the bytes a service with an HTTP interface and a very large shelf.",
  "before": "Before object storage, the answer was a shared network filesystem or a block device attached to one machine, with a backup regime and a growing mount point. That works until the second application server needs the same files, at which point you either build a file server with its own availability problem or move the bytes into the database and regret it. The migration is usually one way, and it is usually worth it.",
  "aside": "The failure mode to name: treating S3 as a filesystem. Code that renames, appends or lists recursively will be slow, expensive and occasionally wrong, and none of those problems look like storage problems when they surface. The rule to carry into any design review: if the code renames an object, ask what it thinks a rename is.",
 },
 "concepts": [
  {"name": "What S3 is, and what it is not",
   "body": "S3 is an object store with an HTTP API, and the object model is the thing to internalise: a key maps to bytes, and every operation is a whole object operation. A PUT either creates or replaces the whole object, a GET returns the whole thing or a byte range of it, and there is no append, no in place edit and no rename. Listing is a separate operation with its own cost, paginated a thousand keys at a time. Since late 2020 the service is strongly consistent for reads after writes and for list operations, which removed the old cache-and-wait advice but did not change the object model. What it is not: a filesystem, a database, a message queue, or a place to put a lock. Each of those gets built on top of S3 with caveats, and each of those caveats is the interesting part. The label is the interface, and a good label is one a stranger can predict without reading your code.",
   "code": r"""# an object is bytes, a key, metadata and a content type
put_object(
    Bucket="assets-prod",
    Key="users/9f2a/avatar/2026-12-28.png",
    Body=data,
    ContentType="image/png",
    Metadata={"uploaded-by": "web"},
)

# what does not exist
# rename(key, new_key)      -> copy_object + delete_object
# append(key, bytes)        -> read, concatenate, write the whole object
# edit_byte_range(key, start, end) -> not a thing
# a directory               -> a prefix is just characters in a key""",
   "lang": "python"},
  {"name": "Buckets, keys and the flat namespace",
   "body": "A bucket is a container with a globally unique name, a region and a set of policies, and it is the unit of almost everything: access control, lifecycle rules, replication, logging and the bill. Inside it there are no directories. A key like users/9f2a/avatar.png contains slashes because you put them there, and the console draws them as folders by splitting on the delimiter, which is a display convention rather than a structure. That has two consequences worth designing around. Prefixes are how you list and how you scope a policy, so a key layout that starts with the tenant or the entity type makes both cheap. And key naming decides hot spots: sequential or timestamped prefixes concentrate request rates, while a hash prefix spreads them, which matters at very high request rates. A prefix that starts with the tenant makes listing, policies and lifecycle rules all cheap at once.",
   "code": r"""# a key layout that makes listing and policy easy
s3://assets-prod/tenant-9f2a/orders/ord_7f3a/receipt.pdf
s3://assets-prod/tenant-9f2a/exports/2026-12-28.csv

# the same bytes, badly laid out
s3://assets-prod/2026/12/28/9f2a/ord_7f3a.pdf   # listing by tenant is a full scan

# list one prefix, a thousand keys per page
paginator = client.get_paginator("list_objects_v2")
for page in paginator.paginate(Bucket="assets-prod", Prefix="tenant-9f2a/orders/"):
    for obj in page.get("Contents", []):
        print(obj["Key"], obj["Size"])""",
   "lang": "python"},
  {"name": "Objects, metadata, multipart and the size ceiling",
   "body": "An object can be up to five terabytes, but a single PUT is capped at five gigabytes, so anything larger has to be uploaded in parts with the multipart API, which is also worth using above roughly a hundred megabytes for the resumability alone. Multipart changes what the ETag means: for a multipart upload it is a hash of the part hashes with a suffix, not the MD5 of the object, so integrity checks have to use the checksum headers rather than comparing ETags. User metadata is a small set of key value pairs attached at write time, limited to about two kilobytes, and it is returned with a HEAD request, which makes it useful for small facts and wrong for anything large. System metadata such as content type and cache control matters more than people expect: a missing content type means a browser download instead of an image, and a missing cache control means every request comes back to the bucket. Size is a design parameter: past a hundred megabytes, multipart is not an optimisation, it is the only way the upload survives a flaky connection.",
   "code": r"""# multipart for anything large, with resumability
mpu = client.create_multipart_upload(Bucket="assets-prod", Key="video/raw.mp4",
                                     ContentType="video/mp4")
parts = []
for i, chunk in enumerate(chunks_of(data, 8 * 1024 * 1024), start=1):
    r = client.upload_part(Bucket="assets-prod", Key="video/raw.mp4",
                           UploadId=mpu["UploadId"], PartNumber=i, Body=chunk)
    parts.append({"ETag": r["ETag"], "PartNumber": i})
client.complete_multipart_upload(Bucket="assets-prod", Key="video/raw.mp4",
                                 UploadId=mpu["UploadId"], MultipartUpload={"Parts": parts})

# ETag is not the MD5 once multipart is in play
head = client.head_object(Bucket="assets-prod", Key="video/raw.mp4")
# head["ETag"] -> "5d41402abc4b2a76b9719d911017c592-3"  (three parts, not a hash)""",
   "lang": "python"},
  {"name": "Storage classes and lifecycle rules",
   "body": "The class decides the price per gigabyte, the price per request, the retrieval cost and a minimum storage duration. Standard is the default and the most expensive per gigabyte with no retrieval fee. Standard-IA and One Zone-IA are cheaper to store and charge per gigabyte retrieved, with a thirty day minimum, which makes them wrong for objects read often or deleted quickly. Intelligent-Tiering moves objects between tiers on its own for a small monitoring fee and is the safe default for unpredictable access. The Glacier classes trade retrieval time for a much lower storage price, from milliseconds to hours, with minimum durations of ninety to a hundred and eighty days. A lifecycle rule is what makes the choice automatic: transition to a colder class after so many days, expire after so many, and abort incomplete multipart uploads, which is the rule people forget and the one that quietly costs money. Every class is a bet about how often the object will be read and how long it will live, and the minimum duration is the price of being wrong.",
   "code": r"""LifecycleConfiguration:
  Rules:
    - ID: logs
      Filter: { Prefix: "logs/" }
      Transitions:
        - { Days: 30, StorageClass: STANDARD_IA }
        - { Days: 90, StorageClass: GLACIER_IR }
        - { Days: 365, StorageClass: DEEP_ARCHIVE }
      Expiration: { Days: 2555 }
      AbortIncompleteMultipartUpload: { DaysAfterInitiation: 7 }
    - ID: uploads
      Filter: { Prefix: "tmp/" }
      Expiration: { Days: 3 }""",
   "lang": "yaml"},
 ],
}

MORE = [
  {"name": "Presigned URLs and direct uploads",
   "body": "A presigned URL is a URL with the signature of a credential embedded in it, valid for a limited time, that grants exactly the operation and key it was signed for. It exists so that bytes can move between a browser and the bucket without passing through your application, which removes the double transfer, the memory pressure and the bandwidth bill of proxying uploads. The rules that matter: the URL expires, the maximum is seven days when signed with long lived credentials and shorter with temporary ones, and anyone holding it can do that one thing until it does. Sign the smallest operation you can, put the size and content type into the signature where the SDK allows it, and never sign a wildcard key or a delete. For browser uploads the bucket also needs a CORS rule that allows the origin and the method, which is the step that produces the confusing failure when it is missing. The URL is the permission, so its lifetime is the permission's lifetime and its scope is the permission's scope.",
   "code": r"""url = client.generate_presigned_url(
    "put_object",
    Params={"Bucket": "uploads-prod", "Key": f"incoming/{uuid4()}.jpg",
            "ContentType": "image/jpeg"},
    ExpiresIn=300,
)
# the browser PUTs the bytes straight to S3, the app never sees them

CORSConfiguration:
  CORSRules:
    - AllowedOrigins: ["https://app.example.com"]
      AllowedMethods: ["PUT"]
      AllowedHeaders: ["content-type"]
      MaxAgeSeconds: 3000

# what not to sign
# generate_presigned_url("delete_object", Params={"Bucket": "b", "Key": "k"})  # never
# generate_presigned_url("put_object", Params={"Key": "*"})  # not a thing, and never""",
   "lang": "python"},
  {"name": "Versioning, replication and delete markers",
   "body": "Versioning keeps every version of an object and gives each one a version id, which turns an overwrite into a new version and a delete into a delete marker: the object disappears from a normal GET while the previous versions remain, recoverable by id. Suspending versioning does not delete the old versions, it only stops new ones being created, which surprises people who expected a clean up. Replication copies objects to another bucket, in the same region or another one, and it requires versioning on both sides; delete markers are not replicated by default, so a delete in the source leaves the replica in place, which is either the safety property you wanted or a surprise depending on what you assumed. The pair together is the cheapest protection against an accidental delete or a bad overwrite, and it is also the reason a bucket's storage bill can exceed the size of its current contents. Versioning and replication are the two features that turn an accidental delete into an inconvenience, and both cost storage forever unless a rule says otherwise.",
   "code": r"""# delete without losing the data
client.delete_object(Bucket="assets-prod", Key="tenant-9f2a/receipt.pdf")
# creates a delete marker; the object is gone from GET, the versions remain

# recover the previous version
versions = client.list_object_versions(Bucket="assets-prod", Prefix="tenant-9f2a/receipt.pdf")
old = [v for v in versions["Versions"] if not v["IsLatest"]][0]
client.copy_object(Bucket="assets-prod", Key="tenant-9f2a/receipt.pdf",
                   CopySource={"Bucket": "assets-prod", "Key": "tenant-9f2a/receipt.pdf",
                               "VersionId": old["VersionId"]})

# replication needs versioning on both buckets
ReplicationConfiguration:
  Role: arn:aws:iam::123456789012:role/s3-replication
  Rules:
    - Status: Enabled
      Prefix: ""
      Destination: { Bucket: arn:aws:s3:::assets-prod-dr, StorageClass: STANDARD_IA }""",
   "lang": "python"},
  {"name": "Access control: policies, roles and block public access",
   "body": "Three mechanisms overlap and the modern answer is to use one of them. IAM policies attach to a principal and say what it may do; bucket policies attach to the bucket and say who may do what to it, including anonymous principals; ACLs are the legacy per object grant list and are disabled by default on new buckets, which is the right setting. Block Public Access sits above all of them as a set of four switches that refuse public policies and public ACLs regardless of what anyone writes, and leaving it on is the single most effective protection against the mistake that makes headlines. The pattern that scales is a role per workload with a policy scoped to one prefix, no long lived keys in code, and presigned URLs for anything a browser needs. Bucket policies still have their place: cross account access and forcing encryption in transit. One mechanism for access, one for the browser, and a switch that makes the public case impossible by accident.",
   "code": r"""# the workload's role, scoped to one prefix
{"Effect": "Allow",
 "Action": ["s3:GetObject", "s3:PutObject"],
 "Resource": "arn:aws:s3:::assets-prod/tenant-9f2a/*"}

# the bucket, refusing anything unencrypted and any non TLS request
{"Effect": "Deny",
 "Principal": "*",
 "Action": "s3:*",
 "Resource": ["arn:aws:s3:::assets-prod", "arn:aws:s3:::assets-prod/*"],
 "Condition": {"Bool": {"aws:SecureTransport": "false"}}}

# and the switches that make a public bucket impossible by accident
aws s3api put-public-access-block --bucket assets-prod \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true""",
   "lang": "python"},
  {"name": "Durability, cost and the eleven nines",
   "body": "The eleven nines figure is durability, not availability: it says the probability of losing an object in a year is about one in a hundred billion, because each object is stored redundantly across multiple facilities with erasure coding and continuously checked for corruption. Availability is a different and much smaller number, and it is what an outage costs you. The bill has four parts that behave differently: storage per gigabyte per month by class, requests priced by type with PUTs far more expensive than GETs, retrieval charges for the infrequent and archive classes, and data transfer out which is usually the largest surprise. The levers are lifecycle rules that move objects to the right class at the right age, aborting incomplete multipart uploads, avoiding a proxy in the data path, and knowing that a listing costs more than a GET of one key. A bucket with versioning on and no expiry rule pays for every version forever. Durability protects the bytes, availability protects the request, and the bill protects nothing: it just records the decisions you made.",
   "code": r"""# the four lines on the bill
Storage        per GiB-month, by class
Requests       PUT/COPY/POST/LIST priced higher than GET
Retrieval      Standard-IA, One Zone-IA and Glacier classes
Transfer out   to the internet, and cross region

# the levers, in order of effect
# 1. a lifecycle rule per prefix, including AbortIncompleteMultipartUpload
# 2. the right class for the access pattern, not the cheapest class
# 3. presigned uploads instead of a proxy through the app
# 4. versioning with an expiry for noncurrent versions
NoncurrentVersionExpiration: { NoncurrentDays: 30 }""",
   "lang": "yaml"},

  {'name': "Consistency, conditional writes and the lost update",
   'body': "S3 is strongly consistent for reads, overwrites and list operations, so a GET after a PUT sees the new bytes and a LIST after a DELETE does not show the object. That fixed the old cache-and-wait advice, and it did not make S3 a place for coordination: two writers can still read the same version and both write back, and the second write wins silently. The tool for that is a conditional write. `If-None-Match: *` creates a key only when it does not exist, which is a usable lock or claim; `If-Match` with the ETag you read replaces an object only if nobody changed it since, which turns a lost update into a 412 you can retry. Both are per object and both are cheap, and together they cover the small amount of coordination object storage actually needs. The mistake: building a queue or a counter on read-modify-write, because the read is consistent and the pair is not atomic, so two workers both process the same job and both write the same result.",
   'code': "import boto3\nfrom botocore.exceptions import ClientError\n\ns3 = boto3.client(\"s3\")\n\n# a read after a write sees the new bytes: S3 is strongly consistent now\ns3.put_object(Bucket=\"assets-prod\", Key=\"tenant-9f2a/config.json\", Body=b\"{}\")\nbody = s3.get_object(Bucket=\"assets-prod\", Key=\"tenant-9f2a/config.json\")[\"Body\"].read()\n\n# two writers, one winner: create the key only if it does not exist yet\ntry:\n    s3.put_object(Bucket=\"jobs-prod\", Key=\"lock/export-2026-12-28\", Body=b\"\",\n                  IfNoneMatch=\"*\")\n    print(\"claimed the job\")\nexcept ClientError as e:\n    if e.response[\"Error\"][\"Code\"] == \"PreconditionFailed\":\n        print(\"someone else claimed it first\")\n    else:\n        raise\n\n# replace only if nobody changed the object since you read it\nhead = s3.head_object(Bucket=\"assets-prod\", Key=\"tenant-9f2a/config.json\")\netag = head[\"ETag\"]\ntry:\n    s3.put_object(Bucket=\"assets-prod\", Key=\"tenant-9f2a/config.json\",\n                  Body=b'{\"version\": 2}', IfMatch=etag)\nexcept ClientError as e:\n    if e.response[\"Error\"][\"Code\"] == \"PreconditionFailed\":\n        print(\"the object changed under us: re-read, merge, retry\")\n    else:\n        raise",
   'lang': "python"},
  {'name': "Encryption at rest: SSE-S3, SSE-KMS and SSE-C",
   'body': "Every object is encrypted at rest by default, and the choice that matters is who holds the key. SSE-S3 uses keys AWS manages: nothing to configure, no key policy to get wrong, and no audit of an individual read. SSE-KMS uses a key in KMS, which brings a key policy that can be scoped per account or per role, a CloudTrail entry for every use, and a service quota on requests per key that a busy bucket can reach; a bucket key brings the KMS calls down by letting S3 reuse one data key per bucket. SSE-C is the third case, where the client sends the key on every request and AWS never stores it, which means losing the key loses the data and every request must be HTTPS. Encryption in transit is separate and comes from the endpoint: the bucket policy that denies requests where `aws:SecureTransport` is false is the line people forget. The mistake: turning on SSE-KMS with the default key and then discovering the key policy lets every principal in the account decrypt, which is encryption without any of the access control it was meant to add.",
   'code': "import json\nimport boto3\n\ns3 = boto3.client(\"s3\")\n\n# SSE-S3: AWS managed keys, nothing to configure, on by default for new buckets\ns3.put_object(Bucket=\"assets-prod\", Key=\"a.txt\", Body=b\"hi\",\n              ServerSideEncryption=\"AES256\")\n\n# SSE-KMS: your key, your key policy, and every decrypt in CloudTrail\ns3.put_object(Bucket=\"assets-prod\", Key=\"b.txt\", Body=b\"hi\",\n              ServerSideEncryption=\"aws:kms\",\n              SSEKMSKeyId=\"arn:aws:kms:ap-south-1:111122223333:key/1234abcd-12ab-34cd-56ef-1234567890ab\",\n              BucketKeyEnabled=True)\n\n# a bucket policy that refuses any write that is not encrypted with that key\npolicy = {\n    \"Version\": \"2012-10-17\",\n    \"Statement\": [{\n        \"Sid\": \"DenyUnencryptedPut\",\n        \"Effect\": \"Deny\",\n        \"Principal\": \"*\",\n        \"Action\": \"s3:PutObject\",\n        \"Resource\": \"arn:aws:s3:::assets-prod/*\",\n        \"Condition\": {\"StringNotEquals\": {\n            \"s3:x-amz-server-side-encryption\": \"aws:kms\"}},\n    }],\n}\ns3.put_bucket_policy(Bucket=\"assets-prod\", Policy=json.dumps(policy))\n\n# what each mode means for the person debugging at 2am\nMODES = {\n    \"AES256\": \"AWS holds the key, you cannot audit a read\",\n    \"aws:kms\": \"your key policy decides, CloudTrail records each use\",\n    \"SSE-C\": \"the client sends the key with every request, HTTPS only\",\n}",
   'lang': "python"},
  {'name': "Event notifications and the exactly-once illusion",
   'body': "A bucket can notify an SQS queue, an SNS topic or a Lambda function when an object is created or removed, filtered by prefix and suffix. The delivery contract is at least once: the same event can arrive twice, events can arrive out of order, and a burst can be delayed. The payload is a wrapper with a `Records` array, and the key inside it is URL encoded, which is why a file with a space or a plus in its name looks wrong in the consumer until you decode it. The practical design is to treat the event as a hint and the bucket as the truth: the handler does an idempotent unit of work keyed by the object's key and ETag, and a periodic list reconciles anything the events missed. That reconciliation is not paranoia, it is the only way to answer 'did we process every file' without trusting a queue. The mistake: assuming one event per object, so a duplicate delivery sends a second email or charges a card twice, and the bug appears only under retry, which is the day the queue is busiest.",
   'code': "import json\nimport boto3\nfrom urllib.parse import unquote_plus\n\ns3 = boto3.client(\"s3\")\n\n# the bucket tells a queue when an object lands under a prefix\ns3.put_bucket_notification_configuration(\n    Bucket=\"uploads-prod\",\n    NotificationConfiguration={\n        \"QueueConfigurations\": [{\n            \"QueueArn\": \"arn:aws:sqs:ap-south-1:111122223333:uploads\",\n            \"Events\": [\"s3:ObjectCreated:*\"],\n            \"Filter\": {\"Key\": {\"FilterRules\": [\n                {\"Name\": \"prefix\", \"Value\": \"incoming/\"}]}},\n        }]\n    },\n)\n\n# what the consumer receives is a wrapper around the event, not the event\ndef key_from_message(message_body: str) -> str:\n    event = json.loads(message_body)\n    record = event[\"Records\"][0][\"s3\"][\"object\"][\"key\"]\n    return unquote_plus(record)          # the key arrives URL encoded\n\n# and the consumer has to be idempotent: the same event can arrive twice,\n# and an event can be late or missing, so a list is the source of truth\ndef reconcile(client, bucket: str, prefix: str) -> set:\n    keys = set()\n    paginator = client.get_paginator(\"list_objects_v2\")\n    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):\n        for obj in page.get(\"Contents\", []):\n            keys.add(obj[\"Key\"])\n    return keys",
   'lang': "python"},
  {'name': "CloudFront, origin access and the headers on the object",
   'body': "The usual production shape is a private bucket behind a CDN: the bucket blocks all public access, a bucket policy allows only the distribution's service principal with a condition on its ARN, and the distribution reads through an origin access control. Nothing about the object is public, and the edge is the only path. Two consequences follow. The cache headers live on the object, in `Cache-Control` and `Content-Type`, because the edge obeys what the origin sends: a hashed asset gets a year and immutable, an HTML entry point gets a short life or a revalidation. And invalidation is a cost and a delay, so the versioned filename is the mechanism, not the invalidation. Signed URLs and signed cookies belong to the distribution, not the bucket, which is how a private report is served to one person for ten minutes. The mistake: leaving the bucket public because the CDN 'handles it', which makes every object reachable by its URL and makes the CDN a performance feature rather than an access control.",
   'code': "import json\nimport boto3\n\ns3 = boto3.client(\"s3\")\n\n# the bucket stays private, and one distribution is the only reader\ns3.put_public_access_block(\n    Bucket=\"site-prod\",\n    PublicAccessBlockConfiguration={\n        \"BlockPublicAcls\": True,\n        \"IgnorePublicAcls\": True,\n        \"BlockPublicPolicy\": True,\n        \"RestrictPublicBuckets\": True,\n    },\n)\n\npolicy = {\n    \"Version\": \"2012-10-17\",\n    \"Statement\": [{\n        \"Effect\": \"Allow\",\n        \"Principal\": {\"Service\": \"cloudfront.amazonaws.com\"},\n        \"Action\": \"s3:GetObject\",\n        \"Resource\": \"arn:aws:s3:::site-prod/*\",\n        \"Condition\": {\"StringEquals\": {\n            \"AWS:SourceArn\":\n                \"arn:aws:cloudfront::111122223333:distribution/EDFDVBD6EXAMPLE\"}},\n    }],\n}\ns3.put_bucket_policy(Bucket=\"site-prod\", Policy=json.dumps(policy))\n\n# the edge obeys the headers you set here, so they belong on the object\ns3.put_object(Bucket=\"site-prod\", Key=\"assets/app.7f3a.js\",\n              Body=b\"console.log(1)\",\n              ContentType=\"application/javascript\",\n              CacheControl=\"public, max-age=31536000, immutable\")\n\ns3.put_object(Bucket=\"site-prod\", Key=\"index.html\", Body=b\"<html></html>\",\n              ContentType=\"text/html\",\n              CacheControl=\"public, max-age=0, must-revalidate\")",
   'lang': "python"},
  {'name': "Object Lock, retention and legal hold",
   'body': "Object Lock is WORM for a bucket: an object can carry a retain-until date, and until that date it cannot be overwritten or deleted. It requires versioning, and it can only be switched on when the bucket is created, which is the detail that makes a retrofit a migration. There are two modes. Governance mode can be bypassed by a principal with an explicit permission, so it protects against accident and not against an administrator. Compliance mode cannot be shortened or bypassed by anyone, including the account root, so the retention date is a decision to make carefully and the only exit is waiting. A legal hold is a separate flag with no date: it survives the retention date and is removed by a person, which is what a litigation instruction needs. The mistake: turning on compliance mode with a long retention as a safety measure, then discovering that a mislabelled object cannot be deleted for seven years and the only fix is a new bucket and a new key prefix.",
   'code': "from datetime import datetime, timedelta, timezone\nimport boto3\n\ns3 = boto3.client(\"s3\")\n\n# object lock is a bucket setting that can only be made at creation\ns3.create_bucket(\n    Bucket=\"audit-prod\",\n    CreateBucketConfiguration={\"LocationConstraint\": \"ap-south-1\"},\n    ObjectLockEnabledForBucket=True,\n)\n\n# compliance mode: nobody, including the account owner, can shorten this\nretain_until = datetime.now(timezone.utc) + timedelta(days=2555)\ns3.put_object(\n    Bucket=\"audit-prod\",\n    Key=\"invoices/2026/12/inv-001.pdf\",\n    Body=b\"%PDF-1.4\",\n    ObjectLockMode=\"COMPLIANCE\",\n    ObjectLockRetainUntilDate=retain_until,\n)\n\n# a legal hold is separate from retention, and survives the retention date\ns3.put_object_legal_hold(\n    Bucket=\"audit-prod\",\n    Key=\"invoices/2026/12/inv-001.pdf\",\n    LegalHold={\"Status\": \"ON\"},\n)\n\n# governance mode is the one a privileged role can lift, with a bypass\nGOVERNANCE = {\n    \"ObjectLockMode\": \"GOVERNANCE\",\n    \"ObjectLockRetainUntilDate\": retain_until,\n}",
   'lang': "python"},
  {'name': "Integrity: checksums, ETag and Content-MD5",
   'body': "The ETag is the field everyone reaches for and the one that lies most often. For a simple PUT of an object with no KMS key it is the MD5 of the bytes. For a multipart upload it is a hash of the part hashes with a dash and the part count appended, so comparing it to the MD5 of the file always fails. Under SSE-KMS it is not a content hash at all. The reliable mechanism is the checksum: send `ChecksumAlgorithm` and S3 computes and stores it, then ask for it on read with `ChecksumMode` and the SDK verifies the bytes it received. That is what makes a download trustworthy on a flaky connection, and it is what a multipart upload needs, because the ETag cannot serve as one. Content-MD5 still exists for a whole-object check on a single PUT. The mistake: a migration script that compares ETags between two buckets to prove the copy, which passes for small objects and fails for every object over the multipart threshold, so the verification quietly stops meaning anything.",
   'code': "import hashlib\nimport boto3\n\ns3 = boto3.client(\"s3\")\n\npayload = b\"the bytes we are about to store\"\n\n# let S3 compute and store a checksum, then compare it on the way out\nput = s3.put_object(Bucket=\"assets-prod\", Key=\"doc.bin\", Body=payload,\n                    ChecksumAlgorithm=\"SHA256\")\nstored = put[\"ChecksumSHA256\"]\n\nhead = s3.head_object(Bucket=\"assets-prod\", Key=\"doc.bin\", ChecksumMode=\"ENABLED\")\nassert head[\"ChecksumSHA256\"] == stored\n\n# the ETag is a content hash only in the simple case\nlocal_md5 = hashlib.md5(payload).hexdigest()\netag = head[\"ETag\"].strip('\"')\nassert etag == local_md5          # single part, no KMS key, so MD5\n\n# multipart: \"<hash of the part hashes>-<part count>\", not the object MD5\n# SSE-KMS: not a content hash at all, so compare the checksum field instead",
   'lang': "python"},
  {'name': "Access logs, inventory and finding what costs money",
   'body': "Two different questions need two different tools. Who read this object, and when, is a log question: server access logs are delivered to a target bucket in batches, best effort, with a delay measured in hours, and CloudTrail data events cover the management and object level calls with a different cost and retention. How much do I have, of what, and in which class is an inventory question: a daily or weekly report of every object with its size, class and last modified date, written to a bucket as CSV or Parquet. The inventory is what answers 'which prefix is 80 percent of the bill', which the console cannot do at scale and a list cannot do without reading everything. Both cost money and neither is on by default. The mistake: turning on access logging for every bucket to satisfy an audit, then paying for the logs to be stored and never reading them, when the audit actually needed CloudTrail data events on one prefix for one quarter.",
   'code': "import boto3\n\ns3 = boto3.client(\"s3\")\n\n# server access logs: delivered late and best effort, and they cost storage too\ns3.put_bucket_logging(\n    Bucket=\"assets-prod\",\n    BucketLoggingStatus={\n        \"LoggingEnabled\": {\n            \"TargetBucket\": \"logs-prod\",\n            \"TargetPrefix\": \"s3-access/assets-prod/\",\n        }\n    },\n)\n\n# an inventory is a scheduled report of every object, its size and its class\ns3.put_bucket_inventory_configuration(\n    Bucket=\"assets-prod\",\n    Id=\"daily-csv\",\n    InventoryConfiguration={\n        \"Id\": \"daily-csv\",\n        \"IsEnabled\": True,\n        \"Destination\": {\"S3BucketDestination\": {\n            \"AccountId\": \"111122223333\",\n            \"Bucket\": \"arn:aws:s3:::reports-prod\",\n            \"Format\": \"CSV\",\n            \"Prefix\": \"inventory/assets-prod/\",\n        }},\n        \"Schedule\": {\"Frequency\": \"Daily\"},\n        \"IncludedObjectVersions\": \"Current\",\n        \"OptionalFields\": [\"Size\", \"LastModifiedDate\", \"StorageClass\"],\n    },\n)\n\n# the report answers the question the console cannot: what is the biggest thing\ndef top_objects(rows: list) -> list:\n    return sorted(rows, key=lambda row: int(row[\"Size\"]), reverse=True)[:20]",
   'lang': "python"},
  {'name': "Request rate, prefixes and why the key layout is performance",
   'body': "S3 scales request rate per prefix, so a key layout that starts with the tenant or the entity spreads load naturally, while one that starts with a timestamp puts every write of the current second into the same prefix. Sequential keys are fine at ordinary rates and become the bottleneck in a burst, which is why a random or hashed component in the prefix is a common fix for a firehose. The second half of performance is the shape of each request: one PUT of a small object is cheap and a thousand of them is a thousand round trips, so batching and concurrency matter more than any single call, and a large object wants multipart with parallel parts. Listing is a separate and slower operation that returns a thousand keys per page, so a design that lists to answer a question at request time does not scale. The mistake: a nightly job that lists a prefix of ten million keys to find the hundred it needs, which is both slow and billed, when the key design could have put those hundred under their own prefix.",
   'code': "from concurrent.futures import ThreadPoolExecutor\nimport boto3\n\ns3 = boto3.client(\"s3\")\n\n# a prefix is the unit of request rate, so spread keys across prefixes\ndef key_for(tenant: str, n: int) -> str:\n    return \"%s/%06d.json\" % (tenant, n)\n\ndef upload(i: int) -> None:\n    s3.put_object(Bucket=\"events-prod\", Key=key_for(\"tenant-9f2a\", i), Body=b\"{}\")\n\nwith ThreadPoolExecutor(max_workers=16) as pool:\n    list(pool.map(upload, range(200)))\n\n# listing is a separate cost from reading: paginate once, never per object\npaginator = s3.get_paginator(\"list_objects_v2\")\ncount = 0\nfor page in paginator.paginate(Bucket=\"events-prod\", Prefix=\"tenant-9f2a/\"):\n    count += page.get(\"KeyCount\", 0)\nprint(count)\n\n# large objects want multipart: parallel parts, and a resume that works\ndef part_size(total_bytes: int) -> int:\n    # at least 8 MiB per part, and the part count stays small\n    return max(8 * 1024 * 1024, total_bytes // 1000)\n\nprint(part_size(5 * 1024 * 1024 * 1024))",
   'lang': "python"},
  {'name': "A data lake on S3: partitions, formats and small files",
   'body': "A lake is a key layout plus a table format, and the layout decides the query cost. Partition by the column the queries filter on, usually the date, because the partition is a prefix and a prefix is what lets the engine skip objects instead of reading them. Use a columnar format such as Parquet, so a query that needs three columns does not read thirty, and compress it. Keep files large: thousands of small files cost a request each and dominate the query time, which is the small file problem, and the fix is compaction into bigger files on a schedule rather than more partitions. Above that sits a table format that tracks which files belong to the table and when they changed, which is what makes a lake queryable without a full listing. The mistake: partitioning by a high-cardinality column such as user id, which produces millions of tiny partitions, makes every query plan expensive, and costs more in requests than it saves in bytes.",
   'code': "import boto3\n\ns3 = boto3.client(\"s3\")\n\n# partition by the column you filter on: the prefix is what prunes the scan\ns3.put_object(\n    Bucket=\"lake-prod\",\n    Key=\"orders/year=2026/month=12/day=28/part-0001.parquet\",\n    Body=b\"PAR1\",\n    ContentType=\"application/octet-stream\",\n)\n\n# the small file problem: a thousand 40 KB files are a thousand requests\ndef too_small(rows: list, min_bytes: int = 64 * 1024) -> list:\n    return [row for row in rows if int(row[\"Size\"]) < min_bytes]\n\n# a day of events, compacted into a few files instead of thousands\nrows = [\n    {\"Key\": \"orders/year=2026/month=12/day=28/part-0001.parquet\", \"Size\": \"5242880\"},\n    {\"Key\": \"orders/year=2026/month=12/day=28/part-0002.parquet\", \"Size\": \"4194304\"},\n    {\"Key\": \"orders/year=2026/month=12/day=28/evt-0001.json\", \"Size\": \"40960\"},\n]\nprint([row[\"Key\"] for row in too_small(rows)])",
   'lang': "python"},
  {'name': "Restoring from an archive class",
   'body': "The archive classes are cheap to store and slow to read, and the workflow is a two step. A GET on an archived object fails, so you first call RestoreObject with a number of days and a retrieval tier, and the job makes a temporary readable copy. The copy expires after those days and the archived bytes stay archived, so the next read needs another restore, which is the part that surprises a team that restored once during an incident and assumed it was now a normal object. The tiers trade time for money: minutes to hours for the flexible classes, and hours for the deepest archive, with only the slower tiers available there. The design consequence is that an archive class is right for data with a known retrieval pattern, such as compliance copies and old logs, and wrong for anything a user might ask for, because a support request becomes a multi-hour wait. The mistake: putting an application's uploads into a deep archive class to save on storage, then finding that a customer cannot download their own file until tomorrow.",
   'code': "import boto3\n\ns3 = boto3.client(\"s3\")\n\n# an archived object cannot be read until a restore job has made a copy\ns3.restore_object(\n    Bucket=\"archive-prod\",\n    Key=\"logs/2024/app.log.gz\",\n    RestoreRequest={\"Days\": 3, \"GlacierJobParameters\": {\"Tier\": \"Standard\"}},\n)\n\n# the temporary copy expires after the days you asked for, and the\n# archived bytes stay archived, so the next read needs another restore\ndef restore_state(key: str) -> str:\n    head = s3.head_object(Bucket=\"archive-prod\", Key=key)\n    header = head.get(\"Restore\", \"\")\n    if 'ongoing-request=\"true\"' in header:\n        return \"running\"\n    if 'ongoing-request=\"false\"' in header:\n        return \"ready\"\n    return \"not restored\"\n\nprint(restore_state(\"logs/2024/app.log.gz\"))",
   'lang': "python"},
  {'name': "When S3 is the wrong store",
   'body': "S3 is the default for bytes and the wrong answer for four things. It is wrong when the consumer needs a filesystem: rename, append, a lock, or a library that opens a path, which is a shared POSIX mount or a block device instead. It is wrong for rows you need to join, index and update in a transaction, which is a database, even if the database is small. It is wrong as a queue, because there is no atomic claim, no visibility timeout and no redelivery, so a worker that dies mid job leaves the object exactly where it was. And it is wrong for a working set that must be read with low latency many times per second by one process, where a local disk or a cache is the answer. The interview answer is a comparison, not a verdict: name the access pattern, then the store, then the cost of the mismatch. The mistake: building a work queue out of objects and a list call, which works in a demo, double processes under a retry, and has no way to say which item is being handled right now.",
   'code': "# the interview answer is a comparison, so keep the comparison in one place\nSTORES = {\n    \"millions of objects served over HTTP\": \"S3\",\n    \"a shared POSIX mount for many instances\": \"EFS\",\n    \"a Windows SMB share with Active Directory\": \"FSx for Windows File Server\",\n    \"a database's data files on one instance\": \"EBS\",\n    \"rows you need to join and index\": \"a relational database\",\n    \"a queue of work between services\": \"SQS\",\n}\n\ndef choose(need: str) -> str:\n    return STORES.get(need, \"S3\")\n\nprint(choose(\"rows you need to join and index\"))\nprint(choose(\"a shared POSIX mount for many instances\"))\n\n# and the properties that decide it, in the order they usually decide it\nPROPERTIES = [\n    \"does the consumer need to rename or append\",\n    \"does it need a filesystem API or an HTTP API\",\n    \"is the working set bigger than one machine\",\n    \"how long does a byte have to live\",\n]\nprint(len(PROPERTIES))",
   'lang': "python"}
  ]

PAGE["concepts"].extend(MORE)

PAGE["worked"] = [
 {"title": "The upload that went through the application server",
  "problem": "Users uploaded photos through an API endpoint that received the bytes and forwarded them to S3. At a few hundred concurrent uploads the instances ran out of memory, the bill showed the same bytes transferred twice, and a ten minute upload timed out at the load balancer. One line of application code created a public surface, and no pipeline check existed to catch it.",
  "steps": [
   {"text": "Measure where the bytes actually go, because the double transfer is the part that does not show up in the code.",
    "code": r"""# client -> app (upload) -> S3 (put)
# two transfers of every byte, plus a request held open for the whole upload"""},
   {"text": "Move the transfer to a presigned PUT, so the browser talks to the bucket and the API only hands out a URL.",
    "code": r"""@app.post("/uploads")
def create_upload(name: str, content_type: str):
    key = f"incoming/{uuid4()}.{name.rsplit('.', 1)[-1]}"
    url = client.generate_presigned_url("put_object",
        Params={"Bucket": "uploads-prod", "Key": key, "ContentType": content_type},
        ExpiresIn=300)
    return {"url": url, "key": key}"""},
   {"text": "Add the CORS rule the browser needs, and keep the bucket private so the presigned URL is the only door.",
    "code": r"""# CORS: AllowedOrigins https://app.example.com, AllowedMethods PUT
# Block Public Access: all four on"""},
   {"text": "Verify the object after the fact with a HEAD, and record the size in the database rather than trusting the client.",
    "code": r"""head = client.head_object(Bucket="uploads-prod", Key=key)
db.save(key=key, size=head["ContentLength"], content_type=head["ContentType"])"""},
  ],
  "final": "Proxying bytes through an application is the default because it is the obvious code, and it is the wrong shape: the app becomes a bottleneck, a memory consumer and a bandwidth bill. A presigned URL removes all three, and the CORS rule is the only piece that is easy to forget. The two extra sentences that make a key layout last: name the tenant first, and never encode a timestamp you would ever want to change. The versioned key plus a pointer is the pattern that removes the whole class of problem."},
 {"title": "The bucket that became public overnight",
  "problem": "A bucket holding customer invoices was reachable from the internet after a deploy. The application code had set a public-read ACL on objects to make a preview work, and nothing in the pipeline objected. The rule was correct in intent and wrong in scope, which is the usual shape of this mistake.",
  "steps": [
   {"text": "Find out what made it public, which is either an ACL on objects, a bucket policy, or both.",
    "code": r"""aws s3api get-bucket-acl --bucket invoices-prod
aws s3api get-bucket-policy --bucket invoices-prod | jq '.Policy'"""},
   {"text": "Turn on all four Block Public Access switches, which refuses public policies and ACLs regardless of who writes them.",
    "code": r"""aws s3api put-public-access-block --bucket invoices-prod \
  --public-access-block-configuration \
  BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"""},
   {"text": "Replace the preview path with a presigned GET, so the browser gets a short lived URL for one object instead of the world getting a permanent one.",
    "code": r"""url = client.generate_presigned_url("get_object",
    Params={"Bucket": "invoices-prod", "Key": key}, ExpiresIn=60)"""},
   {"text": "Make it un-repeatable: a config rule that alerts on a public bucket, and a policy check in the pipeline that fails on a public ACL.",
    "code": r"""# AWS Config rule: s3-bucket-public-read-prohibited
# CI: fail if any object ACL grants AllUsers"""},
  ],
  "final": "The ACL was one line in a preview feature and the exposure was the whole bucket. Block Public Access is the switch that makes the mistake impossible rather than unlikely, and a presigned URL is what the feature actually needed. If a listing is on a request path, the design has already gone wrong: keep an index in a database and use the bucket for the bytes. The versioned key plus a pointer is the pattern that removes the whole class of problem."},
 {"title": "The lifecycle rule that archived the wrong things",
  "problem": "A lifecycle rule moved everything under a prefix to Glacier after thirty days to save money. Six months later a support case needed a document from that prefix, the retrieval took four hours, and the retrieval bill for the month exceeded the storage saving. The operation is a copy and a delete, and the window between them is where the bug lives.",
  "steps": [
   {"text": "Read the rule as the service reads it: the filter, the transition days and the class.",
    "code": r"""aws s3api get-bucket-lifecycle-configuration --bucket docs-prod
# Filter: { Prefix: "" }  Transitions: [{ Days: 30, StorageClass: GLACIER }]"""},
   {"text": "Separate the data by access pattern, because a single rule for the whole bucket cannot be right.",
    "code": r"""# archive/      -> cold after 30 days, deep archive after 180
# active/       -> standard, no transition
# exports/      -> standard-ia after 7, expire after 90"""},
   {"text": "Account for the minimum storage duration and the retrieval cost before choosing the class, because a cheap class for a short lived object is more expensive.",
    "code": r"""# Glacier Flexible: 90 day minimum, retrieval in hours, per GiB retrieval fee
# Glacier Instant Retrieval: 90 day minimum, milliseconds, higher storage price
# Standard-IA: 30 day minimum, per GiB retrieval fee"""},
   {"text": "Add the rule that stops the quiet leak: abort incomplete multipart uploads, and expire noncurrent versions.",
    "code": r"""AbortIncompleteMultipartUpload: { DaysAfterInitiation: 7 }
NoncurrentVersionExpiration: { NoncurrentDays: 30 }"""},
  ],
  "final": "A lifecycle rule is a pricing decision applied automatically to every object that matches, so it needs the same review as a pricing page. Splitting by access pattern and remembering the minimum durations turns a saving into a saving rather than a later retrieval bill. A checksum recorded at write time and checked at read time is the difference between knowing and hoping."},
 {"title": "The rename that took eleven minutes",
  "problem": "Code moved a 4 GB file by copying it to a new key and deleting the old one. The operation took eleven minutes, doubled the storage for that period and occasionally failed halfway, leaving two copies. A parallel worker had the file open and read a truncated version.",
  "steps": [
   {"text": "Confirm what a rename actually is in S3: a server side copy plus a delete, in that order.",
    "code": r"""client.copy_object(Bucket="media-prod", Key="video/final.mp4",
                   CopySource={"Bucket": "media-prod", "Key": "video/raw.mp4"})
client.delete_object(Bucket="media-prod", Key="video/raw.mp4")"""},
   {"text": "Make the reference indirect, so the rename is a metadata change rather than a byte copy.",
    "code": r"""# the database holds the current key; the object keeps its immutable name
UPDATE assets SET s3_key = 'video/final.mp4' WHERE id = 'vid_19';
# the bytes never move"""},
   {"text": "If the bytes must move, do it server side and wait for the copy to finish before deleting anything.",
    "code": r"""client.get_waiter("object_exists").wait(
    Bucket="media-prod", Key="video/final.mp4")
client.delete_object(Bucket="media-prod", Key="video/raw.mp4")"""},
   {"text": "Keep readers on versioned keys, so a concurrent read never sees a half written object.",
    "code": r"""# write to video/final-{version}.mp4, then update the pointer
# readers resolve the pointer once and read an immutable object"""},
  ],
  "final": "A rename is a copy and a delete, so it costs bandwidth, takes time proportional to the size and has a window where two objects exist. The fix is almost always to stop renaming: keep the bytes immutable and move the pointer in a database. The cheapest class is the one that matches the access pattern, and the most expensive is the one chosen from the price list alone."},
]

PAGE["mistakes"] = [
 {"title": "Treating S3 as a filesystem",
  "wrong": r"""rename(old_key, new_key)          # a copy and a delete, minutes for a large object
list_all(prefix="")              # a paginated, billed listing of millions of keys""",
  "right": r"""# immutable keys plus a pointer row in the database
UPDATE assets SET s3_key = 'video/final.mp4' WHERE id = 'vid_19';""",
  "why": "An object is immutable, so a rename is a full copy, an append is a rewrite and a directory is a display convention. Code written against a filesystem model works on small files in development and produces slow, expensive, occasionally duplicating behaviour at scale. A bucket policy that names one principal and one prefix is the shape that survives an audit, and the shape that a reviewer can check in a diff."},
 {"title": "Leaving the bucket public to make one feature work",
  "wrong": r"""put_object(..., ACL="public-read")   # for a preview""",
  "right": r"""url = client.generate_presigned_url("get_object", Params={...}, ExpiresIn=60)""",
  "why": "A public object is public to everyone, permanently, and the ACL that made it is one line in a feature nobody remembers. Block Public Access plus presigned URLs makes the exposure impossible rather than unlikely, and it is what the feature needed in the first place. A lifecycle rule is the only part of the design that keeps acting after everyone has moved to the next project, which is why it deserves a review."},
 {"title": "Choosing a storage class by the price per gigabyte",
  "wrong": r"""# Glacier for objects deleted after two weeks
Transitions: [{ Days: 0, StorageClass: DEEP_ARCHIVE }]""",
  "right": r"""# the class has to match the access pattern and the minimum duration
# short lived objects stay in Standard; archive only what will live for months""",
  "why": "Every cold class has a minimum storage duration and a retrieval fee, so a cheap class applied to short lived or frequently read data costs more than Standard. The price list is per gigabyte per month, and the bill is the sum of four lines, not one. Versioning is cheap to enable and expensive to leave unbounded, so pair it with an expiry from the first day."},
 {"title": "Comparing ETags to check integrity after a multipart upload",
  "wrong": r"""assert head["ETag"] == hashlib.md5(data).hexdigest()""",
  "right": r"""assert head["ChecksumSHA256"] == expected   # or compare per part""",
  "why": "For a multipart object the ETag is a hash of the part hashes with a part count suffix, not the MD5 of the bytes, so the comparison fails for exactly the large uploads where integrity matters most. Use the checksum headers or verify each part. Multipart is also what makes a retry cheap: a failed part is one part, not a whole file."},
 {"title": "Forgetting the lifecycle rule for incomplete uploads",
  "wrong": r"""# abort on failure is left to the client, which sometimes does not run""",
  "right": r"""AbortIncompleteMultipartUpload: { DaysAfterInitiation: 7 }""",
  "why": "Parts of an abandoned multipart upload are stored and billed with nothing to show for them, and they are invisible in a normal object listing. One lifecycle rule per bucket removes a cost that otherwise grows silently for years."},
]

PAGE["interview"] = [
 {"q": "What is an object in S3, exactly?",
  "a": "The bytes, a key, a small set of user metadata and system metadata such as content type. It is immutable: a write replaces the whole object, and there is no partial update or append. A key is the entire path as one string, and the slashes in it are characters you chose. That is the whole model."},
 {"q": "How does consistency work in S3 now?",
  "a": "Strong read after write consistency for new objects and overwrites, and for list operations, since late 2020. A GET after a successful PUT returns the new object, and a LIST reflects it. That removed the old advice to wait, but it did not change the object model or the cost of listing. Consistency is not the problem it used to be."},
 {"q": "How would you let a browser upload a 200 MB file?",
  "a": "Presign a PUT, or a multipart upload, for a specific key and content type with a short expiry, allow the origin and method in CORS, and keep the bucket private. The application hands out the URL and never touches the bytes, which removes the double transfer and the memory pressure. The app stays out of the data path."},
 {"q": "What is the difference between Standard-IA and Glacier?",
  "a": "Both are cheaper to store and charge for retrieval. Standard-IA has a thirty day minimum and millisecond access, so it suits data read occasionally. Glacier classes have ninety to a hundred and eighty day minimums and retrieval measured in minutes to hours, so they suit archives and are wrong for anything a user waits for. Match the class to the access pattern."},
 {"q": "How do you stop a bucket becoming public by accident?",
  "a": "Block Public Access with all four switches on, ACLs disabled with bucket owner enforced, a bucket policy that only names specific principals, and a config rule that alerts on a public bucket. Presigned URLs cover the legitimate cases that make people reach for a public object. All four switches, every bucket."},
 {"q": "What happens when you delete an object in a versioned bucket?",
  "a": "A delete marker is created. The object disappears from a normal GET while the previous versions remain, recoverable by version id. Suspending versioning does not remove them. In a replicated bucket, delete markers are not replicated by default, so the replica keeps the object. The marker is the mechanism."},
 {"q": "How do you make an upload resumable?",
  "a": "Multipart upload: create the upload, send numbered parts, keep the returned ETags, and complete with the list. A failed part can be retried on its own, and an abandoned upload should be aborted or expired by a lifecycle rule so its parts stop being billed. Parts, ETags, and an abort rule."},
 {"q": "What is the eleven nines figure and what is it not?",
  "a": "Durability: the annual probability of losing an object is about one in a hundred billion, achieved with redundancy across facilities and erasure coding. It is not availability, which is a much smaller number and is what an outage costs you. Confusing the two is how people end up with no backup strategy. Durability is not availability."},
 {"q": "How do you keep the S3 bill under control?",
  "a": "Lifecycle rules per prefix for transitions, expiry and aborted uploads, the right class for the access pattern, presigned transfers instead of a proxy, versioning with an expiry for noncurrent versions, and a look at the four lines of the bill: storage, requests, retrieval and transfer out. Four lines, four levers."},
 {"q": "When would you not use S3 for files?",
  "a": "When you need to edit part of a file, when you need a POSIX filesystem, when the access pattern is a database query, or when the data must be transactional with a record in a database. S3 is the right home for bytes that are written once and read whole, and the wrong home for anything that behaves like a mutable file. Immutability is the constraint."},

  {'q': "How do you stop two writers overwriting each other in S3?", 'a': "Use a conditional write. `If-None-Match: *` creates a key only if it does not exist, which is a claim or a lock; `If-Match` with the ETag replaces the object only if it is unchanged since you read it, and returns 412 when it is not, which you retry after re-reading. Both are per object, and they are the only coordination S3 gives you."},
  {'q': "SSE-S3, SSE-KMS or SSE-C: what actually changes?", 'a': "SSE-S3 is AWS managed keys with nothing to configure and no per-read audit. SSE-KMS puts the key in KMS, so a key policy scopes who can decrypt, CloudTrail records each use, and requests per key are quota-limited, which bucket keys reduce. SSE-C means the client sends the key on every request, AWS stores nothing, and losing the key loses the data. Encryption in transit is separate: deny requests where aws:SecureTransport is false."},
  {'q': "What delivery guarantee do S3 event notifications give you?", 'a': "At least once, with possible duplicates, reordering and delay. The payload is a Records array and the key inside is URL encoded. So the handler must be idempotent, keyed by bucket, key and ETag, and a periodic list has to reconcile anything the events missed, because the bucket is the source of truth and the event is only a hint."},
  {'q': "How do you serve private files from S3 through a CDN?", 'a': "Keep the bucket private with public access blocked, allow only the distribution's service principal with a condition on its ARN, and read through an origin access control. Cache-Control and Content-Type live on the object because the edge obeys them, and private per-user access is a signed URL or cookie issued by the distribution, not a public object."},
  {'q': "What does Object Lock give you, and what can go wrong?", 'a': "WORM retention per object, requiring versioning and enabled only at bucket creation. Governance mode can be bypassed with an explicit permission; compliance mode cannot be shortened by anyone, including the account root. A legal hold is a separate undated flag. The failure is turning on compliance mode with a long retention for safety, then being unable to delete a mislabelled object for years."},
  {'q': "Is the ETag the MD5 of the object?", 'a': "Only for a single part PUT with no KMS key. A multipart upload's ETag is a hash of the part hashes with a dash and the part count, and under SSE-KMS it is not a content hash at all. For integrity, use the checksum: ChecksumAlgorithm on write and ChecksumMode on read, so the SDK verifies the bytes."},
  {'q': "How do you find out what is costing money in a bucket with a billion objects?", 'a': "Turn on an inventory report, which writes every object with size, storage class and last modified date to a bucket on a schedule, then aggregate by prefix and class. Listing the bucket is not an option at that scale, and the console cannot answer it. Access logs answer a different question, who read what, and CloudTrail data events cover the audited subset."},
  {'q': "Why does the key layout matter for throughput?", 'a': "Request rate scales per prefix, so keys that begin with a timestamp concentrate every concurrent write into one prefix while keys that begin with a tenant or a hash spread it. Prefixes also decide what a policy, a lifecycle rule and a list can scope cheaply. Listing is the slow operation, so a design that lists at request time to find a few keys does not scale."},
  {'q': "What is the small file problem in a lake on S3?", 'a': "Thousands of tiny objects cost a request each and dominate query time, so a query reads metadata instead of data. The fixes are fewer, larger files written by the job, compaction on a schedule, and partitioning only by the columns queries actually filter on. Partitioning by a high cardinality column makes it worse, not better."},
  {'q': "A user asks for a file stored in Glacier Deep Archive. What happens?", 'a': "The GET fails until a restore job completes. You call RestoreObject with a number of days and a tier, the job makes a temporary readable copy, and when those days expire the bytes are archived again. Deep Archive only offers the slow tiers, so the wait is hours, which is why that class is for data with a known retrieval pattern rather than for user files."},
  {'q': "When would you not put files in S3?", 'a': "When the consumer needs a filesystem, so rename, append or a POSIX path, which is a shared mount or a block device. When the data is rows you need to join and update transactionally, which is a database. When you need a queue with an atomic claim and redelivery. And when one process must read the same bytes many times per second with low latency, where a cache or a local disk wins."}
  ]

PAGE["practice"] = [
 {"task": "Build a presigned upload flow with a private bucket, a CORS rule and a server side verification step.",
  "good": "The browser uploads straight to S3, the API never sees the bytes, and the object's size and content type are confirmed by a HEAD rather than trusted from the client. Write the numbers down before and after, because the point of the exercise is the delta. If you cannot explain the result to someone else in two sentences, run it again."},
 {"task": "Add lifecycle rules to a bucket with three prefixes and predict the monthly bill change before you apply it.",
  "good": "Each rule matches an access pattern, aborted uploads expire, noncurrent versions expire, and your prediction is within a reasonable margin of the bill. Write the numbers down before and after, because the point of the exercise is the delta. If you cannot explain the result to someone else in two sentences, run it again."},
 {"task": "Turn on versioning, delete an object, and recover the previous version by id without using the console.",
  "good": "You can explain why the object vanished from a GET, find the version id, and restore it with a copy, and you know what a suspended bucket does to that flow."},
]

PAGE["next"] = [
 ["EC2", "ec2"],
 ["Lambda", "lambda"],
 ["Amazon RDS", "amazon-rds"],
]

COMPANY = [
 {"title": "A media platform's asset pipeline",
  "context": "A media platform stores uploaded video and image assets in S3, serves them through a CDN, and runs transcoding workers that read the original and write renditions.",
  "flow": [
   "The browser gets a presigned multipart upload for one key and uploads directly",
   "An event notification on the incoming prefix queues a transcode job",
   "The worker writes renditions under a versioned prefix and updates a pointer row",
   "Lifecycle rules move originals to a colder class after ninety days and expire aborted uploads"],
  "failures": [
   {"what": "Two copies of one asset appeared and one was truncated.",
    "why": "A worker renamed an object with a copy and a delete while another worker was reading the source key.",
    "fix": "Keys became immutable with a version suffix, and the database pointer decides which one readers use."},
   {"what": "The storage bill grew faster than the asset count.",
    "why": "Abandoned multipart uploads from failed browser sessions were stored and billed for months, invisible in the object listing.",
    "fix": "A lifecycle rule aborts incomplete multipart uploads after seven days, and the bill line disappeared."},
   {"what": "A support engineer could not open an archived original within an hour.",
    "why": "Everything under the bucket had been moved to a deep archive class with retrieval measured in hours.",
    "fix": "Lifecycle rules are per prefix now, and only the cold originals archive while the active renditions stay instant."},
  ],
  "question": "Which of these objects would a user ever wait for, and which would only a support engineer ever open?"},
 {"title": "A fintech's document store",
  "context": "A fintech stores statements and invoices in S3 for a regulator with a seven year retention requirement, and the documents are only ever read by the customer who owns them.",
  "flow": [
   "Documents are written by a batch job with a key per customer and period",
   "Versioning and object lock protect against deletion and overwrite",
   "The customer's browser receives a presigned GET valid for sixty seconds",
   "Lifecycle rules move documents to an archive class after a year and keep them for seven"],
  "failures": [
   {"what": "A document was reachable by anyone with the link.",
    "why": "A developer set a public-read ACL to debug a preview and the object stayed public.",
    "fix": "Block Public Access with all four switches, ACLs disabled, and every read through a presigned URL."},
   {"what": "A bad batch job overwrote a quarter of statements with empty files.",
    "why": "Versioning was off, so the overwrite replaced the only copy.",
    "fix": "Versioning was enabled with object lock in compliance mode, and the batch job now writes new keys only."},
   {"what": "A restore request took a day because nobody could find the version.",
    "why": "The team had versioning but no procedure, and the console shows only the current version by default.",
    "fix": "A documented recovery step using list_object_versions and a copy from the chosen version id."},
  ],
  "question": "What would prove, to an auditor, that a document deleted last year is still recoverable?"},
]

PROJECTS = [
 {"title": "A private bucket with a direct upload path",
  "brief": "Presigned uploads, CORS, block public access and a server side verification, with the application out of the data path.",
  "time": "",
  "stack": "S3, presigned URLs, CORS, IAM roles",
  "steps": ["Keep the bucket private and enable all four block public access switches",
            "Issue a presigned PUT for one key and content type",
            "Add the CORS rule for the app origin and the method",
            "Verify size and type with a HEAD and store them"],
  "done": ["The API never receives file bytes",
           "No object is publicly readable",
           "A tampered upload is caught by the verification step"],
  "learn": ""},
 {"title": "A lifecycle policy you can price",
  "brief": "Design lifecycle rules for three prefixes, predict the bill, apply them, and compare after a month.",
  "time": "",
  "stack": "lifecycle rules, storage classes, cost explorer",
  "steps": ["Group keys by access pattern",
            "Choose a class per group with its minimum duration in mind",
            "Add expiry and aborted upload rules",
            "Compare the predicted bill with the actual one"],
  "done": ["Every prefix has a rule and a reason",
           "Aborted uploads expire",
           "The prediction was close to the bill"],
  "learn": ""},
 {"title": "Delete, then recover",
  "brief": "Turn on versioning, delete an object, and restore a specific version by id, including what a delete marker looks like.",
  "time": "",
  "stack": "versioning, delete markers, list_object_versions",
  "steps": ["Enable versioning and write two versions of one key",
            "Delete the object and confirm it vanishes from GET",
            "List versions and identify the delete marker",
            "Copy the chosen version back over the key"],
  "done": ["The object is restored without the console",
           "You can explain what the delete marker did",
           "The recovery is a documented step"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "fundamentals", "practical",
 "debugging", "practical", "fundamentals", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  "Presigned URLs and direct uploads": {
   "svg": chain([
    {"t": "Browser", "s": "asks for a URL", "f": "uploads through the API"},
    {"t": "API", "s": "signs one key", "f": "signs a wildcard or a delete"},
    {"t": "S3", "s": "accepts the PUT", "f": "CORS rule missing"},
    {"t": "Verification", "s": "HEAD and record", "f": "client size trusted"},
   ]),
   "caption": "The application authorises the transfer and never carries the bytes.",
   "steps": steps(
    ("Request", "the browser", "a key and a content type", "a key chosen by the client"),
    ("Sign", "the API", "a short lived URL", "a URL that deletes or never expires"),
    ("Upload", "the browser", "bytes straight to the bucket", "a missing CORS rule"),
    ("Confirm", "the API", "size and type from a HEAD", "the client's word for it"),
   ),
  },
  "Versioning, replication and delete markers": {
   "svg": chain([
    {"t": "Write", "s": "a new version id", "f": "versioning off, overwrite lost"},
    {"t": "Delete", "s": "a delete marker", "f": "expected the bytes to be gone"},
    {"t": "Replicate", "s": "a copy in another bucket", "f": "markers not replicated"},
    {"t": "Recover", "s": "copy the version back", "f": "no documented step"},
   ]),
   "caption": "Versioning turns a delete into a marker, and replication copies objects rather than every operation.",
   "steps": steps(
    ("Version", "the write", "a version id", "versioning off"),
    ("Mark", "the delete", "a marker, bytes intact", "assuming the data is gone"),
    ("Copy", "the replica", "an object in another bucket", "expecting markers to follow"),
    ("Restore", "the operator", "the old bytes back", "hunting versions in the console"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What S3 is, and what it is not": {
  "id": "tfU0JEZjcsg",
  "title": "AWS S3 Tutorial For Beginners",
  "channel": "Be A Better Dev",
  "length": "27:18",
  "views": "406,935",
  "why": "The most complete beginner walkthrough in the pool, and it shows the object model in practice rather than describing it. Long, and worth watching at 1.5 speed before your first bucket.",
 },
 "Buckets, keys and the flat namespace": {
  "id": "mDRoyPFJvlU",
  "title": "Amazon/AWS S3 (Simple Storage Service) Basics",
  "channel": "Tiny Technical Tutorials",
  "length": "9:51",
  "views": "165,869",
  "why": "Ten minutes on buckets, keys and the console's folder illusion, which is the misconception this page spends a concept on. Clear and short enough to watch twice.",
 },
 "Objects, metadata, multipart and the size ceiling": {
  "id": "e6w9LwZJFIA",
  "title": "Getting started with Amazon S3 - Demo",
  "channel": "Amazon Web Services",
  "length": "5:26",
  "views": "270,050",
  "why": "AWS's own demo of creating a bucket and putting an object, with the object properties visible. Honest gap: it does not cover multipart uploads, which the code on this page handles.",
 },
 "Storage classes and lifecycle rules": {
  "id": "EqqtzKqewaA",
  "title": "Amazon S3 Storage Classes",
  "channel": "Digital Cloud Training",
  "length": "5:28",
  "views": "12,925",
  "why": "Five minutes that lay the classes out side by side with their access patterns and minimum durations, which is exactly the decision a lifecycle rule encodes.",
 },
 "Presigned URLs and direct uploads": {
  "id": "V2arOZ72d6M",
  "title": "Amazon S3 Presigned URLs Uploads and Downloads Tutorial",
  "channel": "Milan Jovanovic",
  "length": "14:46",
  "views": "47,700",
  "why": "A working tutorial for both directions, upload and download, with the expiry and the client side shown. Recent, and the closest thing in the pool to the flow on this page.",
 },
 "Versioning, replication and delete markers": {
  "id": "kAaPjE9-a2A",
  "title": "Amazon S3: Cross-Region Replication and Versioning",
  "channel": "Amazon Web Services",
  "length": "3:34",
  "views": "12,386",
  "why": "Short and official, and it shows the dependency between the two features: replication needs versioning. Old console, accurate mechanics.",
 },
 "Access control: policies, roles and block public access": {
  "id": "xFzJw6wJ8eY",
  "title": "Amazon S3 Access Control - IAM Policies, Bucket Policies and ACLs",
  "channel": "Digital Cloud Training",
  "length": "19:44",
  "views": "102,312",
  "why": "The clearest explanation of the three overlapping mechanisms and how they combine, which is the part that confuses everyone. Predates the ACL default change, so read the block public access section here alongside it.",
 },
 "Durability, cost and the eleven nines": {
  "id": "DaHmxRg2GWc",
  "title": "How Amazon S3 Achieves 99.999999999% Durability",
  "channel": "ByteMonk",
  "length": "12:22",
  "views": "66,489",
  "why": "Explains erasure coding and the eleven nines properly, which is the number people quote without knowing what it means. It covers durability rather than cost, so the billing detail on this page comes from practice.",
 },
}
