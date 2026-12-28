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

class OrderOut(BaseModel):
    id: int
    total: float
    status: str

router = APIRouter(prefix="/orders", tags=["orders"])

@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def create_order(body: OrderIn) -> OrderOut:
    order = await service.create(body)
    return order      # filtered to OrderOut: no extra columns reach the client''', 'lang': 'python'},
        {'name': 'Pydantic models: validation and serialisation in one place',
         'body': 'A Pydantic model is a class whose annotations are validated at runtime. Field constraints, nested models, lists, enums and defaults all produce a 422 with a list of errors that names the field and the reason, so the client knows what to fix without reading your code. The same model serialises the response, so what you validate and what you send cannot drift. Two habits: keep separate models for input and output, because they are different contracts, and use `model_config` rather than a custom validator for anything the library already supports.',
         'code': '''from enum import Enum
from pydantic import BaseModel, Field, EmailStr

class Status(str, Enum):
    pending = "pending"
    paid = "paid"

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
         'code': '''from fastapi import Depends, Header, HTTPException

async def get_db():
    async with SessionLocal() as session:
        yield session                      # closed after the response

async def current_user(authorization: str = Header(...), db=Depends(get_db)) -> User:
    user = await verify_token(authorization, db)
    if not user:
        raise HTTPException(status_code=401, detail="bad_token")
    return user

@router.get("/me")
async def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email}''', 'lang': 'python'},
        {'name': 'async def versus def: the blocking trap',
         'body': 'An `async def` endpoint runs on the event loop, so anything inside it that blocks on IO without awaiting stops every other request in that worker: a `requests.get`, a synchronous database driver, `time.sleep`, a large CPU loop, a file read on a slow disk. A plain `def` endpoint is run in a threadpool, which is safe for blocking libraries but limited to a small number of threads. The rule that follows: use `async def` with async libraries, or `def` with blocking ones, and never mix a blocking call into an async endpoint. If you must, wrap it in `run_in_threadpool` and know you are spending a thread.',
         'code': '''import httpx
from fastapi.concurrency import run_in_threadpool

@router.get("/slow-but-safe")
async def slow():
    async with httpx.AsyncClient() as client:          # awaits, does not block
        r = await client.get("https://api.example.com/rates", timeout=2)
    return r.json()

@router.get("/legacy")
async def legacy():
    # a synchronous client inside async code: this blocks the whole worker
    import requests
    return await run_in_threadpool(requests.get, "https://api.example.com/rates")''', 'lang': 'python'},
        {'name': 'Errors: HTTPException, handlers, and a body clients can read',
         'body': 'Raise `HTTPException` for anything the client caused, with a status code and a detail, and FastAPI turns it into the documented error shape. For anything unexpected, register an exception handler so the response is a stable JSON body with a request id rather than a stack trace. Validation errors are already handled, and their shape is worth knowing because clients branch on it: a list of errors, each with a location path and a message. One rule: do not catch an exception only to re-raise it as a 500 with the message attached, which is how internal details reach the internet.',
         'code': '''from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

@router.get("/{order_id}", response_model=OrderOut)
async def get_order(order_id: int, db=Depends(get_db), user=Depends(current_user)):
    order = await repo.by_id(db, order_id, user.id)
    if not order:
        raise HTTPException(status_code=404, detail="not_found")   # do not confirm it exists
    return order

@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled", extra={"request_id": request.state.id})
    return JSONResponse(status_code=500, content={"error": "internal_error", "requestId": request.state.id})''', 'lang': 'python'},
        {'name': 'Auth: the OAuth2 dependency and what it actually verifies',
         'body': 'FastAPI ships `OAuth2PasswordBearer`, which reads the bearer token and gives you the dependency pattern the docs use, but it verifies nothing by itself: you verify the token in your own dependency. That means checking the signature, the expiry and the audience, then loading the user. Put the authorisation next to the data: query with the user id in the where clause rather than fetching a row and comparing afterwards. Scopes are a list on the token and a `Security` dependency on the route, and they are coarse: a per-object check still belongs in the query.',
         'code': '''from fastapi import Security
from fastapi.security import OAuth2PasswordBearer, SecurityScopes

oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/token", scopes={"orders:write": "create orders"})

async def user_with_scopes(security: SecurityScopes, token: str = Security(oauth2), db=Depends(get_db)):
    claims = decode_jwt(token)                 # signature, exp, aud checked here
    missing = set(security.scopes) - set(claims.get("scopes", []))
    if missing:
        raise HTTPException(status_code=403, detail="missing_scope")
    return await load_user(db, claims["sub"])

