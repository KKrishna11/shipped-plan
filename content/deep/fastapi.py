# -*- coding: utf-8 -*-
"""Deep page: FastAPI."""

PAGE = {
    'title': 'FastAPI',
    'standfirst': 'FastAPI is the Python framework you reach for when an API has to be typed, documented and fast enough without writing any of that twice. Its whole design is one idea: declare the shape once, and get validation, serialisation and an OpenAPI document out of the same declaration.',
    'what': {
        'plain': 'FastAPI is an ASGI web framework built on Starlette for the HTTP parts and Pydantic for the data parts. You write a function per endpoint, annotate its parameters and its return type, and the framework reads those annotations to parse the request, validate it, document it and serialise the response. It runs on any ASGI server, which in practice means uvicorn or gunicorn with uvicorn workers.',
        'picture': 'An internal scoring service: a POST takes a customer id and a list of transactions, validates them against a Pydantic model, loads a model that was warmed once at startup, computes a score, and returns a typed response. The same code produces the OpenAPI document that the data team generates a client from, so the schema cannot drift from the implementation.',
        'aside': 'The annotation is the contract. That is the difference from Flask, where the request is a dictionary you validate by hand and the documentation is a separate file that goes stale. If you take one habit from this page, take that one.',
    },
    'why': {
        'problem': 'FastAPI is now the default for Python APIs in job listings, and the interview questions are specific: how validation works, what happens when you write a blocking call in an async endpoint, and how dependency injection differs from importing a global. Those three questions separate someone who has used it from someone who has read about it.',
        'before': 'Before Pydantic, a Python API validated by hand: `if "amount" not in body`, `float(body["amount"])`, a try/except that returns a 400 with a prose message. The schema lived in a wiki, the client was written from a screenshot of a response, and the two drifted the first week.',
        'aside': 'Learn FastAPI after you can write a plain ASGI app, or at least understand what Starlette does. The magic is thin, and knowing where it ends is what lets you debug a request that returns 422 for a reason the docs do not explain.',
    },
    'concepts': [
        {'name': 'The app, ASGI, and what uvicorn actually runs',
         'body': 'An ASGI application is a callable that takes a scope, a receive and a send. FastAPI builds one and hands it to the server. That matters because everything about concurrency follows from it: one process handles many requests concurrently only while each of them is awaiting, so a synchronous call inside an async endpoint blocks every other request in that worker. In production you run several worker processes behind a proxy, each with its own memory and its own copy of anything you loaded at startup.',
         'code': '''# app/main.py
from fastapi import FastAPI

app = FastAPI(title="Orders API", version="1.0.0")

@app.get("/health")
async def health():
    return {"ok": True}

# production: several processes, proxy headers honoured
# uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4 --proxy-headers''', 'lang': 'python'},
        {'name': 'Path operations, response models and status codes',
         'body': 'A path operation is a decorator plus a function. The decorator declares the method, the path and the response status; the annotations declare the inputs and the output. A `response_model` is not decoration: it filters the response to the declared fields, which is how a database row stops leaking a password hash. Status codes belong on the decorator or on the returned `Response`, and the difference between 200 and 201 is the difference between a client that retries and one that does not.',
         'code': '''from fastapi import APIRouter, status
from pydantic import BaseModel

router = APIRouter(prefix="/orders", tags=["orders"])

class OrderIn(BaseModel):
    sku: str
    qty: int

class OrderOut(BaseModel):
    id: int
    total: float
    status: str

class Service:
    async def create(self, body: OrderIn) -> dict:
        # a dict with a column the contract does not include
        return {"id": 1, "total": 9.5, "status": "pending", "internal_note": "fraud check"}

service = Service()

@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def create_order(body: OrderIn) -> OrderOut:
    order = await service.create(body)
    return order      # filtered to OrderOut: internal_note never reaches the client''', 'lang': 'python'},
        {'name': 'Pydantic models: validation and serialisation in one place',
         'body': 'A Pydantic model is a class whose annotations are validated at runtime. Field constraints, nested models, lists, enums and defaults all produce a 422 with a list of errors that names the field and the reason, so the client knows what to fix without reading your code. The same model serialises the response, so what you validate and what you send cannot drift. Two habits: keep separate models for input and output, because they are different contracts, and use `model_config` rather than a custom validator for anything the library already supports.',
         'code': '''from enum import Enum
from pydantic import BaseModel, EmailStr, Field

class Status(str, Enum):
    pending = "pending"
    paid = "paid"

class Item(BaseModel):
    sku: str
    qty: int = Field(ge=1)

class OrderIn(BaseModel):
    customer_email: EmailStr
    amount: float = Field(gt=0, le=500_000)
    items: list[Item] = Field(min_length=1)
    note: str | None = Field(default=None, max_length=500)

class OrderOut(BaseModel):
    id: int
    amount: float
    status: Status
    model_config = {"from_attributes": True}   # read straight from an ORM row''', 'lang': 'python'},
        {'name': 'Dependency injection: Depends, sub-dependencies and overrides',
         'body': '`Depends` declares that an endpoint needs something, and FastAPI builds it per request: a database session, the current user, a pagination object, a feature flag. Dependencies can depend on other dependencies, which is how auth becomes a tree rather than a copy-pasted header check. The reason it beats a global is testability: `app.dependency_overrides` replaces a dependency in a test without touching the endpoint, so a test can use a fake database with one line. Use a dependency for anything request-scoped; use lifespan for anything that must exist once per process.',
         'code': '''from typing import Annotated
from fastapi import APIRouter, Depends, Header, HTTPException

router = APIRouter()

class User:
    def __init__(self, id, email):
        self.id = id
        self.email = email

async def verify_token(token: str) -> User | None:
    return User(1, "a@example.com") if token == "good" else None

async def get_db():
    yield {"open": True}                    # a real app yields a Session, closed after the response

async def current_user(
    authorization: Annotated[str, Header()],
    db=Depends(get_db),
) -> User:
    user = await verify_token(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="bad_token")
    return user

@router.get("/me")
async def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email}''', 'lang': 'python'},
        {'name': 'async def versus def: the blocking trap',
         'body': 'An `async def` endpoint runs on the event loop, so anything inside it that blocks on IO without awaiting stops every other request in that worker: a `requests.get`, a synchronous database driver, `time.sleep`, a large CPU loop, a file read on a slow disk. A plain `def` endpoint is run in a threadpool, which is safe for blocking libraries but limited to a small number of threads. The rule that follows: use `async def` with async libraries, or `def` with blocking ones, and never mix a blocking call into an async endpoint. If you must, wrap it in `run_in_threadpool` and know you are spending a thread.',
         'code': '''import httpx
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

router = APIRouter()

@router.get("/slow-but-safe")
async def slow():
    async with httpx.AsyncClient() as client:          # awaits, does not block
        r = await client.get("https://api.example.com/rates", timeout=2)
    return r.json()

@router.get("/legacy")
async def legacy():
    # a synchronous client inside async code: the threadpool keeps it off the loop
    import requests
    return await run_in_threadpool(requests.get, "https://api.example.com/rates")''', 'lang': 'python'},
        {'name': 'Errors: HTTPException, handlers, and a body clients can read',
         'body': 'Raise `HTTPException` for anything the client caused, with a status code and a detail, and FastAPI turns it into the documented error shape. For anything unexpected, register an exception handler so the response is a stable JSON body with a request id rather than a stack trace. Validation errors are already handled, and their shape is worth knowing because clients branch on it: a list of errors, each with a location path and a message. One rule: do not catch an exception only to re-raise it as a 500 with the message attached, which is how internal details reach the internet.',
         'code': '''from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()
router = APIRouter()

class OrderOut(BaseModel):
    id: int

class Repo:
    async def by_id(self, db, order_id, user_id):
        return None                     # not this user's order, or not any order

repo = Repo()

async def get_db():
    yield {"open": True}

async def current_user():
    return {"id": 1}

@router.get("/{order_id}", response_model=OrderOut)
async def get_order(order_id: int, db=Depends(get_db), user=Depends(current_user)):
    order = await repo.by_id(db, order_id, user["id"])
    if not order:
        raise HTTPException(status_code=404, detail="not_found")   # do not confirm it exists
    return order

@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    request_id = getattr(request.state, "id", "")
    print("unhandled", request_id, repr(exc))          # in a real app: the logger
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "requestId": request_id},
    )''', 'lang': 'python'},
        {'name': 'Auth: the OAuth2 dependency and what it actually verifies',
         'body': 'FastAPI ships `OAuth2PasswordBearer`, which reads the bearer token and gives you the dependency pattern the docs use, but it verifies nothing by itself: you verify the token in your own dependency. That means checking the signature, the expiry and the audience, then loading the user. Put the authorisation next to the data: query with the user id in the where clause rather than fetching a row and comparing afterwards. Scopes are a list on the token and a `Security` dependency on the route, and they are coarse: a per-object check still belongs in the query.',
         'code': '''from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Security
from fastapi.security import OAuth2PasswordBearer, SecurityScopes
from pydantic import BaseModel

router = APIRouter()

class OrderIn(BaseModel):
    sku: str

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token", scopes={"orders:write": "create orders"})

def decode_jwt(token: str) -> dict:
    return {"sub": "1", "scopes": ["orders:write"]}     # signature, exp and aud checked here

async def load_user(db, subject: str) -> dict:
    return {"id": subject}

async def get_db():
    yield {"open": True}

async def user_with_scopes(
    security: SecurityScopes,
    token: Annotated[str, Security(oauth2)],
    db=Depends(get_db),
) -> dict:
    claims = decode_jwt(token)
    missing = set(security.scopes) - set(claims.get("scopes", []))
    if missing:
        raise HTTPException(status_code=403, detail="missing_scope")
    return await load_user(db, claims["sub"])

@router.post("", dependencies=[Security(user_with_scopes, scopes=["orders:write"])])
async def create_order(body: OrderIn):
    return {"sku": body.sku}''', 'lang': 'python'},
        {'name': 'Lifespan, background work, tests and the production run',
         'body': 'Four things that decide whether the service behaves outside your laptop. `lifespan` loads what must exist once per process, such as a model or a connection pool, and closes it on shutdown. `BackgroundTasks` runs work after the response is sent, which is right for an email and wrong for anything that must not be lost, because it dies with the process. `TestClient` exercises the app without a server, and dependency overrides make a fake database one line. In production, run several uvicorn workers, honour proxy headers, and give the container a shutdown grace period so in-flight requests finish.',
         'code': '''from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

class OrderIn(BaseModel):
    sku: str

class Pool:
    async def close(self):
        return None

def load_model(path):
    return {"path": path}

async def create_pool(url):
    return Pool()

async def send_receipt(order_id):
    print("receipt", order_id)

class FakeSession:
    async def create(self, body):
        return {"id": 1, "sku": body.sku}

async def get_db():
    yield FakeSession()

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = load_model("model.onnx")          # once per process
    app.state.pool = await create_pool("postgresql://app@db/app")
    yield
    await app.state.pool.close()

app = FastAPI(lifespan=lifespan)

@app.post("/orders", status_code=201)
async def create(body: OrderIn, bg: BackgroundTasks, db=Depends(get_db)):
    order = await db.create(body)
    bg.add_task(send_receipt, order["id"])              # after the response
    return order

# tests: no server, no real database
app.dependency_overrides[get_db] = lambda: FakeSession()
client = TestClient(app)
assert client.post("/orders", json={"sku": "A1"}).status_code == 201''', 'lang': 'python'},
        {'name': 'The request lifecycle, and where middleware belongs',
         'body': 'A request goes through the server, then every middleware in the order it was added, then the router, then the dependencies, then validation, then the handler, and the response unwinds back through the same stack. That order decides placement. Middleware sees the raw request: it cannot rely on a parsed body or an authenticated user, but it does cover 404s, validation errors and unhandled exceptions, which never reach a route. A dependency runs inside the route and can. So request ids, timing, CORS, compression and access logs belong in middleware, and auth, database sessions and anything a handler needs belong in dependencies. The mistake is an auth middleware that reads the body, which means consuming the stream and putting it back before the route can parse it.',
         'code': '''import time, uuid
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.id = request.headers.get("x-request-id") or uuid.uuid4().hex
    started = time.perf_counter()
    response = await call_next(request)          # router, dependencies, handler
    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["x-request-id"] = request.state.id
    response.headers["server-timing"] = "app;dur=%.1f" % elapsed_ms
    return response

# added last runs first, so CORS answers a preflight OPTIONS before anything else
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.example.com"],
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["authorization", "content-type", "idempotency-key"],
    allow_credentials=True,
    max_age=600,
)

@app.get("/orders/{order_id}")
async def get_order(order_id: int, request: Request):
    return {"id": order_id, "request_id": request.state.id}''', 'lang': 'python'},
        {'name': 'CORS is enforced by the browser, not the server',
         'body': 'CORS is a browser rule. The server only has to answer with the right headers, and a request from curl or another server ignores every one of them. A cross-origin request that uses a non-simple method, a JSON body or an `Authorization` header is preceded by an `OPTIONS` preflight that asks which methods and headers are allowed, and the browser caches the answer for `max_age` seconds. Two settings catch people out: `allow_origins` cannot be `*` while `allow_credentials` is true, because the browser rejects the wildcard when cookies are in play, and origins match exactly, scheme and port included, so `http://localhost:5173` is not `http://localhost:3000`. A 4xx on the preflight looks like a network error in the browser console and like nothing at all in the server log unless you log OPTIONS.',
         'code': r'''from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.example.com", "http://localhost:5173"],
    allow_credentials=True,                 # cookies: "*" is rejected here
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["authorization", "content-type", "idempotency-key"],
    expose_headers=["x-request-id", "retry-after"],   # readable by JavaScript
    max_age=600,
)

# what the browser asks, and what it needs back
# curl -i -X OPTIONS http://localhost:8000/orders \
#   -H 'Origin: http://localhost:5173' \
#   -H 'Access-Control-Request-Method: POST' \
#   -H 'Access-Control-Request-Headers: authorization,content-type'
#
# HTTP/1.1 200 OK
# access-control-allow-origin: http://localhost:5173
# access-control-allow-credentials: true
# access-control-allow-methods: GET, POST, PATCH, DELETE
# access-control-allow-headers: authorization,content-type,idempotency-key
# access-control-max-age: 600''', 'lang': 'bash'},
        {'name': 'Pagination and filters that stay correct while the data changes',
         'body': 'Every list endpoint gets the same four questions: how do you paginate, how do you filter, how do you sort, and what does the response look like. Offset pagination is one line and is wrong for a feed, because a row inserted while a client pages shifts everything and the client sees a duplicate or misses a row. Cursor pagination keys on a unique sort, usually `(created_at, id)`, and asks for rows after the last one seen, which needs a matching composite index. Whichever you pick, cap the page size in the annotation so a client cannot ask for a million rows, return something that says whether more exists instead of counting the table on every request, and validate the filter values so a bad status is a 422 rather than an empty list.',
         'code': '''import base64, json
from typing import Annotated
from fastapi import Depends, FastAPI, Query
from pydantic import BaseModel

app = FastAPI()

class OrderOut(BaseModel):
    id: int
    total: float
    created_at: str

class OrderPage(BaseModel):
    items: list[OrderOut]
    next_cursor: str | None

class Db:
    async def fetch(self, sql, *args):
        return []                    # the rows the real query would return

async def get_db():
    yield Db()

def encode_cursor(row: dict) -> str:
    raw = json.dumps({"created_at": row["created_at"], "id": row["id"]})
    return base64.urlsafe_b64encode(raw.encode()).decode()

def decode_cursor(cursor: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(cursor.encode()))

@app.get("/orders", response_model=OrderPage)
async def list_orders(
    db=Depends(get_db),
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[str | None, Query(pattern="^(pending|paid|refunded)$")] = None,
    cursor: str | None = None,
):
    after = decode_cursor(cursor) if cursor else None
    rows = await db.fetch(
        "select id, total, status, created_at from orders"
        " where ($1::text is null or status = $1)"
        "   and ($2::timestamptz is null or (created_at, id) < ($2, $3))"
        " order by created_at desc, id desc limit $4",
        status,
        after and after["created_at"],
        after and after["id"],
        limit + 1,
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return OrderPage(items=rows, next_cursor=encode_cursor(rows[-1]) if more else None)

# the index that turns this into a range scan instead of a sort of the whole table:
# create index orders_page_idx on orders (created_at desc, id desc);''', 'lang': 'python'},
        {'name': 'Validators, aliases and discriminated unions',
         'body': "Field constraints cover shape; validators cover rules. A `field_validator` normalises one field, a `model_validator(mode='after')` checks something that spans fields, and both must raise `ValueError` so the message becomes a 422 on that field rather than a 500. Aliases let a camelCase client talk to a snake_case model without a second class, `extra='forbid'` turns a typo into an error instead of silence, and a discriminated union picks the right model from a literal field, which is exactly the problem a webhook with five payload shapes poses. What stays out of the model is anything that needs the database: a validator cannot await, so a uniqueness rule belongs in the handler or a dependency.",
         'code': '''from datetime import datetime, timezone
from typing import Annotated, Literal
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

app = FastAPI()

class Refund(BaseModel):
    type: Literal["refund"]
    amount: float = Field(gt=0)
    reason: str

class Charge(BaseModel):
    type: Literal["charge"]
    amount: float = Field(gt=0)
    card_token: str

Event = Annotated[Refund | Charge, Field(discriminator="type")]

class BookingIn(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    starts_at: datetime = Field(alias="startsAt")
    ends_at: datetime = Field(alias="endsAt")
    guests: int = Field(ge=1, le=20)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def must_carry_offset(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("timezone offset required")
        return v.astimezone(timezone.utc)

    @model_validator(mode="after")
    def ends_after_starts(self) -> "BookingIn":
        if self.ends_at <= self.starts_at:
            raise ValueError("endsAt must be after startsAt")
        return self

@app.post("/bookings", status_code=201)
async def create_booking(body: BookingIn):
    return {"starts_at": body.starts_at, "guests": body.guests}

@app.post("/events")
async def ingest(event: Event):          # Refund or Charge, chosen by "type"
    return {"kind": event.type}''', 'lang': 'python'},
        {'name': 'Serialisation is the cost you do not see in the query plan',
         'body': 'The response model filters the payload; serialisation is the work of building it. Dumping a nested model is Python-level work per field, so a list of five thousand rows with three nested models can cost more than the query did, and a hand-built dict for a hot read path is a legitimate answer. `from_attributes=True` reads an object directly, but touching a relationship the query did not load is the N+1 you assumed the ORM was handling. `Decimal`, `datetime` and `UUID` serialise predictably; `bytes` becomes a base64 string nobody wanted; `exclude_none` is the difference between an absent field and a null one for a typed client. Measure before you optimise, but know where the time goes.',
         'code': '''from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict

class LineOut(BaseModel):
    sku: str
    qty: int

class OrderOut(BaseModel):
    id: int
    total: Decimal
    created_at: datetime
    lines: list[LineOut]
    model_config = ConfigDict(from_attributes=True)

class Line:
    def __init__(self, sku, qty):
        self.sku = sku
        self.qty = qty

class Order:
    def __init__(self, id, total, created_at, lines, internal_note):
        self.id = id
        self.total = total
        self.created_at = created_at
        self.lines = lines
        self.internal_note = internal_note      # not on OrderOut, so it never ships

order = Order(1, Decimal("42.50"), datetime(2026, 1, 5, 9, 0), [Line("A1", 2)], "fraud hold")

print(OrderOut.model_validate(order).model_dump_json())
# {"id":1,"total":"42.50","created_at":"2026-01-05T09:00:00","lines":[{"sku":"A1","qty":2}]}
#
# and for a hot list endpoint, skip the model entirely: five thousand rows through
# three nested models is more time in Python than in the database.
#   return [{"id": r.id, "total": str(r.total)} for r in rows]''', 'lang': 'python'},
        {'name': 'Streaming responses and server-sent events',
         'body': "A `StreamingResponse` takes a generator and sends each chunk as it is produced, which is how a CSV export or a model's token stream leaves the server without the whole payload in memory. Two things decide whether it survives production. The generator must not block the loop, so an `async def` generator awaiting an async cursor, not a `def` generator driving a synchronous driver. And every proxy in front must stop buffering, which means `X-Accel-Buffering: no` for nginx and no compression on that route, or the client receives the entire stream at once at the end. Server-sent events are the same shape with `text/event-stream`: a `data:` line per event and a blank line to end it, plus a heartbeat so a dead client is noticed.",
         'code': r'''import asyncio, json, time
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI()

class Db:
    async def stream(self, sql, *args):
        for i in range(3):
            yield {"id": i, "total": 10 + i, "status": "paid"}

async def get_db():
    yield Db()

@app.get("/orders/export")
async def export(db=Depends(get_db)):
    async def rows():
        yield "id,total,status\n"
        async for order in db.stream("select id, total, status from orders order by id"):
            yield "%s,%s,%s\n" % (order["id"], order["total"], order["status"])
    return StreamingResponse(
        rows(),
        media_type="text/csv",
        headers={
            "content-disposition": 'attachment; filename="orders.csv"',
            "x-accel-buffering": "no",
        },
    )

@app.get("/events")
async def events(request: Request):
    async def stream():
        while not await request.is_disconnected():
            yield "data: " + json.dumps({"ts": time.time()}) + "\n\n"
            await asyncio.sleep(15)      # heartbeat, and where a disconnect shows up
    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"cache-control": "no-cache", "x-accel-buffering": "no"},
    )''', 'lang': 'python'},
        {'name': 'WebSockets, and the fan-out that stops at the worker',
         'body': 'A WebSocket endpoint accepts, then loops on `receive_text` and `send_text`. Dependencies still run before the handshake completes, so a token is checked before `accept()` and a bad one is closed with a code rather than accepted and ignored. The part that breaks in production is fan-out. A manager holding a set of sockets only knows the sockets in its own process, so four uvicorn workers are four separate rooms and a message published on one never reaches a client on another. Every real deployment puts a broker underneath: Redis pub/sub or Postgres `LISTEN`, one subscription per worker, and each worker pushes to the sockets it owns. Heartbeats and a receive timeout are how you find the half-open connections the operating system has not noticed.',
         'code': '''import json
from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

class Rooms:
    def __init__(self):
        self.by_room: dict[str, set[WebSocket]] = {}

    def join(self, room: str, ws: WebSocket):
        self.by_room.setdefault(room, set()).add(ws)

    def leave(self, room: str, ws: WebSocket):
        self.by_room.get(room, set()).discard(ws)

    async def publish(self, room: str, message: dict):
        dead = []
        for ws in self.by_room.get(room, set()):
            try:
                await ws.send_json(message)
            except RuntimeError:
                dead.append(ws)
        for ws in dead:
            self.leave(room, ws)

rooms = Rooms()

async def current_user(ws: WebSocket) -> dict:
    token = ws.query_params.get("token", "")
    return {"id": 1, "token": token}

@app.websocket("/ws/orders/{order_id}")
async def order_feed(ws: WebSocket, order_id: int, user=Depends(current_user)):
    if not user["token"]:
        await ws.close(code=1008)          # policy violation, before accept
        return
    await ws.accept()
    room = "order:%d" % order_id
    rooms.join(room, ws)
    try:
        while True:
            await ws.receive_text()        # client pings keep the socket honest
    except WebSocketDisconnect:
        rooms.leave(room, ws)

# across workers this is not enough: each process has its own Rooms.
# publish through Redis and let every worker forward to its own sockets:
#
#   await redis.publish("orders", json.dumps({"room": room, "payload": msg}))
#
# one subscriber task per worker, started in lifespan.''', 'lang': 'python'},
        {'name': 'Uploads that do not become two copies in memory',
         'body': '`UploadFile` is a spooled temporary file: small uploads sit in memory, large ones roll over to disk, and `await file.read(chunk)` streams through it. The mistake is `await file.read()` with no argument followed by handing the bytes to the storage client, which puts the whole file in memory and then copies it again. Count bytes as they arrive to enforce a limit, because `Content-Length` is a claim the client makes and a chunked upload may not send one at all. Check the type from the first bytes rather than the header, and stream to object storage in parts so a dropped connection does not lose the transfer. Set the limit in the proxy too, so an oversized body is refused before your process sees it.',
         'code': '''import uuid
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile

app = FastAPI()
MAX_BYTES = 25 * 1024 * 1024

class Storage:
    async def begin_multipart(self, key, content_type):
        return "upload-" + uuid.uuid4().hex

    async def upload_part(self, key, upload_id, number, chunk):
        return {"part": number, "size": len(chunk)}

    async def complete_multipart(self, key, upload_id, parts):
        return key

    async def abort_multipart(self, key, upload_id):
        return None

storage = Storage()

async def current_user():
    return {"id": 1}

@app.post("/uploads", status_code=201)
async def upload(file: UploadFile = File(), user=Depends(current_user)):
    head = await file.read(512)
    if not head.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="pdf_required")
    await file.seek(0)

    total = 0
    key = "u/%s/%s" % (user["id"], uuid.uuid4().hex)
    upload_id = await storage.begin_multipart(key, content_type="application/pdf")
    parts = []
    try:
        while chunk := await file.read(1024 * 1024):     # 1 MiB at a time
            total += len(chunk)
            if total > MAX_BYTES:
                raise HTTPException(status_code=413, detail="too_large")
            parts.append(await storage.upload_part(key, upload_id, len(parts) + 1, chunk))
    except HTTPException:
        await storage.abort_multipart(key, upload_id)
        raise
    await storage.complete_multipart(key, upload_id, parts)
    return {"key": key, "bytes": total}''', 'lang': 'python'},
        {'name': 'Idempotency keys: the retry that does not double the order',
         'body': 'A client that times out on a POST cannot know whether the order exists, so it retries, and now there are two. The fix is a key the client generates and reuses on the retry. The server stores the key with the response it produced, and a replay returns that response instead of doing the work again. The unique constraint on the key is what makes it safe under concurrency, the record has to be written in the same transaction as the effect, and a second request that arrives while the first is still running gets a 409 rather than a duplicate. This is the difference between a payment team that reconciles by hand every week and one that does not.',
         'code': '''import hashlib, json
from typing import Annotated
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI()

class OrderIn(BaseModel):
    sku: str
    qty: int

class Keys:
    # stands in for the table; the real one has a unique index on key

    def __init__(self):
        self.rows = {}

    def claim(self, key, request_hash):
        row = self.rows.get(key)
        if row is None:
            self.rows[key] = {"hash": request_hash, "status": None, "body": None}
            return "claimed"
        if row["hash"] != request_hash:
            return "mismatch"
        return "done" if row["body"] is not None else "running"

    def finish(self, key, status, body):
        self.rows[key].update(status=status, body=body)

keys = Keys()

async def create_order_row(body: OrderIn) -> dict:
    return {"id": 1, "sku": body.sku, "qty": body.qty}

@app.post("/orders", status_code=201)
async def create_order(
    body: OrderIn,
    idem_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    if idem_key is None:
        raise HTTPException(status_code=400, detail="idempotency_key_required")
    request_hash = hashlib.sha256(body.model_dump_json().encode()).hexdigest()

    state = keys.claim(idem_key, request_hash)
    if state == "mismatch":
        raise HTTPException(status_code=422, detail="key_reused_with_different_body")
    if state == "running":
        raise HTTPException(status_code=409, detail="request_in_progress")
    if state == "done":
        stored = keys.rows[idem_key]
        return JSONResponse(status_code=stored["status"], content=stored["body"])

    order = await create_order_row(body)          # same transaction as the claim
    keys.finish(idem_key, 201, order)
    return JSONResponse(status_code=201, content=order)

# the durable version, in one transaction:
# insert into idempotency (key, user_id, request_hash) values ($1,$2,$3)
#   on conflict (key) do nothing returning key;''', 'lang': 'python'},
        {'name': 'Liveness, readiness, and a shutdown that drains',
         'body': 'Two endpoints answer two different questions. Liveness asks whether the process should be restarted and must not touch the database, or a slow database restarts every pod at once. Readiness asks whether this instance should receive traffic, so it checks the pool and the migrations and starts failing the moment shutdown begins, which is how a rolling deploy stops sending requests to a process that is about to exit. On SIGTERM the server stops accepting, waits for in-flight requests up to a grace period, then runs the lifespan teardown: close the pool, flush the queue, unsubscribe. The mistake is slow work inside the health handler, which turns a healthy service into a flapping one exactly when it is under load.',
         'code': '''import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Response

class Pool:
    def __init__(self):
        self.closed = False

    async def fetchval(self, sql):
        return 1

    async def close(self):
        self.closed = True

state = {"ready": False, "pool": None}

@asynccontextmanager
async def lifespan(app: FastAPI):
    state["pool"] = Pool()
    state["ready"] = True
    try:
        yield
    finally:
        state["ready"] = False                 # stop passing readiness first
        await state["pool"].close()

app = FastAPI(lifespan=lifespan)

@app.get("/healthz")                           # liveness: no dependencies
async def healthz():
    return {"ok": True}

@app.get("/readyz")                            # readiness: cheap, bounded probe
async def readyz(response: Response):
    if not state["ready"]:
        response.status_code = 503
        return {"ready": False}
    try:
        await asyncio.wait_for(state["pool"].fetchval("select 1"), timeout=0.5)
    except Exception:
        response.status_code = 503
        return {"ready": False, "db": "down"}
    return {"ready": True}

# uvicorn app.main:app --workers 4 --timeout-graceful-shutdown 20
# SIGTERM -> readiness fails -> traffic drains -> lifespan teardown closes the pool''', 'lang': 'python'},
        {'name': 'Rate limiting that is a limit, not a per-worker hope',
         'body': 'A counter in process memory is not a rate limit: four workers mean four counters and a real ceiling of four times what you configured. The counter belongs in Redis, incremented atomically with its expiry set on the first hit, keyed by API key or user id and by the window. Answer with 429, `Retry-After` and the remaining count, because a client that can read the headers backs off, and one that gets a 500 retries harder. Weight the cost per route: a search that fans out to three services is not one unit. Put a coarse limit at the proxy as well, so a flood is refused before it reaches your process, and keep the per-key limit for fairness between clients.',
         'code': '''import time
from fastapi import Depends, FastAPI, HTTPException, Request

app = FastAPI()
LIMIT_PER_MINUTE = 120

LUA = (
    "local n = redis.call('INCR', KEYS[1]) "
    "if n == 1 then redis.call('PEXPIRE', KEYS[1], ARGV[1]) end "
    "return {n, redis.call('PTTL', KEYS[1])}"
)

class FakeRedis:
    # same eval() contract as redis.asyncio, in process, so the logic runs here

    def __init__(self):
        self.data = {}

    async def eval(self, script, numkeys, key, ttl_ms):
        count, ttl = self.data.get(key, (0, 0))
        count += 1
        if count == 1:
            ttl = ttl_ms
        self.data[key] = (count, ttl)
        return [count, ttl]

redis = FakeRedis()

async def api_key(request: Request) -> str:
    return request.headers.get("x-api-key", "anonymous")

@app.get("/search")
async def search(q: str, request: Request, key: str = Depends(api_key)):
    bucket = "rl:%s:%d" % (key, int(time.time() // 60))
    used, ttl_ms = await redis.eval(LUA, 1, bucket, 60_000)
    remaining = max(0, LIMIT_PER_MINUTE - int(used))
    if int(used) > LIMIT_PER_MINUTE:
        raise HTTPException(
            status_code=429,
            detail="rate_limited",
            headers={
                "retry-after": str(max(1, int(ttl_ms) // 1000)),
                "ratelimit-limit": str(LIMIT_PER_MINUTE),
                "ratelimit-remaining": "0",
            },
        )
    return {"q": q, "remaining": remaining}''', 'lang': 'python'},
        {'name': 'BackgroundTasks is not a queue',
         'body': '`BackgroundTasks` runs a function after the response is sent, in the same process, with no retry, no persistence and no record that it ran. If the worker restarts, the work is gone and nothing noticed. That is acceptable for a cache warm or a log line and wrong for a receipt the business counts. The answer interviewers listen for: durable work goes to a queue with a message that outlives the process, a retry policy and a dead-letter path. And the message has to be published in a way a crash cannot separate from the database commit, which in practice means an outbox row written in the same transaction and a relay that publishes it after.',
         'code': '''import json
from fastapi import BackgroundTasks, Depends, FastAPI
from pydantic import BaseModel

app = FastAPI()

class OrderIn(BaseModel):
    sku: str
    qty: int

def warm_cache(order_id: int) -> None:
    print("warming", order_id)

# fine: losing this costs nothing
@app.post("/orders", status_code=201)
async def create(body: OrderIn, bg: BackgroundTasks):
    order = {"id": 1, "sku": body.sku, "qty": body.qty}
    bg.add_task(warm_cache, order["id"])
    return order

class Db:
    def __init__(self):
        self.outbox = []

    def transaction(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, sql, *args):
        if sql.startswith("insert into outbox"):
            self.outbox.append({"topic": args[0], "payload": args[1]})
        return "OK"

async def get_db():
    yield Db()

# durable: the state change and the message commit together, a relay publishes it
@app.post("/orders/paid", status_code=202)
async def mark_paid(order_id: int, db=Depends(get_db)):
    async with db.transaction():
        await db.execute("update orders set status='paid' where id=$1", order_id)
        await db.execute(
            "insert into outbox (topic, payload) values ($1, $2)",
            "order.paid",
            json.dumps({"order_id": order_id}),
        )
    return {"accepted": True}

# the relay, in its own process, so a restart does not lose the work:
#   select id, topic, payload from outbox
#    where published_at is null order by id limit 100 for update skip locked;
# publish each, set published_at, commit. retries and the dead-letter topic
# live in the consumer, not in the request.''', 'lang': 'python'},
        {'name': 'Testing an async app without a server',
         'body': '`TestClient` drives the app in process and is enough for synchronous tests. An async suite wants `httpx.AsyncClient` with `ASGITransport`, which calls the app directly with no socket and no port. Use `TestClient(app)` as a context manager when a test needs lifespan to run, because the plain form does not run it, and that is why a test that passed alone fails when the pool was never created. Override dependencies rather than monkeypatching modules, override the clock and the queue, and assert on status, body and headers instead of on internal calls. Keep one integration test against real Postgres for the SQL you wrote by hand; a fake proves the handler, not the query.',
         'code': '''import pytest
from fastapi import Depends, FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

app = FastAPI()

class OrderIn(BaseModel):
    items: list[str]

async def get_user():
    return {"id": 1}

@app.post("/orders", status_code=201)
async def create(body: OrderIn, user=Depends(get_user)):
    if not body.items:
        raise HTTPException(status_code=422, detail="items_required")
    return {"id": 1, "status": "pending", "user": user["id"]}

@pytest.fixture
async def client():
    app.dependency_overrides[get_user] = lambda: {"id": 7}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_creates_order(client):
    r = await client.post("/orders", json={"items": ["A1"]})
    assert r.status_code == 201
    assert r.json() == {"id": 1, "status": "pending", "user": 7}

@pytest.mark.asyncio
async def test_rejects_empty_items(client):
    r = await client.post("/orders", json={"items": []})
    assert r.status_code == 422
    assert r.json()["detail"] == "items_required" ''', 'lang': 'python'},
        {'name': 'Sessions, transactions, and committing once',
         'body': 'A dependency that yields a session gives one session per request and closes it after the response, which is the right shape. What goes wrong is a commit in the middle of a handler: a failure after it leaves a half-written order that no retry will repair. Commit once, at the end of the unit of work, and let the exception roll back everything since the start. In async SQLAlchemy a relationship loaded after the session closed raises `MissingGreenlet`, so eager-load what the response touches rather than discovering it in production. Size the pool against the worker count, because four workers with a pool of twenty is eighty connections and Postgres has a hard limit that a restart loop will find.',
         'code': '''from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from fastapi import Depends, FastAPI
from pydantic import BaseModel

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

app = FastAPI()
engine = create_async_engine("postgresql+asyncpg://app@db/app", pool_size=5, max_overflow=5)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str]
    qty: Mapped[int]
    status: Mapped[str]

class OrderLine(Base):
    __tablename__ = "order_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int]
    sku: Mapped[str]

class OrderIn(BaseModel):
    sku: str
    qty: int

async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
            await session.commit()          # once, at the end of the unit of work
        except Exception:
            await session.rollback()
            raise

@app.post("/orders", status_code=201)
async def create(body: OrderIn, db: AsyncSession = Depends(get_db)):
    order = Order(sku=body.sku, qty=body.qty, status="pending")
    db.add(order)
    await db.flush()                        # id available, nothing committed yet
    db.add(OrderLine(order_id=order.id, sku=body.sku))
    return {"id": order.id, "status": order.status}

# workers x (pool_size + max_overflow) has to stay under Postgres max_connections
# uvicorn app.main:app --workers 4  ->  4 x 10 = 40 connections''', 'lang': 'python'},
    ],
    'worked': [
        {'title': 'An orders endpoint with one declaration per contract',
         'problem': 'A Flask endpoint validates a JSON body with a dozen ifs, returns a database row with the password hash still in it, and documents itself in a wiki page that is six months old. The mobile client was written against that wiki page.',
         'steps': [
             {'text': 'Write the input model with the constraints the business rule actually has, and let Pydantic produce the 422.', 'code': '''from enum import Enum
from pydantic import BaseModel, Field

class Status(str, Enum):
    pending = "pending"
    paid = "paid"

class Item(BaseModel):
    sku: str
    qty: int = Field(ge=1)

class OrderIn(BaseModel):
    items: list[Item] = Field(min_length=1)
    coupon: str | None = None

class OrderOut(BaseModel):
    id: int
    total: float
    status: Status'''},
             {'text': 'Declare the response model, so the ORM row is filtered to the contract and the hash cannot leak.', 'code': '''from fastapi import Depends, FastAPI
from pydantic import BaseModel

app = FastAPI()

class OrderIn(BaseModel):
    items: list[str]

class OrderOut(BaseModel):
    id: int
    total: float
    status: str

async def current_user():
    return {"id": 1}

async def get_db():
    yield {"open": True}

async def create_order_row(db, body, user_id):
    return {"id": 1, "total": 9.5, "status": "pending"}

@app.post("/orders", response_model=OrderOut, status_code=201)
async def create(body: OrderIn, user=Depends(current_user), db=Depends(get_db)):
    return await create_order_row(db, body, user["id"])'''},
             {'text': 'Map expected business failures to status codes with HTTPException, and leave everything else to the handler.', 'code': '''from fastapi import HTTPException
from pydantic import BaseModel

class OrderIn(BaseModel):
    items: list[str]
    coupon: str | None = None

class Stock:
    ok = False
    missing = ["A1"]

stock = Stock()
COUPON_EXPIRED = True

def place(body: OrderIn):
    if not stock.ok:
        raise HTTPException(status_code=409, detail={"error": "out_of_stock", "skus": stock.missing})
    if body.coupon and COUPON_EXPIRED:
        raise HTTPException(status_code=422, detail={"error": "coupon_expired"})
    return {"status": "pending"}'''},
         ],
         'final': 'The endpoint is nine lines, the contract is three declarations, and /docs shows the client exactly what it will get. The hash cannot leak because it is not in the response model, and a bad body returns a 422 that names the field rather than a 500.'},
        {'title': 'A scoring service that loads the model once and never blocks',
         'problem': 'A data team wrapped a scikit model in a Flask endpoint, loading it per request. Latency was 900ms and memory grew until the box restarted nightly. The first FastAPI rewrite made it worse, because the endpoint was async and the scoring call was synchronous.',
         'steps': [
             {'text': 'Load the model once at startup and keep it on app.state, so it is warm before the first request.', 'code': '''from contextlib import asynccontextmanager
import joblib
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = joblib.load("model.joblib")
    yield

app = FastAPI(lifespan=lifespan)'''},
             {'text': 'Expose it through a dependency, so tests can swap it and handlers do not reach for a global.', 'code': '''from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel

app = FastAPI()

class ScoreIn(BaseModel):
    transactions: list[float]

def get_model(request: Request):
    return request.app.state.model          # loaded once in lifespan

@app.post("/score")
async def score(body: ScoreIn, model=Depends(get_model)):
    return {"rows": len(body.transactions), "model": model.name}'''},
             {'text': 'Run the CPU-bound prediction in the threadpool rather than on the event loop, and cap the work with a semaphore.', 'code': '''import asyncio
from fastapi.concurrency import run_in_threadpool

sem = asyncio.Semaphore(4)          # ten concurrent calls queue instead of thrashing

async def score_batch(model, X):
    async with sem:
        return await run_in_threadpool(model.predict_proba, X)''', },
             {'text': 'Batch the input in the model call, so one request with 200 rows costs one prediction rather than 200.', 'code': '''def build_matrix(transactions):
    return [[amount] for amount in transactions]      # (n, 1) feature matrix

def predict(model, transactions):
    X = build_matrix(transactions)
    scores = model.predict_proba(X)
    return {"scores": [row[1] for row in scores]}     # probability of the positive class'''},
         ],
         'final': 'Latency dropped from 900ms to 40ms for a single row and the memory is flat, because the model is loaded once and the CPU work no longer blocks the loop. The semaphore is the part people skip, and it is what stops a burst from turning into a queue that times out.'},
        {'title': 'Auth and ownership that cannot be forgotten',
         'problem': 'Three endpoints, one of which forgot the token check, and all three fetch by id without checking the owner. A reviewer finds that any authenticated user can read any order, and one endpoint has no auth at all.',
         'steps': [
             {'text': 'Put the token check in a dependency, and mount it on the router so every route below it is protected by construction.', 'code': '''from fastapi import APIRouter, Depends

async def current_user():
    return {"id": 1}

router = APIRouter(prefix="/orders", dependencies=[Depends(current_user)])'''},
             {'text': 'Where the handler needs the user, depend on it directly rather than reading the header again.', 'code': '''from fastapi import Depends

async def current_user():
    return {"id": 1}

async def get_db():
    yield {"open": True}

async def by_id(db, order_id, user_id):
    return {"id": order_id, "user_id": user_id}

async def get_order(
    order_id: int,
    user=Depends(current_user),
    db=Depends(get_db),
):
    return await by_id(db, order_id, user["id"])'''},
             {'text': 'Enforce ownership in the query, and return 404 rather than 403 so the existence of another user order is not confirmed.', 'code': '''from fastapi import HTTPException

class Db:
    async def fetchrow(self, sql, *args):
        return None          # another user's order looks exactly like a missing one

async def load_order(db, order_id, user):
    row = await db.fetchrow(
        "select id, user_id from orders where id=$1 and user_id=$2", order_id, user["id"]
    )
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    return row'''},
         ],
         'final': 'Every route under the router is authenticated, ownership is a where clause, and a missing row and someone else row are indistinguishable from outside. The dependency is also the thing a test overrides, so the auth path has tests without a real token service.'},
        {'title': 'Tests that do not need a database or a server',
         'problem': 'The test suite for the API needs Postgres, a running uvicorn and a seeded fixture, takes four minutes, and fails on a laptop with a different database version. Most of the team stopped running it before pushing.',
         'steps': [
             {'text': 'Override the database dependency with a fake that implements the three methods the handlers use.', 'code': '''from fastapi import FastAPI

app = FastAPI()

async def get_db():
    yield {"open": True}

class FakeSession:
    def __init__(self, orders):
        self.orders = orders

    async def get(self, model, id):
        return next((o for o in self.orders if o["id"] == id), None)

app.dependency_overrides[get_db] = lambda: FakeSession(orders=[{"id": 1, "status": "paid"}])'''},
             {'text': 'Drive the app with TestClient, asserting on status and body rather than on internal calls.', 'code': '''from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

app = FastAPI()

class OrderIn(BaseModel):
    items: list[dict]

@app.post("/orders", status_code=201)
async def create(body: OrderIn):
    return {"id": 1, "status": "pending"}

client = TestClient(app)
r = client.post("/orders", json={"items": [{"sku": "A1", "qty": 1}]})
assert r.status_code == 201 and r.json()["status"] == "pending"'''},
             {'text': 'Keep one integration test against a real database, marked and run in CI only, for the SQL that the fake cannot prove.', 'code': '''import pytest

@pytest.mark.integration
async def test_ownership_sql(pg):
    await pg.execute("insert into orders (id, user_id) values (1, 1)")
    row = await pg.fetchrow("select id from orders where id=$1 and user_id=$2", 1, 2)
    assert row is None          # another user's order is indistinguishable from a missing one'''},
         ],
         'final': 'The unit suite runs in four seconds with no external services, and the one integration test covers the part a fake cannot: the SQL. That split is why the team runs the fast suite on every save.'},
    ],
    'mistakes': [
        {'title': 'A blocking call inside an async endpoint',
         'wrong': '''import requests
from fastapi import FastAPI

app = FastAPI()

@app.get("/rates")
async def rates():
    return requests.get("https://api.example.com/rates").json()''',
         'right': '''import httpx
from fastapi import FastAPI

app = FastAPI()

@app.get("/rates")
async def rates():
    async with httpx.AsyncClient() as c:
        return (await c.get("https://api.example.com/rates", timeout=2)).json()''',
         'why': 'The event loop cannot switch tasks while a synchronous call is running, so one slow upstream call stops every other request in that worker. The endpoint looks fine in a single-request test and falls over under two.'},
        {'title': 'Returning the ORM object with no response model',
         'wrong': '''from fastapi import Depends, FastAPI
from pydantic import BaseModel

app = FastAPI()

class User(BaseModel):
    id: int
    email: str
    password_hash: str

class Db:
    async def get(self, model, id):
        return User(id=id, email="a@example.com", password_hash="$2b$12$hashed")

async def get_db():
    yield Db()

@app.get("/users/{id}")
async def get(id: int, db=Depends(get_db)):
    return await db.get(User, id)      # password_hash included''',
         'right': '''from fastapi import Depends, FastAPI
from pydantic import BaseModel

app = FastAPI()

class User(BaseModel):
    id: int
    email: str
    password_hash: str

class UserOut(BaseModel):
    id: int
    email: str

class Db:
    async def get(self, model, id):
        return User(id=id, email="a@example.com", password_hash="$2b$12$hashed")

async def get_db():
    yield Db()

@app.get("/users/{id}", response_model=UserOut)
async def get(id: int, db=Depends(get_db)):
    return await db.get(User, id)''',
         'why': 'Without a response model FastAPI serialises whatever the object exposes, so a column added later is published automatically. The response model is the allowlist, and it is the only thing that keeps a hash or a token out of a response.'},
        {'title': 'Catching everything and returning 500',
         'wrong': '''from fastapi.responses import JSONResponse

class Service:
    async def create(self, body):
        raise ValueError("deadlock detected on table orders")

service = Service()

async def create_order(body):
    try:
        order = await service.create(body)
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})
    return order''',
         'right': '''from fastapi import HTTPException

class Service:
    async def create(self, body):
        raise ValueError("deadlock detected on table orders")

service = Service()

async def create_order(body):
    # client errors: a status code and a detail the client can branch on
    if not body.get("items"):
        raise HTTPException(status_code=422, detail={"error": "items_required"})
    # anything unexpected reaches the registered handler, which logs the detail
    # and returns {"error": "internal_error", "requestId": ...}
    return await service.create(body)''',
         'why': 'A broad catch turns a validation problem into a 500, so the client retries something that will never work, and str(e) often carries a table name or an internal URL. Raise HTTPException for what the client caused, and let the handler own the rest.'},
        {'title': 'Loading a model or a pool per request',
         'wrong': '''import joblib

def get_model():
    return joblib.load("model.joblib")     # every request: 900ms and a new copy each time''',
         'right': '''import joblib
from contextlib import asynccontextmanager
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = joblib.load("model.joblib")     # once per process
    yield

app = FastAPI(lifespan=lifespan)''',
         'why': 'Per-request loading turns a 40ms prediction into a 900ms one and allocates memory that the garbage collector chases. Anything expensive and stateless belongs in lifespan, exposed through a dependency so tests can still replace it.'},
        {'title': 'Running one worker with reload on in production',
         'wrong': '''uvicorn app.main:app --reload''',
         'right': '''uvicorn app.main:app --host 0.0.0.0 --workers 4 --proxy-headers --timeout-graceful-shutdown 20''',
         'why': '--reload watches files and restarts, which is for development. One worker means one core and one event loop, so a single blocking call takes the whole service down. And without proxy headers, every request logs the load balancer address and rate limits key on it.'},
        {'title': 'An auth middleware that reads the request body',
         'wrong': '''import json
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI()

def verify(token):
    return token == "good"

@app.middleware("http")
async def auth(request: Request, call_next):
    body = await request.body()            # the stream is now consumed
    if not verify(json.loads(body).get("token")):
        return JSONResponse(status_code=401, content={"error": "unauthorized"})
    return await call_next(request)''',
         'right': '''from typing import Annotated
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI()

class OrderIn(BaseModel):
    sku: str

async def verify_token(token: str):
    return {"id": 1} if token == "good" else None

async def create_order_row(body: OrderIn, user_id: int):
    return {"id": 1, "sku": body.sku, "user": user_id}

async def current_user(authorization: Annotated[str, Header()]) -> dict:
    user = await verify_token(authorization)
    if user is None:
        raise HTTPException(status_code=401, detail="bad_token")
    return user

@app.post("/orders")
async def create(body: OrderIn, user=Depends(current_user)):
    return await create_order_row(body, user["id"])''',
         'why': 'Reading the body in middleware consumes the stream, so the route either hangs waiting for a body that will never arrive or fails with an empty one. The token is in a header, which middleware can read safely, and the check belongs in a dependency where it can be overridden in a test and where it can use the database session.'},
        {'title': 'Wildcard CORS with credentials',
         'wrong': '''from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
)''',
         'right': '''from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://app.example.com", "http://localhost:5173"],
    allow_credentials=True,
)''',
         'why': "A browser refuses to send cookies to a wildcard origin, so the response is rejected on the client even though the server sent a header. It also means every site on the internet can call the API from a logged-in user's browser, which is the opposite of what credentials imply. List the origins exactly, scheme and port included."},
        {'title': 'A commit in the middle of the handler',
         'wrong': '''from fastapi import Depends
from pydantic import BaseModel

class OrderIn(BaseModel):
    sku: str

class Db:
    async def commit(self):
        return None

async def get_db():
    yield Db()

async def create_order_row(db, body):
    return {"id": 1}

async def reserve_stock(db, order_id):
    raise RuntimeError("warehouse timeout")

async def create(body: OrderIn, db=Depends(get_db)):
    order = await create_order_row(db, body)
    await db.commit()                       # half the work is now permanent
    await reserve_stock(db, order["id"])    # this raises, and the order stays
    return order''',
         'right': '''from fastapi import Depends
from pydantic import BaseModel

class OrderIn(BaseModel):
    sku: str

class Db:
    async def commit(self):
        return None

    async def rollback(self):
        return None

async def get_db():
    db = Db()
    try:
        yield db
        await db.commit()                   # once, at the end
    except Exception:
        await db.rollback()
        raise

async def create_order_row(db, body):
    return {"id": 1}

async def reserve_stock(db, order_id):
    return None

async def create(body: OrderIn, db=Depends(get_db)):
    order = await create_order_row(db, body)
    await reserve_stock(db, order["id"])
    return order                            # the dependency commits once, at the end''',
         'why': 'A commit is a point of no return. Everything after it can fail without undoing it, so a reservation that fails leaves an order that will never ship and no retry will repair it. One commit at the edge of the request, with the session dependency rolling back on any exception, keeps the unit of work atomic.'},
    ],
    'interview': [
        {'q': 'What does FastAPI use Starlette and Pydantic for?', 'a': 'Starlette provides the ASGI application, routing, middleware and the request and response objects. Pydantic provides validation, serialisation and the JSON schema that becomes the OpenAPI document. FastAPI is the layer that reads your type annotations and wires the two together.'},
        {'q': 'How does validation actually happen?', 'a': 'At runtime, from the annotations. A parameter annotated with a Pydantic model is parsed from the body, path and query parameters are coerced and checked against their types and Field constraints, and a failure returns a 422 with a list of errors, each naming the location and the reason. Nothing is checked at import time.'},
        {'q': 'What is the difference between async def and def in an endpoint?', 'a': 'An async def endpoint runs on the event loop, so every await yields to other requests and any blocking call stops all of them. A def endpoint is run in a threadpool, which is safe for blocking libraries but limited to a small pool. Pick async with async libraries, or def with blocking ones, and never block inside async.'},
        {'q': 'How does Depends work, and why not just import a global?', 'a': 'Depends declares a requirement that FastAPI resolves per request, including nested dependencies, and it can be overridden in tests through app.dependency_overrides. A global is created at import, shared across requests and impossible to replace, which makes tests need real infrastructure and makes request-scoped resources leak between requests.'},
        {'q': 'Where should a database session be created, and where should it be closed?', 'a': 'In a dependency that yields the session, so FastAPI closes it after the response, including when the handler raises. The dependency is also the seam a test overrides. A session created at import is shared across concurrent requests, which is a correctness bug, not just a leak.'},
        {'q': 'How do you return a 409 or a 422 rather than a 500 for a business rule?', 'a': 'Raise HTTPException with the status and a detail the client can branch on. Validation failures are already 422 from Pydantic. Anything genuinely unexpected goes to an exception handler that logs with a request id and returns a stable internal_error body without the message.'},
        {'q': 'What is a response_model for, beyond documentation?', 'a': 'It filters and serialises the output, so only the declared fields are sent. That is what stops a password hash or an internal flag leaking when a column is added, and it keeps the documented schema and the real response identical. Without it, FastAPI serialises whatever the object exposes.'},
        {'q': 'How do you test a FastAPI app without a server?', 'a': 'TestClient drives the ASGI app in-process, and app.dependency_overrides replaces dependencies such as the database or the current user. That gives fast tests with no ports and no external services. Keep a small marked integration suite for the SQL and anything a fake cannot prove.'},
        {'q': 'How do you load a model or a connection pool once per process?', 'a': 'In a lifespan context manager, storing it on app.state, and expose it through a dependency so handlers do not reach for a global and tests can replace it. Note that with several workers each process loads its own copy, so the memory cost multiplies.'},
        {'q': 'A request returns 422 in production but worked locally. What do you check?', 'a': 'The exact body the client sends, because a 422 is a validation failure and the error list names the field. Then the client version against the deployed schema, since a field that became required is a breaking change. Then content type, because a form post is not parsed as JSON. Then any proxy that rewrites the body.'},
        {'q': 'A request returns 200 from curl but the browser reports a CORS error. Where do you look first?',
         'a': 'At the preflight, not the route. The browser sends an OPTIONS with `Access-Control-Request-Method` and `Access-Control-Request-Headers` before the real request, so if the OPTIONS is answered with 405 or without `access-control-allow-origin` for that exact origin, the real request never leaves. Check that the origin matches exactly including scheme and port, that `allow_headers` lists what the client sends, and that `allow_credentials` is not paired with a wildcard origin.'},
        {'q': 'Why is offset pagination wrong for an infinite feed, and what replaces it?',
         'a': 'Because the offset counts from the top of a result set that keeps changing. A row inserted while the client pages shifts everything down, so the next page repeats a row, and a delete makes it skip one. A cursor keys on a stable unique sort such as `(created_at, id)` and asks for rows after the last one the client saw, which stays correct under inserts as long as the sort is unique and indexed.'},
        {'q': 'Where do you put an auth check: middleware or a dependency?',
         'a': 'A dependency, mounted on the router so every route below it is protected by construction. It runs inside the route, so it can be overridden in a test and can depend on the database session. Middleware cannot parse the body without consuming the stream, and it cannot be overridden per test, which is why an auth middleware tends to end up either duplicated or bypassed.'},
        {'q': 'How do you stream a large export without loading it into memory, and what breaks it in production?',
         'a': 'A `StreamingResponse` fed by an async generator that awaits an async cursor in chunks. What breaks it: a synchronous driver inside the generator, which blocks the event loop; a proxy that buffers the whole response, fixed with `X-Accel-Buffering: no`; and compression on that route. Without the proxy header the client gets one large response at the end and the streaming is invisible.'},
        {'q': 'A client retries a timed-out POST and creates a duplicate order. What do you change?',
         'a': "Add an idempotency key. The client generates one per logical request and reuses it on retry; the server claims the key under a unique constraint in the same transaction as the effect and stores the response. A replay returns the stored response, a concurrent duplicate gets 409, and a replay with a different body gets 422. Retrying alone can never fix this, because the client cannot see the server's state."},
        {'q': 'Why can a WebSocket fan-out work in development and fail behind four workers?',
         'a': 'Because the connection registry lives in process memory, so each worker only knows its own sockets and a publish on one worker never reaches a client on another. The fix is a broker every worker subscribes to, Redis pub/sub or Postgres LISTEN, with each worker forwarding to its own connections. Sticky sessions hide it for a while and then fail on reconnect.'},
        {'q': 'What belongs in a liveness probe and what must stay out of it?',
         'a': 'Liveness answers only whether the process is alive, so it should be a constant and must not check the database: a slow database would otherwise restart every instance at once. Readiness is where dependencies belong, because it decides whether traffic is routed here, and it must fail as soon as shutdown starts so a rolling deploy drains instead of dropping requests.'},
        {'q': 'You add a Redis counter to rate limit an endpoint and the limit is exceeded by exactly the worker count. Why?',
         'a': "The counter is per process, not shared, so each worker allows the full limit and the effective ceiling is workers times the limit. Move the counter to a shared store with an atomic increment and an expiry on the window, and key it by API key or user so one client cannot spend another's budget."},
        {'q': 'What does BackgroundTasks guarantee, and when is it the wrong tool?',
         'a': 'It guarantees the function runs after the response is sent, in the same process, and nothing else. No persistence, no retry, no visibility. It is wrong for anything the business must not lose, such as a payment event or a receipt, which needs a durable queue message and an outbox row committed with the state change.'},
        {'q': 'Why does a test pass alone and fail when the whole suite runs?',
         'a': 'Usually shared state: a dependency override left in place, a module-level client, or lifespan never having run because `TestClient` was used without a context manager. Overrides should be cleared in a fixture, and anything that depends on startup state needs the context manager so the lifespan actually executes.'},
        {'q': 'Where should the transaction commit happen in a request, and what does committing early cost you?',
         'a': 'Once, at the end of the unit of work, in the dependency that owns the session. Committing mid-handler means a later failure leaves a partial write that no retry repairs, and it breaks the ability to roll back across several statements. Flush when you need an id; commit when the work is done.'},
        {'q': 'A response model is set but the payload is still slow for a 5,000-row list. What now?',
         'a': 'The cost is serialisation, not the query. Every field of every nested model is validated and dumped in Python, so for a hot list endpoint return a plain dict built from selected columns, or paginate. Check the relationship loading too: `from_attributes` plus an unloaded relationship turns one query into five thousand.'},
    ],
    'practice': [
        {'task': 'Build an orders API with Pydantic input and output models, a session dependency, one exception handler with a request id, and tests that run without a database.', 'good': 'A 422 that names the failing field, a response with no extra columns, and a suite that finishes in seconds with no Postgres. A good answer also shows /docs and the generated OpenAPI JSON.'},
        {'task': 'Take a synchronous function that sleeps or calls an HTTP API and put it behind an endpoint correctly: first as a def endpoint, then as async with an async client, and measure both under ten concurrent requests.', 'good': 'Numbers showing the async version serving ten requests in about the time of one, and the blocked version taking ten times as long. That measurement is the answer to the interview question.'},
        {'task': 'Add auth to a service with a dependency that verifies a JWT and enforces a scope, protect a router by construction, and override the dependency in a test.', 'good': 'An unauthenticated request gets 401, a request without the scope gets 403, and the test suite needs no token service. Ownership enforced in SQL, returning 404 rather than 403.'},
    ],
    'next': [
        ('FastAPI documentation', 'https://fastapi.tiangolo.com/'),
        ('FastAPI, async and concurrency', 'https://fastapi.tiangolo.com/async/'),
        ('Pydantic v2 documentation', 'https://docs.pydantic.dev/latest/'),
        ('Uvicorn deployment settings', 'https://www.uvicorn.org/settings/'),
    ],
}

