# -*- coding: utf-8 -*-
"""The 16 skills added after the first pass: LLM engineering, ML and deep
learning, and the Google Cloud services that sit under them. Short form here;
the full pages live in content/deep/."""
from base import s

# ---------------- LLM Engineering ----------------

s("prompt-engineering",
  "Instructions, context, few-shot examples, output schemas, temperature, reasoning steps, system prompts and prompt injection, and how to test a prompt instead of guessing.",
  "Almost every LLM feature that ships is a prompt plus a validation layer. The engineers who get good at it are the ones who measure.",
  [("Anthropic, prompt engineering overview", "https://docs.anthropic.com/en/docs/build-with-claude/prompt-engineering/overview"),
   ("OpenAI, prompt engineering guide", "https://platform.openai.com/docs/guides/prompt-engineering"),
   ("Google, prompting strategies", "https://ai.google.dev/gemini-api/docs/prompting-strategies")],
  "A prompt is an interface: an input contract, an output contract, and a failure mode you have to catch in code. Treating it as a conversation is why most prompts are rewritten every week.",
  "An extraction service that turns messy WhatsApp order messages into a validated JSON order, with a retry path and an eval set of fifty real messages.",
  "The failure is never 'the model is dumb'. It is a schema the model cannot satisfy, a document longer than the window, or an instruction the data can override.")

s("transformer-architecture",
  "The block, encoder and decoder stacks, residuals and layer norm, heads and width, depth, positional encoding, base versus chat models, and how the architecture sets latency and memory.",
  "Every model card and every serving bill is explained by this one diagram. Learn the block and the numbers stop being trivia.",
  [("The Illustrated Transformer", "https://jalammar.github.io/illustrated-transformer/"),
   ("Attention Is All You Need", "https://arxiv.org/abs/1706.03762")],
  "Attention made sequences parallel, and parallelism made scale possible. Depth buys reasoning, width buys capacity, and the KV cache is what you pay for both at serving time.",
  "A script that reads any Hugging Face model card and prints its serving budget: weights, KV cache per request, and the concurrency that fits one GPU.",
  "The failure is never the architecture. It is a context limit raised without counting the KV cache, a base model served in a chat product, or a head count that does not divide the width.")

s("transformers-and-attention-mechanism",
  "The block, encoder and decoder stacks, residuals and layer norm, heads and width, depth, positional encoding, base versus chat models, and how the architecture sets latency and memory.",
  "Every model card and every serving bill is explained by this one diagram. Learn the block and the numbers stop being trivia.",
  [("The Illustrated Transformer", "https://jalammar.github.io/illustrated-transformer/"),
   ("Attention Is All You Need", "https://arxiv.org/abs/1706.03762")],
  "Attention made sequences parallel, and parallelism made scale possible. Depth buys reasoning, width buys capacity, and the KV cache is what you pay for both at serving time.",
  "A script that reads any Hugging Face model card and prints its serving budget: weights, KV cache per request, and the concurrency that fits one GPU.",
  "The failure is never the architecture. It is a context limit raised without counting the KV cache, a base model served in a chat product, or a head count that does not divide the width.")

s("tokens-embeddings-and-context-windows",
  "Byte-pair tokenisation, token budgets and truncation, embedding vectors and cosine similarity, chunking, vector search and its recall, and managing a conversation inside the window.",
  "Every LLM bill, latency number and silent truncation is a token problem. Counting tokens is the cheapest engineering habit in this field.",
  [("OpenAI tokenizer guide", "https://platform.openai.com/docs/guides/text-generation"),
   ("Hugging Face tokenizers course", "https://huggingface.co/learn/nlp-course/chapter2/4")],
  "The model reads integers, not text, and the window is a hard budget. Retrieval beats stuffing, and chunking decides whether retrieval can work at all.",
  "A retrieval index over your own documents with a measured recall@5 and citations that point at a real section and page.",
  "The failures are quiet: a character count standing in for a token count, chunks cut mid-clause, an index built with one embedding model and queried with another.")

