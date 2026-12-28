# One video per concept, chosen for views *and* for whether it teaches.
# Every entry was checked on YouTube search: id, channel, runtime and view count
# are as shown there. Prefer a video that walks the concept in order over a
# shorter one with more views, and never the first search result by default.
VIDEOS = {
    "javascript": {
        "Values, types and variables": {
            "id": "nbX0MIV7-Ek", "title": "JavaScript VARIABLES are easy!",
            "channel": "Bro Code", "length": "12:49", "views": "272K",
            "why": "Most-watched walkthrough that actually types every type into a console, so you see 0.1 + 0.2 and typeof null instead of being told about them.",
        },
        "Functions, scope and closures": {
            "id": "3a0I8ICR1Vg", "title": "Learn Closures In 7 Minutes",
            "channel": "Web Dev Simplified", "length": "6:56", "views": "372K",
            "why": "Seven minutes, three closures built live, and it ends on the private-counter pattern you will actually write. The 4-minute alternatives skip why the variable survives.",
        },
        "Objects, arrays and the methods that matter": {
            "id": "PojpwEbOQJg", "title": "How to use map() filter() reduce()",
            "channel": "Coding2GO", "length": "11:47", "views": "76K",
            "why": "Covers all three on the same array so you see the difference in shape, which is the part people get wrong. Higher-viewed videos here cover only map.",
        },
        "The event loop": {
            "id": "8aGhZQkoFbQ", "title": "What the heck is the event loop anyway?",
            "channel": "JSConf / Philip Roberts", "length": "26:53", "views": "3.8M",
            "why": "The talk that taught the industry. He draws the call stack, the queue and the browser's Web APIs on stage, so the ordering finally makes sense. Still the most-watched explanation by millions.",
        },
        "Promises and async/await": {
            "id": "PoRJizFvM7s", "title": "Async JS Crash Course - Callbacks, Promises, Async Await",
            "channel": "Traversy Media", "length": "24:31", "views": "1.5M",
            "why": "Builds the three in the order this page does, converting the same fetch from callbacks to async/await, so you feel what each step fixed.",
        },
        "The DOM and events": {
            "id": "y17RuWkWdn8", "title": "Learn DOM Manipulation In 18 Minutes",
            "channel": "Web Dev Simplified", "length": "18:37", "views": "1.2M",
            "why": "Selecting, creating and removing nodes plus event listeners, all in the browser, at the pace of someone writing real code.",
        },
        "this, and why it bites": {
            "id": "gvicrj31JOM", "title": "JavaScript this Keyword",
            "channel": "Programming with Mosh", "length": "8:21", "views": "512K",
            "why": "Goes through all four binding rules with runnable snippets and shows the lost-this bug in a callback, which is where it actually bites.",
        },
        "Modules and the browser's storage": {
            "id": "s9kNndJLOjg", "title": "JavaScript Modules with Import/Export Syntax (ES6)",
            "channel": "dcode", "length": "12:38", "views": "133K",
            "why": "Named and default exports, the type=module requirement, and what breaks when you forget it, demonstrated rather than listed.",
        },
    },
    "kafka": {
        "Topics and partitions": {
            "id": "_q1IjK5jjyU", "title": "Kafka Topics, Partitions and Offsets Explained",
            "channel": "Stephane Maarek", "length": "7:03", "views": "180K",
            "why": "The clearest seven minutes on the three words everyone mixes up, with the offset drawn on the log rather than described.",
        },
        "Keys decide the partition": {
            "id": "y9BStKvVzSs", "title": "Apache Kafka 101: Partitioning",
            "channel": "Confluent", "length": "4:23", "views": "181K",
            "why": "From the company that wrote Kafka: how a key maps to a partition and why that is what gives you ordering per order id.",
        },
        "Consumer groups and offsets": {
            "id": "lAdG16KaHLs", "title": "Kafka Consumer and Consumer Groups Explained",
            "channel": "Stephane Maarek", "length": "4:57", "views": "137K",
            "why": "Shows the group coordinator handing partitions to members and the committed offset moving, which is the whole model in five minutes.",
        },
        "Retention, not deletion": {
            "id": "VAkhYxu1qII", "title": "Apache Kafka Topic Compaction",
            "channel": "Confluent", "length": "10:56", "views": "20K",
            "why": "Retention and compaction side by side with the tombstones drawn. Low views, but it is the vendor's own engineer and nothing better exists on the topic.",
        },
        "Delivery guarantees": {
            "id": "iRhDCIzhm4A", "title": "How Kafka Actually Achieves Exactly-Once Semantics",
            "channel": "Arpit Bhayani", "length": "18:00", "views": "73K",
            "why": "Explains what exactly-once really costs (idempotent producer, transactions, read-committed) instead of promising magic. The interview answer comes from here.",
        },
        "Replication and the ISR": {
            "id": "sX28i9WMhhM", "title": "Replication in Apache Kafka Explained",
            "channel": "Confluent", "length": "15:22", "views": "3.4K",
            "why": "The only careful explanation of leader, followers and the in-sync replica set that decides whether a write survives a broker dying. Few views, correct content.",
        },
        "Consumer lag is the metric": {
            "id": "-Dwb6RhNDNU", "title": "Apache Kafka Consumer Lag Analysis in-depth",
            "channel": "Knowledge Amplifier", "length": "14:57", "views": "15K",
            "why": "Lag as log-end offset minus committed offset, then what makes it grow: a slow consumer, a hot partition, a rebalance. This is the alert you will be paged for.",
        },
    },
    "system-design": {
        "Back-of-envelope numbers first": {
            "id": "UC5xf8FbdJc", "title": "Back-Of-The-Envelope Estimation / Capacity Planning",
            "channel": "ByteByteGo", "length": "8:32", "views": "139K",
            "why": "Does the arithmetic on screen: QPS, storage, bandwidth, and the numbers worth memorising. This is the first five minutes of every design interview.",
        },
        "Caching, and its only real problem": {
            "id": "1NngTUYPdpI", "title": "Caching in System Design Interviews",
            "channel": "Hello Interview (Meta staff engineer)", "length": "30:14", "views": "299K",
            "why": "Long, and worth it: cache-aside versus write-through, what to key on, and invalidation shown as the hard part rather than an afterthought.",
        },
        "Load balancing and stateless services": {
            "id": "LQuuoHTyYz8", "title": "What is a LOAD BALANCER really about?",
            "channel": "ByteByteGo", "length": "6:45", "views": "106K",
            "why": "L4 versus L7, health checks and why a stateless service is what makes any of it work, in under seven minutes.",
        },
        "Databases: index, replicate, then shard": {
            "id": "L521gizea4s", "title": "Sharding in System Design Interviews",
            "channel": "Hello Interview (Meta staff engineer)", "length": "30:34", "views": "220K",
            "why": "The order matters and he keeps it: index first, then read replicas, then shard by a key, with the resharding pain spelled out.",
        },
        "Queues and asynchronous work": {
            "id": "1ISRd0bS714", "title": "Message Queues in System Design Interviews",
            "channel": "Hello Interview (Meta staff engineer)", "length": "26:46", "views": "300K",
            "why": "When a queue helps, when it just moves the problem, and what delivery semantics you must pick. Matches the section it sits under.",
        },
        "Consistency, availability and the CAP conversation": {
            "id": "VdrEq0cODu4", "title": "CAP Theorem in System Design Interviews",
            "channel": "Hello Interview (Meta staff engineer)", "length": "13:56", "views": "282K",
            "why": "Treats CAP as a decision under partition, with real systems placed on it, instead of the triangle diagram everyone memorises and misuses.",
        },
        "Failure is the design": {
            "id": "rvKKj7JU92g", "title": "Circuit Breaker Pattern Explained: Timeouts, Retries and Fallbacks",
            "channel": "System Design Lab", "length": "36:21", "views": "25K",
            "why": "Timeouts, retries with jitter, then the breaker, in the order they fail. Long, but it is the only one that shows the cascade rather than the pattern alone.",
        },
        "Observability as part of the design": {
            "id": "umm-MyCl3Q4", "title": "Observability Crash Course: Logs, Metrics, Traces",
            "channel": "System Design Lab", "length": "35:50", "views": "29K",
            "why": "The three signals and what each one answers, which is exactly the distinction an interview answer needs and most videos blur.",
        },
    },
}

