# -*- coding: utf-8 -*-
"""Deep page: model selection and inference optimization."""
PAGE = {'title': 'Model selection and inference optimization',
 'standfirst': 'Choosing a model is a purchasing decision with six axes, and optimizing inference is arithmetic. '
               'Both are decided on your own traffic, not on a leaderboard.',
 'what': {'plain': 'Model selection is picking the smallest model that clears your quality bar at the latency and '
                   'cost you can afford. Inference optimization is everything that makes that model cheaper or '
                   'faster without lowering the quality you measured.',
          'picture': 'A support classifier runs 40,000 times a month. A frontier model at 12 rupees per thousand '
                     "requests costs more than the team's hosting; a small model at 90 paise, with a cascade that "
                     'escalates 8 percent of traffic, matches it on the eval set for a fraction.',
          'aside': 'You will spend more time on this than on prompt wording. Every rupee of an LLM bill and every '
                   '100ms of latency comes from a decision on this page.'},
 'why': {'problem': "Leaderboards measure general ability on somebody else's questions, and every product has its "
                    'own distribution: Hinglish support tickets, invoices from six vendors, code in one framework. A '
                    'model can win a benchmark and lose on your traffic, and you only find out by measuring.',
         'before': 'Before hosted inference, choosing a model meant a procurement cycle. Now it means an afternoon '
                   'of running three candidates on your eval set, and the difference between the cheapest and the '
                   'most expensive option is often 20 times the price for two points of accuracy.',
         'aside': 'The optimisation work is old systems engineering wearing new names: batching, caching, '
                  'quantisation and routing were all standard before anyone called a model a service.'},
 'concepts': [{'name': 'Choose on your own eval set, not a leaderboard',
               'body': 'A leaderboard measures general ability on somebody else questions. Your product has its own '
                       'distribution: Hinglish support tickets, invoices from six vendors, one framework worth of '
                       'code. Build the eval set before the shortlist, from real inputs, with the answer you '
                       'actually want and a metric that reflects the decision. Fifty to two hundred rows is enough '
                       'to separate candidates, and the rows must be ones you can defend, because a wrong label '
                       'quietly becomes a requirement. Then every candidate is judged on the same rows, and the '
                       'winner is the cheapest model that clears the bar rather than the one with the best '
                       'marketing. Two habits keep the set honest. Hold out a slice you do not look at while '
                       'iterating, so the final number is not the number you tuned against. And keep adding the '
                       'production failures that got past it, because the eval set that never changes stops '
                       'describing your traffic within a quarter.',
               'lang': 'python',
               'code': 'import json\n'
                       '\n'
                       'rows = [\n'
                       '    {"input": "mera order 3 din se nahi aaya", "expected": "delivery_delay"},\n'
                       '    {"input": "refund kab milega", "expected": "refund_status"},\n'
                       ']\n'
                       '\n'
                       'def score(model, rows):\n'
                       '    hits = sum(1 for r in rows if model(r["input"]) == r["expected"])\n'
                       '    return hits / len(rows)\n'
                       '\n'
                       'for name in ("small", "mid", "large"):\n'
                       '    print(name, round(score(load(name), rows), 3))\n'
                       '\n'
                       '# the winner is the cheapest model above the bar, not the best score\n'
                       'BAR = 0.90\n'
                       'ok = [(cost(n), n) for n in ("small", "mid", "large") if score(load(n), rows) >= BAR]\n'
                       'print("cheapest that clears the bar:", min(ok)[1])'},
              {'name': 'The six axes, decided before you look at models',
               'body': 'Six properties decide a model, and five of them are requirements rather than preferences: '
                       'quality on your task, latency at p95, cost per thousand requests, context length, licence '
                       'and terms, and data residency. Write the acceptable range for each before the shortlist '
                       'exists, because the alternative is a review where everyone argues from a different axis. '
                       'Quality is a number from your eval set with a floor. Latency is a p95 in milliseconds, not '
                       'an average. Cost is a monthly figure at current volume plus a growth assumption. Context '
                       'length is the largest realistic input, with headroom, since a retrieval prompt grows. '
                       'Licence covers commercial use, fine-tuning rights and whether inputs train a shared model. '
                       'Residency is where the data is processed and stored, which is a legal question in most '
                       'jurisdictions and not a performance one. With those six written down, the shortlist is '
                       'mechanical and the argument in review is about requirements rather than vibes.',
               'lang': 'python',
               'code': 'REQUIREMENTS = {\n'
                       '    "quality_floor": 0.90,        # on our eval set\n'
                       '    "p95_latency_ms": 1200,\n'
                       '    "max_cost_per_1k": 4.00,      # rupees, at current volume\n'
                       '    "context_tokens": 32_000,     # largest realistic prompt plus headroom\n'
                       '    "licence": {"commercial_ok": True, "fine_tuning_ok": True, "no_training_on_inputs": '
                       'True},\n'
                       '    "residency": {"IN", "EU"},\n'
                       '}\n'
                       '\n'
                       'def passes(card):\n'
                       '    return (\n'
                       '        card["quality"] >= REQUIREMENTS["quality_floor"]\n'
                       '        and card["p95_ms"] <= REQUIREMENTS["p95_latency_ms"]\n'
                       '        and card["cost_per_1k"] <= REQUIREMENTS["max_cost_per_1k"]\n'
                       '        and card["context"] >= REQUIREMENTS["context_tokens"]\n'
                       '        and all(card["licence"].get(k) == v for k, v in REQUIREMENTS["licence"].items())\n'
                       '        and card["region"] in REQUIREMENTS["residency"]\n'
                       '    )\n'
                       '\n'
                       'print([c["name"] for c in candidates if passes(c)])'},
              {'name': 'Cost per thousand requests, at the latency you promised',
               'body': 'Cost is input tokens times the input price plus output tokens times the output price, '
                       'multiplied by volume. Output tokens usually cost several times what input tokens cost, which '
                       'has two consequences people miss: a chattier model costs more than a longer prompt, and '
                       'asking for a shorter answer is often the largest saving available. Do the arithmetic per '
                       'thousand requests at your real token distribution, not per token, because that is the number '
                       'a budget conversation is about. Then do it again at the latency you promised, since the '
                       'cheap model that needs three retries is not cheap, and the expensive model that answers in '
                       'one call may be. Keep the estimate in the repository next to the prompt, so a prompt change '
                       'that doubles the input tokens shows up as a cost change in review rather than in next month '
                       'invoice. The same arithmetic decides a cascade: the blended cost is the cheap model on every '
                       'request plus the expensive model on the escalated fraction.',
               'lang': 'python',
               'code': 'def cost_per_1k(in_tokens, out_tokens, in_price, out_price):\n'
                       '    return 1000 * (in_tokens / 1e6 * in_price + out_tokens / 1e6 * out_price)\n'
                       '\n'
                       'small = cost_per_1k(in_tokens=1800, out_tokens=120, in_price=0.35, out_price=1.40)\n'
                       'large = cost_per_1k(in_tokens=1800, out_tokens=120, in_price=3.00, out_price=12.00)\n'
                       'print(round(small, 2), round(large, 2))       # 0.8, 6.84\n'
                       '\n'
                       '# the cascade: small on everything, large on the escalated fraction\n'
                       'ESCALATION = 0.12\n'
                       'blended = small + ESCALATION * large\n'
                       'print(round(blended, 2))                      # 1.62, about a quarter of large alone\n'
                       '\n'
                       '# and the retry tax: a model that needs 1.4 attempts is 40% more expensive\n'
                       'print(round(small * 1.4, 2))'},
              {'name': 'Cascades: small first, escalate the hard ones',
               'body': 'A cascade sends every request to the cheap model, checks the answer, and sends only the '
                       'failures to the expensive one. The check is the design: a confidence score the model '
                       'returns, a validator on the output, a schema that fails to parse, or a cheap classifier '
                       'trained on your own labelled examples. With an escalation rate of eight to fifteen percent '
                       'you keep most of the quality at a fraction of the cost, and the escalation rate becomes an '
                       'operational number you watch like an error rate, because a prompt change that pushes it to '
                       'forty percent has quietly doubled the bill. Two traps. The cheap model must fail in a '
                       'detectable way, or the cascade escalates nothing and ships its worst answers. And the '
                       'cascade must keep the two models interchangeable at the interface, with the same schema and '
                       'the same contract, or the code grows a branch for every model pair.',
               'lang': 'python',
               'code': 'def answer(question):\n'
                       '    first = cheap_model(question, schema=Answer)\n'
                       '    if first.confidence >= 0.75 and valid(first):\n'
                       '        return first, "small"\n'
                       '    second = strong_model(question, schema=Answer)\n'
                       '    return second, "large"\n'
                       '\n'
                       'escalated = 0\n'
                       'for q in traffic_sample:\n'
                       '    out, used = answer(q)\n'
                       '    escalated += used == "large"\n'
                       '    record(q, out, used)\n'
                       '\n'
                       'print("escalation rate", round(escalated / len(traffic_sample), 3))   # target: 0.08 to '
                       '0.15'},
              {'name': 'Batching, continuous batching and the latency you trade',
               'body': 'A batch runs several requests through one forward pass, which raises throughput and lowers '
                       'cost per token on your own hardware. The cost is that every request in the batch waits for '
                       'the slowest member, so a fixed batch of thirty two is a latency decision, not just a '
                       'throughput one. Continuous batching, which is what a real serving engine does, adds a '
                       'request to a running batch as soon as a slot frees rather than waiting for the whole batch '
                       'to finish, and that is the difference between a naive loop and vLLM or an equivalent. For a '
                       'hosted API the provider does the batching and you see the effect as a latency distribution '
                       'rather than a knob. Two limits bound the win: memory, since a bigger batch needs more key '
                       'and value cache, and the tail, since a long request in the batch holds the others. Batch for '
                       'offline work where latency does not matter, and measure p95 rather than throughput when the '
                       'batch serves users.',
               'lang': 'python',
               'code': '# offline: batch size is a throughput decision, latency is irrelevant\n'
                       'def run_batch(items, size=32):\n'
                       '    out = []\n'
                       '    for i in range(0, len(items), size):\n'
                       '        out.extend(model.generate(items[i:i + size]))\n'
                       '    return out\n'
                       '\n'
                       '# online: bound the batch by time, not by count, so a slow request cannot\n'
                       '# hold the others for longer than the budget\n'
                       'def run_window(requests, max_wait_ms=50):\n'
                       '    deadline = time.monotonic() + max_wait_ms / 1000\n'
                       '    batch = []\n'
                       '    while requests and time.monotonic() < deadline:\n'
                       '        batch.append(requests.pop(0))\n'
                       '    return model.generate(batch) if batch else []\n'
                       '\n'
                       'print(len(run_batch(list(range(100)))))     # 100, in four batches of 32'},
              {'name': 'Quantisation, with the quality check attached',
               'body': 'Quantisation stores the weights in fewer bits, which cuts memory and usually speeds up '
                       'inference. Eight bit precision is close to free in quality on most tasks and halves the '
                       'memory. Four bit cuts memory further and costs a little accuracy, unevenly: a summarisation '
                       'task may not notice, while an extraction task that has to reproduce a sixteen digit number '
                       'will. The only defensible method is to quantise and then run the same eval set, per task, '
                       'because the loss lands where it lands and it is not predictable from a benchmark. Two '
                       'practical notes. Measure tokens per second as well as quality, since some quantised kernels '
                       'are slower on some hardware. And pin the quantised artefact by hash, because a re-downloaded '
                       'quantisation is not guaranteed to be the model you evaluated.',
               'lang': 'python',
               'code': 'baseline = evaluate(model, eval_rows)              # fp16\n'
                       'q8 = evaluate(load_quantised(model, bits=8), eval_rows)\n'
                       'q4 = evaluate(load_quantised(model, bits=4), eval_rows)\n'
                       '\n'
                       'for name, res in (("fp16", baseline), ("int8", q8), ("int4", q4)):\n'
                       '    print(name, {k: round(v, 3) for k, v in res.items()})\n'
                       '\n'
                       "# fp16 {'extract': 0.94, 'summarise': 0.88, 'numbers': 0.99}\n"
                       "# int8 {'extract': 0.93, 'summarise': 0.88, 'numbers': 0.99}\n"
                       "# int4 {'extract': 0.91, 'summarise': 0.87, 'numbers': 0.82}  <- the loss is in numbers\n"
                       '# ship int8, and keep fp16 for the numeric path'},
              {'name': 'Caching: prefixes, results, and the semantic trap',
               'body': 'Three caches are worth knowing. A prefix cache reuses the processed system prompt and '
                       'instructions, which is most of the input on every call, and it is nearly free to adopt if '
                       'you keep the stable part of the prompt first and the variable part last. A result cache keys '
                       'a whole response by a normalised request, which is exact and safe, and it is where a '
                       'repeated question costs nothing. A semantic cache embeds the question and serves a previous '
                       'answer when the similarity is above a threshold, and that is the trap: a threshold tuned for '
                       'one product serves a stale or subtly wrong answer for another, and the failure is invisible '
                       'because the response looks fluent and confident. If you use one, scope it per intent, keep '
                       'the matched question in the response metadata, and have an invalidation story for anything '
                       'time sensitive. A cache that cannot be invalidated is a cache that will eventually serve a '
                       'wrong price.',
               'lang': 'python',
               'code': 'import hashlib\n'
                       '\n'
                       'def key(question, model, temperature):\n'
                       '    norm = " ".join(question.lower().split())\n'
                       '    return hashlib.sha256(f"{model}|{temperature}|{norm}".encode()).hexdigest()\n'
                       '\n'
                       'def answer(question):\n'
                       '    k = key(question, MODEL, 0.0)\n'
                       '    if hit := cache.get(k):\n'
                       '        return hit, "cache"\n'
                       '    out = model(question, system=STABLE_SYSTEM_PROMPT)   # stable prefix first\n'
                       '    cache.set(k, out, ttl=3600)\n'
                       '    return out, "model"\n'
                       '\n'
                       '# a semantic cache needs a threshold, a scope, and an expiry\n'
                       'def semantic(question, scope="pricing"):\n'
                       '    vec = embed(question)\n'
                       '    best, sim = index.search(vec, scope=scope)\n'
                       '    if sim >= 0.97:\n'
                       '        return best.answer, f"semantic:{sim:.2f}"\n'
                       '    return None, "miss\\"'},
              {'name': 'Speculative decoding and distillation',
               'body': 'Speculative decoding runs a small draft model a few tokens ahead and has the large model '
                       'verify them in one pass. When the draft is usually right, which is true for predictable text '
                       'such as code or boilerplate, the result is the large model output at a fraction of the '
                       'latency, at the cost of memory for both models. It changes nothing about quality, which '
                       'makes it one of the few free wins in inference, and it does nothing when the text is '
                       'unpredictable, because every rejected draft is wasted work. Distillation is different in '
                       'kind: a small model is trained on a large model outputs, so the small model learns the task '
                       'rather than the language, and it pays off only when you have the volume to amortise the '
                       'training and the discipline to re-distil when the teacher changes. Both are worth a test and '
                       'neither is worth adopting on a benchmark: measure on your eval set, and measure the tail, '
                       'since a speculative decode can be slower than plain decoding when the draft model is wrong '
                       'often.',
               'lang': 'python',
               'code': '# speculative decoding: the draft proposes, the target verifies\n'
                       'def speculate(prompt, draft, target, k=4):\n'
                       '    proposed = draft.generate(prompt, max_tokens=k)\n'
                       '    verified = target.verify(prompt, proposed)      # accepts a prefix, rejects the rest\n'
                       '    accepted = verified["accepted"]\n'
                       '    return verified["text"], accepted / k           # acceptance rate is the metric\n'
                       '\n'
                       'text, rate = speculate("def parse_row(row):", draft_model, target_model)\n'
                       'print(round(rate, 2), len(text))                    # 0.82: most drafts were accepted\n'
                       '\n'
                       "# distillation: train the small model on the big model's outputs\n"
                       '# 1. sample real inputs, 2. collect teacher outputs, 3. fine-tune the student,\n'
                       '# 4. evaluate the student on the same rows the teacher was measured on'},
              {'name': 'Benchmark contamination and overfitting to the eval set',
               'body': 'Two ways a model looks better than it is. Contamination is a benchmark question appearing in '
                       'the training data, which inflates a published score and tells you nothing about your '
                       'traffic; it matters to you mainly as a reason to distrust a leaderboard gap of a few points. '
                       'Overfitting the eval set is the one you cause yourself: iterate the prompt against the same '
                       'hundred rows until they pass, and you have trained on the test set by hand. The symptoms are '
                       'a great eval number and a disappointing production number, with the gap growing every week '
                       'you tune. The controls are cheap. Keep a held out slice that is only run when you are '
                       'choosing, not while you are tuning. Refresh rows from production on a schedule, including '
                       'the failures. Report the number with its confidence interval, so a two point difference over '
                       'fifty rows is read as noise rather than a win. And write down the prompt version beside '
                       'every score, because a score with no version is a rumour.',
               'lang': 'python',
               'code': 'import random, math\n'
                       '\n'
                       'rows = load_eval_rows()\n'
                       'random.Random(7).shuffle(rows)\n'
                       'tune, holdout = rows[:80], rows[80:]\n'
                       '\n'
                       'best = None\n'
                       'for prompt in candidates:                 # iterate against tune only\n'
                       '    s = score(prompt, tune)\n'
                       '    if best is None or s > best[1]:\n'
                       '        best = prompt, s\n'
                       '\n'
                       'final = score(best[0], holdout)           # the number you report\n'
                       'n, p = len(holdout), final\n'
                       'ci = 1.96 * math.sqrt(p * (1 - p) / n)    # 95% interval, roughly\n'
                       'print("holdout", round(p, 3), "+/-", round(ci, 3))'},
              {'name': 'Latency budgets in percentiles, not averages',
               'body': 'An average latency is a number that hides the users who left. What a person experiences is '
                       'the tail, so the budget is written in percentiles: p50 for the typical request, p95 for the '
                       'one in twenty that feels slow, p99 for the one that times out and is retried. A service can '
                       'hold a 400 millisecond average while its p99 is six seconds, and the second number is the '
                       'one that generates complaints. Set the budget from the interaction, not from the model: a '
                       'search suggestion has a few hundred milliseconds, a chat reply can take a couple of seconds '
                       'if it starts streaming, a batch job has minutes. Then break the budget across the steps, '
                       'because a p95 of two seconds is a prefill budget, a decode budget and a network budget, and '
                       'only one of them is the model. Measure end to end from the client, since the server sees the '
                       'request after the network and reports a smaller number than the user experienced.',
               'lang': 'python',
               'code': 'import statistics\n'
                       '\n'
                       'def report(latencies_ms):\n'
                       '    latencies_ms = sorted(latencies_ms)\n'
                       '    def pct(p):\n'
                       '        i = min(len(latencies_ms) - 1, int(round(p / 100 * len(latencies_ms))) - 1)\n'
                       '        return latencies_ms[i]\n'
                       '    return {\n'
                       '        "p50": pct(50), "p95": pct(95), "p99": pct(99),\n'
                       '        "mean": round(statistics.mean(latencies_ms)),\n'
                       '        "max": latencies_ms[-1],\n'
                       '    }\n'
                       '\n'
                       'print(report([210, 240, 260, 300, 1200, 4800]))\n'
                       "# {'p50': 260, 'p95': 4800, 'p99': 4800, 'mean': 1168, 'max': 4800}\n"
                       '# the mean says 1.2s, the tail says one user in twenty waited 4.8s'},
              {'name': 'Rate limits, quotas and backpressure',
               'body': 'Every model API has a limit, and it is usually two: requests per minute and tokens per '
                       'minute, applied per key, per project or per organisation. A quota is the monthly ceiling '
                       'above which requests fail. Both are design inputs rather than surprises, so the client needs '
                       'a queue, a retry with jittered exponential backoff, and a budget per request, or a traffic '
                       'spike turns into a wall of 429s that the retry storm makes worse. The other direction '
                       'matters as much: your service needs to apply backpressure to its own callers rather than '
                       'accepting work it cannot serve, because an unbounded queue in front of a rate limited API '
                       'converts a slow response into a timeout and a memory problem. Measure the 429 rate and the '
                       'queue depth as first class metrics. And keep a token bucket for the expensive path, so one '
                       'feature cannot spend the whole quota and starve the rest of the product.',
               'lang': 'python',
               'code': 'import random, time\n'
                       '\n'
                       'def call_with_budget(fn, max_attempts=5, base=0.5):\n'
                       '    for attempt in range(max_attempts):\n'
                       '        try:\n'
                       '            return fn()\n'
                       '        except RateLimited as e:\n'
                       '            wait = min(8.0, base * 2 ** attempt) * (0.5 + random.random())\n'
                       '            time.sleep(wait)\n'
                       '        except QuotaExceeded:\n'
                       '            raise                       # retrying a monthly quota is pointless\n'
                       '    raise RuntimeError("rate limited after retries")\n'
                       '\n'
                       'class Bucket:\n'
                       '    def __init__(self, capacity, refill_per_s):\n'
                       '        self.capacity, self.tokens = capacity, capacity\n'
                       '        self.refill, self.last = refill_per_s, time.monotonic()\n'
                       '    def take(self, n=1):\n'
                       '        now = time.monotonic()\n'
                       '        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.refill)\n'
                       '        self.last = now\n'
                       '        if self.tokens < n:\n'
                       '            raise Backpressure("slow down")\n'
                       '        self.tokens -= n'},
              {'name': 'Streaming for perceived latency',
               'body': 'Streaming does not make a response faster; it makes the wait visible, and that is usually '
                       'the difference between a product that feels slow and one that feels instant. The first token '
                       'arrives in a fraction of the total time, so the number to measure is time to first token '
                       'alongside total time. It changes the failure modes: an error can arrive after the user has '
                       'already read half an answer, so the client needs a state for a partial answer that failed, '
                       'and the server needs to keep the stream open through the model call rather than buffering. '
                       'Structured output and streaming fight each other, since a half parsed JSON object is not '
                       'useful, which is why the common pattern is to stream prose for humans and to parse the '
                       'completed object at the end. Cache and billing are affected too: a streamed response still '
                       'bills its output tokens, and a prefix cache still applies.',
               'lang': 'python',
               'code': 'import time\n'
                       '\n'
                       'start = time.monotonic()\n'
                       'first = None\n'
                       'parts = []\n'
                       'for chunk in model.stream(prompt):\n'
                       '    if first is None:\n'
                       '        first = time.monotonic() - start        # time to first token\n'
                       '    parts.append(chunk)\n'
                       '    yield chunk                                  # to the client, unbuffered\n'
                       '\n'
                       'total = time.monotonic() - start\n'
                       'print("ttft", round(first, 3), "total", round(total, 3))\n'
                       '\n'
                       '# a stream that fails halfway needs a state for "partial answer"\n'
                       'try:\n'
                       '    text = "".join(parts)\n'
                       'except StreamBroken:\n'
                       '    text = "".join(parts)\n'
                       '    mark_partial(text, reason="stream_broken")'},
              {'name': 'Cold starts and warm pools',
               'body': 'A cold start is the time between a request arriving and a model being ready: loading '
                       'weights, allocating memory, warming the kernels. On a hosted API you see it as a slow first '
                       'call after a scale up or an idle period. On your own GPU it is seconds to minutes, and it is '
                       'the reason a serverless inference product has a keep warm setting. Three mitigations, in '
                       'order of cost. Keep a minimum pool warm, which trades money for the tail. Send a trivial '
                       'warm up request after a deploy or a scale event, so the first real user does not pay for '
                       'initialisation. And make the cold path visible in the metric, because a p99 that only moves '
                       'after a deploy is a cold start and not a model problem. The wrong fix is a bigger timeout, '
                       'which converts a slow first request into a slow first request that also holds a connection.',
               'lang': 'python',
               'code': 'def warm(pool, n=2):\n'
                       '    for _ in range(n):\n'
                       '        pool.generate("warm up", max_tokens=1)\n'
                       '\n'
                       'def serve(request, pool):\n'
                       '    started = time.monotonic()\n'
                       '    try:\n'
                       '        return pool.generate(request.prompt)\n'
                       '    finally:\n'
                       '        ms = (time.monotonic() - started) * 1000\n'
                       '        metrics.timing("inference.ms", ms, tags={"cold": str(ms > 2000).lower()})\n'
                       '\n'
                       '# after a deploy or a scale up, warm before the load balancer sends traffic\n'
                       'warm(pool)\n'
                       'print(pool.stats()["ready"])'},
              {'name': 'Autoscaling for inference',
               'body': 'Autoscaling a model server is not the same as autoscaling a web server. The unit is a '
                       'replica that holds weights in memory, so a new replica costs a load from disk or a network '
                       'pull, and the signal to scale on is queue depth or time to first token rather than CPU, '
                       'which sits low while a GPU waits on memory. Scale out before the queue grows, using a target '
                       'of in flight requests per replica, and scale in slowly with a long cooldown, because a '
                       'replica that just started is expensive and a replica that just stopped takes traffic with '
                       'it. Two constraints shape the numbers. The minimum replica count is a latency decision, '
                       'since zero replicas means a cold start for the first user. And the maximum is a cost '
                       'decision that needs a fallback, because at the ceiling the queue grows without bound unless '
                       'the service sheds load.',
               'lang': 'python',
               'code': 'def desired_replicas(queue_depth, in_flight_per_replica=8, minimum=2, maximum=20):\n'
                       '    want = math.ceil(queue_depth / in_flight_per_replica) + minimum\n'
                       '    return max(minimum, min(maximum, want))\n'
                       '\n'
                       'for depth in (0, 8, 40, 400):\n'
                       '    print(depth, "->", desired_replicas(depth))\n'
                       '\n'
                       '# 0 -> 2 (a floor, so the first user is not cold)\n'
                       '# 8 -> 3\n'
                       '# 40 -> 7\n'
                       '# 400 -> 20 (the ceiling: shed load past this, do not queue forever)'},
              {'name': 'Fallback models and routing',
               'body': 'A single model is a single point of failure: a regional outage, a quota, a deprecation '
                       'notice or a latency spike all become your outage. A fallback is a second model that can '
                       'serve the same request, with the same output schema, chosen when the first fails, times out '
                       'or is rate limited. It does not have to be as good, it has to be good enough to keep the '
                       'product up, and the response should record which model served it so a quality dip is '
                       'attributable. Routing is the planned version of the same idea: send simple requests to a '
                       'cheap model and hard ones to a strong one, based on a classifier, a length rule or a '
                       'cascade. Both need the same discipline, which is one interface and a schema that every model '
                       'satisfies, plus a test that runs the eval set against each fallback, because a fallback '
                       'nobody measures becomes the thing that serves your traffic during an incident.',
               'lang': 'python',
               'code': 'CHAIN = [("primary", primary_model), ("secondary", secondary_model), ("local", '
                       'local_model)]\n'
                       '\n'
                       'def complete(prompt):\n'
                       '    for name, model in CHAIN:\n'
                       '        try:\n'
                       '            out = model(prompt, schema=Answer, timeout=8)\n'
                       '            record(prompt, out, served_by=name)\n'
                       '            return out\n'
                       '        except (Timeout, RateLimited, ServerError) as e:\n'
                       '            record_failure(name, e)\n'
                       '    raise AllModelsFailed(prompt)\n'
                       '\n'
                       '# the fallback is only a fallback if it passes the same eval set\n'
                       'for name, model in CHAIN:\n'
                       '    print(name, score(model, eval_rows))'},
              {'name': 'Production A/B testing a model change',
               'body': 'A model change is a product change, so it is tested the way a product change is tested: a '
                       'fraction of traffic, a metric that matters, and a decision rule written before the test '
                       'starts. The unit of randomisation is the user, not the request, or one person sees both '
                       'behaviours and the comparison is mud. The metric is the outcome the product cares about, '
                       'such as resolution rate, edit distance on the generated reply or time to close, with latency '
                       'and cost as guardrails rather than as the goal. Run long enough to cover a weekly cycle, '
                       'since support traffic on a Monday is not traffic on a Sunday, and pre-register the sample '
                       'size, because a peeked test that stops when it looks good finds effects that are not there. '
                       'Keep the old model behind a flag for a fast rollback, and log the model version with every '
                       'event, since without it the analysis is a guess.',
               'lang': 'python',
               'code': 'def bucket(user_id):\n'
                       '    return "b" if hash_stable(user_id) % 100 < 10 else "a"   # 10% on the new model\n'
                       '\n'
                       'def handle(user_id, question):\n'
                       '    variant = bucket(user_id)\n'
                       '    model = MODELS[variant]\n'
                       '    out = model(question, schema=Answer)\n'
                       '    event("answered", user_id=user_id, variant=variant, model=model.version,\n'
                       '          latency_ms=out.ms, cost=out.cost, resolved=None)\n'
                       '    return out\n'
                       '\n'
                       '# the decision rule, written before the test:\n'
                       '# ship if resolution rate improves by >= 2 points and p95 latency rises by < 10%'},
              {'name': 'Observability of inference',
               'body': 'You cannot tune what you do not record. The minimum for an inference service is a row per '
                       'call with the model and version, the prompt template and version, input and output tokens, '
                       'latency split into time to first token and total, cost, the outcome, and a hash of the input '
                       'rather than the input itself. Aggregate that into four dashboards: volume and cost per '
                       'feature, latency percentiles, error rate by class including 429s and timeouts, and quality '
                       'signals such as schema failures, escalations and human overrides. Traces beat logs for the '
                       'multi step case, since a cascade or a retrieval pipeline is one user request spread over '
                       'several calls, and you need to see them together. Sampling keeps the cost sane: log every '
                       'error and every escalation, and a small percentage of the successes. The one thing not to '
                       'skip is the prompt version, because a quality change with no version in the row is a mystery '
                       'with a graph.',
               'lang': 'python',
               'code': 'import time, uuid\n'
                       '\n'
                       'def instrumented(fn, prompt_version):\n'
                       '    def wrapper(prompt, **kw):\n'
                       '        span = {"id": str(uuid.uuid4()), "prompt_version": prompt_version,\n'
                       '                "model": MODEL, "in_tokens": count_tokens(prompt)}\n'
                       '        started = time.monotonic()\n'
                       '        try:\n'
                       '            out = fn(prompt, **kw)\n'
                       '            span["out_tokens"] = count_tokens(out.text)\n'
                       '            span["ok"] = True\n'
                       '            return out\n'
                       '        except Exception as e:\n'
                       '            span["ok"] = False\n'
                       '            span["error"] = type(e).__name__\n'
                       '            raise\n'
                       '        finally:\n'
                       '            span["ms"] = round((time.monotonic() - started) * 1000, 1)\n'
                       '            span["cost"] = price(span.get("in_tokens", 0), span.get("out_tokens", 0))\n'
                       '            sink.write(span)\n'
                       '    return wrapper'},
              {'name': 'Concurrency, queueing and admission control',
               'body': 'A model server has a concurrency it serves well and a concurrency at which it collapses: '
                       'past the knee, every request slows down, the queue grows, and the latency curve goes '
                       'vertical while throughput falls. The knee is a property of the model, the batch size and the '
                       'hardware, and it is found by measurement, not by theory. The engineering is admission '
                       'control: a bounded queue in front of the model, a decision about what to do when it is full, '
                       'and a timeout that is shorter than the caller patience. Shedding load early with a clear '
                       'error is kinder than accepting work that will time out, and it keeps the requests already in '
                       'flight fast. For self-hosted inference the number to watch is tokens in flight per replica '
                       'rather than requests, because a request with a long prompt costs more of the same capacity '
                       'than a short one.',
               'lang': 'python',
               'code': 'class Gate:\n'
                       '    def __init__(self, max_in_flight, max_queue):\n'
                       '        self.max_in_flight, self.max_queue = max_in_flight, max_queue\n'
                       '        self.in_flight, self.queue = 0, 0\n'
                       '\n'
                       '    def enter(self):\n'
                       '        if self.in_flight < self.max_in_flight:\n'
                       '            self.in_flight += 1\n'
                       '            return True\n'
                       '        if self.queue < self.max_queue:\n'
                       '            self.queue += 1\n'
                       '            return "queued"\n'
                       '        return False                       # shed: the caller gets a fast 429\n'
                       '\n'
                       '    def leave(self):\n'
                       '        if self.in_flight > 0:\n'
                       '            self.in_flight -= 1\n'
                       '\n'
                       'gate = Gate(max_in_flight=16, max_queue=64)\n'
                       'print(gate.enter())                        # True, 16 concurrent requests'}],
 'worked': [{'title': 'Three models, one table, one decision',
             'problem': 'A support classifier needs a model. Marketing says frontier, finance says cheap, and nobody '
                        'has numbers. You have a day.',
             'steps': [{'text': 'Fix the requirements first, so the decision is about requirements and not about '
                                'brands.',
                        'code': 'REQ = {"quality_min": 0.90, "p95_ms_max": 800, "cost_per_1k_max": 5.0}'},
                       {'text': 'Run all three on the same 200 labelled tickets, measuring accuracy, p95 and cost '
                                'with your real prompt lengths.',
                        'code': 'for m in ("small", "mid", "frontier"):\n'
                                '    print(m, round(acc(m), 3), p95(m), round(cost_1k(m), 2))'},
                       {'text': "Check whether a cascade beats picking one, using the small model's confidence to "
                                'escalate.',
                        'code': 'esc = [c for c in cases if small(c["input"]).confidence < 0.8]\n'
                                'print(len(esc) / len(cases), "escalated")     # 0.09\n'
                                '# cascade: 0.93 accuracy at 1.6 rupees per 1k -> beats both single choices'},
                       {'text': 'Write the decision down with the numbers, including what would change it.',
                        'code': 'DECISION = {"choice": "cascade small->mid", "accuracy": 0.93,\n'
                                '            "cost_per_1k": 1.6, "p95_ms": 520,\n'
                                '            "revisit_if": "escalation rate above 20% or accuracy below 0.90"}'}],
             'final': 'A decision with three numbers and a revisit condition, which is what a review actually needs. '
                      'The frontier model was never required.'},
            {'title': 'Halving p95 without touching the model',
             'problem': 'A chat feature feels slow at the tail: p50 is 700ms but p95 is 4.2 seconds, and users '
                        'complain about the slow ones, not the average.',
             'steps': [{'text': 'Measure where the time goes: queueing, prefill, generation, or a downstream tool '
                                'call.',
                        'code': '# p50 700ms, p95 4200ms\n'
                                '# breakdown at p95: queue 1800ms, prefill 900ms, generation 1200ms, tool 300ms'},
                       {'text': 'Fix queueing first, because it dominates the tail: raise concurrency with a real '
                                'serving engine and cap queue depth.',
                        'code': '# vllm serve $MODEL --max-num-seqs 64\n'
                                '# and reject rather than queue beyond a depth you can serve'},
                       {'text': 'Cut prefill with prefix caching and shorter retrieved context.',
                        'code': '# stable system prompt first, retrieved chunks reranked to 4 instead of 12'},
                       {'text': 'Cap generation length and stream, so the first token arrives fast even when the '
                                'answer is long.',
                        'code': 'max_tokens=220, stream=True'},
                       {'text': 'Re-measure p50 and p95 after each change, one at a time.',
                        'code': '# p95 4200 -> 1400ms; p50 700 -> 620ms; cost per 1k down 22%'}],
             'final': 'A tail fixed by queue management, caching and streaming, with the model untouched. p95 is the '
                      'number users feel; averages hide the pain.'},
            {'title': 'Quantising a self-hosted model and proving it held',
             'problem': 'An 8B model runs in fp16 on two GPUs. You want it on one, and you need evidence that '
                        'quality did not move on your task.',
             'steps': [{'text': 'Record the fp16 baseline on your eval set, per field, not just overall.',
                        'code': 'base = evaluate(fp16, cases)     # overall 0.94; severity 0.88; product 0.97'},
                       {'text': 'Quantise with AWQ or GPTQ, and serve the same prompts.',
                        'code': '# vllm serve $MODEL --quantization awq --dtype half'},
                       {'text': 'Re-run the eval and compare per field, because the loss is uneven.',
                        'code': 'after = evaluate(awq, cases)     # overall 0.92; severity 0.81; product 0.97'},
                       {'text': 'Decide with the field that matters: if severity is the money field, 7 points is too '
                                'much and you look at 8-bit instead.',
                        'code': 'if after["severity"] < base["severity"] - 0.03:\n'
                                '    switch_to_int8()      # more memory, less loss'}],
             'final': 'A quantisation decision justified per field, with the memory saving and the accuracy cost '
                      'both written down.'}],
 'mistakes': [{'title': 'Choosing on a leaderboard',
               'wrong': 'pick the top model on a public benchmark and ship it',
               'right': 'pick the cheapest model that clears the bar on your own eval set',
               'why': 'A leaderboard measures somebody else questions, and the gap at the top is often inside the '
                      'noise. You find out in production, where a model that won by two points loses on Hinglish '
                      'tickets. The fix is fifty real rows and a metric you can defend.'},
              {'title': 'Optimising the average and shipping the tail',
               'wrong': 'p50 latency 300ms, so the service is fast',
               'right': 'a budget in p95 and p99, measured end to end from the client',
               'why': 'The average hides the users who waited four seconds, and those are the ones who complain or '
                      'leave. You find it in support tickets while the dashboard looks healthy. Write the budget in '
                      'percentiles and alert on the tail.'},
              {'title': 'Quantising without a task level quality check',
               'wrong': 'int4 because the benchmark said the loss is small',
               'right': 'the same eval set, per task, before and after the quantisation',
               'why': 'The loss is uneven and lands where it lands: numbers and exact strings suffer before prose '
                      'does. You find it as a wrong invoice total, not as a worse summary. Measure per task, and '
                      'keep the higher precision path for the fields that must be exact.'},
              {'title': 'A semantic cache that serves the wrong answer',
               'wrong': 'similarity above 0.8 returns the previous answer',
               'right': 'a high threshold, a scope per intent, the matched question in metadata, and an expiry',
               'why': 'A cache miss costs a call, a wrong cache hit costs trust, and the wrong answer is fluent so '
                      'nobody catches it in review. You find it when a customer is quoted last week price. Keep '
                      'exact caches for anything that changes, and expire semantic ones.'},
              {'title': 'Tuning against the eval set until it passes',
               'wrong': 'iterate the prompt on the same 100 rows for a week',
               'right': 'tune on a slice, report on a held out slice, refresh rows from production',
               'why': 'By the third day the score measures how well you memorised the rows, and the production '
                      'number stops moving. You find it as a widening gap between the eval and the dashboard. Hold '
                      'out rows, and add production failures on a schedule.'},
              {'title': 'Treating a rate limit as an outage',
               'wrong': 'retry immediately on 429 until it works',
               'right': 'a queue, jittered exponential backoff, a per request budget, and backpressure to callers',
               'why': 'An instant retry storm turns a limit into an outage and burns the quota that was left. You '
                      'find it in the 429 graph, spiking with your own retries. Back off with jitter, and shed load '
                      'at the front door rather than at the API.'},
              {'title': 'Retrying a quota error',
               'wrong': 'the same retry loop for 429 and for a monthly quota exceeded',
               'right': 'retry the rate limit, fail fast and alert on the quota',
               'why': 'A quota resets next month, so a retry loop spends the time and returns the same error with '
                      'more noise. You find it when the incident lasts hours and nothing recovers. Distinguish the '
                      'two errors at the client and treat the quota as a capacity bug.'},
              {'title': 'Buffering a stream to parse it',
               'wrong': 'collect the whole streamed response, then render it',
               'right': 'render as tokens arrive, and parse the completed object at the end',
               'why': 'Buffering throws away the only benefit streaming has, which is that the user sees something '
                      'in the first second. You find it in a perceived latency complaint with a healthy total time. '
                      'Stream the prose, and keep structured output on the non-streamed path.'},
              {'title': 'Autoscaling on CPU',
               'wrong': 'add replicas when CPU passes 70%',
               'right': 'scale on queue depth or time to first token, with a floor of warm replicas',
               'why': 'A GPU waiting on memory shows low CPU while the queue grows, so the scaler reacts after the '
                      'latency has already gone. You find it in a p95 spike that recovers by itself after two '
                      'minutes. Scale on the queue, and keep a minimum warm.'},
              {'title': 'One model with no fallback',
               'wrong': 'a single provider call with no second path',
               'right': 'a chain with the same schema, timeouts, and an eval run against each fallback',
               'why': 'A regional outage or a deprecation notice becomes your outage, and the fallback you never '
                      'measured becomes the quality you ship during it. You find it at the worst possible moment. '
                      'Keep a second model behind one interface, and test it on the same rows.'},
              {'title': 'Shipping a model change without a holdout',
               'wrong': 'deploy the new model to everyone because the eval improved',
               'right': 'a user level A/B with a pre-registered metric and a rollback flag',
               'why': 'The eval measures the task, not the product, and a small eval improvement can be a worse '
                      'experience at the edges. You find it in a metric nobody was watching. Randomise by user, '
                      'write the decision rule first, and keep the old model behind a flag.'},
              {'title': 'Logging prompts and not versions',
               'wrong': 'a log line with the text and the latency',
               'right': 'model version, prompt version, tokens, cost, outcome, and a hash of the input',
               'why': 'A quality change with no version attached is a graph with no explanation, and a log full of '
                      'raw prompts is a privacy problem. You find it in the review after a regression. Log the '
                      'version and the hash, and keep the text in a short lived store with access control.'}],
 'interview': [{'q': 'How do you choose a model for a product?',
                'a': 'Build the eval set from real inputs first, then write the six requirements: quality floor, p95 '
                     'latency, cost per thousand requests, context length, licence and residency. Shortlist against '
                     'those, score every candidate on the same rows, and pick the cheapest one that clears the bar. '
                     'The leaderboard is a way to build a shortlist, not a way to make the decision.'},
               {'q': 'What are the six axes, and which one is usually the constraint?',
                'a': 'Quality on your task, p95 latency, cost per thousand, context length, licence and terms, and '
                     'data residency. In practice latency or cost binds first for a consumer product, and residency '
                     'or licence binds first in a regulated one. Writing the ranges before the shortlist turns the '
                     'review into a requirements conversation.'},
               {'q': 'How do you compute cost per thousand requests?',
                'a': 'Input tokens times the input price plus output tokens times the output price, times a '
                     'thousand, at your real token distribution. Output usually costs several times input, so a '
                     'chattier model costs more than a longer prompt. Then add the retry tax, and for a cascade add '
                     'the escalated fraction at the expensive price.'},
               {'q': 'What is a cascade, and when does it help?',
                'a': 'A cheap model answers every request, a check decides whether to trust it, and only the '
                     'failures go to the expensive model. It helps when the cheap model fails in a detectable way '
                     'and the escalation rate stays near eight to fifteen percent. If the cheap model is confidently '
                     'wrong, the cascade just ships its worst answers faster.'},
               {'q': 'How does batching change latency and cost?',
                'a': 'A batch raises throughput and lowers cost per token, and every request in it waits for the '
                     'slowest member. Continuous batching, which a real serving engine does, adds requests to a '
                     'running batch so a slot is never idle. Offline work should batch hard; online work should '
                     'bound the batch by time and watch p95.'},
               {'q': 'What does quantisation cost you?',
                'a': 'Memory drops and speed usually rises, and accuracy falls unevenly: prose survives four bit '
                     'well, exact numbers and long identifiers do not. I quantise, then run the same eval set per '
                     'task, and keep a higher precision path for the fields that must be exact. I also pin the '
                     'quantised artefact, because a re-downloaded one is not the model I measured.'},
               {'q': 'How would you halve p95 latency?',
                'a': 'Measure first, split into time to first token, decode and network. Then in order: stream so '
                     'perceived latency drops, shorten the output with a schema, cache the stable prefix, cut the '
                     'prompt, route simple requests to a smaller model, and add capacity or warm replicas for the '
                     'tail. Only then consider speculative decoding.'},
               {'q': 'What is the difference between a prefix cache and a semantic cache?',
                'a': 'A prefix cache reuses the processed stable prompt, which is exact and nearly free to adopt. A '
                     'semantic cache serves a previous answer to a similar question, which can be wrong in a fluent '
                     'way. I use prefix and exact caches freely, and treat a semantic cache as a feature with a '
                     'threshold, a scope and an expiry, never as an optimisation.'},
               {'q': 'How do you know a benchmark score is telling the truth?',
                'a': 'You do not, and that is the point: contamination inflates published numbers and a few points '
                     'at the top are usually noise. I use benchmarks to build a shortlist and my own rows to decide. '
                     'The number I trust is the one from my eval set, with a confidence interval and a prompt '
                     'version beside it.'},
               {'q': 'How do you avoid overfitting your eval set?',
                'a': 'Tune on one slice, report on a held out slice, and refresh rows from production on a schedule '
                     'including the failures. I report a confidence interval so a two point gap over fifty rows '
                     'reads as noise. And every score carries a prompt version, because a score without one cannot '
                     'be reproduced.'},
               {'q': 'Why percentiles rather than an average?',
                'a': 'The average hides the tail, and the tail is what users experience and complain about. I set a '
                     'budget in p50, p95 and p99 from the interaction itself, break it across prefill, decode and '
                     'network, and measure end to end from the client, because the server number excludes the '
                     'network the user paid for.'},
               {'q': 'How do you handle rate limits and quotas?',
                'a': 'As design inputs. A bounded queue, jittered exponential backoff, a per request time budget, '
                     'and backpressure to my own callers so I do not accept work I cannot serve. Rate limits retry, '
                     'quota errors fail fast and page someone, and a token bucket stops one feature spending the '
                     'whole budget.'},
               {'q': 'What does streaming actually improve?',
                'a': 'Perceived latency, not total latency: time to first token drops to a fraction of the response '
                     'time. It also changes failure handling, because an error can arrive after the user has read '
                     'half an answer. I stream prose for humans, keep structured output on the complete path, and '
                     'track time to first token as its own metric.'},
               {'q': 'What is a cold start, and how do you hide it?',
                'a': 'The time to load weights and warm the kernels before the first request can be served. I keep a '
                     'minimum warm pool, send a warm up request after a deploy or a scale event, and tag slow first '
                     'calls so a cold start is not mistaken for a model problem. Raising the timeout just makes it a '
                     'slower cold start.'},
               {'q': 'What do you autoscale inference on?',
                'a': 'Queue depth or in flight requests per replica, not CPU, because a GPU waiting on memory shows '
                     'low CPU while latency climbs. Scale out before the queue grows, scale in slowly, keep a floor '
                     'of warm replicas so the first user is not cold, and shed load at the ceiling rather than '
                     'queueing forever.'},
               {'q': 'Why does a single model need a fallback?',
                'a': 'Because an outage, a quota or a deprecation notice is otherwise your outage. The fallback '
                     'satisfies the same schema behind the same interface, it is selected on timeout or rate limit, '
                     'the response records which model served it, and it runs the same eval set so it is a fallback '
                     'rather than a surprise.'},
               {'q': 'How do you A/B test a model change?',
                'a': 'Randomise by user, pick a product metric such as resolution rate, pre-register the sample size '
                     'and the decision rule, and run for a full weekly cycle. Latency and cost are guardrails. I log '
                     'the model version with every event, keep the old model behind a flag, and roll back on the '
                     'flag rather than on a deploy.'},
               {'q': 'What do you record per inference call?',
                'a': 'Model and version, prompt template and version, input and output tokens, time to first token '
                     'and total latency, cost, outcome, and a hash of the input rather than the input itself. Then '
                     'aggregate to volume, cost, latency percentiles, error class and quality signals such as schema '
                     'failures and escalations.'},
               {'q': 'What happens past the concurrency knee?',
                'a': 'Throughput falls while latency rises, because the server spends its time switching rather than '
                     'working. The fix is admission control: a bounded queue, a fast rejection when it is full, and '
                     'a timeout shorter than the caller patience. Shedding early keeps the in flight requests fast, '
                     'which is better than accepting work that will time out.'}],
 'practice': [{'task': 'Take three models, run them on 100 of your own requests, and produce the table that decides '
                       'between them.',
               'good': 'Requirements stated first, the same inputs for all three, accuracy, p95 and cost per '
                       'thousand in one table, and a decision with a revisit condition. A good answer also tests a '
                       'cascade.'},
              {'task': 'Cut p95 latency on an existing feature by half without changing the model.',
               'good': 'A breakdown by stage before and after, the changes named in the order they mattered, and the '
                       'new p50/p95 with cost. A good answer says what it tried that did not help.'},
              {'task': 'Quantise a self-hosted model and prove whether it held, per field.',
               'good': 'fp16 versus quantised numbers per field, the memory saved, and a decision rule (for example, '
                       'revert to 8-bit if the money field drops more than three points). A good answer states what '
                       'it would do differently for a different task.'}],
 'next': [('vLLM, serving and optimisation docs', 'https://docs.vllm.ai/'),
          ('GPTQ (Frantar et al., 2022)', 'https://arxiv.org/abs/2210.17323'),
          ('AWQ (Lin et al., 2023)', 'https://arxiv.org/abs/2306.00978'),
          ('Fast inference from transformers via speculative decoding', 'https://arxiv.org/abs/2211.17192')]}
