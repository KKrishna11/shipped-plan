# -*- coding: utf-8 -*-
"""Deep page: WebSockets."""

from diagrams import chain, steps

PAGE = {
 "title": "WebSockets",
 "standfirst": "A WebSocket is one TCP connection that starts life as an HTTP request and then stops being HTTP. Both sides can send at any time, in either direction, for as long as the connection lives. That is the whole feature, and almost every hard problem with WebSockets comes from the second half of that sentence: it lives.",
 "what": {
  "plain": "The client sends an HTTP request with an Upgrade header. The server answers 101 Switching Protocols, and from that point the same TCP connection carries WebSocket frames instead of HTTP messages. A frame is a small unit with an opcode: text, binary, ping, pong, close. There is no request and response pairing after the handshake, no headers on each message, and no built-in idea of who is asking what. The application decides what a frame means. Because the connection stays open, the server can push without being asked, which is what browsers could not do for the first fifteen years of the web.",
  "picture": "A trading dashboard shows prices for forty instruments. With polling, forty requests every second, mostly returning the same number. With a WebSocket, one connection, and the server sends a frame only when a price changes. The cost is that the server now holds one socket per open tab, has to notice when a socket dies, and has to route a price change to the right sockets, which is a routing problem that did not exist when the client asked.",
  "aside": "The mental model: a WebSocket is a socket with a browser-friendly handshake. Everything you know about long-lived connections applies, including the parts that are unpleasant: state, reconnection, backpressure, and knowing who is still there.",
 },
 "why": {
  "problem": "HTTP is a request-response protocol, and the server cannot speak first. Before WebSockets, the workarounds were polling, which wastes requests, and long polling, which holds a request open until something happens, which wastes connections and breaks through proxies. WebSockets made server push a first-class thing in the browser without plugins, and it is now the default way to build anything that updates without a reload.",
  "before": "Long polling was the standard: the client sends a request, the server holds it until it has something, then responds and the client asks again. It works, and it survives every proxy, but each message costs a full HTTP round trip and a re-established request, and a server holding ten thousand long polls is holding ten thousand requests. Server-Sent Events improved the server to client direction with a stream of text events over one response, but stayed one way. WebSockets made both directions open on one connection, at the cost of that connection becoming state the server must manage.",
  "aside": "In an interview the question is almost always about scale and about failure: what happens when the connection drops, and what happens when you have more than one server. Answer those and the rest follows.",
 },
 "concepts": [
  {"name": "The handshake: HTTP that upgrades",
   "body": "The connection begins as an ordinary HTTP GET with Connection: Upgrade and Upgrade: websocket, plus a Sec-WebSocket-Key. The server replies 101 with a Sec-WebSocket-Accept derived from that key, which proves it understood the protocol rather than echoing a proxy's response. After the 101, the bytes on the wire are frames. This matters operationally: a WebSocket connection passes through anything that understands HTTP upgrade, needs the same TLS and hostname as the page, and cannot carry custom headers on each message because there are no more messages, only frames.",
   "code": r'''GET /ws/prices HTTP/1.1
Host: api.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Cookie: session=abc123

HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=''',
   "lang": "http"},
  {"name": "Frames, not messages: what the wire actually carries",
   "body": "A WebSocket frame has a fin bit, an opcode, a length and a payload. A message may span several frames, which is what fragmentation is for, and control frames (ping, pong, close) can be interleaved. The protocol gives you no message semantics beyond that: no correlation id, no reply-to, no schema, no error channel. Libraries give you a message callback and it is easy to forget that a large message arrives as fragments, that a ping may arrive in the middle of one, and that a close frame carries a code you should read. Every application protocol on top of WebSockets is something you designed, even when you did not notice designing it.",
   "code": r'''# the frame header, in one line of the RFC
# 1 bit fin | 3 bits reserved | 4 bits opcode | 1 mask | 7 bits len | ...
# opcode 0x1 text, 0x2 binary, 0x8 close, 0x9 ping, 0xA pong, 0x0 continuation

# so a message is a message only because your code reassembles it
def on_message(ws, message):
    msg = json.loads(message)
    if msg.get("type") == "subscribe":
        ws.subscriptions.add(msg["channel"])''',
   "lang": "python"},
  {"name": "Server push and the stateful connection",
   "body": "The reason to use WebSockets is that the server can send without being asked, which means the server holds a mapping from connection to subscriber. That mapping is real state with a lifetime: it exists from the handshake until the close frame or the socket dies, and it must be cleaned up either way. In a request-response service the state is in the database and the server is interchangeable. Here the server knows who is connected to it, and that knowledge is not shared with its peers unless you share it. Most WebSocket incidents come from treating this state as if it were stateless.",
   "code": r'''class Hub:
    def __init__(self): self.by_channel: dict[str, set[Conn]] = defaultdict(set)
    def join(self, conn, channel):
        self.by_channel[channel].add(conn)
    def leave(self, conn):
        for subs in self.by_channel.values(): subs.discard(conn)
    def publish(self, channel, payload):
        for conn in list(self.by_channel[channel]):
            conn.send(payload)   # a dead conn must be removed here''',
   "lang": "python"},
  {"name": "Scaling: sticky sessions, fan-out and the broker",
   "body": "One server holds one set of connections, so a client on server A cannot receive a message produced on server B. The fix is a publish-subscribe layer between the producers and the servers: each server subscribes to a channel and forwards frames to its own connections. Redis pub/sub, NATS, Kafka and Postgres LISTEN/NOTIFY all get used, with different durability. Sticky sessions are the other half: a client that reconnects must land somewhere it can resume, or at least land somewhere that will tell it what it missed. Load balancers need idle timeouts longer than the heartbeat interval, and connection draining on deploy, or every deploy drops every client at once.",
   "code": r'''# each server forwards broker messages to its own sockets
async def broker_loop(server_id, broker, hub):
    async for msg in broker.subscribe("prices.*"):
        hub.publish(msg.channel, msg.payload)   # local connections only

# the producer does not know or care which server holds the subscriber
await broker.publish(f"prices.{symbol}", json.dumps(tick))''',
   "lang": "python"},
  {"name": "Reconnection, heartbeats and backoff",
   "body": "A WebSocket connection will drop: laptops sleep, phones change network, load balancers recycle, deploys restart the server. The client must assume it will drop and reconnect, with exponential backoff and jitter so that a server restart does not bring ten thousand clients back in the same second. The server must notice dead connections, because a socket whose peer vanished looks open until something is written to it; that is what ping and pong are for. And the application must decide what happens to the messages in between: a resumable cursor, a sequence number with a replay, or an explicit refetch on reconnect. Without that decision you get a client that reconnects and silently shows stale data.",
   "code": r'''# client: backoff with jitter, and a resume point
let attempt = 0, lastSeq = 0;
function connect() {
  const ws = new WebSocket(`wss://api.example.com/ws?since=${lastSeq}`);
  ws.onmessage = e => { const m = JSON.parse(e.data); lastSeq = m.seq; render(m); };
  ws.onclose = () => {
    const delay = Math.min(30000, 500 * 2 ** attempt++) * (0.5 + Math.random());
    setTimeout(connect, delay);
  };
  ws.onopen = () => { attempt = 0; };
}
# server: a heartbeat that removes sockets that stopped answering
async def heartbeat(conn):
    while True:
        await asyncio.sleep(20)
        if not conn.pong_since_last: await conn.close(code=1001); return
        conn.pong_since_last = False
        await conn.ping()''',
   "lang": "python"},
  {"name": "Backpressure and slow consumers",
   "body": "A socket has a send buffer. When the client cannot read fast enough, the buffer fills, and the server's write either blocks or queues in memory. A fan-out to ten thousand connections where one client is on a train with bad signal is a memory leak with a deadline. The tools are a bounded per-connection queue, a policy for what to drop (oldest tick, or coalesce to the latest value), and a way to slow the producer, which for a market data feed usually means dropping intermediate values rather than buffering them. Closing a hopelessly slow consumer with a specific code is better than an unbounded queue that eventually takes the process down.",
   "code": r'''class Conn:
    def __init__(self):
        self.queue = asyncio.Queue(maxsize=64)
        self.coalesce = True
    def offer(self, msg):
        if self.queue.full():
            if self.coalesce:
                try: self.queue.get_nowait()   # drop the oldest tick
                except asyncio.QueueEmpty: pass
            else:
                self.close(code=1008, reason="slow consumer"); return
        self.queue.put_nowait(msg)''',
   "lang": "python"},
  {"name": "WebSockets against SSE, long polling and HTTP/2",
   "body": "The choice is about direction and about infrastructure. Server-Sent Events is a single HTTP response that streams text events: one direction, automatic reconnection with Last-Event-ID built into the browser, and it works through every proxy that does not buffer. Long polling is the fallback that always works and costs a round trip per message. WebSockets are the right answer when the client also sends continuously, and they are the wrong answer when you only need push, because you pay the stateful connection for nothing. HTTP/2 with streaming gives multiplexed server push over one connection without a special protocol, which is often enough for internal tools. A useful rule: if you would otherwise poll, try SSE first; if the client talks back at a high rate, use WebSockets.",
   "code": r'''# SSE: one response, events forever, browser reconnects for you
@app.get("/events")
async def events(request: Request):
    async def gen():
        async for e in bus.subscribe("prices"):
            yield f"id: {e.seq}\ndata: {json.dumps(e.payload)}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")''',
   "lang": "python"},
  {"name": "Security: origin, auth and per-message authorization",
   "body": "The browser does not apply the same-origin policy to WebSockets, so any page can open a connection to your endpoint and the server sees no Origin restriction unless it checks. Cookies are sent on the handshake, which makes cross-site WebSocket hijacking possible when the server trusts the cookie alone. Authenticate on the handshake (a ticket in the query string, a cookie plus an Origin check, or a subprotocol token), and then authorize every message, because the connection outlives the token that opened it. A connection that stays open for eight hours with the permissions it had at minute one is a privilege escalation waiting for a role change. Also cap message size, rate limit per connection, and never trust a channel name from the client without checking the subscriber may see it.",
   "code": r'''async def accept(ws, request):
    if request.headers.get("origin") not in ALLOWED_ORIGINS: return await ws.close(1008)
    user = verify_ticket(request.query_params["ticket"])   # short lived, single use
    if user is None: return await ws.close(1008)
    await ws.accept()
    async for raw in ws:
        msg = json.loads(raw)
        if not can_read(user, msg["channel"]):     # checked per message
            await ws.send(json.dumps({"type": "error", "code": "forbidden"})); continue''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "Fan out a price feed to forty thousand connections",
   "problem": "A market data dashboard opens a WebSocket per tab. One process holds the sockets and also receives the feed, and as the connection count grew the process started losing sockets during busy periods and holding gigabytes of queued ticks.",
   "steps": [
    {"text": "Separate the two jobs. The feed consumer reads the market feed and publishes to a broker; the WebSocket servers subscribe and fan out to their own sockets. Now a slow server cannot slow the feed.",
     "code": r'''# consumer: one process, no sockets
async def consume():
    async for tick in feed:
        await broker.publish(f"prices.{tick.symbol}", encode(tick))

# server: many processes, each with its own sockets
async def fanout(hub):
    async for msg in broker.subscribe("prices.*"):
        hub.publish_local(msg.channel, msg.payload)'''},
    {"text": "Coalesce per connection instead of buffering. A tick that has been superseded is worthless, so keep the latest value per symbol and drop the rest.",
     "code": r'''class Conn:
    latest: dict[str, bytes] = {}
    def offer(self, symbol, payload):
        self.latest[symbol] = payload        # last writer wins, bounded by symbol count
        self.dirty.set()'''},
    {"text": "Add a heartbeat and a load balancer idle timeout longer than it, so dead sockets are reaped by the server and not only by the proxy.",
     "code": r'''# ping every 20s, LB idle timeout 60s, close on two missed pongs'''.replace("# ","# ")},
   ],
   "final": "Memory per connection became bounded by the number of symbols rather than the tick rate, and the servers stopped losing sockets under load. The feed consumer scaled independently, which was the point."},
  {"title": "Make reconnects resume instead of refetch",
   "problem": "Clients reconnect after a deploy and rebuild their view from scratch, which is a burst of REST calls on every deploy and a visible gap in the chart. The server already assigns a sequence number to each published message.",
   "steps": [
    {"text": "Keep a short ring buffer per channel, keyed by sequence, long enough to cover a normal deploy. This is not a durable log; it is a resume window.",
     "code": r'''class Ring:
    def __init__(self, size=5000): self.buf, self.size = deque(maxlen=size), size
    def since(self, seq):
        return [m for m in self.buf if m.seq > seq]'''},
    {"text": "Accept a since parameter on the handshake, replay what the buffer has, and tell the client explicitly when it has fallen behind so it refetches rather than silently missing data.",
     "code": r'''async def handshake(ws, since):
    gap = ring.since(since)
    if since and (not gap or gap[0].seq != since + 1):
        await ws.send_json({"type": "resync", "reason": "buffer_missed"})
    for m in gap: await ws.send_json(m)'''},
    {"text": "On the client, treat resync as a normal path: refetch the snapshot, then continue from the new sequence. A reconnect that resumes and a reconnect that resyncs should both be tested.",
     "code": r'''ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (m.type === "resync") return refetchSnapshot().then(() => lastSeq = snapshotSeq);
  lastSeq = m.seq; render(m);
};'''},
   ],
   "final": "A deploy costs a reconnect and a few hundred replayed frames per client instead of a full snapshot, and the case where the buffer missed is handled visibly instead of producing a quietly wrong chart."},
  {"title": "Bound the fan-out with a slow-consumer policy",
   "problem": "One client on a bad connection caused the server's memory to climb for ten minutes, then the process was killed by the OOM killer and every client on it disconnected.",
   "steps": [
    {"text": "Put a bounded queue in front of each socket and measure the drop instead of buffering without limit.",
     "code": r'''self.queue = asyncio.Queue(maxsize=128)
self.dropped = counter("ws_dropped_total", labels=["channel"])'''},
    {"text": "Choose the policy per channel type: coalesce for state that has a latest value, drop oldest for streams where recency matters, close for anything where a gap is a correctness problem.",
     "code": r'''POLICY = {"prices": "coalesce", "logs": "drop_oldest", "orders": "close"}'''},
    {"text": "Alert on drops per connection, and expose the queue depth, so the policy is visible rather than a silent black hole.",
     "code": r'''gauge("ws_queue_depth", lambda: sum(c.queue.qsize() for c in hub.all()))'''},
   ],
   "final": "Memory per connection is capped at 128 frames, the bad client gets a close with a reason, and the rest of the fleet never notices. The metric tells you which channels are shedding and why."},
  {"title": "Authenticate the handshake and authorize each message",
   "problem": "The socket was opened with the session cookie and never checked again, so a user whose access to a workspace was revoked kept receiving its events until they closed the tab, and any site could open a socket in their browser and read the stream.",
   "steps": [
    {"text": "Require an Origin allowlist check and a short-lived single-use ticket instead of relying on the cookie alone.",
     "code": r'''if origin not in ALLOWED: return await ws.close(1008)
user = consume_ticket(ticket)   # 60s TTL, single use, bound to the user'''},
    {"text": "Check authorization per subscribe and per message, not once at connect, and re-check on a timer for long-lived subscriptions.",
     "code": r'''if not acl.can(user, channel): await ws.send_json({"type": "error", "code": "forbidden"}); continue'''},
    {"text": "Close connections when a permission change happens, using the broker you already have: publish a revocation event and have each server close matching sockets.",
     "code": r'''async for ev in broker.subscribe("acl.changed"):
    for conn in hub.by_user(ev.user_id):
        if not acl.can(conn.user, conn.channels): await conn.close(1008, "permissions changed")'''},
   ],
   "final": "A revoked user loses the stream within seconds, a foreign origin cannot open a socket, and the ticket means a leaked URL cannot be replayed."},
 ],
 "mistakes": [
  {"title": "Using WebSockets for one-way updates",
   "wrong": "Replacing a polling endpoint with a WebSocket because push sounds better, then maintaining connection state, heartbeats, reconnection and a fan-out layer for a feed the client never writes to.",
   "right": "Server-Sent Events: one HTTP response, text events, browser reconnection with Last-Event-ID built in, and no per-connection state you have to manage beyond the response.",
   "why": "The stateful connection is the cost of WebSockets, and one-way push does not need it. You pay in reconnection logic, load balancer tuning and a fan-out layer to save a round trip that SSE already saves. Catch it by asking whether the client sends anything on the same connection; if the answer is no, SSE is the smaller design."},
  {"title": "Forgetting that the connection is state",
   "wrong": "Two WebSocket servers behind a load balancer with no broker between them, so a client connected to server A never sees an event produced while handling a request on server B.",
   "right": "Every server subscribes to a shared channel and forwards to its own sockets, and the producer publishes to that channel rather than to a socket.",
   "why": "The mapping from connection to subscriber is local to one process, and nothing in the protocol shares it. The bug looks like flaky delivery and gets blamed on the network. Catch it by running two instances locally and sending one event through a load balancer: if only half the clients see it, this is the bug."},
  {"title": "No heartbeat, so dead connections accumulate",
   "wrong": "Relying on the close frame to learn that a client is gone, on the assumption that a dropped TCP connection always surfaces as a close event.",
   "right": "Server-side ping every twenty to thirty seconds with a pong deadline, plus a load balancer idle timeout longer than the interval, and cleanup on any close path.",
   "why": "A connection whose peer vanished looks open until something is written to it, and a NAT timeout or a sleeping laptop never sends a close. Dead sockets keep their subscriptions and their queue memory. Catch it by watching connection count against active user count: a gap that only grows is this."},
  {"title": "Trusting the handshake cookie as authentication for the connection's life",
   "wrong": "Reading the session cookie at upgrade, storing the user on the connection, and never checking again, with no Origin check because the browser will not let another site read the response.",
   "right": "Origin allowlist plus a short-lived ticket on the handshake, an authorization check per subscription and per message, and a way to close connections when permissions change.",
   "why": "The browser does not apply the same-origin policy to WebSockets, and a connection can outlive the token that opened it by hours. A revoked user keeps the stream and a foreign page can open one with the user's cookie. Catch it by writing down what a revoked user still receives after revocation; if the answer is anything, the design is wrong."},
  {"title": "Unbounded queues for slow consumers",
   "wrong": "A per-connection list that the fan-out appends to, growing while the client's socket is not draining, on the theory that the client will catch up.",
   "right": "A bounded queue with a named policy per channel, a counter for what was dropped, and a close with a specific code for consumers that cannot keep up.",
   "why": "A single slow client can consume the server's memory and take down every other connection on the process, so one user's bad signal becomes everyone's outage. Catch it with a chaos test: throttle one client's network to a crawl and watch process memory. If it climbs without limit, the queue is the bug."},
 ],
 "interview": [
  {"q": "What actually happens during a WebSocket handshake?",
   "a": "The client sends an HTTP GET with Connection: Upgrade, Upgrade: websocket, a Sec-WebSocket-Key and a version. The server answers 101 Switching Protocols with a Sec-WebSocket-Accept computed from the key. After that the same TCP connection carries frames, not HTTP messages. The practical consequences are that the connection goes through anything that permits an HTTP upgrade, shares TLS and the hostname with the page, and cannot carry per-message headers, because there are no more messages."},
  {"q": "How is a WebSocket different from a raw TCP socket?",
   "a": "It is a TCP socket with a browser-visible handshake, a framing layer, and a defined close handshake. The framing gives you message boundaries and control frames for ping, pong and close, which a raw socket does not have, and the handshake lets a browser open it without a plugin and through proxies that understand HTTP. What it does not give you is anything about the meaning of the messages: no request-response pairing, no schema, no error channel. That part is your application protocol."},
  {"q": "How do you scale WebSockets past one server?",
   "a": "Put a publish-subscribe layer between producers and the servers. Each server holds its own connections and subscribes to the channels its clients care about, and forwards frames to local sockets only. Producers publish to the broker and never address a socket. On top of that you need sticky routing for reconnect, an idle timeout on the load balancer longer than the heartbeat, connection draining on deploy, and a decision about what a reconnecting client should resume from, usually a sequence number with a bounded replay window."},
  {"q": "What happens to in-flight messages when a connection drops?",
   "a": "Nothing, by default. A WebSocket gives no delivery guarantee, no acknowledgement and no replay. If the application needs at-least-once delivery it has to build it: sequence numbers on published messages, a resume point sent on reconnect, a bounded buffer or durable log on the server, and an explicit resync message when the buffer cannot cover the gap. Without that, a reconnect produces a client that looks connected and shows stale data, which is worse than an error."},
  {"q": "Why do you need ping and pong if TCP already has keepalives?",
   "a": "Because TCP keepalives are slow, often disabled, and invisible to the application, and because a half-open connection looks alive to the socket layer. A WebSocket ping is a control frame the peer must answer with a pong, so the server can measure liveness at the application level, and the client can notice a dead connection through a proxy that silently dropped it. The interval has to be shorter than every idle timeout on the path, otherwise the proxy closes a connection the server thinks is healthy."},
  {"q": "How do you handle a client that cannot keep up with the message rate?",
   "a": "With a bounded per-connection queue and a policy chosen per channel type. For state that has a latest value, coalesce and drop superseded messages. For streams where recency matters, drop the oldest. For anything where a gap breaks correctness, close the connection with a specific code so the client knows to resync rather than continue with a hole. Then expose the drop count and the queue depth as metrics, because an unbounded queue is a memory leak with a deadline."},
  {"q": "When would you choose Server-Sent Events over WebSockets?",
   "a": "Whenever the traffic is one way. SSE is a single HTTP response streaming text events, with reconnection and Last-Event-ID handled by the browser, and it needs no per-connection state beyond the open response. That removes the fan-out layer, the heartbeat logic and most of the reconnection code. WebSockets earn their cost when the client sends at a high rate on the same connection. If you are replacing a poll for updates the client never writes to, SSE is the smaller design."},
  {"q": "How do you authenticate a WebSocket connection?",
   "a": "On the handshake, with an Origin allowlist and a credential that is short lived and single use, such as a ticket issued by an authenticated HTTP call. Cookies work but are sent by any page that opens a socket to your host, which is why the Origin check is not optional. After the handshake, authorize per subscription and per message, and re-check on a timer or on a permission-change event, because the connection will outlive the token that opened it."},
  {"q": "How do you deploy a new version without dropping every client?",
   "a": "Treat the connection as something that will be lost and make the client resilient: exponential backoff with jitter, a resume point, and a visible resync path. Then make the deploy graceful: stop accepting new connections on the old instances, send a close with a code that means going away, let clients reconnect to the new pool, and give the old instances a drain window longer than the backoff. Without jitter, every client returns in the same second and the new pool falls over."},
  {"q": "What does backpressure look like in a WebSocket server, and why is it easy to miss?",
   "a": "The send call returns before the bytes are on the wire, so the buffer grows inside the runtime or the socket, not in your queue, and everything looks fine until memory climbs. You see it as latency for that one client, then as memory growth for the process. The fix is to write through a bounded queue per connection and to watch the drain, so the pressure surfaces in a metric you own rather than in the runtime's buffer. It is easy to miss because the failing client is silent and the server keeps accepting messages for it."},
 ],
 "practice": [
  {"task": "Take one polling endpoint in a service you own and replace it with SSE, then measure what the change removed: requests per minute, reconnection code, and server state.",
   "good": "The client gets updates with fewer requests and no new connection-management code, because the browser handles reconnection and the last event id. If the change needed a fan-out layer, the endpoint was not one-way and WebSockets were the right tool."},
  {"task": "Write a slow-consumer test: connect two clients, throttle one to a crawl, publish ten thousand messages, and watch process memory and the drop counter.",
   "good": "Memory stays bounded and the drop counter moves for the throttled client while the healthy one receives everything. If memory climbs, the queue is unbounded and this is the bug you would have shipped."},
  {"task": "Add a resume window and a resync path to a live feed, then deploy during a client session and confirm what the client sees.",
   "good": "The client reconnects with its last sequence, gets the gap from the ring buffer, and gets an explicit resync when the gap is too old. No silent gap, and the deploy produces a reconnect rather than an outage."},
 ],
 "next": [
  ["Event Streaming", "#/skill/event-streaming"],
  ["Pub/Sub", "#/skill/pub-sub"],
  ["Event-Driven Architecture", "#/skill/event-driven-architecture"],
  ["System Design Interview", "#/skill/system-design-interview"],
 ],
}

