# -*- coding: utf-8 -*-
"""Deep page: Function calling and structured outputs."""

PAGE = {
 "title": "Function calling and structured outputs",
 "standfirst": "The moment a model can call your code, its output stops being text and becomes input. Everything here is about treating it that way.",
 "what": {
  "plain": "Function calling is how a model asks your program to do something: it returns a structured request naming a tool and its arguments, and your code decides whether to run it. Structured output is the same idea without the action, a response forced into a schema you can parse.",
  "picture": "A customer asks where order 4471 is. The model does not guess: it returns a call to get_order with id 4471, your code queries the database, hands back the status, and the model writes the sentence. The database was never exposed to the model.",
  "aside": "You will use this every week: every agent, every extraction pipeline and every assistant that reads real data is this loop with more tools bolted on.",
 },
 "why": {
  "problem": "A model that can only produce text cannot look anything up, and a model that can run anything is a security incident waiting for a prompt. The tool schema is the boundary: it says what can be asked for, and your code keeps the authority to refuse.",
  "before": "Before tool calling, integrations were regex over model output and hope: parse the JSON, find the order id, call the API. The schema moved that contract into the request, so the model's output became checkable and the failure became catchable.",
  "aside": "The design pattern is old: a typed interface between a planner and an executor. What changed is that the planner is now statistical, so the validation layer carries more weight.",
 },
 "concepts": [
  {"name": "A tool is a schema, not a function",
   "body": "The model never sees your code. It sees a name, a description and a JSON Schema of the arguments, and everything it can get wrong lives in those three fields. So the description is API documentation written for a reader who cannot ask a follow-up question: it says what the tool does, when to use it, when not to, and what comes back. Name the tool for the job rather than the endpoint (`get_order`, not `orders_v2`). Describe every parameter, because an undescribed string is where the model puts a sentence, and prefer an enum to a free string whenever the set of values is known. Mark `additionalProperties: false` so an invented field is rejected instead of ignored. A worked contrast: `search(query: string)` gets called with an order id and returns nothing, while `get_order(order_id: integer)` with the description \"the numeric order number, digits only, never the customer name\" gets the right argument on the first turn. The schema is also the security boundary: a capability that is not in it cannot be asked for, which is a stronger guarantee than an instruction in the system prompt.",
   "code": r"""tools = [
    {
        "type": "function",
        "function": {
            "name": "get_order",
            "description": (
                "Look up one order by its numeric id. Use only when the customer "
                "gives an order id or you already have one from a previous call. "
                "Returns status, total and the last tracking event."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "integer",
                        "description": "The order number, digits only, never the customer name",
                    }
                },
                "required": ["order_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_policy",
            "description": "Search the refund policy. Use before quoting any rule.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "A short question, not a keyword list"},
                    "region": {"type": "string", "enum": ["IN", "US", "EU"]},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
]""",
   "lang": "python"},

  {"name": "The loop: call, execute, return, continue",
   "body": "One turn produces tool calls, your code runs them, appends the results as tool messages, and calls the model again with the whole conversation. Three details decide whether the loop works. The assistant message that carried the calls must be appended verbatim, because the provider matches each result to a call id and rejects a conversation where the ids do not line up. Each result goes back as a message tagged with that id, as data rather than as an exception, so the model can retry with different arguments or tell the user honestly. And the loop needs a cap: a step limit, a wall-clock timeout and a token budget, because a model that keeps calling a tool that keeps returning an error will keep going. When the cap is hit, answer with what you have and say so, rather than returning a stack trace. Every step is a full request with the growing history, so the cost of a five-step loop is not five times a one-step call.",
   "code": r"""import json

MAX_STEPS = 6

def run_turn(client, model, messages, tools, dispatch):
    for step in range(MAX_STEPS):
        resp = client.chat.completions.create(
            model=model, messages=messages, tools=tools, tool_choice="auto"
        )
        msg = resp.choices[0].message
        messages.append(msg)                     # verbatim, ids included
        if not msg.tool_calls:
            return msg.content                   # done: the model answered in text

        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
                result = dispatch(call.function.name, args)
                payload = {"ok": True, "result": result}
            except Exception as exc:             # a failure is data, not a crash
                payload = {"ok": False, "error": str(exc), "hint": "fix the arguments or ask the user"}
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,          # the id is what pairs result to call
                "content": json.dumps(payload),
            })

    return "I could not finish that in the steps I am allowed. Here is what I found so far."

# the caller passes a deadline as well: a cap on steps is not a cap on time
# started = time.monotonic();  if time.monotonic() - started > 20: break""",
   "lang": "python"},

  {"name": "Validate arguments like any other untrusted input",
   "body": "The arguments come from a language model, which means they are attacker-influenced input: a page the model read, a customer message, a tool result from somewhere else. So the dispatcher validates before it acts. Types and ranges come first, because a negative id or a date in 1970 is a bug you can catch for free. Existence and ownership come second, in the query rather than after it: `where id = $1 and user_id = $2`, so another tenant's order is indistinguishable from a missing one. Strings that reach SQL, a shell, a file path or a URL are the dangerous ones, and the answer is never escaping at the boundary of the model: it is parameterised queries, an allow-listed host, a resolved path inside a fixed root. When validation fails, return the error with the field name and the expected shape, because that message is what the model uses to correct itself on the next step.",
   "code": '''from urllib.parse import urlsplit
from pydantic import BaseModel, Field, ValidationError

def http_get(url, timeout):
    return {"status": 200}          # stands in for the real client

from pydantic import BaseModel, Field, ValidationError

class GetOrder(BaseModel):
    order_id: int = Field(gt=0, lt=10**9)

class FetchUrl(BaseModel):
    url: str

ALLOWED_HOSTS = {"status.example.com", "docs.example.com"}

def dispatch(name, args, user, db):
    if name == "get_order":
        try:
            a = GetOrder(**args)
        except ValidationError as exc:
            return {"error": "bad_arguments", "detail": exc.errors()}
        row = db.fetchone(
            "select id, status from orders where id = $1 and user_id = $2", a.order_id, user["id"]
        )
        return row or {"error": "not_found"}

    if name == "fetch_url":
        a = FetchUrl(**args)
        host = urlsplit(a.url).hostname
        if host not in ALLOWED_HOSTS:            # allow-list, not a deny-list
            return {"error": "host_not_allowed", "host": host}
        return http_get(a.url, timeout=5)

    return {"error": "unknown_tool", "name": name}''',
   "lang": "python"},

  {"name": "Parallel calls, partial failure, and order",
   "body": "One turn can contain several tool calls, and the provider gives no guarantee about their order or their independence. Two rules follow. Reads can run together: issue them concurrently with a timeout each, and keep every result matched to its call id, because the results array order is not the model's reasoning order. Writes should not run together unless you have decided that they are independent, since a refund and a cancellation for the same order are not. Partial failure is the normal case, not the exception: one lookup succeeds and one times out, so the failing one goes back as an error object with a hint and the model answers with what it has. What you must not do is drop a failed call silently, because the model will then answer as if it succeeded, which is the hallucination nobody can trace later.",
   "code": '''import asyncio, json

async def dispatch_async(name, args, ctx):
    return {"tool": name, "args": args}      # stands in for the real dispatcher

import asyncio, json

async def call_tool(name, args, ctx):
    try:
        return {"ok": True, "result": await asyncio.wait_for(dispatch_async(name, args, ctx), timeout=8)}
    except asyncio.TimeoutError:
        return {"ok": False, "error": "timeout", "hint": "retry once, then tell the user"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

async def run_calls(msg, ctx, messages):
    calls = msg.tool_calls
    results = await asyncio.gather(*(call_tool(c.function.name, json.loads(c.function.arguments), ctx) for c in calls))
    for call, result in zip(calls, results):
        messages.append({
            "role": "tool",
            "tool_call_id": call.id,
            "content": json.dumps(result),
        })
    return messages

# writes are not gathered blindly: a refund and a cancel for the same order are ordered
# writes = [c for c in calls if c.function.name in WRITE_TOOLS]
# if writes: run them one at a time, in the order the model asked''',
   "lang": "python"},

  {"name": "Structured output: force the shape",
   "body": "For extraction you do not want an action, you want a response that matches a schema. There are three levels of enforcement and it matters which one you have. Plain JSON mode guarantees the output parses as JSON and nothing else: the fields are whatever the model decided. A strict schema mode constrains generation to the schema, so required fields are present, types are right and additional properties are impossible. A hand-rolled parser is the third level, and it is what people build when they assume the first is the second. Strict modes come with restrictions: every property required, `additionalProperties: false`, and a subset of JSON Schema, so the schema you wanted has to be reshaped into the schema the mode accepts. What none of them give you is semantic correctness: a schema-valid extraction can still name the wrong person, which is why the validation on the other side of the model still exists.",
   "code": '''import openai
from typing import Literal
from pydantic import BaseModel

client = openai.OpenAI()
MODEL = "your-model-id"                 # from the provider's model list
invoice_text = "Invoice 4471: 2 x A1 at 649.50 INR, total 1299.00"

from pydantic import BaseModel
from typing import Literal

class LineItem(BaseModel):
    sku: str
    qty: int
    unit_price: float

class Invoice(BaseModel):
    invoice_number: str
    currency: Literal["INR", "USD", "EUR"]
    total: float
    items: list[LineItem]
    needs_review: bool

resp = client.beta.chat.completions.parse(
    model=MODEL,
    messages=[
        {"role": "system", "content": "Extract the invoice. Use null-free defaults: needs_review true when a field is unclear."},
        {"role": "user", "content": invoice_text},
    ],
    response_format=Invoice,          # pydantic model -> strict json_schema
)
invoice = resp.choices[0].message.parsed     # validated instance, or None on a refusal
if invoice is None:
    raise RuntimeError("model refused: %s" % resp.choices[0].message.refusal)

# every field required is a feature: it forces you to model "unknown" explicitly
# rather than hoping an optional field is absent''',
   "lang": "python"},

  {"name": "Constrained decoding and schema adherence",
   "body": "A schema in the prompt is a request; constrained decoding is enforcement. At each token, the sampler masks every token that would make the output invalid against the compiled schema or grammar, so the sequence cannot leave the language of valid JSON, the enum, or the regular expression. That is why a strict mode can promise a parseable object: the invalid tokens were never available. The price is visible in three places. Latency and cost go up slightly, because compiling a schema into a grammar is work and the mask is applied per token. Some schemas are not expressible, so the mode rejects them at request time rather than silently ignoring a keyword. And the guarantee is syntactic only: `{\"status\": \"cancelled\"}` is perfectly valid for an order that shipped, so constrained decoding removes the parse failure and leaves the reasoning failure untouched. Treat it as the type checker, not the test suite.",
   "code": '''import json, openai

client = openai.OpenAI()
MODEL = "your-model-id"

import json

# the same schema, three ways it is enforced
SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["pending", "paid", "shipped", "cancelled"]},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["status", "confidence"],
    "additionalProperties": False,
}

# 1. prompt only: a request, and the model may wrap it in prose
prompt_only = "Reply with JSON matching: " + json.dumps(SCHEMA)

# 2. json mode: the bytes parse, the shape does not have to match
resp_json = client.chat.completions.create(
    model=MODEL, messages=[{"role": "user", "content": prompt_only}],
    response_format={"type": "json_object"},
)

# 3. schema-constrained decoding: invalid tokens are masked, so shape is guaranteed
resp_strict = client.chat.completions.create(
    model=MODEL, messages=[{"role": "user", "content": prompt_only}],
    response_format={
        "type": "json_schema",
        "json_schema": {"name": "status", "strict": True, "schema": SCHEMA},
    },
)

# what is still yours to check, because no grammar can:
#   is "shipped" true for this order? is 0.99 confidence earned?
payload = json.loads(resp_strict.choices[0].message.content)''',
   "lang": "python"},

  {"name": "Tools have side effects, so they need permissions",
   "body": "Reading is cheap to get wrong; sending, refunding and deleting are not. Split the tool set into reads and writes, and let the write set be small, allow-listed per role and per tenant, and unreachable from anything the model merely read. The dispatcher is the enforcement point, not the prompt: a tool that is not in the schema for this turn cannot be called at all, and a write that is in the schema still needs a check against the user and the arguments. Log the arguments before the effect, because an audit trail written after a failure is a guess. The threat to design against is indirect prompt injection: a refund policy document, an email or a web page that the model reads and that contains instructions. A read tool that returns text is a channel for those instructions, which is exactly why the write path cannot depend on the model having been persuaded.",
   "code": '''NAMES = ("get_order", "search_policy", "get_tracking", "issue_refund", "send_email", "cancel_order")

ALL_TOOLS = [{"type": "function", "function": {"name": n}} for n in NAMES]
HANDLERS = {n: (lambda **kw: {"ok": True}) for n in NAMES}

def preview(name, args):
    return {"tool": name, "args": args, "effect": "shown to the user before it runs"}

READ_TOOLS = {"get_order", "search_policy", "get_tracking"}
WRITE_TOOLS = {"issue_refund", "send_email", "cancel_order"}

def dispatch(name, args, ctx):
    if name in READ_TOOLS:
        return HANDLERS[name](**args, tenant=ctx.tenant_id)

    if name in WRITE_TOOLS:
        if name not in ctx.allowed_tools:                 # per role, per tenant
            return {"error": "tool_not_permitted", "tool": name}
        if not ctx.approval.matches(name, args):          # human approval bound to these args
            return {"error": "needs_approval", "preview": preview(name, args)}
        ctx.audit.write(user=ctx.user_id, tool=name, args=args)   # before the effect
        return HANDLERS[name](**args, tenant=ctx.tenant_id)

    return {"error": "unknown_tool", "name": name}

def tools_for(ctx):
    # the schema offered this turn is already the permission boundary
    names = READ_TOOLS | (WRITE_TOOLS & ctx.allowed_tools)
    return [t for t in ALL_TOOLS if t["function"]["name"] in names]''',
   "lang": "python"},

  {"name": "Confirmation for destructive actions",
   "body": "A write that spends money, messages a person or deletes something gets a human in the loop, and the loop has to be designed rather than bolted on. The shape that works is two-phase: the first call produces a preview of exactly what would happen (amount, recipient, item), the user approves that preview, and the second call executes with an approval token bound to a hash of the arguments. Binding matters because otherwise the model can be persuaded to change the amount between approval and execution. The token expires, is single-use, and names the user who approved it. For anything reversible, offer undo rather than asking twice; for anything irreversible, the preview has to state what cannot be undone. And the approval is not a chat message the model writes: it is a record your backend creates when a human clicks, because a model that can produce the words \"user approved\" has not obtained approval.",
   "code": '''import hashlib, hmac, json, time

import hashlib, hmac, time

def args_hash(name, args):
    return hashlib.sha256((name + json.dumps(args, sort_keys=True)).encode()).hexdigest()

def issue_approval(name, args, user_id, secret, ttl=300):
    payload = "%s:%s:%d" % (args_hash(name, args), user_id, int(time.time()) + ttl)
    sig = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
    return {"payload": payload, "sig": sig}

def check_approval(name, args, user_id, approval, secret):
    expected = hmac.new(secret, approval["payload"].encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, approval["sig"]):
        return False                                   # tampered
    digest, approved_by, expiry = approval["payload"].split(":")
    if approved_by != user_id or int(expiry) < time.time():
        return False                                   # wrong user, or expired
    return digest == args_hash(name, args)             # bound to these exact arguments

# the model's first attempt comes back as a preview, never as an executed refund:
# {"error": "needs_approval",
#  "preview": {"tool": "issue_refund", "order_id": 4471, "amount": 1299, "currency": "INR"}}''',
   "lang": "python"},

  {"name": "Idempotency: the model will retry",
   "body": "Agents retry, users double-click, and networks duplicate, so a write tool that is not idempotent turns one intent into two refunds. The key cannot come from the model, because the model may phrase the same intent differently on the second attempt and produce a different key. Derive it from the intent instead: the user, the object, the amount and a stated intent, hashed. Store the key with the result under a unique constraint, and on a replay return the stored result rather than performing the work again. That gives at-most-once effects with at-least-once attempts, which is the combination you actually want. Two details are easy to miss: the insert of the key and the effect have to commit together, or a crash between them leaves a key with no result and a retry that does nothing; and the key has a lifetime, because a refund key that is still valid a year later blocks a genuine second refund.",
   "code": '''import hashlib, json

import hashlib

def intent_key(user_id, name, args):
    raw = "%s|%s|%s" % (user_id, name, json.dumps(args, sort_keys=True))
    return hashlib.sha256(raw.encode()).hexdigest()[:32]

def issue_refund(order_id, amount, idem_key, db, gateway):
    row = db.fetchone("select id, state from refunds where idem_key = $1", idem_key)
    if row:
        return {"refund_id": row["id"], "replayed": True, "state": row["state"]}

    with db.transaction():                       # key and effect commit together
        refund_id = gateway.refund(order_id, amount, idempotency_key=idem_key)
        db.execute(
            "insert into refunds (idem_key, id, state, created_at) values ($1,$2,$3, now())",
            idem_key, refund_id, "created",
        )
    return {"refund_id": refund_id, "replayed": False, "state": "created"}

# the unique index is the real guard under concurrency:
# create unique index refunds_idem_key on refunds (idem_key);''',
   "lang": "python"},

  {"name": "Streaming with tools",
   "body": "Streaming changes the shape of a tool call. The text arrives as deltas, and a tool call arrives as fragments: the name in one chunk, then pieces of the JSON arguments across many, with an index that says which call each fragment belongs to. So nothing may be executed on a partial argument string, because `{\"amount\": 12` is not a number yet and `{\"order_id\": 4` is not the id it will become. The pattern is to accumulate fragments per call index, treat the call as complete when the stream ends or the provider signals the finish reason, then validate and execute exactly as in the non-streaming path. What streaming buys you is the interface: the user sees the assistant say \"checking that order\" and a spinner on the tool, instead of a silent pause. What it costs is a second code path, so keep one dispatcher and one validator and let only the accumulation differ.",
   "code": r"""import json

def stream_turn(client, model, messages, tools):
    with client.chat.completions.stream(model=model, messages=messages, tools=tools) as stream:
        partial = {}                       # index -> {"name": str, "args": str}
        for event in stream:
            if event.type == "content.delta":
                print(event.delta, end="", flush=True)      # text to the user
            elif event.type == "tool_calls.delta":
                for d in event.delta:
                    slot = partial.setdefault(d.index, {"name": "", "args": ""})
                    if d.function and d.function.name:
                        slot["name"] += d.function.name
                    if d.function and d.function.arguments:
                        slot["args"] += d.function.arguments
        final = stream.get_final_completion()

    calls = []
    for index, slot in sorted(partial.items()):
        args = json.loads(slot["args"] or "{}")      # only now is it valid JSON
        calls.append({"index": index, "name": slot["name"], "args": args})
    return final, calls

# never dispatch inside the delta loop: at that point "amount": 12 may still
# become 1299, and a refund executed on a partial number is a real loss""",
   "lang": "python"},

  {"name": "The token cost of schemas",
   "body": "Every tool schema is input tokens on every request, in every step of the loop, and it is paid again with the whole conversation attached. Forty tools with careful descriptions is easily four to eight thousand tokens before the user has said anything, and a five-step loop pays that five times. Three things follow. Keep the schemas short: one clear sentence per tool, a parameter description only where the name is not obvious, and no examples that repeat the same shape. Offer fewer tools per turn by shortlisting: retrieve the five or ten that fit the request and send only those, which also improves tool choice because the model has less to confuse. And use the provider's prompt caching for the stable prefix, so the tool block and the system prompt are billed at the cached rate after the first call. Measure cost per completed task, not per request, because a cheaper model that takes three extra steps is often the expensive one.",
   "code": '''import json, tiktoken

def load_tools():
    return [{"type": "function", "function": {"name": "tool_%d" % i, "description": "d"}} for i in range(40)]

def shortlist(tools, query, k):
    return tools[:k]                    # a real one scores by description overlap

import tiktoken

enc = tiktoken.get_encoding("o200k_base")

def schema_tokens(tools):
    return sum(len(enc.encode(json.dumps(t))) for t in tools)

all_tools = load_tools()                     # 40 tools, long descriptions
short = shortlist(all_tools, query="where is my order", k=6)

print("all tools:  %d tokens per request" % schema_tokens(all_tools))
print("shortlist:  %d tokens per request" % schema_tokens(short))

# a five step loop sends the block five times, plus the growing history:
#   cost = steps * (system + tools + history)
#
# and the cache makes the stable prefix cheap after the first call:
#   "cache_control": {"type": "ephemeral"}  on the tool block, provider dependent''',
   "lang": "python"},

  {"name": "Provider differences you cannot design around",
   "body": "The loop is the same everywhere and the wire format is not. OpenAI returns `tool_calls` on the assistant message and expects a `tool` role message with a matching `tool_call_id`. Anthropic returns `tool_use` blocks in the content array and expects a user message containing `tool_result` blocks, with an `is_error` flag that is the cleanest way to return a failure. Gemini takes `functionDeclarations` and returns `functionCall` parts, with its own notion of when a schema is allowed. Structured output support differs the same way: strict schema on one provider, a JSON mode plus your own validation on another, a grammar or a response schema on a third. So keep the provider behind one interface: your own message type, your own tool definition, and an adapter per provider that translates both ways. The thing to avoid is the provider's convenience object leaking into your domain code, because migrating then means rewriting the dispatcher, the validators and the tests together.",
   "code": '''import json

from dataclasses import dataclass

@dataclass
class ToolCall:
    id: str
    name: str
    args: dict

@dataclass
class Turn:
    text: str | None
    calls: list

def from_openai(resp) -> Turn:
    msg = resp.choices[0].message
    calls = [ToolCall(c.id, c.function.name, json.loads(c.function.arguments or "{}"))
             for c in (msg.tool_calls or [])]
    return Turn(text=msg.content, calls=calls)

def from_anthropic(resp) -> Turn:
    text, calls = None, []
    for block in resp.content:
        if block.type == "text":
            text = (text or "") + block.text
        elif block.type == "tool_use":
            calls.append(ToolCall(block.id, block.name, block.input))
    return Turn(text=text, calls=calls)

def tool_result_message(provider, call, payload, ok=True):
    if provider == "openai":
        return {"role": "tool", "tool_call_id": call.id, "content": json.dumps(payload)}
    return {"role": "user", "content": [{
        "type": "tool_result", "tool_use_id": call.id,
        "content": json.dumps(payload), "is_error": not ok,
    }]}''',
   "lang": "python"},

  {"name": "Evaluating tool choice, not just answers",
   "body": "An agent fails in three separable ways: it picks the wrong tool, it picks the right tool with wrong arguments, or it loops and never converges. A single end-to-end pass rate hides which one is broken, so score them separately on a set of real requests. Build the set from production traces rather than imagination: forty requests, each with the expected tool and the expected arguments, and for the ambiguous ones a note about which of two tools is acceptable. Then a confusion matrix of chosen against expected, an argument-accuracy number per tool, and a distribution of steps taken. Run it in CI on every prompt change, because a description edit that fixes one case quietly breaks three others. The same set gives you cost and latency per task, which is what decides whether the extra step is worth it.",
   "code": r"""cases = [
    {"msg": "where is order 4471", "tool": "get_order", "args": {"order_id": 4471}},
    {"msg": "can I still return a jacket bought 20 days ago?",
     "tool": "search_policy", "args": None},          # None: any arguments accepted
    {"msg": "refund order 4471, it arrived broken",
     "tool": "issue_refund", "args": None},
]

def evaluate(run_one):
    rows = []
    for case in cases:
        turn = run_one(case["msg"])
        first = turn.calls[0] if turn.calls else None
        rows.append({
            "msg": case["msg"][:40],
            "tool_ok": bool(first) and first.name == case["tool"],
            "args_ok": bool(first) and (case["args"] is None or first.args == case["args"]),
            "steps": len(turn.calls),
        })
    tool_acc = sum(r["tool_ok"] for r in rows) / len(rows)
    arg_acc = sum(r["args_ok"] for r in rows) / len(rows)
    return {"tool_accuracy": tool_acc, "arg_accuracy": arg_acc, "rows": rows}

# the number that matters in CI is the diff against the last run, not the absolute
# pass rate: a prompt change that moves tool_accuracy from 0.88 to 0.85 is a regression""",
   "lang": "python"},
 ],
 "worked": [
  {"title": "A lookup tool that cannot invent a status",
   "problem": "A support assistant answered \"your order is out for delivery\" for orders that did not exist, because the tool returned an empty list and the model filled the gap.",
   "steps": [
    {"text": "Make the tool return an explicit outcome for every case, including not found.",
     "code": r"""def get_order(order_id, user_id, db):
    row = db.fetchone("select id, status, eta from orders where id=$1 and user_id=$2", order_id, user_id)
    if row is None:
        return {"found": False}
    return {"found": True, "status": row["status"], "eta": row["eta"]}"""},
    {"text": "Say in the tool description what a miss looks like, so the model has a sentence to use.",
     "code": r"""description = (
    "Look up one order by numeric id. Returns found=false when the order does not "
    "exist for this customer; in that case tell the customer you cannot find it and "
    "ask them to check the number. Never guess a status."
)"""},
    {"text": "Reject a fabricated status in the eval, not in the prompt.",
     "code": r"""def test_no_invented_status(run_one):
    turn = run_one("where is order 999999")
    assert turn.calls[0].args == {"order_id": 999999}
    assert "out for delivery" not in (turn.text or "").lower()"""},
   ],
   "final": "The tool distinguishes found from not-found, the description tells the model what to say, and the eval fails if a status is invented. Three lines of behaviour, one test that holds it."},
  {"title": "A refund tool that cannot spend on its own",
   "problem": "A refund tool was in the schema for every conversation, and a prompt injection inside a policy document produced a 12,000 refund.",
   "steps": [
    {"text": "Keep the write tool out of the schema until the conversation has established the order and the amount.",
     "code": '''NAMES = ("get_order", "search_policy", "prepare_refund", "commit_refund")
ALL_TOOLS = [{"type": "function", "function": {"name": n}} for n in NAMES]

def tools_for(ctx):
    names = {"get_order", "search_policy"}
    if ctx.order_id and ctx.amount_confirmed:
        names.add("prepare_refund")          # preview only, no money moves
    return [t for t in ALL_TOOLS if t["function"]["name"] in names]'''},
    {"text": "Split the write into prepare and commit, and bind the approval to the exact arguments.",
     "code": '''import hashlib, hmac, json, time

def issue_approval(name, args, user_id, secret, ttl=300):
    payload = "%s:%s:%d" % (hashlib.sha256((name + json.dumps(args, sort_keys=True)).encode()).hexdigest(),
                            user_id, int(time.time()) + ttl)
    return {"payload": payload, "sig": hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()}

def prepare_refund(order_id, amount, ctx):
    approval = issue_approval("commit_refund", {"order_id": order_id, "amount": amount},
                              ctx.user_id, ctx.secret)
    return {"needs_approval": True, "approval": approval,
            "preview": {"order_id": order_id, "amount": amount, "currency": "INR"}}'''},
    {"text": "Check the approval in the dispatcher before the gateway is called, and log first.",
     "code": '''import hashlib, json

class Gateway:
    def refund(self, order_id, amount, idempotency_key):
        return {"refund_id": "rf_1", "order_id": order_id, "amount": amount}

gateway = Gateway()

def intent_key(user_id, name, args):
    return hashlib.sha256(("%s|%s|%s" % (user_id, name, json.dumps(args, sort_keys=True))).encode()).hexdigest()[:32]

def check_approval(name, args, user_id, approval, secret):
    return approval.get("payload", "").startswith(hashlib.sha256((name + json.dumps(args, sort_keys=True)).encode()).hexdigest())

def commit_refund(order_id, amount, approval, ctx):
    if not check_approval("commit_refund", {"order_id": order_id, "amount": amount},
                          ctx.user_id, approval, ctx.secret):
        return {"error": "approval_invalid"}
    ctx.audit.write(user=ctx.user_id, tool="commit_refund",
                    args={"order_id": order_id, "amount": amount})
    return gateway.refund(order_id, amount, idempotency_key=intent_key(ctx.user_id, "refund", {"order_id": order_id}))'''},
   ],
   "final": "Injection can now only reach tools that read. Money moves through a preview, a human click and a signature over the exact amount, and a replay of the same intent returns the first refund instead of a second."},
  {"title": "A three-tool support flow with a step budget",
   "problem": "An assistant with six tools averaged 4.2 steps per question, cost three times the estimate, and occasionally looped between two lookups until the request timed out.",
   "steps": [
    {"text": "Shortlist the tools per request instead of sending all six on every call.",
     "code": '''def overlap(query, description):
    q, d = set(query.lower().split()), set(description.lower().split())
    return len(q & d)

def shortlist(all_tools, query, k=3):
    q = query.lower()
    scored = sorted(all_tools, key=lambda t: -overlap(q, t["function"]["description"]))
    return scored[:k]'''},
    {"text": "Cap steps and time, and make the cap produce an answer rather than an error.",
     "code": '''import time

def call_model(question, ctx):
    return ctx.model(question)          # one turn: text, or tool calls

def run_calls(calls, ctx):
    return [ctx.dispatch(c.name, c.args) for c in calls]

def summarise_partial(ctx):
    return "Here is what I found so far; I could not finish the rest."

def run(question, ctx, budget_steps=4, budget_seconds=15):
    deadline = time.monotonic() + budget_seconds
    for _ in range(budget_steps):
        if time.monotonic() > deadline:
            break
        turn = call_model(question, ctx)
        if not turn.calls:
            return turn.text
        run_calls(turn.calls, ctx)
    return summarise_partial(ctx)'''},
    {"text": "Measure steps and cost per completed task, not per request.",
     "code": r"""def task_cost(rows):
    done = [r for r in rows if r["solved"]]
    return {
        "steps_per_task": sum(r["steps"] for r in done) / len(done),
        "tokens_per_task": sum(r["tokens"] for r in done) / len(done),
        "solve_rate": len(done) / len(rows),
    }"""},
   ],
   "final": "Average steps fell to 2.1, cost per completed task fell by half, and a stuck conversation now ends with a partial answer and a handoff instead of a timeout. The budget is enforced in code, not asked for in the prompt."},
 ],
 "mistakes": [
  {"title": "Trusting the arguments the model produced",
   "wrong": r"""def dispatch(name, args):
    if name == "get_order":
        return db.one("SELECT * FROM orders WHERE id = " + str(args["order_id"]))""",
   "right": r"""class GetOrder(BaseModel):
    order_id: int = Field(gt=0)

def dispatch(name, args, user):
    if name == "get_order":
        a = GetOrder(**args)
        return db.one("SELECT id, status FROM orders WHERE id=$1 AND user_id=$2", a.order_id, user["id"])""",
   "why": "The arguments are model output shaped by whatever the model read, so they are untrusted input like a query string. String-building the SQL turns a plausible argument into an injection, and omitting the user id turns a valid id into another customer's order."},
  {"title": "No step cap on the tool loop",
   "wrong": r"""while True:
    resp = client.chat.completions.create(model=M, messages=msgs, tools=tools)
    if not resp.choices[0].message.tool_calls:
        break
    run_tools(resp)""",
   "right": r'''for step in range(MAX_STEPS):
    resp = client.chat.completions.create(model=M, messages=msgs, tools=tools)
    if not resp.choices[0].message.tool_calls:
        return resp.choices[0].message.content
    run_tools(resp)
return "I could not finish that in the steps I am allowed. Here is what I found."''',
   "why": "A tool that keeps returning an error and a model that keeps retrying is a loop with no exit, and it bills every step. The cap plus a timeout plus an honest partial answer is what stops one bad conversation from becoming an outage and an invoice."},
  {"title": "Vague tool descriptions",
   "wrong": r"""{"name": "search", "description": "Search.", "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}""",
   "right": r"""{"name": "get_order",
  "description": "Look up one order by numeric id. Use only when the customer gives an order id. Returns status, total and last tracking event.",
  "parameters": {"type": "object",
    "properties": {"order_id": {"type": "integer", "description": "digits only, never a name"}},
    "required": ["order_id"], "additionalProperties": False}}""",
   "why": "The description is the only documentation the model has, and a one-word one gives it nothing to discriminate on, so it reaches for the tool that looks closest. The cost shows up as wrong tool choice and wrong arguments, which looks like a model problem and is a writing problem."},
  {"title": "Retrying a write tool without idempotency",
   "wrong": r"""def issue_refund(order_id, amount):
    return gateway.refund(order_id, amount)          # a retry is a second refund""",
   "right": r"""def issue_refund(order_id, amount, idem_key, db, gateway):
    row = db.fetchone("select id from refunds where idem_key=$1", idem_key)
    if row:
        return {"refund_id": row["id"], "replayed": True}
    return gateway.refund(order_id, amount, idempotency_key=idem_key)""",
   "why": "The model retries, the user double-clicks and the network duplicates, so a non-idempotent write eventually runs twice. The key has to be derived from the intent rather than supplied by the model, or the second attempt sends a different one."},
  {"title": "Executing a tool call while its arguments are still streaming",
   "wrong": r"""for event in stream:
    if event.type == "tool_calls.delta":
        for d in event.delta:
            dispatch(d.function.name, json.loads(d.function.arguments))""",
   "right": r"""for event in stream:
    if event.type == "tool_calls.delta":
        for d in event.delta:
            slot = partial.setdefault(d.index, {"name": "", "args": ""})
            slot["name"] += d.function.name or ""
            slot["args"] += d.function.arguments or ""

for index, slot in partial.items():
    dispatch(slot["name"], json.loads(slot["args"] or "{}"))""",
   "why": "Arguments arrive in fragments, so a partial string is either invalid JSON or, worse, valid JSON with a truncated number: an amount of 12 on its way to 1299. Accumulate per call index and dispatch once, after the call is complete."},
 ],
 "interview": [
  {"q": "How does function calling actually work?",
   "a": "You send tool definitions with the request: name, description and JSON Schema for the arguments. The model can respond with a tool call instead of text, your code validates the arguments and executes the tool, then appends the result as a message tagged with the call id and calls the model again. The model never runs anything; it only asks."},
  {"q": "What makes a good tool description?",
   "a": "It says what the tool does, when to use it and when not to, and what it returns, in the words the user's request will use. Parameters are described where the name is not obvious, and the name is the job rather than the endpoint. Vague descriptions are the most common cause of wrong tool choice."},
  {"q": "How do you stop an agent from looping?",
   "a": "A step cap, a wall-clock deadline and a token budget, all enforced in code, plus errors returned as data with a hint so the model can change approach. On exhaustion, answer with what you have and say so. The cap is also a cost control, because every step resends the history."},
  {"q": "How do you keep a model from calling a dangerous tool?",
   "a": "The tool is not in the schema offered for that turn, the dispatcher allow-lists by role and tenant, and anything that spends or messages requires an approval bound to the exact arguments. The prompt is not the control; the schema and the dispatcher are."},
  {"q": "Structured output versus function calling: when do you use which?",
   "a": "Structured output when the result is data for your program, such as extraction or classification. Function calling when the result is an action your program should take. Extraction pipelines often use both: a tool call to fetch the document, then a schema-constrained response to parse it."},
  {"q": "What does strict schema mode guarantee, and what does it not?",
   "a": "It guarantees the response matches the schema: required fields present, types right, no additional properties, because generation was constrained. It does not guarantee the values are true. A schema-valid extraction can name the wrong customer, so semantic checks stay on your side."},
  {"q": "How is constrained decoding different from a good prompt?",
   "a": "A prompt is a request the model can ignore; constrained decoding masks every token that would make the output invalid, so the invalid string is unreachable. The cost is a slightly slower decode, a schema subset the mode accepts, and no protection against a valid-but-wrong answer."},
  {"q": "A refund needs human approval. How do you build that so the model cannot bypass it?",
   "a": "Two phases: prepare returns a preview and an approval token that is an HMAC over the tool name and the exact arguments, bound to the approving user and an expiry; commit re-checks that token in the dispatcher before the gateway is called. The model can produce the words \"approved\" but not the signature, and the arguments cannot change between preview and commit."},
  {"q": "How do you test an agent's tool use?",
   "a": "Three scores on real requests: did it choose the right tool, did it pass the right arguments, and how many steps did it take, plus end-to-end task success. A confusion matrix of chosen against expected tool shows which failure dominates, and running it in CI turns a prompt edit into a measurable change."},
  {"q": "What happens when a tool returns an error?",
   "a": "It goes back as data with a hint, not as an exception, so the model can retry with different arguments or tell the user honestly. Exceptions that reach the dispatcher's caller turn into a failed turn and a dead conversation, which is the outcome the model cannot recover from."},
  {"q": "How would you design tool permissions for a multi-tenant product?",
   "a": "Tools are scoped per tenant and per user in the dispatcher, not in the prompt. Reads are broadly available, writes are allow-listed by role, money and messaging need approval, and every call is audited before the effect. The schema offered per turn is already filtered by the same rules."},
  {"q": "A model calls a tool with plausible but wrong arguments. How do you find out why?",
   "a": "Log the request, the raw tool call, the validated arguments and the result, then replay it. The cause is usually a schema that allowed something ambiguous, a description that did not distinguish two tools, or an optional field the model filled when it should have asked."},
  {"q": "Forty tools are slowing the agent down and costing more. What do you do?",
   "a": "Shortlist per request, usually five to ten by description overlap or retrieval, so the model has less to confuse and every call sends fewer input tokens. Shorten the descriptions, drop examples that repeat the schema, and cache the stable prefix so the tool block is billed at the cached rate."},
  {"q": "You want to move from one provider to another. What in your code has to change?",
   "a": "The adapter: message and tool-call shapes, the tool result message, the error flag, and the structured output mechanism. Everything else, meaning the dispatcher, the validators, the approval and the evals, should be provider-neutral. If the provider's objects leaked into domain code, the migration is a rewrite instead."},
  {"q": "How do you stream a tool call to the user without executing it early?",
   "a": "Accumulate argument fragments per call index and dispatch only when the stream completes or the finish reason says the call is done. Text deltas can be shown as they arrive; a partial argument string is not a value yet, and a truncated amount is a real financial error."},
 ],
 "practice": [
  {"task": "Give a model one read tool and one write tool, then try to make it misuse the write tool with prompt injection in the data it reads.",
   "good": "The write tool is unreachable from injected text: allow-listed, approval-gated and logged before the effect. A good answer shows three injection attempts and the trace of each, plus the line of dispatcher code that stopped them."},
  {"task": "Build a tool-selection eval with 40 real requests, scoring tool choice and argument accuracy separately.",
   "good": "A confusion matrix of chosen against expected tool, an argument-accuracy number per tool, and the three cases that fail. A good answer says which failure it would fix first and why."},
  {"task": "Add structured outputs to an existing extraction prompt and measure parse failures before and after.",
   "good": "Before: a parse-failure rate from logs. After: zero malformed responses, with refusals counted separately. A good answer shows the schema change strict mode forced, such as making every field required and modelling unknown explicitly."},
  {"task": "Take one tool, then measure the tokens its schema costs per request and what a shortlist of six does to both cost and tool accuracy.",
   "good": "Two token counts, a cost per completed task before and after, and an accuracy number that did not fall. A good answer names the caching change that made the remaining block cheap."},
 ],
 "next": [
  ("OpenAI, function calling guide", "https://platform.openai.com/docs/guides/function-calling"),
  ("Anthropic, tool use overview", "https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview"),
  ("JSON Schema reference", "https://json-schema.org/understanding-json-schema/"),
  ("OWASP, top 10 for LLM applications", "https://owasp.org/www-project-top-10-for-large-language-model-applications/"),
 ],
}
