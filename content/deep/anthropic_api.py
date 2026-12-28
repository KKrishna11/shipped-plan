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
   "body": "A request carries a model, max_tokens, an optional system string and a list of messages. Each message has a role of user or assistant and content that is either a string or a list of typed blocks: text, image, tool_use, tool_result, thinking. The response is one assistant message with its own block list, a stop_reason and a usage object. There is no conversation on the server. To continue you append the assistant message and the next user message and send the whole list again, which is why context management is your job and not the API's. Roles have to alternate, so two user messages in a row is a bug in your loop rather than a style choice. Two habits pay for themselves immediately. Read stop_reason on every call, because end_turn, max_tokens, stop_sequence and tool_use each want different handling and a client that ignores it treats a truncated answer as a complete one. And keep the request as a value you can log, so a bad answer can be reproduced from the exact request that produced it instead of from a description of it.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()          # reads ANTHROPIC_API_KEY from the environment
MODEL = os.environ["ANTHROPIC_MODEL"]   # the current id from the provider's models page

req = {
    "model": MODEL,
    "max_tokens": 1024,
    "system": "You answer support questions about the Shipped product. Be brief.",
    "messages": [
        {"role": "user", "content": "How do I export my data?"},
        {"role": "assistant", "content": "Open Settings, then"},  # prefill: the reply continues here
    ],
}

resp = client.messages.create(**req)
print(resp.stop_reason)          # end_turn | max_tokens | stop_sequence | tool_use
print(resp.content[0].text)      # content is a list of blocks, not a string
print(resp.usage.input_tokens, resp.usage.output_tokens)