COMPANY = [
  {"title": "What the protocol was designed to fix",
   "context": "The WebSocket protocol came out of the WHATWG and IETF work around 2008 to 2011, driven by applications that needed the server to speak first in a browser. The alternatives at the time were polling and Comet-style long polling, both of which worked by keeping HTTP requests alive, and both of which broke in interesting ways behind proxies and gateways that buffered responses.",
   "flow": [
    {"step": "Start from the constraint: the browser can open a TCP connection only through HTTP, and a proxy may buffer anything that looks like a response.",
     "code": r'''# long polling: the workaround
# GET /events  -> held open until an event, then closed, then repeated'''},
    {"step": "Design a handshake that reuses HTTP so every existing proxy and gateway lets it through, and then switches the same connection to a frame protocol.",
     "code": r'''# Upgrade: websocket  ->  101 Switching Protocols  ->  frames'''},
    {"step": "Keep the framing minimal: message boundaries, ping and pong, and a close handshake, leaving meaning to the application.",
     "code": r'''# opcodes: 0x1 text 0x2 binary 0x8 close 0x9 ping 0xA pong
# no schema, no correlation id, no error channel: that is yours to design'''},
   ],
   "failures": [
    {"what": "Applications treated the connection as reliable and lost messages on every deploy, then blamed the network.",
     "why": "The protocol deliberately provides no delivery guarantee, and the reconnection path was never designed because the happy path never showed the gap.",
     "fix": "Design the resume path with the feature: sequence numbers, a bounded replay window, and an explicit resync message when the gap cannot be covered."},
    {"what": "Long polling deployments hit gateways that buffered responses, so events arrived in batches minutes late or not at all.",
     "why": "Anything that looks like an HTTP response can be buffered, and intermediaries were built to do exactly that.",
     "fix": "Check the buffering behaviour of every proxy on the path, disable response buffering for the streaming route, and prefer a protocol the intermediary understands."},
   ],
   "question": "If the protocol guarantees nothing about delivery, what does a client need in order to show a correct view after a reconnect?"},
  {"title": "Fan-out in a live collaboration product",
   "context": "A collaborative editor keeps a socket per open document per user. Every keystroke is broadcast to the other editors of that document, and presence shows who is connected. The product's own incident history is dominated by two shapes: a slow client taking down a shared process, and a deploy that disconnects everyone at once.",
   "flow": [
    {"step": "Route by document, not by socket: the connection subscribes to a document channel, and the server publishes edits to the channel rather than to a list of users.",
     "code": r'''await broker.publish(f"doc.{doc_id}", {"seq": n, "op": op, "by": user_id})'''},
    {"step": "Keep per-connection state small and bounded: a subscription set, a cursor, and a bounded queue. Presence is derived and expires, not stored forever.",
     "code": r'''presence[doc_id][user_id] = time.time()   # expired by a sweeper, never trusted as truth'''},
    {"step": "Drain on deploy: stop accepting, close with 1001, let clients reconnect with jitter, and keep the document's operation log long enough to replay the gap.",
     "code": r'''await ws.close(code=1001, reason="server restart")
# client: reconnect with backoff and last seen seq'''},
   ],
   "failures": [
    {"what": "One editor on a hotel network stopped reading, the server kept queueing operations for it, and the process serving that document was killed for memory.",
     "why": "The fan-out appended to an unbounded per-connection list, so a single slow consumer set the memory ceiling for everyone sharing the process.",
     "fix": "Bound the queue per connection, coalesce where operations allow it, and close a consumer that cannot keep up so the client resyncs from the log instead."},
    {"what": "A rolling deploy reconnected every client within the same few seconds and the new instances hit their connection limits.",
     "why": "The client reconnected immediately with no jitter, so the whole fleet returned in one burst.",
     "fix": "Exponential backoff with jitter on the client, a drain window on the server, and connection limits sized for the burst rather than the steady state."},
   ],
   "question": "Where should the replay window for a document live, and what happens when an editor reconnects after being away longer than the window?"},
 ]
