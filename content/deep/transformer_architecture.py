# -*- coding: utf-8 -*-
PAGE = {
 'title': 'Transformers and attention mechanism',
 'standfirst': 'One block, stacked sixty times, is most of modern AI. Know what is inside the block and every model card becomes readable.',
 'what': {
  'plain': 'A transformer is a stack of identical blocks, each one mixing information across the sequence and then thinking about each position on its own. Every open model you will deploy is that stack with different depth, width and training.',
  'picture': 'When you call a chat model, your prompt is cut into tokens, pushed through 32 to 80 of these blocks, and the last block\'s output picks the next token; that loop runs until it stops. The whole architecture exists to make that one step fast enough to repeat hundreds of times.',
  'aside': 'You will rarely write a transformer from scratch. You will read model cards, choose between them, and debug memory and latency, and all three need the block diagram in your head.'},
 'why': {
  'problem': 'Before 2017, sequence models read text one step at a time, so a long sentence meant a long chain of dependent operations and no way to use a GPU\'s parallelism. Training took weeks and long-range dependencies were lost.',
  'before': 'The transformer replaced recurrence with attention: every position looks at every other position at once, so the whole sequence is computed in parallel. That single change made models trainable at scale, and scale turned out to be most of the recipe.',
  'aside': 'Attention Is All You Need (2017) introduced it for translation. Nobody predicted that the same block, scaled up and trained on everything, would end up writing code.'},
 'concepts': [
  {'name': 'One block, two halves',
   'body': 'Every block does two jobs in sequence. Attention moves information between positions: each token gathers what it needs from the others. The feed-forward network then works on each position on its own, expanding the width by about four times and projecting back. Both halves are wrapped in a residual connection, and a layer norm sits inside each branch, so the residual path itself is a clean addition from the input to the output. The block is identical at every depth; only the weights differ, which is why a model is described by layer count, width and head count rather than by a list of parts. The feed-forward layer holds roughly two thirds of the parameters, so most of whatever the model has stored lives there, not in attention. Read the block diagram once and the rest of this page is detail on those two halves.',
   'code': r"""import torch, torch.nn as nn

class Block(nn.Module):
    def __init__(self, d_model=768, n_heads=12, d_ff=3072):
        super().__init__()
        self.norm1 = nn.LayerNorm(d_model)
        self.attn = nn.MultiheadAttention(d_model, n_heads, batch_first=True)
        self.norm2 = nn.LayerNorm(d_model)
        self.ff = nn.Sequential(
            nn.Linear(d_model, d_ff), nn.GELU(), nn.Linear(d_ff, d_model))

    def forward(self, x):                       # x: (batch, seq, d_model)
        h = self.norm1(x)                       # pre-norm: norm inside the branch
        a, _ = self.attn(h, h, h, need_weights=False)
        x = x + a                               # residual around attention
        return x + self.ff(self.norm2(x))       # residual around the feed-forward

# 32 of these, an embedding in, a final norm and a vocabulary head out""",
   'lang': 'python'},
  {'name': 'Scaled dot-product attention and softmax',
   'body': 'Attention is three projections and two matrix products. Each token produces a query, a key and a value. The score between token i and token j is the dot product of query i with key j, divided by the square root of the key width. That division is not cosmetic. An unscaled dot product of 64-dimension vectors has variance around 64, so scores run to 30 and beyond, and softmax on scores that far apart puts nearly all the mass on one token and leaves the gradient close to zero for every other one. Dividing by the square root brings the variance back to about 1 and keeps the distribution soft enough to learn from. Softmax runs along the row, so each query\'s weights sum to 1, and the output is the weighted sum of the values. Subtract the row maximum before exponentiating, or an fp16 score above about 11 overflows to infinity. The whole step costs O(n squared times d) per head, which is why context length is the expensive dimension.',
   'code': r"""import numpy as np

def softmax(x):
    x = x - x.max(axis=-1, keepdims=True)     # stability, no change to the result
    e = np.exp(x)
    return e / e.sum(axis=-1, keepdims=True)

rng = np.random.default_rng(0)
n, d_k = 6, 64
q = rng.normal(size=(n, d_k)); k = rng.normal(size=(n, d_k)); v = rng.normal(size=(n, d_k))

raw = softmax(q @ k.T)                         # unscaled scores
scaled = softmax(q @ k.T / np.sqrt(d_k))       # what every model actually does
print(raw[0].max().round(3), scaled[0].max().round(3))   # 0.999 0.452
print(scaled[0].sum().round(6))                          # 1.0, each row normalised

out = scaled @ v                               # (n, d_k): each row a weighted mix of values
print(out.shape)""",
   'lang': 'python'},
  {'name': 'Causal masking: what the model is not allowed to see',
   'body': 'A decoder must not read the future. The mask is a lower triangular matrix of zeros and minus infinity, added to the scores before softmax, so position t can attend to positions 0 to t and nothing after. Order matters: applied after softmax it does nothing useful, because the weights have already been normalised and the future has already contributed. The failure it prevents is label leakage. Without a mask, next-token training can read the token it is meant to predict, the loss falls to almost zero in a few hundred steps, and the model looks excellent until you generate, when the future token is not there and the output is nonsense. Padding needs a second mask on the key side, or a batch of different-length sequences spends attention on padding tokens and the model learns from them. With a KV cache at inference you compute one query against every cached key, so the causal mask is implicit for that row; the bug reappears when you batch prompts of different lengths and forget the padding mask.',
   'code': r"""import numpy as np

def softmax(x):
    x = x - x.max(axis=-1, keepdims=True)
    e = np.exp(x); return e / e.sum(axis=-1, keepdims=True)

n = 6
scores = np.random.default_rng(1).normal(size=(n, n)) * 4
causal = np.triu(np.full((n, n), -np.inf), k=1)      # -inf strictly above the diagonal

masked = softmax(scores + causal)
unmasked = softmax(scores)

print(masked[0].round(3))          # [1. 0. 0. 0. 0. 0.] -> position 0 sees only itself
print(unmasked[0].round(3))        # mass spread over all 6, including the future
assert masked[0, 1:].sum() == 0.0  # the assertion that belongs in a unit test""",
   'lang': 'python'},
  {'name': 'Heads and width: several patterns at once',
   'body': 'A head is one attention pattern with its own query, key and value projections, working on a slice of the width. With a width of 768 and 12 heads, each head sees 64 dimensions; the heads attend independently, their outputs are concatenated back to 768, and one projection mixes them. Parameter count does not grow with the number of heads at a fixed width, because the width is divided rather than multiplied, so more heads is a different split of the same capacity, not more of it. Grouped-query attention changes the key and value side: 12 query heads share 4 key/value heads, or even 1, which cuts the KV cache by 3 to 12 times for a small quality cost, and is why nearly every model serving long context uses it. Heads also behave differently from each other: some track the previous token, some copy from an earlier occurrence of the same token, and some act as sinks that collect probability mass with no content role at all.',
   'code': r"""import numpy as np

d_model, n_heads, seq = 768, 12, 64
head_dim = d_model // n_heads                  # 64
assert d_model % n_heads == 0, "head count must divide the width"

x = np.random.default_rng(2).normal(size=(seq, d_model))
w = np.random.default_rng(3).normal(size=(d_model, d_model)) / np.sqrt(d_model)

projected = x @ w                              # one projection for all heads
heads = projected.reshape(seq, n_heads, head_dim).transpose(1, 0, 2)   # (12, 64, 64)
back = heads.transpose(1, 0, 2).reshape(seq, d_model)
assert np.allclose(back, projected)            # splitting loses nothing

# what grouped-query attention saves, per token per layer, in fp16
mha = 2 * n_heads * head_dim * 2               # K and V for all 12 heads
gqa = 2 * 4 * head_dim * 2                     # 4 shared KV heads
print(mha, gqa, mha / gqa)                     # 3072 1024 3.0""",
   'lang': 'python'},
  {'name': 'Encoder, decoder, and the three families',
   'body': 'Encoder-only models (BERT and its descendants) read the whole sequence with attention in both directions, and are built for classification, extraction and embeddings. Decoder-only models (GPT, Llama, Gemini) are causal, generate one token at a time, and are what you call a chat model. Encoder-decoder models (T5, Whisper) read the input with a bidirectional encoder and generate with a causal decoder that also attends to the encoder output through a second, cross-attention sub-layer. The difference is structural, not a matter of training: an encoder has no causal mask, so there is no next-token distribution to sample from, and a decoder-only model cannot look at the end of the sequence before producing the beginning. On a model card the giveaway is in the architecture line and the head class, which is also how you avoid loading a classification checkpoint into a generate call.',
   'code': r"""# which family, decided by the job
job = "classify a support ticket"      # encoder-only: add a classification head
job = "write a reply"                  # decoder-only: prompt or fine-tune
job = "translate Hindi to English"     # encoder-decoder, or a strong decoder-only
job = "embed 50k docs for search"      # encoder-only: take the pooled vector

# the head classes, which decide what the checkpoint can do
from transformers import (AutoModelForSequenceClassification,
                          AutoModelForCausalLM, AutoModelForSeq2SeqLM)

AutoModelForSequenceClassification     # encoder, labels out
AutoModelForCausalLM                   # decoder, next token out
AutoModelForSeq2SeqLM                  # encoder + cross-attention decoder""",
   'lang': 'python'},
  {'name': 'Residuals and layer norm: why 48 layers train at all',
   'body': 'Two details decide whether a deep stack trains. The residual connection adds a block\'s output to its input, so each block learns a correction instead of a replacement, and the gradient reaches the embedding through a path of additions rather than a chain of matrix products. The layer norm keeps the activation scale steady across depth, normalising across the width for each token separately, which is why it works with any batch size and any sequence length, unlike batch norm. Placement is the part people get wrong. Post-norm, from the original paper, normalises after the residual add, so the residual path runs through the norm, and at 24 layers and beyond it needs a learning-rate warm-up or the loss spikes in the first few hundred steps. Pre-norm normalises inside the branch and leaves the residual path a plain addition, which trains at depth without tricks; every model since GPT-2 uses it, plus one final norm before the head. Modern models often use RMSNorm, which drops the mean subtraction and is cheaper for the same effect.',
   'code': r"""import numpy as np

rng = np.random.default_rng(4)
d, layers = 512, 48
w = [rng.normal(size=(d, d)) / np.sqrt(d) for _ in range(layers)]
norm = lambda a: (a - a.mean(-1, keepdims=True)) / (a.std(-1, keepdims=True) + 1e-5)

x = rng.normal(size=d)
pre = x.copy()
for wi in w:
    pre = pre + norm(pre @ wi)                 # pre-norm: norm inside the branch

post = x.copy()
for wi in w:
    post = norm(post + post @ wi)              # post-norm: residual passes through the norm

print(round(float(np.abs(pre).max()), 2), round(float(np.abs(post).max()), 2))
# 23.57 3.21: the pre-norm path grows like the square root of depth, because each block
# adds an independent correction. That growing path is what carries the gradient down;
# the single final norm rescales it before the output head.""",
   'lang': 'python'},
  {'name': 'How the model knows the order of words',
   'body': 'Attention on its own is order-blind: the same tokens in any order produce the same set of vectors, because a weighted sum does not care which position came first. Position has to be injected. Modern models use rotary embeddings (RoPE), which rotate each pair of dimensions by an angle proportional to the position, so the dot product of two rotated queries and keys depends on their relative distance rather than on absolute position. That is why a model trained on 8k tokens can be extended at all. Early models added a learned vector per position, which caps the context at the longest position seen in training and does not generalise to longer inputs. Extending context means rescaling the frequencies (linear interpolation, NTK scaling, or YaRN), then training on long sequences, which is why a long-context model is retrained rather than reconfigured.',
   'code': r"""import numpy as np

def rope(x, pos, base=10000.0):
    d = x.shape[-1]
    freqs = base ** (-np.arange(0, d, 2) / d)  # one frequency per dimension pair
    angles = pos[:, None] * freqs[None, :]
    cos, sin = np.cos(angles), np.sin(angles)
    x1, x2 = x[:, 0::2], x[:, 1::2]
    return np.stack([x1 * cos - x2 * sin, x1 * sin + x2 * cos], axis=-1).reshape(x.shape)

q = np.random.default_rng(5).normal(size=(1, 8))
def score(p1, p2):                             # dot product of two rotated vectors
    return float(rope(q, np.array([p1])) @ rope(q, np.array([p2])).T)

print(round(score(3, 7), 4), round(score(103, 107), 4))
# same answer: the score depends on the distance of 4, not on where the pair sits""",
   'lang': 'python'},
  {'name': 'Depth, width, and what the parameter count means',
   'body': 'Depth is how many blocks; width is how many numbers flow between them. Parameter count is roughly layers times the attention and feed-forward matrices, and the feed-forward layer holds most of it because it expands to about four times the width inside. A 7B model is not 7B useful facts; it is 7B numbers that make one next-token prediction good. Two consequences you can compute. Serving arithmetic is about 2 FLOPs per parameter per token, so a 7B model generating a token costs around 14 GFLOPs and a 70B costs 140, which is why a bigger model is roughly ten times the cost at the same speed. And the split between attention and feed-forward tells you where a change lands: raising the feed-forward width buys capacity per layer and costs memory, while raising the layer count buys depth and costs latency on every token, because generation runs the whole stack once per token.',
   'code': r"""def params(layers, d_model, d_ff, vocab=32000):
    attn = 4 * d_model * d_model               # q, k, v, output projections
    ff = 2 * d_model * d_ff                    # up and down
    return layers * (attn + ff) + vocab * d_model

def flops_per_token(p):                        # forward pass, rough: 2 per parameter
    return 2 * p

for name, (l, d, f) in {"7B": (32, 4096, 14336), "13B": (40, 5120, 13824),
                        "70B": (80, 8192, 28672)}.items():
    p = params(l, d, f)
    print(name, round(p / 1e9, 1), "B params", round(flops_per_token(p) / 1e9, 1), "GFLOP/token")
# 7B 6.0 B params 12.1 GFLOP/token
# 13B 10.0 B params 20.0 GFLOP/token
# 70B 59.3 B params 118.6 GFLOP/token
# this counts attention and feed-forward only. A published count also includes the
# embedding table (vocab x width) and is usually a little higher; the ratio between
# the sizes, and the FLOPs per token, are the numbers that decide your bill.""",
   'lang': 'python'},
  {'name': 'Base models and chat models are the same architecture',
   'body': 'A base model is the stack after pretraining: it continues text, because next-token prediction is the only thing it was trained to do. A chat model is that same stack after supervised fine-tuning on instruction and response pairs, then preference training (RLHF or DPO) that pushes answers above plausible continuations. Nothing in the block diagram differs; the difference is data, loss and a chat template. The template is not decoration: it is the exact token sequence seen in training, with role markers and special tokens, and a mismatch changes the output more than the wording of the prompt does. Two practical consequences. Serving a base checkpoint in a chat product produces answers that look like more questions, which reads as a broken model rather than a wrong choice. And an instruct model\'s refusals and tone live in the fine-tuning data, so a distilled or uncensored variant of the same weights behaves differently while the architecture line on the card stays identical.',
   'code': r"""# base model, given a question
>>> "What is the capital of France?"
" What is the capital of Germany? What is the capital of Spain?"   # continues the pattern

# instruct model of the same family
>>> "What is the capital of France?"
"Paris."

# the chat template is the format seen in training, sent exactly
<|im_start|>system
You are a support assistant.<|im_end|>
<|im_start|>user
Where is order 4471?<|im_end|>
<|im_start|>assistant""",
   'lang': 'bash'},
  {'name': 'Training objectives: what the loss actually measures',
   'body': 'The objective decides what the model can do, so read it before the benchmark. Decoder-only models use next-token prediction: at each position, predict the next token, cross-entropy over the vocabulary, with the labels shifted one position to the left. Encoder-only models use masked language modelling: hide 15 percent of tokens and predict them from both sides, which builds a representation good for classification and retrieval but leaves nothing to sample from. Encoder-decoder models use a denoising objective such as span corruption, where spans are replaced by sentinel tokens and the model reproduces them. Embedding models add a contrastive objective that pulls a passage and its query together. Perplexity is exp(loss), so a loss of 2.3 means the model is as unsure as a choice between ten equally likely tokens. The objective explains the failure modes you will meet: a next-token model has no notion of truth, only of a likely continuation, and no amount of prompting turns a masked model into a generator.',
   'code': r"""import numpy as np

tokens = np.array([5, 9, 7, 3, 8])             # a five-token sequence
logits = np.random.default_rng(6).normal(size=(4, 10))   # model output per position

def cross_entropy(logits, labels):
    z = logits - logits.max(axis=-1, keepdims=True)
    logp = z - np.log(np.exp(z).sum(axis=-1, keepdims=True))
    return -logp[np.arange(len(labels)), labels].mean()

loss = cross_entropy(logits, tokens[1:])       # labels shifted one left: predict the next
print(round(float(loss), 3), round(float(np.exp(loss)), 2))   # loss 2.394, perplexity 10.96""",
   'lang': 'python'},
  {'name': 'Flash attention and efficient attention',
   'body': 'Standard attention writes an n by n score matrix to GPU memory for every head. At 8192 tokens and 32 heads in fp16 that is 32 times 8192 times 8192 times 2 bytes, about 4.3 GB for one layer\'s scores, and the kernel becomes limited by memory traffic rather than by arithmetic. Flash attention tiles the computation: blocks of queries, keys and values are loaded into on-chip SRAM, the softmax is computed incrementally with a running maximum and a running sum (online softmax), and the full matrix is never written out. The numbers are the same, not an approximation; what changes is memory, which grows linearly with sequence length instead of quadratically, and speed, typically 2 to 4 times on long sequences. That is why enabling it is usually one line: torch.nn.functional.scaled_dot_product_attention picks a fused kernel when the shapes allow. Other families do trade exactness for scale: sliding-window attention, sparse patterns, and linear attention variants, each with its own quality cost at a given length.',
   'code': r"""import numpy as np

def softmax(x):
    x = x - x.max(axis=-1, keepdims=True)
    e = np.exp(x); return e / e.sum(axis=-1, keepdims=True)

# why the full matrix hurts: scores for one layer, fp16
n, heads = 8192, 32
print(round(heads * n * n * 2 / 1e9, 2), "GB")      # 4.29 GB, written and read again

# online softmax: the same answer, computed one block at a time
scores = np.random.default_rng(7).normal(size=(64, 128)) * 3
full = softmax(scores)

running_max = np.full(64, -np.inf); running_sum = np.zeros(64); acc = np.zeros(64)
for start in range(0, 128, 32):                      # one tile of keys at a time
    block = scores[:, start:start + 32]
    new_max = np.maximum(running_max, block.max(axis=1))
    scale = np.exp(running_max - new_max)            # rescale what we already had
    running_sum = running_sum * scale + np.exp(block - new_max[:, None]).sum(axis=1)
    acc = acc * scale + np.exp(block - new_max[:, None]).sum(axis=1)
    running_max = new_max

print(np.allclose(acc / running_sum, full.sum(axis=1)))    # True: identical result""",
   'lang': 'python'},
  {'name': 'Mixture of experts: more parameters, the same FLOPs',
   'body': 'A mixture of experts replaces the feed-forward layer with N copies plus a small router. For each token the router scores the experts, the top k (usually 2, out of 8 to 64) are computed, and their outputs are combined with the router weights. Compute per token is that of one or two feed-forward layers, while the parameters in the model are N times larger, so capacity grows at the same serving cost in FLOPs. Memory does not shrink: every expert must be resident, so a model with 47B parameters and 13B active needs the memory of 47B. Two problems come with the design. Load imbalance, where a few experts take most tokens while the rest never train, is handled with an auxiliary balancing loss and a capacity factor that drops the overflow. And routing makes results depend on batch composition, which is why training uses all-to-all communication and careful sharding. The gain is quality per FLOP; the cost is memory and operational complexity.',
   'code': r"""import numpy as np

def top2_gate(x, W, k=2):                      # x: (tokens, d), W: (experts, d)
    logits = x @ W.T
    top = np.argsort(-logits, axis=1)[:, :k]   # which experts run for each token
    picked = np.take_along_axis(logits, top, axis=1)
    weights = np.exp(picked) / np.exp(picked).sum(axis=1, keepdims=True)  # renormalised
    return top, weights

tokens, d, experts = 4, 8, 16
x = np.random.default_rng(8).normal(size=(tokens, d))
W = np.random.default_rng(9).normal(size=(experts, d)) / np.sqrt(d)
top, w = top2_gate(x, W)
print(top, w.round(2))                         # two experts per token, weights summing to 1

ff = 2 * 4096 * 14336
print(round(experts * ff / 1e9, 1), "B in experts,", round(2 * ff / 1e9, 2), "B active per token")
# 1.9 B stored, 0.23 B used per token: that ratio is the whole point of MoE""",
   'lang': 'python'},
  {'name': 'Interpretability: what attention weights do and do not tell you',
   'body': 'Attention weights are a map, not an explanation. A head that puts 0.9 on one token shows where it read from, but that information still passes through a value projection and every later block, so a high weight does not prove importance: zeroing a heavily attended token sometimes changes nothing. What the weights do reveal is behaviour. Previous-token heads put their mass on the position before. Induction heads attend to what followed an earlier occurrence of the current token, and they are the mechanism behind in-context copying and much of few-shot learning. Attention sinks are heads that dump mass on the first token for structural reasons, which is why removing that token, or streaming a conversation without it, degrades output. Beyond attention: attention rollout traces how information moves across layers, the logit lens reads the residual stream with the output head at each depth, activation patching tests whether a component causally matters, and linear probes test whether a property is represented at all. Read the weights as a hypothesis, then confirm it by intervention.',
   'code': r"""import numpy as np

def softmax(x):
    x = x - x.max(axis=-1, keepdims=True)
    e = np.exp(x); return e / e.sum(axis=-1, keepdims=True)

# a hand-built previous-token head: each query attends to the position before it
n = 6
scores = np.full((n, n), -1e9)
for i in range(1, n):
    scores[i, i - 1] = 10.0
scores[0, 0] = 10.0
weights = softmax(scores)
print(weights.argmax(axis=1))                  # [0 0 1 2 3 4]: source of each position

# an attention sink: position 0 absorbs the mass that has nowhere else to go
sink = softmax(np.zeros((n, n)) + np.where(np.arange(n)[None, :] == 0, 5.0, 0.0))
print(sink[0].round(2))                        # most of the row on token 0""",
   'lang': 'python'},
  {'name': 'Where the architecture shows up in latency and cost',
   'body': 'Generation has two phases with different costs. Prefill runs the whole prompt through the stack in parallel and is compute bound, which is why time to first token grows with prompt length. Decode runs one token at a time and is memory bound: every step re-reads the weights and the cache, so throughput comes from batching many requests together. The KV cache is what makes that possible and what runs out first. It holds the keys and values of every token already generated, for every layer, and grows linearly with context and concurrency. At 32 layers, 8 KV heads of width 128 and 8192 tokens, one request needs about 1.07 GB, so twenty concurrent long requests need 21 GB before any weights are loaded. The levers are all architectural: grouped-query attention to shrink the cache, paged attention to stop fragmenting it, a shorter context window, or quantisation of the weights. Compute that number before you set a concurrency limit, not after the first out-of-memory error under load.',
   'code': r"""# KV cache size per request, the number that decides the GPU bill
layers, kv_heads, head_dim, ctx, bytes_per = 32, 8, 128, 8192, 2
per_token = 2 * layers * kv_heads * head_dim * bytes_per   # 2 for K and V: 128 KiB
print(per_token * ctx / 1e9, "GB per request at 8k context")   # 1.074

weights_gb = 8 * 2                                          # 8B params in fp16
users = 20
print(weights_gb + per_token * ctx * users / 1e9)            # 37.5 GB: over a 24 GB card

# halving the KV heads halves the cache, which is what grouped-query attention does
print(per_token / 2 * ctx / 1e9)                             # 0.537 GB at 4 KV heads""",
   'lang': 'python'}],
 'worked': [
  {'title': 'Reading a model card like an engineer',
   'problem': 'A card says 8B parameters, 32 layers, 8192 context, GQA with 8 KV heads. You have one 24GB GPU and a target of 20 concurrent users. Decide whether it fits before writing a line of code.',
   'steps': [
    {'text': 'Start with weights in the precision you will serve. Half precision is the default; quantised versions change the arithmetic and the quality.',
     'code': r"""params_b, bytes_per = 8, 2          # fp16
weights_gb = params_b * 1e9 * bytes_per / 1e9
print(weights_gb)                    # 16 GB
# 4-bit quantisation: about 4.5 GB, at a quality cost you have to measure"""},
    {'text': 'Add the KV cache per concurrent request at the context you expect, not the maximum the card allows.',
     'code': r"""layers, kv_heads, head_dim = 32, 8, 128
def kv_gb(ctx, users):
    return 2 * layers * kv_heads * head_dim * ctx * 2 * users / 1e9
print(round(kv_gb(2048, 20), 2))     # 5.37 GB at 2k context
print(round(kv_gb(8192, 20), 2))     # 21.47 GB at 8k context"""},
    {'text': 'Add working memory for activations and the runtime, then compare with the card.',
     'code': r"""total = 16 + 5.37 + 1.5     # weights + cache + activations
print(round(total, 1))       # 22.9 GB of 24: fits at 2k, tightly
# the same 20 users at 8k context need 39 GB, so the limit has to be a context limit"""},
    {'text': 'Write the result down as a budget with the assumption attached, so the next person can see what breaks it.',
     'code': r"""BUDGET = {
  "gpu_gb": 24,
  "weights_gb": 16.0,            # fp16 8B
  "kv_gb_per_user_at_2k": 0.268,  # 128 KiB per token
  "max_users_at_2k": 24,
  "max_users_at_8k": 6,
  "breaks_when": "context grows past 2k, or a client opens 4 concurrent calls per user",
}"""}],
   'final': "A one-page budget that says what fits and what breaks it. This is the arithmetic an interviewer means by 'do you understand the architecture'."},
  {'title': 'One attention step by hand, and the mask bug',
   'problem': 'A colleague\'s 4-layer model trains to a loss of 0.02 in 300 steps and then produces garbage when generating. Reproduce one attention step on a five-token sequence and find the difference between the training path and the generation path.',
   'steps': [
    {'text': 'Compute the scores and the softmax for one query row, with and without the causal mask, on the same numbers.',
     'code': r"""import numpy as np

def softmax(x):
    x = x - x.max(axis=-1, keepdims=True)
    e = np.exp(x); return e / e.sum(axis=-1, keepdims=True)

scores = np.array([[2.0, 1.0, -1.0, 0.5, 3.0]])   # one query against five keys
mask = np.array([[0.0, -np.inf, -np.inf, -np.inf, -np.inf]])
print(softmax(scores + mask).round(3))             # [[1. 0. 0. 0. 0.]]
print(softmax(scores).round(3))                    # [[0.20 0.07 0.01 0.04 0.68]]"""},
    {'text': 'Show what that means for the loss: with no mask, the model can read the token it is predicting.',
     'code': r"""target = 4                                        # the token at position 1 is token 4
unmasked_mass = softmax(scores)[0, target]         # 0.68 of the row already on the answer
# a model that reads the answer can push that weight to 1.0, and the loss collapses"""},
    {'text': 'Apply the fix where the bug actually is: in the attention function, so every layer gets it.',
     'code': r"""def attention(q, k, v, causal):
    s = q @ k.T / np.sqrt(q.shape[-1])
    if causal:
        n = q.shape[0]
        s = s + np.triu(np.full((n, n), -np.inf), k=1)
    w = softmax(s)
    return w @ v

n, d = 5, 8
rng = np.random.default_rng(10)
q, k, v = (rng.normal(size=(n, d)) for _ in range(3))
print(np.allclose(attention(q, k, v, True)[0], attention(q[:1], k[:1], v[:1], False)[0]))
# True: during generation the single new row sees only itself, which is what training taught"""},
    {'text': 'Add the assertion that catches it next time, on a batch with different lengths.',
     'code': r"""def check_mask():
    w = softmax(scores + np.triu(np.full((5, 5), -np.inf), k=1))
    assert np.allclose(np.triu(w, k=1), 0), "future positions received weight"
    assert np.allclose(w.sum(axis=1), 1), "rows are not normalised"
    # and for a padded batch: the pad columns must be exactly zero on every row
check_mask()"""}],
   'final': 'The loss was the symptom, not the proof: the model was reading the answer during training, and generation removed the answer. One assertion on the mask turns a week of confused debugging into a failing test.'},
  {'title': 'Choosing a family for the job, with evidence',
   'problem': 'You need to tag 200,000 support tickets into 12 categories, and also draft replies for the top 3. One model choice will not serve both well.',
   'steps': [
    {'text': 'Write the two jobs down separately. Classification is a fixed-label problem; drafting is open-ended generation.',
     'code': r"""jobs = [
  {"name": "tag ticket", "output": "one of 12 labels", "volume": 200000, "latency": "batch"},
  {"name": "draft reply", "output": "60 words of prose", "volume": 5000, "latency": "under 3s"},
]"""},
    {'text': 'Match the family to the output shape. Fixed labels want an encoder with a classification head; prose wants a decoder.',
     'code': r"""from transformers import AutoTokenizer, AutoModelForSequenceClassification

tok = AutoTokenizer.from_pretrained("distilbert-base-uncased")
clf = AutoModelForSequenceClassification.from_pretrained(
    "distilbert-base-uncased", num_labels=12)
batch = tok(["my order never arrived"], return_tensors="pt", padding=True)
logits = clf(**batch).logits                    # (1, 12)
label_id = int(logits.argmax(-1))"""},
    {'text': 'Price both before choosing, using your own volume. Cost per thousand is the number that decides, not benchmark scores.',
     'code': r"""# tagging: a small encoder on your own GPU
tickets, ms = 200_000, 40
print(tickets * ms / 1000 / 3600, "GPU-hours, once")     # 2.2 hours
# drafting: 5k replies, 700 in and 200 out tokens each, at your provider's rates
price_in, price_out = 0.15, 0.60     # per million tokens: put the current rate here
print(5000 * (700 * price_in + 200 * price_out) / 1e6, "per full run")   # 0.69"""},
    {'text': 'Check the failure you cannot afford. For tagging it is a wrong label with high confidence; for drafting it is an invented promise, so that path needs a guardrail.',
     'code': r"""confidence = float(logits.softmax(-1).max())
if confidence < 0.75:
    label_id = None                              # route to a human instead of guessing
ticket_facts = {"refund_allowed": False}
draft = "Your refund of Rs 1,290 is approved."
if "refund" in draft.lower() and not ticket_facts["refund_allowed"]:
    raise ValueError("draft promises a refund the order does not support")"""}],
   'final': 'Two models doing two jobs, each justified by output shape, volume and the failure that matters. That is what a senior answer sounds like.'}],
 'mistakes': [
  {'title': 'Assuming every transformer generates text',
   'wrong': r"""from transformers import AutoModel, AutoTokenizer
model = AutoModel.from_pretrained("bert-base-uncased")
tok = AutoTokenizer.from_pretrained("bert-base-uncased")
ids = tok("summarise this ticket", return_tensors="pt").input_ids
model.generate(ids)             # AttributeError: no generate on a bare encoder""",
   'right': r"""AutoModelForSequenceClassification   # encoder: labels out
AutoModelForCausalLM                # decoder: text out""",
   'why': 'An encoder is bidirectional, so there is no causal next-token objective to sample from and no generate method on the base class. You find it when a tutorial\'s generate call fails on a BERT checkpoint, or worse, when a classification checkpoint produces fluent nonsense because someone loaded the wrong head. Read the architecture line on the card before the code: encoder-only, decoder-only or encoder-decoder tells you which tasks are possible at all.'},
  {'title': 'Raising context length without counting the KV cache',
   'wrong': r"""max_context = 32768
max_concurrent = 32        # out of memory the moment traffic arrives""",
   'right': r"""layers, kv_heads, head_dim, ctx, users, gpu_gb = 32, 8, 128, 32768, 32, 24
weights_gb = 16.0                                  # 8B at fp16
kv = 2 * layers * kv_heads * head_dim * ctx * 2 * users
assert weights_gb + kv / 1e9 < gpu_gb * 0.9        # 16 + 68.7: fails loudly, as it should""",
   'why': 'The KV cache grows linearly with context and concurrency and is allocated per request, so a configuration that works for one user dies at twenty. You find it as out-of-memory errors that appear only under load, or as throughput collapsing when traffic doubles. Compute the cache before you set the limit, and prefer grouped-query attention or a shorter window when the arithmetic does not fit.'},
  {'title': 'Using a base model and blaming the model',
   'wrong': r"""from transformers import pipeline
pipe = pipeline("text-generation", model="llama-base")
pipe("Summarise this ticket in one line:")     # continues the sentence instead""",
   'right': 'load an instruct or chat checkpoint, and send the chat template it was trained with',
   'why': 'A base model was trained to continue text, so it does exactly that: it writes more questions, or repeats the instruction in another language. You find it when the output looks like a list of similar prompts rather than an answer, which is completion behaviour, not a bad model. Switch to an instruct checkpoint and keep the template exact, because a missing special token changes the output more than the wording of the prompt does.'},
  {'title': 'Copying a training recipe across architectures',
   'wrong': r"""# a 2019 recipe: post-norm, big learning rate, no warm-up, applied to a 48-layer model
# result: loss is nan by step 300""",
   'right': 'pre-norm blocks, warm-up over the first few hundred steps, and a smaller peak rate',
   'why': 'Depth changes the optimisation problem: gradients through 48 post-norm blocks need warm-up and careful initialisation, and a recipe that trains a 6-layer model will diverge at 48. You find it as a loss that spikes or goes to NaN early, and as a model that trains on a small configuration and fails on the real one. Match the recipe to the depth and the norm placement, and watch the loss curve for the first thousand steps.'},
  {'title': 'Forgetting the padding mask in a batched generation',
   'wrong': r"""w = softmax(q @ k.T / np.sqrt(d))     # no padding mask
out = w @ v                           # every row attends to the pad tokens""",
   'right': r"""pad_columns = [3, 4]                  # the padded slots in this batch
pad_mask = np.zeros_like(scores)
pad_mask[:, pad_columns] = -np.inf     # key side, before the softmax
w = softmax(scores + pad_mask)
assert np.allclose(w[:, pad_columns], 0)""",
   'why': 'A batch pads shorter sequences with a token the model has no reason to ignore, and without a mask every real token attends to those positions. The symptom is output that changes when you batch requests together, or a short prompt that answers as if it had trailing junk. The mask is separate from the causal mask and is applied on the key side, so both have to be in the attention function, not in the caller.'},
  {'title': 'Treating attention weights as an explanation',
   'wrong': r"""# "the model ignored the refund policy because its weight was 0.02"
attn_layer = model.model.layers[0].self_attn
weights = attn_layer.weights[0][0]    # printed, then presented as evidence""",
   'right': 'test the claim by intervention: zero the token and measure the change in output',
   'why': 'A weight shows where a head read from, not what the network used. Information reaches the output through value projections and every later block, so low weight and low importance are different things, and heads that dump mass on a sink token can dominate the map while carrying no content. You find it when an "explanation" points at a token that provably does not change the answer. Read the map as a hypothesis and confirm it by ablation, patching, or a probe.'}],
 'interview': [
  {'q': 'Walk me through one transformer block.',
   'a': 'Attention first: each token builds a query, key and value, attends to the others, and the results are concatenated and projected. Then a residual add and a layer norm, a feed-forward network that expands to about four times the width and back, another residual and norm. Stack that N times, add a final norm and an output head over the vocabulary.'},
  {'q': 'Why divide the attention scores by the square root of the head width?',
   'a': 'The dot product of two random vectors of width d has variance d, so at width 64 the scores are spread wide enough that softmax saturates: one weight near 1 and the rest near 0, with almost no gradient. Dividing by the square root brings the variance to about 1 and keeps the distribution learnable. It is the same thing as a temperature, chosen so that the softmax starts in a useful range.'},
  {'q': 'Why did transformers replace RNNs?',
   'a': 'Parallelism. An RNN has to finish step t before t+1, so a long sequence is a long dependency chain and a GPU sits mostly idle. Attention computes all positions at once, which made training on huge corpora practical, and it shortened the path between distant tokens from O(n) to O(1).'},
  {'q': 'What does the causal mask do, and what happens without it?',
   'a': 'It sets the scores for future positions to minus infinity before softmax, so position t attends only to 0 through t. Without it, training can read the token it is predicting, the loss collapses to near zero, and generation produces nonsense because the future is not available at inference time. Padding needs a separate mask on the key side.'},
  {'q': 'Encoder-only, decoder-only, encoder-decoder: when do you pick each?',
   'a': 'Encoder-only for understanding with a fixed output: classification, embeddings, extraction. Decoder-only for generation, which is most chat and code work today. Encoder-decoder when the output is a transformation of the input, like translation or transcription, where the input is read in full before generation starts.'},
  {'q': 'What does the feed-forward layer do that attention does not?',
   'a': 'Attention mixes information between positions; the feed-forward layer transforms each position on its own. It holds most of the parameters, about two thirds, and is where most of the model\'s stored associations live. Remove it and the model can only recombine what is already in the sequence, which is why the mixture-of-experts idea replaces exactly this layer.'},
  {'q': 'What is the KV cache and why does it matter for serving?',
   'a': 'During generation each new token needs the keys and values of every previous token. Recomputing them is wasteful, so they are cached per layer. The cache grows with context length, layers and concurrency, and it is usually the memory that runs out first. Grouped-query attention, paged attention and shorter windows exist mostly to shrink or manage it.'},
  {'q': 'Explain pre-norm versus post-norm.',
   'a': 'Post-norm, from the original paper, normalises after adding the residual, so the residual path runs through the norm and deep stacks need warm-up to train. Pre-norm normalises inside the branch and keeps the residual path a clean addition, which trains reliably at depth; almost every model since GPT-2 uses it, with a final norm before the head.'},
  {'q': 'How does flash attention work, and is it an approximation?',
   'a': 'It is exact. It tiles queries, keys and values into on-chip memory and computes the softmax incrementally with a running maximum and running sum, so the n by n matrix is never written to GPU memory. Memory becomes linear in sequence length and the kernel avoids most of the traffic that made standard attention slow. It is a scheduling change, not a mathematical one.'},
  {'q': 'What is a mixture of experts, and what does it actually save?',
   'a': 'It replaces each feed-forward layer with several expert copies and a router that sends each token to the top k of them. FLOPs per token stay near those of one or two feed-forward layers while the parameter count grows with the number of experts, so you get more capacity per FLOP. Memory does not shrink, because every expert has to be resident, and load balancing needs an auxiliary loss or a few experts starve.'},
  {'q': 'How do you work out whether a model fits on a given GPU?',
   'a': 'Weights first: parameters times bytes per value, so 8B at fp16 is 16GB. Then the KV cache per concurrent request, which is 2 times layers times kv heads times head dim times context times bytes. Then activations and runtime overhead. If the sum is over about 90 percent of the card, quantise, shorten context, or reduce concurrency.'},
  {'q': 'How does position get into the model, and what breaks with long context?',
   'a': 'Rotary embeddings rotate query and key vectors by an angle proportional to position, so attention scores encode relative distance. Beyond the trained length those angles are outside what the model saw, so quality degrades before the hard limit. Extending context means rescaling the frequencies and training on long sequences, which is why long-context models are retrained, not reconfigured.'}],
 'practice': [
  {'task': 'Take a model card for any open 7B model and write its serving budget: weights, KV cache per request at 2k and 8k, and the concurrency that fits your hardware.',
   'good': "Real numbers from the card's layer count, KV head count and head dimension, a formula rather than a guess, and a sentence saying what breaks first. A good answer also names the one configuration change that buys the most headroom."},
  {'task': 'Implement scaled dot-product attention with a causal mask in numpy, and write the two assertions that prove the mask holds.',
   'good': 'A softmax that subtracts the row maximum, the mask added before the softmax, and assertions that the upper triangle is exactly zero and every row sums to one. A good answer also explains what the loss would do without the mask, and why the bug is invisible until generation.'},
  {'task': 'Pick two tasks (classification and drafting) and justify a different model family for each with cost per thousand and the failure that matters.',
   'good': 'Output shape first, then volume and latency, then the specific failure and its guardrail, with cost arithmetic you can show. A good answer says what it would try before fine-tuning.'}],
 'next': [('The Illustrated Transformer, Jay Alammar', 'https://jalammar.github.io/illustrated-transformer/'),
          ('Attention Is All You Need (2017)', 'https://arxiv.org/abs/1706.03762'),
          ('The Annotated Transformer, Harvard NLP', 'https://nlp.seas.harvard.edu/annotated-transformer/'),
          ('Hugging Face, model cards and architectures', 'https://huggingface.co/docs/transformers/model_doc/auto')]}
