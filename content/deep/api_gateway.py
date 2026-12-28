# -*- coding: utf-8 -*-
"""Deep page: API Gateway."""
from diagrams import chain, steps  # EXTRA-BLOCK

PAGE = {
 "title": "API Gateway",
 "standfirst": "An API gateway is the one place every request passes through, which makes it the cheapest place to enforce identity, quota and shape, and the most expensive place to put logic. Learn what belongs at the edge and what belongs behind it, and the gateway stops being a mystery box that fails in new ways.",
 "what": {
 "plain": """An API gateway sits between clients and the services behind them. It terminates TLS, matches a route to a backend, checks who is calling, applies a rate limit, optionally transforms the request, calls the backend, and returns the response. Managed versions (Amazon API Gateway, Azure API Management, Google API Gateway, Kong, NGINX, Envoy) add quotas, API keys, usage plans, caching, logging and tracing. It is a reverse proxy with an opinion about identity and traffic, and the important part is that it is a single choke point: everything you enforce there applies to every client, and everything you break there breaks every client.""",
 "picture": """A team puts a Lambda behind an API Gateway and ships. Six months later there are 40 routes, three of them public that should not be, no per-client quota, and a mobile app that retries aggressively after a 500. One bad deploy makes the gateway return 502s and the retry storm takes the Lambda's concurrency to the account limit, which takes down a different product that shares the account. Nothing in the application was wrong. The edge had no limit, no timeout budget and no distinction between a client's error and the system's.""",
 "aside": """The mental model: the gateway is a policy layer, not an application layer. Identity, quota, routing, timeout and shape belong there. Business logic does not, because every change to it is a change to every client's path and cannot be tested like a service.""",
 },
 "why": {
 "problem": """You have more than one service, more than one client, and a need to know who is calling and how much. Doing auth, quota and TLS in each service means five implementations and five bugs. A gateway centralises those, gives you one place to see traffic and one place to turn a client off, and lets the services behind it assume the request has already been authenticated.""",
 "before": """Before gateways, a load balancer spread traffic and each application did its own auth, its own rate limiting and its own TLS termination, usually badly and differently. The gateway emerged from the need to expose internal services to partners and mobile apps without exposing the services themselves, and the realisation that a per-client quota is a business rule that belongs in infrastructure rather than in a controller.""",
 "aside": """The trade is a new single point of failure and a new deployment surface. A gateway misconfiguration is an outage for every route, and its limits (payload size, timeout, header count) become your API's limits whether you like it or not.""",
 },
 "concepts": [
 {"name": "What a gateway is for, and what it is not",
 "body": """A gateway does five things well: terminate TLS, route by host and path, authenticate the caller, apply quota and rate limits, and emit logs, metrics and traces for every request. It is also a reasonable place for response caching and for header and payload reshaping. It is a bad place for business rules, for joins across services, for anything stateful, and for logic that changes often, because every change is a deploy of the thing in front of everything. The test worth applying: if the rule is about who may call or how much, it belongs at the edge; if it is about what the answer is, it belongs in a service. Teams that blur this end up with a gateway that is really a monolith with worse testing.""",
 "code": r"""# what is actually deployed, and what each route does
aws apigateway get-rest-apis --query 'items[].[id,name,createdDate]' --output table
aws apigateway get-resources --rest-api-id a1b2c3d4e5 --query 'items[].[path,resourceMethods]' --output table

# the shape of a request as the gateway sees it, before any backend
aws apigateway test-invoke-method --rest-api-id a1b2c3d4e5 \
 --resource-id abc123 --http-method GET --path-with-query-string "/orders/4471?fields=total" \
 --headers '{"Authorization":"Bearer eyJ..."}'""",
 "lang": "bash"},
 {"name": "Routes, methods and integrations",
 "body": """A route is a method plus a path pattern, and an integration is what happens when it matches: a Lambda invocation, an HTTP call to a URL, or a mock. Path parameters are declared in the pattern (/orders/{id}) and turned into a request context the backend receives. The detail that catches people is the difference between a proxy integration, which passes the whole request through, and a custom integration, which requires mapping templates. Proxy integrations are the default for good reason: fewer places for a header to disappear. Route design is API design: version in the path, resources as nouns, and one route per thing a client actually does. A gateway with 200 routes and no naming convention is a gateway nobody can safely change.""",
 "code": r"""aws apigatewayv2 create-api --name orders-http --protocol-type HTTP \
 --cors-configuration AllowOrigins="https://shop.example.com",AllowMethods="GET,POST"

aws apigatewayv2 create-integration --api-id a1b2c3d4e5 --integration-type AWS_PROXY \
 --integration-uri arn:aws:lambda:ap-south-1:111122223333:function:orders-api \
 --payload-format-version 2.0

aws apigatewayv2 create-route --api-id a1b2c3d4e5 --route-key "GET /orders/{id}" \
 --target integrations/abc123
aws apigatewayv2 create-route --api-id a1b2c3d4e5 --route-key "POST /orders" \
 --target integrations/abc123

aws apigatewayv2 get-routes --api-id a1b2c3d4e5 \
 --query 'Items[].[RouteKey,Target,AuthorizationType]' --output table""",
 "lang": "bash"},
 {"name": "Auth at the edge: keys, JWT and Lambda authorizers",
 "body": """Three mechanisms, in increasing order of work. An API key identifies a client for quota purposes; it does not authenticate a user and it is not a secret worth much, because it travels in a header and ends up in mobile binaries. A JWT authorizer validates a token's signature against an issuer's keys, checks the audience and the expiry, and passes the claims to the backend; it is the right choice when you already have an identity provider issuing tokens. A Lambda or custom authorizer runs your own code for the cases neither covers: a legacy session cookie, a partner-specific signature, a database lookup. Whichever you use, the backend must not re-implement the check, and the gateway must reject before the backend is invoked, or you have paid for the call and done the work twice.""",
 "code": r"""# a JWT authorizer against Cognito, with the audience checked
aws apigatewayv2 create-authorizer --api-id a1b2c3d4e5 --name cognito \
 --authorizer-type JWT \
 --identity-source '$request.header.Authorization' \
 --jwt-configuration Issuer="https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_abc123",Audience="4k2j3h4g5f6d7s8a9q0w"

# and the route that requires it
aws apigatewayv2 update-route --api-id a1b2c3d4e5 --route-id r1a2b3 \
 --authorization-type JWT --authorizer-id auth123

# the claims the backend receives, so it can trust them without re-verifying
aws apigatewayv2 get-authorizers --api-id a1b2c3d4e5 \
 --query 'Items[].[Name,AuthorizerType,IdentitySource]' --output table""",
 "lang": "bash"},
 {"name": "Throttling, quotas and usage plans",
 "body": """Throttling is per second: a rate and a burst, applied at the account, the stage, the route or the client. Quotas are per day, week or month, and they exist to stop a client consuming the whole system over time. A usage plan binds an API key to both, which is how a partner API enforces different limits for different customers. The behaviour that matters is what happens at the limit: the gateway returns 429 with a Retry-After, and a well-behaved client backs off, while a naive one retries immediately and turns a throttle into an outage. Two numbers to set deliberately: the burst, because it decides how much a spike can absorb before clients see errors, and the account-level throttle, because it is the last line of defence when one route misbehaves.""",
 "code": r"""aws apigateway create-usage-plan --name partner-standard \
 --throttle burstLimit=200,rateLimit=100 \
 --quota limit=1000000,period=MONTH \
 --api-stages apiId=a1b2c3d4e5,stage=prod

aws apigateway create-api-key --name partner-acme --enabled
aws apigateway create-usage-plan-key --usage-plan-id plan123 --key-id key456 --key-type API_KEY

# stage-level throttling, the guardrail that covers every client at once
aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations op=replace,path=/*/*/throttling/rateLimit,value=500 \
 op=replace,path=/*/*/throttling/burstLimit,value=1000

# what was actually throttled, by key
aws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name Throttle \
 --dimensions Name=ApiName,Value=orders-http --start-time 2026-12-28T00:00:00Z \
 --end-time 2026-12-28T06:00:00Z --period 300 --statistics Sum""",
 "lang": "bash"},
 {"name": "Request and response transformation",
 "body": """Transformation lets the edge adapt a client's shape to a backend's shape: rename a field, wrap a response, strip a header, reject a request that is missing a required field. It is genuinely useful when you cannot change the client (a mobile app in the wild) or the backend (a vendor API). It is also the feature that turns a gateway into an untestable application: a mapping template is code, written in a language nobody on the team knows well, deployed with no unit tests, and its failures look like 502s. Two rules keep it honest: validate at the edge with a schema rather than hand-written checks, and keep transformations to renaming and shaping, never to decisions about what the response should contain.""",
 "code": r"""# validate the body against a schema before the backend is called
aws apigateway create-model --rest-api-id a1b2c3d4e5 --name OrderInput \
 --content-type application/json \
 --schema '{"$schema":"http://json-schema.org/draft-04/schema#","type":"object","required":["sku","qty"],"properties":{"sku":{"type":"string"},"qty":{"type":"integer","minimum":1}}}'

aws apigateway update-method --rest-api-id a1b2c3d4e5 --resource-id abc123 --http-method POST \
 --patch-operations op=replace,path=/requestValidatorId,value=validator789

# a response mapping that wraps the backend's shape for the client
# 200: {"id": "$input.path('$.orderId')", "status": "$input.path('$.state')"}

# and the integration response that strips an internal header
aws apigateway update-integration-response --rest-api-id a1b2c3d4e5 \
 --resource-id abc123 --http-method POST --status-code 200 \
 --patch-operations op=remove,path=/responseParameters/method.response.header.X-Internal-Trace""",
 "lang": "bash"},
 {"name": "Caching at the gateway",
 "body": """A gateway cache stores a response for a route and serves it to the next caller without touching the backend. It is the cheapest latency win in the stack and the easiest way to serve stale or wrong data, because the cache key is decided by the gateway, not by you. On API Gateway the key is the path and query string by default, so a response that varies by Authorization header or by a custom header will be served to the wrong caller unless you add that header to the key. Caching is off by default and costs extra per hour, which is a feature: a cache you did not ask for is a bug you did not ask for. The rule that keeps it safe is that only GET responses with no user-specific content should be cached, and the key must include every input that changes the body.""",
 "code": r"""aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations op=replace,path=/*/*/caching/enabled,value=true \
 op=replace,path=/*/*/caching/ttlInSeconds,value=300 \
 op=replace,path=/*/*/caching/cacheKeyParameters,value=method.request.querystring.locale

# invalidate one key when the underlying data changes, rather than the whole cache
aws apigateway flush-stage-cache --rest-api-id a1b2c3d4e5 --stage-name prod

# the metric that tells you whether the cache is helping
aws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name CacheHitCount \
 --dimensions Name=ApiName,Value=orders-rest --start-time 2026-12-28T00:00:00Z \
 --end-time 2026-12-28T06:00:00Z --period 300 --statistics Sum""",
 "lang": "bash"},
 {"name": "Timeouts, retries and the failure amplifier",
 "body": """Every gateway has a timeout, and most of them are shorter than the backend's worst case. API Gateway's REST integration timeout is 29 seconds, which is not configurable, and a Lambda behind it that takes 30 seconds returns a 504 to the client while the function keeps running and billing. On the other side, a client that retries a 504 immediately multiplies the load at exactly the moment the backend is struggling. The design that survives this: a timeout budget chosen from the client's patience and passed down, retries only on idempotent requests with exponential backoff and jitter, and a circuit breaker or a concurrency limit so a failing backend is shed rather than amplified. The gateway can enforce some of this; the client library must enforce the rest.""",
 "code": r"""# the 29 second wall: make the backend asynchronous beyond it
aws apigateway update-integration --rest-api-id a1b2c3d4e5 --resource-id abc123 \
 --http-method POST --patch-operations op=replace,path=/timeoutInMillis,value=29000

# for anything longer, accept and return 202 with a job id
aws stepfunctions start-execution --state-machine-arn arn:aws:states:ap-south-1:111122223333:stateMachine:report \
 --input '{"order_id":4471}'

# a retry policy that cannot storm: idempotency key, backoff, jitter, cap
# for attempt in range(3):
#     r = post(url, json=body, headers={"Idempotency-Key": key}, timeout=5)
#     if r.status_code < 500: return r
#     sleep(min(2 ** attempt, 8) * (0.5 + random.random()))""",
 "lang": "bash"},
 {"name": "Logs, metrics and tracing at the edge",
 "body": """The gateway sees every request first, which makes it the best place to measure latency, error rate and caller identity, and the worst place to store verbose payloads. Turn on access logs with a structured format that includes request id, route, status, latency and caller, because those five fields answer most incidents. Turn on execution logs only while debugging: they are expensive and they can contain tokens. Emit metrics per route, not just per API, or one bad route hides inside a healthy average. And propagate a trace id from the edge into every backend, or you will be correlating timestamps by hand at 2am. X-Ray, OpenTelemetry or the platform's own tracing all work; the only requirement is that the id is created once, at the edge, and passed down.""",
 "code": r"""aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations \
 op=replace,path=/*/*/logging/loglevel,value=INFO \
 op=replace,path=/*/*/logging/dataTrace,value=false \
 op=replace,path=/*/*/metrics/enabled,value=true \
 op=replace,path=/*/*/tracing/enabled,value=true

# a structured access log line you can actually query
# {"requestId":"$context.requestId","route":"$context.resourcePath",
#  "status":"$context.status","latency":$context.responseLatency,
#  "caller":"$context.identity.userArn","integrationStatus":"$context.integration.status"}

aws logs filter-log-events --log-group-name API-Gateway-Execution-Logs_a1b2c3d4e5/prod \
 --filter-pattern '{ $.status = 502 }' --limit 5""",
 "lang": "bash"},
 {"name": "REST, HTTP and WebSocket APIs",
 "body": """On AWS, the product name covers three different things. REST APIs are the original: the most features (API keys, usage plans, request validation, caching, mapping templates), the highest price per request and the highest latency. HTTP APIs are the newer, cheaper, lower-latency option that covers JWT authorizers, Lambda and HTTP integrations, and throttling, but not API keys, usage plans, caching or request validation. WebSocket APIs hold a persistent connection and route on a route key rather than a path, which is how you push to a browser without polling. The decision is a feature checklist, not a preference: if you need usage plans or caching, REST; if you need cheap and fast proxying with JWT, HTTP; if the client needs a push, WebSocket. Other vendors have their own split (Azure API Management, Kong, Envoy), and the same question applies.""",
 "code": r"""# the two API types side by side, in one account
aws apigateway get-rest-apis --query 'items[].[name,createdDate]' --output table
aws apigatewayv2 get-apis --query 'Items[].[Name,ProtocolType,CreatedDate]' --output table

# a WebSocket route that reacts to a client message and a disconnect
aws apigatewayv2 create-api --name chat --protocol-type WEBSOCKET \
 --route-selection-expression '$request.body.action'
aws apigatewayv2 create-integration --api-id ws123 --integration-type AWS_PROXY \
 --integration-uri arn:aws:lambda:ap-south-1:111122223333:function:chat-handler
aws apigatewayv2 create-route --api-id ws123 --route-key '$connect' --target integrations/wsint
aws apigatewayv2 create-route --api-id ws123 --route-key '$disconnect' --target integrations/wsint""",
 "lang": "bash"},
 {"name": "Stages, canaries and versioning",
 "body": """A stage is a named deployment of the API (dev, prod, v2) with its own throttling, caching, logging and variables. Versioning in the path (/v1, /v2) is the most common approach and the easiest to operate, because a route either exists in the version or it does not. Canary deployments on API Gateway let a stage send a percentage of traffic to a different deployment, which is the closest thing to a traffic split without a second API. The discipline that makes this safe is that every change goes through a stage and a canary, and that a rollback is a re-point to the previous deployment rather than a code revert. Without that, the gateway becomes the one component nobody dares to change.""",
 "code": r"""aws apigateway create-deployment --rest-api-id a1b2c3d4e5 --stage-name prod \
 --variables env=prod,version=v1
aws apigateway create-deployment --rest-api-id a1b2c3d4e5 --stage-name prod \
 --canary-settings percentTraffic=10,useStageCache=false

# promote or roll back by moving the canary, not by editing code
aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations op=replace,path=/canarySettings/percentTraffic,value=100

aws apigateway get-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --query '{canary:canarySettings,variables:variables,throttle:methodSettings}'""",
 "lang": "bash"},
 ],
 "worked": [
 {"title": "A public route that should not have been",
 "problem": """A partner finds an internal admin endpoint through an API Gateway route that was deployed without an authorizer. The route works, returns data, and has been live for four months. Nobody knows which deployment introduced it.""",
 "steps": [
 {"text": "Find every route and its authorization type, from the API rather than from memory or a wiki.",
  "code": r"""aws apigatewayv2 get-routes --api-id a1b2c3d4e5 \
 --query 'Items[].[RouteKey,AuthorizationType,AuthorizerId]' --output table
# GET /admin/users    NONE    None""",
  "lang": "bash"},
 {"text": "Close it, and make the default for a new route explicit in the deploy pipeline rather than in a review checklist.",
  "code": r"""aws apigatewayv2 update-route --api-id a1b2c3d4e5 --route-id r9z8y7 \
 --authorization-type JWT --authorizer-id auth123

# in the infrastructure code, every route must name an authorizer or fail the plan
# resource "aws_apigatewayv2_route" "r" {
#   authorization_type = "JWT"
#   authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
# }""",
  "lang": "bash"},
 {"text": "Add the detection that would have caught it: a scheduled check comparing deployed routes against the expected set.",
  "code": r"""aws apigatewayv2 get-routes --api-id a1b2c3d4e5 --query 'Items[?AuthorizationType==`NONE`].RouteKey' \
 --output text | tr '\t' '\n' > /tmp/open.txt
diff <(sort expected_open_routes.txt) <(sort /tmp/open.txt) || echo "UNEXPECTED PUBLIC ROUTE\"""",
  "lang": "bash"},
 {"text": "Check the access logs to see what was actually called, before deciding whether this is an incident or a near miss.",
  "code": r"""aws logs filter-log-events --log-group-name API-Gateway-Execution-Logs_a1b2c3d4e5/prod \
 --filter-pattern '{ $.route = "/admin/users" }' --start-time $(date -d '30 days ago' +%s000) \
 --query 'events[].message' --output text | head -5""",
  "lang": "bash"},
 ],
 "final": """The route closed, the pipeline refusing to deploy a route without an authorizer, and a daily diff that reports any public route not on the expected list. The next one is caught in a day, not in four months."""},
 {"title": "A retry storm that took down a different product",
 "problem": """A mobile app retries any 5xx immediately, three times. A Lambda behind the gateway hits its concurrency limit, returns 429, the app treats it as a failure and retries instantly, and the account's concurrency is consumed by the retries, which takes down an unrelated service in the same account.""",
 "steps": [
 {"text": "Confirm the mechanism from the metrics: throttles on the function, and a request count that rises while useful throughput falls.",
  "code": r"""aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name Throttles \
 --dimensions Name=FunctionName,Value=orders-api \
 --start-time 2026-12-28T09:00:00Z --end-time 2026-12-28T10:00:00Z --period 60 --statistics Sum
aws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name Count \
 --dimensions Name=ApiName,Value=orders-http \
 --start-time 2026-12-28T09:00:00Z --end-time 2026-12-28T10:00:00Z --period 60 --statistics Sum""",
  "lang": "bash"},
 {"text": "Put the limit at the edge so retries meet a 429 with a Retry-After instead of consuming backend concurrency.",
  "code": r"""aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations op=replace,path=/*/*/throttling/rateLimit,value=300 \
 op=replace,path=/*/*/throttling/burstLimit,value=600
# and a usage plan per client key, so one client cannot consume the stage
aws apigateway update-usage-plan --usage-plan-id plan123 \
 --patch-operations op=replace,path=/throttle/rateLimit,value=50""",
  "lang": "bash"},
 {"text": "Fix the client: exponential backoff with jitter, respect Retry-After, and retry only idempotent requests.",
  "code": r"""async function post(path, body, key, attempt = 0) {
  const res = await fetch(BASE + path, { method: "POST",
    headers: { "Idempotency-Key": key, "Content-Type": "application/json" },
    body: JSON.stringify(body) });
  if (res.status === 429 || res.status >= 500) {
    if (attempt >= 3) throw new Error("giving up after " + attempt);
    const retryAfter = Number(res.headers.get("Retry-After") || 0) * 1000;
    const backoff = Math.min(2 ** attempt * 500, 8000) * (0.5 + Math.random());
    await new Promise(r => setTimeout(r, Math.max(retryAfter, backoff)));
    return post(path, body, key, attempt + 1);
  }
  return res.json();
}""",
  "lang": "js"},
 {"text": "Separate the products so one workload cannot consume another's concurrency, and alarm on throttles rather than on errors.",
  "code": r"""aws lambda put-function-concurrency --function-name orders-api --reserved-concurrent-executions 200
aws cloudwatch put-metric-alarm --alarm-name orders-throttles \
 --namespace AWS/Lambda --metric-name Throttles --dimensions Name=FunctionName,Value=orders-api \
 --statistic Sum --period 60 --evaluation-periods 3 --threshold 50 \
 --comparison-operator GreaterThanThreshold --alarm-actions arn:aws:sns:ap-south-1:111122223333:oncall""",
  "lang": "bash"},
 ],
 "final": """A quota at the edge, a client that backs off correctly, reserved concurrency so the blast radius is one product, and an alarm on throttles. The retry storm becomes a 429 the client handles."""},
 {"title": "The 29 second timeout that returned 504 while the work succeeded",
 "problem": """A report endpoint takes 40 seconds. The gateway returns 504 at 29 seconds, the client shows an error, and the report is generated anyway. Users retry, so three reports are generated per click and the queue fills with duplicates.""",
 "steps": [
 {"text": "Establish the hard limit and stop fighting it: the REST integration timeout is 29 seconds and cannot be raised.",
  "code": r"""aws apigateway get-integration --rest-api-id a1b2c3d4e5 --resource-id abc123 --http-method POST \
 --query '{type:type,timeout:timeoutInMillis,uri:uri}'""",
  "lang": "bash"},
 {"text": "Change the contract: accept the request, return 202 with a job id, and let the client poll. This is the pattern for anything that cannot finish inside the budget.",
  "code": r"""POST /reports -> 202 {"job_id":"9f2c...","status_url":"/reports/9f2c..."}
GET /reports/9f2c -> 200 {"status":"running"} | {"status":"done","url":"..."}""",
  "lang": "bash"},
 {"text": "Make the submission idempotent, so the retry that used to create a second report now returns the same job.",
  "code": r"""aws dynamodb put-item --table-name report_jobs --item \
 '{"idem_key":{"S":"user-42-2026-12-28"},"job_id":{"S":"9f2c"},"status":{"S":"queued"}}' \
 --condition-expression "attribute_not_exists(idem_key)\"""",
  "lang": "bash"},
 {"text": "Verify the whole path, including the case where the client gives up: the job must still complete and the result must be fetchable later.",
  "code": r"""curl -s -X POST https://api.example.com/reports -H "Idempotency-Key: user-42-2026-12-28" -d '{}'
# {"job_id":"9f2c","status":"queued"}    202
curl -s -X POST https://api.example.com/reports -H "Idempotency-Key: user-42-2026-12-28" -d '{}'
# {"job_id":"9f2c","status":"queued"}    same job, not a second one""",
  "lang": "bash"},
 ],
 "final": """A 202 and a job id instead of a 504, idempotency so a retry is free, and a poll endpoint the client can use after a refresh. The queue stops filling with duplicate reports."""},
 ],
 "mistakes": [
 {"title": "Using API keys as authentication",
 "wrong": r"""aws apigateway create-api-key --name mobile-app --enabled
# the key is embedded in the mobile binary and treated as proof of identity""",
 "right": r"""aws apigatewayv2 create-authorizer --api-id a1b2c3d4e5 --name cognito --authorizer-type JWT \
 --identity-source '$request.header.Authorization' \
 --jwt-configuration Issuer="https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_abc123",Audience="4k2j3h4g"
# keys stay, but only to attribute quota to a client""",
 "why": """An API key travels in a header, is extractable from any app binary, and identifies a client rather than a person. Anyone who has it can call as that client, and rotating it breaks every installed app. Use a JWT from an identity provider for authentication and keep keys for quota attribution."""},
 {"title": "Doing authorisation in the backend and authentication at the edge",
 "wrong": r"""// the Lambda re-reads the token and decides what the user may do
exports.handler = async (event) => {
  const claims = jwt.decode(event.headers.Authorization.split(" ")[1]);
  if (claims.role !== "admin") return { statusCode: 403 };
};""",
 "right": r"""# the gateway verifies the signature and the audience; the service trusts the claims it is given
aws apigatewayv2 update-route --api-id a1b2c3d4e5 --route-id r9z8y7 \
 --authorization-type JWT --authorizer-id auth123
# and the service checks authorisation on the resource it owns, from the verified claim
# if claims["sub"] != order.customer_id: return 404""",
 "why": """jwt.decode does not verify a signature, so the service is trusting an unverified token. Verification belongs at the edge, once; authorisation on a specific resource still belongs in the service, because only it knows who owns the row."""},
 {"title": "Caching without adding the header to the cache key",
 "wrong": r"""aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations op=replace,path=/*/*/caching/enabled,value=true
# /orders/me is now cached for every user""",
 "right": r"""aws apigateway update-stage --rest-api-id a1b2c3d4e5 --stage-name prod \
 --patch-operations op=replace,path=/*/*/caching/enabled,value=true \
 op=replace,path=/*/*/caching/cacheKeyParameters,value=method.request.header.Authorization
# and better: do not cache user-specific routes at all""",
 "why": """The default cache key is the path and query string, so two users hitting the same path share a cached response. That is a data leak, not a performance problem. Cache only responses that are identical for every caller, or put every varying input in the key."""},
 {"title": "Retrying every failure",
 "wrong": r"""for (let i = 0; i < 3; i++) {
  const res = await fetch(url, { method: "POST", body });
  if (res.ok) return res;
}""",
 "right": r"""const res = await fetch(url, { method: "POST", body,
  headers: { "Idempotency-Key": key } });
if (res.status === 429 || res.status >= 500) {
  await sleep(backoffWithJitter(attempt));
  // retry only because the operation is idempotent, and only up to a cap
}""",
 "why": """A retry on a non-idempotent POST creates a second order, and a retry with no backoff multiplies load exactly when the system is failing. Retry only what can safely be retried, with a key that makes it idempotent, and back off with jitter."""},
 {"title": "Putting business logic in mapping templates",
 "wrong": r"""# 200 response template that decides the customer's tier and the discount
# #set($tier = $input.path('$.spend') > 5000 ? "gold" : "silver")
# {"tier": "$tier", "discount": "$input.path('$.spend') > 5000 ? 15 : 5"}""",
 "right": r"""# the edge validates the shape and passes the request through
# {"sku": "$input.path('$.sku')", "qty": "$input.path('$.qty')"}
# the service decides tier and discount, in code with tests""",
 "why": """A mapping template is untestable code in a language nobody reviews, deployed to the component in front of every client. When it is wrong, it is wrong for everyone, and the failure looks like a 502. Keep the edge to validation and shaping; keep decisions in services."""},
 ],
 "interview": [
 {"q": "What belongs in an API gateway, and what should stay in the service?",
 "a": """The edge owns TLS, routing, authentication, quota and rate limiting, request validation, caching for genuinely public responses, and access logs and traces. The service owns authorisation on a specific resource, business rules, data access and anything that changes often. The dividing line is blast radius: a rule at the edge applies to every route and cannot be tested in isolation, so only rules that are the same for everyone belong there."""},
 {"q": "Explain API keys versus JWT versus a custom authorizer, and when you would use each.",
 "a": """An API key identifies a client for quota and usage attribution, and is not a secret. A JWT authorizer verifies a signed token from an identity provider, checks audience and expiry, and is the default for user authentication. A custom authorizer runs your code when neither fits: a legacy session cookie, a partner HMAC signature, a database lookup. All three can coexist: a key for quota, a JWT for the user, and a custom authorizer for a partner with its own scheme."""},
 {"q": "How do throttling and quotas differ, and what does the client see at the limit?",
 "a": """Throttling is a per-second rate and burst, enforced continuously; quotas are a longer-period allowance, per day or month. Both return 429, and a good implementation includes Retry-After so the client can back off correctly. The design details that matter are the burst size, which decides how much of a spike is absorbed, and the account-level limit, which stops one misbehaving route consuming everything."""},
 {"q": "Design the edge for an API where one request can take 40 seconds.",
 "a": """Do not try to raise the timeout: the REST integration timeout is 29 seconds and fixed. Change the contract to asynchronous: return 202 with a job id, do the work in a queue or a state machine, and expose a status endpoint the client polls. Make submission idempotent with a client-generated key so a retry returns the same job. That pattern also survives a client that closes the tab, which a synchronous 40-second request does not."""},
 {"q": "How would you prevent a retry storm from taking down the platform?",
 "a": """Limit at the edge with a rate and burst per client, so retries meet a 429 rather than consuming backend capacity. Give each workload reserved concurrency so one product cannot consume another's. Require idempotency keys on writes so retries are safe, and make clients back off with jitter and respect Retry-After. Then alarm on throttles and on request rate versus successful throughput, because that divergence is the storm's signature."""},
 {"q": "A gateway cache is serving one user's data to another. How did that happen and how do you fix it?",
 "a": """The cache key did not include everything that varies. On API Gateway the default key is the path and query string, so a response that depends on the Authorization header or a tenant header is shared across callers. The fix is to stop caching user-specific routes, and for the routes that are genuinely public, add every varying input to the cache key and set a short TTL."""},
 {"q": "When would you choose an HTTP API over a REST API on AWS?",
 "a": """HTTP APIs when you need cheaper, lower-latency proxying to Lambda or an HTTP backend with JWT authorisation and throttling, and you do not need API keys, usage plans, request validation, caching or mapping templates. REST APIs when you need those features, or when you need a per-client quota as a business product. The price and latency difference is real, so the features are the only reason to pay for REST."""},
 {"q": "How do you version an API without breaking existing clients?",
 "a": """Version in the path (/v1) or the host (v1.api.example.com), and never change the meaning of an existing field. Additive changes go into the current version; anything that removes or reinterprets a field goes into a new one. Keep the old version running with a deprecation date and a usage metric per version, so you know who still calls it. Canary deployments on the stage let you shift traffic to the new version for a subset before committing."""},
 {"q": "What would you log at the edge, and what would you deliberately not log?",
 "a": """Log request id, route, method, status, latency, caller identity, integration latency and integration status, in a structured format, with a trace id that propagates to the backend. Do not log request bodies or Authorization headers by default: they contain personal data and tokens, and execution logs are expensive. Turn on body logging temporarily for a specific debugging window, with a known end time."""},
 {"q": "The gateway itself is a single point of failure. How do you design around that?",
 "a": """Run it in more than one availability zone (managed gateways do), keep a health check and a deployment rollback that does not depend on the gateway being healthy, and keep the configuration in version control so a bad change can be reverted in minutes. Practically, the bigger risk is configuration, not infrastructure: a stage variable or an authorizer change can break every route, so canary the deployment and keep the previous deployment ready to re-point."""},
 ],
 "practice": [
 {"task": "Put an HTTP API in front of two Lambda functions with a JWT authorizer, one public route and one protected route, and prove the protected route rejects a token with the wrong audience.",
 "good": """A 401 with the right reason for a bad token, a 200 for a good one, and the claims visible in the backend's logs. You can explain why the audience check matters, which is that a valid token from another app is not a valid token for yours."""},
 {"task": "Add a usage plan with a rate, a burst and a monthly quota to a partner key, then write a client that hits the limit and handles the 429 correctly.",
 "good": """A load test that shows the 429s at the expected rate, a client that backs off and succeeds after the window, and the Throttle metric in CloudWatch matching the test. You can state the burst size you chose and why."""},
 {"task": "Take a slow endpoint and move it to an asynchronous contract: 202 with a job id, idempotent submission, a status endpoint and a poll loop.",
 "good": """Two identical POSTs returning the same job id, a status endpoint that reports running then done, and no 504s in the gateway logs. You can also explain what happens if the client gives up and comes back an hour later."""},
 ],
 "next": [
 ["Amazon API Gateway developer guide", "https://docs.aws.amazon.com/apigateway/latest/developerguide/welcome.html"],
 ["Choosing between REST APIs and HTTP APIs", "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html"],
 ["Throttling and quotas for REST APIs", "https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-request-throttling.html"],
 ["Working with REST API caching", "https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-caching.html"],
 ["Azure API Management policies reference", "https://learn.microsoft.com/en-us/azure/api-management/api-management-policies"],
 ["Google Cloud API Gateway overview", "https://cloud.google.com/api-gateway/docs/overview"],
 ],
}