@router.post("", dependencies=[Security(user_with_scopes, scopes=["orders:write"])])
async def create_order(body: OrderIn):
    ...''', 'lang': 'python'},
        {'name': 'Lifespan, background work, tests and the production run',
         'body': 'Four things that decide whether the service behaves outside your laptop. `lifespan` loads what must exist once per process, such as a model or a connection pool, and closes it on shutdown. `BackgroundTasks` runs work after the response is sent, which is right for an email and wrong for anything that must not be lost, because it dies with the process. `TestClient` exercises the app without a server, and dependency overrides make a fake database one line. In production, run several uvicorn workers, honour proxy headers, and give the container a shutdown grace period so in-flight requests finish.',
         'code': '''from contextlib import asynccontextmanager
from fastapi import BackgroundTasks

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.model = load_model("model.onnx")      # once per process
    app.state.pool = await create_pool(env.DATABASE_URL)
    yield
    await app.state.pool.close()

app = FastAPI(lifespan=lifespan)

@router.post("/orders", status_code=201)
async def create(body: OrderIn, bg: BackgroundTasks):
    order = await service.create(body)
    bg.add_task(send_receipt, order.id)             # after the response
    return order

# tests, no server, no real database
client = TestClient(app)
app.dependency_overrides[get_db] = lambda: FakeSession()
assert client.post("/orders", json=bad).status_code == 422''', 'lang': 'python'},
    ],
    'worked': [
        {'title': 'An orders endpoint with one declaration per contract',
         'problem': 'A Flask endpoint validates a JSON body with a dozen ifs, returns a database row with the password hash still in it, and documents itself in a wiki page that is six months old. The mobile client was written against that wiki page.',
         'steps': [
             {'text': 'Write the input model with the constraints the business rule actually has, and let Pydantic produce the 422.', 'code': '''class OrderIn(BaseModel):
    items: list[Item] = Field(min_length=1)
    coupon: str | None = None

class OrderOut(BaseModel):
    id: int
    total: float
    status: Status'''},
             {'text': 'Declare the response model, so the ORM row is filtered to the contract and the hash cannot leak.', 'code': '''@router.post("", response_model=OrderOut, status_code=201)
async def create(body: OrderIn, user=Depends(current_user), db=Depends(get_db)):
    return await service.create(db, body, user.id)'''},
             {'text': 'Map expected business failures to status codes with HTTPException, and leave everything else to the handler.', 'code': '''if not stock.ok:
    raise HTTPException(status_code=409, detail={"error": "out_of_stock", "skus": stock.missing})
if coupon_expired:
    raise HTTPException(status_code=422, detail={"error": "coupon_expired"})'''},
         ],
         'final': 'The endpoint is nine lines, the contract is three declarations, and /docs shows the client exactly what it will get. The hash cannot leak because it is not in the response model, and a bad body returns a 422 that names the field rather than a 500.'},
        {'title': 'A scoring service that loads the model once and never blocks',
         'problem': 'A data team wrapped a scikit model in a Flask endpoint, loading it per request. Latency was 900ms and memory grew until the box restarted nightly. The first FastAPI rewrite made it worse, because the endpoint was async and the scoring call was synchronous.',
         'steps': [
             {'text': 'Load the model once at startup and keep it on app.state, so it is warm before the first request.', 'code': '''@asynccontextmanager
async def lifespan(app):
    app.state.model = joblib.load("model.joblib")
    yield'''},
             {'text': 'Expose it through a dependency, so tests can swap it and handlers do not reach for a global.', 'code': '''def get_model(request: Request):
    return request.state.model

@router.post("/score")
async def score(body: ScoreIn, model=Depends(get_model)):
    ...'''},
             {'text': 'Run the CPU-bound prediction in the threadpool rather than on the event loop, and cap the work with a semaphore.', 'code': '''scores = await run_in_threadpool(model.predict_proba, X)
