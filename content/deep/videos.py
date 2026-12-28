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
        "The controller and KRaft": {
            "id": "6YL0L4lb9iM", "title": "The Apache Kafka® Control Plane – ZooKeeper vs. KRaft",
            "channel": "Confluent, an IBM Company", "length": "12:02", "views": "36K",
            "why": "Draws the control plane rather than describing it: what ZooKeeper used to hold, what the KRaft quorum holds instead, and why dropping a second system changed operations more than it changed the log.",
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

VIDEOS["model-selection-and-inference-optimization"] = {'Choose on your own eval set, not a leaderboard': {'id': 'RG5A-W3eMHI', 'title': 'Selecting the Right LLM for Your AI App: Running Evaluations', 'channel': 'CampusX', 'length': '1:56:53', 'views': '35.1K', 'why': 'A full session on running candidates against your own cases rather than a leaderboard, including how to build the case file. Long, but the first half hour is the method.'}, 'The six axes, decided before you look at models': {'id': 'OSj_MFVhP8c', 'title': 'LLM Benchmarks Explained | Top Open-Source LLMs', 'channel': 'Tech With Mala', 'length': '8:13', 'views': '149', 'why': 'A small channel, and the clearest short explanation of what public benchmarks measure and what they leave out, which is why the axes have to come before the shortlist.'}, 'Cost per thousand, at the latency you promised': {'id': 'vM3kzJIPvvw', 'title': 'How LLM Serving Works: An Introduction to vLLM and Inference', 'channel': 'Vizuara', 'length': '1:48:57', 'views': '1.7M', 'why': 'The most-watched serious treatment of serving: what throughput, latency and cost per token actually mean, and why they move against each other.'}, 'Cascades: small first, escalate the hard ones': {'id': 'Qhzr-fqh7yQ', 'title': 'LLM Routing Explained: Model Routing, Auto Routing', 'channel': 'AI Quality Nerd', 'length': '8:09', 'views': '1K', 'why': 'Explains routing and cascades with the cost and quality trade drawn out. Small channel, but it is the specific topic rather than a general overview.'}, 'Batching: throughput for cost, latency for users': {'id': 'X8CwAqYxH1E', 'title': 'Continuous Batching - How LLM Servers Keep the GPU Busy', 'channel': 'DataMListic', 'length': '4:14', 'views': '8.3K', 'why': 'Four minutes that show static batching wasting the GPU and continuous batching filling it, which is the whole reason a serving engine beats a loop.'}, 'Quantisation, with the quality check attached': {'id': 'WmvZwR4rKJg', 'title': 'LLM Quantization Explained: GPTQ, AWQ, QLoRA, GGUF', 'channel': 'Tales Of Tensors', 'length': '30:14', 'views': '6K', 'why': "Covers the formats you will actually meet and what each costs in accuracy, instead of stopping at 'int4 is smaller'. The comparison table alone is worth the watch."}, 'Caching: prefixes, results, and the semantic trap': {'id': 'u57EnkQaUTY', 'title': 'What is Prompt Caching? Optimize LLM Latency', 'channel': 'IBM Technology', 'length': '9:06', 'views': '139.5K', 'why': 'The clearest explanation of prefix caching as a billing and latency mechanism, which is what you need before deciding what belongs at the front of your prompt.'}, 'Speculative decoding and distillation': {'id': 'l8gWQlrVOKQ', 'title': 'How LLMs Get Faster Without Changing Their Output', 'channel': 'Jia-Bin Huang', 'length': '24:35', 'views': '35.9K', 'why': 'Explains speculative decoding properly, including why the output distribution stays the same and when the speedup disappears. The academic treatment, clearly taught.'}}

VIDEOS["supervised-and-unsupervised-learning"] = {'Labelled versus unlabelled, and what you can promise': {'id': 'W01tIRP_Rqs', 'title': 'Supervised vs. Unsupervised Learning', 'channel': 'IBM Technology', 'length': '7:08', 'views': '415.6K', 'why': 'The clearest short treatment of what each paradigm can promise, with the examples most product questions actually look like. Watch before choosing a method.'}, 'The supervised workflow, in order': {'id': 'fSytzGwwBVw', 'title': 'Machine Learning Fundamentals: Cross Validation', 'channel': 'StatQuest with Josh Starmer', 'length': '6:05', 'views': '1.6M', 'why': 'The most-watched explanation of the train/test discipline that the whole workflow depends on. If the split is wrong, nothing after it means anything.'}, 'Metrics that match the decision': {'id': '2osIZ-dSPGE', 'title': 'Precision, Recall, F1 score, True Positive', 'channel': 'codebasics', 'length': '11:46', 'views': '389.1K', 'why': 'Works through a confusion matrix with real numbers and shows why accuracy lies on imbalanced data, which is the exact mistake this page opens with.'}, 'Class imbalance, handled honestly': {'id': 'GR-OW5asKlk', 'title': 'Handling Imbalanced Dataset in Machine Learning', 'channel': 'Emma Ding', 'length': '13:44', 'views': '48.6K', 'why': "A practitioner's ordering: metric, then threshold, then resampling, and an honest note on when SMOTE helps and when it overfits."}, 'Overfitting, and the only honest test': {'id': 'RCynQeuRCaM', 'title': 'Overfitting Explained: Training Error, Model Complexity', 'channel': 'Dr. Cheminformatics', 'length': '2:51', 'views': '299', 'why': 'Under three minutes and it names the thing that matters: the gap between training and held-out error. Small channel, correct explanation.'}, 'Clustering: k-means, DBSCAN, and what k means': {'id': '-7j4n3FDGK4', 'title': 'How DBSCAN Beats K-Means Clustering', 'channel': 'ByteQuest', 'length': '4:07', 'views': '7.1K', 'why': 'Shows the failure of k-means on non-spherical data and the noise label DBSCAN gives you, which is the honest answer on real data.'}, 'Dimensionality reduction as a diagnostic': {'id': 'BfTMmoDFXyE', 'title': "A layman's introduction to principal component analysis", 'channel': 'J. Xinzhi Li', 'length': '1:34', 'views': '209.5K', 'why': 'Ninety seconds of intuition for what PCA keeps and what it throws away, which is enough to use it as a diagnostic before modelling.'}, 'Where unsupervised earns its place in an LLM product': {'id': 'Q6TBHDgWCDQ', 'title': 'Learn Text Embeddings in 20 Minutes', 'channel': 'Thu Vu', 'length': '19:57', 'views': '80.7K', 'why': 'Takes text to embeddings to clusters with code, which is the exact path for finding support categories nobody wrote down.'}}

VIDEOS["regression-classification-and-clustering"] = {'Linear regression, and reading the coefficients': {'id': 'JwGaos2Y9bM', 'title': 'Interpreting Regression Coefficients in Linear Regression', 'channel': 'Ben Lambert', 'length': '5:41', 'views': '113.4K', 'why': "Five minutes on what a coefficient means and what the 'holding other variables fixed' clause really requires, which is the part people skip before writing a slide."}, 'Logistic regression: probabilities, not classes': {'id': 'ARfXDSkQf1Y', 'title': 'Odds and Log(Odds), Clearly Explained', 'channel': 'StatQuest with Josh Starmer', 'length': '11:31', 'views': '473.8K', 'why': 'Logistic regression is odds and log-odds before it is a classifier, and this is the clearest explanation of that step. Everything else follows from it.'}, 'Regularisation: ridge, lasso, and why many columns need it': {'id': 'Xm2C_gTAl8c', 'title': 'Ridge vs Lasso Regression, Visualized', 'channel': 'StatQuest with Josh Starmer', 'length': '9:06', 'views': '372.3K', 'why': 'Shows the constraint region and why lasso lands on zero while ridge shrinks, visually, which is the intuition you need to choose between them.'}, 'Trees and gradient boosting on tabular data': {'id': 'TyvYZ26alZs', 'title': 'Visual Guide to Gradient Boosted Trees (XGBoost)', 'channel': 'Econoscent', 'length': '4:06', 'views': '392.5K', 'why': "Four minutes of animation that show trees being added to correct the previous trees' errors, which is the whole idea of boosting."}, 'Encoding categoricals without leaking': {'id': '589nCGeWG1w', 'title': 'One-Hot, Label, Target and K-Fold Target Encoding', 'channel': 'StatQuest with Josh Starmer', 'length': '15:23', 'views': '120.6K', 'why': 'Covers the encodings in order and, crucially, shows the K-fold version that stops target encoding from leaking the answer.'}, 'Regression metrics, and when each lies': {'id': 'w1RySTwe6Dk', 'title': 'Regression Metrics in Machine Learning: MAE, MSE, RMSE', 'channel': 'AI_INFO', 'length': '7:39', 'views': '10.1K', 'why': 'Compares the metrics on the same predictions so you can see how RMSE punishes outliers and where MAPE breaks, rather than reading definitions.'}, 'Calibration: making a probability mean something': {'id': 'AunotauS5yI', 'title': 'Probability Calibration: Data Science Concepts', 'channel': 'ritvikmath', 'length': '10:23', 'views': '57.2K', 'why': 'Explains reliability curves and the two calibration methods with the reason AUC stays unchanged, which is exactly the trap this page warns about.'}, 'Clustering a real table': {'id': '-LGwdrajMZ0', 'title': 'Customer Segmentation Using Machine Learning (RFM + K-Means)', 'channel': 'Onur Baltaci', 'length': '45:50', 'views': '30.8K', 'why': 'A full walkthrough on an RFM table: scaling, k-means, and reading the segments, which is the same path the worked example on this page takes.'}}

VIDEOS["neural-networks-and-backpropagation"] = {
 'A layer is a matrix multiply': {'id': 'aircAruvnKk', 'title': 'But what is a neural network? | Deep learning chapter 1', 'channel': '3Blue1Brown', 'length': '18:40', 'views': '25.9M', 'why': 'Builds the network from the weights up, so a layer as a matrix multiply and the shapes involved land as pictures rather than notation. The best nineteen minutes you can spend before the backward pass.'},
 'Non-linearity: why activations exist': {'id': '68BZ5f7P94E', 'title': 'Neural Networks Pt. 3: ReLU In Action!!!', 'channel': 'StatQuest with Josh Starmer', 'length': '8:58', 'views': '404.8K', 'why': 'Shows ReLU fitted and then shows what it buys you over a straight line, which is the argument for any activation at all. Watch it to understand the dead-unit failure, not just the formula.'},
 'Loss: the number you are minimising': {'id': 'Pwgpl9mKars', 'title': 'Intuitively Understanding the Cross Entropy Loss', 'channel': 'Adian Liusie', 'length': '5:24', 'views': '162.4K', 'why': 'Derives cross-entropy from what you want the loss to punish, in five minutes. That framing is why the softmax derivative later turns out to be so simple.'},
 'The backward pass, in one paragraph and four lines': {'id': 'Ilg3gGewQ5U', 'title': 'Backpropagation, intuitively | Deep Learning Chapter 3', 'channel': '3Blue1Brown', 'length': '12:47', 'views': '6.6M', 'why': 'The clearest explanation of what the backward pass computes and why it is the chain rule run right to left. Pair it with the calculus chapter that follows it if you want the derivatives written out.'},
 'Optimisers: SGD, momentum, Adam': {'id': 'tuU59-G1PgU', 'title': 'Adam Optimizer Explained in Detail | Deep Learning', 'channel': 'Learn With Jay', 'length': '5:05', 'views': '92.3K', 'why': 'Walks the moment estimates and the bias correction with the equations on screen, which is the part of Adam people quote without understanding.'},
 'Initialisation and the vanishing gradient': {'id': 'qO_NLVjD6zE', 'title': 'Vanishing & Exploding Gradient explained | A problem in deep learning', 'channel': 'deeplizard', 'length': '7:43', 'views': '156K', 'why': 'Names both failure modes with the same depth argument, then covers the fixes: initialisation, normalisation and residuals. Exactly the symptom-to-cause mapping this page asks you to memorise.'},
 'Learning rate, batch size and what to watch': {'id': 'Gbz8RljxIHo', 'title': 'How Gradient Descent Works. Simple Explanation', 'channel': 'Data Science Garage', 'length': '5:01', 'views': '133.2K', 'why': 'Five minutes of the loss surface and the step size, which is the intuition you need to read a diverging loss curve and know it is the learning rate rather than a bug.'},
 'Underfitting, overfitting, or a broken pipeline': {'id': 'o3DztvnfAJg', 'title': 'Underfitting & Overfitting - Explained', 'channel': 'NStatum', 'length': '2:53', 'views': '99.8K', 'why': 'Under three minutes, with the train and validation curves drawn side by side, which is the diagnostic this page tells you to run first.'},
}

VIDEOS["pytorch"] = {
 'Tensors: shape, dtype, device': {'id': 'kgOXgoceJGQ', 'title': 'PyTorch Tensors Explained in 10 Minutes', 'channel': 'Coursesteach', 'length': '5:53', 'views': '723', 'why': 'Six minutes on the three properties that cause every shape bug: shape, dtype and device, with the operations that change each. Small channel, but it stays on the mechanics instead of touring the API.'},
 'Autograd: the graph and the gradient': {'id': 'MswxJw-8PvE', 'title': 'PyTorch Autograd Explained - In-depth Tutorial', 'channel': 'Elliot Waite', 'length': '13:42', 'views': '146.5K', 'why': 'Builds a small graph by hand, then shows backward filling .grad and what the graph looks like at each step. This is the video that makes grad_fn stop being a mystery.'},
 'nn.Module: parameters, buffers and state_dict': {'id': 'wT1AToe3FqU', 'title': 'PyTorch nn.Module Basics - Build Your First Model', 'channel': 'Quantum Logics', 'length': '8:33', 'views': '204', 'why': 'A custom module written line by line, with the parameter registration and state_dict keys printed, which is the part the official quickstart moves past too fast. A small channel, and the topic exactly.'},
 'Dataset, DataLoader and the loop you own': {'id': 'PXOzkkB5eH0', 'title': 'PyTorch Tutorial 09 - Dataset and DataLoader', 'channel': 'Patrick Loeber', 'length': '15:27', 'views': '234.7K', 'why': 'The clearest walkthrough of __len__, __getitem__ and the loader options, including the ones people never touch until a run is slow.'},
 'eval() and no_grad(): inference is a different mode': {'id': 'GzjRE3MUx6Q', 'title': '14- Pytorch: What is model.eval?', 'channel': 'MLDawn', 'length': '16:09', 'views': '5.3K', 'why': 'Spends the whole video on the difference between eval() and no_grad(), which is the confusion this page calls the most common first-deployment bug.'},
 'Checkpointing: save the state_dict, not the object': {'id': 'ke052V0IEiY', 'title': 'Save & Load PyTorch Models - state_dict Explained', 'channel': 'Quantum Logics', 'length': '7:13', 'views': '47', 'why': 'Shows both approaches, the pickle problem with saving the module, and what a checkpoint needs beyond weights. Very small channel, and the only English result that covered the state_dict argument directly.'},
 'Transfer learning: freeze, replace the head, unfreeze': {'id': 'nbGLn3Up4iY', 'title': 'Transfer Learning: Fine-tuning a Pretrained ResNet', 'channel': 'Glass Box Computing', 'length': '5:57', 'views': '73', 'why': 'Six minutes that freeze a backbone, swap the head and unfreeze one block with a smaller learning rate, which is exactly the sequence this page teaches.'},
 'Profiling: where the step time actually goes': {'id': '8Rr_8jy1_GY', 'title': 'PROFILING AND OPTIMIZING PYTORCH APPLICATIONS', 'channel': 'PyTorch Foundation', 'length': '12:08', 'views': '12.1K', 'why': 'From the people who build it: how to read the profiler table and what the usual fixes are once you know whether you are GPU-bound or loader-bound.'},
}

VIDEOS["agent-frameworks"] = {
 'The loop is the framework': {'id': 'DQBqh6gcx7U', 'title': 'What Is Loop Engineering? Building Better AI Agents', 'channel': 'IBM Technology', 'length': '10:48', 'views': '190.4K', 'why': 'Names the loop as the thing you are actually engineering, and separates what the model decides from what your code must guarantee. The clearest short framing of the pattern before you pick a library.'},
 'Tools are functions with a schema': {'id': 'XSZP9GhhuAc', 'title': 'Prompting for Agents | Code w/ Claude', 'channel': 'Anthropic', 'length': '29:27', 'views': '102.8K', 'why': 'From the people who build the model: how tool descriptions and schemas change tool choice, and what to write in them. Long, and the first half is the part that matters.'},
 'State and memory: what survives a turn': {'id': '-E1MgnSld2M', 'title': 'LangGraph Tutorial #2 | State, Reducers, Loops, Conditional Edges & Parallel Execution', 'channel': 'santosh dataclass', 'length': '25:30', 'views': '574', 'why': 'Shows state as an explicit object with reducers, which is the mental model that makes memory a design decision rather than whatever fits in the context. Small channel, precise content.'},
 'Graphs versus free-running loops': {'id': 'A4p8AOu2rMM', 'title': 'LangGraph Explained in 4 minutes (LangGraph Tutorial)', 'channel': 'CodeHead', 'length': '4:30', 'views': '144.4K', 'why': 'Four minutes that show nodes, edges and the state passing between them, which is the whole difference from a loop where the model picks every step.'},
 'Durability: checkpoints and idempotency': {'id': 'vlJtT3zkBMw', 'title': 'How Idempotency Keys Actually Work — The API Pattern That Makes Retries Safe', 'channel': 'State & Flow', 'length': '13:34', 'views': '2.5K', 'why': 'Explains the retry problem and the key that solves it with request-level examples. This is the half of durability that stops an agent from double-charging a customer.'},
 'Human in the loop: approval gates': {'id': 'W6JzFReCkZA', 'title': 'Human-in-the-Loop AI with OpenAI Agents | Build Refund Approval System (Node.js)', 'channel': 'Rahul Shrivastava', 'length': '10:57', 'views': '60', 'why': 'Builds exactly the gate this page describes, a refund that pauses for approval, which is more useful than a general talk on oversight. Very small channel, and the specific build.'},
 'Guardrails: steps, budget, timeout': {'id': 'RhQtoSYqvpY', 'title': 'How to Test AI Agents and Cut Your AI Bill (Evals, Guardrails, Traces)', 'channel': 'Mr RKE Tech', 'length': '4:11', 'views': '16', 'why': 'Four minutes that connect guardrails to the bill, which is the argument for capping steps and tokens before launch rather than after. Almost no audience, so treat it as a checklist rather than a tutorial.'},
 'Observability and evals: replay, not vibes': {'id': '3rlYBCDK0K4', 'title': 'AI Eval Concepts Explained in 15 Minutes', 'channel': 'Hamel Husain', 'length': '14:24', 'views': '67.8K', 'why': 'A practitioner on error analysis and why looking at traces beats scoring with a generic rubric. It is the method behind the fifty-case eval set this page has you build.'},
}

VIDEOS["vertex-ai"] = {
 'Four objects, one project, one region': {'id': 'Rl9Gz1Yf6wM', 'title': 'What is Vertex AI', 'channel': 'Google Cloud', 'length': '7:10', 'views': '30.8K', 'why': 'Seven minutes from Google on what the platform actually contains, which is the map you need before the console makes sense. Watch this before any tutorial that starts with a notebook.'},
 'Auth: service accounts, ADC and IAM': {'id': '9sLJYThBiuE', 'title': 'Day-3 | GCP IAM Explained | Most commonly used service', 'channel': 'Abhishek.Veeramalla', 'length': '29:26', 'views': '46.2K', 'why': 'A full walkthrough of Google Cloud IAM, service accounts and roles, which is the thing that produces most Vertex 403s. Long, and the service-account half is the part to watch.'},
 'Model Garden and the Gemini models': {'id': 'CtfdGH6LmMQ', 'title': 'How to use Gemini API on Vertex AI (via ADC & Service Accounts)', 'channel': 'Angel Poon', 'length': '6:21', 'views': '16.7K', 'why': 'Sets up Gemini through Vertex with application default credentials rather than a key file, which is exactly the auth path this page recommends.'},
 'Custom training jobs and what they cost': {'id': 'ZCqDDJLkCFY', 'title': 'Run custom training job with pre-built container in Vertex AI', 'channel': 'Cloud 4 Data Science', 'length': '23:31', 'views': '6.7K', 'why': 'A training job submitted end to end, with the machine type, output directory and job logs visible, which is where the cost actually comes from.'},
 'Endpoints: deploy, autoscale, split traffic': {'id': 'H90i03LNmV0', 'title': 'Google Vertex AI : Endpoint and Testing the Model Endpoint', 'channel': 'Navveen Balani', 'length': '3:53', 'views': '11.6K', 'why': 'Four minutes from model upload to a live endpoint you can call, which is the fastest way to see what an endpoint is.'},
 'Batch prediction: the cheap path for bulk': {'id': '1xjxYaBW7wQ', 'title': 'Predict with batch prediction in Vertex AI', 'channel': 'Cloud 4 Data Science', 'length': '8:52', 'views': '9K', 'why': 'Shows the job input format, the output directory and the wait, which is the whole difference from calling an endpoint in a loop.'},
 'Pipelines: the steps, the artifacts and the lineage': {'id': 'Jrh-QLrVCvM', 'title': 'Introduction to MLOps and Vertex Pipelines', 'channel': 'Google Cloud Tech', 'length': '8:03', 'views': '54.6K', 'why': 'Eight minutes on what a pipeline buys you over a script: artifacts, lineage and a schedule, explained by the team that builds it.'},
 'Evaluation before promotion, not after': {'id': 'a3SMraZWNNs', 'title': 'How to Systematically Setup LLM Evals (Metrics, Unit Tests, LLM-as-a-Judge)', 'channel': 'Dave Ebbelaar', 'length': '55:02', 'views': '153.2K', 'why': 'A method for turning evaluation into a gate you can run in CI, which is the same discipline a promotion gate needs. Long and LLM-focused; the first half is the transferable part.'},
 'Monitoring, quotas and the bill': {'id': 'cIvtyD4KFfY', 'title': "Demo of Google's Vertex AI Model Monitoring", 'channel': 'PyLearn', 'length': '10:54', 'views': '11.2K', 'why': 'A working demo of skew and drift monitoring on a deployed model, which is the alert that tells you a model has gone stale before a business metric does.'},
}

VIDEOS["cloud-run"] = {
 'A container, a port, a URL': {'id': 'AL2rAmWFZjM', 'title': 'Cloud Run in a minute', 'channel': 'Google Cloud Tech', 'length': '1:33', 'views': '75.1K', 'why': 'Ninety seconds that show the whole idea: a container, a port, a URL and instances that come and go. Watch it before the longer tutorials.'},
 'Concurrency: the knob that decides the bill': {'id': 'Ttslp6oPXSI', 'title': 'Cloud Run Concurrency & Cold Starts Tutorial | CPU Billing & Min Instances Tested', 'channel': 'TechTrapture', 'length': '21:51', 'views': '188', 'why': 'Actually tests concurrency and min instances and shows the billing effect, which is the arithmetic this page asks you to do by hand. Small channel, exact topic.'},
 'Cold starts and minimum instances': {'id': 'chMHBDegK0s', 'title': 'Google Cloud Run Tutorial for Beginners | Services, Jobs, Worker Pools & Instances', 'channel': 'TechTrapture', 'length': '21:22', 'views': '2.1K', 'why': 'Walks services, jobs and instances in one pass, which is the map you need before deciding whether a workload is a service or a job.'},
 'Revisions: immutable deploys and traffic splits': {'id': 'h0dBq5Ifq-o', 'title': 'Cloud Run Traffic Management Lab | Revision Tags, Traffic Splitting & Rollback Demo', 'channel': 'The Practical Architect', 'length': '6:45', 'views': '167', 'why': 'A short lab that deploys a tagged revision, splits traffic and rolls back, which is exactly the deploy pattern this page teaches. Small audience, and it is a demo rather than a lecture.'},
 'Auth: public, authenticated, and service to service': {'id': 'GZHGUaiQZhU', 'title': 'Expose Cloud Run Securely with Load Balancer & IAP (Step-by-Step)', 'channel': 'TECHDAVS IT SOLUTIONS', 'length': '15:20', 'views': '337', 'why': 'Shows the identity layer in front of a service with IAP, which is the enterprise version of the public-versus-authenticated decision. Pair it with the service-to-service ID token section in the docs.'},
 'Jobs: work that is not a request': {'id': '6nFY_PFJqE4', 'title': 'Create and schedule Job Using Google Cloud Run | Cloud Run Service', 'channel': 'TechTrapture', 'length': '18:45', 'views': '14.4K', 'why': 'Creates a job, runs it and schedules it, which is the whole migration away from long HTTP requests in one video.'},
 'Limits that decide the product': {'id': 'qaxwf3BIZIQ', 'title': 'Google Cloud Run Explained with Demo | Deploy Your First Containerized App on GCP', 'channel': 'TechTrapture', 'length': '16:14', 'views': '60K', 'why': 'A full walkthrough from container to live URL, useful for seeing the platform end to end. The limits themselves are not covered here, so read the quota and timeout table in the docs next to it.'},
 'Configuration, secrets and the bill': {'id': 'JIE89dneaGo', 'title': 'Manage your Cloud Run secrets securely with Secret Manager', 'channel': 'Google Cloud Tech', 'length': '6:38', 'views': '49K', 'why': 'Shows mounting a secret into a service properly, which is the difference between a credential in an env var and one with an audit trail.'},
}

VIDEOS["bigquery"] = {
 'Columnar storage: you pay for the columns you touch': {'id': '0Hd23GnZ1bE', 'title': 'How does BigQuery store data?', 'channel': 'Google Cloud Tech', 'length': '8:20', 'views': '63.8K', 'why': 'From Google: how columnar storage, compression and the storage/compute split make bytes read the unit of cost. This is the model everything else on the page depends on.'},
 'Partitions and clustering: choosing which files to open': {'id': 'BWdPz8uqhns', 'title': 'BigQuery Partitioning & Clustering | Performance Optimization + Live Demo!', 'channel': 'TechTrapture', 'length': '29:44', 'views': '26K', 'why': 'Builds partitioned and clustered tables and shows the bytes scanned dropping in the console, which is the demonstration this page asks you to reproduce.'},
 'Bytes billed: dry runs, caps and the query that costs a month': {'id': '3Bq7Va2BITs', 'title': 'Google Cloud BigQuery Query Optimization Tutorial | Fix 5 Costly SQL Mistakes', 'channel': 'TechTrapture', 'length': '23:02', 'views': '273', 'why': 'Walks through five query patterns that scan far more than they need, which is the checklist to run against your own SQL. Small channel, specific content.'},
 'Loading: batch load, streaming, and what each costs': {'id': 'cTZ6j0-4ZKo', 'title': 'Loading data into BigQuery | Google Cloud Platform | Professional Data Engineer', 'channel': 'Google Cloud Guru', 'length': '7:12', 'views': '3.2K', 'why': 'Covers the load paths and when each applies, which is the decision this page calls the most expensive one to get wrong.'},
 'Nested and repeated data instead of joins': {'id': '6yLQJrtbPyA', 'title': 'BigQuery ARRAY, STRUCT & UNNEST Explained | Master Nested Data with Real Examples', 'channel': 'Data Engineering With KD', 'length': '13:11', 'views': '545', 'why': 'Builds a nested row and unnests it with real examples, which is the skill that removes most joins from analytics SQL.'},
 'Slots, editions and concurrency': {'id': 'D97PkccXXkE', 'title': 'Google Cloud BigQuery Slots and Shuffle Tutorial | Columnar Storage and the Execution Graph (Ep 2)', 'channel': 'TechTrapture', 'length': '12:02', 'views': '325', 'why': 'Shows what slots are doing in an execution graph and what contention looks like, which is why a query queues instead of failing.'},
 'Scheduled queries, materialised views and incremental tables': {'id': 'e8cumgdWyKQ', 'title': 'BigQuery Pipelines: Scheduled Queries, Dataform, Materialized Views, Continuous Queries & Transfers', 'channel': 'M Data Science', 'length': '8:57', 'views': '19', 'why': 'Compares the pipeline options in one pass, which is the map you need before choosing between a scheduled query and a materialised view. Tiny channel, and it is the only short comparison of all four.'},
 'Cost control you can actually operate': {'id': 'SlbzU6gB51g', 'title': 'BigQuery Cost Optimization: Stop Overpaying for Queries', 'channel': 'TechTrapture', 'length': '26:41', 'views': '7.1K', 'why': 'The practical cost pass: what to look at, what to change, and how the bill responds. Watch it next to your own job history rather than in the abstract.'},
}

VIDEOS["reactjs"] = {
 'A component is a function that returns UI': {'id': 'uvEAvxWvwOs', 'title': 'PROPS in React explained', 'channel': 'Bro Code', 'length': '12:09', 'views': '252K', 'why': 'Twelve minutes on components and props with the code on screen, which is the right starting point before state makes anything confusing.'},
 'State and re-render: a snapshot, not a variable': {'id': 'O6P86uwfdR0', 'title': 'Learn useState In 15 Minutes - React Hooks Explained', 'channel': 'Web Dev Simplified', 'length': '15:45', 'views': '1.4M', 'why': 'The most-watched explanation of useState, including the updater function and why two setState calls in one handler collapse into one. That updater is the fix for half the state bugs in this page.'},
 'Effects: synchronising with the outside world': {'id': '7BhKev-g358', 'title': 'useEffect Explained Dependency Array, Cleanup & Async', 'channel': 'Time To Program', 'length': '12:11', 'views': '3.3K', 'why': 'Covers the dependency array, cleanup and async work in one pass, which are the three things that make effects go wrong. Small channel, and it stays on the mechanics.'},
 'Lists, keys and reconciliation': {'id': '_fLo3XP0MsQ', 'title': 'What are List & Keys in React? Why Keys are Important | React Interview Questions 2026', 'channel': 'Yoshita Jain', 'length': '9:40', 'views': '2.2K', 'why': 'Explains what React actually does with keys and shows the index-key failure, which is the bug this page warns about.'},
 'Forms: controlled or uncontrolled': {'id': 'TRZ6K7hzBzo', 'title': 'Controlled vs Uncontrolled Components in React | Explained Clearly', 'channel': 'Code Ryan', 'length': '9:06', 'views': '1.9K', 'why': 'Compares both approaches with the same form, which is the fastest way to see why controlled inputs make validation easy and file inputs impossible.'},
 'Sharing state: lift it, or pass it through context': {'id': 'HYKDUF8X3qI', 'title': 'Learn React Hooks: useContext - Simply Explained!', 'channel': 'Cosden Solutions', 'length': '15:46', 'views': '335.3K', 'why': 'Shows prop drilling becoming context in steps, which is the decision this page asks you to make deliberately rather than by reflex.'},
 'Performance: memo, useMemo, useCallback': {'id': 'MxIPQZ64x0I', 'title': 'Learn React Hooks: useCallback - Simply Explained!', 'channel': 'Cosden Solutions', 'length': '17:15', 'views': '191.1K', 'why': 'Explains function identity and why memo only works when callbacks are stable, which is the mechanism behind most re-render problems.'},
 'Data fetching: loading, error and the race': {'id': 'VdAlFWBUGV4', 'title': 'Abort Fetch API Requests using AbortController', 'channel': 'Colby Fayock', 'length': '6:37', 'views': '19.1K', 'why': 'Six minutes on aborting a request, which is the missing half of every fetch-in-an-effect tutorial and the fix for out-of-order results.'},
}

VIDEOS["nodejs"] = {
 'One thread, one event loop, and what blocks it': {'id': 'paI6J8my3Yw', 'title': 'This is how the Node.js Event Loop really works', 'channel': 'Software Developer Diaries', 'length': '14:02', 'views': '18.9K', 'why': 'Shows the loop with the phases and the queue order, which is the model you need before any latency problem makes sense. Watch it with a profiler open on your own service.'},
 'Modules, package.json and the lockfile': {'id': '04pqkGnAAkc', 'title': 'All you need to know about Package.json as a complete Beginner', 'channel': 'Automation Step by Step', 'length': '12:59', 'views': '40.9K', 'why': 'Covers the fields that actually matter, including scripts, dependencies and the difference between a range and a lockfile pin.'},
 'Config and secrets at boot': {'id': 'nxH-BrsCPTo', 'title': 'The End of .env Files as We Know Them', 'channel': 'Better Stack', 'length': '8:27', 'views': '47.1K', 'why': 'Eight minutes on why secrets should not live in a file in the repo, and what to use instead. Pairs with the fail-fast config validation on this page.'},
 'HTTP servers and middleware': {'id': '3CkgSQWwNlk', 'title': 'Master Express.js, Routing & Middleware | Backend Development Part 4', 'channel': 'Sheryians Coding School', 'length': '48:45', 'views': '279.7K', 'why': 'A long, practical build of routes and middleware in order, which is the mental model for why middleware position is the design. Skip to the middleware half if you already know routing.'},
 'Streams and buffers: the upload that kills the process': {'id': 'br8VB99qPzE', 'title': 'Node.js Tutorial - 24 - Streams and Buffers', 'channel': 'Codevolution', 'length': '9:49', 'views': '114.3K', 'why': 'The clearest short explanation of buffers versus streams and backpressure, which is the difference between constant memory and an OOM kill.'},
 'Errors and the process lifecycle': {'id': '6rfBgphiCWM', 'title': '19. Graceful Shutdown', 'channel': 'Sriniously', 'length': '35:56', 'views': '23.8K', 'why': 'A full walkthrough of shutdown on SIGTERM with in-flight requests, which is the part of the process lifecycle that shows up as 502s during deploys.'},
 'Scaling: workers, clusters and what has to move out': {'id': 'Vej327jN8WI', 'title': 'Worker Threads in Node.js: The Secret to High-Performance Backends', 'channel': 'ByteMonk', 'length': '7:52', 'views': '57.4K', 'why': 'Shows a CPU task moving off the main loop with worker threads and the latency difference, which is the fix this page keeps pointing at.'},
 'Operating it: health, logs, timeouts, pools': {'id': '5PEuwgLOQQM', 'title': '18. Logging, Monitoring and Observability', 'channel': 'Sriniously', 'length': '39:51', 'views': '29K', 'why': 'Structured logs, metrics and what to alert on, from the same series as the shutdown video, so the operational half of a Node service is covered in one place.'},
}

VIDEOS["postgresql"] = {
 'Schema, types and constraints: the rules live in the database': {'id': 'MR0PK0qkCD8', 'title': 'Primary Key and Foreign Key Constraints in SQL', 'channel': 'Neso Academy', 'length': '12:41', 'views': '110.7K', 'why': 'A clean walkthrough of the constraints that hold when application code does not. Start here before the indexing videos, because a schema without constraints cannot be trusted by any query.'},
 'SELECT and joins: say what you need, not how to get it': {'id': 'aY7z4HcHm5M', 'title': 'SQL Joins Basics (Visually Explained) | INNER, LEFT, RIGHT, FULL | #SQL Course 8', 'channel': 'Data with Baraa', 'length': '40:19', 'views': '249.7K', 'why': 'The join types drawn out with the same tables, which is the fastest way to stop guessing between inner and left. Long, and the first half is the part that matters.'},
 'Indexes: a B-tree, an order, and a cost you pay on writes': {'id': 'riopA4g29Vk', 'title': 'PostgreSQL Indexes Explained: B-Tree, Composite & Index-Only Scans', 'channel': 'TheEntangledBits', 'length': '20:34', 'views': '53', 'why': 'Covers composite order and index-only scans, which are the two things that decide whether your index is used at all. Almost no audience, and it is the specific content this page needs.'},
 'EXPLAIN ANALYZE: the plan is the diagnosis': {'id': 'P7EUFtjeAmI', 'title': 'Postgres Explain Explained - How Databases Prepare Optimal Query Plans to Execute SQL', 'channel': 'Hussein Nasser', 'length': '10:17', 'views': '35.1K', 'why': 'Ten minutes on reading a plan, from someone who works on databases daily. Watch it with your own slow query open in psql.'},
 'Transactions and isolation: the lost update': {'id': 'G8wDjV0N9tk', 'title': 'Transaction Isolation Levels With PostgreSQL as an example', 'channel': 'mkdev', 'length': '8:18', 'views': '41.9K', 'why': 'Walks the isolation levels and the anomalies each allows, with PostgreSQL as the example, which is exactly the lost-update story on this page.'},
 'Migrations and locks: change the schema while it is serving': {'id': 'cw5K2O4AHJc', 'title': 'How do software projects achieve zero downtime database migrations?', 'channel': 'Web Dev Cody', 'length': '7:06', 'views': '42.8K', 'why': 'Seven minutes on the expand-and-contract pattern, which is the difference between a migration and an outage.'},
 'Window functions: the report queries people write in code': {'id': 'rIcB4zMYMas', 'title': 'SQL Window Functions | Clearly Explained | PARTITION BY, ORDER BY, ROW_NUMBER, RANK, DENSE_RANK', 'channel': 'Maven Analytics', 'length': '7:52', 'views': '467.2K', 'why': 'The clearest short explanation of partitioning, ordering and the ranking functions, which is most of what window functions are used for in reports.'},
 'From the application: N+1, pooling and pagination': {'id': 'XjYD8SQnfUw', 'title': 'The N+1 Query Problem Explained (Your ORM Is Lying to You)', 'channel': 'prahack', 'length': '8:51', 'views': '1.8K', 'why': 'Shows the N+1 pattern in an ORM and how to spot it, which is the most common reason a page is slow while every query looks fine.'},
}
VIDEOS["python"] = {
    "Types, mutability and the trap of shared defaults": {
        "id": "_JGmemuINww",
        "title": "Python Tutorial: Clarifying the Issues with Mutable Default Arguments",
        "channel": "Corey Schafer", "length": "16:04", "views": "40.2K",
        "why": "The clearest treatment of the exact trap this concept is about: he shows the shared list surviving between calls, draws the name-versus-object picture, then fixes it with None. Nobody else spends sixteen minutes on one bug this well.",
    },
    "Functions, arguments and unpacking": {
        "id": "m2uURZxex3c",
        "title": "Python default arguments are awesome!",
        "channel": "Bro Code", "length": "6:07", "views": "82.8K",
        "why": "Six minutes on how default arguments are evaluated and when they help, which is the mechanism behind the calling convention. Watch it for defaults, then read this page for *args, **kwargs and keyword-only arguments.",
    },
    "Comprehensions, iterators and generators": {
        "id": "jTYiNjvnHZY",
        "title": "Python Tutorial: Iterators and Iterables - What Are They and How Do They Work?",
        "channel": "Corey Schafer", "length": "23:08", "views": "428.7K",
        "why": "Builds a class that implements __iter__ and __next__ from scratch, so you see why a generator is just a shorter way to write one. That is the mental model the rest of this page depends on.",
    },
    "Dicts, sets and the right data structure": {
        "id": "4t10v2QmTHU",
        "title": "Python Dictionaries - Visually Explained",
        "channel": "Visually Explained", "length": "10:12", "views": "112.5K",
        "why": "Draws the hash table and shows a lookup landing in one step, which is what makes the O(1) claim believable. Animated, no filler, and it covers sets as the same structure without values.",
    },
    "Exceptions and context managers": {
        "id": "-aKFBoZpiqA",
        "title": "Python Tutorial: Context Managers - Efficiently Managing Resources",
        "channel": "Corey Schafer", "length": "20:37", "views": "225.9K",
        "why": "Starts with the try/finally that a context manager replaces, then writes the class version and the contextlib version. The before-and-after is the argument for using one, shown rather than asserted.",
    },
    "Modules, virtual environments and pinned dependencies": {
        "id": "Y21OR1OPC9A",
        "title": "Python Virtual Environments - Full Tutorial for Beginners",
        "channel": "Tech With Tim", "length": "9:05", "views": "419.7K",
        "why": "Nine minutes from 'why does this exist' to creating a venv, activating it, installing and freezing requirements.txt. That freeze step is the one students skip and the one that breaks deploys.",
    },
    "Concurrency: threads, processes, asyncio and the GIL": {
        "id": "QlkXji08lno",
        "title": "AsyncIO VS Threading VS Multiprocessing in Python",
        "channel": "Indently", "length": "13:10", "views": "74.6K",
        "why": "Runs the same task three ways with timings on screen, which is the only way the choice stops being folklore. Watch it after reading about the GIL and the numbers will make sense.",
    },
    "Tests, types and making a codebase readable": {
        "id": "EgpLj86ZHFQ",
        "title": "Please Learn How To Write Tests in Python… • Pytest Tutorial",
        "channel": "Tech With Tim", "length": "33:10", "views": "287.8K",
        "why": "Writes the first test, then fixtures, then parametrisation, in the order you meet them in a real repo. The most-watched pytest walkthrough that is a tutorial rather than a conference talk.",
    },
}
VIDEOS["typescript"] = {
    "Types are erased: what actually runs": {
        "id": "SpwzRDUQ1GI",
        "title": "Learn TypeScript - Full Course for Beginners",
        "channel": "freeCodeCamp.org", "length": "2:06:13", "views": "361.4K",
        "why": "The most-watched TypeScript course, and it starts where this page starts: you write a typed file, run tsc, and look at the JavaScript that comes out with the types gone. Watch the first half hour for that, then come back here for the parts a course skips.",
    },
    "Annotations, inference and when to write the type": {
        "id": "QJLMZyZt89c",
        "title": "TypeScript Type Inference: Ask in Interview Questions",
        "channel": "Thapa Technical", "length": "9:22", "views": "21.5K",
        "why": "Nine minutes on the difference between what the compiler works out and what you declare, framed as the interview question it is. Indian channel, plain English, and it shows the widened type you get when you annotate too eagerly.",
    },
    "Object shapes and structural typing": {
        "id": "r0rWCrBWO2A",
        "title": "TypeScript Types: Interfaces vs Aliases Comparison",
        "channel": "tapaScript by Tapas Adhikary", "length": "27:18", "views": "2.5K",
        "why": "Compares the two declaration forms on real shapes and covers the cases where only a type alias works, plus interface merging. Small channel, but it is the specific comparison rather than a general introduction.",
    },
    "Narrowing and discriminated unions": {
        "id": "xsfdypZCLQ8",
        "title": "This Is One Of My Favorite TypeScript Features",
        "channel": "Web Dev Simplified", "length": "5:22", "views": "157.7K",
        "why": "Five minutes that build a discriminated union and then break a switch to show the compile error, which is the whole argument for using one. The most-watched short treatment of the feature.",
    },
    "Generics: a type parameter, not any": {
        "id": "EcCTIExsqmI",
        "title": "Learn TypeScript Generics In 13 Minutes",
        "channel": "Web Dev Simplified", "length": "12:52", "views": "441.7K",
        "why": "Starts with the duplicated function that generics replace, then adds a constraint, so you see the relationship being kept rather than the syntax being listed. The clearest high-view explanation available.",
    },
    "null, undefined and strict mode": {
        "id": "3_M6DB9tySQ",
        "title": "TypeScript - Strict Null Checks",
        "channel": "ProgramArtist", "length": "6:49", "views": "2.4K",
        "why": "A small channel with the most direct treatment found: the same code with strictNullChecks off and on, and the errors that appear. Short, and it is exactly the setting this concept is about.",
    },
    "The boundary: unknown in, validated before it is typed": {
        "id": "ZPa9I_pvRU0",
        "title": "Stop Writing Types AND Validation (Use Zod)",
        "channel": "Austin Davis", "length": "16:56", "views": "16K",
        "why": "Shows the duplication that appears when you write an interface and a validator separately, then derives the type from the schema so they cannot drift. That is the boundary pattern this concept describes, in code.",
    },
    "Types that pay for themselves: utility types and CI": {
        "id": "EU0TB_8KHpY",
        "title": "TypeScript's Utility Types... Blazing fast",
        "channel": "Matt Pocock", "length": "3:09", "views": "57.5K",
        "why": "Three minutes through Partial, Pick, Omit, Record and ReturnType, from the person who wrote the book on TypeScript. Fast enough to watch twice before a review.",
    },
}
VIDEOS["expressjs"] = {
    "The request lifecycle and middleware order": {
        "id": "lY6icfhap2o",
        "title": "Learn Express Middleware In 14 Minutes",
        "channel": "Web Dev Simplified", "length": "14:48", "views": "466.4K",
        "why": "Builds the chain by adding one middleware at a time and logging what runs, so the order stops being abstract. The most-watched explanation of the thing this page is entirely about.",
    },
    "Routing, params and the handler contract": {
        "id": "AUQYBbeELSA",
        "title": "Route Parameters in Express.js | Dynamic Routes, URL Params & Handling Spaces",
        "channel": "Thapa Technical", "length": "11:24", "views": "10.7K",
        "why": "Covers dynamic routes and the awkward parts people hit in week one, including spaces and encoded values in params. Indian channel, plain English, and closer to real routing than a hello-world route.",
    },
    "Validation at the edge, and the status codes that follow": {
        "id": "L6BE-U3oy80",
        "title": "Learn Zod In 30 Minutes",
        "channel": "Web Dev Simplified", "length": "31:03", "views": "208.1K",
        "why": "The schema library this page validates with, taught end to end: objects, arrays, refinements and the error object with field paths. The error object is what makes a 400 useful to a client.",
    },
    "Async handlers: the rejection Express does not catch": {
        "id": "EUYnERcOGpA",
        "title": "The ABSOLUTE BEST Way to Handle Errors in EXPRESS JS",
        "channel": "Alex Rusin", "length": "15:48", "views": "14.8K",
        "why": "Starts from the async handler that hangs the request and builds the wrapper that fixes it, which is the single most common Express bug. Small channel, exact topic.",
    },
    "The error middleware contract": {
        "id": "EJLckmUhAco",
        "title": "#95 Development & Production Error | Error Handling in Express | A Complete NODE JS Course",
        "channel": "procademy", "length": "9:18", "views": "7.7K",
        "why": "Shows the four-argument handler and, more usefully, the difference between the development answer and the production one, which is where leaking a stack trace becomes a real decision.",
    },
    "Auth middleware: sessions, tokens, and where the user lives": {
        "id": "g09PoiCob4Y",
        "title": "Backend Complete Course | NodeJS, ExpressJS, JWT, PostgreSQL, Prisma...",
        "channel": "PedroTech", "length": "3:02:37", "views": "402.7K",
        "why": "A three-hour build rather than a snippet: JWT issuing, verification middleware, refresh and protected routes in a real project. Watch the auth section for the middleware pattern this concept describes.",
    },
    "Structure for a real service": {
        "id": "sbt9XbAXb94",
        "title": "Node JS Express Project Structure : Best Practices",
        "channel": "ToThePointCode", "length": "5:47", "views": "36.6K",
        "why": "Six minutes on where files go and why, which is the question every junior asks on their first week in a real Express repo. Short enough to watch before you scaffold.",
    },
    "Tests, shutdown and the 3am questions": {
        "id": "r5L1XRZaCR0",
        "title": "Testing Express REST API With Jest & Supertest",
        "channel": "TomDoesTech", "length": "55:43", "views": "141.6K",
        "why": "Tests a real API against the app object with no listening port, including the failure paths. Long, but the first half hour covers the setup and the patterns you need.",
    },
}