VIDEOS["prompt-engineering"] = {'A prompt is a specification with five parts': {'id': '_ZvnD73m40o', 'title': 'Prompt Engineering Tutorial - Master ChatGPT and LLM Responses', 'channel': 'freeCodeCamp.org', 'length': '41:36', 'views': '2.6M', 'why': 'The most-watched real course on this subject, and it works through instructions, context and output format in order rather than listing tricks. The first fifteen minutes are the five-part specification, shown rather than described.'}, 'Tokens, and what the context window really limits': {'id': '-QVoIxEpFkM', 'title': 'What is a Context Window? Unlocking LLM Secrets', 'channel': 'IBM Technology', 'length': '11:31', 'views': '184.7K', 'why': 'The clearest explanation of the window as a budget rather than a number, from the team that runs models in production. It shows what falls off the end and why the answer stays confident while it does.'}, 'Few-shot examples beat adjectives': {'id': 'ojtbHUqw1LA', 'title': 'Few-Shot Prompting Explained', 'channel': 'Elvis Saravia', 'length': '10:44', 'views': '62.7K', 'why': 'Saravia maintains the Prompt Engineering Guide that most of this field cites, and he builds the examples live: zero-shot versus few-shot on the same task, then why the order and the labels matter.'}, 'Force a shape, then validate it': {'id': 'yj-wSRJwrrc', 'title': 'Pydantic is all you need', 'channel': 'AI Engineer', 'length': '17:55', 'views': '226.7K', 'why': 'The talk that made schema-first extraction standard: validate model output against a typed schema, retry on failure, and keep the parse out of your business logic.'}, 'Temperature is a knob for variety, not quality': {'id': 'jnikMver_CE', 'title': 'What is Temperature in LLM', 'channel': 'Under The Hood', 'length': '9:46', 'views': '20K', 'why': "Shows the softmax and the sampling loop rather than saying 'lower means more focused', then demonstrates the same prompt at 0 and 1 so you see the difference instead of trusting it."}, 'Reasoning steps: when to ask for them': {'id': 'AFE6x81AP4k', 'title': 'Chain-of-thought prompting - Explained!', 'channel': 'CodeEmporium', 'length': '8:34', 'views': '27.1K', 'why': 'Covers the original chain-of-thought result with the arithmetic example that motivated it, and is honest about when it hurts: simple tasks where the extra steps invite invented reasoning.'}, 'System prompt, user prompt, and the instruction hierarchy': {'id': 'jrHRe9lSqqA', 'title': 'What Is a Prompt Injection Attack?', 'channel': 'IBM Technology', 'length': '10:57', 'views': '316.8K', 'why': 'The most-watched explanation of why the hierarchy exists: developer instructions, user request and outside data all arrive as one stream of tokens, and what an attacker can do with that.'}, 'You cannot improve a prompt without a test set': {'id': '3rlYBCDK0K4', 'title': 'AI Eval Concepts Explained in 15 Minutes', 'channel': 'Hamel Husain', 'length': '14:24', 'views': '67.5K', 'why': 'Husain has run evals at scale and explains why a pass rate over a labelled set beats any opinion about a prompt, including how to build the set without a data team.'}}

