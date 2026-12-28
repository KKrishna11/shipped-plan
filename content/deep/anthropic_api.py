# -*- coding: utf-8 -*-
"""Deep page: Anthropic API."""

from diagrams import chain, steps

PAGE = {
 "title": "Anthropic API",
 "standfirst": "The Anthropic API is a single messages endpoint that takes a list of messages and returns a message. Everything else, tool use, streaming, caching, batching, is that same request shape with extra fields. Learning the shape properly is most of the work; the rest is learning which extra fields solve which problem.",
 "what": {
  "plain": "You send a POST to the messages endpoint with a model, a max_tokens value, an optional system prompt and a list of messages, each with a role and content. The reply is a message object with content blocks, a stop_reason and a usage count. Content is a list of blocks rather than a string, because a reply can contain text and a tool request in the same turn. Roles alternate between user and assistant, the system prompt is a separate top-level field rather than a message, and the conversation is not stored on the server: you send the whole history every time.",
  "picture": "A support assistant answers questions about a product. Each turn, the application sends the system prompt, the previous messages, and the new question, and receives a message. When the model decides it needs an order lookup, the reply contains a tool_use block instead of text; the application runs the lookup, sends the result back as a user message with a tool_result block, and gets the final answer. Nothing about that loop is hidden in the SDK, which is why understanding the request shape pays off immediately.",
  "aside": "The mental model: the server is stateless and the conversation is yours. Every behaviour you want, memory, tool use, structure, comes from what you put in the request and how you loop on the response.",
 },
 "why": {
  "problem": "Talking to a hosted model is easy to do badly. Requests that resend an enormous history, that ask for JSON in prose and parse it with a regex, that retry on every error including the ones that will never succeed, and that treat the model's output as trusted input all work in a demo and fail in production. The API gives you the primitives to do each of those properly, and they are all in the request.",
  "before": "Earlier model APIs were completion endpoints: you sent a prompt string and got a continuation. There was no notion of roles, no tool calling, no structured content, and the prompt was a string you assembled with concatenation. The messages API replaced that with a conversation shape and typed content blocks, which is what made tool use and streaming of partial structured output possible at all.",
  "aside": "In an interview, the questions are about the loop: how tool use works, why you resend history, what max_tokens does, and what you do when the model returns something you cannot parse. Answer with the request shape and you sound like someone who has shipped it.",
 },
 "concepts": [
  {"name": "The Messages API: roles, and the one endpoint",
   "body": "A request has a model, max_tokens, an optional system string, and messages. Each message has a role of user or assistant and content that is either a string or a list of blocks. The response is one assistant message with content blocks, a stop_reason and usage. There is no server-side conversation: to continue, you append the assistant message and the next user message and send the whole list again. That design is what makes the API stateless and cheap to reason about, and it is also why context management is your job, not the API's.",
   "code": r'''resp = client.messages.create(
    model=MODEL   # the current model id from the models page,
    max_tokens=1024,
    system="You answer support questions about the Shipped product. Be brief.",
    messages=[{"role": "user", "content": "How do I export my data?"}],
)
print(resp.content[0].text)     # content is a list of blocks, not a string
print(resp.stop_reason, resp.usage.input_tokens, resp.usage.output_tokens)''',
   "lang": "python"},
  {"name": "Tokens, context and cost",
   "body": "You are billed for input tokens and output tokens, and the context window is a limit on the sum of the conversation you send plus the reply. Every turn resends the history, so a long conversation costs more per turn even though the new message is short. Token counts are not characters: code, JSON and non-English text tokenize differently, and a rough four-characters-per-token rule is only a planning heuristic. The practical discipline is to measure usage from the response rather than estimate it, and to keep the history bounded by summarising or dropping old turns deliberately rather than discovering the limit in production.",
   "code": r'''# measure, do not guess
u = resp.usage
cost_input = u.input_tokens / 1_000_000 * PRICE_IN    # prices from the model page, not from memory
cost_output = u.output_tokens / 1_000_000 * PRICE_OUT
log.info("tokens in=%s out=%s cost=%.4f", u.input_tokens, u.output_tokens, cost_input + cost_output)

# and keep the history bounded on purpose
if token_count(messages) > BUDGET: messages = summarise_oldest(messages)''',
   "lang": "python"},
  {"name": "System prompts and steering",
   "body": "The system prompt is a separate field, not the first message, and it is the right place for role, tone, constraints and output format rules. Instructions in the system prompt carry more weight than the same words in a user turn, which matters when a user turn tries to override them. Keep it short and specific: a system prompt that lists forty rules is a prompt the model will satisfy partially. Put the invariants there, put task detail in the user message, and put examples where the format is genuinely ambiguous.",
   "code": r'''SYSTEM = """You are a support assistant for Shipped.
Rules:
- Answer only from the provided documentation. If it is not there, say so.
- Never invent order numbers, prices or delivery dates.
- Reply in under 120 words unless the user asks for detail.
"""
resp = client.messages.create(model=M, max_tokens=600, system=SYSTEM, messages=msgs)''',
   "lang": "python"},
  {"name": "Tool use: the loop you write yourself",
   "body": "You declare tools with a name, a description and a JSON schema for input. The model may reply with a tool_use block containing a name and an input object. The API does not run the tool: your code does, and then you send back a user message whose content contains a tool_result block referencing the tool_use id. The loop continues until stop_reason is end_turn. The important parts are validating the input against your own rules before executing, treating the tool result as untrusted data, and stopping the loop after a bounded number of iterations so a confused model cannot spin forever.",
   "code": r'''tools = [{"name": "get_order",
          "description": "Look up an order by id. Returns status and delivery date.",
          "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}},
                           "required": ["order_id"]}}]
msgs = [{"role": "user", "content": "Where is order 4412?"}]
for _ in range(5):                       # bounded loop
    r = client.messages.create(model=M, max_tokens=800, tools=tools, messages=msgs)
    if r.stop_reason != "tool_use": break
    msgs.append({"role": "assistant", "content": r.content})
    results = []
    for b in r.content:
        if b.type == "tool_use":
            out = get_order(**b.input)     # validate b.input before this
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out)})
    msgs.append({"role": "user", "content": results})''',
   "lang": "python"},
  {"name": "Streaming a response",
   "body": "Streaming matters when the output is long or when a human is waiting. The request takes stream=True and the response becomes a sequence of events: message_start, content_block_start, content_block_delta with text pieces, content_block_stop, message_delta with the stop reason, and message_stop. You assemble the text yourself. With tool use, deltas are input_json_delta fragments, so the tool input arrives as a partial JSON string that you concatenate and parse only at the end. The mistake is parsing each delta: the fragments are not valid JSON individually, and a client that tries produces a parse error on every chunk.",
   "code": r'''with client.messages.stream(model=MODEL, max_tokens=1500,
                            messages=[{"role": "user", "content": "Explain the retry policy."}]) as s:
    for text in s.text_stream:
        print(text, end="", flush=True)     # forward each piece to the UI
    final = s.get_final_message()           # the complete message, for logging''',
   "lang": "python"},
  {"name": "Structured output you can parse",
   "body": "Models are good at producing JSON and not reliable enough to skip validation. Three approaches, in order of preference: use a tool definition whose input schema is the structure you want and read the tool_use input, which the API guarantees to be an object; ask for JSON with a schema in the prompt and parse it defensively; or ask for text and hope. Whichever you choose, validate against the schema in your own code, handle the case where validation fails by retrying with the error text appended, and never let a parse failure turn into a 500 for the user. A retry with the validation error and the bad output is the cheapest fix and usually works on the second attempt.",
   "code": r'''SCHEMA = {"type": "object", "required": ["category", "urgency"],
          "properties": {"category": {"type": "string", "enum": ["billing", "bug", "other"]},
                         "urgency": {"type": "integer", "minimum": 1, "maximum": 5}}}

def classify(text):
    r = client.messages.create(model=MODEL, max_tokens=200,
                               tools=[{"name": "classify", "description": "Classify a ticket",
                                       "input_schema": SCHEMA}],
                               tool_choice={"type": "tool", "name": "classify"},
                               messages=[{"role": "user", "content": text}])
    block = next(b for b in r.content if b.type == "tool_use")
    validate(block.input, SCHEMA)     # your validator, not the model's promise
    return block.input''',
   "lang": "python"},
  {"name": "Prompt caching and batching",
   "body": "Two features exist purely to cut cost and latency at volume. Prompt caching marks a prefix of the request as cacheable so repeated calls with the same long prefix, a system prompt, a document, a tool list, bill the cached part at a much lower rate and return faster. It rewards a stable prefix and punishes a prompt you rebuild in a different order every call. Batching takes a set of independent requests, runs them asynchronously at a discount, and returns results within a window rather than immediately. Both are for offline or background work; neither helps an interactive turn that has never been seen before.",
   "code": r'''# cacheable prefix first, variable part last
resp = client.messages.create(
    model=MODEL, max_tokens=800,
    system=[{"type": "text", "text": LONG_POLICY,
             "cache_control": {"type": "ephemeral"}}],
    messages=[{"role": "user", "content": question}])

# batching: many independent requests, results later
batch = client.messages.batches.create(requests=[
    {"custom_id": f"t{i}", "params": {"model": MODEL, "max_tokens": 300,
     "messages": [{"role": "user", "content": t}]}} for i, t in enumerate(tickets)])
# poll batch.processing_status, then read results by custom_id''',
   "lang": "python"},
  {"name": "Errors, rate limits and retries",
   "body": "There are four families of failure and they want different handling. A 400 means your request is wrong: a malformed block, a bad schema, a missing field. Retrying it wastes money and time, so fix the request. A 429 is a rate limit, and the response says whether it is per minute or per day; retry with exponential backoff and jitter, and honour any retry-after. A 500 or 529 is the provider having a bad time: retry with backoff, but cap the attempts and have a fallback. A timeout may have succeeded on the server, so a blind retry of a tool-using request can duplicate a side effect, which is why side effects belong behind an idempotency key.",
   "code": r'''def call_with_retry(fn, attempts=4):
    for i in range(attempts):
        try:
            return fn()
        except (RateLimitError, APIStatusError) as e:
            if isinstance(e, APIStatusError) and 400 <= e.status_code < 500 and e.status_code != 429:
                raise                      # your bug: do not retry
            if i == attempts - 1: raise
            time.sleep(min(30, 2 ** i) * (0.5 + random.random()))''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "Build a tool-using support assistant",
   "problem": "A support assistant can answer from documentation but cannot look up an order. The team wants one assistant that answers both kinds of question, without a second model call path or a keyword router in front of it.",
   "steps": [
    {"text": "Declare the tools with descriptions written for the model, not for a developer: what the tool does, when to use it, and what it returns.",
     "code": r'''tools = [
 {"name": "search_docs", "description": "Search the product documentation. Use for how-to and policy questions.",
  "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]}},
 {"name": "get_order", "description": "Look up an order. Use only when the user gives an order id.",
  "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}},
]'''},
    {"text": "Run the loop with a hard cap, executing each tool and appending the results as a user message with matching tool_use ids.",
     "code": r'''for _ in range(6):
    r = client.messages.create(model=MODEL, max_tokens=900, system=SYSTEM, tools=tools, messages=msgs)
    msgs.append({"role": "assistant", "content": r.content})
    if r.stop_reason != "tool_use": break
    out = []
    for b in r.content:
        if b.type == "tool_use":
            out.append({"type": "tool_result", "tool_use_id": b.id,
                        "content": json.dumps(run_tool(b.name, b.input))})
    msgs.append({"role": "user", "content": out})'''},
    {"text": "Make a tool failure a tool result rather than an exception, so the model can recover by trying something else or apologising, instead of the request dying.",
     "code": r'''def run_tool(name, args):
    try: return TOOLS[name](**args)
    except Exception as e: return {"error": f"{name} failed: {type(e).__name__}"}'''},
   ],
   "final": "One assistant, one loop, two tools, and a bounded number of iterations. The model routes itself, and a failed lookup becomes a sentence the user can act on instead of a 500."},
  {"title": "Cut a 4,000-token system prompt's cost with caching",
   "problem": "Every request sends the same 4,000-token policy document plus a short question. Input cost dominates, and latency is dominated by processing the same prefix on every call.",
   "steps": [
    {"text": "Put the stable content first and mark the end of it as cacheable, so the prefix is identical byte for byte on every call.",
     "code": r'''system = [{"type": "text", "text": POLICY, "cache_control": {"type": "ephemeral"}}]'''},
    {"text": "Keep everything variable after the cache breakpoint. A timestamp or a user name interpolated into the policy text changes the prefix and destroys the cache on every call.",
     "code": r'''# wrong: f"{POLICY}\nToday is {now}"   -> new prefix every call
# right: policy cached, then the date in the user message
msgs = [{"role": "user", "content": f"Today is {today}. {question}"}]'''},
    {"text": "Read the cache fields in usage to prove it worked, rather than assuming. A cache that never hits looks identical to one that works, except on the bill.",
     "code": r'''u = resp.usage
log.info("cache write=%s read=%s", u.cache_creation_input_tokens, u.cache_read_input_tokens)'''},
   ],
   "final": "Most of the input is billed at the cached rate after the first call in the window, and latency drops because the prefix is not reprocessed. The usage fields are the evidence, not the invoice."},
  {"title": "Make a JSON-producing step reliable",
   "problem": "An extraction step asks the model for JSON and parses it with json.loads. It works in testing and fails about one call in fifty in production, usually with a trailing comment or a markdown fence.",
   "steps": [
    {"text": "Replace the prose instruction with a tool definition whose schema is exactly the shape you need, and force the model to use it.",
     "code": r'''tool_choice={"type": "tool", "name": "extract"}'''},
    {"text": "Validate the returned input in your own code against the same schema, so the guarantee you rely on is yours and not the provider's.",
     "code": r'''jsonschema.validate(block.input, SCHEMA)'''},
    {"text": "On failure, retry once with the validation error and the bad output in the prompt, then fall back to a safe value and log. A retry with the error text fixes most cases.",
     "code": r'''except ValidationError as e:
    msgs += [{"role": "assistant", "content": bad}, {"role": "user", "content": f"That failed validation: {e.message}. Return valid JSON only."}]'''},
   ],
   "final": "The parse failure rate goes to zero in practice because the model is constrained by a schema, and the remaining cases are handled rather than thrown. The fallback means a bad extraction degrades one record, not the batch."},
  {"title": "Handle a rate limit without dropping work",
   "problem": "A nightly job sends a thousand requests as fast as it can, hits the per-minute limit, and either crashes or retries in a tight loop that makes things worse.",
   "steps": [
    {"text": "Separate the failures: a 400 is a bug to fix, a 429 is a queue to slow down, a 5xx is a retry, and a timeout is a maybe.",
     "code": r'''if e.status_code == 429: backoff()
elif 400 <= e.status_code < 500: dead_letter(item); continue
else: retry(item)'''},
    {"text": "Use a bounded worker pool with backoff and jitter, so concurrency is a dial you set rather than a property of the loop.",
     "code": r'''sem = asyncio.Semaphore(CONCURRENCY)     # start at 4, raise while it holds
async def one(item):
    async with sem: return await call_with_retry(lambda: client.messages.create(...))'''},
    {"text": "For work that does not need an immediate answer, move it to a batch job and collect results by custom_id, which removes the rate-limit problem entirely.",
     "code": r'''batch = client.messages.batches.create(requests=[to_req(i, t) for i, t in enumerate(items)])'''},
   ],
   "final": "The nightly job finishes inside its window, failures are separated into bugs and backpressure, and the work that does not need to be real time stops competing for the interactive limit."},
 ],
 "mistakes": [
  {"title": "Treating content as a string",
   "wrong": "Reading resp.content[0].text and assuming the reply is text, then crashing or returning an empty string when the model replies with a tool_use block instead.",
   "right": "Iterate the content blocks and handle each type: text, tool_use, and any block type you do not recognise, which should be ignored rather than assumed fatal.",
   "why": "Content is a list because a single turn can contain both prose and a tool request, and the mix changes with the prompt. The crash appears the first time the model decides to use a tool. Catch it with a test that stubs a tool_use reply and asserts the loop handles it."},
  {"title": "Retrying everything",
   "wrong": "A retry wrapper around every call that retries four times on any exception, including a 400 for a malformed request and a 401 for a bad key.",
   "right": "Retry only 429, 5xx and timeouts, with backoff and jitter, and let 4xx errors fail fast into a bug report.",
   "why": "Retrying a malformed request multiplies cost by four and delays the real fix, and retrying an auth error gets the key flagged. Catch it by counting retries by status code: a 4xx in that metric is a bug in the retry policy."},
  {"title": "Letting the conversation grow without a budget",
   "wrong": "Appending every turn to the message list forever, on the theory that the context window is large, until the request fails at the limit in the middle of a customer conversation.",
   "right": "A token budget with a summarise-or-drop step for the oldest turns, plus a measured token count per request logged next to the cost.",
   "why": "Every turn resends the whole history, so cost grows quadratically with conversation length and the failure arrives suddenly at the window. Catch it by plotting input tokens per turn: a straight line upward means the history is unbounded."},
  {"title": "Parsing streamed tool input as it arrives",
   "wrong": "Running json.loads on each input_json_delta fragment during a streamed tool call, which raises on nearly every chunk because a fragment is not valid JSON.",
   "right": "Concatenate the fragments into a string and parse once at content_block_stop, or use the SDK's accumulator and read the finished tool input.",
   "why": "Streaming exists to deliver partial output early, and a partial JSON object is not parseable by design. The bug shows up as sporadic errors under streaming only. Catch it by streaming a tool call in a test and asserting the assembled input equals the expected object."},
  {"title": "Treating model output as trusted",
   "wrong": "Feeding a tool result or a user's document text straight into a system prompt, or executing a tool call whose arguments came from a document the model read.",
     "right": "Keep untrusted text inside user or tool_result content, validate tool arguments against your own rules before executing, and never let retrieved text change the instructions.",
   "why": "The model cannot distinguish instructions from data in the same channel, so text inside a retrieved document can steer the next step. This is how a retrieval pipeline becomes a confused deputy. Catch it by putting an instruction in a test document and asserting the assistant does not follow it."},
 ],
 "interview": [
  {"q": "Walk me through the shape of a request and a response.",
   "a": "The request carries a model, max_tokens, an optional system string and a list of messages, each with a role of user or assistant and content that is a string or a list of blocks. The response is one assistant message with a list of content blocks, a stop_reason and a usage object. The server stores nothing, so continuing a conversation means sending the whole list again. Content is a list because one turn can hold text and a tool request together."},
  {"q": "How does tool use actually work, end to end?",
   "a": "You declare tools with a name, a description and a JSON schema for input. The model may return a tool_use block with a name, an id and an input object. The API does not execute anything: your code validates the input, runs the tool, and sends a user message containing a tool_result block with the matching tool_use_id. The loop repeats until stop_reason is not tool_use. You own the loop, the validation, the timeout and the iteration cap."},
  {"q": "What does max_tokens control, and what happens when you hit it?",
   "a": "It caps the length of the reply, and the response comes back with a stop_reason indicating the cap was reached rather than a natural end. That distinction matters: a truncated reply is not an error at the HTTP level, so code that only checks for exceptions will happily parse half a JSON object. Treat a max_tokens stop as a failure path with its own handling, usually a retry with a higher cap or a shorter instruction."},
  {"q": "Why is the conversation not stored on the server?",
   "a": "Because a stateless API is simpler to operate and cheaper to scale, and because it leaves control of context with the caller. The cost is that context management becomes your problem: what to keep, what to summarise, what to drop, and how to keep the prompt under the window while still being useful. That is why prompt caching and batching exist as features rather than as hidden state."},
  {"q": "How do you get reliable JSON out of the model?",
   "a": "Use a tool whose input schema is the structure you want and force the tool choice, then validate the returned input against the same schema in your own code. That removes most of the failure modes because the model is constrained by a schema rather than asked politely. Keep a retry that includes the validation error and the bad output, and a safe fallback value so one bad record does not fail a batch."},
  {"q": "How do you handle rate limits in a production service?",
   "a": "Treat them as backpressure rather than errors. Retry 429s and 5xx with exponential backoff and jitter, fail fast on 4xx because those are your bugs, and control concurrency with a bounded worker pool rather than by firing requests in a loop. Move work that does not need an answer now to a batch job. And watch the retry counter by status code, because a 4xx in it means the retry policy is wrong."},
  {"q": "What is prompt caching good for, and what breaks it?",
   "a": "It cuts cost and latency when a large prefix repeats across calls: a long system prompt, a document, a tool list. It works only when the prefix is byte-identical and placed before the variable part, so interpolating a timestamp or a user name into the cached text breaks it on every call. You verify it from the usage fields that report cache writes and cache reads, not from the invoice."},
  {"q": "How do you stream a response to a browser?",
   "a": "Request with streaming enabled and forward text deltas as they arrive. The event sequence gives you a message start, per-block start and deltas, a block stop, and a final message with the stop reason and usage. For tool calls the deltas are fragments of the input JSON, so you concatenate and parse at the end. If you are proxying to a browser, use server-sent events and flush each chunk, or the buffering in front of you will undo the streaming."},
  {"q": "How do you keep a model from following instructions hidden in retrieved text?",
   "a": "Keep the trust boundary in the request shape: instructions in the system prompt, untrusted text in user or tool_result content, and never interpolate retrieved text into the system prompt. Validate any tool arguments against your own rules before executing them, since the model may have derived them from a hostile document. And bound what a tool can do, so a successful injection reaches a read-only function rather than a write."},
  {"q": "What would you check before putting an LLM feature into production?",
   "a": "Cost per request and per conversation from the usage fields, a token budget with a summarise or drop policy, a bounded tool loop with timeouts, schema validation on every structured output, retry rules split by status code, a fallback when the provider degrades, and a way to reproduce a bad answer from the logged request. Then an evaluation set of real cases with expected outcomes, because otherwise every prompt change is a guess."},
 ],
 "practice": [
  {"task": "Take one prompt that returns JSON and convert it to a forced tool call with a schema, then add validation and a single retry that includes the validation error.",
   "good": "The parse failure path is exercised by a test that stubs a bad response, and the retry produces a valid object. No code path calls json.loads on model output without a try."},
  {"task": "Add token accounting to an existing LLM call: log input tokens, output tokens and a cost estimate from the response usage on every request.",
   "good": "A dashboard shows cost per endpoint and input tokens per turn. A conversation whose input tokens climb linearly is visible before it hits the window."},
  {"task": "Write the tool loop yourself against the raw SDK, without any framework, with a cap of five iterations and a tool failure that returns an error result instead of raising.",
   "good": "A stubbed tool_use reply drives the loop to a final answer, a tool that raises produces a tool_result with an error and the model recovers, and a model that requests tools forever stops at the cap with a clear message."},
 ],
 "next": [
  ["Function Calling and Structured Outputs", "#/skill/function-calling-and-structured-outputs"],
  ["AI Agents", "#/skill/ai-agents"],
  ["Fine-Tuning, LoRA and QLoRA", "#/skill/fine-tuning-lora-and-qlora"],
  ["Pinecone", "#/skill/pinecone"],
 ],
}

COMPANY = [
  {"title": "Why the messages shape replaced completions",
   "context": "Early hosted model APIs exposed a completion endpoint: send a prompt string, receive a continuation. Applications built conversation by concatenating turns into one string with hand-written separators, which meant the model could not reliably tell where one speaker stopped and the next began, and there was no place for structured tool requests.",
   "flow": [
    {"step": "Move the conversation into the request as a typed list of roles, so speaker boundaries are structural rather than textual.",
     "code": r'''messages=[{"role": "user", "content": "..."},
          {"role": "assistant", "content": "..."},
          {"role": "user", "content": "..."}],'''},
    {"step": "Make content a list of blocks rather than a string, so a turn can carry text and a tool request together.",
     "code": r'''content=[{"type": "text", "text": "Checking that order."},
         {"type": "tool_use", "id": "tu_1", "name": "get_order", "input": {"order_id": "4412"}}]'''},
    {"step": "Separate the system prompt from the messages, so instructions have a place that a user turn cannot overwrite by accident.",
     "code": r'''system="You are a support assistant. Answer only from the docs.",'''},
   ],
   "failures": [
    {"what": "Applications kept assembling prompts as strings and lost the ability to distinguish instructions from user content, so any retrieved document could act as an instruction.",
     "why": "String concatenation has no notion of trust boundaries, and the habit survived the API change because it was easier than restructuring the request.",
     "fix": "Put instructions in the system field, untrusted text in user or tool_result content, and validate tool arguments before executing them."},
    {"what": "Teams treated the reply as text and shipped a parser that broke the first time the model chose to call a tool.",
     "why": "Content became a list of typed blocks, but the reading code assumed index zero was always text.",
     "fix": "Iterate the blocks, handle each known type, and ignore unknown types instead of failing on them."},
   ],
   "question": "What in the request shape enforces the difference between an instruction and data, and what still depends entirely on your code?"},
  {"title": "Cost control in a document-heavy assistant",
   "context": "A support assistant sends a long policy document and a tool list with every request. Volume grows, and the bill grows faster than the request count because the conversation history is resent each turn.",
   "flow": [
    {"step": "Stabilise the prefix: policy text and tool definitions first, byte-identical across calls, with the variable question last.",
     "code": r'''system=[{"type": "text", "text": POLICY, "cache_control": {"type": "ephemeral"}}]'''},
    {"step": "Bound the history with a summarise step instead of letting it grow, and measure input tokens per turn as a first-class metric.",
     "code": r'''if count_tokens(msgs) > BUDGET: msgs = [summary_message(msgs[:-6])] + msgs[-6:]'''},
    {"step": "Move anything that does not need an answer in the same second to a batch job, so the interactive limit serves interactive traffic.",
     "code": r'''# nightly reclassification of closed tickets
client.messages.batches.create(requests=[to_req(i, t) for i, t in enumerate(tickets)])'''},
   ],
   "failures": [
    {"what": "A timestamp was interpolated into the cached system prompt, so the cache never hit and the bill stayed at the uncached rate while the team believed caching was on.",
     "why": "Caching depends on a byte-identical prefix, and the interpolated value changed it on every request.",
     "fix": "Read the cache read and write fields in usage per request, and alert when cache reads are zero for a prompt that should be cached."},
    {"what": "The assistant resent the full conversation each turn and hit the context limit mid-conversation, returning an error to a customer at the worst moment.",
     "why": "History was unbounded because nothing measured it, and the limit arrives suddenly rather than gradually.",
     "fix": "A token budget with a summarise step, plus a hard ceiling that degrades to a shorter answer rather than failing the request."},
   ],
   "question": "Which requests in this product actually need a real-time answer, and which ones are only real time because nobody moved them to a batch?"},
 ]

PROJECTS = [
  {"title": "A tool-using assistant with a bounded loop",
   "brief": "Build an assistant that answers from documentation and can look up an order, using only the SDK and your own loop, with no framework.",
   "time": "Two days",
   "stack": "Python, the Anthropic SDK, a fake docs store and a fake order store",
   "steps": [
    {"text": "Write the tool definitions with descriptions aimed at the model: when to use this, what it returns, what it does not do.",
     "code": r'''{"name": "search_docs", "description": "Search product docs. Use for how-to questions.",
 "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]}}'''},
    {"text": "Write the loop with a cap, appending the assistant message and then a user message of tool results.",
     "code": r'''for _ in range(5):
    r = client.messages.create(model=MODEL, max_tokens=800, tools=tools, messages=msgs)
    msgs.append({"role": "assistant", "content": r.content})
    if r.stop_reason != "tool_use": break
    msgs.append({"role": "user", "content": results_for(r)})'''},
    {"text": "Make tool errors into results, and validate arguments before running anything.",
     "code": r'''if not is_valid_order_id(args.get("order_id")): return {"error": "bad order id"}'''},
    {"text": "Log every turn with tokens, stop reason and tool calls, so a bad answer can be replayed from the log.",
     "code": r'''log.info(json.dumps({"turn": i, "stop": r.stop_reason, "usage": r.usage.model_dump()}))'''},
   ],
   "done": ["A question answerable from docs returns a cited answer", "An order question produces a tool call, a result and a final answer", "A tool that raises produces a graceful answer, not a 500", "The loop stops at the cap with a message"],
   "learn": "The loop is the feature. Everything people call agent behaviour is a loop with tools, a cap and a way to fail gracefully."},
  {"title": "Cost and latency pass on an existing feature",
   "brief": "Take a feature already calling the API and reduce cost per request without changing its answers, using caching, history bounding and batch where it fits.",
   "time": "One day",
   "stack": "The existing service, a metrics dashboard",
   "steps": [
    {"text": "Measure first: log input tokens, output tokens and latency per request for a day, split by endpoint.",
     "code": r'''histogram("llm_input_tokens", labels=["endpoint"]).observe(u.input_tokens)'''},
    {"text": "Stabilise and cache the prefix where it repeats, and verify cache reads appear in usage.",
     "code": r'''system=[{"type": "text", "text": STATIC, "cache_control": {"type": "ephemeral"}}]'''},
    {"text": "Bound the history for conversational endpoints, and measure the change in answer quality on a fixed set of cases.",
     "code": r'''BUDGET = 6000  # tokens; summarise below that'''.replace(" "," ")},
    {"text": "Move offline classification to a batch job and compare the completion window against the nightly schedule.",
     "code": r'''batches.create(requests=[...])   # results within the window, at a lower rate'''},
   ],
   "done": ["Cost per request down with the same evaluation results", "Cache reads non-zero on the cached path", "No conversation exceeds the token budget", "Offline work no longer competes for the interactive limit"],
   "learn": "Most LLM cost problems are prompt architecture, not model choice. Measure, stabilise the prefix, bound the history, and move the batch work out."},
  {"title": "A resilient wrapper with typed failures",
   "brief": "Wrap the SDK in a small client that separates retryable failures from bugs, enforces a timeout, and exposes metrics for each.",
   "time": "Half a day",
   "stack": "Python, the SDK, your existing metrics",
   "steps": [
    {"text": "Classify: 429 and 5xx retry with backoff and jitter, 4xx fail fast, timeouts retry only when the operation is idempotent.",
     "code": r'''RETRYABLE = {429, 500, 502, 503, 529}'''},
    {"text": "Add an idempotency key to any request whose tool calls have side effects, so a timeout retry cannot double-charge.",
     "code": r'''idempotency_key=f"{user_id}:{request_id}"'''},
    {"text": "Expose retries, failures and latency by status code, and alert on the 4xx share, which should be near zero.",
     "code": r'''counter("llm_retries", labels=["status"]).inc()'''},
   ],
   "done": ["A simulated 429 recovers without surfacing an error", "A simulated 400 fails immediately with the request logged", "A timeout on a side-effecting call does not duplicate the effect"],
   "learn": "Resilience here is mostly classification. Once failures are separated, the retry policy writes itself and the bugs stop hiding among the retries."},
 ]

INTERVIEW_KINDS = ["fundamentals", "practical", "practical", "fundamentals", "practical", "system design", "practical", "practical", "debugging", "system design"]

DIAGRAMS = {"concept": {
  "Tool use: the loop you write yourself": {
   "svg": chain([
    {"t": "Request with tools", "s": "Messages plus tool schemas", "f": "Tool descriptions too vague for the model to choose"},
    {"t": "tool_use block", "s": "A name, an id and an input object", "f": "Code assumes content[0] is text"},
    {"t": "Your code runs it", "s": "Validate, execute, catch failures", "f": "Arguments executed without validation"},
    {"t": "tool_result message", "s": "A user message keyed by tool_use_id", "f": "Missing or mismatched ids, so the turn is rejected"},
    {"t": "end_turn", "s": "The final answer, with the cap as a guard", "f": "No iteration cap, so the loop never ends"},
   ]),
   "caption": "The API never runs your tools. It returns a request for one, and your loop turns that into a result and a second call.",
   "steps": steps(
    ("Declare the tools", "The request carries schemas and descriptions", "A tool list", "Descriptions are written for developers, so the model picks wrong"),
    ("The model asks", "It returns a tool_use block with an input object", "A tool request", "The reading code assumes a text block"),
    ("Validate and run", "Your code checks arguments and executes", "A result or a handled error", "Arguments from untrusted text run unchecked"),
    ("Return the result", "A user message with a matching tool_use_id", "A tool_result block", "Ids do not match, so the request is rejected"),
    ("Finish", "The model answers, or the cap stops the loop", "A final message", "No cap, so a confused model loops until the bill arrives"),
   ),
  },
  "Errors, rate limits and retries": {
   "svg": chain([
    {"t": "Request", "s": "Model, tokens, messages", "f": "A malformed request retried four times"},
    {"t": "400 class", "s": "Your bug: schema, field, block shape", "f": "Retried, so cost multiplies and the fix waits"},
    {"t": "429", "s": "Rate limit, with a scope and sometimes a retry-after", "f": "Retried in a tight loop, making it worse"},
    {"t": "5xx", "s": "Provider trouble: retry with backoff and jitter", "f": "No cap on attempts, so latency explodes"},
    {"t": "Outcome", "s": "Answer, dead letter, or a fallback message", "f": "A timeout retried on a side effect, so it happens twice"},
   ]),
   "caption": "Four failure families, four different answers. The retry policy is only correct when it knows which one it is looking at.",
   "steps": steps(
    ("Send", "A normal request goes out", "An API call", "Nothing distinguishes the failure modes downstream"),
    ("Read the status", "The error class tells you whose problem it is", "A typed error", "Every exception is caught as one type"),
    ("Fail fast on 4xx", "Your request is wrong, so fix it", "A bug report with the request logged", "A retry hides the bug and costs money"),
    ("Back off on 429 and 5xx", "Wait with jitter, bounded attempts", "A retry or a dead letter", "A tight loop against a limit that is already exceeded"),
    ("Make side effects safe", "Idempotency keys around anything with a write", "One effect per request id", "A timeout retry charges the customer twice"),
   ),
  },
 }}
VIDEOS = {
  "The Messages API: roles, and the one endpoint": {"id": "ebg3gt2N9zQ", "title": "How to Use the Anthropic SDK to Call Claude From Your Application [2026 GUIDE]", "channel": "Nexustech", "length": "4:12", "views": "1,661", "why": "A short walk through the SDK call and the request fields, useful before you read the docs. Small channel, and the numbers are modest, so treat it as an orientation rather than an authority."},
  "Tokens, context and cost": {"id": "rccTiDQiQQU", "title": "Building with Claude API - Part 1 - Tokens", "channel": "Maria Panneer Rajan", "length": "32:10", "views": "3,585", "why": "Spends a full half hour on tokens and context, which is the part people skip and then pay for. Small channel, but the only careful treatment of token accounting in the set."},
  "System prompts and steering": {"id": "Uv0_UUHo7h8", "title": "Claude Certified Architect Prerequisite | Claude API Part 2: Conversations & System Prompts", "channel": "The AI Frontier | AI for Beginners", "length": "19:10", "views": "267", "why": "Covers the conversation shape and the system prompt as separate concerns. Very small channel, so use it for the framing rather than for production advice."},
  "Tool use: the loop you write yourself": {"id": "5AeZG3QoOro", "title": "Building with Claude API - Part 8 - Intro to Tool Use", "channel": "Maria Panneer Rajan", "length": "8:28", "views": "238", "why": "Shows the tool_use and tool_result round trip in code, including the part the docs make abstract: your code owns the loop. Small channel."},
  "Streaming a response": {"id": "bV00moD6IDc", "title": "Building with Claude API - Part 12 - Tool Use - Streaming JSON Inputs", "channel": "Maria Panneer Rajan", "length": "13:05", "views": "200", "why": "Streaming with tool calls, which is where the fragment-handling mistakes happen. Small channel, and the closest thing to a real walkthrough of the delta assembly."},
  "Structured output you can parse": {"id": "9NzzqgthSKI", "title": "Anthropic API Tutorial 2026 | Claude API, Tool Calling, Streaming & JSON Mode Explained", "channel": "aipreper", "length": "2:53", "views": "926", "why": "Brief, but it is one of the few that covers JSON mode and tool calling side by side, which is the choice you actually have to make."},
  "Prompt caching and batching": {"id": "LFvw_xlj0LQ", "title": "Prompt Caching with Claude 3.5 Sonnet is HUGE! (Tutorial)", "channel": "Elvis Saravia", "length": "12:16", "views": "5,256", "why": "The clearest explanation of cache breakpoints and what breaks them, with the usage fields shown. Predates the current model generation but the mechanism has not changed."},
  "Errors, rate limits and retries": {"id": "6wud-HumlCU", "title": "Claude 3.5 Sonnet API: Build Your First LLM App From Scratch (Python Tutorial)", "channel": "HustlerCoder", "length": "9:31", "views": "289", "why": "A build-along that includes the error handling around the call, which most tutorials skip. Small channel, older model, so read the code for the shape rather than the version."},
}
