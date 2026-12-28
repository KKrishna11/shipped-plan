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
     {
      'name': 'The app, ASGI, and what uvicorn actually runs',
      'body': 'An ASGI application is a callable that takes a scope, a receive and a send. The scope is a dict describing the request (method, path, headers, the client address), `receive` is an awaitable that yields the body, and `send` is an awaitable that takes the response. FastAPI builds such a callable and hands it to the server, and everything about concurrency follows from it: one process handles many requests concurrently only while each of them is awaiting, so a synchronous call inside an async endpoint blocks every other request in that worker. Worked example: a `/rates` endpoint that calls a synchronous HTTP client takes 300 ms per call; with one worker, ten concurrent requests take three seconds, because each one holds the loop while it waits. In production you run several worker processes behind a proxy, each with its own memory and its own copy of anything loaded at startup, so a 500 MB model loaded at import is 500 MB per worker. The mistake is measuring concurrency with `time.sleep` and concluding the framework is slow, or scaling workers to hide a blocking call that should have been an `await`.',
      'code': '''# app/main.py
from fastapi import FastAPI

app = FastAPI(title="Orders API", version="1.0.0")

@app.get("/health")
async def health():
    return {"ok": True}

# production: several processes, proxy headers honoured
# uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4 --proxy-headers''',
      'lang': 'python',
     },
     {
      'name': 'Path operations, response models and status codes',
      'body': 'A path operation is a decorator plus a function. The decorator declares the method, the path and the response status; the annotations declare the inputs and the output. A `response_model` is not decoration: it filters the response to the declared fields, which is how a database row stops leaking a password hash, and it also documents the shape in OpenAPI so the client is generated from the truth. Worked example: a service returns a dict with `internal_note` for the fraud check; the endpoint declares `response_model=OrderOut`, so the field is dropped on the way out and never appears in the schema either. Status codes belong on the decorator or on the returned `Response`: a create returns 201, and the difference between 200 and 201 is the difference between a client that retries and one that does not. The mistake is returning an ORM object and assuming the schema protects you while `response_model` is unset, which sends whatever the object happens to have, including fields added later by someone else.',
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
    return order      # filtered to OrderOut: internal_note never reaches the client''',
      'lang': 'python',
     },
     {
      'name': 'Pydantic models: validation and serialisation in one place',
      'body': "A Pydantic model is a class whose annotations are validated at runtime. Field constraints, nested models, lists, enums and defaults all produce a 422 with a list of errors that names the field and the reason, so the client knows what to fix without reading your code. The same model serialises the response, so what you validate and what you send cannot drift. Worked example: `qty: int = Field(ge=1)` turns a body with qty 0 into a 422 whose error has `loc: ['body', 'qty']`, and the string 3 into the integer 3, because Pydantic coerces a numeric string by default; if that coercion is wrong for your API, use `StrictInt` rather than a validator. Two habits: keep separate models for input and output, because they are different contracts and the input model must not carry an `id` the client can set; and use `model_config` (`from_attributes=True`) to read straight from an ORM row instead of hand-building a dict. The mistake is one model for both directions, which lets a client set a field it should only read.",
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
    model_config = {"from_attributes": True}   # read straight from an ORM row''',
      'lang': 'python',
     },
     {
      'name': 'Dependency injection: Depends, sub-dependencies and overrides',
      'body': "`Depends` declares that an endpoint needs something, and FastAPI builds it per request: a database session, the current user, a pagination object, a feature flag. Dependencies can depend on other dependencies, which is how auth becomes a tree rather than a copy-pasted header check, and a generator dependency (`yield`) gets its cleanup run after the response, which is where a session is closed and a transaction is rolled back on error. Worked example: `current_user` depends on the header and on `get_db`; a route depends on `current_user`; a test replaces `get_db` with a fake through `app.dependency_overrides[get_db]`, so the same route is tested without a database and without touching the endpoint. Use a dependency for anything request-scoped; use lifespan for anything that must exist once per process, such as a connection pool. The mistakes: a module-level session shared across requests, which leaks connections and crosses transactions between users, and a dependency that swallows an exception so the generator's cleanup never runs.",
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
    return {"id": user.id, "email": user.email}''',
      'lang': 'python',
     },
     {
      'name': 'async def versus def: the blocking trap',
      'body': 'An `async def` endpoint runs on the event loop, so anything inside it that blocks on IO without awaiting stops every other request in that worker: a `requests.get`, a synchronous database driver, `time.sleep`, a large CPU loop, a file read on a slow disk. A plain `def` endpoint is run in a threadpool, which is safe for blocking libraries but limited to a small number of threads (40 by default in AnyIO), so forty concurrent blocking calls is the ceiling. The rule that follows: use `async def` with async libraries, or `def` with blocking ones, and never mix a blocking call into an async endpoint. Worked example: under a 200 ms synchronous call, an `async def` endpoint serving ten concurrent requests serialises them and takes two seconds; the same code as `def` runs them in the threadpool and takes about 200 ms. If you must call a blocking library from async code, wrap it in `run_in_threadpool` and know you are spending a thread from that same pool. The mistake is trusting a benchmark that used a fast local call, where blocking costs nothing.',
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
    return await run_in_threadpool(requests.get, "https://api.example.com/rates")''',
      'lang': 'python',
     },
     {
      'name': 'Errors: HTTPException, handlers, and a body clients can read',
      'body': "Raise `HTTPException` for anything the client caused, with a status code and a detail, and FastAPI turns it into the documented error shape. For anything unexpected, register an exception handler so the response is a stable JSON body with a request id rather than a stack trace. Validation errors are already handled, and their shape is worth knowing because clients branch on it: a list of `errors`, each with a `loc` path and a `msg`. Worked example: a 404 for another user's order says `not_found` rather than `forbidden`, because confirming that an id exists is a disclosure in itself; the handler for unhandled exceptions logs the traceback with the request id and returns an error code and a request id, so support can match a customer's report to a log line. One rule: do not catch an exception only to re-raise it as a 500 with the message attached, which is how internal details reach the internet. The mistake is a custom error body per endpoint, which means every client has to parse a different shape.",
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
    )''',
      'lang': 'python',
     },
     {
      'name': 'Auth: the OAuth2 dependency and what it actually verifies',
      'body': "FastAPI ships `OAuth2PasswordBearer`, which reads the bearer token and gives you the dependency pattern the docs use, but it verifies nothing by itself: you verify the token in your own dependency. That means checking the signature against the issuer's keys, the expiry, the audience, and the issuer, then loading the user, because a valid token for a deleted user is still a valid token. Worked example: `decode_jwt` verifies and returns claims; the dependency compares the route's declared scopes with the token's scopes and raises 403 when one is missing; then the query for the order includes the user id in the `where` clause, so an order that is not theirs is a 404 rather than a 403 that confirms it exists. Scopes are a list on the token and a `Security` dependency on the route, and they are coarse: a per-object check still belongs in the query. The mistakes: trusting the `sub` claim without loading the user, checking the signature with the wrong key when the issuer rotates keys, and a per-object permission check written after the fetch instead of in the query.",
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
    return {"sku": body.sku}''',
      'lang': 'python',
     },
     {
      'name': 'Lifespan, background work, tests and the production run',
      'body': "Four things decide whether the service behaves outside your laptop. `lifespan` is an async context manager that loads what must exist once per process, such as a model, a connection pool or a client, and closes it on shutdown; loading at import time instead means a slow start that a probe kills. `BackgroundTasks` runs work after the response is sent, which is right for an email and wrong for anything that must not be lost, because it dies with the process and is invisible to the client that already got a 200. `TestClient` exercises the app without a server, and dependency overrides make a fake database one line. In production, run several uvicorn workers, honour proxy headers so the client address and scheme are real, and give the container a shutdown grace period longer than the slowest request, or a deploy kills in-flight work. Worked example: a model loaded in lifespan is loaded once per worker, so four workers is four copies and four times the memory; that is the number to check before scaling out. The mistake is putting a warm-up in an endpoint, which pays the cost on the first user's request.",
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
assert client.post("/orders", json={"sku": "A1"}).status_code == 201''',
      'lang': 'python',
     },
     {
      'name': 'The request lifecycle, and where middleware belongs',
      'body': 'A request goes through the server, then every middleware in the order it was added, then the router, then the dependencies, then validation, then the handler, and the response unwinds back through the same stack in reverse. That order decides placement. Middleware sees the raw request: it cannot rely on a parsed body or an authenticated user, but it does cover 404s, validation errors and unhandled exceptions, which never reach a route. A dependency runs inside the route and can see both. So request ids, timing, CORS, compression and access logs belong in middleware, and auth, database sessions and anything a handler needs belong in dependencies. Worked example: a request id set in middleware and read in the handler works, because the middleware runs first; an auth check in middleware that needs the parsed body does not, because the body is a stream and reading it consumes it. The mistake is an auth middleware that reads and re-injects the body, which is fragile for uploads and streams. Also remember that an exception raised inside middleware skips the handlers registered for routes.',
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
    return {"id": order_id, "request_id": request.state.id}''',
      'lang': 'python',
     },
     {
      'name': 'CORS is enforced by the browser, not the server',
      'body': 'CORS is a browser rule. The server only has to answer with the right headers, and a request from curl or another server ignores every one of them, which is why a CORS bug is never a security hole in your API and always a support ticket for the web client. A cross-origin request that uses a non-simple method, a JSON body or an `Authorization` header is preceded by an `OPTIONS` preflight that asks which methods and headers are allowed, and the browser caches the answer for `max_age` seconds. Two settings catch people out: `allow_origins` cannot be `*` while `allow_credentials` is true, because the browser rejects the wildcard when cookies are in play, so list the origins explicitly; and origins match exactly, scheme and port included, so `http://localhost:5173` is not `http://localhost:3000`. Worked example: a preflight that returns 400 shows in the browser console as a generic network error with no status, and in the server log only if you log OPTIONS, which is why the first debugging step is to replay the OPTIONS request with curl and look at the headers. The mistake is adding `*` to make a cookie flow work.',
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
# access-control-max-age: 600''',
      'lang': 'bash',
     },
     {
      'name': 'Pagination and filters that stay correct while the data changes',
      'body': 'Every list endpoint gets the same four questions: how do you paginate, how do you filter, how do you sort, and what does the response look like. Offset pagination is one line and is wrong for a feed, because a row inserted while a client pages shifts everything and the client sees a duplicate or misses a row. Cursor pagination keys on a unique sort, usually `(created_at, id)`, and asks for rows after the last one seen, which needs a matching composite index or the database sorts the table on every page. Whichever you pick, cap the page size in the annotation so a client cannot ask for a million rows, return something that says whether more exists rather than counting the table on every request, and validate the filter values so a bad status is a 422 rather than an empty list. Worked example: `limit: int = Query(50, le=200)` is the whole defence against a page-size denial of service; a `cursor` that encodes the last `(created_at, id)` is the whole defence against duplicates during a backfill. The mistake is a response that returns a bare list, which leaves no room to add `next_cursor` later without breaking clients.',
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
# create index orders_page_idx on orders (created_at desc, id desc);''',
      'lang': 'python',
     },
     {
      'name': 'Validators, aliases and discriminated unions',
      'body': "Field constraints cover shape; validators cover rules. A `field_validator` normalises one field, a `model_validator(mode='after')` checks something that spans fields, and both must raise `ValueError` so the message becomes a 422 on that field rather than a 500. Aliases let a camelCase client talk to a snake_case model without a second class, `extra='forbid'` turns a typo into an error instead of silence, and a discriminated union picks the right model from a literal field, which is exactly the problem a webhook with five payload shapes poses: one `type` field and five models, and the wrong shape is a 422 that names the field. Worked example: a `payment.succeeded` webhook and a `payment.failed` webhook differ in half their fields; a `Field(discriminator='type')` union validates each against its own model and documents both in OpenAPI, where a plain `Union` tries each in order and reports a confusing error. What stays out of the model is anything that needs the database: a validator cannot await, so a uniqueness rule belongs in the handler or a dependency. The mistake is a validator that queries.",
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
    return {"kind": event.type}''',
      'lang': 'python',
     },
     {
      'name': 'Serialisation is the cost you do not see in the query plan',
      'body': 'The response model filters the payload; serialisation is the work of building it. Dumping a nested model is Python-level work per field, so a list of five thousand rows with three nested models can cost more than the query did, and a hand-built dict for a hot read path is a legitimate answer rather than a premature optimisation. `from_attributes=True` reads an object directly, but touching a relationship the query did not load is the N+1 you assumed the ORM was handling. `Decimal`, `datetime` and `UUID` serialise predictably; `bytes` becomes a base64 string nobody wanted; `exclude_none` is the difference between an absent field and a null one for a typed client. Worked example: an endpoint that returns 5,000 rows through a three-level nested model spends most of its time in validation and dumping, and switching that one path to a hand-built list of dicts with the same schema can halve the response time without touching the query. The mistake is optimising the query first because that is where the tooling points, and never measuring the serialisation half.',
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
#   return [{"id": r.id, "total": str(r.total)} for r in rows]''',
      'lang': 'python',
     },
     {
      'name': 'Streaming responses and server-sent events',
      'body': "A `StreamingResponse` takes a generator and sends each chunk as it is produced, which is how a CSV export or a model's token stream leaves the server without the whole payload in memory. Two things decide whether it survives production. The generator must not block the loop, so an `async def` generator awaiting an async cursor, not a `def` generator driving a synchronous driver, which would hold the worker for the length of the export. And every proxy in front must stop buffering, which means `X-Accel-Buffering: no` for nginx and no compression on that route, or the client receives the entire stream at once at the end and the feature does nothing. Server-sent events are the same shape with `text/event-stream`: a `data:` line per event and a blank line to end it, plus a heartbeat so a dead client is noticed. Worked example: a 100 MB CSV that used to time out now starts arriving in the first second, and the memory profile stays flat, provided the route is excluded from gzip and the proxy buffering is off. The mistake is catching an error after the first chunk, when the status line is already sent and all you can do is close the connection.",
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
    )''',
      'lang': 'python',
     },
     {
      'name': 'WebSockets, and the fan-out that stops at the worker',
      'body': 'A WebSocket endpoint accepts, then loops on `receive_text` and `send_text`. Dependencies still run before the handshake completes, so a token is checked before `accept()` and a bad one is closed with a code rather than accepted and ignored, and `WebSocketDisconnect` is the exception that ends the loop when the client goes away. The part that breaks in production is fan-out. A manager holding a set of sockets only knows the sockets in its own process, so four uvicorn workers are four separate rooms and a message published on one never reaches a client on another, which looks like a random missing message rather than a bug. Every real deployment puts a broker underneath: Redis pub/sub or Postgres `LISTEN`, one subscription per worker, and each worker pushes to the sockets it owns. Worked example: two browser tabs connected through a load balancer land on different workers; a message sent by one is invisible to the other until the broker is added, and then it appears within milliseconds. Heartbeats and a receive timeout are how you find the half-open connections the operating system has not noticed. The mistake is testing fan-out with a single worker.',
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
# one subscriber task per worker, started in lifespan.''',
      'lang': 'python',
     },
     {
      'name': 'Uploads that do not become two copies in memory',
      'body': "`UploadFile` is a spooled temporary file: small uploads sit in memory, large ones roll over to disk, and `await file.read(chunk)` streams through it. The mistake is `await file.read()` with no argument followed by handing the bytes to the storage client, which puts the whole file in memory and then copies it again, so a 500 MB upload costs a gigabyte of a worker that is also serving everyone else. Count bytes as they arrive to enforce a limit, because `Content-Length` is a claim the client makes and a chunked upload may not send one at all. Check the type from the first bytes rather than the header, since a header is also a claim, and stream to object storage in parts so a dropped connection does not lose the transfer. Worked example: a chunked loop that reads 1 MB at a time, adds the length to a counter, raises 413 the moment the counter passes the limit, and calls the storage client's multipart upload per chunk keeps memory flat and refuses an oversized body early. Set the limit in the proxy too, so an oversized body is refused before your process reads a byte. The other mistake is accepting an upload and doing the work synchronously in the handler, which turns a slow file into a slow request.",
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
    return {"key": key, "bytes": total}''',
      'lang': 'python',
     },
     {
      'name': 'Idempotency keys: the retry that does not double the order',
      'body': "A client that times out on a POST cannot know whether the order exists, so it retries, and now there are two. The fix is a key the client generates and reuses on the retry, usually a UUID sent in a header. The server stores the key with the response it produced, and a replay returns that response instead of doing the work again. The unique constraint on the key is what makes it safe under concurrency: the second insert fails, and the handler reads the stored response rather than trusting a check-then-write. The record has to be written in the same transaction as the effect, or a crash between them leaves a key with no order or an order with no key; and a second request that arrives while the first is still running gets a 409 rather than a duplicate, so the client knows to retry later instead of assuming success. Worked example: the same key with a different body is a client bug and should be a 422, because accepting it silently means the second request's intent is lost. Expire the records after a day or two: a key table that grows forever is a slow index and a privacy question. This is the difference between a payment team that reconciles by hand every week and one that does not.",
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
#   on conflict (key) do nothing returning key;''',
      'lang': 'python',
     },
     {
      'name': 'Liveness, readiness, and a shutdown that drains',
      'body': 'Two endpoints answer two different questions. Liveness asks whether the process should be restarted and must not touch the database, or a slow database restarts every pod at once and turns a degradation into an outage. Readiness asks whether this instance should receive traffic, so it checks the pool and the migrations and starts failing the moment shutdown begins, which is how a rolling deploy stops sending requests to a process that is about to exit. On SIGTERM the server stops accepting, waits for in-flight requests up to a grace period, then runs the lifespan teardown: close the pool, flush the queue, unsubscribe. Worked example: a deploy with a 10 second grace period and a request that takes 30 seconds produces a 502 on every long request, and the fix is a grace period longer than the slowest request plus a readiness flag that flips before the server stops accepting. The mistake is slow work inside the health handler, a database query with no timeout, which turns a healthy service into a flapping one exactly when it is under load.',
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
# SIGTERM -> readiness fails -> traffic drains -> lifespan teardown closes the pool''',
      'lang': 'python',
     },
     {
      'name': 'Rate limiting that is a limit, not a per-worker hope',
      'body': 'A counter in process memory is not a rate limit: four workers mean four counters and a real ceiling of four times what you configured, which is the bug that only appears when you scale out. The counter belongs in Redis, incremented atomically with its expiry set on the first hit, keyed by API key or user id and by the window, so every worker sees the same number. Answer with 429, a `Retry-After` and the remaining count, because a client that can read the headers backs off, and one that gets a 500 retries harder. Weight the cost per route: a search that fans out to three services is not one unit, and a bulk endpoint that takes a thousand ids is not one either. Worked example: a fixed window of 100 per minute per key implemented as an `INCR` plus `EXPIRE` on the first increment is two round trips and correct across workers; a sliding window or a token bucket smooths the burst at the boundary, at the cost of more state. Put a coarse limit at the proxy as well, so a flood is refused before it reaches your process, and keep the per-key limit for fairness between clients. The mistake is a limit that returns 500 or drops the request silently.',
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
    return {"q": q, "remaining": remaining}''',
      'lang': 'python',
     },
     {
      'name': 'BackgroundTasks is not a queue',
      'body': '`BackgroundTasks` runs a function after the response is sent, in the same process, with no retry, no persistence and no record that it ran. If the worker restarts, the work is gone and nothing noticed, which is fine for a cache warm or a log line and wrong for a receipt the business counts. The answer interviewers listen for: durable work goes to a queue with a message that outlives the process, a retry policy and a dead-letter path. And the message has to be published in a way a crash cannot separate from the database commit, which in practice means an outbox row written in the same transaction as the order and a relay that publishes it afterwards, deleting or marking the row. Worked example: an order endpoint that commits the order and then calls `background_tasks.add_task(send_receipt)` loses the receipt when the pod restarts in the next second, and no alert fires because the request returned 200; the same endpoint writing an outbox row in the transaction and letting a relay publish it survives the restart. The other mistake is doing slow work in a background task that the client is told is done: the response said 200 and the work has not happened.',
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
# live in the consumer, not in the request.''',
      'lang': 'python',
     },
     {
      'name': 'Testing an async app without a server',
      'body': "`TestClient` drives the app in process and is enough for synchronous tests. An async suite wants `httpx.AsyncClient` with `ASGITransport`, which calls the app directly with no socket and no port, so tests are fast and cannot collide on a port. Use `TestClient(app)` as a context manager when a test needs lifespan to run, because the plain form does not run it, and that is why a test that passes alone fails in the suite with a pool that was never created. Override dependencies rather than monkeypatching modules, override the clock and the queue, and assert on status, body and headers instead of on internal calls, so a refactor does not break the tests that were describing behaviour. Worked example: a test that overrides `get_db` with a session on a rolled-back transaction is fast and isolated; a test that patches the module's session leaks state into the next test. Keep one integration test against real Postgres for the SQL you wrote by hand, because a fake proves the handler, not the query, and the query is where the missing index lives. The mistake is a test suite that never runs lifespan and therefore never catches a broken startup.",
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
    assert r.json()["detail"] == "items_required" ''',
      'lang': 'python',
     },
     {
      'name': 'Sessions, transactions, and committing once',
      'body': "A dependency that yields a session gives one session per request and closes it after the response, which is the right shape. What goes wrong is a commit in the middle of a handler: a failure after it leaves a half-written order that no retry will repair, and the transaction boundary no longer matches the unit of work. Commit once, at the end, and let the exception roll back everything since the start; if two things must both happen, they belong in one transaction or in an outbox. In async SQLAlchemy a relationship loaded after the session closed raises `MissingGreenlet`, so eager-load what the response touches rather than discovering it in production. Size the pool against the worker count, because four workers with a pool of twenty is eighty connections and Postgres has a hard limit that a restart loop will find. Worked example: a handler that commits the order, then calls the payment provider, then commits again, leaves an order with no payment when the provider times out, and the retry creates a second order unless it carries an idempotency key. The mistake is a session held for the whole request while an external call runs inside the transaction, which holds locks for the length of someone else's network timeout.",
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
# uvicorn app.main:app --workers 4  ->  4 x 10 = 40 connections''',
      'lang': 'python',
     },
    ],
    'worked': [
     {
      'title': 'An orders endpoint with one declaration per contract',
      'problem': 'A Flask endpoint validates a JSON body with a dozen ifs, returns a database row with the password hash still in it, and documents itself in a wiki page that is six months old. The mobile client was written against that wiki page.',
      'steps': [
       {
        'text': 'Write the input model with the constraints the business rule actually has, and let Pydantic produce the 422.',
        'code': '''from enum import Enum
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
    status: Status''',
       },
       {
        'text': 'Declare the response model, so the ORM row is filtered to the contract and the hash cannot leak.',
        'code': '''from fastapi import Depends, FastAPI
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
    return await create_order_row(db, body, user["id"])''',
       },
       {
        'text': 'Map expected business failures to status codes with HTTPException, and leave everything else to the handler.',
        'code': '''from fastapi import HTTPException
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
    return {"status": "pending"}''',
       },
      ],
      'final': 'The endpoint is nine lines, the contract is three declarations, and /docs shows the client exactly what it will get. The hash cannot leak because it is not in the response model, and a bad body returns a 422 that names the field rather than a 500.',
     },
     {
      'title': 'A scoring service that loads the model once and never blocks',
      'problem': 'A data team wrapped a scikit model in a Flask endpoint, loading it per request. Latency was 900ms and memory grew until the box restarted nightly. The first FastAPI rewrite made it worse, because the endpoint was async and the scoring call was synchronous.',
      'steps': [
       {
        'text': 'Load the model once at startup and keep it on app.state, so it is warm before the first request.',
        'code': '''from contextlib import asynccontextmanager
import joblib
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = joblib.load("model.joblib")
    yield

app = FastAPI(lifespan=lifespan)''',
       },
       {
        'text': 'Expose it through a dependency, so tests can swap it and handlers do not reach for a global.',
        'code': '''from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel

app = FastAPI()

class ScoreIn(BaseModel):
    transactions: list[float]

def get_model(request: Request):
    return request.app.state.model          # loaded once in lifespan

@app.post("/score")
async def score(body: ScoreIn, model=Depends(get_model)):
    return {"rows": len(body.transactions), "model": model.name}''',
       },
       {
        'text': 'Run the CPU-bound prediction in the threadpool rather than on the event loop, and cap the work with a semaphore.',
        'code': '''import asyncio
from fastapi.concurrency import run_in_threadpool

sem = asyncio.Semaphore(4)          # ten concurrent calls queue instead of thrashing

async def score_batch(model, X):
    async with sem:
        return await run_in_threadpool(model.predict_proba, X)''',
       },
       {
        'text': 'Batch the input in the model call, so one request with 200 rows costs one prediction rather than 200.',
        'code': '''def build_matrix(transactions):
    return [[amount] for amount in transactions]      # (n, 1) feature matrix

def predict(model, transactions):
    X = build_matrix(transactions)
    scores = model.predict_proba(X)
    return {"scores": [row[1] for row in scores]}     # probability of the positive class''',
       },
      ],
      'final': 'Latency dropped from 900ms to 40ms for a single row and the memory is flat, because the model is loaded once and the CPU work no longer blocks the loop. The semaphore is the part people skip, and it is what stops a burst from turning into a queue that times out.',
     },
     {
      'title': 'Auth and ownership that cannot be forgotten',
      'problem': 'Three endpoints, one of which forgot the token check, and all three fetch by id without checking the owner. A reviewer finds that any authenticated user can read any order, and one endpoint has no auth at all.',
      'steps': [
       {
        'text': 'Put the token check in a dependency, and mount it on the router so every route below it is protected by construction.',
        'code': '''from fastapi import APIRouter, Depends

async def current_user():
    return {"id": 1}

router = APIRouter(prefix="/orders", dependencies=[Depends(current_user)])''',
       },
       {
        'text': 'Where the handler needs the user, depend on it directly rather than reading the header again.',
        'code': '''from fastapi import Depends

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
    return await by_id(db, order_id, user["id"])''',
       },
       {
        'text': 'Enforce ownership in the query, and return 404 rather than 403 so the existence of another user order is not confirmed.',
        'code': '''from fastapi import HTTPException

class Db:
    async def fetchrow(self, sql, *args):
        return None          # another user's order looks exactly like a missing one

async def load_order(db, order_id, user):
    row = await db.fetchrow(
        "select id, user_id from orders where id=$1 and user_id=$2", order_id, user["id"]
    )
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    return row''',
       },
      ],
      'final': 'Every route under the router is authenticated, ownership is a where clause, and a missing row and someone else row are indistinguishable from outside. The dependency is also the thing a test overrides, so the auth path has tests without a real token service.',
     },
     {
      'title': 'Tests that do not need a database or a server',
      'problem': 'The test suite for the API needs Postgres, a running uvicorn and a seeded fixture, takes four minutes, and fails on a laptop with a different database version. Most of the team stopped running it before pushing.',
      'steps': [
       {
        'text': 'Override the database dependency with a fake that implements the three methods the handlers use.',
        'code': '''from fastapi import FastAPI

app = FastAPI()

async def get_db():
    yield {"open": True}

class FakeSession:
    def __init__(self, orders):
        self.orders = orders

    async def get(self, model, id):
        return next((o for o in self.orders if o["id"] == id), None)

app.dependency_overrides[get_db] = lambda: FakeSession(orders=[{"id": 1, "status": "paid"}])''',
       },
       {
        'text': 'Drive the app with TestClient, asserting on status and body rather than on internal calls.',
        'code': '''from fastapi import FastAPI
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
assert r.status_code == 201 and r.json()["status"] == "pending"''',
       },
       {
        'text': 'Keep one integration test against a real database, marked and run in CI only, for the SQL that the fake cannot prove.',
        'code': '''import pytest

@pytest.mark.integration
async def test_ownership_sql(pg):
    await pg.execute("insert into orders (id, user_id) values (1, 1)")
    row = await pg.fetchrow("select id from orders where id=$1 and user_id=$2", 1, 2)
    assert row is None          # another user's order is indistinguishable from a missing one''',
       },
      ],
      'final': 'The unit suite runs in four seconds with no external services, and the one integration test covers the part a fake cannot: the SQL. That split is why the team runs the fast suite on every save.',
     },
    ],
    'mistakes': [
     {
      'title': 'A blocking call inside an async endpoint',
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
      'why': 'The event loop cannot switch tasks while a synchronous call is running, so one slow upstream call stops every other request in that worker. The endpoint looks fine in a single-request test and falls over under two.',
     },
     {
      'title': 'Returning the ORM object with no response model',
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
      'why': 'Without a response model FastAPI serialises whatever the object exposes, so a column added later is published automatically. The response model is the allowlist, and it is the only thing that keeps a hash or a token out of a response.',
     },
     {
      'title': 'Catching everything and returning 500',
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
      'why': 'A broad catch turns a validation problem into a 500, so the client retries something that will never work, and str(e) often carries a table name or an internal URL. Raise HTTPException for what the client caused, and let the handler own the rest.',
     },
     {
      'title': 'Loading a model or a pool per request',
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
      'why': 'Per-request loading turns a 40ms prediction into a 900ms one and allocates memory that the garbage collector chases. Anything expensive and stateless belongs in lifespan, exposed through a dependency so tests can still replace it.',
     },
     {
      'title': 'Running one worker with reload on in production',
      'wrong': 'uvicorn app.main:app --reload',
      'right': 'uvicorn app.main:app --host 0.0.0.0 --workers 4 --proxy-headers --timeout-graceful-shutdown 20',
      'why': '--reload watches files and restarts, which is for development. One worker means one core and one event loop, so a single blocking call takes the whole service down. And without proxy headers, every request logs the load balancer address and rate limits key on it.',
     },
     {
      'title': 'An auth middleware that reads the request body',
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
      'why': 'Reading the body in middleware consumes the stream, so the route either hangs waiting for a body that will never arrive or fails with an empty one. The token is in a header, which middleware can read safely, and the check belongs in a dependency where it can be overridden in a test and where it can use the database session.',
     },
     {
      'title': 'Wildcard CORS with credentials',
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
      'why': "A browser refuses to send cookies to a wildcard origin, so the response is rejected on the client even though the server sent a header. It also means every site on the internet can call the API from a logged-in user's browser, which is the opposite of what credentials imply. List the origins exactly, scheme and port included.",
     },
     {
      'title': 'A commit in the middle of the handler',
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
      'why': 'A commit is a point of no return. Everything after it can fail without undoing it, so a reservation that fails leaves an order that will never ship and no retry will repair it. One commit at the edge of the request, with the session dependency rolling back on any exception, keeps the unit of work atomic.',
     },
    ],
    'interview': [
     {
      'q': 'What does FastAPI use Starlette and Pydantic for?',
      'a': 'Starlette provides the ASGI application, routing, middleware and the request and response objects. Pydantic provides validation, serialisation and the JSON schema that becomes the OpenAPI document. FastAPI is the layer that reads your type annotations and wires the two together.',
     },
     {
      'q': 'How does validation actually happen?',
      'a': 'At runtime, from the annotations. A parameter annotated with a Pydantic model is parsed from the body, path and query parameters are coerced and checked against their types and Field constraints, and a failure returns a 422 with a list of errors, each naming the location and the reason. Nothing is checked at import time.',
     },
     {
      'q': 'What is the difference between async def and def in an endpoint?',
      'a': 'An async def endpoint runs on the event loop, so every await yields to other requests and any blocking call stops all of them. A def endpoint is run in a threadpool, which is safe for blocking libraries but limited to a small pool. Pick async with async libraries, or def with blocking ones, and never block inside async.',
     },
     {
      'q': 'How does Depends work, and why not just import a global?',
      'a': 'Depends declares a requirement that FastAPI resolves per request, including nested dependencies, and it can be overridden in tests through app.dependency_overrides. A global is created at import, shared across requests and impossible to replace, which makes tests need real infrastructure and makes request-scoped resources leak between requests.',
     },
     {
      'q': 'Where should a database session be created, and where should it be closed?',
      'a': 'In a dependency that yields the session, so FastAPI closes it after the response, including when the handler raises. The dependency is also the seam a test overrides. A session created at import is shared across concurrent requests, which is a correctness bug, not just a leak.',
     },
     {
      'q': 'How do you return a 409 or a 422 rather than a 500 for a business rule?',
      'a': 'Raise HTTPException with the status and a detail the client can branch on. Validation failures are already 422 from Pydantic. Anything genuinely unexpected goes to an exception handler that logs with a request id and returns a stable internal_error body without the message.',
     },
     {
      'q': 'What is a response_model for, beyond documentation?',
      'a': 'It filters and serialises the output, so only the declared fields are sent. That is what stops a password hash or an internal flag leaking when a column is added, and it keeps the documented schema and the real response identical. Without it, FastAPI serialises whatever the object exposes.',
     },
     {
      'q': 'How do you test a FastAPI app without a server?',
      'a': 'TestClient drives the ASGI app in-process, and app.dependency_overrides replaces dependencies such as the database or the current user. That gives fast tests with no ports and no external services. Keep a small marked integration suite for the SQL and anything a fake cannot prove.',
     },
     {
      'q': 'How do you load a model or a connection pool once per process?',
      'a': 'In a lifespan context manager, storing it on app.state, and expose it through a dependency so handlers do not reach for a global and tests can replace it. Note that with several workers each process loads its own copy, so the memory cost multiplies.',
     },
     {
      'q': 'A request returns 422 in production but worked locally. What do you check?',
      'a': 'The exact body the client sends, because a 422 is a validation failure and the error list names the field. Then the client version against the deployed schema, since a field that became required is a breaking change. Then content type, because a form post is not parsed as JSON. Then any proxy that rewrites the body.',
     },
     {
      'q': 'A request returns 200 from curl but the browser reports a CORS error. Where do you look first?',
      'a': 'At the preflight, not the route. The browser sends an OPTIONS with `Access-Control-Request-Method` and `Access-Control-Request-Headers` before the real request, so if the OPTIONS is answered with 405 or without `access-control-allow-origin` for that exact origin, the real request never leaves. Check that the origin matches exactly including scheme and port, that `allow_headers` lists what the client sends, and that `allow_credentials` is not paired with a wildcard origin.',
     },
     {
      'q': 'Why is offset pagination wrong for an infinite feed, and what replaces it?',
      'a': 'Because the offset counts from the top of a result set that keeps changing. A row inserted while the client pages shifts everything down, so the next page repeats a row, and a delete makes it skip one. A cursor keys on a stable unique sort such as `(created_at, id)` and asks for rows after the last one the client saw, which stays correct under inserts as long as the sort is unique and indexed.',
     },
     {
      'q': 'Where do you put an auth check: middleware or a dependency?',
      'a': 'A dependency, mounted on the router so every route below it is protected by construction. It runs inside the route, so it can be overridden in a test and can depend on the database session. Middleware cannot parse the body without consuming the stream, and it cannot be overridden per test, which is why an auth middleware tends to end up either duplicated or bypassed.',
     },
     {
      'q': 'How do you stream a large export without loading it into memory, and what breaks it in production?',
      'a': 'A `StreamingResponse` fed by an async generator that awaits an async cursor in chunks. What breaks it: a synchronous driver inside the generator, which blocks the event loop; a proxy that buffers the whole response, fixed with `X-Accel-Buffering: no`; and compression on that route. Without the proxy header the client gets one large response at the end and the streaming is invisible.',
     },
     {
      'q': 'A client retries a timed-out POST and creates a duplicate order. What do you change?',
      'a': "Add an idempotency key. The client generates one per logical request and reuses it on retry; the server claims the key under a unique constraint in the same transaction as the effect and stores the response. A replay returns the stored response, a concurrent duplicate gets 409, and a replay with a different body gets 422. Retrying alone can never fix this, because the client cannot see the server's state.",
     },
     {
      'q': 'Why can a WebSocket fan-out work in development and fail behind four workers?',
      'a': 'Because the connection registry lives in process memory, so each worker only knows its own sockets and a publish on one worker never reaches a client on another. The fix is a broker every worker subscribes to, Redis pub/sub or Postgres LISTEN, with each worker forwarding to its own connections. Sticky sessions hide it for a while and then fail on reconnect.',
     },
     {
      'q': 'What belongs in a liveness probe and what must stay out of it?',
      'a': 'Liveness answers only whether the process is alive, so it should be a constant and must not check the database: a slow database would otherwise restart every instance at once. Readiness is where dependencies belong, because it decides whether traffic is routed here, and it must fail as soon as shutdown starts so a rolling deploy drains instead of dropping requests.',
     },
     {
      'q': 'You add a Redis counter to rate limit an endpoint and the limit is exceeded by exactly the worker count. Why?',
      'a': "The counter is per process, not shared, so each worker allows the full limit and the effective ceiling is workers times the limit. Move the counter to a shared store with an atomic increment and an expiry on the window, and key it by API key or user so one client cannot spend another's budget.",
     },
     {
      'q': 'What does BackgroundTasks guarantee, and when is it the wrong tool?',
      'a': 'It guarantees the function runs after the response is sent, in the same process, and nothing else. No persistence, no retry, no visibility. It is wrong for anything the business must not lose, such as a payment event or a receipt, which needs a durable queue message and an outbox row committed with the state change.',
     },
     {
      'q': 'Why does a test pass alone and fail when the whole suite runs?',
      'a': 'Usually shared state: a dependency override left in place, a module-level client, or lifespan never having run because `TestClient` was used without a context manager. Overrides should be cleared in a fixture, and anything that depends on startup state needs the context manager so the lifespan actually executes.',
     },
     {
      'q': 'Where should the transaction commit happen in a request, and what does committing early cost you?',
      'a': 'Once, at the end of the unit of work, in the dependency that owns the session. Committing mid-handler means a later failure leaves a partial write that no retry repairs, and it breaks the ability to roll back across several statements. Flush when you need an id; commit when the work is done.',
     },
     {
      'q': 'A response model is set but the payload is still slow for a 5,000-row list. What now?',
      'a': 'The cost is serialisation, not the query. Every field of every nested model is validated and dumped in Python, so for a hot list endpoint return a plain dict built from selected columns, or paginate. Check the relationship loading too: `from_attributes` plus an unloaded relationship turns one query into five thousand.',
     },
    ],
    'practice': [
     {
      'task': 'Build an orders API with Pydantic input and output models, a session dependency, one exception handler with a request id, and tests that run without a database.',
      'good': 'A 422 that names the failing field, a response with no extra columns, and a suite that finishes in seconds with no Postgres. A good answer also shows /docs and the generated OpenAPI JSON.',
     },
     {
      'task': 'Take a synchronous function that sleeps or calls an HTTP API and put it behind an endpoint correctly: first as a def endpoint, then as async with an async client, and measure both under ten concurrent requests.',
      'good': 'Numbers showing the async version serving ten requests in about the time of one, and the blocked version taking ten times as long. That measurement is the answer to the interview question.',
     },
     {
      'task': 'Add auth to a service with a dependency that verifies a JWT and enforces a scope, protect a router by construction, and override the dependency in a test.',
      'good': 'An unauthenticated request gets 401, a request without the scope gets 403, and the test suite needs no token service. Ownership enforced in SQL, returning 404 rather than 403.',
     },
    ],
    'next': [
     ('FastAPI documentation', 'https://fastapi.tiangolo.com/'),
     ('FastAPI, async and concurrency', 'https://fastapi.tiangolo.com/async/'),
     ('Pydantic v2 documentation', 'https://docs.pydantic.dev/latest/'),
     ('Uvicorn deployment settings', 'https://www.uvicorn.org/settings/'),
    ],
}