# EXTRA-BLOCK: page-owned extras, read by scripts/build_pages.py
VIDEOS = {
 "What a gateway is for, and what it is not": {
  "id": "6ULyxuHKxg8",
  "title": "What is API Gateway?",
  "channel": "ByteByteGo",
  "length": "3:26",
  "views": "489K",
  "why": "Three and a half minutes of animation that make the boundary clear: the gateway does routing, auth and limits, and the services do the work. The best explanation of why it is not a place for business logic."
 },
 "Routes, methods and integrations": {
  "id": "uFsaiEhr1zs",
  "title": "AWS API Gateway to Lambda Tutorial in Python | Build a REST API",
  "channel": "Be A Better Dev",
  "length": "11:17",
  "views": "364K",
  "why": "Builds a REST API in front of a Lambda from an empty console, so you see the route, the integration and the permission that makes them work. The deployment at the end is the part tutorials usually skip."
 },
 "Auth at the edge: keys, JWT and Lambda authorizers": {
  "id": "al5I9v5Y-kA",
  "title": "Secure your API Gateway with Lambda Authorizer | Step by Step AWS Tutorial",
  "channel": "Be A Better Dev",
  "length": "24:32",
  "views": "182K",
  "why": "Twenty-four minutes that implement a Lambda authorizer properly, including the policy document and the caching, which is where most attempts go wrong. Long, and it is the only one that covers the whole flow."
 },
 "Throttling, quotas and usage plans": {
  "id": "sCXejDwPGY4",
  "title": "How To Add Throttling to API Gateway HTTP API - Step By Step Tutorial",
  "channel": "Be A Better Dev",
  "length": "9:17",
  "views": "20K",
  "why": "Nine minutes adding throttling to an HTTP API and then proving it with load, which is the difference between understanding the setting and knowing what a client sees."
 },
 "Request and response transformation": {
  "id": "e1x8j8BUEHs",
  "title": "How to validate the request ? AWS API Gateway",
  "channel": "AWS Tutorials",
  "length": "12:32",
  "views": "1.9K",
  "why": "The clearest walkthrough of request validation against a model at the edge, with the error a client gets when it fails. Short and specific, which is what this topic needs."
 },
 "Caching at the gateway": {
  "id": "3I6XVfTsO4o",
  "title": "How To Enable API Gateway Caching In AWS (3 Min) | Rest API Cache With TTL",
  "channel": "Gokce DB",
  "length": "3:03",
  "views": "4.1K",
  "why": "Three minutes to enable the cache and see it working, from the console that owns the feature. Watch it, then read the cache-key section on this page, because the video does not warn you about the key."
 },
 "Timeouts, retries and the failure amplifier": {
  "id": "uC2IQwlMJQU",
  "title": "Handling lambda task timeout exception - Amazon API Gateway p37",
  "channel": "Srce Cde",
  "length": "7:48",
  "views": "6.6K",
  "why": "Explains the Lambda timeout interaction with API Gateway by reproducing the failure, not by describing it. The fix at the end is the asynchronous pattern this page recommends."
 },
 "Logs, metrics and tracing at the edge": {
  "id": "DsFivMoiwtQ",
  "title": "How to enable AWS CloudWatch Logs for APIs in API Gateway?",
  "channel": "Cloud Guru",
  "length": "8:53",
  "views": "1.3K",
  "why": "Eight minutes turning on CloudWatch logging for an API and reading the output, which is the practical half of edge observability. The log format examples are worth copying."
 }
}
COMPANY = [
 {
  "title": "A B2B SaaS partner API",
  "context": "A payroll SaaS exposes an API to 60 partner companies that push employee data and pull payslips. Partners range from a two-person integration to a bank that sends 40,000 requests an hour. The API is the product: partners pay for a tier, and the tier is a quota. Every partner has its own key, its own limit, and its own support channel.",
  "flow": [
   {
    "step": "Each partner gets a key bound to a usage plan whose rate, burst and monthly quota match what they pay for. The key attributes the traffic; a JWT identifies the operator inside the partner's system.",
    "code": "aws apigateway create-usage-plan --name partner-bank \\\n --throttle burstLimit=2000,rateLimit=800 \\\n --quota limit=20000000,period=MONTH --api-stages apiId=a1b2c3d4e5,stage=prod\naws apigateway create-api-key --name partner-acme-bank --enabled\naws apigateway create-usage-plan-key --usage-plan-id plan-bank --key-id key-acme --key-type API_KEY",
    "lang": "bash"
   },
   {
    "step": "Validate the payload against a published schema at the edge, so a partner's malformed batch fails with a 400 that names the field instead of a 500 from the service.",
    "code": "aws apigateway create-model --rest-api-id a1b2c3d4e5 --name EmployeeBatch \\\n --content-type application/json --schema file://employee-batch.schema.json\naws apigateway update-method --rest-api-id a1b2c3d4e5 --resource-id emp01 --http-method POST \\\n --patch-operations op=replace,path=/requestValidatorId,value=validator789",
    "lang": "bash"
   },
   {
    "step": "Long imports become asynchronous: the partner gets a 202 and a job id, and polls a status route. Nothing that takes minutes runs inside a 29-second integration.",
    "code": "POST /v1/imports          -> 202 {\"job_id\":\"imp_9f2c\",\"status\":\"accepted\"}\nGET  /v1/imports/imp_9f2c  -> 200 {\"status\":\"processing\",\"rows_done\":12000,\"rows_total\":40000}\nGET  /v1/imports/imp_9f2c  -> 200 {\"status\":\"done\",\"errors\":[]}",
    "lang": "bash"
   },
   {
    "step": "Every partner gets a per-key metric, so support can answer why it is slow for us with the partner's own throttle count rather than with a shared average.",
    "code": "aws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name Throttle \\\n --dimensions Name=ApiName,Value=partner-api Name=ApiKeyId,Value=key-acme \\\n --start-time 2026-12-28T00:00:00Z --end-time 2026-12-28T06:00:00Z --period 300 --statistics Sum",
    "lang": "bash"
   },
   {
    "step": "Version in the path and keep the old version alive with a usage metric, so deprecation is a conversation with data rather than a surprise.",
    "code": "aws apigateway get-stages --rest-api-id a1b2c3d4e5 --query 'item[].{stage:stageName,deployed:createdDate}'\naws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name Count \\\n --dimensions Name=ApiName,Value=partner-api --start-time 2026-12-01T00:00:00Z \\\n --end-time 2026-12-28T00:00:00Z --period 86400 --statistics Sum",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "The bank's nightly batch fails with 429s from 02:00 to 02:20 and the partner escalates.",
    "why": "The usage plan's rate was set for average traffic, not for the nightly burst of 40,000 rows in one minute, and the burst limit was lower than the batch's concurrency.",
    "fix": "A rate and burst sized from the partner's actual batch shape, plus an asynchronous import contract so the batch is 200 requests with job ids rather than 40,000 synchronous calls. The quota stays as the commercial limit; the throttle becomes a capacity decision."
   },
   {
    "what": "A partner's malformed record creates a half-imported batch and a support ticket that takes three days to resolve.",
    "why": "The edge validated the envelope but not the row, and the service accepted partial batches. There was no way to tell which row failed and no idempotency, so re-sending duplicated the good rows.",
    "fix": "Row-level validation in the service with a per-row result, a job id that makes a resend idempotent, and an error report the partner can download and fix. The edge keeps the cheap schema check so an empty or huge payload never reaches the service."
   },
   {
    "what": "One partner's integration loop calls a status endpoint every second and the account-level throttle starts affecting everyone.",
    "why": "There was no per-key limit on the status route, and the partner's poller had no backoff. The account-level throttle is shared, so one client's polling consumed the capacity of all 60.",
    "fix": "A usage plan on every key with a per-route limit, a 429 with Retry-After that the integration guide documents, and a recommended polling interval of five seconds with exponential backoff on errors."
   }
  ],
  "question": "A partner says the API is slow, and your metrics say the p99 is fine. What do you show them, and what do you change so the next support ticket is answered in one query?"
 },
 {
  "title": "A quick-commerce app's mobile backend",
  "context": "A ten-minute grocery delivery app with 600,000 installs, a mobile client that cannot be force-updated, and a backend of four services. Peak is 8pm to 10pm, when order rate is six times the daily average. The mobile app retries aggressively and is two versions behind on a third of devices.",
  "flow": [
   {
    "step": "One HTTP API in front of everything, with a JWT authorizer so a token is verified once at the edge and the services never parse it again.",
    "code": "aws apigatewayv2 create-authorizer --api-id m0b1i2l3e --name cognito --authorizer-type JWT \\\n --identity-source '$request.header.Authorization' \\\n --jwt-configuration Issuer=\"https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_abc123\",Audience=\"mobile-client\\\"",
    "lang": "bash"
   },
   {
    "step": "Routes are grouped so a failing service can be throttled without taking the catalogue down with it.",
    "code": "aws apigatewayv2 create-route --api-id m0b1i2l3e --route-key \"GET /catalog/{id}\" --target integrations/cat\naws apigatewayv2 create-route --api-id m0b1i2l3e --route-key \"POST /orders\" --target integrations/ord\naws apigatewayv2 create-route --api-id m0b1i2l3e --route-key \"GET /orders/{id}\" --target integrations/ord",
    "lang": "bash"
   },
   {
    "step": "Throttle per client key rather than globally, so one retrying device cannot consume the 8pm peak, and return 429 with Retry-After that the app already handles.",
    "code": "aws apigateway update-stage --rest-api-id m0b1i2l3e --stage-name prod \\\n --patch-operations op=replace,path=/*/*/throttling/rateLimit,value=800 \\\n op=replace,path=/*/*/throttling/burstLimit,value=1600",
    "lang": "bash"
   },
   {
    "step": "Cache the catalogue responses that are identical for everyone, and never cache anything keyed to a user.",
    "code": "aws apigateway update-stage --rest-api-id m0b1i2l3e --stage-name prod \\\n --patch-operations op=replace,path=/*/GET/catalog/*/caching/enabled,value=true \\\n op=replace,path=/*/GET/catalog/*/caching/ttlInSeconds,value=60",
    "lang": "bash"
   },
   {
    "step": "Keep the old API version alive for the devices that cannot update, and measure who is still on it before switching it off.",
    "code": "aws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name Count \\\n --dimensions Name=ApiName,Value=mobile-api --start-time 2026-12-01T00:00:00Z \\\n --end-time 2026-12-28T00:00:00Z --period 86400 --statistics Sum\n# and a header the client sends, so the version is visible in the access log",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "At 8:05pm the app shows a generic error for every order, and the order service is healthy.",
    "why": "The Lambda behind the order route hit its concurrency limit, returned 429, and the app's retry loop fired three times immediately. The retries consumed the remaining concurrency, so even requests that would have succeeded got a 429.",
    "fix": "A rate limit at the edge per client, a retry policy in the app with exponential backoff and jitter, and reserved concurrency on the order function so it cannot be starved by its own retries. The p99 recovers because the system sheds load instead of amplifying it."
   },
   {
    "what": "The catalogue page shows the wrong city's stock for ten minutes after a user changes location.",
    "why": "The catalogue route was cached with a key of path and query string only, and the city came from a header the app sends. Two cities shared one cached response.",
    "fix": "The city moved into the query string, where it is part of the default cache key, and the TTL dropped to 60 seconds. The general rule went into the review checklist: if a header changes the body, it must be in the key or the route must not be cached."
   },
   {
    "what": "A deploy at 7:55pm returns 502 for four minutes and the whole app is down, including the pages that had nothing to do with the change.",
    "why": "The deployment replaced the stage, and a mapping template referenced a stage variable that had been renamed. Every route failed, not just the changed one.",
    "fix": "Canary deployments on the stage so ten percent of traffic sees the change first, and a smoke test against three representative routes before the shift completes. The stage variable is now defined in the same infrastructure file as the template that uses it."
   }
  ],
  "question": "A third of your installs are two versions behind and cannot be updated. What does that force on your API contract, and what do you do about the routes you cannot change?"
 }
]
PROJECTS = [
 {
  "title": "A gateway in front of two services with real auth and quota",
  "brief": "Put an HTTP API in front of two Lambda functions: one public catalogue route and one protected orders route. Add a JWT authorizer, a usage plan per key, and a 429 path a client handles correctly. Then try to break it.",
  "time": "A weekend",
  "stack": "Amazon API Gateway (HTTP API), two Lambda functions, Cognito or any OIDC issuer, a small load test",
  "steps": [
   {
    "text": "Create the API, the functions and the routes, then prove the protected route rejects a request with no token.",
    "code": "aws apigatewayv2 create-api --name shop-api --protocol-type HTTP\naws apigatewayv2 create-integration --api-id $API --integration-type AWS_PROXY \\\n --integration-uri arn:aws:lambda:ap-south-1:111122223333:function:catalog --payload-format-version 2.0\naws apigatewayv2 create-route --api-id $API --route-key \"GET /catalog\" --target integrations/$CAT\naws apigatewayv2 create-route --api-id $API --route-key \"GET /orders\" --target integrations/$ORD \\\n --authorization-type JWT --authorizer-id $AUTH\ncurl -s -o /dev/null -w \"%{http_code}\\n\" https://$API.execute-api.ap-south-1.amazonaws.com/orders   # 401",
    "lang": "bash"
   },
   {
    "text": "Add the usage plan and key, and write the client that respects 429 with Retry-After.",
    "code": "aws apigateway create-usage-plan --name demo --throttle burstLimit=20,rateLimit=10 \\\n --quota limit=10000,period=MONTH --api-stages apiId=$REST,stage=prod\n# client: on 429, wait max(Retry-After, backoff with jitter), then retry once",
    "lang": "bash"
   },
   {
    "text": "Load test until you see the limit, and check the metric agrees with what the client saw.",
    "code": "hey -n 500 -c 20 -H \"x-api-key: $KEY\" https://$REST.execute-api.ap-south-1.amazonaws.com/prod/catalog\naws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name Throttle \\\n --dimensions Name=ApiName,Value=shop-api --start-time $(date -u -d '10 min ago' +%Y-%m-%dT%H:%M:%SZ) \\\n --end-time $(date -u +%Y-%m-%dT%H:%M:%SZ) --period 60 --statistics Sum",
    "lang": "bash"
   },
   {
    "text": "Break it deliberately: a route with no authorizer, a cache without a key, a 30-second backend. Each one should fail in a way you can explain.",
    "code": "aws apigatewayv2 get-routes --api-id $API --query 'Items[?AuthorizationType==`NONE`].[RouteKey]' --output text\n# the list should be exactly your intended public routes",
    "lang": "bash"
   }
  ],
  "done": [
   "A protected route that returns 401 without a token and 200 with one, with the claims visible in the backend log",
   "A load test that produces 429s at the configured rate, and a client that recovers",
   "A written list of the public routes, matching the deployed configuration exactly"
  ],
  "learn": "What the edge actually enforces, and where a client's behaviour decides whether a limit is a graceful shed or an outage. You also learn that the deployed route list is the security boundary, not the design document."
 },
 {
  "title": "A gateway that degrades instead of failing",
  "brief": "Build an API where the backend is deliberately slow and flaky, then make the edge behave: timeouts, retries with jitter, a circuit breaker, and an asynchronous path for the slow operation. Measure the user-visible error rate before and after.",
  "time": "A weekend",
  "stack": "API Gateway, a Lambda that sleeps and fails on purpose, a DynamoDB table for job state, a load test",
  "steps": [
   {
    "text": "Reproduce the failure: a backend that takes 35 seconds and returns 504 while the work completes.",
    "code": "# the client sees 504 at 29s, the function keeps running to 35s and the result is discarded\naws apigateway get-integration --rest-api-id $REST --resource-id $RES --http-method POST \\\n --query 'timeoutInMillis'",
    "lang": "bash"
   },
   {
    "text": "Move the slow path behind a job: 202, a job id, and a status route that reads from DynamoDB.",
    "code": "aws dynamodb create-table --table-name jobs --billing-mode PAY_PER_REQUEST \\\n --attribute-definitions AttributeName=id,AttributeType=S --key-schema AttributeName=id,KeyType=HASH\n# POST /reports -> put_item(status=queued); SQS -> worker -> put_item(status=done)",
    "lang": "bash"
   },
   {
    "text": "Add the edge limits that stop a retry storm: rate, burst, and a usage plan per client.",
    "code": "aws apigateway update-stage --rest-api-id $REST --stage-name prod \\\n --patch-operations op=replace,path=/*/*/throttling/rateLimit,value=200 \\\n op=replace,path=/*/*/throttling/burstLimit,value=400",
    "lang": "bash"
   },
   {
    "text": "Measure the difference with the same load profile, and keep the before/after numbers.",
    "code": "hey -n 1000 -c 50 -m POST -H \"Idempotency-Key: $RANDOM\" https://$REST.execute-api.ap-south-1.amazonaws.com/prod/reports\n# before: 38 percent 5xx, p99 29s (the timeout)\n# after:  0.2 percent 5xx, p99 210ms, work completed in the background",
    "lang": "bash"
   }
  ],
  "done": [
   "No 504s under a load that previously produced them, with the work still completing",
   "A status endpoint that answers after the client has given up and come back",
   "Before and after numbers for error rate, p99 and completed jobs"
  ],
  "learn": "That a timeout is a contract you design rather than a limit you hit, and that the cheapest reliability win is moving slow work out of the request path. You also learn what an idempotency key buys you."
 },
 {
  "title": "A versioned API with a canary and a tested rollback",
  "brief": "Ship v2 of an API next to v1, send ten percent of traffic to v2 with a canary deployment, watch the error rate, then roll back on purpose and prove the rollback works in under two minutes.",
  "time": "An afternoon",
  "stack": "API Gateway REST API, two stages or a canary deployment, CloudWatch metrics per stage, a load test",
  "steps": [
   {
    "text": "Create v2 as a separate route set with its own integration, and keep v1 untouched.",
    "code": "aws apigateway create-resource --rest-api-id $REST --parent-id $ROOT --path-part v2\naws apigateway put-method --rest-api-id $REST --resource-id $V2 --http-method GET --authorization-type JWT\naws apigateway put-integration --rest-api-id $REST --resource-id $V2 --http-method GET \\\n --type AWS_PROXY --integration-http-method POST \\\n --uri arn:aws:apigateway:ap-south-1:lambda:path/2015-03-31/functions/arn:aws:lambda:ap-south-1:111122223333:function:orders-v2/invocations",
    "lang": "bash"
   },
   {
    "text": "Deploy with a canary at ten percent and watch the error rate on the canary, not on the stage average.",
    "code": "aws apigateway create-deployment --rest-api-id $REST --stage-name prod \\\n --canary-settings percentTraffic=10,useStageCache=false\naws cloudwatch get-metric-statistics --namespace AWS/ApiGateway --metric-name 5XXError \\\n --dimensions Name=ApiName,Value=orders-rest Name=Stage,Value=prod \\\n --start-time $(date -u -d '15 min ago' +%Y-%m-%dT%H:%M:%SZ) --end-time $(date -u +%Y-%m-%dT%H:%M:%SZ) \\\n --period 60 --statistics Sum",
    "lang": "bash"
   },
   {
    "text": "Promote to a hundred percent, then rehearse the rollback: set the canary to zero and confirm v1 serves everything.",
    "code": "aws apigateway update-stage --rest-api-id $REST --stage-name prod \\\n --patch-operations op=replace,path=/canarySettings/percentTraffic,value=100\n# rollback\naws apigateway update-stage --rest-api-id $REST --stage-name prod \\\n --patch-operations op=replace,path=/canarySettings/percentTraffic,value=0",
    "lang": "bash"
   },
   {
    "text": "Measure the rollback time and write it in the runbook, because a rollback nobody timed is a rollback nobody trusts.",
    "code": "time (aws apigateway update-stage --rest-api-id $REST --stage-name prod \\\n --patch-operations op=replace,path=/canarySettings/percentTraffic,value=0)\n# real 0m1.9s   plus the client's next request: under 30 seconds end to end",
    "lang": "bash"
   }
  ],
  "done": [
   "v1 and v2 both live, with v2 reachable on its own path and a canary controlling the split",
   "A rollback measured in seconds, with the runbook line that says so",
   "A usage metric per version, so deprecating v1 is a data decision"
  ],
  "learn": "How a canary works on a gateway and why the rollback is the feature, not the deployment. You also learn that versioning is an operational decision about traffic, not a naming convention."
 }
]
INTERVIEW_KINDS = [
 "fundamentals",
 "practical",
 "fundamentals",
 "practical",
 "practical",
 "debugging",
 "debugging",
 "practical",
 "system design",
 "system design"
]
DIAGRAMS = {
 "concept": {
  "Throttling, quotas and usage plans": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Client\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Client</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">sends requests, retries on failure</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a retry with no backoff turns a throttle</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">into an outage</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">API key or JWT</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">identifies the caller for quota and auth</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a key in a mobile binary identifies the app,</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">not the user</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Throttle: rate and burst</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">per second, per key and per stage</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a burst smaller than the client's</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">concurrency produces 429s at normal load</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Quota: per day or month</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">the commercial allowance behind the plan</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a quota without an alarm is discovered by</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">the customer, not by you</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Backend</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">serves what got through</text></svg>",
   "caption": "Where a request is limited, and the four places a limit turns into a user-visible error.",
   "steps": [
    {
     "box": "Client",
     "does": "sends requests and decides what to do when it gets a 429",
     "sends": "requests, and retries when it fails",
     "breaks": "the client's retry policy is part of the rate limiting design: immediate retries multiply load at the exact moment the system is saturated"
    },
    {
     "box": "Key or token",
     "does": "identifies the caller so limits can be per client rather than global",
     "sends": "a key id or verified claims",
     "breaks": "an API key extracted from an app binary lets anyone consume that client's quota, and a global limit lets one client starve the rest"
    },
    {
     "box": "Throttle",
     "does": "enforces a steady rate and a burst allowance per second",
     "sends": "a 429 with Retry-After once the limit is crossed",
     "breaks": "a burst below the client's connection count produces 429s under perfectly normal load, which looks like an outage and is a configuration"
    },
    {
     "box": "Quota",
     "does": "enforces the longer-period allowance the customer paid for",
     "sends": "a hard stop until the period resets",
     "breaks": "a quota is a business rule: without an alarm at 80 percent, the first person to notice is the customer whose integration stopped"
    },
    {
     "box": "Backend",
     "does": "does the work for everything that got through",
     "sends": "the actual response",
     "breaks": "the edge limits only edge traffic: a cron job, another service or a direct invocation bypasses it entirely, so the backend needs its own limit"
    }
   ]
  }
 },
 "company": {
  "A B2B SaaS partner API": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"60 partner systems\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">60 partner systems</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">one key each, wildly different volumes</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the bank's nightly batch is 40,000 calls in</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">one minute</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Usage plan per key</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">rate, burst and monthly quota per tier</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a plan sized on average traffic throttles</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">the batch it was sold for</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Validation and auth</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">schema check at the edge, JWT for the operator</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: an envelope that validates while the rows</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">inside are malformed</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Async import</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">202 and a job id, work continues behind the edge</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a resend without idempotency duplicates the</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">rows already imported</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Per-key metrics</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">throttle, latency and errors attributed to one</text><text x=\"16\" y=\"443\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">partner</text></svg>",
   "caption": "A partner API as a product: quota as a tier, validation at the edge, and work that outlives the request.",
   "steps": [
    {
     "box": "Partner systems",
     "does": "call the API on their own schedules, from cron jobs to real-time integrations",
     "sends": "requests with a key and an operator token",
     "breaks": "one partner's batch is not shaped like another's: a limit that fits an interactive integration throttles a nightly import"
    },
    {
     "box": "Usage plan",
     "does": "binds a key to a rate, a burst and a period quota",
     "sends": "a 429 with Retry-After, or a hard quota stop",
     "breaks": "the quota is the commercial contract and the throttle is a capacity decision; conflating them means the bank pays for capacity it cannot use"
    },
    {
     "box": "Validation and auth",
     "does": "rejects malformed and unauthenticated requests before the backend runs",
     "sends": "a 400 naming the field, or a 401",
     "breaks": "validating the envelope only is the trap: the request is well-formed and the data inside is not"
    },
    {
     "box": "Async import",
     "does": "accepts the work, returns a job id, and reports progress",
     "sends": "202, then a status document",
     "breaks": "without an idempotency key on the submit, the partner's retry creates a second import of the same file"
    },
    {
     "box": "Per-key metrics",
     "does": "attribute every error and throttle to one partner",
     "sends": "numbers support can quote",
     "breaks": "an aggregate dashboard cannot answer the only question support has, which is whether the problem is that partner's traffic"
    }
   ]
  }
 }
}