log.info("llm.call", extra={"request": req, "stop": resp.stop_reason})''',
   "lang": "python"},
  {"name": "Tokens, context and cost",
   "body": "You are billed for input tokens and output tokens, and output tokens cost several times what input tokens cost, so the reply length is usually the number that decides the invoice. The context window limits the sum of everything you send plus everything that comes back, which means a long conversation gets more expensive per turn even when the new message is one line. Token counts are not characters: code, JSON, Hindi text and emoji tokenize at different rates, so a characters-divided-by-four estimate is a planning heuristic and nothing more. The practical discipline is to measure instead of estimating. Read usage from every response, log it against the feature and the customer, and alert on the daily total rather than discovering it on the invoice. Then bound the history on purpose, by summarising or dropping old turns at a fixed budget, because the alternative is a request that fails at the window edge during your busiest hour. The counting endpoint answers what a request will cost before you send it, which is the right check for a big document or a batch of tickets.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
PRICE_IN, PRICE_OUT = 3.00, 15.00      # per million tokens, from the provider's price page

def usage_cost(u):
    return (u.input_tokens * PRICE_IN + u.output_tokens * PRICE_OUT) / 1_000_000

req = {"model": MODEL, "max_tokens": 600,
       "messages": [{"role": "user", "content": "Summarise this contract in five bullets."}]}

# what will this cost before we send it? the counter takes the same shape as create
n = client.messages.count_tokens(**req).input_tokens
if n > 150_000:
    raise ValueError(f"prompt is {n} tokens, over the per-request budget")

resp = client.messages.create(**req)
print(f"in={resp.usage.input_tokens} out={resp.usage.output_tokens} cost={usage_cost(resp.usage):.4f}")''',
   "lang": "python"},
  {"name": "System prompts and steering",
   "body": "The system prompt is a separate top-level field, not the first message, and it is where role, tone, hard constraints and output format rules belong. Instructions there carry more weight than the same words in a user turn, which matters when a user turn tries to talk the model out of its rules. Keep it short and specific. A system prompt with forty rules is a prompt the model satisfies partially, and nobody can tell which rule it dropped. Put invariants in the system prompt, task detail in the user message, and examples only where the format is genuinely ambiguous. It is also the stable prefix of every request, so it is the natural thing to mark as cacheable, and it must not contain anything that changes per call if you want the cache to hit. Do not put secrets or keys in it: the system prompt is part of every request and every log that captures one. And do not treat it as a security boundary. A rule that says never reveal the discount codes is a preference; the enforcement is that the model never has the codes to reveal.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
POLICY = open("policy.md").read()      # long, stable text: cacheable

SYSTEM = """You are a support assistant for Shipped.
Rules:
- Answer only from the policy text below. If the answer is not there, say you will escalate.
- Never invent order numbers, prices, delivery dates or refund amounts.
- Reply in under 120 words unless the user asks for detail.
"""

resp = client.messages.create(
    model=MODEL, max_tokens=600,
    system=[{"type": "text", "text": SYSTEM},
            {"type": "text", "text": POLICY, "cache_control": {"type": "ephemeral"}}],
    messages=[{"role": "user", "content": "My parcel is late and I want a refund."}])
print(resp.content[0].text)''',
   "lang": "python"},
  {"name": "Tool use: the loop you write yourself",
   "body": "You declare tools with a name, a description and a JSON schema for the input. The model may answer with one or more tool_use blocks, each with a name, an input object and an id. The API never runs them: your code validates the input, executes the tool, and sends back a single user message whose content is one tool_result block per tool_use id. The loop ends when stop_reason is no longer tool_use. The parts that decide whether this survives production are all in your code. Validate the input against your own rules before executing, because a schema says a field is a string and says nothing about whether this user may see that order. Mark a failed tool with is_error so the model can recover instead of retrying the same bad call. Cap the iterations, since a confused model will otherwise loop until the bill arrives. And treat tool output as untrusted text, because it can contain instructions written by whoever controls the data.",
   "code": r'''import json, os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
TOOLS = [{"name": "get_order",
          "description": "Look up one order by id. Returns status and delivery date.",
          "input_schema": {"type": "object",
                           "properties": {"order_id": {"type": "string"}},
                           "required": ["order_id"]}}]

def get_order(order_id, customer_id):
    if not order_id.isalnum():
        raise ValueError("bad order id")
    return {"id": order_id, "status": "in_transit", "eta": "2026-12-30"}

msgs = [{"role": "user", "content": "Where is order 4412?"}]
for _ in range(5):                                  # bounded loop
    r = client.messages.create(model=MODEL, max_tokens=800, tools=TOOLS, messages=msgs)
    if r.stop_reason != "tool_use":
        break
    msgs.append({"role": "assistant", "content": r.content})
    results = []
    for b in r.content:
        if b.type != "tool_use":
            continue
        try:
            out = get_order(**b.input, customer_id="c_88")   # validate b.input first
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out)})
        except Exception as e:
            results.append({"type": "tool_result", "tool_use_id": b.id,
                            "content": f"error: {e}", "is_error": True})
    msgs.append({"role": "user", "content": results})

