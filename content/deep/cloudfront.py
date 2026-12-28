# -*- coding: utf-8 -*-
"""Deep page: CloudFront."""
PAGE = {
 "title": "CloudFront",
 "standfirst": "CloudFront is a cache with a contract: you tell it what makes two requests the same, how long an answer stays valid, and who is allowed to ask. Get the cache key wrong and you serve one customer's page to another. Get the TTL wrong and you cannot take down a typo.",
 "what": {
 "plain": """CloudFront is a content delivery network: hundreds of edge locations that sit between users and your origin. You create a distribution, point it at one or more origins (an S3 bucket, an Application Load Balancer, an API Gateway, any HTTP endpoint), and define cache behaviours that decide which requests go to which origin, what makes two requests identical, and how long a cached response is served. It also terminates TLS at the edge, gives you a custom domain with a certificate, signs requests so only authorised users can fetch private content, and can run small JavaScript functions at the edge before or after the cache.""",
 "picture": """A storefront serves product pages from an origin behind CloudFront. A developer fixes a price, deploys, and the old price is still live for hours. Someone adds a query parameter to the cache key and the hit ratio collapses from 94 to 40 percent, so the origin sees ten times the traffic. Then a support engineer adds an Authorization header to the cache key and a customer's account page is cached and served to the next visitor. None of these are CloudFront bugs: each is a cache key or TTL decision made without knowing what it does.""",
 "aside": """The mental model: CloudFront answers a request without contacting your origin only if the cache key matches and the object has not expired. Everything confusing about CloudFront is one of those two conditions, plus who is allowed to ask.""",
 },
 "why": {
 "problem": """Your users are far from your servers, your origin pays for every request, and a traffic spike is a bill and a queue. A CDN moves the answer physically closer and absorbs the spike, and it does it without changing the application: one DNS change and the same origin serves a fraction of the requests.""",
 "before": """Before CDNs, a global audience meant either a server in every region or accepting a 300 ms round trip per asset. Teams put a reverse proxy in front of static files and called it a cache, with no idea of hit ratio, no invalidation path and no TLS story. CloudFront's contribution was not the idea of caching at the edge: it was making the edge a product with invalidation, signed access, custom certificates and per-behaviour control.""",
 "aside": """The trade is that a cache is a copy you cannot see. The origin has the truth, the edge has a version of it, and the gap between them is a TTL you chose. Most CDN incidents are that gap becoming visible.""",
 },
 "concepts": [
 {"name": "A CDN is a cache with a contract",
 "body": """A CDN holds copies of responses at edge locations. On each request it computes a cache key, looks for a stored response with that key, and either serves it (a hit) or forwards the request to the origin (a miss) and stores the answer. The contract has three parts: what makes two requests the same (the cache key), how long the answer is valid (the TTL, from the response headers or the behaviour), and who may receive it (signed URLs, signed cookies, or nothing). Everything else is detail. A CDN is not a proxy that makes your origin faster: on a miss it is slower than no CDN at all, because the request travels further. The only reason it helps is the hit ratio.""",
 "code": r"""aws cloudfront list-distributions --query 'DistributionList.Items[].[Id,DomainName,Status,Origins.Items[0].DomainName]' --output table

# what the edge is actually doing for one distribution
aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name Requests \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK --start-time 2026-12-27T00:00:00Z \
 --end-time 2026-12-28T00:00:00Z --period 3600 --statistics Sum

aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name CacheHitRate \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK --start-time 2026-12-27T00:00:00Z \
 --end-time 2026-12-28T00:00:00Z --period 3600 --statistics Average""",
 "lang": "bash"},
 {"name": "Distributions, origins and cache behaviours",
 "body": """A distribution is the outer container: one domain, one or more origins, and an ordered list of cache behaviours. A behaviour matches a path pattern and decides everything about how that path is served except what makes two requests identical: which origin it goes to, which HTTP methods are allowed, whether HTTP is redirected to HTTPS or refused, whether compression is on, which response headers policy applies, and which function runs on the viewer request. Order is the model: the first pattern that matches wins, so /api/* must be listed before /default or the API inherits a static asset's settings. Most teams want one distribution with several origins rather than several distributions, because one distribution means one domain, one certificate and one place where the behaviour order is decided: assets from S3, pages from a load balancer, uploads to a second bucket. Origin access control is what keeps the bucket private while letting only this distribution read it, and it replaces the older origin access identity. Behaviours are also where a path is excluded from caching at all: an API route with caching disabled is a behaviour, not a code change.""",
 "code": r"""aws cloudfront get-distribution-config --id E1ABCDEFGHIJK \
 --query 'DistributionConfig.CacheBehaviors.Items[].[PathPattern,TargetOriginId,ViewerProtocolPolicy,AllowedMethods.Items]' \
 --output table

# one distribution, three origins, behaviours in priority order
# /assets/*   -> s3-assets    (OAC, caching optimised, 1 year)
# /uploads/*  -> s3-uploads   (OAC, caching disabled, PUT/POST allowed)
# /api/*      -> alb-app      (caching disabled, all methods)
# /default    -> alb-app      (short TTL, GET/HEAD)

# an S3 origin that only this distribution can read
aws cloudfront create-origin-access-control --origin-access-control-config \
 Name=site-oac,SigningProtocol=sigv4,SigningBehavior=always,OriginAccessControlOriginType=s3

aws s3api put-bucket-policy --bucket my-site-bucket --policy '{
 "Version":"2012-10-17","Statement":[{"Effect":"Allow",
 "Principal":{"Service":"cloudfront.amazonaws.com"},
 "Action":"s3:GetObject","Resource":"arn:aws:s3:::my-site-bucket/*",
 "Condition":{"StringEquals":{"AWS:SourceArn":"arn:aws:cloudfront::111122223333:distribution/E1ABCDEFGHIJK"}}}]}'""",
 "lang": "bash"},
 {"name": "Cache keys and what actually varies",
 "body": """The cache key is decided separately from the behaviour, by a cache policy, and it is the whole game. A cache policy selects the exact request attributes CloudFront uses to decide whether two requests may share a stored response: path always, plus chosen query strings, headers and cookies. Every attribute you add splits the cache, and the two failures are symmetrical. Too narrow and two different responses collide, so a visitor sees another visitor's page or yesterday's price. Too wide and every request is unique, the hit rate collapses and the origin serves the traffic the CDN was bought to absorb. The separation that makes this manageable is cache policy versus origin request policy: the cache policy decides the key, the origin request policy decides what is forwarded to the origin without splitting the cache. That is how an Authorization header reaches your backend while every anonymous visitor still shares one cached response. Measure the hit rate per path rather than per distribution, because a single uncached API route disappears inside a 95 percent average.""",
 "code": r"""aws cloudfront create-cache-policy --cache-policy-config '{
 "Name":"assets-ignore-query","MinTTL":86400,
 "ParametersInCacheKeyAndForwardedToOrigin":{
   "EnableAcceptEncodingGzip":true,"EnableAcceptEncodingBrotli":true,
   "CookiesConfig":{"CookieBehavior":"none"},
   "HeadersConfig":{"HeaderBehavior":"none"},
   "QueryStringsConfig":{"QueryStringBehavior":"none"}}}'

aws cloudfront create-cache-policy --cache-policy-config '{
 "Name":"catalog-by-locale","MinTTL":60,"MaxTTL":300,"DefaultTTL":60,
 "ParametersInCacheKeyAndForwardedToOrigin":{
   "EnableAcceptEncodingGzip":true,
   "CookiesConfig":{"CookieBehavior":"none"},
   "HeadersConfig":{"HeaderBehavior":"none"},
   "QueryStringsConfig":{"QueryStringBehavior":"whitelist","QueryStrings":{"Items":["locale"]}}}}'

# the key is too wide when all three move together: requests up, hit rate down, origin latency up
aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name CacheHitRate \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \
 --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T00:00:00Z --period 3600 --statistics Average""",
 "lang": "bash"},
 {"name": "TTLs, invalidation and stale content",
 "body": """How long a response is cached is decided by the smaller of the TTL in the behaviour and the cache headers the origin sends. If the origin sends Cache-Control: max-age=31536000 for a hashed asset, that is what the edge honours, up to the behaviour's maximum. For HTML, the correct answer is usually a short TTL plus invalidation on deploy. Invalidation costs money after the first 1,000 paths a month and takes time to propagate, which is why content-addressed filenames (app.9f2c.js) are better than invalidation for assets: a new filename is a cache miss, and the old one expires on its own. Stale-while-revalidate and stale-if-error let the edge serve an expired copy while it fetches a new one, or when the origin is down, which is the cheapest availability win in the product.""",
 "code": r"""# invalidate the HTML on deploy, never the hashed assets
aws cloudfront create-invalidation --distribution-id E1ABCDEFGHIJK \
 --paths "/index.html" "/products/*"

aws cloudfront list-invalidations --distribution-id E1ABCDEFGHIJK \
 --query 'InvalidationList.Items[].[Id,Status,CreateTime]' --output table

# what TTL the edge actually applied, from the response headers
curl -sI https://cdn.example.com/products/tee | grep -i "x-cache\|age\|cache-control\|x-cache-hits"
# x-cache: Hit from cloudfront
# age: 1432
# cache-control: public, max-age=60, stale-while-revalidate=30""",
 "lang": "bash"},
 {"name": "TLS, custom domains and certificates",
 "body": """A distribution gets a CloudFront domain name, and a real site needs its own. That means an alternate domain name (cdn.example.com) and a certificate in ACM issued in us-east-1, because CloudFront reads certificates only from that region even when the origin is elsewhere. The certificate must cover the exact name, validation is by DNS and takes minutes to hours, and the viewer protocol policy decides whether HTTP is redirected or refused. Two details that cost afternoons: a certificate in the wrong region simply does not appear in the dropdown, and an alternate domain name that is still attached to an old distribution blocks the new one. HTTP/3 and TLS 1.2 minimums are settings, not defaults worth ignoring.""",
 "code": r"""aws acm request-certificate --domain-name cdn.example.com --validation-method DNS \
 --region us-east-1 --subject-alternative-names "*.cdn.example.com"
aws acm describe-certificate --certificate-arn arn:aws:acm:us-east-1:111122223333:certificate/abc \
 --region us-east-1 --query 'Certificate.[Status,DomainValidationOptions[0].ResourceRecord]'

aws cloudfront update-distribution --id E1ABCDEFGHIJK \
 --distribution-config file://dist-config.json
# Aliases.Items: ["cdn.example.com"], ViewerCertificate:
#   ACMCertificateArn: arn:aws:acm:us-east-1:...:certificate/abc
#   MinimumProtocolVersion: TLSv1.2_2021, SSLSupportMethod: sni-only

dig +short cdn.example.com   # the distribution's edge addresses
curl -sI https://cdn.example.com/ | head -3""",
 "lang": "bash"},
 {"name": "Signed URLs and signed cookies",
 "body": """Private content is served through CloudFront without making the object public: the distribution requires a signature, and only requests carrying a valid one are served. A signed URL grants access to one object until an expiry, which suits a download link or a video segment. A signed cookie grants access to a whole path prefix for a browser session, which suits a paywalled site or an HLS stream with hundreds of segment requests. Both are generated with a key pair whose public half is trusted by the distribution, and both must include an expiry, because a signature without one is a permanent key. The common mistake is putting the signing key in the client: the signature is created by your server, after it has authenticated the user, and the client only receives the result.""",
 "code": r"""aws cloudfront create-public-key --public-key-config \
 Name=signing-key-2026,CallerReference=20261228,EncodedKey=file://public_key.pem
aws cloudfront create-key-group --key-group-config \
 Items=[{PublicKeyId=K2ABCDEFGHIJK}],Name=site-signers

python3 - <<'PY'
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
import base64, json, time
key = serialization.load_pem_private_key(open("private_key.pem","rb").read(), password=None)
policy = {"Statement":[{"Resource":"https://cdn.example.com/private/*",
          "Condition":{"DateLessThan":{"AWS:EpochTime":int(time.time())+900}}}]}
raw = json.dumps(policy, separators=(",",":")).encode()
sig = base64.b64encode(key.sign(raw, padding.PKCS1v15(), hashes.SHA1())).decode()
print("Policy=" + base64.b64encode(raw).decode().replace("+","-").replace("=","_").replace("/","~"))
print("Signature=" + sig.replace("+","-").replace("=","_").replace("/","~"))
print("Key-Pair-Id=K2ABCDEFGHIJK")
PY""",
 "lang": "bash"},
 {"name": "Edge compute: Functions and Lambda@Edge",
 "body": """Two products that run code at the edge, with different trade-offs. CloudFront Functions run at every edge location, in under a millisecond, with no network access: they are for header manipulation, URL rewrites, redirects, simple auth checks and cache-key normalisation. Lambda@Edge runs in a region near the viewer, has network access, a longer timeout and a real runtime: it is for origin selection, response personalisation and anything that needs to call something. The distinction that matters in practice is what you can do without a network: rewriting a path or adding a security header is a Function; validating a token against a JWKS endpoint is Lambda@Edge, or a Function if you cache the key. Both have limited body access, which is why neither is the place for request validation of a payload.""",
 "code": r"""aws cloudfront create-function --name normalise-uri --runtime cloudfront-js-2.0 \
 --function-config Comment="strip trailing slash and index.html",Runtime=cloudfront-js-2.0 \
 --function-code fileb://fn.js

cat fn.js
# function handler(event) {
#   var uri = event.request.uri;
#   if (uri.endsWith("/")) uri += "index.html";
#   if (uri.endsWith("/index.html")) uri = uri.replace(/\/index\.html$/, "/");
#   event.request.uri = uri;
#   return event.request;
# }

aws cloudfront publish-function --name normalise-uri --if-match ETAG123

# and the association that makes it run on viewer requests
aws cloudfront update-distribution --id E1ABCDEFGHIJK --distribution-config file://cfg.json
# FunctionAssociations: [{EventType: viewer-request, FunctionARN: arn:aws:cloudfront::...:function/normalise-uri}]""",
 "lang": "bash"},
 {"name": "Logs, metrics and the cache hit ratio",
 "body": """CloudFront gives you three kinds of visibility. Standard metrics (requests, bytes, error rates, cache hit rate) are free and per distribution. Real-time metrics and additional metrics cost money and give per-status-code detail. Standard logs and real-time logs are the per-request record, delivered to S3 or Kinesis, and they are the only way to answer "why is this path always a miss". The two metrics to watch are CacheHitRate and OriginLatency: a falling hit rate with rising origin latency means the cache key is wrong or the TTL is too short. Watching 5xx from the origin separately from 5xx generated by CloudFront tells you whether the problem is yours or the edge's.""",
 "code": r"""aws cloudfront update-distribution --id E1ABCDEFGHIJK --distribution-config file://cfg.json
# Logging: {Bucket: my-logs-bucket.s3.amazonaws.com, Prefix: cdn/, IncludeCookies: false}

aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name CacheHitRate \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \
 --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T00:00:00Z --period 3600 --statistics Average

aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name OriginLatency \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=ap-south-1 \
 --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T00:00:00Z --period 3600 --statistics p95

# the per-path truth, from the logs, once they land in S3
aws athena start-query-execution --query-string "
 select cs_uri_stem, count(*) hits, sum(case when x_edge_result_type='Hit' then 1 else 0 end) cached
 from cloudfront_logs where date = '2026-12-27' group by 1 order by hits desc limit 20" \
 --query-execution-context Database=logs --result-configuration OutputLocation=s3://my-athena-results/""",
 "lang": "bash"},
 {"name": "Origin failover and origin groups",
 "body": """An origin group is a primary origin plus a secondary, with a status code list that triggers the failover. If the primary returns a 500, 502, 503 or 504 from the origin, CloudFront tries the secondary and caches that answer. It is a cheap way to survive a regional outage or a bad deploy in one stack, and it has three limits worth knowing: the failover is per request, so a slow origin is not failed over (only an error is), the secondary must be able to serve the same content, and a cached response hides the failure until the TTL expires. For a static site the secondary is usually an S3 bucket in another region; for an API it is a second ALB or a static maintenance page.""",
 "code": r"""aws cloudfront update-distribution --id E1ABCDEFGHIJK --distribution-config file://cfg-with-group.json
# OriginGroups.Items: [{
#   Id: "site-failover",
#   Members: [{OriginId:"s3-primary"},{OriginId:"s3-secondary"}],
#   FailoverCriteria: {StatusCodes: {Items:[500,502,503,504], Quantity:4}}
# }]

# prove the failover, do not assume it
aws s3api put-bucket-policy --bucket my-site-secondary --policy file://deny-all.json
curl -sI https://cdn.example.com/index.html | grep -i "x-cache\|x-origin"
aws s3api put-bucket-policy --bucket my-site-secondary --policy file://allow-cf.json""",
 "lang": "bash"},
 {"name": "Cost: egress, requests and invalidations",
 "body": """CloudFront bills for data transferred out to viewers, for requests (HTTP and HTTPS priced differently), for invalidation beyond the first 1,000 paths a month, and for the optional features: real-time logs, field-level encryption, edge functions. The price per GB varies by region, which is why serving India and serving Brazil are different lines. The levers that actually move the bill are the hit ratio (a miss costs origin bandwidth plus edge bandwidth), compression (a 300 KB JSON becomes 40 KB), and image formats (WebP or AVIF instead of JPEG). Price classes let you exclude the most expensive regions, which is a real option for a site with no users there. CloudFront is often cheaper than serving the same bytes from S3 directly, which surprises people who assume a CDN is an extra cost.""",
 "code": r"""aws ce get-cost-and-usage --time-period Start=2026-12-01,End=2026-12-28 --granularity MONTHLY \
 --metrics UnblendedCost,UsageQuantity \
 --filter '{"Dimensions":{"Key":"SERVICE","Values":["Amazon CloudFront"]}}'

# what is being served, and in what format
aws cloudfront get-distribution-config --id E1ABCDEFGHIJK \
 --query 'DistributionConfig.DefaultCacheBehavior.[Compress,ViewerProtocolPolicy,CachePolicyId]'

# the bytes by content type, from the standard logs
aws athena start-query-execution --query-string "
 select cs_content_type, sum(sc_bytes) bytes, count(*) hits
 from cloudfront_logs where date >= '2026-12-20' group by 1 order by bytes desc limit 10" \
 --query-execution-context Database=logs --result-configuration OutputLocation=s3://my-athena-results/""",
 "lang": "bash"},
 ],
 "worked": [
 {"title": "The price fix that stayed live for six hours",
 "problem": """A product's price is corrected in the database at 10am. The page still shows the old price at 4pm. The origin returns the new value when queried directly, so the team concludes CloudFront is broken.""",
 "steps": [
 {"text": "Confirm the edge is serving a cached copy, and for how long it has been there, from the response headers.",
  "code": r"""curl -sI https://cdn.example.com/products/tee | grep -i "x-cache\|age\|cache-control"
# x-cache: Hit from cloudfront
# age: 21600
# cache-control: public, max-age=86400""",
  "lang": "bash"},
 {"text": "Find where the 24-hour TTL came from: usually the origin sending a long max-age for HTML, which is right for assets and wrong for pages.",
  "code": r"""# in the app, for HTML
res.set("Cache-Control", "public, max-age=60, stale-while-revalidate=30");
# for hashed assets
res.set("Cache-Control", "public, max-age=31536000, immutable");""",
  "lang": "js"},
 {"text": "Invalidate the page now, so the fix is visible immediately rather than in a day.",
  "code": r"""aws cloudfront create-invalidation --distribution-id E1ABCDEFGHIJK --paths "/products/*"
aws cloudfront get-invalidation --distribution-id E1ABCDEFGHIJK --id I2EXAMPLE \
 --query 'Invalidation.Status'   # InProgress, then Completed""",
  "lang": "bash"},
 {"text": "Make the deploy the thing that invalidates, so nobody has to remember, and cap the cost by invalidating paths rather than everything.",
  "code": r"""# in the deploy script, after the upload
aws cloudfront create-invalidation --distribution-id "$DIST" \
 --paths "/" "/index.html" "/products/*" "/category/*"
# assets are content-addressed, so they are never invalidated""",
  "lang": "bash"},
 ],
 "final": """HTML on a 60-second TTL with invalidation on every deploy, assets immutable with hashed names, and a deploy that invalidates the right paths. A price fix is live in a minute and the origin is not hit for every request."""},
 {"title": "The hit ratio that fell from 94 to 40 percent",
 "problem": """A campaign adds UTM parameters to every inbound link. Traffic doubles and so does the origin bill. CacheHitRate drops from 94 percent to 40 percent overnight, and nobody deployed anything.""",
 "steps": [
 {"text": "Confirm the shape of the problem: requests up, hit rate down, origin requests up, origin latency up. That combination is almost always the cache key.",
  "code": r"""aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name CacheHitRate \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \
 --start-time 2026-12-26T00:00:00Z --end-time 2026-12-28T00:00:00Z --period 3600 --statistics Average""",
  "lang": "bash"},
 {"text": "Look at the actual request URIs in the logs to see what is varying.",
  "code": r"""aws s3 cp s3://my-logs-bucket/cdn/2026-12-27-12-00-00.gz - | gunzip | \
 awk '{print $8}' | sed 's/?.*//' | sort | uniq -c | sort -rn | head -10
# 41,220 /products/tee
# 38,900 /products/tee  ... with ?utm_source=... each unique""",
  "lang": "bash"},
 {"text": "Decide what actually varies. UTM parameters change nothing in the response, so they leave the cache key and are stripped at the edge.",
  "code": r"""# cache policy: query strings = none for asset and page paths
aws cloudfront update-cache-policy --id 658327ea-f89d-4fab-a63d-7e88639e58f6 \
 --cache-policy-config file://policy-no-query.json

# and a viewer-request function that removes tracking parameters before the key is computed
# function handler(event) {
#   var q = event.request.querystring;
#   delete q.utm_source; delete q.utm_medium; delete q.utm_campaign;
#   return event.request;
# }""",
  "lang": "bash"},
 {"text": "Verify the recovery with the same metric, and set an alarm so the next change that breaks the key is noticed the same day.",
  "code": r"""aws cloudwatch put-metric-alarm --alarm-name cdn-hit-rate \
 --namespace AWS/CloudFront --metric-name CacheHitRate \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \
 --statistic Average --period 3600 --evaluation-periods 2 --threshold 85 \
 --comparison-operator LessThanThreshold --alarm-actions arn:aws:sns:ap-south-1:111122223333:oncall""",
  "lang":"bash"},
 ],
 "final": """A cache key with no tracking parameters in it, a hit rate back above 90 percent, and an alarm that fires within two hours the next time someone widens the key."""},
 {"title": "A paywalled article served to the wrong subscriber",
 "problem": """A news site caches article pages at the edge. A subscriber's personalised page is cached and served to a non-subscriber, who sees the subscriber's name and reading history in the header.""",
 "steps": [
 {"text": "Stop the leak first: invalidate the affected paths and turn caching off for the personalised route.",
  "code": r"""aws cloudfront create-invalidation --distribution-id E1ABCDEFGHIJK --paths "/article/*"
# behaviour: /account/* and any personalised path -> caching disabled""",
  "lang": "bash"},
 {"text": "Separate the cacheable shell from the personalised fragment: the article body is public and cached, the header is fetched client-side with the user's credentials.",
  "code": r"""// server renders the article without user data
<article data-id="4471">...</article>
<script>fetch("/api/me", {credentials: "include"}).then(r => r.json()).then(paintHeader)</script>""",
  "lang": "js"},
 {"text": "If the page must be personalised server-side, put the user in the cache key or do not cache it. A cookie in the key means one cached copy per user, which is usually worse than no cache.",
  "code": r"""# the wrong fix: cookies in the cache key
aws cloudfront create-cache-policy --cache-policy-config '{
 "Name":"per-user","MinTTL":0,
 "ParametersInCacheKeyAndForwardedToOrigin":{"CookiesConfig":{"CookieBehavior":"all"},
 "HeadersConfig":{"HeaderBehavior":"none"},"QueryStringsConfig":{"QueryStringBehavior":"none"}}}'
# hit rate collapses to near zero, and every user's page is stored at every edge""",
  "lang": "bash"},
 {"text": "Add the check that would have caught it: a synthetic request with a known user cookie, asserting the response does not contain that user's name.",
  "code": r"""curl -s -H "Cookie: session=abc" https://cdn.example.com/article/4471 | grep -c "Krishna" || echo "no personal data"
# in CI, run against two users and assert neither name appears in the other's response""",
  "lang": "bash"},
 ],
 "final": """A public shell that is cached and a personalised fragment that never is, plus a synthetic test that fails the build if personal data appears in a cached page. The leak cannot come back quietly."""},
 {"title": "An origin outage the CDN did not cover",
 "problem": """The origin's region has a control plane problem at 11am. Cached pages keep serving, which makes the first ten minutes look like a non-event. Then the TTLs expire, every request becomes a miss, and the edge returns 502 to everyone. A secondary bucket was created months ago for exactly this, and it has never held a single object.""",
 "steps": [
 {"text": "Read what the edge is doing rather than what the dashboard implies: hits are fine, misses are failing, and the failure is attributed to the origin, not to CloudFront.",
  "code": r"""curl -sI https://cdn.example.com/index.html | grep -i "x-cache\|x-origin"
# x-cache: Error from cloudfront
# x-origin: s3-primary   (or an ALB origin id)

aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name 5xxErrorRate \
 --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \
 --start-time 2026-12-28T10:30:00Z --end-time 2026-12-28T11:30:00Z --period 300 --statistics Average""",
  "lang": "bash"},
 {"text": "Build the origin group properly: primary, secondary, and the status codes that trigger the failover. The secondary must be able to serve the same content, which means the same build, not an empty bucket.",
  "code": r"""# replicate the build to the secondary bucket in another region
aws s3 sync s3://my-site-primary s3://my-site-secondary --delete
aws cloudfront update-distribution --id E1ABCDEFGHIJK --distribution-config file://cfg-group.json
# OriginGroups.Items: [{Id:"site-failover",
#   Members:[{OriginId:"s3-primary"},{OriginId:"s3-secondary"}],
#   FailoverCriteria:{StatusCodes:{Items:[500,502,503,504],Quantity:4}}}]""",
  "lang": "bash"},
 {"text": "Prove the failover by breaking the primary on purpose, and check which origin served the response.",
  "code": r"""aws s3api put-bucket-policy --bucket my-site-primary --policy file://deny-all.json
curl -sI https://cdn.example.com/index.html | grep -i "x-cache\|x-origin\|x-edge"
# x-cache: Miss from cloudfront, x-origin: s3-secondary
aws s3api put-bucket-policy --bucket my-site-primary --policy file://allow-cf.json""",
  "lang": "bash"},
 {"text": "Add the layer that covers the gap before the failover: serve stale rather than error, so an origin blip does not become a user-visible 502.",
  "code": r"""# on the default behaviour, and on any path where a slightly old page beats an error page
# CachePolicy: MinTTL 0, DefaultTTL 60, MaxTTL 300
# OriginRequestPolicy: pass what the origin needs
# and the origin sends: Cache-Control: public, max-age=60, stale-if-error=86400""",
  "lang": "bash"},
 ],
 "final": """An origin group whose secondary actually holds the build, a failover you triggered on purpose, and stale-if-error so the edge keeps serving while the origin recovers. The outage that took the site down becomes a slow afternoon for the origin team."""},
 ],
 "mistakes": [
 {"title": "Caching API responses with the default behaviour",
 "wrong": r"""# /api/* falls through to the default behaviour
# default behaviour: cache policy Managed-CachingOptimized, TTL 86400""",
 "right": r"""# a behaviour for /api/* that disables caching, ordered before the default
aws cloudfront update-distribution --id E1ABCDEFGHIJK --distribution-config file://cfg.json
# CacheBehaviors: [{PathPattern:"/api/*", TargetOriginId:"alb", CachePolicyId:"4135ea2d-...-cachingdisabled",
#   ViewerProtocolPolicy:"https-only", AllowedMethods:["GET","HEAD","OPTIONS","PUT","POST","PATCH","DELETE"]}]""",
 "why": """The default behaviour caches GET responses for a day, so a stock level or an order status is served stale, and a path that should never be cached becomes a data bug. Every dynamic path needs its own behaviour, ordered before the default, with caching disabled or a very short TTL."""},
 {"title": "Invalidating /* on every deploy",
 "wrong": r"""aws cloudfront create-invalidation --distribution-id E1ABCDEFGHIJK --paths "/*"
# every deploy, several times a day""",
 "right": r"""aws cloudfront create-invalidation --distribution-id E1ABCDEFGHIJK \
 --paths "/index.html" "/products/*"
# assets carry a content hash: app.9f2c1a.js is a new key, so a miss, so no invalidation""",
 "why": """Invalidation is billed per path after the first 1,000 a month, and /* counts as one path but wipes the whole cache, so the next hour is all misses. Content-addressed filenames make invalidation unnecessary for assets and keep the cache warm."""},
 {"title": "Putting the signing key in the client",
 "wrong": r"""// the mobile app signs its own CloudFront URL
const signed = sign(url, PRIVATE_KEY);   // PRIVATE_KEY shipped in the bundle""",
 "right": r"""// the server signs after it has authenticated the user, and returns only the URL
app.get("/api/video/:id", requireAuth, async (req, res) => {
  const url = cloudfrontSign({ url: `https://cdn.example.com/videos/${req.params.id}.m3u8`,
    dateLessThan: Date.now() + 15 * 60 * 1000 });
  res.json({ url });
});""",
 "why": """A private key in a client is a public key: anyone can extract it and sign their own URLs, which removes the paywall entirely. Signing belongs on the server, after authentication, with a short expiry, and the key lives in a secret store."""},
 {"title": "Assuming a failover origin is a failover",
 "wrong": r"""# origin group configured with a secondary bucket, never tested
# and the secondary bucket is empty""",
 "right": r"""# test it by breaking the primary on purpose
aws s3api put-bucket-policy --bucket my-site-primary --policy file://deny-all.json
curl -sI https://cdn.example.com/index.html | grep -i "x-cache\|x-origin"
# then restore, and record the result in the runbook""",
 "why": """An origin group only fails over on the status codes you listed, and only when the response is not already cached. A secondary with no content, or a secondary that returns 404, converts an outage into a different outage. The only way to know is to trigger it."""},
 {"title": "Serving images with no compression and no modern format",
 "wrong": r"""# 300 KB JPEG per product image, no compression, no WebP
aws cloudfront update-distribution --id E1ABCDEFGHIJK --distribution-config file://cfg.json
# Compress: false""",
 "right": r"""# compression on for text, and an image pipeline that serves WebP or AVIF
# Compress: true, and Accept-Encoding in the cache key (the managed policies do this)
aws cloudfront create-response-headers-policy --response-headers-policy-config \
 '{"Name":"site-headers","SecurityHeadersConfig":{"StrictTransportSecurity":{"Override":true,"AccessControlMaxAgeSec":31536000}}}'""",
 "why": """Egress is billed per GB, and an uncompressed 300 KB image is 300 KB on every request from every edge. Compression cuts text by 70 percent, and a modern image format cuts photos by 40 to 60 percent, which is a direct reduction in the largest line on the bill."""},
 ],
 "interview": [
 {"q": "Explain what a cache key is and why it decides both correctness and cost.",
 "a": """The cache key is what CloudFront uses to decide whether two requests can share a stored response. Too narrow and two different responses share a key, so a user sees someone else's data or a stale price. Too wide and every request is unique, the hit ratio collapses and the origin serves everything. The right key contains exactly the inputs that change the body, and nothing else, which is why tracking parameters belong out of it and a tenant or locale belongs in it."""},
 {"q": "How does a request get served from CloudFront, step by step?",
 "a": """DNS resolves the distribution's name to the nearest edge. The edge terminates TLS, matches a cache behaviour by path pattern, runs any viewer-request function, computes the cache key, and looks for a fresh cached response. A hit is served immediately. A miss forwards the request to the origin, using the origin request policy to decide what to forward, then caches the response according to the TTL rules and returns it. Errors can trigger an origin group failover before the response is cached."""},
 {"q": "How do you make sure a deploy is visible immediately without invalidating everything?",
 "a": """Content-addressed filenames for every asset, so a deploy produces new keys and the old ones expire on their own, plus an invalidation for the HTML entry points and any server-rendered path. That keeps the cache warm for assets, keeps invalidation cheap, and makes a rollback a matter of pointing at the previous filenames."""},
 {"q": "What is the difference between a cache policy and an origin request policy?",
 "a": """The cache policy decides what goes into the cache key, which controls whether two requests share a response. The origin request policy decides what is forwarded to the origin without being part of the key. That separation lets you forward an Authorization header or a tenant cookie to the origin while still caching one response for all users, which is how you cache an API that needs the caller's identity at the backend."""},
 {"q": "How would you serve a video only to paying subscribers?",
 "a": """Signed cookies for a streaming session, because an HLS manifest and its segments are hundreds of requests and signing each URL individually is unworkable. The server authenticates the user and sets a signed cookie scoped to the video path with a short expiry; CloudFront rejects requests without it. For a single download, a signed URL is simpler. The key pair lives on the server, never in the client, and the expiry is minutes, not days."""},
 {"q": "When do you use a CloudFront Function rather than Lambda@Edge?",
 "a": """A Function when the logic needs no network and finishes in under a millisecond: header manipulation, a redirect, a URL rewrite, normalising the cache key, a simple JWT check with a cached key. Lambda@Edge when you need to call something, use a library, read a secret, or process a larger request, and you can accept the higher latency and the regional deployment model. Most real sites need one or two Functions and no Lambda@Edge at all."""},
 {"q": "Design a static site that survives an S3 outage in one region.",
 "a": """Two buckets in two regions, one as the primary origin and one as the secondary in an origin group, with a status code list that triggers failover. The deploy writes to both, or replicates with cross-region replication, and a versioned manifest means both serve the same build. DNS points at one distribution, so the failover is invisible to users, and the runbook says how to check which origin served a request from the logs."""},
 {"q": "The bill went up 60 percent and traffic is flat. What do you look at?",
 "a": """CacheHitRate first, because a falling hit rate means the origin and the edge both work harder for the same traffic, usually after a cache key change. Then bytes by content type from the logs: an image format or a missing compression setting can add tens of percent. Then request type, since HTTPS requests cost more than HTTP, and then the regional split, since egress is priced per region and a campaign can shift the mix."""},
 {"q": "What would you monitor on a CDN, and what would you page on?",
 "a": """Monitor cache hit rate, origin latency, 4xx and 5xx split between edge-generated and origin-generated, and bytes out. Page on a hit rate below a threshold for an hour, a 5xx rate above a small percentage, and origin latency above the SLO, because those are the three symptoms users feel. Everything else goes on a dashboard."""},
 {"q": "How do you keep one bad cache behaviour from taking the whole site down?",
 "a": """Behaviours are ordered and independent, so an API path with caching disabled and its own origin cannot poison the static paths. The risk is the default behaviour: a new path that matches /default inherits whatever the default does. Review the behaviour list as code, deploy configuration through infrastructure as code with a plan, and keep the previous configuration so a rollback is a re-apply rather than a rebuild."""},
 ],
 "practice": [
 {"task": "Serve a static site from a private S3 bucket through CloudFront with a custom domain and an ACM certificate, and prove the bucket is not publicly readable.",
 "good": """curl on the bucket's S3 URL returns 403, curl on the distribution returns 200, and the certificate is in us-east-1 with the domain validated by DNS. You can explain why the bucket policy names the distribution ARN."""},
 {"task": "Take a page with a one-day TTL and make a deploy visible in under two minutes without invalidating everything.",
 "good": """HTML on a short TTL with an invalidation in the deploy, assets with content-hashed names, and a measured time from deploy to the new content being served. The invalidation path list is small and deliberate."""},
 {"task": "Serve one private file with a signed URL and a whole private directory with signed cookies, and show both expiring.",
 "good": """A URL that works and then returns 403 after its expiry, a cookie that grants access to a path prefix, and the signing code on a server rather than in a client. You can state the expiry you chose and why."""},
 ],
 "next": [
 ["Amazon CloudFront developer guide", "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html"],
 ["Understanding the CloudFront cache key", "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/understanding-the-cache-key.html"],
 ["Serving private content with signed URLs and cookies", "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PrivateContent.html"],
 ["CloudFront Functions and Lambda@Edge", "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/edge-functions.html"],
 ["Configuring origin failover", "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/high_availability_origin_failover.html"],
 ["HTTP caching (MDN)", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching"],
 ],
}


# EXTRA-BLOCK: page-owned extras, read by scripts/build_pages.py
VIDEOS = {
 "A CDN is a cache with a contract": {
  "id": "RI9np1LWzqw",
  "title": "What Is A CDN? How Does It Work?",
  "channel": "ByteByteGo",
  "length": "4:24",
  "views": "399K",
  "why": "Four minutes that explain a CDN as a cache with edge locations, including why a miss is slower than no CDN. The clearest framing of the hit ratio before you touch a console."
 },
 "Distributions, origins and cache behaviours": {
  "id": "h2o3a2YhQa0",
  "title": "AWS CloudFront Caching and Behaviors",
  "channel": "Digital Cloud Training",
  "length": "11:29",
  "views": "19K",
  "why": "Walks a distribution with two origins and multiple behaviours in the console, which is the only way the ordering rule really lands. The behaviour-priority section is the one to keep."
 },
 "Cache keys and what actually varies": {
  "id": "22VfjhxR_nE",
  "title": "Amazon CloudFront Cache Policies Tutorial",
  "channel": "DumbTutorials",
  "length": "7:34",
  "views": "9.6K",
  "why": "Seven minutes on cache policies and cache keys with the hit-rate consequence shown, which is exactly the decision this page says decides both correctness and cost."
 },
 "TTLs, invalidation and stale content": {
  "id": "qF0q8iRrv_0",
  "title": "Amazon CloudFront Cache Policies | Invalidation",
  "channel": "JasCloudTech",
  "length": "10:38",
  "views": "9.3K",
  "why": "Covers TTL precedence and invalidation together, which is how they actually interact in an incident. The cost of invalidating everything is stated plainly, which most videos skip."
 },
 "TLS, custom domains and certificates": {
  "id": "obXuxyrUdNc",
  "title": "AWS ACM Certificate | Troubleshooting ACM Certificate validation with Route 53 | Route 53 DNS",
  "channel": "Cloud For Free",
  "length": "10:23",
  "views": "5.3K",
  "why": "Ten minutes on getting an ACM certificate validated through Route 53, including the failure where the certificate sits unvalidated and never appears in the CloudFront dropdown. That is the exact afternoon this section is about."
 },
 "Signed URLs and signed cookies": {
  "id": "Bbp6peXp0WU",
  "title": "How Signed URLs & Cookies Protect Your Cloud Data",
  "channel": "Hayk Simonyan",
  "length": "3:51",
  "views": "8.8K",
  "why": "Four minutes on what each mechanism protects and when to use which, from someone who explains the trust model rather than just the clicks. Short and correct."
 },
 "Edge compute: Functions and Lambda@Edge": {
  "id": "ggp6v1foizk",
  "title": "How to create Lambda@Edge? Introduction to CloudFront functions",
  "channel": "Tech With Piotr",
  "length": "7:49",
  "views": "7.9K",
  "why": "Builds a Lambda@Edge function end to end and shows where it attaches, which makes the difference from CloudFront Functions concrete. The deployment caveats are the useful part."
 },
 "Logs, metrics and the cache hit ratio": {
  "id": "Wkpl66NaqEA",
  "title": "Amazon Athena Explained: Querying S3 Data | Step by Step AWS Tutorial for Beginners",
  "channel": "Tiny Technical Tutorials",
  "length": "19:26",
  "views": "58K",
  "why": "A step-by-step Athena session over S3 data, which is the same path CloudFront standard logs land in: create the table, query the paths, read the result. Nineteen minutes of the practical half of this concept."
 }
}
COMPANY = [
 {
  "title": "A news publisher's paywalled site",
  "context": "A digital newspaper with 4 million monthly readers and 90,000 subscribers. Article pages are server-rendered, images are large, and traffic triples within minutes of a breaking story. Subscribers see a personalised header and full text; anonymous readers get a metered preview. The CDN is the difference between surviving a breaking story and not.",
  "flow": [
   {
    "step": "Split the cacheable from the personal: the article body is rendered without user data and cached for 60 seconds, and the header is fetched separately with the user's session.",
    "code": "# behaviour order matters: specific paths first\n# /assets/*   -> S3 origin, cache policy: immutable assets, TTL 1 year\n# /article/*  -> ALB origin, cache policy: no cookies, query strings none, TTL 60\n# /api/*      -> ALB origin, caching disabled\n# /default    -> ALB origin, TTL 30",
    "lang": "bash"
   },
   {
    "step": "Strip tracking parameters at the edge before the cache key is computed, so a campaign does not turn one article into ten thousand cache entries.",
    "code": "# viewer-request CloudFront Function\n# function handler(event) {\n#   var q = event.request.querystring;\n#   [\"utm_source\",\"utm_medium\",\"utm_campaign\",\"fbclid\",\"gclid\"].forEach(function(k){ delete q[k]; });\n#   return event.request;\n# }",
    "lang": "bash"
   },
   {
    "step": "Serve subscriber-only video and the e-paper through signed cookies, so the paywall is enforced at the edge rather than in the page template.",
    "code": "aws cloudfront create-key-group --key-group-config Name=news-signers,Items=[{PublicKeyId=K2ABCDEFGHIJK}]\n# the app sets CloudFront-Policy, CloudFront-Signature and CloudFront-Key-Pair-Id as cookies\n# scoped to /premium/* with a 30 minute expiry",
    "lang": "bash"
   },
   {
    "step": "Compress and convert: text with Brotli, images in WebP or AVIF, because egress on a breaking story is the bill that hurts.",
    "code": "# Compress: true on the article and asset behaviours\n# and the image pipeline writes .webp next to .jpg, with the origin choosing by Accept\ncurl -sI https://cdn.example.com/img/story-4471.webp | grep -i \"content-type\\|content-encoding\\\"",
    "lang": "bash"
   },
   {
    "step": "Watch the hit ratio per behaviour, because a single number hides the API path that is never cached and the article path that should be.",
    "code": "aws athena start-query-execution --query-string \"\n select cs_uri_stem, x_edge_result_type, count(*) n\n from cloudfront_logs where date = '2026-12-27' and cs_uri_stem like '/article/%'\n group by 1,2 order by n desc limit 20\" \\\n --query-execution-context Database=logs --result-configuration OutputLocation=s3://athena-results/",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "A breaking story sends 200,000 readers to one article in four minutes and the origin falls over.",
    "why": "The article behaviour had caching disabled because of an old personalisation feature, so every one of those readers hit the origin, and the origin's autoscaling took four minutes to catch up.",
    "fix": "The article body was split from the personalised header, caching was enabled with a 60-second TTL, and a request-collapsing setting on the origin let concurrent misses for the same URL wait for one origin fetch instead of all going through."
   },
   {
    "what": "A subscriber's name appears in the page served to an anonymous reader.",
    "why": "The article page was cached with the session cookie in the response body but not in the cache key, so the first subscriber's rendered page became the cached copy for everyone.",
    "fix": "No user data in the cached response at all: the header renders client-side from an authenticated API call. A synthetic test in CI requests the same article as two users and fails if either name appears in the other's response."
   },
   {
    "what": "The monthly bill jumps by 30 percent after a design change.",
    "why": "A new hero image is served as a 2.4 MB PNG with compression off, and it is on every article page, so the same bytes are transferred from every edge on every miss.",
    "fix": "An image pipeline that emits WebP at the right dimensions, compression on, and a cache key that ignores nothing relevant so the image is cached once per edge rather than per query string. The bill went back below the previous month."
   }
  ],
  "question": "A story is about to break and you expect ten times normal traffic. What do you check in the next five minutes, in what order?"
 },
 {
  "title": "A D2C storefront's global catalogue",
  "context": "A furniture brand sells in India, the UK and the US from one Shopify-backed storefront with a custom Next.js front end. Product images are the majority of the bytes, prices vary by region, and a price change must be live within a minute because the ads point at the page. The team runs CloudFront in front of S3 for assets and an ALB for pages.",
  "flow": [
   {
    "step": "One distribution, two origins, behaviours by path: assets from S3 with a year-long TTL and content-hashed names, pages from the ALB with a short TTL.",
    "code": "# /_next/static/* -> S3, cache policy immutable, TTL 31536000\n# /images/*       -> S3, cache policy immutable, TTL 31536000\n# /product/*      -> ALB, TTL 60, query string currency in the key\n# /api/*          -> ALB, caching disabled",
    "lang": "bash"
   },
   {
    "step": "Put the region in the cache key deliberately, because a price in rupees and a price in pounds are different responses for the same path.",
    "code": "aws cloudfront create-cache-policy --cache-policy-config '{\n \"Name\":\"product-by-currency\",\"MinTTL\":30,\"DefaultTTL\":60,\"MaxTTL\":120,\n \"ParametersInCacheKeyAndForwardedToOrigin\":{\n  \"EnableAcceptEncodingGzip\":true,\"EnableAcceptEncodingBrotli\":true,\n  \"CookiesConfig\":{\"CookieBehavior\":\"none\"},\n  \"HeadersConfig\":{\"HeaderBehavior\":\"whitelist\",\"Headers\":{\"Items\":[\"CloudFront-Viewer-Country\"]}},\n  \"QueryStringsConfig\":{\"QueryStringBehavior\":\"none\"}}}'",
    "lang": "bash"
   },
   {
    "step": "Make a price change visible in a minute: publish the new product JSON to S3, and invalidate only that product's path.",
    "code": "aws s3 cp products/4471.json s3://catalog-data/products/4471.json --cache-control \"max-age=60\"\naws cloudfront create-invalidation --distribution-id E1ABCDEFGHIJK --paths \"/product/4471\\\"",
    "lang": "bash"
   },
   {
    "step": "Serve the images from the edge in the size the page needs, not the 4000px original, and let the CDN cache each size separately.",
    "code": "# /images/tee-01-800.webp -> pre-generated at build time, immutable\n# one cache entry per size, no query strings, no cookies\ncurl -sI https://cdn.example.com/images/tee-01-800.webp | grep -i \"x-cache\\|content-length\\\"",
    "lang": "bash"
   },
   {
    "step": "Alarm on the hit ratio and on origin 5xx separately, so a cache regression and an application failure are different pages.",
    "code": "aws cloudwatch put-metric-alarm --alarm-name storefront-hit-rate \\\n --namespace AWS/CloudFront --metric-name CacheHitRate \\\n --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \\\n --statistic Average --period 1800 --evaluation-periods 2 --threshold 85 \\\n --comparison-operator LessThanThreshold --alarm-actions arn:aws:sns:ap-south-1:111122223333:oncall",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "A customer in the UK is charged in rupees, and the card declines.",
    "why": "Currency was decided by a cookie set client-side after the first page load, and the product page was cached before the cookie existed. The cached rupee page was served to UK visitors.",
    "fix": "Currency comes from CloudFront-Viewer-Country in the cache key, so the edge keeps one cached page per region, and the cookie is only an override that triggers a client-side refetch rather than a different cached page."
   },
   {
    "what": "A price change takes three hours to appear and the campaign overspends.",
    "why": "Product pages were cached for 24 hours by an origin header written for assets, and the deploy only invalidated the HTML, not the product paths.",
    "fix": "A 60-second TTL for product pages, an invalidation of the specific product path on publish, and a check in the publish pipeline that confirms the edge serves the new price before the campaign is marked live."
   },
   {
    "what": "The origin sees a request storm every time a popular product is restocked.",
    "why": "The product page was invalidated on restock, and every edge location fetched it independently at the same moment, so the origin received hundreds of simultaneous requests for one page.",
    "fix": "Origin request collapsing on the ALB behaviour, a short stale-while-revalidate window so the old page is served while one request refreshes it, and an invalidation that targets the path rather than a wildcard."
   }
  ],
  "question": "The ads point at a product page and the price must be right within a minute in three currencies. What is in the cache key, what is the TTL, and what has to happen on publish?"
 }
]
PROJECTS = [
 {
  "title": "A private static site behind CloudFront with a real domain",
  "brief": "Serve a static site from an S3 bucket that nobody can read directly, through CloudFront, on your own domain, with HTTPS, compression, and a deploy that invalidates only what it must.",
  "time": "An evening",
  "stack": "S3, CloudFront with origin access control, ACM in us-east-1, Route 53 or any DNS provider, a small build script",
  "steps": [
   {
    "text": "Create the bucket private, upload the build, and confirm it is not readable over S3.",
    "code": "aws s3 mb s3://my-site-bucket\naws s3 sync ./dist s3://my-site-bucket --delete --cache-control \"public, max-age=60\" \\\n --exclude \"assets/*\"\naws s3 sync ./dist/assets s3://my-site-bucket/assets --cache-control \"public, max-age=31536000, immutable\"\ncurl -s -o /dev/null -w \"%{http_code}\\n\" https://my-site-bucket.s3.ap-south-1.amazonaws.com/index.html   # 403",
    "lang": "bash"
   },
   {
    "text": "Create the distribution with origin access control and a bucket policy that names it.",
    "code": "aws cloudfront create-origin-access-control --origin-access-control-config \\\n Name=site-oac,SigningProtocol=sigv4,SigningBehavior=always,OriginAccessControlOriginType=s3\naws cloudfront create-distribution --origin-domain-name my-site-bucket.s3.ap-south-1.amazonaws.com \\\n --default-root-object index.html\n# then attach the OAC to the origin and the matching bucket policy",
    "lang": "bash"
   },
   {
    "text": "Add the custom domain and a certificate issued in us-east-1, validated by DNS.",
    "code": "aws acm request-certificate --domain-name www.example.com --validation-method DNS --region us-east-1\naws cloudfront update-distribution --id $DIST --distribution-config file://cfg.json\n# Aliases: [\"www.example.com\"], MinimumProtocolVersion: TLSv1.2_2021\ndig +short www.example.com",
    "lang": "bash"
   },
   {
    "text": "Make the deploy invalidate the HTML only, and prove the new content is live.",
    "code": "aws cloudfront create-invalidation --distribution-id $DIST --paths \"/index.html\" \"/products/*\"\nsleep 20\ncurl -s https://www.example.com/ | grep -o \"build-[a-z0-9]*\" | head -1",
    "lang": "bash"
   }
  ],
  "done": [
   "A 403 from the bucket URL and a 200 from the distribution, with the certificate validated",
   "Assets served with a one-year immutable TTL and HTML with a short one",
   "A deploy that invalidates two paths, not everything, and a check that the new build is live"
  ],
  "learn": "How a private origin and a public edge fit together, and why content-addressed assets remove the need for most invalidations. You also learn the one regional gotcha that stops the certificate from appearing."
 },
 {
  "title": "A signed-content pipeline for paid downloads",
  "brief": "Serve a paid PDF and a private video playlist so only a paying user can fetch them, with expiring access, no public objects, and a server that signs after it authenticates.",
  "time": "A weekend",
  "stack": "S3, CloudFront with a key group, a small Node or Python server, a signed URL for the PDF and signed cookies for the playlist",
  "steps": [
   {
    "text": "Generate a key pair, register the public half with CloudFront, and keep the private half in a secret store.",
    "code": "openssl genrsa -out private_key.pem 2048\nopenssl rsa -pubout -in private_key.pem -out public_key.pem\naws cloudfront create-public-key --public-key-config Name=dl-key,CallerReference=20261228,EncodedKey=file://public_key.pem\naws cloudfront create-key-group --key-group-config Name=dl-signers,Items=[{PublicKeyId=K2ABCDEFGHIJK}]",
    "lang": "bash"
   },
   {
    "text": "Sign on the server, after authentication, with a short expiry, and return only the URL.",
    "code": "from datetime import datetime, timedelta\nfrom cryptography.hazmat.primitives import hashes, serialization\nfrom cryptography.hazmat.primitives.asymmetric import padding\nimport base64, json\n\ndef sign(path, minutes=15):\n    policy = {\"Statement\":[{\"Resource\":f\"https://cdn.example.com{path}\",\n              \"Condition\":{\"DateLessThan\":{\"AWS:EpochTime\":int((datetime.utcnow()+timedelta(minutes=minutes)).timestamp())}}}]}\n    raw = json.dumps(policy, separators=(\",\",\":\")).encode()\n    sig = key.sign(raw, padding.PKCS1v15(), hashes.SHA1())\n    return f\"https://cdn.example.com{path}?Policy={b64(raw)}&Signature={b64(sig)}&Key-Pair-Id=K2ABCDEFGHIJK\\\"",
    "lang": "py"
   },
   {
    "text": "For the playlist, set signed cookies scoped to the path so every segment request carries the grant.",
    "code": "res.cookie(\"CloudFront-Policy\", b64(policy), { domain: \"cdn.example.com\", path: \"/premium\", secure: true });\nres.cookie(\"CloudFront-Signature\", b64(sig), { domain: \"cdn.example.com\", path: \"/premium\", secure: true });\nres.cookie(\"CloudFront-Key-Pair-Id\", \"K2ABCDEFGHIJK\", { domain: \"cdn.example.com\", path: \"/premium\", secure: true });",
    "lang": "js"
   },
   {
    "text": "Prove both directions: the signed request works, the unsigned one is refused, and both expire.",
    "code": "curl -s -o /dev/null -w \"%{http_code}\\n\" \"https://cdn.example.com/premium/report.pdf?Policy=...\"   # 200\ncurl -s -o /dev/null -w \"%{http_code}\\n\" \"https://cdn.example.com/premium/report.pdf\"                    # 403\nsleep 900; curl -s -o /dev/null -w \"%{http_code}\\n\" \"https://cdn.example.com/premium/report.pdf?Policy=...\"  # 403",
    "lang": "bash"
   }
  ],
  "done": [
   "A signed URL that works and expires, and a 403 for the same path without a signature",
   "Signed cookies granting access to a path prefix, with a session-length expiry",
   "No private key anywhere except the server's secret store, and no public objects in the bucket"
  ],
  "learn": "The trust model behind signed access, and why the signing key must never reach a client. You also learn when a URL is enough and when a cookie is the only workable option."
 },
 {
  "title": "A cache hit ratio investigation from the logs",
  "brief": "Take a distribution with a hit rate below 70 percent, find the paths responsible from the standard logs, fix the cache key or the TTL, and prove the improvement with the same query.",
  "time": "An afternoon",
  "stack": "CloudFront standard logs to S3, Athena or DuckDB, CloudWatch metrics, a load generator",
  "steps": [
   {
    "text": "Turn on standard logs and wait for them to land, then query the top paths by request count.",
    "code": "aws athena start-query-execution --query-string \"\n select cs_uri_stem, x_edge_result_type, count(*) n, sum(sc_bytes)/1e9 gb\n from cloudfront_logs where date = '2026-12-27'\n group by 1,2 order by n desc limit 20\" \\\n --query-execution-context Database=logs --result-configuration OutputLocation=s3://athena-results/",
    "lang": "bash"
   },
   {
    "text": "Separate the misses that are unavoidable from the ones the cache key is causing.",
    "code": "aws athena start-query-execution --query-string \"\n select cs_uri_stem, cs_uri_query, count(*) n\n from cloudfront_logs where date = '2026-12-27' and x_edge_result_type = 'Miss'\n group by 1,2 order by n desc limit 20\" \\\n --query-execution-context Database=logs --result-configuration OutputLocation=s3://athena-results/",
    "lang": "bash"
   },
   {
    "text": "Change one thing at a time: strip a parameter from the key, raise a TTL, or stop caching a path that should never have been cached.",
    "code": "aws cloudfront create-cache-policy --cache-policy-config '{\n \"Name\":\"assets-no-query\",\"MinTTL\":86400,\"MaxTTL\":31536000,\"DefaultTTL\":86400,\n \"ParametersInCacheKeyAndForwardedToOrigin\":{\n  \"EnableAcceptEncodingGzip\":true,\"EnableAcceptEncodingBrotli\":true,\n  \"CookiesConfig\":{\"CookieBehavior\":\"none\"},\"HeadersConfig\":{\"HeaderBehavior\":\"none\"},\n  \"QueryStringsConfig\":{\"QueryStringBehavior\":\"none\"}}}'",
    "lang": "bash"
   },
   {
    "text": "Measure again with the same query and put the before and after in the runbook.",
    "code": "aws cloudwatch get-metric-statistics --namespace AWS/CloudFront --metric-name CacheHitRate \\\n --dimensions Name=DistributionId,Value=E1ABCDEFGHIJK Name=Region,Value=Global \\\n --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T12:00:00Z --period 3600 --statistics Average\n# before: 64 percent, after: 91 percent, origin bytes down 70 percent",
    "lang": "bash"
   }
  ],
  "done": [
   "A per-path breakdown of hits and misses, and the three paths responsible for most of the misses",
   "One cache-key or TTL change, with the metric before and after",
   "An alarm on the hit rate, so the next regression is noticed the same day"
  ],
  "learn": "That the hit ratio is a per-path property, not a distribution property, and that the logs answer in one query what the console cannot answer at all. You also learn to change one variable at a time."
 }
]
INTERVIEW_KINDS = [
 "fundamentals",
 "practical",
 "fundamentals",
 "debugging",
 "practical",
 "system design",
 "system design",
 "debugging",
 "practical",
 "system design"
]
DIAGRAMS = {
 "concept": {
  "Cache keys and what actually varies": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Request\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Request</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">path, query string, headers, cookies</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a tracking parameter makes every request</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">unique</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Cache policy</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">decides what becomes the key</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a cookie in the key means one copy per user,</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">so the hit rate collapses</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Edge cache lookup</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">hit serves immediately, miss goes to the origin</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a key too narrow serves one user's response</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">to another</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Origin request policy</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">forwards headers and cookies without caching per</text><text x=\"16\" y=\"345\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">value</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: forgetting to forward a header the origin</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">needs, so every request looks anonymous</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Origin</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">produces the response that gets cached</text></svg>",
   "caption": "Where the cache key is decided, and the four ways it goes wrong.",
   "steps": [
    {
     "box": "Request",
     "does": "arrives at the nearest edge with everything the browser sent",
     "sends": "path, query string, selected headers, selected cookies",
     "breaks": "a campaign parameter that changes nothing in the body still fragments the cache, which is why stripping it at the edge is worth a function"
    },
    {
     "box": "Cache policy",
     "does": "selects exactly the inputs that change the response",
     "sends": "the cache key",
     "breaks": "the two failure directions are symmetric: too narrow leaks another user's data, too wide destroys the hit rate, and both look like a CDN problem"
    },
    {
     "box": "Edge cache",
     "does": "serves a stored response or forwards the request",
     "sends": "a hit response, or a forwarded request",
     "breaks": "a miss costs origin latency plus edge latency, so a hit rate below 80 percent can make the CDN slower than no CDN"
    },
    {
     "box": "Origin request policy",
     "does": "decides what the origin sees without splitting the cache",
     "sends": "headers, cookies and query strings passed upstream",
     "breaks": "a missing forwarded header makes the origin treat every request as anonymous, which is a correctness bug that looks like a cache bug"
    },
    {
     "box": "Origin",
     "does": "generates the canonical response for the key",
     "sends": "a body plus cache headers",
     "breaks": "an origin that varies on a request attribute the edge did not key on stores the wrong variant, and every subsequent hit is wrong"
    }
   ]
  }
 },
 "company": {
  "A news publisher's paywalled site": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Reader\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Reader</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">4M monthly, 10x during a breaking story</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a campaign link with UTM parameters</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fragments the cache for one article</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">CloudFront behaviours</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">assets immutable, article 60s, api uncached</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the article path falls to a default</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">behaviour with a 24 hour TTL</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Signed cookies</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">gate /premium/* behind a paying session</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the session cookie ends up in the cache key</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">and every reader gets their own copy</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">ALB origin</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">renders the article without user data</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the header is rendered server-side, so the</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">first reader's name is cached</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">S3 assets</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">images and JS, content-hashed, one year</text></svg>",
   "caption": "A paywalled publisher at the edge: what is cached, what is signed, and where the personal data must not go.",
   "steps": [
    {
     "box": "Reader",
     "does": "arrives from a link, a search result or a push notification",
     "sends": "a request with tracking parameters and a session cookie",
     "breaks": "breaking traffic is the design case: every decision has to hold at ten times normal, which rules out anything that only works at low volume"
    },
    {
     "box": "Behaviours",
     "does": "route each path to an origin with its own cache policy",
     "sends": "one cached article per URL, per region",
     "breaks": "the ordering rule decides everything: an article path that falls to /default inherits a TTL meant for something else"
    },
    {
     "box": "Signed cookies",
     "does": "grant access to a path prefix for a session",
     "sends": "cookies CloudFront validates before serving",
     "breaks": "putting the session in the cache key destroys the hit rate, and leaving the personalised body in the cached response leaks it"
    },
    {
     "box": "Origin",
     "does": "renders the public part of the article",
     "sends": "HTML without any user data",
     "breaks": "the moment the header is server-rendered with a name, the cache becomes a disclosure channel"
    },
    {
     "box": "Assets",
     "does": "served from S3 with hashed names and long TTLs",
     "sends": "bytes, compressed",
     "breaks": "image weight is the egress line: a design change that doubles image size doubles the bill without changing traffic"
    }
   ]
  }
 }
}