from diagrams import chain, steps

VIDEOS = {
    "The app, ASGI, and what uvicorn actually runs": {
        "id": "CeQJepmYkjQ",
        "title": "How FastAPI Actually Works: Uvicorn, ASGI, Event Loop & a Request End to End",
        "channel": "Beneath the Abstraction", "length": "4:00", "views": "334",
        "why": "Four minutes following one request from the socket to your function and back, which is the picture this concept is about. Tiny channel, exact topic, and it explains why one slow call stops everything.",
    },
    "Path operations, response models and status codes": {
        "id": "iWS9ogMPOI0",
        "title": "Python FastAPI Tutorial: Build a REST API in 15 Minutes",
        "channel": "pixegami", "length": "15:16", "views": "673.7K",
        "why": "The most-watched practical introduction, and it shows the decorator, the model and the /docs page together in the first five minutes. Watch it to see the loop you will write a hundred times.",
    },
    "Pydantic models: validation and serialisation in one place": {
        "id": "XIdQ6gO3Anc",
        "title": "Pydantic Tutorial • Solving Python's Biggest Problem",
        "channel": "pixegami", "length": "11:07", "views": "537.5K",
        "why": "Builds models with constraints, nesting and defaults, then shows the validation error object with its field paths. That error object is what a 422 actually contains.",
    },
    "Dependency injection: Depends, sub-dependencies and overrides": {
        "id": "f270BoTicMA",
        "title": "Dependency Injection Explained Like You’re 5 (with FastAPI Examples)",
        "channel": "Eric Roby", "length": "13:23", "views": "48.2K",
        "why": "Starts from the problem a global creates and builds up to nested dependencies and overrides, which is the part that makes tests possible. The clearest mid-length treatment found.",
    },
    "async def versus def: the blocking trap": {
        "id": "Ill8NYbU_wI",
        "title": "FastAPI: You’re Probably Blocking the Event Loop (10x Fix)",
        "channel": "The Production Engineer", "length": "4:53", "views": "422",
        "why": "Shows the same endpoint with a blocking call and with an awaited one, under concurrent load, and the latency difference is the whole argument. Very small channel, and it is the exact failure this concept warns about.",
    },
    "Errors: HTTPException, handlers, and a body clients can read": {
        "id": "J_VLs7rx8-o",
        "title": "FastAPI Tutorial #12 | Exception Handling + HTTPException + Global Error Handler",
        "channel": "Mohit Decodes", "length": "11:08", "views": "5.8K",
        "why": "Covers HTTPException, a global handler and the shape of the validation error, in the order you meet them. Indian channel, and it stays on the topic rather than building an app around it.",
    },
    "Auth: the OAuth2 dependency and what it actually verifies": {
        "id": "0A_GCXBCNUQ",
        "title": "FastAPI JWT Tutorial | How to add User Authentication",
        "channel": "Eric Roby", "length": "20:27", "views": "169.3K",
        "why": "The most-watched FastAPI auth tutorial, and it wires the OAuth2 password flow end to end: token issuing, verification in a dependency, and a protected route. It shows clearly that the bearer scheme verifies nothing by itself.",
    },
    "Lifespan, background work, tests and the production run": {
        "id": "SO7m7nod0ts",
        "title": "Python FastAPI Tutorial (Part 17): Testing the API - Pytest, Fixtures, and Mocking External Services",
        "channel": "Corey Schafer", "length": "1:22:26", "views": "17K",
        "why": "Tests a FastAPI app with TestClient, fixtures and mocked externals, which is the half of this concept that decides whether the service stays correct. Long, and the first half hour is the method.",
    },
}