VIDEOS["transformer-architecture"] = {'One block, two halves': {'id': 'Pj70LdIwEpo', 'title': 'Transformers explained in 12 minutes', 'channel': 'Kind of Burgundy', 'length': '12:06', 'views': '1.3M', 'why': 'The most-watched overview that actually walks the block: tokens in, attention, feed-forward, stacked, logits out. Watch this before the 3Blue1Brown attention video, which goes deeper into one half.'}, 'Encoder, decoder, and the three families': {'id': 'GDN649X_acE', 'title': 'Encoder-Only Transformers (like BERT) for RAG, Clearly Explained', 'channel': 'StatQuest with Josh Starmer', 'length': '18:52', 'views': '134.8K', 'why': 'StatQuest draws the encoder stack piece by piece and says plainly what it is good for, which is the half of the family question most videos skip.'}, 'Residuals and layer norm: why 80 layers train at all': {'id': '6jucq_mdhdE', 'title': 'How Residual Connections in Transformers Stabilize Training', 'channel': 'Learn With Jay', 'length': '11:06', 'views': '9.9K', 'why': 'Few videos treat residuals as the reason depth works rather than a detail; this one shows the gradient path and what happens without it. Small channel, correct explanation.'}, 'Heads and width': {'id': '42L1q1Z4Ojc', 'title': 'Multi-Head Attention Explained Visually', 'channel': 'Visual AI', 'length': '10:44', 'views': '42.6K', 'why': 'Draws the split of the width across heads and shows why twelve heads of sixty-four is not twelve times the work, which is the part people get wrong.'}, 'Depth, width, and what the parameter count means': {'id': 'xyKEQjUzfAk', 'title': 'Cheap mini runs a 70B LLM', 'channel': 'Alex Ziskind', 'length': '11:22', 'views': '660.9K', 'why': 'Turns parameter count into memory and speed with real hardware: what 70B costs in RAM, why quantisation changes the answer, and what actually runs on a small machine.'}, 'How the model knows the order of words': {'id': 'o29P0Kpobz0', 'title': 'Rotary Positional Embeddings: Combining Absolute and Relative', 'channel': 'Efficient NLP', 'length': '11:17', 'views': '91.1K', 'why': 'Explains RoPE from the problem it solves, with the rotation maths shown rather than asserted, and covers why context extension needs retraining.'}, 'Base models and chat models are the same architecture': {'id': 'k2oGY54IN58', 'title': 'Post-Training Techniques: How LLMs Learn to Follow Instructions', 'channel': 'Stanford Online', 'length': '1:34', 'views': '37.7K', 'why': 'Short and from the people who teach it: what happens after pretraining that turns a text continuer into an assistant. One minute, no filler.'}, 'Where the architecture shows up in latency and cost': {'id': 'o0gkdZBtwEg', 'title': 'How KV Cache Speeds Up LLMs', 'channel': 'IBM Technology', 'length': '11:15', 'views': '286.9K', 'why': 'The clearest treatment of the KV cache as a memory cost rather than a trick, including why it grows with context and concurrency.'}}