# the three standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Origin shield and cache hierarchy",
  "body": "A CloudFront edge location is not the only layer: behind it there is a regional cache and, when you enable it, an origin shield, which is a single additional caching layer that every edge in a region goes through. Without it, ten edges missing the same object send ten requests to the origin at the same moment, which is the stampede the cache existed to prevent. With it, the shield collapses them into one request and the origin sees one. The shield helps most when the hit rate is low, the origin is slow or expensive, and the same objects are requested from many locations, which is the normal shape of a product catalogue with a global audience. It costs an extra hop on a miss and nothing on a hit. Two details: choose the shield region close to the origin rather than to the users, and expect the hit rate to rise in the metrics rather than assume it, because a shield in front of an origin that sets no-store does nothing at all.",
  "code": r'''# origin shield plus the cache behaviour that makes it worth having
import boto3

cf = boto3.client("cloudfront", region_name="us-east-1")

dist = cf.create_distribution(DistributionConfig={
    "CallerReference": "catalogue-2026-12-28",
    "Comment": "catalogue",
    "Enabled": True,
    "Origins": {
        "Quantity": 1,
        "Items": [{
            "Id": "app-origin",
            "DomainName": "origin.example.com",
            "CustomOriginConfig": {"HTTPPort": 80, "HTTPSPort": 443,
                                   "OriginProtocolPolicy": "https-only"},
            "OriginShield": {"Enabled": True, "OriginShieldRegion": "ap-south-1"},
        }],
    },
    "DefaultCacheBehavior": {
        "TargetOriginId": "app-origin",
        "ViewerProtocolPolicy": "redirect-to-https",
        "CachePolicyId": "658327ea-f89d-4fab-a63d-7e88639e58f6",   # managed: caching optimised
        "OriginRequestPolicyId": "216adef6-5c7f-47e4-b989-5492eafa07d3",
        "AllowedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]},
    },
})
print(dist["Distribution"]["DomainName"])''',
  "lang": "python"},
 {"name": "WAF, Shield and geo restriction",
  "body": "Three protections attach to a distribution and they work at different layers. Shield Standard is always on and absorbs network-layer floods without configuration; Shield Advanced adds layer-seven protection, a response team and cost protection for the scaling an attack causes. WAF is the rules layer: managed groups for the common injection and bot signatures, rate-based rules for one IP sending too much, IP reputation, and geo matching. Geo restriction is the blunt version of the same idea, a country allowlist or blocklist on the distribution itself, and it is right for licensing and wrong as a security control, because a determined attacker uses a proxy in an allowed country. Two operational rules. Put every new WAF rule in count mode and read the sampled requests before blocking, because a rule that blocks a partner's integration produces a ticket before it produces a metric. And log the WAF to a bucket you keep, since a blocked request nobody can inspect is indistinguishable from a bug.",
  "code": r'''# a rate-based rule and geo restriction, with the rule in count mode first
from aws_cdk import Stack, aws_wafv2 as waf, aws_cloudfront as cf

class Edge(Stack):
    def __init__(self, scope, id):
        super().__init__(scope, id)

        acl = waf.CfnWebACL(self, "Acl", scope="CLOUDFRONT",
            default_action=waf.CfnWebACL.DefaultActionProperty(allow={}),
            visibility_config=waf.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True, metric_name="cf-acl", sampled_requests_enabled=True),
            rules=[waf.CfnWebACL.RuleProperty(
                name="rate-per-ip", priority=1,
                action=waf.CfnWebACL.RuleActionProperty(count={}),      # count first, block later
                statement=waf.CfnWebACL.StatementProperty(
                    rate_based_statement=waf.CfnWebACL.RateBasedStatementProperty(
                        limit=2000, aggregate_key_type="IP")),
                visibility_config=waf.CfnWebACL.VisibilityConfigProperty(
                    cloud_watch_metrics_enabled=True, metric_name="rate", sampled_requests_enabled=True))])

        cf.CfnDistribution(self, "Dist", distribution_config=cf.CfnDistribution.DistributionConfigProperty(
            enabled=True, web_acl_id=acl.attr_arn,
            restrictions=cf.CfnDistribution.RestrictionsProperty(
                geo_restriction=cf.CfnDistribution.GeoRestrictionProperty(
                    restriction_type="whitelist", locations=["IN", "AE", "SG"]))))''',
  "lang": "python"},
 {"name": "Dynamic content and websockets",
  "body": "CloudFront caches what it can and proxies what it cannot, so a distribution can sit in front of an API, not only in front of a static site. Three settings decide whether that works. Forward only what the origin needs, through an origin request policy, because a cache key that includes every header caches nothing. Disable caching for the paths that must not be shared, an account page or a cart, with a cache policy of zero TTL and a cache-control of no-store, so the distribution is a proxy and nothing more. And raise the origin timeout for anything slow, since the default read timeout is short enough to fail a report that takes thirty seconds. For real-time traffic, CloudFront supports WebSocket upgrades on the distribution, and the connection then stays open to the origin with no caching involved, which is a different mode from the request-and-response path and has its own idle timeout to be aware of.",
  "code": r'''# one distribution, two behaviours: cached static assets, uncached API and websockets
import boto3

cf = boto3.client("cloudfront", region_name="us-east-1")

config = cf.create_distribution(DistributionConfig={
    "CallerReference": "app-2026-12-28",
    "Enabled": True,
    "Origins": {"Quantity": 1, "Items": [{
        "Id": "api", "DomainName": "api.example.com",
        "CustomOriginConfig": {"HTTPPort": 80, "HTTPSPort": 443,
                               "OriginProtocolPolicy": "https-only",
                               "OriginReadTimeout": 60,        # the default is too short for reports
                               "OriginKeepaliveTimeout": 5}}]},
    "DefaultCacheBehavior": {                              # static: cached
        "TargetOriginId": "api", "ViewerProtocolPolicy": "redirect-to-https",
        "CachePolicyId": "658327ea-f89d-4fab-a63d-7e88639e58f6",
        "AllowedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
    "CacheBehaviors": {"Quantity": 2, "Items": [
        {"PathPattern": "/api/*", "TargetOriginId": "api",       # dynamic: proxy only
         "ViewerProtocolPolicy": "https-only",
         "CachePolicyId": "4135ea2d-6df8-44a3-9df3-4b5a84be39ad",  # managed: caching disabled
         "OriginRequestPolicyId": "b689b0a8-53d0-40ab-baf2-68738e2966ac",
         "AllowedMethods": {"Quantity": 7,
                            "Items": ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]}},
        {"PathPattern": "/ws/*", "TargetOriginId": "api",        # websockets: upgrade, no cache
         "ViewerProtocolPolicy": "https-only",
         "CachePolicyId": "4135ea2d-6df8-44a3-9df3-4b5a84be39ad",
         "AllowedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
    ]},
})
print(config["Distribution"]["DomainName"])''',
  "lang": "python"},
]