DIAGRAMS = {"concept": {
    "The app, ASGI, and what uvicorn actually runs": {
        "svg": chain([
            {"t": "A request arrives", "s": "the proxy forwards to a worker", "f": "fails here: one worker on a multi-core box, so one core does all the work"},
            {"t": "ASGI hands it to the app", "s": "scope, receive, send", "f": "fails here: assuming each request gets its own process"},
            {"t": "The endpoint awaits", "s": "the loop runs other requests", "f": "fails here: a synchronous call inside async, which holds the loop"},
            {"t": "The response goes back", "s": "serialised by the response model", "f": "fails here: returning an ORM row, which publishes every column"},
            {"t": "The worker keeps its own state", "s": "model, pool, cache", "f": "fails here: four workers each loading a 2GB model without counting the memory"},
        ]),
        "caption": "One request through an ASGI worker, and the mistake at each step.",
        "steps": steps(
            ("A request arrives", "reaches one worker process", "a proxy forwarding to a port", "one worker means one core and one event loop: size the workers to the cores"),
            ("ASGI hands it to the app", "is the whole protocol", "scope, receive, send", "treating the app as a thread-per-request server leads to every async mistake below"),
            ("The endpoint awaits", "lets other requests run", "await on async libraries", "a blocking call in async stops every request in that worker, not just its own"),
            ("The response goes back", "is filtered by the model", "a response_model allowlist", "returning an ORM row publishes columns you never meant to expose"),
            ("The worker keeps its own state", "costs memory per process", "lifespan loading once per worker", "four workers with a large model means four copies: count it before choosing the worker count"),
        ),
    },
    "async def versus def: the blocking trap": {
        "svg": chain([
            {"t": "You pick a keyword", "s": "async def or def", "f": "fails here: choosing by habit rather than by the library you call"},
            {"t": "async def runs on the loop", "s": "one thread, many tasks", "f": "fails here: requests or psycopg2 inside async def"},
            {"t": "A blocking call starts", "s": "the loop cannot switch", "f": "fails here: it looks fine with one request in testing"},
            {"t": "Every other request waits", "s": "latency climbs for all", "f": "fails here: blaming the database instead of the endpoint"},
            {"t": "def runs in a threadpool", "s": "safe for blocking libraries", "f": "fails here: a threadpool of 40 is not a substitute for async IO"},
            {"t": "Measure both", "s": "ten concurrent requests", "f": "fails here: tuning without a before and after number"},
        ]),
        "caption": "Choosing the keyword, and what the wrong choice does under load.",
        "steps": steps(
            ("You pick a keyword", "decides the execution model", "async def with async libraries, def with blocking ones", "choosing by habit is how a blocking client ends up on the event loop"),
            ("async def runs on the loop", "multiplexes requests", "one thread, many awaiting tasks", "a synchronous driver inside async def blocks all of them"),
            ("A blocking call starts", "stops the switch", "a call that does not await", "a single-request test passes, so the bug ships"),
            ("Every other request waits", "shows up as latency for all", "a p99 that tracks the slowest upstream", "the database gets blamed while the endpoint is the cause"),
            ("def runs in a threadpool", "handles blocking safely", "a bounded threadpool", "a large threadpool hides the problem until memory or connections run out"),
            ("Measure both", "proves the choice", "ten concurrent requests, before and after", "tuning without numbers is a guess about someone else hardware"),
        ),
    },
}}