VIDEOS["tokens-embeddings-and-context-windows"] = {'Tokenisation: text becomes integers': {'id': 'hL4ZnAWSyuU', 'title': 'LLM Tokenizers Explained: BPE Encoding, WordPiece', 'channel': 'DataMListic', 'length': '5:14', 'views': '77.2K', 'why': 'Five minutes that show BPE merging on real text instead of describing it, then compare the tokenizer families you will actually meet. Faster to the point than the two-hour alternatives.'}, 'Why the same sentence costs more in Hindi or Hinglish': {'id': 'fCz0ajSMMNs', 'title': 'The Tokenizer Tax: Why Hindi Is Expensive for AI', 'channel': 'ML Explained', 'length': '7:00', 'views': '2.8K', 'why': 'Almost nobody covers this, and it is the single most useful token fact for an Indian product. Small channel, correct explanation, real token counts side by side.'}, 'The budget: what a prompt is made of': {'id': 'DNuYa0ODQy4', 'title': 'How LLMs Actually Work - Tokens, Context Windows & Next-Word Prediction', 'channel': 'Engineering Animated', 'length': '9:52', 'views': '65.3K', 'why': 'Animated and precise about the window as a fixed budget, with what happens when you cross it. Good first watch before you start measuring your own prompts.'}, 'Truncation that does not lie': {'id': 'BwXremQ-i6I', 'title': 'Context Engineering for AI Agents: 4 Failure Modes', 'channel': 'IBM Technology', 'length': '10:21', 'views': '407.5K', 'why': 'Names the four ways a context goes wrong, including the silent ones, from a team that runs agents in production. The failure vocabulary here is what you will use in reviews.'}, 'Embeddings: meaning as a vector': {'id': 'my5wFNQpFO0', 'title': 'Machine Learning Crash Course: Embeddings', 'channel': 'Google for Developers', 'length': '2:37', 'views': '90.6K', 'why': 'Two and a half minutes, from the people who build the models, that gets from words to vectors to similarity without hand-waving. Short enough to rewatch before an interview.'}, 'Chunking decides retrieval quality': {'id': 'pIGRwMjhMaQ', 'title': 'Chunking Strategies in RAG: Optimising Data for Advanced RAG', 'channel': 'Mervin Praison', 'length': '14:02', 'views': '161.9K', 'why': 'The most-watched practical walkthrough: fixed size, recursive, semantic and structure-aware chunking, with the retrieval results for each rather than an opinion.'}, 'Vector search: exact, approximate, and what recall costs': {'id': '9NvO-VdjY80', 'title': 'Exact vs Approximate (HNSW) Nearest Neighbors', 'channel': 'Redis', 'length': '6:10', 'views': '7.7K', 'why': 'Shows the tradeoff on a real index: exact scan versus HNSW, with the recall difference visible. Short, and it answers the question interviewers ask about ANN.'}, 'Managing the window: retrieve, summarise, pin': {'id': 'bK1clrG-boc', 'title': 'AI Agent Memory: 7 Types Explained in 12 Minutes', 'channel': 'Jam With AI', 'length': '12:06', 'views': '41.2K', 'why': 'Breaks memory into the categories you actually implement: working context, summary, long-term store, retrieval. Useful vocabulary for designing a conversation that stays under budget.'}}