s("function-calling-and-structured-outputs",
  "Tool schemas and JSON Schema, the call-execute-return loop, argument validation, parallel calls, strict structured output, permissions and idempotency for write tools, streaming, and evaluating tool choice.",
  "Every agent is this loop with more tools. The engineering is in what the dispatcher refuses, not in what the prompt asks for.",
  [("OpenAI function calling", "https://platform.openai.com/docs/guides/function-calling"),
   ("Anthropic tool use", "https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview")],
  "The model proposes, code acts. Tool arguments are untrusted input, write tools need approval and idempotency, and the loop needs a step cap.",
  "An agent with three tools and a step budget: look up an order, read the policy, and issue a refund that cannot spend twice.",
  "The failures are argument injection, loops with no cap, vague descriptions that pick the wrong tool, and a retry that refunds twice.")

s("fine-tuning-lora-and-qlora",
  "When fine-tuning beats prompting, how LoRA adapters work, rank and alpha, target modules, QLoRA and 4-bit bases, dataset construction, hyperparameters, evaluation against a prompt baseline, and serving adapters.",
  "Fine-tuning is the last lever, not the first, and it changes behaviour rather than adding knowledge. The dataset and the eval set decide whether it worked.",
  [("LoRA paper", "https://arxiv.org/abs/2106.09685"),
   ("Hugging Face PEFT", "https://huggingface.co/docs/peft/index")],
  "A low-rank update to a few projections captures most of what full fine-tuning buys, and 4-bit bases make it fit on one GPU. Adapters are small enough to keep one per tenant.",
  "A LoRA adapter that beats your prompt baseline on a held-out set, with the dataset, the eval numbers and the refusal behaviour still intact.",
  "The failures are fine-tuning to add facts, template drift between training and serving, evaluating on the training data, and shipping without a baseline to compare against.")

s("multimodal-llms",
  "How images become tokens, resolution and cost per image, document reading versus OCR pipelines, schema-constrained extraction, grounding boxes, audio and transcription, and evaluating vision output per field.",
  "Half the evidence in an Indian support inbox is a photo. Multimodal models read it, and the engineering is in resolution, validation and the human path for the uncertain cases.",
  [("OpenAI vision guide", "https://platform.openai.com/docs/guides/vision"),
   ("Anthropic vision docs", "https://docs.anthropic.com/en/docs/build-with-claude/vision")],
  "An image is patches turned into tokens, so resolution is a cost decision. Models read text well and arithmetic badly, which decides what you let them decide.",
  "A damage-claim pipeline that reads a WhatsApp photo into a typed claim, auto-decides the clear cases and sends the rest to a human with the crop.",
  "The failures are full-resolution photos on every call, trusting a model-read total, assuming clean-scan OCR quality, and no human path for the confident wrong answer.")

s("model-selection-and-inference-optimization",
  "Choosing on your own eval set, the six selection axes, cost per thousand at a latency budget, cascades, batching and continuous batching, quantisation with a quality check, prefix and result caching, speculative decoding and distillation.",
  "Every rupee of an LLM bill and every 100ms of latency comes from a decision on this page, and both are decided by arithmetic on your own traffic.",
  [("vLLM docs", "https://docs.vllm.ai/"),
   ("AWQ paper", "https://arxiv.org/abs/2306.00978")],
  "Pick the cheapest model that clears your bar, then buy throughput with batching and caching. The tail is what users feel, so p95 is the number to hold.",
  "A table of three models on your own eval set with accuracy, p95 and cost per thousand, and a cascade that beats picking one.",
  "The failures are choosing on a leaderboard, optimising the average while the tail explodes, quantising without a per-field check, and a semantic cache answering somebody else question.")

s("supervised-and-unsupervised-learning",
  "Labelled versus unlabelled problems, the supervised workflow in order, metrics that match the decision, class imbalance, overfitting and cross-validation, k-means and DBSCAN, PCA as a diagnostic, and clustering embeddings for discovery.",
  "Most shipped ML is supervised, most of the work is the dataset and the baseline, and most unsupervised work is discovery that needs a human to confirm it.",
  [("scikit-learn supervised guide", "https://scikit-learn.org/stable/supervised_learning.html"),
   ("Rules of Machine Learning", "https://developers.google.com/machine-learning/guides/rules-of-ml")],
  "Split before anything, baseline before the model, errors before the score. A 0.99 model usually means leakage, not skill.",
  "A churn model with a defined label, a time split, a baseline, a threshold chosen from costs, and a reason beside every row.",
  "The failures are accuracy on imbalanced data, leaking the future, treating clusters as findings, and choosing k by inertia.")