PROJECTS = [
    {
        "title": "An orders API with contracts that cannot drift",
        "brief": "Build a FastAPI service for one resource: separate input and output models, a session dependency, one exception handler with a request id, and a test suite that needs no database.",
        "time": "A weekend",
        "stack": "FastAPI, Pydantic v2, SQLAlchemy or asyncpg, pytest, TestClient",
        "steps": [
            {"text": "Write the input model with real constraints and the output model as an allowlist.", "code": "class OrderIn(BaseModel):\n    amount: float = Field(gt=0)\n\nclass OrderOut(BaseModel):\n    id: int\n    amount: float"},
            {"text": "Yield the session from a dependency so it closes after the response.", "code": "async def get_db():\n    async with SessionLocal() as s:\n        yield s"},
            {"text": "Map expected failures to status codes with HTTPException, and register one handler for the rest.", "code": "raise HTTPException(409, {\"error\": \"out_of_stock\"})"},
            {"text": "Override the database dependency in tests and drive the app with TestClient.", "code": "app.dependency_overrides[get_db] = lambda: FakeSession()"},
        ],
        "done": [
            "A bad body returns a 422 naming the field.",
            "The response contains no column that is not in the output model.",
            "The suite runs in seconds with no Postgres and no port.",
            "The /docs page shows the same schema the tests assert on.",
        ],
        "learn": "The annotation is the contract, and a contract you declare once cannot drift from the code.",
    },
    {
        "title": "A scoring service that stays flat under load",
        "brief": "Wrap a real model in FastAPI: load it once at startup, run prediction off the event loop, cap concurrency, and prove with a load test that latency does not climb with requests.",
        "time": "A day",
        "stack": "FastAPI, scikit-learn or ONNX Runtime, run_in_threadpool, locust or k6",
        "steps": [
            {"text": "Load the model in lifespan and keep it on app.state.", "code": "app.state.model = joblib.load(\"model.joblib\")"},
            {"text": "Expose it through a dependency so tests can replace it.", "code": "def get_model(request: Request):\n    return request.state.model"},
            {"text": "Run the prediction in the threadpool behind a semaphore.", "code": "async with SEM:\n    scores = await run_in_threadpool(model.predict_proba, X)"},
            {"text": "Load test at 1, 10 and 50 concurrent requests and record p50 and p95.", "code": "k6 run load.js --vus 10 --duration 60s"},
        ],
        "done": [
            "Memory is flat across a thousand requests.",
            "p95 at 10 concurrent requests is under 200ms.",
            "The semaphore is visible in the code and the queue behaviour is documented.",
            "The load test output is committed.",
        ],
        "learn": "Where the model lives and which thread it runs on decides the latency, not the framework.",
    },
    {
        "title": "Auth that a reviewer cannot bypass",
        "brief": "Add JWT auth to the orders service with a dependency that verifies the token and a scope, mount it on the router, enforce ownership in SQL, and test all three failure paths.",
        "time": "An evening",
        "stack": "FastAPI, python-jose or PyJWT, passlib, pytest",
        "steps": [
            {"text": "Verify the token in one dependency and load the user there.", "code": "async def current_user(token=Depends(oauth2)): ..."},
            {"text": "Mount it on the router so every route below is protected by construction.", "code": "APIRouter(prefix=\"/orders\", dependencies=[Depends(current_user)])"},
            {"text": "Put the user id in the where clause and return 404 for someone else row.", "code": "where id = $1 and user_id = $2"},
            {"text": "Test 401 without a token, 403 without the scope, 404 for another user order.", "code": "assert client.get(f\"/orders/{other}\", headers=h).status_code == 404"},
        ],
        "done": [
            "A route added under the router cannot forget auth.",
            "Another user order returns 404, not 403.",
            "The three failure paths are tested without a real token service.",
        ],
        "learn": "Authentication is a dependency, authorisation is a where clause, and the router is what makes it impossible to forget.",
    },
]