# the three standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "WAF and DDoS protection",
  "body": "The gateway is the first thing on the internet, so it is also the first thing attacked, and the two defences in front of it do different jobs. A WAF inspects requests and blocks the ones that match a rule: managed groups for the common injection and bot signatures, a rate-based rule for one IP sending too many requests, IP reputation lists, and a geo rule when a market is genuinely not served. The DDoS service absorbs volume attacks at the network layer without configuration, and the paid tier adds layer-seven protection, a response team and cost protection for the scaling a flood causes. Three operational rules. Start every new rule in count mode and read the sampled requests, because a strict rule on day one blocks a customer's integration and the ticket arrives before the metric does. Put the WAF on the stage or the distribution, not on each backend, so one place owns the policy. And keep the logs, because a blocked request that nobody can inspect is indistinguishable from a bug.",
  "code": r'''# a rate-based rule plus the managed groups, attached at the edge
from aws_cdk import Stack, aws_wafv2 as waf, aws_apigateway as apigw

class Edge(Stack):
    def __init__(self, scope, id):
        super().__init__(scope, id)

        acl = waf.CfnWebACL(self, "Acl",
            default_action=waf.CfnWebACL.DefaultActionProperty(allow={}),
            scope="REGIONAL",
            visibility_config=waf.CfnWebACL.VisibilityConfigProperty(
                cloud_watch_metrics_enabled=True, metric_name="api-acl", sampled_requests_enabled=True),
            rules=[
                # count mode first: watch it for a week before you block on it
                waf.CfnWebACL.RuleProperty(
                    name="per-ip-rate", priority=1,
                    action=waf.CfnWebACL.RuleActionProperty(count={}),
                    statement=waf.CfnWebACL.StatementProperty(
                        rate_based_statement=waf.CfnWebACL.RateBasedStatementProperty(
                            limit=2000, aggregate_key_type="IP")),
                    visibility_config=waf.CfnWebACL.VisibilityConfigProperty(
                        cloud_watch_metrics_enabled=True, metric_name="rate", sampled_requests_enabled=True)),
            ])

        stage = apigw.CfnStage(self, "Stage", rest_api_id="abc123", stage_name="prod",
                               web_acl_arn=acl.attr_arn)      # the stage owns the policy''',
  "lang": "python"},
 {"name": "Private endpoints and VPC link",
  "body": "A public API endpoint is reachable by anyone who learns the URL, which is wrong for an internal service even when it has auth. The private form of the endpoint is only resolvable and reachable inside your VPC, through an interface endpoint, and the resource policy decides which VPCs and which source addresses may call it. That is the correct shape for service-to-service traffic that should never traverse the internet, and it removes the whole class of problems that come from a WAF rule being the only thing between an attacker and an internal API. The other direction is the gateway reaching a backend that is itself private: a load balancer in a private subnet is not addressable from the internet, so the integration goes through a VPC link, which is a managed set of network interfaces in your subnets that the gateway connects through. Two details decide whether it works. Security groups on the link have to allow the gateway, and DNS resolution inside the VPC has to point at the private endpoint, which is a private hosted zone entry rather than a public record.",
  "code": r'''# private REST API plus a VPC link to a private network load balancer
from aws_cdk import Stack, aws_ec2 as ec2, aws_apigateway as apigw, aws_elasticloadbalancingv2 as elbv2

class InternalApi(Stack):
    def __init__(self, scope, id, vpc):
        super().__init__(scope, id)
        vpc = ec2.Vpc.from_lookup(self, "Vpc", vpc_id=vpc)

        api = apigw.RestApi(self, "Internal",
            endpoint_configuration=apigw.EndpointConfiguration(
                types=[apigw.EndpointType.PRIVATE]),     # no public DNS, no internet route
            policy=apigw.PolicyDocument(statements=[
                apigw.IamPolicyStatement(
                    effect=apigw.Effect.ALLOW, actions=[apigw.AwsIntegration.SERVICE],
                    principals=[apigw.AccountPrincipal("111122223333")])]))

        link = apigw.VpcLink(self, "Link", targets=[nlb])   # NLB lives in private subnets
        api.root.add_resource("orders").add_method("GET",
            apigw.Integration(type=apigw.IntegrationType.HTTP_PROXY,
                              integration_http_method="GET",
                              options=apigw.IntegrationOptions(
                                  connection_type=apigw.ConnectionType.VPC_LINK,
                                  vpc_link=link)))''',
  "lang": "python"},
 {"name": "Gateway vs mesh vs ingress",
  "body": "Three products sit in the same part of the diagram and do different jobs, which is why teams end up with all three and a request that passes four retry policies. An ingress controller is the door into a Kubernetes cluster: it terminates TLS, routes by host and path to a service, and does nothing for traffic between services. A service mesh is for that internal traffic: sidecars or a per-node proxy give mutual TLS, retries, timeouts, traffic splitting and per-route metrics between services, without changing application code. An API gateway is the managed edge for external consumers: API keys, usage plans, quotas, request validation, transformation, and a contract that outlives any one cluster. The overlaps are real, and the way to choose is to name what each layer is responsible for and give each responsibility to exactly one. Authentication at the edge, retries in one place, traffic splitting in the mesh or the deployment tool. Two layers of retry multiply, two layers of timeout disagree, and two places that terminate TLS is a debugging session about which certificate a client actually saw.",
  "code": r'''# one responsibility per layer, written down where the config lives
# edge gateway: identity, quota, and the public contract
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-edge
spec:
  hostnames: ["api.example.com"]
  rules:
    - matches: [{ path: { type: PathPrefix, value: /v1/orders } }]
      timeouts: { request: 10s }            # the only retry and timeout decision at this layer
      backendRefs: [{ name: orders, port: 80 }]
---
# ingress: TLS termination and a route into the cluster, no policy of its own
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders
  annotations: { nginx.ingress.kubernetes.io/ssl-redirect: "true" }
spec:
  tls: [{ hosts: ["api.example.com"], secretName: api-tls }]
  rules:
    - host: api.example.com
      http:
        paths:
          - path: /v1/orders
            pathType: Prefix
            backend: { service: { name: orders, port: { number: 80 } } }
# mesh: east-west only, mTLS between services, retries here and nowhere else''',
  "lang": "yaml"},
]