s("regression-classification-and-clustering",
  "Linear and logistic regression with interpretable coefficients, ridge and lasso, gradient boosting on tabular data, categorical encoding without leakage, MAE versus RMSE, probability calibration, and segmenting a real table.",
  "The hands-on toolkit for tabular data, where the failures are leaks, the wrong metric and uncalibrated probabilities rather than the algorithm.",
  [("scikit-learn linear models", "https://scikit-learn.org/stable/modules/linear_model.html"),
   ("scikit-learn calibration", "https://scikit-learn.org/stable/modules/calibration.html")],
  "Choose the metric from the cost of errors, calibrate before you threshold, and encode categoricals inside the fold. AUC does not notice a wrong probability.",
  "A churn probability calibrated so a 0.31 threshold means a 31 percent chance, with the threshold chosen from campaign capacity.",
  "The failures are reading coefficients as causes, target encoding before the split, optimising RMSE when the business needs MAE, and reporting AUC when the decision needs a probability.")

s("neural-networks-and-backpropagation",
  "A layer as matrix multiplication, activations and why non-linearity matters, loss functions, the backward pass and the chain rule, optimisers and learning rate, initialisation, vanishing gradients, batch size, and diagnosing a network that will not train.",
  "Backprop is the chain rule applied backwards, and every framework is a wrapper around it. Learn it once and the debugging becomes systematic.",
  [("PyTorch autograd", "https://pytorch.org/docs/stable/notes/autograd.html"),
   ("CS231n backprop notes", "https://cs231n.github.io/optimization-2/")],
  "Gradients accumulate, softmax belongs inside the loss, and a network that cannot overfit ten examples has a pipeline bug rather than an architecture problem.",
  "A two-layer network written in numpy with a hand-derived backward pass, gradient-checked against autograd.",
  "The failures are forgetting zero_grad, softmax before cross-entropy, judging by training loss, and tuning architecture before checking the data pipeline.")

s("pytorch",
  "Tensors and their shape, dtype and device, autograd and the graph, nn.Module and state_dict, Dataset and DataLoader, the training loop, eval() and no_grad, checkpointing, transfer learning, and profiling a step.",
  "PyTorch is where the model stops being a diagram. Every production training run is a loop someone wrote, and the twenty lines of that loop decide whether the run is reproducible, resumable and fast.",
  [("PyTorch, Learn the Basics", "https://pytorch.org/tutorials/beginner/basics/intro.html"),
   ("PyTorch, autograd mechanics", "https://pytorch.org/docs/stable/notes/autograd.html"),
   ("PyTorch, performance tuning guide", "https://pytorch.org/tutorials/recipes/recipes/tuning_guide.html")],
  "Tensors track their own gradients and you write the loop yourself, so every step is inspectable. The framework is small; the discipline of the loop, the checkpoint and the inference mode is the skill.",
  "A training harness with validation, best-checkpoint saving, early stopping and resume, plus a fine-tune of a pretrained backbone that has to beat a frozen baseline in measured numbers.",
  "The failures are inference without eval() and no_grad, saving the whole model instead of the state_dict, keeping loss tensors that hold the graph, and tuning the model while the dataloader is the bottleneck.")

s("agent-frameworks",
  "The agent loop, tool schemas, state and memory, graphs versus free-running loops, checkpoints and idempotency, approval gates, budgets and timeouts, and tracing and evals.",
  "An agent is a loop around a model that can call your functions. The framework decides where the loop can be paused, what survives a crash, and what you can see when it goes wrong.",
  [("Anthropic, building effective agents", "https://www.anthropic.com/engineering/building-effective-agents"),
   ("LangGraph, persistence", "https://langchain-ai.github.io/langgraph/concepts/persistence/"),
   ("OpenAI, function calling", "https://platform.openai.com/docs/guides/function-calling")],
  "Most shipped agents are one model, four to eight tools and a state machine. Structure beats prompting once a process has steps that must not be skipped, money that needs a human, or a run that must survive a deploy.",
  "A support agent with four tools, a step budget, an approval gate on the money tool, a trace per run, and a resume after a kill, plus fifty eval cases built from its own failures.",
  "The failures are a loop with no step or cost ceiling, side effects that are not idempotent, tool output treated as instructions, and multi-agent designs where one agent with tools would have been enough.")