PROJECTS = [
  {"title": "Replace polling with a pushed feed",
   "brief": "Take a dashboard that polls an endpoint every two seconds and push the same data over one connection, with reconnection and a visible stale state.",
   "time": "Two days",
   "stack": "Any server framework, a browser client, SSE or WebSockets",
   "steps": [
    {"text": "Decide the direction first. If the client never writes on the connection, use SSE and skip the connection-management work.",
     "code": r'''# SSE route: one response, events as they happen
return StreamingResponse(gen(), media_type="text/event-stream")'''},
    {"text": "Publish from wherever the data changes, and let the connection layer subscribe. The producer should not know about sockets.",
     "code": r'''await bus.publish("prices.AAPL", tick)'''.replace("await bus","await bus")},
    {"text": "Give every published message a sequence, and let the client send its last one on reconnect.",
     "code": r'''ws = new EventSource(`/events?since=${lastSeq}`)'''},
    {"text": "Show staleness in the UI: a connection indicator and a last-updated timestamp, so a silent failure is visible to a user rather than only to a metric.",
     "code": r'''setState({connected: false, staleSince: Date.now()})'''},
   ],
   "done": ["Requests per minute drop by an order of magnitude", "A killed connection recovers without a page reload", "The UI shows disconnected state instead of freezing on old data"],
   "learn": "Most of the work is the failure path, not the happy path. The connection dropping is not an edge case, it is the normal operation of the feature."},
  {"title": "Build a fan-out server with a broker",
   "brief": "Run two WebSocket server instances behind a load balancer, put a broker between the producers and the servers, and prove that a message published on one instance reaches a client on the other.",
   "time": "Two days",
   "stack": "Redis pub/sub or NATS, two server processes, a load balancer or a local proxy",
   "steps": [
    {"text": "Each server subscribes to the channels and forwards to its own connections. Nothing else about the servers is shared.",
     "code": r'''async for msg in broker.subscribe("prices.*"):
    hub.publish_local(msg.channel, msg.payload)'''},
    {"text": "Publish from a producer that has no idea how many servers exist.",
     "code": r'''await broker.publish("prices.AAPL", json.dumps(tick))'''},
    {"text": "Test the actual claim: connect two clients through the load balancer, publish once, and assert both receive it.",
     "code": r'''assert recv(a, timeout=2)["symbol"] == "AAPL"
assert recv(b, timeout=2)["symbol"] == "AAPL"'''},
    {"text": "Add the operational pieces the load balancer needs: heartbeat shorter than its idle timeout, and drain on shutdown.",
     "code": r'''# ping 20s, LB idle 60s, on SIGTERM: close(1001) then wait for reconnects'''.replace("# ","# ")},
   ],
   "done": ["A single publish reaches clients on both instances", "Killing one instance reconnects its clients to the other", "Heartbeat interval is shorter than every idle timeout on the path"],
   "learn": "The broker is what turns a per-process detail into a system property. Without it, WebSocket scale is a routing problem disguised as a protocol problem."},
  {"title": "Load test the connection layer",
   "brief": "Find the number of concurrent connections one instance can hold, and what breaks first: memory, file descriptors, or the fan-out path.",
   "time": "One day",
   "stack": "A load generator such as k6 or a small asyncio client, container metrics",
   "steps": [
    {"text": "Write a client that connects, subscribes, and stays quiet, then one that also reads at a fixed rate. The quiet client measures connection cost; the reading client measures fan-out cost.",
     "code": r'''async with websockets.connect(url) as ws:
    await ws.send(json.dumps({"type": "subscribe", "channel": "prices.AAPL"}))
    async for _ in ws: pass'''},
    {"text": "Raise the file descriptor limit explicitly and record it, because it is usually the first ceiling and it looks like a network error when you hit it.",
     "code": r'''ulimit -n 65535'''.replace(" "," ")},
    {"text": "Record memory per connection at three rates, so the queue and the runtime buffers are separated in the numbers.",
     "code": r'''# idle: ~40 KB/conn   reading: ~90 KB/conn   slow consumer: policy decides'''},
    {"text": "Write the ceiling down as a capacity number with the shape that produced it, and alert at a fraction of it.",
     "code": r'''# capacity: 20k idle connections per 1 vCPU / 1 GB, at 100 msg/s fan-out'''.replace("# ","# ")},
   ],
   "done": ["A documented connection ceiling per instance with the workload shape", "The first bottleneck named: descriptors, memory or fan-out CPU", "An alert threshold below the ceiling"],
   "learn": "WebSocket capacity is not a single number. It depends on message rate, queue policy and how many slow consumers you tolerate, so the number is only useful with the shape attached."},
 ]