VIDEOS["function-calling-and-structured-outputs"] = {'A tool is a schema, not a function': {'id': 'aqdWSYWC_LI', 'title': 'OpenAI Function Calling - Full Beginner Tutorial', 'channel': 'Dave Ebbelaar', 'length': '28:24', 'views': '118.2K', 'why': 'The most-watched tutorial that shows the schema as the thing you actually write, then builds the call and the response by hand so you see the JSON the model produces.'}, 'The loop: call, execute, return, continue': {'id': 'o7BBNtnv1Pg', 'title': 'The Complete Guide to AI Agent Architecture: Loops', 'channel': 'Aishwarya Srinivasan', 'length': '12:46', 'views': '54.5K', 'why': 'Explains the agent loop as a loop rather than a feature: model, tool, result, back to the model, with the stopping condition treated as part of the design.'}, 'Validate arguments like any other untrusted input': {'id': 'lRArylZCeOs', 'title': 'Pydantic Crash Course: Data Validation in Python', 'channel': 'CampusX', 'length': '1:25:31', 'views': '282.5K', 'why': 'The validation layer this page keeps referring to. Long, but the first half hour covers typed models, constraints and error objects, which is exactly what a tool dispatcher needs.'}, 'Parallel calls, partial failure, and order': {'id': 's0S38lz6O7M', 'title': 'How AI Agents Use Tools: Function Calling & MCP', 'channel': 'Stanford Online', 'length': '1:19:16', 'views': '76.6K', 'why': 'A lecture rather than a tutorial, and the only one here that treats multiple tool calls and their results as a coordination problem. Watch the function-calling section.'}, 'Structured output: force the shape': {'id': '3Z03fwH1I7s', 'title': 'OpenAI Responses API: Structured Outputs with Pydantic', 'channel': 'Leon van Zyl', 'length': '4:50', 'views': '4.7K', 'why': 'Four minutes showing a pydantic model compiled to a schema and used as the response format, with the failure path when the model refuses. Small channel, correct mechanics.'}, 'Tools have side effects, so they need permissions': {'id': 'Kx3Lm2hR2JY', 'title': 'MCP Security Explained: 5 Attacks Every AI Developer Should Know', 'channel': 'Code With Aarohi', 'length': '18:15', 'views': '4.8K', 'why': 'Concrete attacks on tool-using agents, with the mitigation for each. The clearest treatment of why tool permissions are not a prompt problem.'}, 'Idempotency: the model will retry': {'id': 'm6DtqSb1BDM', 'title': 'Build a robust Payments service using Idempotency', 'channel': 'Arpit Bhayani', 'length': '16:36', 'views': '93.9K', 'why': "Idempotency explained through a payment service, which is where it matters and where your agent's refund tool lives. The most-watched serious treatment of the topic."}, 'Evaluating tool choice, not just answers': {'id': '_Er8Hao_gmQ', 'title': 'AI Evals Explained | How to evaluate AI Agents?', 'channel': 'Aishwarya Srinivasan', 'length': '23:08', 'views': '84.6K', 'why': 'Separates task success from trajectory quality, which is the distinction you need to score tool choice and argument accuracy rather than just whether the final answer looked right.'}}