s("vertex-ai",
  "Projects, regions and the four objects, service accounts and IAM, Model Garden and Gemini on Vertex, custom training jobs, endpoints with autoscaling and traffic splits, batch prediction, pipelines with lineage, evaluation gates, monitoring, quotas and cost.",
  "Vertex AI is Google Cloud's managed layer for the model lifecycle. The platform is four objects and a region; the bill is decided by minimum replicas, batch versus online, and whether anyone set a maximum.",
  [("Vertex AI documentation", "https://cloud.google.com/vertex-ai/docs"),
   ("Vertex AI Pipelines", "https://cloud.google.com/vertex-ai/docs/pipelines/introduction"),
   ("Vertex AI quotas and limits", "https://cloud.google.com/vertex-ai/docs/quotas")],
  "A managed platform trades a pager for a bill and a set of quotas. Most surprises on it are not the model: they are an endpoint kept warm for batch work, a missing maximum replica count, or a deploy with no evaluation gate.",
  "A model deployed as a canary with a one-command rollback, a batch scoring job compared against an online loop in wall clock and cost, and a weekly pipeline whose evaluation gate is proven to fail on a worse model.",
  "The failures are looping over an online endpoint for bulk scoring, hardcoded project and region with a key file in the repo, an endpoint with no minimum or no maximum replicas, and promoting a model because the training job succeeded.")

s("cloud-run",
  "Containers, ports and URLs, concurrency, cold starts and minimum instances, immutable revisions and traffic splits, authentication between services, jobs versus requests, the platform's hard limits, secrets and the bill.",
  "Cloud Run turns a container into a URL that scales to zero and bills per request. Concurrency and minimum instances decide almost everything about latency and cost, and both are wrong by default for most services.",
  [("Cloud Run documentation", "https://cloud.google.com/run/docs"),
   ("Cloud Run, about concurrency", "https://cloud.google.com/run/docs/about-concurrency"),
   ("Cloud Run jobs", "https://cloud.google.com/run/docs/create-jobs")],
  "Scale to zero is a cost feature, not a performance feature. The moment latency matters more than the bill, you buy a warm floor, and the moment the work has no waiting user, it belongs in a job rather than a request.",
  "A canary deploy with a timed rollback, a concurrency measurement for a CPU-bound and an I/O-bound handler, and a long script moved into a Cloud Run job with retries and a schedule.",
  "The failures are leaving concurrency at 80 for a CPU-heavy service, putting secrets in environment variables, making an internal service public, and running a long job inside an HTTP request.")

s("bigquery",
  "Columnar storage and bytes billed, partitioning and clustering, dry runs and maximum bytes billed, batch versus streaming loads, nested and repeated data, slots and editions, scheduled queries, materialised views and incremental tables, and cost control.",
  "BigQuery charges for the bytes a query reads, so the schema and the query are the engineering. Partitioning, clustering and the columns you select decide whether a dashboard costs rupees or lakhs.",
  [("BigQuery documentation", "https://cloud.google.com/bigquery/docs"),
   ("Partitioned tables", "https://cloud.google.com/bigquery/docs/partitioned-tables"),
   ("Cost best practices", "https://cloud.google.com/bigquery/docs/best-practices-costs")],
  "Every query is a file scan with a price. Partitioning and clustering choose which files it opens, SELECT * chooses how many columns it pays for, and a maximum bytes billed turns the next mistake into an error instead of an invoice.",
  "A dashboard query cut from 4.1 TB to 92 GB with the dry runs to prove it, a daily load that survives being run twice with a dedupe key and a MERGE, and a nightly full rebuild converted into an incremental aggregate with a lookback window.",
  "The failures are querying a partitioned table without a partition filter, streaming rows that should have been one load job, a SELECT * inside a view everyone uses, and joining two huge tables on keys that are not clustered.")
