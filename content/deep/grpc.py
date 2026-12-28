from diagrams import chain, steps

PAGE = {
  'title': 'gRPC',
  'standfirst': 'gRPC is a typed RPC framework over HTTP/2: you write a .proto contract, generate client and server code, and get streaming, deadlines, and structured errors for free. Learn what the contract promises, how the wire works, and where a rolling deploy or a flaky network breaks it.',
  'what': {
    'plain': 'gRPC is a remote procedure call framework. You describe services and messages in Protocol Buffers, a schema language with field numbers, and a code generator produces strongly typed client and server stubs in the languages you use. Calls travel over HTTP/2 with a compact binary encoding, so a request that would be a JSON document becomes a few framed bytes. The framework carries deadlines, cancellation, metadata, streaming, and a fixed set of status codes, which means the plumbing that every hand-rolled HTTP client reinvents is part of the protocol. Inside one company, that combination is hard to beat for service-to-service calls: the contract is checked at compile time, the payload is small, and a deadline propagates through the call chain instead of being forgotten.',
    'picture': 'An order service calls a pricing service to price a cart. The call is PricingService/Quote with a QuoteRequest message, a 300 millisecond deadline, and a trace id in the metadata. The pricing service receives the deadline as context, so it stops working when the caller has already given up. If a discount service it depends on is slow, the whole chain unwinds at the same instant, and the order service gets DEADLINE_EXCEEDED rather than waiting forever. A streaming variant pushes price updates as the cart changes, using the same contract.',
    'aside': 'A deadline is the most valuable thing gRPC gives you, and the easiest to skip. Set one on every call, and propagate it.',
  },
  'why': {
    'problem': 'Service-to-service calls over ad-hoc HTTP and JSON drift. One service sends a string where another expects a number, a field is renamed and nothing fails until production, and each team invents its own error shape, retry policy, and timeout. Payloads are large because JSON repeats field names on every message. Deadlines are missing, so a slow dependency holds threads and cascades into an outage. And when a call needs to push a stream of events, teams bolt on websockets or polling.',
    'before': 'Before gRPC, teams used SOAP with WSDL, Thrift, or plain REST with a shared client library. Thrift solved code generation but had a smaller ecosystem and its own transport choices; REST was simple but untyped at the boundary. gRPC came out of Google in 2015 with HTTP/2 as the transport, protobuf as the schema, and a standard set of status codes and deadlines. It is now the default in Kubernetes-era service meshes and the wire format behind many internal APIs, while browsers still mostly speak REST or GraphQL because gRPC needs HTTP/2 framing that browser APIs do not expose.',
    'aside': 'gRPC is not automatically faster because it is binary. It is faster when payload size and call count are your problem.',
  },
  'concepts': [
    {
      'name': 'Protocol Buffers as the contract',
      'body': r"""A .proto file declares messages with numbered fields and services with methods. The numbers, not the names, are the wire format: each field is encoded with its number and type, so a renamed field is a compatible change and a renumbered field is a corruption. Types are explicit and limited: int32, int64, uint32, bool, string, bytes, enums, repeated fields, maps, and nested messages. Optionality matters: proto3 fields have defaults, so an absent int32 reads as zero and you cannot distinguish "not set" from "set to zero" unless you use optional or a wrapper message. That distinction decides whether a partial update overwrites a field. Generate code into your build, keep the .proto files in a shared repository with a version, and treat any published message as a public contract. A proto file that lives only inside one service is not a contract; it is a private struct that will leak the moment another team needs the same data.""",
      'code': r"""syntax = "proto3";
package pricing.v1;

message QuoteRequest {
  string cart_id = 1;
  repeated Line lines = 2;
  string currency = 3;
  optional string promo_code = 4;   // absent means "not supplied"
}

message Quote { int64 total_cents = 1; string currency = 2; }

service PricingService {
  rpc Quote(QuoteRequest) returns (Quote);
  rpc StreamPrices(QuoteRequest) returns (stream Quote);
}""",
      'lang': 'text',
    },
    {
      'name': 'HTTP/2 framing and why it is fast',
      'body': r"""gRPC runs on HTTP/2, which gives it three things HTTP/1.1 cannot. First, multiplexing: many concurrent calls share one TCP connection, so a service with a hundred in-flight requests does not need a hundred connections or suffer head-of-line blocking at the connection level. Second, header compression (HPACK): repeated metadata such as content-type and trace ids cost almost nothing after the first request. Third, binary framing with flow control: the body is a sequence of length-prefixed messages, which is what makes streaming natural. Each call is an HTTP/2 stream with a POST, a content-type of application/grpc, and trailers that carry the final status. That last detail matters operationally: because the status arrives in trailers, a proxy that buffers or drops trailers breaks gRPC in ways that look like random timeouts. The speed comes from smaller payloads and fewer connections, not from a magic transport, and a small JSON response over a warm keep-alive connection is not meaningfully slower.""",
      'code': r"""POST /pricing.v1.PricingService/Quote HTTP/2
content-type: application/grpc
te: trailers
grpc-timeout: 300m
traceparent: 00-4bf92f-00f067aa0ba902b7-01

<5-byte prefix><protobuf QuoteRequest>

:status 200
grpc-status: 0
grpc-message: ""        # status travels in trailers, not the body""",
      'lang': 'http',
    },
    {
      'name': 'The four call types',
      'body': r"""gRPC defines four shapes, and choosing the wrong one is a design mistake you live with. Unary is one request and one response, the default and the right choice for most calls. Server streaming sends one request and many responses, which fits a large result set, a progress feed, or a subscription to changes. Client streaming sends many requests and one response, which fits uploads and batched aggregation. Bidirectional streaming sends both at once, which fits chat, collaborative editing, or a control channel where either side can speak. Streaming is not automatically better: a stream holds a connection, cannot be load balanced per message, and needs a resumption story when the connection drops mid-stream. If a client can poll a small endpoint cheaply, polling is often simpler to operate. When you do stream, define what the client should do on a broken stream, whether messages are at-least-once or exactly-once, and how a resumed stream avoids replaying everything from the beginning.""",
      'code': r"""rpc Unary(Req) returns (Res);                       // one in, one out
rpc ServerStream(Req) returns (stream Res);          // one in, many out
rpc ClientStream(stream Req) returns (Res);          // many in, one out
rpc Bidi(stream Req) returns (stream Res);           // many in, many out""",
      'lang': 'text',
    },
    {
      'name': 'Deadlines and cancellation',
      'body': r"""Every gRPC call should carry a deadline, expressed as a duration from now, sent as the grpc-timeout header. The server receives it as a context with an expiry, so a downstream call inherits the remaining budget instead of starting a fresh generous timeout. That propagation is the point: if the user gave up after 800 milliseconds, every hop should stop at 800 milliseconds, not at its own three-second default. When the deadline passes, the call fails with DEADLINE_EXCEEDED, and the server should notice the context is done and abandon the work rather than finishing it for nobody. Cancellation works the same way in the other direction: when the client cancels, the server context is cancelled, and long loops should check ctx.Done() or the language equivalent. Choose deadlines from the caller's budget, not from the server's comfort: a two-second deadline on a dependency that occasionally takes three seconds is a designed outage. Make the deadline configurable per call site and record it in traces so you can see which hop is consuming the budget.""",
      'code': r"""ctx, cancel := context.WithTimeout(context.Background(), 300*time.Millisecond)
defer cancel()

res, err := pricing.Quote(ctx, req)
if status.Code(err) == codes.DeadlineExceeded {
    // the caller's budget is gone; do not retry with a fresh deadline
}

// server side: stop when the client has gone
select {
case <-ctx.Done():
    return nil, status.Error(codes.Canceled, "client cancelled")
default:
}""",
      'lang': 'go',
    },
    {
      'name': 'Status codes and error details',
      'body': r"""gRPC has a fixed set of status codes, and using them consistently is most of the work. OK, INVALID_ARGUMENT for a malformed request, NOT_FOUND, ALREADY_EXISTS for a conflict, PERMISSION_DENIED and UNAUTHENTICATED as distinct cases, RESOURCE_EXHAUSTED for quota and rate limits, FAILED_PRECONDITION for a state that blocks the operation, ABORTED for a concurrency conflict the client should retry, UNAVAILABLE for a transient failure worth retrying, DEADLINE_EXCEEDED, and INTERNAL for a bug. The distinction between retryable and not is the one that matters: a client should retry UNAVAILABLE and ABORTED with backoff, and never retry INVALID_ARGUMENT. For detail, attach a google.rpc.Status with error details such as BadRequest field violations, RetryInfo with a delay, or ErrorInfo with a reason and metadata; the richer shape lets a client render a field error or honour a retry delay without parsing a string. Never return INTERNAL for a validation failure, and never return OK with an error buried in the response body.""",
      'code': r"""st, _ := status.New(codes.InvalidArgument, "invalid quote request").
  WithDetails(&errdetails.BadRequest{FieldViolations: []*errdetails.BadRequest_FieldViolation{
    {Field: "lines[0].quantity", Description: "must be at least 1"},
  }})
return nil, st.Err()

// retryable
codes.Unavailable, codes.Aborted, codes.ResourceExhausted -> retry with backoff
codes.InvalidArgument, codes.NotFound, codes.PermissionDenied -> do not retry""",
      'lang': 'go',
    },
    {
      'name': 'Schema evolution with field numbers',
      'body': r"""Protobuf compatibility is defined by field numbers and types, not names. You may add a field with a new number, rename a field, or remove a field as long as you reserve its number and name so nobody reuses them. You may not change a field's type in an incompatible way, reuse a number for a different meaning, or change a repeated field to a singular one. Old readers ignore unknown fields, which is what makes additive change safe: a new field is invisible to a client compiled against the old schema. The dangerous changes are semantic. Changing units from rupees to paise, flipping a boolean's meaning, or reusing a field number after deletion will corrupt data across versions, and no compiler will warn you. Keep a reserved block, add a comment with the meaning and unit next to each field, and run a breaking-change detector such as buf against the previous version in CI. For enums, keep the zero value as UNSPECIFIED and add new values at the end, because a client compiled against an older enum will read an unknown number as its default.""",
      'code': r"""message QuoteRequest {
  reserved 5, 6;                 // never reuse these numbers
  reserved "old_currency_code";  // nor this name
  string cart_id = 1;
  repeated Line lines = 2;
  string currency = 3;           // ISO 4217, e.g. "INR"
  int64 total_cents = 7;         // NEW: minor units, replaces total
}""",
      'lang': 'text',
    },
    {
      'name': 'Interceptors, metadata, and auth',
      'body': r"""Metadata is gRPC's header equivalent: a key-value map sent with a call, used for auth tokens, trace ids, tenant ids, and idempotency keys. Keys are lowercase ASCII, values are usually short strings, and binary values need the -bin suffix. Interceptors wrap calls on the client or the server, which is where cross-cutting behaviour belongs: attach a token, propagate a trace context, log latency, enforce a rate limit, or convert a panic into an INTERNAL status. Keep interceptors ordered deliberately, since auth must run before authorization and logging should see the final status. For authentication, send a bearer token in the authorization metadata over a TLS connection, validate it in a server interceptor, and put the resulting identity in the context so handlers can use it. Never trust a user id that arrives as a request field; it must come from the verified token. For service-to-service calls inside a cluster, mutual TLS with short-lived certificates is the common baseline, and the identity in the certificate replaces the shared secret.""",
      'code': r"""// client: attach the token and the deadline on every call
conn, _ := grpc.NewClient(addr,
    grpc.WithTransportCredentials(creds),
    grpc.WithUnaryInterceptor(authUnary(clientToken)),
)

// server: verify before the handler runs
func authUnary(next grpc.UnaryHandler) grpc.UnaryHandler {
    return func(ctx context.Context, req any) (any, error) {
        md, _ := metadata.FromIncomingContext(ctx)
        id, err := verify(md.Get("authorization"))
        if err != nil { return nil, status.Error(codes.Unauthenticated, "bad token") }
        return next(context.WithValue(ctx, userKey{}, id), req)
    }
}""",
      'lang': 'go',
    },
    {
      'name': 'Load balancing, retries, and the web',
      'body': r"""A gRPC client holds long-lived HTTP/2 connections, which breaks the assumption behind a plain L4 load balancer: one connection sticks to one backend, so a client with ten connections never spreads across fifty pods. The fix is client-side load balancing with a resolver that watches endpoints, or a proxy that understands HTTP/2 streams such as Envoy, or a service mesh that does it for you. Server-side retries need care: retry only idempotent calls, cap attempts, use a retry policy with backoff, and put an idempotency key in metadata for the writes that must be retried. In the browser, gRPC is not directly usable because browser APIs do not expose HTTP/2 trailers; gRPC-Web and Connect exist to bridge it, usually through a proxy that translates framing. For external clients, a JSON API with gRPC behind it is often the pragmatic split, and you keep the internal contract typed.""",
      'code': r"""serviceConfig := `{"loadBalancingConfig":[{"round_robin":{}}],
  "methodConfig":[{"name":[{"service":"pricing.v1.PricingService"}],
  "retryPolicy":{"maxAttempts":3,"initialBackoff":"0.1s","maxBackoff":"1s",
  "backoffMultiplier":2,"retryableStatusCodes":["UNAVAILABLE"]}}]}`

// browser -> grpc-web proxy -> gRPC service
// Connect or grpc-web over HTTP/1.1 or HTTP/2 with trailers emulated""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A slow dependency that took down four services',
      'problem': 'A discount service starts responding in nine seconds. The order service has no deadline, so its handlers pile up, then the gateway piles up, and checkout fails everywhere.',
      'steps': [
        {
          'text': 'Confirm the chain: no deadline on the order-to-discount call, and handler count rising while CPU stays flat.',
          'code': 'grpc-timeout: (absent)   |   in_flight_requests 40 -> 900 in 90s',
          'lang': 'text',
        },
        {
          'text': 'Set a deadline on every outbound call, derived from the inbound budget rather than a fixed three seconds.',
          'code': 'ctx, cancel := context.WithTimeout(ctx, remaining(ctx))',
          'lang': 'go',
        },
        {
          'text': 'Make the server abandon work when the context is done, so a dead call stops consuming a database connection.',
          'code': 'select { case <-ctx.Done(): return nil, status.Error(codes.Canceled, "cancelled") }',
          'lang': 'go',
        },
        {
          'text': 'Add a circuit breaker and a fallback price, and alert on DEADLINE_EXCEEDED rate per method rather than on total errors.',
          'code': 'discount_breaker.open() -> price without discount, logged',
          'lang': 'text',
        },
      ],
      'final': 'A slow dependency produces fast, typed failures instead of a queue of waiting handlers, and the checkout path degrades to a price without a discount instead of failing entirely.',
    },
    {
      'title': 'A field number reused after a deletion',
      'problem': 'A field is removed from a message, and six months later a new field reuses the same number with a different meaning. Old clients start reading a currency code as a customer id.',
      'steps': [
        {
          'text': 'Reproduce with an old generated client: it decodes the new field into the old slot without an error, because the wire format only sees a number and a type.',
          'code': 'field 4: string -> string   # no decode error, wrong meaning',
          'lang': 'text',
        },
        {
          'text': 'Reserve the deleted number and name so the compiler refuses a reuse.',
          'code': 'reserved 4; reserved "customer_ref";',
          'lang': 'text',
        },
        {
          'text': 'Add a buf breaking check against the previous tag in CI.',
          'code': 'buf breaking --against ".git#tag=v1.4.0"',
          'lang': 'bash',
        },
        {
          'text': 'Add a comment with unit and meaning next to every field, and review new fields for semantic change, which no tool catches.',
          'code': 'string currency = 3;   // ISO 4217, never a numeric code',
          'lang': 'text',
        },
      ],
      'final': 'The number cannot be reused, the check runs on every pull request, and the next engineer sees the unit written down instead of inferring it.',
    },
    {
      'title': 'A load balancer that pinned every client to one pod',
      'problem': 'Fifty pods, ten clients, and one pod takes ninety percent of the traffic while the rest idle. Scaling out changes nothing.',
      'steps': [
        {
          'text': 'Check connection counts per pod: each client holds one long-lived HTTP/2 connection, so a per-connection L4 balancer pins it.',
          'code': 'connections{pod="api-1"} 10   |   connections{pod="api-2"} 0',
          'lang': 'text',
        },
        {
          'text': 'Switch to client-side round-robin with a resolver that watches endpoints, or put an HTTP/2-aware proxy in front.',
          'code': '{"loadBalancingConfig":[{"round_robin":{}}]}',
          'lang': 'json',
        },
        {
          'text': 'Verify the spread by sending 1,000 calls and counting per-pod request rate.',
          'code': 'requests{pod=~"api-.+"}   ~20 each',
          'lang': 'text',
        },
        {
          'text': 'Add retries for UNAVAILABLE with capped backoff, and a per-pod readiness check so a draining pod stops receiving new streams.',
          'code': 'retryPolicy: maxAttempts 3, retryableStatusCodes ["UNAVAILABLE"]',
          'lang': 'json',
        },
      ],
      'final': 'Traffic spreads across the fleet, scaling actually adds capacity, and a draining pod stops taking new streams instead of dropping them.',
    },
    {
      'title': 'A browser client that could not speak gRPC',
      'problem': 'The web app needs the same pricing calls as the mobile app, but browsers do not expose HTTP/2 trailers, so a direct gRPC call is impossible.',
      'steps': [
        {
          'text': 'Confirm the constraint: the browser fetch API cannot read trailers, so the status never arrives.',
          'code': 'response.trailer -> undefined in every browser',
          'lang': 'text',
        },
        {
          'text': 'Add a gRPC-Web or Connect proxy at the edge that translates framing and exposes trailers in the body.',
          'code': 'browser -> /pricing.v1.PricingService/Quote (grpc-web) -> proxy -> gRPC service',
          'lang': 'text',
        },
        {
          'text': 'Generate the web client from the same .proto so both clients stay in step.',
          'code': 'protoc --js_out --grpc-web_out',
          'lang': 'bash',
        },
        {
          'text': 'Test the browser path end to end, including a deadline exceeded and a typed INVALID_ARGUMENT, because proxies often flatten error details.',
          'code': 'assert code == "DEADLINE_EXCEEDED" and details present',
          'lang': 'python',
        },
      ],
      'final': 'One contract serves the browser and the mobile app, the proxy is a known hop with its own tests, and error details survive the translation.',
    },
  ],
  'mistakes': [
    {
      'title': 'No deadline on outbound calls',
      'wrong': 'pricing.Quote(ctx, req) with the request context and no timeout anywhere in the chain',
      'right': 'Derive a deadline from the caller\'s remaining budget, propagate it, and let the server abandon work when it expires',
      'why': 'Without a deadline, one slow dependency turns into a queue of waiting handlers and a cascading outage. Catch it by asserting that every client call site sets a deadline, and by alerting on DEADLINE_EXCEEDED and on in-flight request count, which rises before errors do.',
    },
    {
      'title': 'Reusing a field number',
      'wrong': 'Delete field 4, then add a new field with number 4 and a different meaning',
      'right': 'Reserve the number and the name, and use a fresh number for anything new',
      'why': 'The wire format knows numbers, not names, so an old client decodes the new field into the old slot without any error and acts on nonsense. Catch it with a breaking-change check such as buf against the previous tag, and by making reserved blocks a review requirement.',
    },
    {
      'title': 'One status code for everything',
      'wrong': 'Every failure returns INTERNAL with a message string',
      'right': 'Use the specific code, attach error details, and let the client decide whether to retry',
      'why': 'Clients cannot tell a validation error from a transient outage, so they either retry things that will never succeed or give up on things that would. Catch it by reviewing handlers for bare INTERNAL returns and by asserting codes and details in tests for each failure path.',
    },
    {
      'title': 'A per-connection load balancer',
      'wrong': 'Put a plain L4 balancer in front of gRPC and assume requests spread across pods',
      'right': 'Use client-side round-robin with a resolver, an HTTP/2-aware proxy, or a service mesh',
      'why': 'A long-lived HTTP/2 connection pins a client to one backend, so scaling out adds pods that receive nothing. Catch it by graphing connections and request rate per pod; a flat line on most pods is the signature.',
    },
    {
      'title': 'Streaming where a unary call would do',
      'wrong': 'Use a bidirectional stream for a request-response call because it feels modern',
      'right': 'Use unary for one request and one response, and streaming only when the data is genuinely a sequence',
      'why': 'Streams hold connections, cannot be balanced per message, and need a resumption story when the network drops. Catch it by asking what happens to in-flight messages when the stream breaks, and whether a client could just poll a cheap endpoint instead.',
    },
  ],
  'interview': [
    {
      'q': 'What does a .proto file give you that a JSON API does not?',
      'a': 'A compiled contract: field numbers and types are checked at build time, client and server stubs are generated, and the payload is compact binary. It also gives you a shared vocabulary for streaming, deadlines, and status codes. What it does not give you is semantic safety, because a field can keep its number and type while changing meaning, and no compiler catches that.',
    },
    {
      'q': 'Why does gRPC use HTTP/2, and what breaks without it?',
      'a': 'HTTP/2 gives multiplexed streams over one connection, header compression, and binary framing with flow control, which is what makes many concurrent calls and streaming efficient. The final status arrives in trailers, so a proxy that buffers or strips trailers breaks gRPC in ways that look like random timeouts. That is also why browsers need gRPC-Web or Connect through a translating proxy.',
    },
    {
      'q': 'Explain the four call types and when you would use each.',
      'a': 'Unary is one request and one response and should be the default. Server streaming sends many responses for one request, for large result sets or subscriptions. Client streaming sends many requests and one response, for uploads and aggregation. Bidirectional streaming lets both sides send independently, for chat or control channels. Streaming costs a held connection and a resumption design, so use it when the data is genuinely a sequence.',
    },
    {
      'q': 'How do deadlines propagate, and why is that better than a timeout per service?',
      'a': 'The client sends grpc-timeout, the server receives a context with an expiry, and any downstream call derives its deadline from the remaining budget. With per-service timeouts, each hop restarts a generous clock, so a caller who gave up at 800 milliseconds still triggers seconds of work further down. Propagation makes the whole chain stop when the caller stops caring.',
    },
    {
      'q': 'Which status codes are retryable and which are not?',
      'a': 'UNAVAILABLE, ABORTED, and RESOURCE_EXHAUSTED with a RetryInfo can be retried with backoff, and only for calls that are safe to repeat. INVALID_ARGUMENT, NOT_FOUND, PERMISSION_DENIED, UNAUTHENTICATED, and FAILED_PRECONDITION will not succeed on retry. INTERNAL means a bug, so retrying hides it. The client needs the distinction, which is why returning INTERNAL for validation is a design error.',
    },
    {
      'q': 'What are the rules for evolving a message without breaking old clients?',
      'a': 'Add fields with new numbers, rename freely, and reserve the number and name of anything removed so it cannot be reused. Do not change types incompatibly, do not turn repeated into singular, and keep enum zero as UNSPECIFIED. Old clients ignore unknown fields, so additive change is safe. The risk that remains is semantic: units, defaults, and meaning, which needs review and a comment on every field.',
    },
    {
      'q': 'A caller reports DEADLINE_EXCEEDED but the server logs a successful call. What happened?',
      'a': 'The server finished after the caller\'s budget expired, or the status was lost on the way back. Check the server\'s recorded duration against the deadline, whether the handler honoured context cancellation, and whether a proxy buffered trailers. The fix is usually to stop work when the context is done and to make the handler\'s own deadline slightly shorter than the caller\'s so the failure is reported cleanly.',
    },
    {
      'q': 'How do you load balance gRPC across fifty pods?',
      'a': 'Do not rely on a per-connection L4 balancer, because a long-lived HTTP/2 connection pins a client to one backend. Use client-side round-robin with a resolver that watches endpoints, an HTTP/2-aware proxy such as Envoy, or a service mesh that does the same thing. Then verify by graphing request rate per pod, and add readiness so a draining pod stops receiving new streams.',
    },
    {
      'q': 'Design the contract between an order service and a pricing service that must never block checkout.',
      'a': 'Unary calls with a deadline derived from the checkout budget, a circuit breaker with a cached fallback price, and retries only for UNAVAILABLE with capped backoff. The response carries the price, its currency, and a version or timestamp so the caller can tell whether it is stale. Validation failures come back as INVALID_ARGUMENT with field details, and any price the client sends is ignored, because pricing is a server decision.',
    },
    {
      'q': 'How would you expose an internal gRPC service to external partners?',
      'a': 'Keep gRPC internal and put a documented HTTP or Connect surface in front, generated or hand-written against the same contract. External partners need stable URLs, JSON, retries with clear semantics, and a deprecation policy that does not depend on them regenerating code. The proxy becomes a contract of its own, so test it, including error details, deadlines, and rate limits.',
    },
  ],
  'practice': [
    {
      'task': 'Write a .proto for a small service, generate the stubs, and make one unary and one server-streaming call.',
      'good': 'The client sets a deadline, the server honours cancellation, and the stream has a defined behaviour when the connection drops mid-flight.',
    },
    {
      'task': 'Add a breaking-change check to CI and prove it by reusing a reserved field number.',
      'good': 'The check fails on the reused number and on a removed field without a reserved statement, and passes on an additive field.',
    },
    {
      'task': 'Instrument one service with per-method DEADLINE_EXCEEDED and UNAVAILABLE rates, then inject a slow dependency.',
      'good': 'The dashboard shows the failure per method rather than a blended error rate, and the fallback path keeps the caller working.',
    },
  ],
  'next': [
    ['Protocol Buffers: language guide (proto3)', 'https://protobuf.dev/programming-guides/proto3/'],
    ['gRPC core concepts', 'https://grpc.io/docs/what-is-grpc/core-concepts/'],
    ['gRPC status codes', 'https://github.com/grpc/grpc/blob/master/doc/statuscodes.md'],
    ['gRPC deadlines guide', 'https://grpc.io/docs/guides/deadlines/'],
    ['buf: breaking change detection', 'https://buf.build/docs/breaking/overview/'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: an e-commerce platform with a service mesh',
    'context': 'This is an illustrative pattern for a retail platform where checkout, pricing, inventory, and payments are separate services talking gRPC, not a report about a named company. The mesh handles transport, mTLS, and retries, which means the application teams own deadlines, status codes, and contract evolution. The failure modes below are the ones that show up when those three are left to defaults.',
    'flow': [
      {
        'step': 'Checkout calls pricing, inventory, and payments in parallel with deadlines derived from the checkout budget.',
        'code': 'ctx, cancel := context.WithTimeout(reqCtx, 800*time.Millisecond)',
        'lang': 'go',
      },
      {
        'step': 'Each service validates the request, checks the caller identity from mTLS, and returns typed errors for business failures.',
        'code': 'status.Error(codes.FailedPrecondition, "inventory reserved by another cart")',
        'lang': 'go',
      },
      {
        'step': 'The mesh retries only UNAVAILABLE with capped backoff, and the write calls carry an idempotency key in metadata.',
        'code': 'metadata: x-idempotency-key: 4f1c8b2e',
        'lang': 'text',
      },
      {
        'step': 'Contracts are published from one repository, and a buf breaking check runs before any service can deploy.',
        'code': 'buf breaking --against ".git#tag=v3.2.0"',
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'Checkout hangs for thirty seconds during a pricing incident.',
        'why': 'The checkout service uses a background context with no deadline, so the call outlives the user request and holds a handler.',
        'fix': 'Derive every outbound deadline from the inbound request, add a circuit breaker with a fallback, and alert on in-flight requests per method rather than only on errors.',
      },
      {
        'what': 'A payment is captured twice after a mesh retry.',
        'why': 'The mesh retried a non-idempotent write because the method returned UNAVAILABLE after the charge had already been applied downstream.',
        'fix': 'Send an idempotency key in metadata for every write, make the payment service deduplicate on it, and restrict retries to methods that are safe to repeat.',
      },
      {
        'what': 'An inventory service deploy silently breaks an older caller.',
        'why': 'A field was removed and its number reused for a new meaning, so the old client decoded the new value into the old field.',
        'fix': 'Reserve removed numbers and names, run a breaking-change check against the last release tag in CI, and treat semantic changes as review items with a comment on every field.',
      },
    ],
    'question': 'Which team owns the deadline budget across a call chain, and who decides when a retry is allowed on a write?',
  },
  {
    'title': 'Sector deployment pattern: a real-time telemetry pipeline',
    'context': 'This is an illustrative pattern for a fleet operator streaming vehicle telemetry into a backend for live dashboards and alerts, not a report about a named company. Devices stream, gateways aggregate, and downstream consumers subscribe. The interesting problems are stream resumption, backpressure, and what "delivered" means when a device reconnects.',
    'flow': [
      {
        'step': 'A device opens a bidirectional stream and sends a hello message with its device id and a resume token.',
        'code': 'rpc Telemetry(stream Reading) returns (stream Ack)',
        'lang': 'text',
      },
      {
        'step': 'The gateway validates the device certificate, attaches a tenant id from it, and acknowledges batches with a sequence number.',
        'code': 'Ack{ ack_seq: 1042 }',
        'lang': 'text',
      },
      {
        'step': 'Readings are written to a queue keyed by device, so downstream consumers see per-device order.',
        'code': 'partition key = device_id',
        'lang': 'text',
      },
      {
        'step': 'On reconnect, the device resumes from the last acknowledged sequence, and the gateway replays anything unacknowledged.',
        'code': 'hello{ device_id: "d88", resume_from: 1043 }',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A device reconnects and the dashboard shows a gap of ten minutes.',
        'why': 'There is no resume token, so the stream restarts from now and unacknowledged readings are lost.',
        'fix': 'Give every reading a per-device sequence number, acknowledge in batches, and resume from the last acknowledged sequence on reconnect.',
      },
      {
        'what': 'One busy device starves the others on a shared stream.',
        'why': 'Flow control is per connection, and a single noisy device fills the stream buffer while the gateway processes its messages.',
        'fix': 'Isolate devices by stream or by queue partition, apply per-device rate limits, and monitor per-device lag rather than aggregate throughput.',
      },
      {
        'what': 'The gateway deploys and every stream drops at once.',
        'why': 'There is no draining behaviour, so connections are cut mid-flight and clients see UNAVAILABLE without a retry strategy.',
        'fix': 'Drain connections on shutdown, keep the pod ready to finish in-flight messages, and give devices exponential backoff with jitter and a resume token.',
      },
    ],
    'question': 'What does the system promise a device about delivery, and who owns the replay when a stream breaks?',
  },
]

PROJECTS = [
  {
    'title': 'A typed service pair with deadlines',
    'brief': 'Build two gRPC services, one calling the other, with deadlines derived from the caller and a typed error path.',
    'time': 'One weekend',
    'stack': 'Go or Node gRPC, protoc or buf, a local server',
    'steps': [
      {
        'text': 'Write the .proto with comments on units and a reserved block ready for future removals.',
        'code': 'string currency = 3;   // ISO 4217',
        'lang': 'text',
      },
      {
        'text': 'Generate stubs and implement both handlers, with the server checking the context before doing work.',
        'code': 'if ctx.Err() != nil { return nil, status.Error(codes.Canceled, "cancelled") }',
        'lang': 'go',
      },
      {
        'text': 'Add a client interceptor that attaches a deadline and a trace id to every call.',
        'code': 'grpc.WithUnaryInterceptor(withDeadline(800 * time.Millisecond))',
        'lang': 'go',
      },
      {
        'text': 'Write tests for success, INVALID_ARGUMENT with field details, and DEADLINE_EXCEEDED against a deliberately slow handler.',
        'code': 'assert status.Code(err) == codes.DeadlineExceeded',
        'lang': 'go',
      },
    ],
    'done': [
      'Every outbound call carries a deadline and a trace id.',
      'A validation failure returns INVALID_ARGUMENT with the field named.',
      'A slow handler produces DEADLINE_EXCEEDED at the caller, not a hang.',
      'The proto has comments for units and a reserved block for future removals.',
    ],
    'learn': 'Deadlines, typed errors, and a documented contract are the three things that make service calls predictable. You will have a working pair and tests for the failure paths.',
  },
  {
    'title': 'A streaming feed with resumption',
    'brief': 'Add a server-streaming endpoint that pushes updates, with a resume token so a reconnect does not lose messages.',
    'time': 'Two weekends',
    'stack': 'Any gRPC stack, an in-memory or database event log',
    'steps': [
      {
        'text': 'Give each message a monotonic sequence per stream key and store it with the event.',
        'code': 'seq int64   // per account, monotonic',
        'lang': 'text',
      },
      {
        'text': 'Accept a resume_from in the request and replay from there before streaming live events.',
        'code': 'rpc Watch(WatchRequest) returns (stream Event)   // resume_from: 1043',
        'lang': 'text',
      },
      {
        'text': 'Handle a client that disconnects mid-stream by cancelling the context and releasing the subscription.',
        'code': 'case <-ctx.Done(): unsubscribe()',
        'lang': 'go',
      },
      {
        'text': 'Test the break: kill the connection mid-stream, reconnect with the last sequence, and assert no gap and no duplicate.',
        'code': 'assert seqs == list(range(1043, 1100))',
        'lang': 'python',
      },
    ],
    'done': [
      'A reconnect resumes from the last acknowledged sequence with no gap.',
      'Duplicates are prevented or explicitly tolerated by the consumer.',
      'A cancelled stream releases its resources on the server.',
      'Backpressure is visible: a slow consumer shows lag, not memory growth.',
    ],
    'learn': 'A stream is a delivery promise with a resume story. You will have handled the break that every streaming system meets in production.',
  },
  {
    'title': 'A contract gate for proto files',
    'brief': 'Put .proto files in one repository and make a breaking change fail CI before any service deploys.',
    'time': 'A weekend',
    'stack': 'buf, GitHub Actions, one consumer and one provider service',
    'steps': [
      {
        'text': 'Move the proto into a shared module and tag the current version.',
        'code': 'buf.yaml, buf.gen.yaml, proto/pricing/v1/*.proto',
        'lang': 'yaml',
      },
      {
        'text': 'Add lint and breaking checks against the last tag.',
        'code': 'buf lint && buf breaking --against ".git#tag=v1.4.0"',
        'lang': 'bash',
      },
      {
        'text': 'Prove it: remove a field without reserving, watch the check fail, then reserve it and add a new field instead.',
        'code': 'FAIL: field 4 removed without reserved',
        'lang': 'text',
      },
      {
        'text': 'Generate both clients from the tagged contract so no service compiles against an unpublished change.',
        'code': 'buf generate --template buf.gen.yaml',
        'lang': 'bash',
      },
    ],
    'done': [
      'A removed field without a reserved statement fails CI.',
      'A reused field number fails CI.',
      'An additive field passes and both clients regenerate cleanly.',
      'Every service compiles against the tagged contract, not a local copy.',
    ],
    'learn': 'Compatibility is enforced by tooling, not by memory. You will have a gate that stops the field-number bug before it becomes a data corruption.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'HTTP/2 framing and why it is fast': {
      'svg': chain([
        {'t': 'Client stub', 's': 'marshals the message to bytes', 'f': 'fails here: the client and server disagree on the schema version'},
        {'t': 'HTTP/2 stream', 's': 'one stream per call, multiplexed', 'f': 'fails here: an L4 balancer pins every call to one pod'},
        {'t': 'Headers and timeout', 's': 'content-type, grpc-timeout, metadata', 'f': 'fails here: a proxy strips the timeout or the auth header'},
        {'t': 'Server handler', 's': 'decodes, checks identity, does work', 'f': 'fails here: the handler ignores context cancellation'},
        {'t': 'Trailers', 's': 'grpc-status and grpc-message', 'f': 'fails here: buffering proxies drop trailers and the call looks like a timeout'},
      ]),
      'caption': 'A gRPC call is a stream with headers, a framed body, and a status in trailers.',
      'steps': steps(*(
        ('Client stub', 'turns a typed message into length-prefixed protobuf bytes', 'a binary frame plus metadata', 'a stale generated stub sends fields the server no longer understands'),
        ('HTTP/2 stream', 'carries the call on a multiplexed connection shared with other calls', 'an independent stream with its own flow control', 'a per-connection load balancer pins all calls to one backend while other pods idle'),
        ('Headers and timeout', 'sets content-type, the grpc-timeout budget, and auth metadata', 'the request headers the server will read', 'a proxy that strips grpc-timeout removes the only thing that stops runaway work'),
        ('Server handler', 'decodes the message, verifies identity from metadata, and runs the logic', 'the response message or a status error', 'a handler that never checks ctx.Done keeps working after the caller has gone'),
        ('Trailers', 'report the final status and message after the body', 'grpc-status, grpc-message, error details', 'a buffering proxy that drops trailers turns success into a timeout at the caller'),
      )),
    },
    'Schema evolution with field numbers': {
      'svg': chain([
        {'t': 'Old client', 's': 'compiled against v1 numbers', 'f': 'fails here: it silently decodes by number, not name'},
        {'t': 'Wire bytes', 's': 'field number plus type', 'f': 'fails here: a reused number carries a new meaning'},
        {'t': 'New server', 's': 'writes the new field', 'f': 'fails here: the old slot receives the new value'},
        {'t': 'Reserved block', 's': 'removed numbers and names', 'f': 'fails here: nothing was reserved, so reuse compiles'},
        {'t': 'Compatibility gate', 's': 'buf breaking against the last tag', 'f': 'fails here: the check runs only on release, not on every pull request'},
      ]),
      'caption': 'Why a deleted field number must be retired, and where the check belongs.',
      'steps': steps(*(
        ('Old client', 'sends and reads fields by number, using the schema it was compiled with', 'bytes for the numbers it knows', 'it has no idea a field was removed, so it keeps reading that number'),
        ('Wire bytes', 'carry only a number and a type, never a field name', 'a compact tag and value', 'a reused number with the same type decodes without error and produces a wrong value'),
        ('New server', 'writes the new field into the old slot', 'a response the old client will misread', 'the corruption is silent: no exception, just a currency code where a customer id belongs'),
        ('Reserved block', 'retires the number and the name so the compiler refuses a reuse', 'a compile error for the next engineer', 'without it, the reuse looks like a perfectly normal change'),
        ('Compatibility gate', 'runs on every pull request against the last released tag', 'a failed build with the offending field named', 'a check that only runs at release time lets the break merge and ship later'),
      )),
    },
  },
}

VIDEOS = {
  'Protocol Buffers as the contract': {
    'id': '_jQ3i_fyqGA',
    'title': 'justforfunc #30: The Basics of Protocol Buffers',
    'channel': 'justforfunc: Programming in Go',
    'length': 'tutorial',
    'views': '47.3k',
    'why': 'A from-scratch tour of messages, field numbers, and generated code. It explains the wire format decisions that make evolution rules necessary.',
  },
  'HTTP/2 framing and why it is fast': {
    'id': 'njC24ts24Pg',
    'title': 'gRPC in 5 minutes | Eric Anderson & Ivy Zhuang, Google',
    'channel': 'gRPC',
    'length': 'overview',
    'views': '117k',
    'why': 'The official short explanation of what gRPC is and how it rides HTTP/2. The fastest way to get the mental model before reading the spec.',
  },
  'The four call types': {
    'id': 'Yw4rkaTc0f8',
    'title': 'gRPC Crash Course - Modes, Examples, Pros & Cons and more',
    'channel': 'Hussein Nasser',
    'length': 'crash course',
    'views': '278k',
    'why': 'Covers all four call types with working examples and an honest account of the trade-offs. Long, but it is the one to watch once.',
  },
  'Deadlines and cancellation': {
    'id': 'XYSINf38pP8',
    'title': 'Implementing gRPC Deadlines and Timeouts in Golang and Ruby Tutorial',
    'channel': 'Mario Carrion',
    'length': 'tutorial',
    'views': '1.9k',
    'why': 'Shows deadlines in two languages, which makes the propagation idea concrete. Watch how the server sees the remaining budget.',
  },
  'Status codes and error details': {
    'id': 'g44zR3cyC-I',
    'title': 'SREcon19 Asia/Pacific - Yes, No, Maybe? Error Handling with gRPC Examples',
    'channel': 'USENIX',
    'length': 'conference talk',
    'views': '1.7k',
    'why': 'A production-minded treatment of error semantics and retries. The part worth copying is the mapping from failure kind to status code.',
  },
  'Schema evolution with field numbers': {
    'id': 'F2WYEFLTKEw',
    'title': 'Modifying gRPC Services Over Time [I] - Eric Anderson, Google',
    'channel': 'CNCF [Cloud Native Computing Foundation]',
    'length': 'conference talk',
    'views': '5k',
    'why': 'A gRPC maintainer on what can and cannot change in a published service. This is the source for the reserved-number discipline.',
  },
  'Interceptors, metadata, and auth': {
    'id': '_y-lzjdVEf0',
    'title': 'Authentication and Security in gRPC Microservices - Jan Tattermusch, Google',
    'channel': 'CNCF [Cloud Native Computing Foundation]',
    'length': 'conference talk',
    'views': '17k',
    'why': 'Covers TLS, tokens, and metadata from someone who builds the framework. Watch it before inventing your own auth interceptor.',
  },
  'Load balancing, retries, and the web': {
    'id': 'G6PRjmXuBG8',
    'title': 'Load Balancing in gRPC | Easwar Swaminathan, Google',
    'channel': 'gRPC',
    'length': 'talk',
    'views': '3.7k',
    'why': 'Explains why long-lived connections break naive balancing and what client-side policies do instead. The pod-pinning problem stops being mysterious after this.',
  },
}