COMPANY = [
    {
        "title": "The scoring endpoint that blocked every other request",
        "context": "A fintech moved a credit scoring model from Flask to FastAPI for the async story. The endpoint was declared async def and called a synchronous model inside it. Under one request it was 40ms. Under twenty concurrent requests p99 went past eight seconds and the load balancer started returning 504s, while CPU sat at one core.",
        "question": "Which of your async endpoints calls something that does not await?",
        "flow": [
            {"step": "The endpoint was async and the model call was synchronous, so the loop could not switch while a prediction ran.",
             "code": "async def score(body: ScoreIn):\n    return {\"score\": MODEL.predict(build(body))}   # blocks the loop"},
            {"step": "The first fix raised the worker count, which multiplied the memory for the model and made the box swap.",
             "code": "# --workers 8 with a 2GB model = 16GB, on a 8GB box"},
            {"step": "The real fix moved the prediction to the threadpool and capped concurrency, so ten requests queued instead of thrashing one core.",
             "code": "async with SEM:\n    scores = await run_in_threadpool(MODEL.predict_proba, X)"},
            {"step": "A load test at 10 and 50 concurrent requests went into CI, so the next regression would fail a build rather than a customer.",
             "code": "# k6 thresholds: p95 < 300ms at 10 VUs"},
        ],
        "failures": [
            {"what": "The first fix was more uvicorn workers.",
             "why": "Workers add processes, not concurrency inside a process, and each one loads its own copy of the model. The latency improved slightly and the memory doubled.",
             "fix": "Fix the blocking call first, then size workers to cores and memory, and count the model size per worker before choosing a number."},
            {"what": "The threadpool was left at its default size with no semaphore.",
             "why": "Forty threads all calling predict on the same model object contend on the GIL and on internal locks, so latency was worse than the blocked version under a burst.",
             "fix": "Bound the work with a semaphore sized to the cores, so the queue forms in front of a known capacity instead of inside the interpreter."},
        ],
    },
    {
        "title": "The auth dependency that one router forgot",
        "context": "A team of four built a FastAPI service with three routers. Each router declared its own dependency for the current user, copied from the first one. A refactor changed the token claim name, two routers were updated, and the third kept accepting tokens it could no longer verify properly. It ran for nine days.",
        "question": "Which guarantees in your service are copied per router rather than enforced once?",
        "flow": [
            {"step": "Auth was copied into each router as a local dependency, so three copies of one rule existed.",
             "code": "# router_a: dependencies=[Depends(current_user)]\n# router_c: dependencies=[Depends(current_user_v1)]   # stale copy"},
            {"step": "The fix moved the dependency into one module and made the routers import it, so there was one implementation.",
             "code": "from app.auth import current_user   # one module, one rule"},
            {"step": "The app mounted the dependency at the include_router level, so a new router could not be added without it.",
             "code": "app.include_router(admin_router, dependencies=[Depends(current_user)])"},
            {"step": "A test asserts that every route except the health check returns 401 without a token, by walking app.routes.",
             "code": "for r in app.routes:\n    if r.path != \"/health\": assert client.get(r.path).status_code == 401"},
        ],
        "failures": [
            {"what": "The stale copy was found by a customer, not by a test.",
             "why": "Every test authenticated with a valid token, so all three routers looked protected and none of the tests exercised the absence of a token.",
             "fix": "Test the negative path across every route, generated from the route table, so a new unprotected route fails the suite."},
            {"what": "The first fix was a comment in the pull request template asking reviewers to check auth.",
             "why": "A rule enforced by attention lasts until a busy Friday, and the fourth router was added three weeks later without it.",
             "fix": "Enforce it in code: mount the dependency where routers are included, and keep the route-walking test that proves it."},
        ],
    },
]

INTERVIEW_KINDS = [
    "fundamentals",
    "fundamentals",
    "fundamentals",
    "practical",
    "practical",
    "practical",
    "practical",
    "practical",
    "practical",
    "debugging",
]