INTERVIEW_KINDS = ["fundamentals", "fundamentals", "system design", "practical", "debugging", "practical", "system design", "practical", "system design", "debugging"]

DIAGRAMS = {"concept": {
  "The handshake: HTTP that upgrades": {
   "svg": chain([
    {"t": "HTTP GET", "s": "Upgrade: websocket plus a Sec-WebSocket-Key", "f": "A proxy that strips the Upgrade header"},
    {"t": "101 Switching Protocols", "s": "Sec-WebSocket-Accept derived from the key", "f": "The server answers 200 and the client waits forever"},
    {"t": "Frames", "s": "Text, binary, ping, pong, close", "f": "Assuming one frame equals one message"},
    {"t": "Application protocol", "s": "Subscribe, publish, error, resume", "f": "No schema, so clients and servers drift"},
    {"t": "Close or drop", "s": "A close code, or nothing at all", "f": "No close handler, so state leaks per connection"},
   ]),
   "caption": "One HTTP request buys the connection, and after the 101 everything on the wire is frames. Meaning is entirely the application's business.",
   "steps": steps(
    ("Ask to upgrade", "The client sends an HTTP GET with the upgrade headers", "An upgrade request", "A proxy strips Upgrade and the connection never switches"),
    ("Prove the protocol", "The server derives the accept value from the client's key", "A 101 response", "The server returns 200, so the client hangs on an open request"),
    ("Switch to frames", "The same TCP connection now carries frames", "A frame stream", "Code assumes one frame is one message and breaks on large payloads"),
    ("Speak the app protocol", "Subscribe, publish, error and resume messages", "A message schema", "No schema, so client and server interpretations drift"),
    ("End it", "A close frame with a code, or a dead socket", "Cleanup of subscriptions and queues", "No close path, so per-connection state is never released"),
   ),
  },
  "Scaling: sticky sessions, fan-out and the broker": {
   "svg": chain([
    {"t": "Producer", "s": "The service that knows something changed", "f": "The producer addresses a socket directly"},
    {"t": "Broker", "s": "Redis pub/sub, NATS or Kafka per channel", "f": "No broker, so events stay on one instance"},
    {"t": "Server instances", "s": "Each subscribes and holds its own sockets", "f": "Sticky sessions used as a substitute for fan-out"},
    {"t": "Local hub", "s": "Connection to subscription mapping", "f": "The hub is treated as global state"},
    {"t": "Bounded queues", "s": "One per connection, with a drop policy", "f": "Unbounded queues, so one slow client grows memory"},
   ]),
   "caption": "Producers publish to channels, servers fan out to their own connections, and the only shared thing is the broker. Everything else is per process and must be bounded.",
   "steps": steps(
    ("Something changes", "A service publishes to a channel", "A broker message", "The producer looks up a socket, which only exists on one instance"),
    ("Fan out", "Every instance receives the message", "One delivery per instance", "No broker, so only the instance that produced it delivers"),
    ("Route locally", "The hub finds local subscribers", "A set of connections", "The hub is assumed to hold every connection in the fleet"),
    ("Queue per connection", "Each send goes through a bounded queue", "A bounded backlog", "The queue is unbounded and memory grows with a slow client"),
    ("Drop or close", "The policy decides what the slow client loses", "A drop counter or a close code", "Silent loss with no metric, so nobody knows it happened"),
   ),
  },
 }}