# with a semaphore of 4 so ten concurrent calls queue instead of thrashing''', },
             {'text': 'Batch the input in the model call, so one request with 200 rows costs one prediction rather than 200.', 'code': '''X = build_matrix(body.transactions)   # (n, f)
return {"scores": scores[:, 1].tolist()}'''},
         ],
         'final': 'Latency dropped from 900ms to 40ms for a single row and the memory is flat, because the model is loaded once and the CPU work no longer blocks the loop. The semaphore is the part people skip, and it is what stops a burst from turning into a queue that times out.'},
        {'title': 'Auth and ownership that cannot be forgotten',
         'problem': 'Three endpoints, one of which forgot the token check, and all three fetch by id without checking the owner. A reviewer finds that any authenticated user can read any order, and one endpoint has no auth at all.',
         'steps': [
             {'text': 'Put the token check in a dependency, and mount it on the router so every route below it is protected by construction.', 'code': '''router = APIRouter(prefix="/orders", dependencies=[Depends(current_user)])'''},
             {'text': 'Where the handler needs the user, depend on it directly rather than reading the header again.', 'code': '''async def get_order(order_id: int, user=Depends(current_user), db=Depends(get_db)):'''},
             {'text': 'Enforce ownership in the query, and return 404 rather than 403 so the existence of another user order is not confirmed.', 'code': '''row = await db.fetchrow("select * from orders where id=$1 and user_id=$2", order_id, user.id)
if row is None:
    raise HTTPException(404, "not_found")'''},
         ],
         'final': 'Every route under the router is authenticated, ownership is a where clause, and a missing row and someone else row are indistinguishable from outside. The dependency is also the thing a test overrides, so the auth path has tests without a real token service.'},
        {'title': 'Tests that do not need a database or a server',
         'problem': 'The test suite for the API needs Postgres, a running uvicorn and a seeded fixture, takes four minutes, and fails on a laptop with a different database version. Most of the team stopped running it before pushing.',
         'steps': [
             {'text': 'Override the database dependency with a fake that implements the three methods the handlers use.', 'code': '''app.dependency_overrides[get_db] = lambda: FakeSession(orders=[...])'''},
             {'text': 'Drive the app with TestClient, asserting on status and body rather than on internal calls.', 'code': '''client = TestClient(app)
r = client.post("/orders", json={"items": [{"sku": "A1", "qty": 1}]}, headers={"Authorization": "Bearer test"})
assert r.status_code == 201 and r.json()["status"] == "pending"'''},
             {'text': 'Keep one integration test against a real database, marked and run in CI only, for the SQL that the fake cannot prove.', 'code': '''@pytest.mark.integration
async def test_ownership_sql(pg): ...'''},
         ],
         'final': 'The unit suite runs in four seconds with no external services, and the one integration test covers the part a fake cannot: the SQL. That split is why the team runs the fast suite on every save.'},
    ],
    'mistakes': [
        {'title': 'A blocking call inside an async endpoint',
         'wrong': '''@app.get("/rates")
async def rates():
    return requests.get("https://api.example.com/rates").json()''',
         'right': '''@app.get("/rates")
async def rates():
    async with httpx.AsyncClient() as c:
        return (await c.get("https://api.example.com/rates", timeout=2)).json()''',
         'why': 'The event loop cannot switch tasks while a synchronous call is running, so one slow upstream call stops every other request in that worker. The endpoint looks fine in a single-request test and falls over under two.'},
        {'title': 'Returning the ORM object with no response model',
         'wrong': '''@app.get("/users/{id}")
async def get(id: int, db=Depends(get_db)):
    return await db.get(User, id)      # password_hash included''',
         'right': '''@app.get("/users/{id}", response_model=UserOut)
async def get(id: int, db=Depends(get_db)):
    return await db.get(User, id)''',
         'why': 'Without a response model FastAPI serialises whatever the object exposes, so a column added later is published automatically. The response model is the allowlist, and it is the only thing that keeps a hash or a token out of a response.'},
        {'title': 'Catching everything and returning 500',
         'wrong': '''try:
    order = await service.create(body)
except Exception as e:
    return JSONResponse(status_code=500, content={"error": str(e)})''',
         'right': '''order = await service.create(body)   # raise HTTPException for client errors
# unexpected errors go to the registered handler, which logs and hides the detail''',
         'why': 'A broad catch turns a validation problem into a 500, so the client retries something that will never work, and str(e) often carries a table name or an internal URL. Raise HTTPException for what the client caused, and let the handler own the rest.'},
        {'title': 'Loading a model or a pool per request',
         'wrong': '''def get_model():
    return joblib.load("model.joblib")     # every request''',
         'right': '''@asynccontextmanager
async def lifespan(app):
    app.state.model = joblib.load("model.joblib")
    yield''',
         'why': 'Per-request loading turns a 40ms prediction into a 900ms one and allocates memory that the garbage collector chases. Anything expensive and stateless belongs in lifespan, exposed through a dependency so tests can still replace it.'},
        {'title': 'Running one worker with reload on in production',
         'wrong': '''uvicorn app.main:app --reload''',
         'right': '''uvicorn app.main:app --host 0.0.0.0 --workers 4 --proxy-headers --timeout-graceful-shutdown 20''',
         'why': '--reload watches files and restarts, which is for development. One worker means one core and one event loop, so a single blocking call takes the whole service down. And without proxy headers, every request logs the load balancer address and rate limits key on it.'},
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
