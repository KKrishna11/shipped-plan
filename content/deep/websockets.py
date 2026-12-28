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
   "body": r"""The connection begins as an ordinary HTTP GET with Connection: Upgrade and Upgrade: websocket, plus a Sec-WebSocket-Key. The server replies 101 with a Sec-WebSocket-Accept derived from that key, which proves it understood the protocol rather than echoing a proxy's response. After the 101, the bytes on the wire are frames. This matters operationally: a WebSocket connection passes through anything that understands HTTP upgrade, needs the same TLS and hostname as the page, and cannot carry custom headers on each message because there are no more messages, only frames. Operationally that means three things: the connection needs the same TLS and hostname as the page, it passes through anything that understands an HTTP upgrade, and it cannot carry a custom header per message because after the 101 there are no more messages, only frames. The mistake people make is trying to add an Authorization header to each frame as if it were a request, which is a sign the protocol needed designing rather than the transport extending.""",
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
   "body": r"""A WebSocket frame has a fin bit, an opcode, a length and a payload. A message may span several frames, which is what fragmentation is for, and control frames (ping, pong, close) can be interleaved. The protocol gives you no message semantics beyond that: no correlation id, no reply-to, no schema, no error channel. Libraries give you a message callback and it is easy to forget that a large message arrives as fragments, that a ping may arrive in the middle of one, and that a close frame carries a code you should read. Every application protocol on top of WebSockets is something you designed, even when you did not notice designing it. The practical consequence is that your code owns the reassembly, the ordering of a fragmented message and the meaning of a close code, and a library that hands you a message callback is hiding all three. The mistake people make is assuming one frame is one logical message, which holds until a payload grows past the buffer size and arrives in pieces that the handler parses separately.""",
   "code": r'''# the frame header: fin(1) rsv(3) opcode(4) mask(1) len(7) [extended len] [mask key] [payload]
# opcodes: 0x0 continuation, 0x1 text, 0x2 binary, 0x8 close, 0x9 ping, 0xA pong
import json


def on_message(ws, message):
    msg = json.loads(message)
    if msg.get("type") == "subscribe":
        ws.subscriptions.add(msg["channel"])''',
   "lang": "python"},
  {"name": "Server push and the stateful connection",
   "body": r"""The reason to use WebSockets is that the server can send without being asked, which means the server holds a mapping from connection to subscriber. That mapping is real state with a lifetime: it exists from the handshake until the close frame or the socket dies, and it must be cleaned up either way. In a request-response service the state is in the database and the server is interchangeable. Here the server knows who is connected to it, and that knowledge is not shared with its peers unless you share it. Most WebSocket incidents come from treating this state as if it were stateless. The state has a lifetime that starts at the handshake and ends at the close frame or at the socket dying, and both endings need the same cleanup or the registry leaks connections that no longer exist. The mistake people make is treating the hub as if it were stateless, so a restart loses every subscription and a client that stays connected receives nothing until it reconnects, which looks like a client bug and is a server one.""",
   "code": r'''from collections import defaultdict


class Conn:
    """One open socket. send() is the only thing the hub needs from it."""
    def __init__(self, ws):
        self.ws = ws
        self.channels = set()
    async def send(self, payload):
        await self.ws.send_str(payload)


class Hub:
    def __init__(self):
        self.by_channel = defaultdict(set)

    def join(self, conn, channel):
        self.by_channel[channel].add(conn)
        conn.channels.add(channel)

    def leave(self, conn):
        for channel in conn.channels:
            self.by_channel[channel].discard(conn)
        conn.channels.clear()

    async def publish(self, channel, payload):
        for conn in list(self.by_channel[channel]):
            try:
                await conn.send(payload)
            except ConnectionResetError:
                self.leave(conn)     # a dead conn is removed where the write fails''',
   "lang": "python"},
  {"name": "Scaling: sticky sessions, fan-out and the broker",
   "body": r"""One server holds one set of connections, so a client on server A cannot receive a message produced on server B. The fix is a publish-subscribe layer between the producers and the servers: each server subscribes to a channel and forwards frames to its own connections. Redis pub/sub, NATS, Kafka and Postgres LISTEN/NOTIFY all get used, with different durability. Sticky sessions are the other half: a client that reconnects must land somewhere it can resume, or at least land somewhere that will tell it what it missed. Load balancers need idle timeouts longer than the heartbeat interval, and connection draining on deploy, or every deploy drops every client at once. The shape that works is a publish-subscribe layer between the producers and the socket servers, each server forwarding only to its own connections, with a load balancer whose idle timeout is longer than the heartbeat and a drain on deploy. The mistake people make is sticky sessions as the only answer, which keeps one client on one server but does nothing for a message produced on a different one.""",
   "code": r'''# each server forwards broker messages to its own sockets
async def broker_loop(server_id, broker, hub):
    async for msg in broker.subscribe("prices.*"):
        hub.publish(msg.channel, msg.payload)   # local connections only

# the producer does not know or care which server holds the subscriber
await broker.publish(f"prices.{symbol}", json.dumps(tick))''',
   "lang": "python"},
  {"name": "Reconnection, heartbeats and backoff",
   "body": r"""A WebSocket connection will drop: laptops sleep, phones change network, load balancers recycle, deploys restart the server. The client must assume it will drop and reconnect, with exponential backoff and jitter so that a server restart does not bring ten thousand clients back in the same second. The server must notice dead connections, because a socket whose peer vanished looks open until something is written to it; that is what ping and pong are for. And the application must decide what happens to the messages in between: a resumable cursor, a sequence number with a replay, or an explicit refetch on reconnect. Without that decision you get a client that reconnects and silently shows stale data. The client needs backoff with jitter and a resume point, the server needs a heartbeat that removes sockets that stopped answering, and the application needs a decision about the gap between them. The mistake people make is a fixed reconnect delay, because a server restart then brings every client back in the same second and the reconnect storm takes the new instances down as they come up.""",
   "code": r'''// client: a heartbeat the app can see, backoff with jitter, and a resume point
let attempt = 0;
let lastSeq = 0;
let beat = null;

function connect() {
  const sock = new WebSocket(`wss://api.example.com/ws?since=${lastSeq}`);
  sock.onopen = () => {
    attempt = 0;
    beat = setInterval(() => {
      if (sock.readyState === WebSocket.OPEN) sock.send(JSON.stringify({ type: "ping" }));
    }, 20000);
  };
  sock.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "pong") return;          // the app-level heartbeat answer
    lastSeq = msg.seq;
    render(msg);
  };
  sock.onclose = () => {
    clearInterval(beat);
    const ceiling = Math.min(30000, 500 * 2 ** attempt++);
    setTimeout(connect, ceiling * (0.5 + Math.random()));
  };
}

connect();''',
   "lang": "js"},
  {"name": "Backpressure and slow consumers",
   "body": r"""A socket has a send buffer. When the client cannot read fast enough, the buffer fills, and the server's write either blocks or queues in memory. A fan-out to ten thousand connections where one client is on a train with bad signal is a memory leak with a deadline. The tools are a bounded per-connection queue, a policy for what to drop (oldest tick, or coalesce to the latest value), and a way to slow the producer, which for a market data feed usually means dropping intermediate values rather than buffering them. Closing a hopelessly slow consumer with a specific code is better than an unbounded queue that eventually takes the process down. The tools are a bounded per-connection queue, a policy for what a slow consumer loses (the oldest tick, or every value except the latest) and a metric that counts the drops, because a queue without a drop counter is a leak with a schedule. The mistake people make is an unbounded queue in the belief that nothing is lost, when the loss just moves to the process's memory and arrives as an out-of-memory kill.""",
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
   "body": r"""The choice is about direction and about infrastructure. Server-Sent Events is a single HTTP response that streams text events: one direction, automatic reconnection with Last-Event-ID built into the browser, and it works through every proxy that does not buffer. Long polling is the fallback that always works and costs a round trip per message. WebSockets are the right answer when the client also sends continuously, and they are the wrong answer when you only need push, because you pay the stateful connection for nothing. HTTP/2 with streaming gives multiplexed server push over one connection without a special protocol, which is often enough for internal tools. A useful rule: if you would otherwise poll, try SSE first; if the client talks back at a high rate, use WebSockets. The rule that settles most cases: if the client only receives, use SSE and keep the stateless server; if the client also sends at a high rate, use a socket and accept the state you now own. The mistake people make is choosing WebSockets for a notification feed, then rebuilding reconnection, resume and fan-out by hand, all of which the browser already does for an event stream.""",
   "code": r'''# SSE: one response, events forever, browser reconnects for you
@app.get("/events")
async def events(request: Request):
    async def gen():
        async for e in bus.subscribe("prices"):
            yield f"id: {e.seq}\ndata: {json.dumps(e.payload)}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")''',
   "lang": "python"},
  {"name": "Security: origin, auth and per-message authorization",
   "body": r"""The browser does not apply the same-origin policy to WebSockets, so any page can open a connection to your endpoint and the server sees no Origin restriction unless it checks. Cookies are sent on the handshake, which makes cross-site WebSocket hijacking possible when the server trusts the cookie alone. Authenticate on the handshake (a ticket in the query string, a cookie plus an Origin check, or a subprotocol token), and then authorize every message, because the connection outlives the token that opened it. A connection that stays open for eight hours with the permissions it had at minute one is a privilege escalation waiting for a role change. Also cap message size, rate limit per connection, and never trust a channel name from the client without checking the subscriber may see it. That means an Origin allowlist, a short-lived single-use ticket for the handshake, an authorization check on every subscription and every message, a size cap and a rate limit per connection. The mistake people make is treating the cookie that opened the connection as the permission for everything the connection does afterwards, which is exactly the gap a role change or a revocation needs to close.""",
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
  {"name": "The message protocol: an envelope with a type and an id",
   "body": """Once the connection is open, every message is a protocol you designed, whether or not you noticed designing it. The envelope is the decision that saves the project: a type, an id, a reply-to for answers, a payload and a version. A type lets the client dispatch instead of guessing. An id lets the client acknowledge and lets the server drop a duplicate. A reply-to gives you request and response over a socket, which is what you need the first time a feature has to ask a question and wait. Leave it out and that first feature becomes a special case, then a second one, and the client ends up parsing strings. Version the envelope too, because the moment you deploy a new client while an old one is still connected you are running two protocols on one socket.""",
   "code": r'''// client: one envelope for everything, and a pending map for the answers
const pending = new Map();
let nextId = 1;
const sock = new WebSocket("wss://api.example.com/ws");

function send(type, payload) {
  const id = String(nextId++);
  sock.send(JSON.stringify({ v: 1, type, id, payload }));
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => { pending.delete(id); reject(new Error("timeout")); }, 5000);
    pending.set(id, { resolve, timer });
  });
}

sock.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  if (msg.reply_to && pending.has(msg.reply_to)) {
    const { resolve, timer } = pending.get(msg.reply_to);
    clearTimeout(timer);
    pending.delete(msg.reply_to);
    resolve(msg.payload);
  }
};''',
   "lang": "js"},
  {"name": "Ordering, acknowledgement and the delivery you actually get",
   "body": """While the connection is open, a WebSocket delivers bytes in order on that connection, and after it closes it delivers nothing. There is no acknowledgement, no replay and no exactly-once: if the process dies between reading a message and writing its effect, the message is gone, and if the client resends it you may apply it twice. So the application supplies the guarantees it needs. A sequence number per channel lets a reconnecting client ask for everything after the last message it applied. An ack lets the server release a message it queued. An idempotency key on anything with an effect makes a resend an update rather than a duplicate. The sentence to keep is: the socket gives you ordering, and you build the rest. Ordering also stops at the broker in a fan-out, so the producer assigns the sequence number, not each server.""",
   "code": r'''import itertools, json


class Channel:
    def __init__(self, name):
        self.name = name
        self.counter = itertools.count(1)
        self.buffer = {}          # seq -> payload, kept until the client acks it
        self.last_acked = 0

    def publish(self, payload):
        seq = next(self.counter)
        self.buffer[seq] = payload
        return json.dumps({"channel": self.name, "seq": seq, "payload": payload})

    def ack(self, seq):
        for old in [s for s in self.buffer if s <= seq]:
            del self.buffer[old]
        self.last_acked = max(self.last_acked, seq)

    def replay_from(self, seq):
        return [self.buffer[s] for s in sorted(self.buffer) if s > seq]''',
   "lang": "python"},
  {"name": "Deploying: draining, idle timeouts and the load balancer",
   "body": """A socket lives longer than any timeout written for request-response traffic, so everything in front of it has to be told. An idle timeout shorter than your heartbeat interval closes connections you believe are healthy. A deploy that kills the process drops every client in the same second, and without jitter they all come back in the same second too. That is why you drain: stop accepting new connections, send a close frame with a code that means go away and come back, then let the old instance finish while clients reconnect elsewhere. Check three numbers before the first real deploy: the load balancer idle timeout, the heartbeat interval, which must be shorter, and the drain window, which must be longer than the client's backoff.""",
   "code": r'''import asyncio, signal


async def drain(server, hub, seconds=30):
    """Stop accepting, tell clients to reconnect, then close what is left."""
    server.close()                                    # no new handshakes
    for conn in list(hub.connections):
        await conn.send('{"type": "reconnect", "reason": "deploy"}')
        await conn.close(code=1012)                   # 1012 = service restart
    await asyncio.wait_for(server.wait_closed(), timeout=seconds)


async def main():
    hub = Hub()
    server = await start_server(hub)
    loop = asyncio.get_running_loop()
    stop = loop.create_future()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set_result, None)
    await stop
    await drain(server, hub)''',
   "lang": "python"},
  {"name": "Testing a socket, and how to break it on purpose",
   "body": """A WebSocket feature is stateful and time dependent, so the tests are shaped differently from HTTP ones. Test the protocol handlers as functions with a fake connection, which covers dispatch and validation without a socket. Test the reconnect path by closing the connection from the server side and asserting the client comes back with the right cursor. Test the fan-out with several real connections in one process, which is cheap because a socket to localhost is not a browser. Then break it deliberately: kill the server mid-message, add latency and loss with tc netem, and open a few hundred connections on one instance to see where the descriptors or the memory go. In the browser the network panel shows frames, which is how you tell the server never sent it from the client never handled it.""",
   "code": r'''import asyncio, json, websockets


async def test_resumes_after_drop():
    base = "ws://127.0.0.1:8000/ws?channel=prices"
    async with websockets.connect(base) as ws:
        first = json.loads(await ws.recv())
        assert first["seq"] == 1

    # the connection is closed here; a reconnecting client asks for what it missed
    async with websockets.connect(base + "&since=1") as ws:
        replay = json.loads(await ws.recv())
        assert replay["seq"] == 2''',
   "lang": "python"},
  {"name": "Text, binary and the compression question",
   "body": """A text frame carries UTF-8 and a binary frame carries bytes, and the choice is about cost, not style. JSON in a text frame is readable in the network panel and pays for it on every message: repeated field names, numbers as strings, no schema. On a feed of ten thousand messages a second that is the difference between a comfortable link and a saturated one, which is why binary encodings show up in market data and games. permessage-deflate compresses at the protocol level and costs CPU per message and memory per connection, so it helps on large repetitive payloads and hurts on small frequent ones. Measure before choosing, and keep JSON for control messages even when the data plane is binary, because the control path is where you want to read the bytes.""",
   "code": r'''// one tick as 20 bytes instead of a JSON object per message
const buf = new ArrayBuffer(20);
const view = new DataView(buf);
view.setUint32(0, symbolId, true);        // little endian
view.setFloat64(4, price, true);
view.setFloat64(12, tsMillis, true);
sock.send(buf);                           // binary frame, opcode 0x2

sock.binaryType = "arraybuffer";
sock.onmessage = (event) => {
  const v = new DataView(event.data);
  render(v.getUint32(0, true), v.getFloat64(4, true), v.getFloat64(12, true));
};''',
   "lang": "js"},
  {"name": "The client's half: bufferedAmount, close codes and readyState",
   "body": """The browser API gives the application one backpressure signal, bufferedAmount: how many bytes are queued on a socket that is not draining. Ignore it and a client on a slow link grows that buffer in the tab's memory, which on a phone ends with the tab killed rather than an error. The rest of the client contract is small and worth knowing. readyState is connecting, open, closing or closed. Close codes say why: 1000 normal, 1001 going away, 1006 abnormal with no frame received, 1012 service restart. onclose always fires, including when the handshake failed, and it fires after the socket is already dead, so nothing can be sent from it. The mistake is sending on every render without checking either, which throws in the console and quietly drops the message.""",
   "code": r'''function sendSafely(sock, payload, limit = 1_000_000) {
  if (sock.readyState !== WebSocket.OPEN) return false;
  if (sock.bufferedAmount > limit) return false;     // the link is behind us
  sock.send(payload);
  return true;
}

sock.onclose = (event) => {
  if (event.code === 1000) return;                   // we closed it on purpose
  if (event.code === 1006) console.warn("dropped with no close frame");
  scheduleReconnect(event.code === 1012 ? 0 : 500);   // 1012: the server is restarting
};''',
   "lang": "js"},
  {"name": "Capacity: what one host can hold",
   "body": """Every connection costs a file descriptor, a socket buffer pair, a TLS record buffer and your own per-connection state, and in most stacks the last one is the largest. So the number to know is not a headline figure, it is memory per connection in your runtime: kilobytes in a compact server, tens of kilobytes with a framework that keeps a task and a queue per connection. The work is then ordinary: raise the descriptor limit for the service rather than for the shell that starts it, size the buffers, run one process per core, and measure with a load tool that opens real connections instead of estimating. A host that dies at eight thousand connections when you planned for fifty thousand usually died from memory per connection, not from CPU.""",
   "code": r'''# what the process may open, and what it has open now
ulimit -n
ls /proc/$(pgrep -f "uvicorn app:app" | head -1)/fd | wc -l

# raise it for the service, not for the shell that happens to start it
sudo tee /etc/security/limits.d/websockets.conf >/dev/null <<'CONF'
appuser soft nofile 200000
appuser hard nofile 200000
CONF

# open real connections and watch memory per connection
k6 run --vus 5000 --duration 2m ws_load_test.js
ps -o rss= -p $(pgrep -f "uvicorn app:app" | head -1)''',
   "lang": "bash"},
  {"name": "Presence, rooms and who is actually online",
   "body": """Presence looks trivial and is not. Online is a guess: a connection exists, but the person may have walked away, and a socket that died without a close frame looks alive until the heartbeat fails. So presence is derived from the connection registry plus a heartbeat with a short expiry, and it is eventually consistent by nature. Two servers can disagree for a few seconds, and no product decision should depend on the exact instant. Rooms are the same registry with a key: a channel, a document, a conversation. Authorize the join and not only the connection, because a client that can name a room will try to join it. Then publish join and leave through the broker, or the other instances never learn that someone arrived.""",
   "code": r'''import time
from collections import defaultdict


class Presence:
    def __init__(self, ttl=45):
        self.ttl = ttl
        self.rooms = defaultdict(dict)      # room -> user_id -> last_seen

    def join(self, room, user_id):
        self.rooms[room][user_id] = time.time()

    def touch(self, room, user_id):
        if user_id in self.rooms[room]:
            self.rooms[room][user_id] = time.time()

    def leave(self, room, user_id):
        self.rooms[room].pop(user_id, None)

    def online(self, room):
        cutoff = time.time() - self.ttl
        return [u for u, seen in self.rooms[room].items() if seen >= cutoff]''',
   "lang": "python"},
 
  {"name": "Observability: the numbers a socket server owes you",
   "body": r"""A socket server has no request log to read, so the metrics are the only account of what happened. The set worth having: open connections by instance, connection churn (opens and closes per minute, with close codes), messages in and out per second, the per-connection queue depth and the drop count, the p95 time from publish to send, and the number of subscriptions per channel. Those answer the questions that actually arrive: is the fleet balanced, is something reconnecting in a loop, is one channel fanning out to everything, and is a slow consumer being dropped rather than buffered.""",
   "code": r'''import time


class Metrics:
    def __init__(self):
        self.connections = 0
        self.opens = 0
        self.closes = {}
        self.sent = 0
        self.dropped = 0
        self.queue_depth_max = 0
        self.publish_latency = []          # seconds, publish -> send

    def snapshot(self):
        latency = sorted(self.publish_latency)[-100:]
        p95 = latency[int(len(latency) * 0.95)] if latency else 0.0
        return {
            "connections": self.connections,
            "opens": self.opens,
            "closes_by_code": dict(self.closes),
            "messages_sent": self.sent,
            "dropped_slow_consumers": self.dropped,
            "queue_depth_max": self.queue_depth_max,
            "publish_to_send_p95_ms": round(p95 * 1000, 1),
        }

    def on_close(self, code):
        self.connections -= 1
        self.closes[code] = self.closes.get(code, 0) + 1

    def on_send(self, published_at):
        self.sent += 1
        self.publish_latency.append(time.monotonic() - published_at)
        if len(self.publish_latency) > 1000:
            self.publish_latency = self.publish_latency[-500:]''',
   "lang": "js"},
  {"name": "QUIC and WebTransport: what replaces the socket next",
   "body": r"""A WebSocket runs over TCP, so a lost packet stalls every later message until it is retransmitted, which is exactly the wrong behaviour for a price tick or a position update. QUIC moves the transport to userspace over UDP, with streams that are independent of each other and no head-of-line blocking between them, and WebTransport exposes that to the browser: several streams on one connection, plus unreliable datagrams for the messages where the newest value matters more than the lost one. The costs are operational: UDP has to be allowed through every firewall on the path, the tooling and the load balancers are younger, and the fallback to a WebSocket still has to exist. Use it when latency under loss is the product, not because it is newer.""",
   "code": r'''// browser side: one connection, independent streams, and datagrams for ticks
const transport = new WebTransport('https://api.example.com:4433/prices');
await transport.ready;

// a reliable stream for control messages, which must not be lost
const control = await transport.createBidirectionalStream();
const writer = control.writable.getWriter();
await writer.write(new TextEncoder().encode(JSON.stringify({ type: 'subscribe', channel: 'prices' })));

// datagrams for the values where only the latest one matters
const tickWriter = transport.datagrams.writable.getWriter();
await tickWriter.write(new TextEncoder().encode(JSON.stringify({ symbol: 'ACME', price: 412.5 })));

transport.closed.then(() => console.log('transport closed, reconnect with backoff'));''',
   "lang": "js"},],
 "worked": [
  {"title": "Fan out a price feed to forty thousand connections",
   "problem": "A market data dashboard opens a WebSocket per tab. One process holds the sockets and also receives the feed, and as the connection count grew the process started losing sockets during busy periods and holding gigabytes of queued ticks.",
   "steps": [
    {"text": "Separate the two jobs. The feed consumer reads the market feed and publishes to a broker; the WebSocket servers subscribe and fan out to their own sockets. Now a slow server cannot slow the feed.",
     "code": r'''import json

# consumer: one process, no sockets. feed and broker are handed in.
async def consume(feed, broker):
    async for tick in feed:
        await broker.publish(f"prices.{tick.symbol}", json.dumps(tick.payload))

# server: many processes, each with its own sockets
async def fanout(broker, hub):
    async for msg in broker.subscribe("prices.*"):
        await hub.publish(msg.channel, msg.payload)'''},
    {"text": "Coalesce per connection instead of buffering. A tick that has been superseded is worthless, so keep the latest value per symbol and drop the rest.",
     "code": r'''import asyncio


class Conn:
    """Keeps only the newest payload per symbol, so a slow client cannot queue ticks."""
    def __init__(self):
        self.latest = {}
        self.dirty = asyncio.Event()

    def offer(self, symbol, payload):
        self.latest[symbol] = payload        # last writer wins, bounded by symbol count
        self.dirty.set()

    def drain(self):
        batch, self.latest = self.latest, {}
        self.dirty.clear()
        return batch'''},
    {"text": "Add a heartbeat and a load balancer idle timeout longer than it, so dead sockets are reaped by the server and not only by the proxy.",
     "code": r'''# ping every 20s, LB idle timeout 60s, close on two missed pongs'''.replace("# ","# ")},
   ],
   "final": "Memory per connection became bounded by the number of symbols rather than the tick rate, and the servers stopped losing sockets under load. The feed consumer scaled independently, which was the point."},
  {"title": "Make reconnects resume instead of refetch",
   "problem": "Clients reconnect after a deploy and rebuild their view from scratch, which is a burst of REST calls on every deploy and a visible gap in the chart. The server already assigns a sequence number to each published message.",
   "steps": [
    {"text": "Keep a short ring buffer per channel, keyed by sequence, long enough to cover a normal deploy. This is not a durable log; it is a resume window.",
     "code": r'''from collections import deque


class Ring:
    """The last N messages on a channel, so a reconnect can be replayed."""
    def __init__(self, size=5000):
        self.buf = deque(maxlen=size)
        self.size = size

    def since(self, seq):
        return [m for m in self.buf if m.seq > seq]'''},
    {"text": "Accept a since parameter on the handshake, replay what the buffer has, and tell the client explicitly when it has fallen behind so it refetches rather than silently missing data.",
     "code": r'''async def handshake(ws, since, ring):
    gap = ring.since(since)
    if since and (not gap or gap[0].seq != since + 1):
        await ws.send_json({"type": "resync", "reason": "buffer_missed"})
        return
    for m in gap:
        await ws.send_json({"type": "message", "seq": m.seq, "payload": m.payload})'''},
    {"text": "On the client, treat resync as a normal path: refetch the snapshot, then continue from the new sequence. A reconnect that resumes and a reconnect that resyncs should both be tested.",
     "code": r'''const state = { lastSeq: 0 };

function render(payload) {
  document.getElementById("prices").textContent = JSON.stringify(payload);
}

async function refetchSnapshot() {
  const res = await fetch("/api/prices/snapshot");
  return res.json();
}

sock.onmessage = (event) => {
  const m = JSON.parse(event.data);
  if (m.type === "resync") {
    refetchSnapshot().then((snap) => { state.lastSeq = snap.seq; render(snap.body); });
    return;
  }
  state.lastSeq = m.seq;
  render(m.payload);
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
  {"q": "How would you design the message protocol on top of a socket?",
   "a": "As an envelope: a version, a type, an id, a reply-to for answers, and a payload. The type gives dispatch, the id gives acknowledgement and deduplication, and the reply-to turns a socket into something that can do request and response. I would version it on day one, because a deploy leaves old clients connected, and I would keep one envelope for control and data so there is only one parser to harden."},
  {"q": "What delivery guarantees does a WebSocket give you, and what do you add?",
   "a": "Ordering on one connection while it is open, and nothing after it closes. No ack, no replay, no exactly-once. I add a per-channel sequence number assigned by the producer so a reconnecting client can ask for what it missed, an ack so the server can release queued messages, and an idempotency key on anything with a side effect so a resend is an update rather than a duplicate."},
  {"q": "How do you test a WebSocket feature?",
   "a": "Three layers. Handlers as plain functions with a fake connection, so the protocol logic is tested without a socket. A reconnect test that closes the connection server side and asserts the client resumes from the right cursor. A fan-out test with several real localhost connections. Then break it on purpose with tc netem for latency and loss, and a few hundred connections to see where memory goes."},
  {"q": "When would you send binary frames instead of JSON text?",
   "a": "When the message rate or the payload size makes the overhead of JSON the cost that matters: repeated field names, numbers as strings, parse time on every message. Binary encodings like protobuf or a packed struct cut all three. I would keep JSON for control messages, where being able to read the bytes in the network panel is worth more than the bytes saved, and measure both before switching the data plane."},
  {"q": "What does bufferedAmount tell you, and what do you do with it?",
   "a": "It is the bytes queued on the socket that the peer has not drained yet, which is the only backpressure signal the browser gives you. I check it before sending: if it is over a threshold I drop the update, coalesce it into the next one, or slow the producer, rather than queue it in the tab. On a phone the alternative is a killed tab with no error, which is much harder to diagnose than a dropped frame."},
  {"q": "How many connections can one host hold, and what limits it?",
   "a": "Memory per connection in my stack, and the file descriptor limit. Descriptors and buffers are small; a framework that keeps a task and a queue per connection is where tens of kilobytes each come from. So I raise the descriptor limit for the service, keep the per-connection state small, run one process per core, and measure with a load tool that opens real connections rather than estimating from a benchmark."},
  {"q": "How do you implement presence, and why is it approximate?",
   "a": "A registry of room to user with a last-seen time, updated by the heartbeat, and a short expiry so a connection that died without a close frame disappears on its own. It is approximate because two instances can disagree for a few seconds and a person who is connected may not be looking. Join and leave go through the broker so every instance knows, and the UI says last seen rather than claiming certainty."},
  {"q": "A client reports that messages stop arriving but the connection still shows as open. What do you look at?",
   "a": "Whether the connection is really alive or half open: if the heartbeat interval is longer than a proxy's idle timeout, the path closed it and neither side noticed. Then whether the client stopped draining, which shows as a growing bufferedAmount. Then whether the client is still subscribed, since a reconnect without resubscribing leaves an open socket receiving nothing."},
 
  {"q": "What do you monitor on a WebSocket service?",
   "a": r"""Open connections by instance, connection churn with close codes, messages in and out per second, per-connection queue depth and the drop count, publish-to-send p95, and subscriptions per channel. Those answer whether the fleet is balanced, whether something is reconnecting in a loop, whether one channel is fanning out to everything, and whether slow consumers are being dropped rather than buffered."""},
  {"q": "What does WebTransport give you that a WebSocket does not?",
   "a": r"""Independent streams over QUIC, so a lost packet does not stall every later message, and unreliable datagrams for updates where the newest value matters more than the lost one. The costs are operational: UDP has to be allowed on the path, the load balancers and tooling are younger, and a WebSocket fallback still has to exist. I would use it when latency under loss is the product."""},],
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
INTERVIEW_KINDS = ['fundamentals', 'fundamentals', 'system design', 'fundamentals', 'fundamentals', 'system design', 'fundamentals', 'practical', 'system design', 'debugging', 'system design', 'fundamentals', 'practical', 'practical', 'practical', 'practical', 'system design', 'debugging', 'practical', 'fundamentals']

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


# What kind of question each interview item is, in order, so this page does not
# depend on the shared kinds file for its own questions.
KINDS = [
 "fundamentals", "fundamentals", "system design", "fundamentals", "fundamentals",
 "system design", "fundamentals", "practical", "system design", "debugging",
 "system design", "fundamentals", "practical", "practical", "practical",
 "practical", "system design", "debugging",
]