VIDEOS = {
  "The handshake: HTTP that upgrades": {"id": "pnj3Jbho5Ck", "title": "What is a WebSocket? How WebSockets work", "channel": "ByteMonk", "length": "5:28", "views": "393,236", "why": "The clearest short walkthrough of the upgrade handshake and what changes after the 101, which is the part people get vague about."},
  "Frames, not messages: what the wire actually carries": {"id": "j57U4-Ts_ws", "title": "WebSocket protocol: frames explained", "channel": "Code AMAUC", "length": "16:14", "views": "272", "why": "A very small channel, but it is one of the few videos that actually opens the frame header and shows opcodes and fragmentation rather than staying at the API level."},
  "Server push and the stateful connection": {"id": "gzIcGhJC8hA", "title": "WebSockets explained for backend engineers", "channel": "Hussein Nasser", "length": "20:35", "views": "116,633", "why": "Focused on what the server has to hold: connections, subscriptions and cleanup, which is the operational cost the tutorials skip."},
  "Scaling: sticky sessions, fan-out and the broker": {"id": "vXJsJ52vwAA", "title": "Scaling WebSockets to millions of connections", "channel": "Ably Realtime", "length": "14:00", "views": "63,136", "why": "Goes through the fan-out layer, load balancer timeouts and connection draining as one problem, which is how they actually arrive in production."},
  "Reconnection, heartbeats and backoff": {"id": "ddp02fXJuJc", "title": "WebSocket reconnection and heartbeat strategy", "channel": "The Desi Architect", "length": "9:20", "views": "11,398", "why": "A practical walk through backoff with jitter, ping intervals and resume points, the pieces most implementations get wrong on the first try."},
  "Backpressure and slow consumers": {"id": "Ee2OPfmcWBQ", "title": "System design: real-time messaging deep dive", "channel": "System Design Lab", "length": "3:25:42", "views": "9,799", "why": "A long session rather than a short clip, but it is where backpressure and slow consumers get real treatment. Small channel; skip to the messaging section if time is short."},
  "WebSockets against SSE, long polling and HTTP/2": {"id": "ASF6snvxZUE", "title": "WebSockets vs SSE vs long polling", "channel": "Code with Lucian", "length": "11:34", "views": "5,284", "why": "The comparison is the point: direction of traffic, reconnection, and what each one costs in server state. Small channel, clear tradeoff table."},
  "Security: origin, auth and per-message authorization": {"id": "T776x_LkuSE", "title": "WebSocket security: authentication and authorization", "channel": "Arpan Pathak", "length": "15:56", "views": "2,822", "why": "Covers cross-site WebSocket hijacking and why the handshake cookie is not enough, which is the failure that shows up in real audits. Small channel."},
}
