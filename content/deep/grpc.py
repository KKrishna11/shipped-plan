# -*- coding: utf-8 -*-
"""Deep page: gRPC."""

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
      'body': 'A .proto file declares messages with numbered fields and services with methods. The numbers, not the names, are the wire format: each field is encoded with its number and type, so a renamed field is a compatible change and a renumbered field is a corruption. Types are explicit and limited: int32, int64, uint32, bool, string, bytes, enums, repeated fields, maps, and nested messages. Optionality matters: proto3 fields have defaults, so an absent int32 reads as zero and you cannot distinguish "not set" from "set to zero" unless you use optional or a wrapper message. That distinction decides whether a partial update overwrites a field. Generate code into your build, keep the .proto files in a shared repository with a version, and treat any published message as a public contract. A proto file that lives only inside one service is not a contract; it is a private struct that will leak the moment another team needs the same data.',
      'code': '''syntax = "proto3";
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
}''',
      'lang': 'text',
     },
     {
      'name': 'HTTP/2 framing and why it is fast',
      'body': 'gRPC runs on HTTP/2, which gives it three things HTTP/1.1 cannot. First, multiplexing: many concurrent calls share one TCP connection, so a service with a hundred in-flight requests does not need a hundred connections or suffer head-of-line blocking at the connection level. Second, header compression (HPACK): repeated metadata such as content-type and trace ids cost almost nothing after the first request. Third, binary framing with flow control: the body is a sequence of length-prefixed messages, which is what makes streaming natural. Each call is an HTTP/2 stream with a POST, a content-type of application/grpc, and trailers that carry the final status. That last detail matters operationally: because the status arrives in trailers, a proxy that buffers or drops trailers breaks gRPC in ways that look like random timeouts. The speed comes from smaller payloads and fewer connections, not from a magic transport, and a small JSON response over a warm keep-alive connection is not meaningfully slower.',
      'code': '''POST /pricing.v1.PricingService/Quote HTTP/2
content-type: application/grpc
te: trailers
grpc-timeout: 300m
traceparent: 00-4bf92f-00f067aa0ba902b7-01

<5-byte prefix><protobuf QuoteRequest>

:status 200
grpc-status: 0
grpc-message: ""        # status travels in trailers, not the body''',
      'lang': 'http',
     },
     {
      'name': 'The four call types',
      'body': 'gRPC defines four shapes, and choosing the wrong one is a design mistake you live with. Unary is one request and one response, the default and the right choice for most calls. Server streaming sends one request and many responses, which fits a large result set, a progress feed, or a subscription to changes. Client streaming sends many requests and one response, which fits uploads and batched aggregation. Bidirectional streaming sends both at once, which fits chat, collaborative editing, or a control channel where either side can speak. Streaming is not automatically better: a stream holds a connection, cannot be load balanced per message, and needs a resumption story when the connection drops mid-stream. If a client can poll a small endpoint cheaply, polling is often simpler to operate. When you do stream, define what the client should do on a broken stream, whether messages are at-least-once or exactly-once, and how a resumed stream avoids replaying everything from the beginning.',
      'code': '''rpc Unary(Req) returns (Res);                       // one in, one out
rpc ServerStream(Req) returns (stream Res);          // one in, many out
rpc ClientStream(stream Req) returns (Res);          // many in, one out
rpc Bidi(stream Req) returns (stream Res);           // many in, many out''',
      'lang': 'text',
     },
     {
      'name': 'Deadlines and cancellation',
      'body': "Every gRPC call should carry a deadline, expressed as a duration from now, sent as the grpc-timeout header. The server receives it as a context with an expiry, so a downstream call inherits the remaining budget instead of starting a fresh generous timeout. That propagation is the point: if the user gave up after 800 milliseconds, every hop should stop at 800 milliseconds, not at its own three-second default. When the deadline passes, the call fails with DEADLINE_EXCEEDED, and the server should notice the context is done and abandon the work rather than finishing it for nobody. Cancellation works the same way in the other direction: when the client cancels, the server context is cancelled, and long loops should check ctx.Done() or the language equivalent. Choose deadlines from the caller's budget, not from the server's comfort: a two-second deadline on a dependency that occasionally takes three seconds is a designed outage. Make the deadline configurable per call site and record it in traces so you can see which hop is consuming the budget.",
      'code': '''ctx, cancel := context.WithTimeout(context.Background(), 300*time.Millisecond)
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
}''',
      'lang': 'go',
     },
     {
      'name': 'Status codes and error details',
      'body': 'gRPC has a fixed set of status codes, and using them consistently is most of the work. OK, INVALID_ARGUMENT for a malformed request, NOT_FOUND, ALREADY_EXISTS for a conflict, PERMISSION_DENIED and UNAUTHENTICATED as distinct cases, RESOURCE_EXHAUSTED for quota and rate limits, FAILED_PRECONDITION for a state that blocks the operation, ABORTED for a concurrency conflict the client should retry, UNAVAILABLE for a transient failure worth retrying, DEADLINE_EXCEEDED, and INTERNAL for a bug. The distinction between retryable and not is the one that matters: a client should retry UNAVAILABLE and ABORTED with backoff, and never retry INVALID_ARGUMENT. For detail, attach a google.rpc.Status with error details such as BadRequest field violations, RetryInfo with a delay, or ErrorInfo with a reason and metadata; the richer shape lets a client render a field error or honour a retry delay without parsing a string. Never return INTERNAL for a validation failure, and never return OK with an error buried in the response body.',
      'code': '''st, _ := status.New(codes.InvalidArgument, "invalid quote request").
  WithDetails(&errdetails.BadRequest{FieldViolations: []*errdetails.BadRequest_FieldViolation{
    {Field: "lines[0].quantity", Description: "must be at least 1"},
  }})
return nil, st.Err()

// retryable
codes.Unavailable, codes.Aborted, codes.ResourceExhausted -> retry with backoff
codes.InvalidArgument, codes.NotFound, codes.PermissionDenied -> do not retry''',
      'lang': 'go',
     },
     {
      'name': 'Schema evolution with field numbers',
      'body': "Protobuf compatibility is defined by field numbers and types, not names. You may add a field with a new number, rename a field, or remove a field as long as you reserve its number and name so nobody reuses them. You may not change a field's type in an incompatible way, reuse a number for a different meaning, or change a repeated field to a singular one. Old readers ignore unknown fields, which is what makes additive change safe: a new field is invisible to a client compiled against the old schema. The dangerous changes are semantic. Changing units from rupees to paise, flipping a boolean's meaning, or reusing a field number after deletion will corrupt data across versions, and no compiler will warn you. Keep a reserved block, add a comment with the meaning and unit next to each field, and run a breaking-change detector such as buf against the previous version in CI. For enums, keep the zero value as UNSPECIFIED and add new values at the end, because a client compiled against an older enum will read an unknown number as its default.",
      'code': '''message QuoteRequest {
  reserved 5, 6;                 // never reuse these numbers
  reserved "old_currency_code";  // nor this name
  string cart_id = 1;
  repeated Line lines = 2;
  string currency = 3;           // ISO 4217, e.g. "INR"
  int64 total_cents = 7;         // NEW: minor units, replaces total
}''',
      'lang': 'text',
     },
     {
      'name': 'Interceptors, metadata, and auth',
      'body': "Metadata is gRPC's header equivalent: a key-value map sent with a call, used for auth tokens, trace ids, tenant ids, and idempotency keys. Keys are lowercase ASCII, values are usually short strings, and binary values need the -bin suffix. Interceptors wrap calls on the client or the server, which is where cross-cutting behaviour belongs: attach a token, propagate a trace context, log latency, enforce a rate limit, or convert a panic into an INTERNAL status. Keep interceptors ordered deliberately, since auth must run before authorization and logging should see the final status. For authentication, send a bearer token in the authorization metadata over a TLS connection, validate it in a server interceptor, and put the resulting identity in the context so handlers can use it. Never trust a user id that arrives as a request field; it must come from the verified token. For service-to-service calls inside a cluster, mutual TLS with short-lived certificates is the common baseline, and the identity in the certificate replaces the shared secret.",
      'code': '''// client: attach the token and the deadline on every call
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
}''',
      'lang': 'go',
     },
     {
      'name': 'Load balancing, retries, and the web',
      'body': 'A gRPC client holds long-lived HTTP/2 connections, which breaks the assumption behind a plain L4 load balancer: one connection sticks to one backend, so a client with ten connections never spreads across fifty pods. The fix is client-side load balancing with a resolver that watches endpoints, or a proxy that understands HTTP/2 streams such as Envoy, or a service mesh that does it for you. Server-side retries need care: retry only idempotent calls, cap attempts, use a retry policy with backoff, and put an idempotency key in metadata for the writes that must be retried. In the browser, gRPC is not directly usable because browser APIs do not expose HTTP/2 trailers; gRPC-Web and Connect exist to bridge it, usually through a proxy that translates framing. For external clients, a JSON API with gRPC behind it is often the pragmatic split, and you keep the internal contract typed.',
      'code': '''serviceConfig := `{"loadBalancingConfig":[{"round_robin":{}}],
  "methodConfig":[{"name":[{"service":"pricing.v1.PricingService"}],
  "retryPolicy":{"maxAttempts":3,"initialBackoff":"0.1s","maxBackoff":"1s",
  "backoffMultiplier":2,"retryableStatusCodes":["UNAVAILABLE"]}}]}`

// browser -> grpc-web proxy -> gRPC service
// Connect or grpc-web over HTTP/1.1 or HTTP/2 with trailers emulated''',
      'lang': 'text',
     },
     {
      'name': 'Code generation: the .proto is the source, the stubs are build output',
      'body': "In gRPC the contract is a .proto file and the client and server code are generated from it, which means the generated files are never edited and never committed as the source of truth. The generator emits, per language, a message class per message, a client stub with one method per rpc, and a server base class with the same methods unimplemented. That is what makes the contract enforceable: a field that is not in the .proto cannot be sent, a method that is not in the service cannot be called, and a change to the schema shows up as a compile error in every consumer instead of as a runtime surprise. The practical consequences are that generation belongs in the build, not in a person's editor, that the .proto files need their own review and versioning discipline, and that the generated code should be reproducible: the same .proto, the same plugin version and the same options produce the same output, so a diff in generated code is a real change and not noise.",
      'code': '''// orders.proto - the single source of truth for this service
syntax = "proto3";

package orders.v1;

option go_package = "example.com/orders/gen/ordersv1;ordersv1";
option java_multiple_files = true;

message GetOrderRequest {
  string order_id = 1;
}

message Order {
  string order_id = 1;
  string customer_id = 2;
  int64 total_cents = 3;
  OrderStatus status = 4;
}

enum OrderStatus {
  ORDER_STATUS_UNSPECIFIED = 0;
  ORDER_STATUS_PLACED = 1;
  ORDER_STATUS_SHIPPED = 2;
}

service OrderService {
  rpc GetOrder(GetOrderRequest) returns (Order);
}

# generation is a build step, run from the same checked-in .proto:
#   protoc --go_out=gen --go-grpc_out=gen orders.proto
#   protoc --python_out=gen --grpc_python_out=gen orders.proto
#
# the generated files are build output: never edited by hand, and a diff in them
# means the .proto or the plugin version changed, which is what you review.''',
      'lang': 'proto',
     },
     {
      'name': 'Message size limits: 4 MB default, and why the answer is streaming',
      'body': 'A gRPC message is length-prefixed and buffered whole before it is delivered, so both ends hold the entire message in memory: the default receive limit is 4 MB, and raising it is a decision about memory rather than a configuration detail. A 100 MB limit means every concurrent call can allocate 100 MB, and a malicious or buggy client can do that on purpose. The right answer for large payloads is almost never a bigger limit: use server streaming for a big result set, client streaming for an upload, and a separate object store with a URL passed in the message for a blob, which is also what lets the transfer resume. The 4 MB default also catches a design mistake early, because a service that needs bigger messages is usually returning a list where it should return a stream or a page token. When you do raise the limit, set it on both the client and the server, and set it per method rather than globally so one unusual endpoint does not loosen the rest.',
      'code': '''// go: the limit is per call, so raise it where the payload justifies it
import (
    "google.golang.org/grpc"
)

const fourMB = 4 * 1024 * 1024

// server: default for everything, larger only for the import method
srv := grpc.NewServer(
    grpc.MaxRecvMsgSize(fourMB),
    grpc.MaxSendMsgSize(fourMB),
)

// client: the receive limit must be raised too, or a large response is rejected
// on the client side after the server has already sent it
conn, err := grpc.NewClient("orders:443",
    grpc.WithDefaultCallOptions(
        grpc.MaxCallRecvMsgSize(fourMB),
        grpc.MaxCallSendMsgSize(fourMB),
    ),
)
if err != nil {
    return err
}
defer conn.Close()

// the better answer for a big result: stream it, so memory is one message
// at a time on both ends and the consumer can stop early.
//
//   rpc ListOrders(ListOrdersRequest) returns (stream Order);
//
// and for a blob: put the bytes in object storage and send the URL, which also
// lets the transfer resume and keeps the RPC's memory flat.''',
      'lang': 'go',
     },
     {
      'name': 'Reflection and health checking: the two standard services',
      'body': "Two gRPC services are worth turning on in every server, and both are about operations rather than business logic. Reflection publishes the server's own schema, so tools can discover the services and messages without the .proto files, which is what makes grpcurl and a GUI client work against a running server, and it is usually disabled in production because it hands an attacker the full surface. Health checking is the standard health service that a load balancer or Kubernetes probe calls; it reports SERVING, NOT_SERVING or UNKNOWN per service name, and it is what lets a proxy stop sending traffic to an instance that has lost its database without taking the process down. Both are registered in a few lines, and the mistake is to skip them and then discover that the probe has to be a TCP check, which only proves the port is open.",
      'code': '''// go: register both standard services on the same server
import (
    "google.golang.org/grpc"
    "google.golang.org/grpc/health"
    healthpb "google.golang.org/grpc/health/grpc_health_v1"
    "google.golang.org/grpc/reflection"
)

srv := grpc.NewServer()

// business services
orderspb.RegisterOrderServiceServer(srv, &orderServer{})

// health: one status per service name, so a probe can ask about this one
hs := health.NewServer()
hs.SetServingStatus("orders.v1.OrderService", healthpb.HealthCheckResponse_SERVING)
healthpb.RegisterHealthServer(srv, hs)

// reflection: lets grpcurl and GUI clients discover the schema at runtime.
// keep it off in production, where it is a map of the attack surface.
reflection.Register(srv)

// on losing the database, flip the status instead of exiting: the proxy stops
// routing here while the process stays up and can recover.
//   hs.SetServingStatus("orders.v1.OrderService", healthpb.HealthCheckResponse_NOT_SERVING)

// grpcurl against a server with reflection on:
//   grpcurl -plaintext localhost:50051 list
//   grpcurl -plaintext -d '{"order_id":"o_1"}' localhost:50051 orders.v1.OrderService/GetOrder''',
      'lang': 'go',
     },
     {
      'name': 'Performance versus REST: what the difference actually comes from',
      'body': 'gRPC is faster than JSON over HTTP/1.1 for reasons you can name, and naming them is the point: binary protobuf encoding is smaller and cheaper to parse than JSON text, one HTTP/2 connection carries many concurrent streams so there is no per-request connection or head-of-line blocking at the transport, and the generated client removes the hand-written serialisation and URL building on both ends. What it is not is free: HTTP/2 multiplexing adds flow-control state, protobuf is not human readable so a debugger needs a decoded view, browser support needs a proxy, and a small payload on a warm connection may see little difference at all. The honest framing is that gRPC wins on internal service-to-service calls with many small messages and on streaming, and REST with JSON wins on public APIs, caching through intermediaries, and anything a person has to read with curl. Choosing between them is a decision about the boundary, not about a benchmark.',
      'code': '''# where the difference comes from, and where it does not
#
# encoding:   protobuf binary, roughly a third the bytes of the same JSON,
#             and parsing is a field lookup rather than a text scan
# transport:  one HTTP/2 connection, many concurrent streams, no
#             per-request handshake, no HTTP/1.1 head-of-line blocking
# code:       the stub does serialisation and routing; nothing is hand-written
#
# where it does not show up:
#   - one small call on a warm connection: the payload is not the cost,
#     the network round trip is
#   - a public API read by a browser: you need grpc-web plus a proxy
#   - anything that must be cacheable by a CDN: gRPC POSTs are not cacheable
#   - a payload dominated by one large blob: stream it either way
#
# the rule of thumb: gRPC inside the network for chatty, typed,
# service-to-service traffic and for streaming; REST at the edge where
# intermediaries, browsers and human-readable debugging matter.''',
      'lang': 'text',
     },
     {
      'name': 'Testing and mocking: generated stubs make both cheap',
      'body': 'gRPC is unusually easy to test because the generated code gives you the seam for free. On the client side, the stub is an interface, so a test can hand the code under test a fake implementation instead of a network connection, with no HTTP mocking library involved. On the server side, the generated server interface plus an in-memory listener gives a real client-to-server round trip in the test process, which exercises the serialisation, the interceptors and the status codes, and catches the mistakes a hand-written mock would hide. For a contract test, run the server with bufconn and assert on both the message and the status code. For an interop test, keep a golden .proto and a recorded response. The two traps: mocking the stub so completely that the test passes with a message the real server would never send, and forgetting that a gRPC error is a status plus details, so a test that only asserts the error string misses the code that callers branch on.',
      'code': '''// go: an in-memory server, a real client, and no network in the test
import (
    "context"
    "net"
    "testing"

    "google.golang.org/grpc"
    "google.golang.org/grpc/codes"
    "google.golang.org/grpc/credentials/insecure"
    "google.golang.org/grpc/status"
    "google.golang.org/grpc/test/bufconn"
)

type fakeOrders struct {
    orderspb.UnimplementedOrderServiceServer
    order *orderspb.Order
}

func (f *fakeOrders) GetOrder(ctx context.Context, req *orderspb.GetOrderRequest) (*orderspb.Order, error) {
    if req.GetOrderId() != f.order.GetOrderId() {
        return nil, status.Errorf(codes.NotFound, "order %q not found", req.GetOrderId())
    }
    return f.order, nil
}

func TestGetOrder(t *testing.T) {
    lis := bufconn.Listen(1024 * 1024)
    srv := grpc.NewServer()
    orderspb.RegisterOrderServiceServer(srv, &fakeOrders{
        order: &orderspb.Order{OrderId: "o_1", TotalCents: 1999},
    })
    go func() { _ = srv.Serve(lis) }()
    defer srv.Stop()

    conn, err := grpc.NewClient("passthrough:///bufnet",
        grpc.WithContextDialer(func(ctx context.Context, _ string) (net.Conn, error) {
            return lis.DialContext(ctx)
        }),
        grpc.WithTransportCredentials(insecure.NewCredentials()),
    )
    if err != nil {
        t.Fatal(err)
    }
    defer conn.Close()

    client := orderspb.NewOrderServiceClient(conn)
    got, err := client.GetOrder(context.Background(), &orderspb.GetOrderRequest{OrderId: "o_1"})
    if err != nil {
        t.Fatal(err)
    }
    if got.GetTotalCents() != 1999 {
        t.Fatalf("total = %d, want 1999", got.GetTotalCents())
    }

    // the error case: assert the code, because that is what callers branch on
    _, err = client.GetOrder(context.Background(), &orderspb.GetOrderRequest{OrderId: "nope"})
    if status.Code(err) != codes.NotFound {
        t.Fatalf("code = %v, want NotFound", status.Code(err))
    }
}''',
      'lang': 'go',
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
      'right': "Derive a deadline from the caller's remaining budget, propagate it, and let the server abandon work when it expires",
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
      'a': "The server finished after the caller's budget expired, or the status was lost on the way back. Check the server's recorded duration against the deadline, whether the handler honoured context cancellation, and whether a proxy buffered trailers. The fix is usually to stop work when the context is done and to make the handler's own deadline slightly shorter than the caller's so the failure is reported cleanly.",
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
     {
      'q': 'Why is the generated gRPC code build output rather than something you check in and edit?',
      'a': 'Because the .proto is the contract and the stubs are derived from it. Editing generated code means the contract and the code can disagree, and a schema change should show up as a compile error in every consumer. Generation belongs in the build, with a pinned plugin version so a diff in generated output means a real change.',
     },
     {
      'q': 'A service needs to return 50 MB of records. What do you do about the 4 MB limit?',
      'a': 'Stream them, or return a page token, and put any blob in object storage with a URL in the message. Raising the limit means both ends buffer the whole message and every concurrent call can allocate that much, which is a memory decision and a denial-of-service surface, not a configuration detail.',
     },
     {
      'q': 'What do reflection and the standard health service give you?',
      'a': 'Reflection publishes the schema so tools like grpcurl can discover and call services without the .proto files, which is why it stays off in production. Health reports SERVING or NOT_SERVING per service name so a load balancer or probe can stop routing to an instance that has lost its dependency without killing the process.',
     },
     {
      'q': "Where does gRPC's performance advantage over REST actually come from?",
      'a': 'Smaller binary encoding that is cheaper to parse, one HTTP/2 connection with many concurrent streams so no per-request handshake or head-of-line blocking, and generated stubs instead of hand-written serialisation. It does not help a single small call on a warm connection, and it costs you browser support, CDN caching and human-readable debugging.',
     },
     {
      'q': 'How do you test a gRPC service?',
      'a': 'Two ways, both from the generated code: the stub is an interface, so a client test can inject a fake; and an in-memory listener like bufconn gives a real client-to-server round trip that exercises serialisation, interceptors and status codes. Assert on the status code, not the error string, because that is what callers branch on.',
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
     [
      'Protocol Buffers: language guide (proto3)',
      'https://protobuf.dev/programming-guides/proto3/',
     ],
     [
      'gRPC core concepts',
      'https://grpc.io/docs/what-is-grpc/core-concepts/',
     ],
     [
      'gRPC status codes',
      'https://github.com/grpc/grpc/blob/master/doc/statuscodes.md',
     ],
     [
      'gRPC deadlines guide',
      'https://grpc.io/docs/guides/deadlines/',
     ],
     [
      'buf: breaking change detection',
      'https://buf.build/docs/breaking/overview/',
     ],
    ],
}