print(r.content[0].text if r.content else "no answer")''',
   "lang": "python"},
  {"name": "Streaming a response",
   "body": "Streaming matters when the output is long or a person is watching, because the first token arrives in a fraction of the time the full answer takes. The request takes stream=True and the response becomes a sequence of events: message_start, content_block_start, content_block_delta, content_block_stop, message_delta and message_stop. You assemble the text from the deltas. With tool use the deltas are input_json_delta fragments, so the tool input arrives as a partial JSON string that you concatenate and parse once, at the end; parsing each fragment is the classic bug, because a fragment is not valid JSON on its own. The SDK's stream helper does the assembly for you and hands you text pieces plus a get_final_message at the end, which is what most applications should use. Two operational details: a stream can fail halfway, so the consumer needs to know that a partial answer was not the answer, and a proxy in front of your service has to stop buffering or the client sees one chunk at the end and wonders why you bothered.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

with client.messages.stream(model=MODEL, max_tokens=1500,
                            messages=[{"role": "user", "content": "Explain the retry policy."}]) as s:
    for text in s.text_stream:          # text deltas, already assembled
        print(text, end="", flush=True)
    final = s.get_final_message()       # the complete message, for logging and stop_reason

# the same stream by hand, to see what the deltas actually are
with client.messages.create(model=MODEL, max_tokens=200, stream=True,
                            messages=[{"role": "user", "content": "Say hello in three words."}]) as raw:
    for event in raw:
        if event.type == "content_block_delta" and event.delta.type == "text_delta":
            print(event.delta.text, end="")
        if event.type == "message_stop":
            print()''',
   "lang": "python"},
  {"name": "Structured output you can parse",
   "body": "Models are good at producing JSON and not reliable enough to skip validation. Three approaches, in order of preference. Define a tool whose input schema is the structure you want, set tool_choice to force that tool, and read the input object: the API guarantees the argument is an object that matches the schema, which removes the whole class of truncated-JSON failures. Or ask for JSON in the prompt with the schema inline and parse it defensively, which is fine for a prototype. Or ask for prose and parse it with a regex, which is the option that fails on the first unusual input. Whichever you choose, validate against the schema in your own code, because a schema-valid object can still be wrong about the world. When validation fails, retry once with the validation error and the bad output appended, which usually fixes it; then give up and route to a human rather than turning a parse failure into a 500 for the user. Keep the schema small, and make every enum value one your code already handles.",
   "code": r'''import json, os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
SCHEMA = {"type": "object", "required": ["category", "urgency"],
          "properties": {"category": {"type": "string", "enum": ["billing", "bug", "other"]},
                         "urgency": {"type": "integer", "minimum": 1, "maximum": 5}}}

def check(obj):
    if obj["category"] not in ("billing", "bug", "other"):
        raise ValueError("category out of range")
    if not 1 <= int(obj["urgency"]) <= 5:
        raise ValueError("urgency out of range")
    return obj

def classify(text, attempts=2):
    prompt = text
    for i in range(attempts):
        r = client.messages.create(
            model=MODEL, max_tokens=200,
            tools=[{"name": "classify", "description": "Classify one support ticket",
                    "input_schema": SCHEMA}],
            tool_choice={"type": "tool", "name": "classify"},
            messages=[{"role": "user", "content": prompt}])
        block = next(b for b in r.content if b.type == "tool_use")
        try:
            return check(block.input)
        except (ValueError, KeyError) as e:
            prompt = f"{text}\n\nYour last answer was invalid: {e}. Return valid JSON."
    raise RuntimeError("classifier failed twice")''',
   "lang": "python"},
  {"name": "Prompt caching and batching",
   "body": "Two features exist purely to cut cost and latency at volume. Prompt caching marks a prefix of the request as cacheable, so repeated calls that share that prefix bill the cached part at a much lower rate and start answering sooner. It rewards a stable prefix and punishes a prompt you rebuild in a different order each call: cache the system prompt, the tool list and any long document, put the variable question last, and mark the last block of the stable part. The usage object then tells you how many tokens were written to the cache and how many were read from it, which is the only way to know whether caching is working at all. The cache also expires, and every hit refreshes it, so a prefix used once an hour behaves differently from one used once a second. Batching takes a set of independent requests, runs them asynchronously at a discount, and returns results within a window rather than immediately, with a custom_id to match each result back to its input. Both features are for background work. Neither helps an interactive turn nobody has sent before.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
POLICY = open("policy.md").read()

def answer(question):
    r = client.messages.create(
        model=MODEL, max_tokens=800,
        system=[{"type": "text", "text": "Answer only from the policy.",
                 "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": POLICY, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": question}])
    u = r.usage
    print("cache write", getattr(u, "cache_creation_input_tokens", 0),
          "cache read", getattr(u, "cache_read_input_tokens", 0))
    return r.content[0].text

tickets = ["Where is my refund?", "Can I change my address?", "How do I cancel?"]
batch = client.messages.batches.create(requests=[
    {"custom_id": f"t{i}",
     "params": {"model": MODEL, "max_tokens": 400,
                "messages": [{"role": "user", "content": t}]}}
    for i, t in enumerate(tickets)])

# later: poll batch.processing_status, then read results by custom_id
print(batch.id, batch.processing_status)''',
   "lang": "python"},
  {"name": "Errors, rate limits and retries",
   "body": "There are four families of failure and they want different handling. A 400 means the request is wrong: a malformed block, a schema the model cannot satisfy, a missing field. Retrying it wastes money and hides the bug. A 401 or 403 is a key or permission problem, which a retry will never fix. A 429 is a rate limit, and the error names the scope, requests per minute, input tokens per minute or output tokens per minute, so the right response depends on which one you hit; back off with jitter and honour any retry-after header. A 500 or 529 is the provider having a bad minute: retry with backoff, cap the attempts, and have a fallback message or a smaller model. A timeout is the dangerous one, because the request may have succeeded on the server, so a blind retry around a tool that charges a card charges it twice. That is what idempotency keys are for. The SDK retries some of this for you with its own bounded policy; know what it does before you add a second retry loop on top, because two layers multiply into a very long wait.",
   "code": r'''import os, random, time
import anthropic

client = anthropic.Anthropic(max_retries=0)      # this code owns the retry policy
MODEL = os.environ["ANTHROPIC_MODEL"]

def call_with_retry(req, attempts=4):
    for i in range(attempts):
        try:
            return client.messages.create(**req)
        except anthropic.RateLimitError as e:            # 429: back off
            wait = float(e.response.headers.get("retry-after", 2 ** i))
            time.sleep(min(60, wait) * (0.5 + random.random()))
        except anthropic.APIStatusError as e:
            if e.status_code < 500:                      # 4xx: your bug, do not retry
                raise
            if i == attempts - 1:
                raise
            time.sleep(min(30, 2 ** i) * (0.5 + random.random()))
        except anthropic.APIConnectionError:             # timeout: safe only if idempotent
            if i == attempts - 1:
                raise
    raise RuntimeError("unreachable")''',
   "lang": "python"},
  {"name": "Sampling parameters: temperature, top_p and top_k",
   "body": "Temperature scales the randomness of the next-token choice. Low values make the same prompt produce nearly the same answer, high values make it wander, and zero is as close to deterministic as the API gets, which is close and not exact. top_p is nucleus sampling: keep the smallest set of tokens whose probabilities add up to p and sample from those. top_k keeps the k most likely tokens. They all reshape the same distribution, so changing temperature and top_p together makes the result impossible to reason about, and the usual advice is to set one and leave the rest at their defaults. The mapping to work is simple: extraction, classification, routing and anything with a schema want temperature near zero, because variety is a defect there. Drafting, naming and brainstorming want something higher, because the first answer is often the most obvious one. Temperature cannot fix a prompt that is ambiguous, and raising it to get more creative output usually produces more confident nonsense. Determinism at zero is a convenience for tests, not a guarantee to build a cache on.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

def extract(text):
    """Deterministic job: one right answer, so no variety wanted."""
    return client.messages.create(
        model=MODEL, max_tokens=300, temperature=0,
        system="Return only the fields asked for.",
        messages=[{"role": "user", "content": f"Extract the invoice number: {text}"}])

def brainstorm(problem, n=5):
    """Divergent job: variety is the point, so sample warm."""
    out = set()
    for _ in range(n):
        r = client.messages.create(
            model=MODEL, max_tokens=200, temperature=0.9, top_p=0.95,
            messages=[{"role": "user", "content": f"One name for: {problem}"}])
        out.add(r.content[0].text.strip())
    return out

print(extract("Invoice INV-2291 for 4,200 due 30 Dec").content[0].text)
print(len(brainstorm("a CLI that reviews SQL")), "distinct names")''',
   "lang": "python"},
  {"name": "Stop sequences",
   "body": "A stop sequence is a string that ends generation when the model produces it. The text is not included in the output, and stop_reason comes back as stop_sequence so you can tell a deliberate stop from a natural end or a token cap. It is the cheapest way to keep a chatty model inside a format when you cannot use a tool schema: ask for a header, stop at the next header, and you get one section instead of five. Two rules keep it predictable. Choose a sequence that cannot appear in legitimate output, because a stop on a common word truncates mid-sentence and the answer looks broken rather than stopped. And remember the sequence is matched as text, so trailing whitespace and newline handling differ from what you expect; if the output keeps losing its last line, the stop sequence is probably eating it. Use it for format control, not for length control, since max_tokens is the field for that, and not as a replacement for structured output, since a stopped string still needs parsing.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

# one section per call: stop when the model starts the next heading
r = client.messages.create(
    model=MODEL, max_tokens=600,
    stop_sequences=["\n## "],          # not included in the output
    system="Write release notes. Use ## headings. Do not repeat a heading.",
    messages=[{"role": "user", "content": "Write the Notes and the Upgrade sections."}])

print(r.stop_reason)                   # 'stop_sequence' when it hit the heading
print(r.content[0].text)

# a stop that cannot appear in real output is safer than a stop on a word
r2 = client.messages.create(
    model=MODEL, max_tokens=200, stop_sequences=["<END>"],
    messages=[{"role": "user", "content": "List three HTTP status codes, then <END>."}])
print(repr(r2.content[0].text))''',
   "lang": "python"},
  {"name": "Parallel tool calls",
   "body": "One assistant turn can contain several tool_use blocks, which is the model saying it wants three independent lookups before it can answer. The protocol has one rule that trips people up: every tool_use id must come back in a single user message, as one tool_result block per id. Splitting the results across two user messages is rejected, and so is dropping one because it failed. That shape is also an opportunity, because the blocks are independent by construction, so the handler should run them concurrently and let the slowest one set the latency instead of the sum. Give the fan-out a deadline and return a timeout result for anything that misses it, so one slow tool cannot hold the whole turn. A failed call comes back with is_error and a message the model can act on, which is better than an exception that kills the turn. If a tool has side effects, run the writes in a fixed order even when the reads are concurrent, and key each one so a retry cannot double it.",
   "code": r'''import asyncio, json, os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
TOOLS = [{"name": "get_stock", "description": "Stock for one sku",
          "input_schema": {"type": "object", "properties": {"sku": {"type": "string"}},
                           "required": ["sku"]}}]

async def get_stock(sku):
    await asyncio.sleep(0.05)
    return {"sku": sku, "on_hand": 12}

async def run_block(b, deadline=2.0):
    try:
        out = await asyncio.wait_for(get_stock(**b.input), deadline)
        return {"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out)}
    except Exception as e:
        return {"type": "tool_result", "tool_use_id": b.id,
                "content": f"error: {e}", "is_error": True}

async def turn(msgs):
    r = client.messages.create(model=MODEL, max_tokens=600, tools=TOOLS, messages=msgs)
    if r.stop_reason != "tool_use":
        return r
    msgs.append({"role": "assistant", "content": r.content})
    blocks = [b for b in r.content if b.type == "tool_use"]
    # every tool_use id answered, in one user message, run concurrently
    msgs.append({"role": "user", "content": await asyncio.gather(*(run_block(b) for b in blocks))})
    return await turn(msgs)

print(asyncio.run(turn([{"role": "user", "content": "Do we have sku A1 and sku B2?"}])))''',
   "lang": "python"},
  {"name": "Vision and multimodal input",
   "body": "An image goes in as a content block alongside text blocks in the same user message: either base64 bytes with a media type, or a URL the API fetches. Order matters, because the model reads the blocks in sequence and a question that follows the image is answered about that image. Images cost tokens in proportion to their pixel area, so a 4000 pixel screenshot is expensive and no more legible than a resized one; resize to something around 1500 pixels on the long edge before sending, and crop to the region that matters. The quality ceiling is resolution, not model intelligence: small print in a dense table is unreadable at thumbnail size, and no prompt fixes that. Use vision for layout, forms, screenshots and photos of things, and do not use it as an OCR engine for a scanned contract when a text extraction step exists. Ask for what you want in structured terms, one question per image, and validate the answer like any other model output.",
   "code": r'''import base64, os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

def image_block(path):
    data = base64.standard_b64encode(open(path, "rb").read()).decode()
    media = "image/png" if path.endswith(".png") else "image/jpeg"
    return {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}}

r = client.messages.create(
    model=MODEL, max_tokens=500, temperature=0,
    messages=[{"role": "user", "content": [
        image_block("receipt.jpg"),                 # image first, question after
        {"type": "text", "text": "Return the merchant, the total and the date as JSON."},
    ]}])
print(r.content[0].text)

# a URL instead of bytes, when the image is already hosted somewhere public
r2 = client.messages.create(
    model=MODEL, max_tokens=300,
    messages=[{"role": "user", "content": [
        {"type": "image", "source": {"type": "url", "url": "https://example.com/chart.png"}},
        {"type": "text", "text": "What is the highest bar?"}]}])
print(r2.content[0].text)''',
   "lang": "python"},
  {"name": "Extended thinking",
   "body": "Extended thinking asks the model to work through a problem in its own scratch space before it answers, and returns that work as thinking blocks alongside the answer. You turn it on with a thinking budget, which is a ceiling on how many tokens the reasoning may use, and the budget has to leave room inside max_tokens for the answer itself, so a budget that fills the whole request produces a truncated reply. Reasoning tokens are billed as output, which is the real cost of the feature: a hard problem gets a better answer and a bigger invoice. Two rules matter in code. In a multi-turn or tool loop the thinking blocks from the previous assistant turn must be passed back unmodified in the assistant message, or the model loses the thread of its own reasoning and the request may be rejected. And thinking is not a debugging window: it is a summary of the reasoning, not the full internal trace, so do not build a feature that depends on reading it.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

msgs = [{"role": "user", "content": "A shop sells 3 items at 40 each and gives 15 percent off "
                                    "orders over 100. What does the customer pay, and why?"}]
r = client.messages.create(
    model=MODEL, max_tokens=3000,
    thinking={"type": "enabled", "budget_tokens": 1500},   # reasoning allowance, under max_tokens
    messages=msgs)

for block in r.content:
    if block.type == "thinking":
        print("[reasoning used]", len(block.thinking), "chars")
    elif block.type == "text":
        print(block.text)

# the next turn must carry the thinking block back, unmodified
msgs.append({"role": "assistant", "content": r.content})
msgs.append({"role": "user", "content": "Now do it for 5 items at 40."})
r2 = client.messages.create(model=MODEL, max_tokens=3000,
                            thinking={"type": "enabled", "budget_tokens": 1500},
                            messages=msgs)
print(r2.content[-1].text)''',
   "lang": "python"},
  {"name": "Citations",
   "body": "Citations make the model point at the part of a document it used. You pass the documents as content blocks with citations enabled, and the text blocks in the reply come back with citation entries that carry the quoted span, which document it came from, and character offsets into that document, plus a page number when the source was a PDF. That is the difference between an answer a user can check and an answer they have to trust. Two things to get right. The documents are sent with the request, so this is a feature for a handful of documents you already chose, not a replacement for retrieval over a corpus. And a citation proves the sentence came from the document, not that the document is correct or current, so a stale policy cited perfectly is still a stale policy. Store the cited spans with the answer if the answer is going to be audited, because the offsets only mean something against the exact version of the document you sent.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
REFUND_POLICY = """Refunds are issued within 14 days of delivery.
Items must be unworn. Sale items are final and cannot be refunded.
Shipping is not refunded unless the item arrived damaged."""

r = client.messages.create(
    model=MODEL, max_tokens=500,
    messages=[{"role": "user", "content": [
        {"type": "document",
         "source": {"type": "text", "media_type": "text/plain", "data": REFUND_POLICY},
         "title": "Refund policy", "citations": {"enabled": True}},
        {"type": "text", "text": "Can I refund a sale item?"}]}])

for block in r.content:
    if block.type != "text":
        continue
    print(block.text)
    for c in (block.citations or []):
        print("  cited:", repr(c.cited_text), "doc", c.document_index)''',
   "lang": "python"},
  {"name": "MCP integration",
   "body": "MCP is a protocol for exposing tools and data to a model from a separate process, so the same server works with any client instead of every application writing its own Slack or Postgres integration. A server publishes tools with schemas, resources with URIs, and prompts; a client connects, lists what is available, and calls them. In an application the shape is the same as ordinary tool use: list the server's tools, convert each into a tool definition, run the loop, and proxy each call to the server. The API also offers a connector that lets it reach a remote MCP server directly, which saves you the proxy but moves the call inside the provider's boundary. The judgement calls are the same either way. A remote server is third party code with access to whatever you give it, so allowlist the servers, keep credentials in the server's own config rather than the prompt, and treat everything a server returns as untrusted text, because a resource can contain instructions as easily as data.",
   "code": r'''import json, os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

class McpServer:
    """Minimal stand-in for an MCP client session: list tools, call one."""
    def __init__(self, name, tools, handler):
        self.name, self.tools, self.handler = name, tools, handler

    def as_anthropic_tools(self):
        return [{"name": f"{self.name}__{t['name']}", "description": t["description"],
                 "input_schema": t["input_schema"]} for t in self.tools]

    def call(self, name, args):
        tool = name.split("__", 1)[1]
        return self.handler(tool, args)

docs = McpServer("docs",
    [{"name": "search", "description": "Search internal docs",
      "input_schema": {"type": "object", "properties": {"q": {"type": "string"}},
                       "required": ["q"]}}],
    lambda tool, args: {"hits": [f"result for {args['q']}"]})

msgs = [{"role": "user", "content": "Find the onboarding checklist."}]
r = client.messages.create(model=MODEL, max_tokens=600, tools=docs.as_anthropic_tools(), messages=msgs)
if r.stop_reason == "tool_use":
    msgs.append({"role": "assistant", "content": r.content})
    msgs.append({"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": b.id,
         "content": json.dumps(docs.call(b.name, b.input))}
        for b in r.content if b.type == "tool_use"]})
    r = client.messages.create(model=MODEL, max_tokens=600, tools=docs.as_anthropic_tools(), messages=msgs)
print(r.content[0].text)''',
   "lang": "python"},
  {"name": "Evaluation and testing",
   "body": "A prompt is code, and code without tests is a guess. The workable version is small: collect thirty to a hundred real inputs with the output you would accept, run the prompt over them, and assert on the properties that matter rather than on exact text. For structured output that means the schema and the values. For free text it means a rubric, either a keyword check, a handful of must-mention facts, or a second model call grading against written criteria. Record the pass rate, not just pass or fail, so a change that fixes two cases and breaks three is visible. Put the suite in CI with a fixed temperature and a small subset on every pull request, and the full set nightly, because every run costs money. Then keep the failures: each production incident becomes a case, and the set slowly becomes the specification of what your prompt is supposed to do. A change that improves the average while breaking a case you already knew about is the one to catch before it ships.",
   "code": r'''import json, os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
CASES = [("My card was charged twice", "billing"),
         ("The export button does nothing", "bug"),
         ("Do you ship to Nepal?", "other")]

def classify(text):
    r = client.messages.create(model=MODEL, max_tokens=20, temperature=0,
        system="Reply with one word: billing, bug or other.",
        messages=[{"role": "user", "content": text}])
    return r.content[0].text.strip().lower()

def run_suite(cases=CASES, threshold=0.9):
    passed = [classify(t) == want for t, want in cases]
    rate = sum(passed) / len(passed)
    print(f"{sum(passed)}/{len(passed)} = {rate:.0%}")
    for (t, want), ok in zip(cases, passed):
        if not ok:
            print("  FAIL", repr(t), "wanted", want, "got", classify(t))
    assert rate >= threshold, "prompt regression"

run_suite()''',
   "lang": "python"},
  {"name": "Safety and moderation",
   "body": "A hosted model already refuses a large class of requests, and the part you own is everything around that. A refusal is a legitimate response, not an error: it arrives as a short message with a stop_reason that says the model declined, so your code should show it calmly, log it, and not retry it in a loop hoping for a different answer. Inputs are the first layer: validate length, strip control characters, and screen anything user generated against your own policy before it reaches the model, because a moderation pass you control is cheaper than a policy change you cannot. Outputs are the second: a generated link, a generated SQL statement or a generated shell command is untrusted text and must be validated before it is executed, which is the same rule as tool arguments. Tool access is the third and the most important, since a model with a delete tool and a vague instruction will eventually delete something: scope credentials to the minimum, require confirmation for destructive actions, and keep an audit log of every tool call with the arguments.",
   "code": r'''import os
import anthropic

client = anthropic.Anthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]

BLOCKED = ("home address", "card number", "password")

def safe_answer(question):
    low = question.lower()
    if any(b in low for b in BLOCKED):
        return {"answer": "I cannot help with that. Please contact support.", "refused": True}
    r = client.messages.create(
        model=MODEL, max_tokens=400,
        system="You are a support assistant. Decline anything outside product support.",
        messages=[{"role": "user", "content": question}])
    if r.stop_reason == "refusal":                       # a decline, not a failure
        return {"answer": "I cannot answer that one.", "refused": True}
    return {"answer": r.content[0].text, "refused": False}

print(safe_answer("What is my card number?"))
print(safe_answer("How do I reset my password?")["answer"])''',
   "lang": "python"},
  {"name": "Concurrency and throughput",
   "body": "Rate limits are counted per organisation and per model, in several dimensions at once: requests per minute, input tokens per minute and output tokens per minute. Which one binds depends on your traffic, and a service sending a few very long documents hits the token limit while its request rate looks idle, so measure both before you size anything. The first design decision is concurrency, not retries: an async client with a semaphore set below your observed ceiling keeps you under the limit and turns a 429 storm into a queue. The second is queueing. Interactive calls should go to the front and batch work should be submitted as a batch rather than competing for the same capacity, because a nightly job that saturates the limit will page someone at 2am about slow chat replies. The third is pooling: reuse one client for the process, since each client carries its own connection pool and its own retry policy. If the volume is predictable and the latency matters, ask about provisioned throughput, which buys capacity ahead of time instead of racing for it.",
   "code": r'''import asyncio, os
import anthropic

client = anthropic.AsyncAnthropic()
MODEL = os.environ["ANTHROPIC_MODEL"]
SEM = asyncio.Semaphore(8)          # stay under the observed requests-per-minute ceiling

async def one(text):
    async with SEM:
        r = await client.messages.create(
            model=MODEL, max_tokens=200, temperature=0,
            messages=[{"role": "user", "content": f"One-line summary: {text}"}])
        return r.content[0].text.strip()

async def run(items):
    results = await asyncio.gather(*(one(t) for t in items), return_exceptions=True)
    ok = [r for r in results if isinstance(r, str)]
    bad = [r for r in results if not isinstance(r, str)]
    return ok, bad

if __name__ == "__main__":
    ok, bad = asyncio.run(run(["ticket one", "ticket two", "ticket three"]))
    print(len(ok), "ok,", len(bad), "failed")''',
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