VIDEOS["fine-tuning-lora-and-qlora"] = {'Decide that fine-tuning is the right tool': {'id': 'HxwD5mWEMLg', 'title': 'Fine-Tuning: LoRA, QLoRA, Full FT - When to Use Which', 'channel': 'Projets IA', 'length': '16:31', 'views': '13.2K', 'why': 'The comparison most videos skip: what each method costs, what it changes, and the situations where prompting or retrieval is the right answer instead.'}, 'How LoRA works: a small update, not a new model': {'id': 't1caDsMzWBk', 'title': 'LoRA & QLoRA Fine-tuning Explained In-Depth', 'channel': 'Mark Hennings', 'length': '14:39', 'views': '243.5K', 'why': 'The most-watched explanation that shows the two matrices and why a low-rank update is enough, with the arithmetic on screen rather than asserted.'}, 'Rank, alpha and which modules to target': {'id': 'PXWYUTMt-AU', 'title': 'LoRA: Low-Rank Adaptation of Large Language Models', 'channel': 'Umar Jamil', 'length': '26:55', 'views': '64.4K', 'why': "Walks the paper and then the code, including where the adapter is injected and what rank and alpha do to the update's scale. The one to watch before choosing hyperparameters."}, 'QLoRA: 4-bit base, 16-bit adapters': {'id': '6l8GZDPbFn8', 'title': 'QLoRA paper explained (Efficient Finetuning of Quantized LLMs)', 'channel': 'AI Bites', 'length': '11:44', 'views': '28.8K', 'why': 'Explains NormalFloat4 and the dequantise-then-compute trick, which is what makes a 7B model trainable on one 24GB card. Short, and faithful to the paper.'}, 'The dataset is the product': {'id': '4JofSJIrjwU', 'title': 'How to Fine-Tune any AI Model Locally (FULL Tutorial)', 'channel': 'Tech With Tim', 'length': '41:06', 'views': '418.8K', 'why': 'A full run on a laptop-scale setup, including building the dataset file and the template. The most-watched practical walkthrough, and it shows the boring parts that decide the result.'}, 'Hyperparameters that actually move the result': {'id': 'eC6Hd1hFvos', 'title': 'Fine-tuning Large Language Models (LLMs) with Examples', 'channel': 'Shaw Talebi', 'length': '28:18', 'views': '587.5K', 'why': 'Goes through learning rate, epochs and evaluation splits with a real training run, and is honest that most other knobs matter far less than those three.'}, 'Evaluate against the prompt, not against loss': {'id': 'Wx1oiBCmxjY', 'title': 'LLM Fine-Tuning Explained: The Complete Guide', 'channel': 'Aishwarya Srinivasan', 'length': '10:26', 'views': '83.7K', 'why': 'Covers overfitting, catastrophic forgetting and how to compare a fine-tune against a baseline, which is the part that decides whether the adapter ships.'}, 'Serving: merge, or hot-swap adapters': {'id': 'ZalNVkpZoUw', 'title': 'Serve Multiple LoRA Adapters on a Single GPU', 'channel': 'Trelis Research', 'length': '57:02', 'views': '3.2K', 'why': 'The only practical walkthrough of multi-LoRA serving found: one base, several adapters, routed per request. Long, but it is the deployment pattern this page describes.'}}

VIDEOS["multimodal-llms"] = {'How an image becomes tokens': {'id': 'Hnsrm1ezI3g', 'title': 'Vision Transformers - Explained!', 'channel': 'CodeEmporium', 'length': '22:21', 'views': '26K', 'why': 'Walks a ViT end to end: patches, embeddings, the transformer stack, and the classification head. The clearest explanation of why an image is treated as a sequence.'}, 'Resolution is a decision, not a default': {'id': 'MYZlBQ_ZwRc', 'title': 'Vision Transformers: How Patch Embedding Works', 'channel': 'Prabigya Acharya', 'length': '11:06', 'views': '141', 'why': 'A tiny channel, and the only one found that shows the patch grid and what happens to detail as patch size and image size change, which is the cost decision this section is about.'}, 'Reading documents: model versus OCR pipeline': {'id': 'MRQ7JeJymHU', 'title': 'LightOnOCR vs the Best Free OCR Models', 'channel': 'Evolution with AI', 'length': '4:46', 'views': '1.6K', 'why': 'A direct comparison of OCR engines on the same pages, which is the baseline you need before deciding a vision model is enough for your documents.'}, 'Ask for a schema, not a paragraph': {'id': '-IxuY2JBztg', 'title': 'Structured Outputs Explained Simply', 'channel': 'Coding with Neeraj', 'length': '4:24', 'views': '1.6K', 'why': 'Four minutes on schema-constrained output versus asking politely for JSON, with the failure each mode produces. Applies to images exactly as it does to text.'}, 'Numbers read from images are a guess': {'id': '381iQFTNJJc', 'title': 'Master Invoice Extraction: Docling vs Multimodal', 'channel': 'JUST CODE IT', 'length': '16:01', 'views': '6.1K', 'why': 'Invoice extraction shown two ways, including where the numbers come out wrong and what the pipeline has to check. The practical case for never trusting a model-read total.'}, 'Grounding: where in the image, not just what': {'id': 'o1t8s5innZ8', 'title': 'Object Detection Part 8: Grounding DINO, Open-Set Detection', 'channel': 'DataMListic', 'length': '4:57', 'views': '13.4K', 'why': 'Shows open-vocabulary detection returning boxes for a text prompt, which is what grounding means in practice and how those boxes are produced.'}, 'Audio: transcribe first, or send it native': {'id': 'uFOkMme19Zs', 'title': "OpenAI's Whisper Model Explained", 'channel': "What's AI", 'length': '5:25', 'views': '39K', 'why': 'Explains Whisper as an encoder-decoder trained on weak supervision, and why a dedicated speech model beats a general multimodal model for transcription on both cost and accuracy.'}, 'Evaluate with humans in the loop, per field': {'id': 'C4gG-HRmmeM', 'title': 'How To Evaluate Computer Vision Models and Data', 'channel': 'Nicolai Nielsen', 'length': '24:24', 'views': '13K', 'why': 'Goes past a single accuracy number into per-class error analysis and data problems, which is how you find that severity is your weak field while the product name is fine.'}}
