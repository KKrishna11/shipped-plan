# -*- coding: utf-8 -*-
PAGE = {'title': 'Neural networks and backpropagation', 'standfirst': 'A network is matrix multiplication with a non-linearity, and training is a gradient walked downhill. Learn the backward pass once and every framework becomes readable.', 'what': {'plain': 'A neural network stacks layers, each a matrix multiply plus a non-linear activation, and learns by nudging every weight in the direction that lowers the loss. Backpropagation is how those directions are computed: the chain rule, applied backwards from the loss.', 'picture': 'A 3-layer network classifies a support ticket from 512 numbers to 12 categories. Forward, it is three matrix multiplies; backward, one gradient per weight; then the optimiser moves every weight a small step, a few thousand times, until the loss stops falling.', 'aside': 'You will debug shape mismatches, dead activations and learning rates far more often than you will invent an architecture. All three are visible in the first hundred steps.'}, 'why': {'problem': 'Without the backward pass, a network is a pile of random numbers. With it, you get a gradient for every parameter, and gradient descent turns that into learning. The failure modes are all about that gradient: too small, too large, or pointing somewhere useless.', 'before': 'Before backpropagation was popularised in 1986, networks were limited to what could be hand-derived. The chain rule applied backwards made any depth trainable, and modern frameworks made it automatic, which is why the maths is worth knowing even though you will never write it by hand.', 'aside': 'The 2012 ImageNet result was not a new algorithm: it was the same backprop, on GPUs, with enough data and a better activation. Scale changed what was possible.'}, 'concepts': [{'name': 'A layer is a matrix multiply', 'body': 'A dense layer takes a vector and produces another by multiplying by a weight matrix and adding a bias. Stacking them is composition, and the shapes tell you everything: an input of 512 and an output of 12 needs a 12 by 512 matrix.', 'code': 'import torch, torch.nn as nn\n\nlayer = nn.Linear(512, 12)          # weight: (12, 512), bias: (12,)\nx = torch.randn(32, 512)            # batch of 32\nprint(layer(x).shape)               # torch.Size([32, 12])\n\nprint(sum(p.numel() for p in layer.parameters()))   # 12*512 + 12 = 6156'}, {'name': 'Non-linearity: why activations exist', 'body': 'Two stacked linear layers are still one linear layer, so without an activation between them depth buys nothing. ReLU is the default because it is cheap and does not saturate for positive values; its weakness is that a unit can die and stay dead.', 'code': '# without activation: depth collapses\nnet_linear = nn.Sequential(nn.Linear(10, 10), nn.Linear(10, 10))\n# mathematically equivalent to a single linear map\n\nnet = nn.Sequential(nn.Linear(10, 64), nn.ReLU(), nn.Linear(64, 1))\n\n# a dead ReLU: gradient is exactly zero forever for that unit\n# check after training: (activations == 0).float().mean() per layer'}, {'name': 'Loss: the number you are minimising', 'body': 'The loss defines the problem, not the model. Cross-entropy for classification, mean squared error for regression, and a custom loss when the cost of errors is asymmetric. Choosing it wrongly produces a model that is good at something you did not ask for.', 'code': 'cls_loss = nn.CrossEntropyLoss()                 # expects raw logits, not softmax\nreg_loss = nn.MSELoss()\nweighted = nn.CrossEntropyLoss(weight=torch.tensor([1.0, 8.0]))   # rare class matters more\n\nlogits = model(x)                                  # (batch, classes)\nloss = cls_loss(logits, y)                         # scalar'}, {'name': 'The backward pass, in one paragraph and four lines', 'body': 'Backprop computes the derivative of the loss with respect to every weight by applying the chain rule from the output backwards. The gradient points uphill, so training steps in the opposite direction, scaled by the learning rate.', 'code': 'loss.backward()                       # fills .grad on every parameter\n\nfor p in model.parameters():\n    p.data -= lr * p.grad             # what optimiser.step() does\n    p.grad.zero_()                    # what optimiser.zero_grad() does\n\n# PyTorch accumulates gradients, so forgetting zero_grad doubles them each step\n# and the loss diverges in a way that looks like a learning rate problem'}, {'name': 'Optimisers: SGD, momentum, Adam', 'body': "Plain SGD steps along the gradient, momentum keeps a running direction so it crosses flat regions, and Adam scales each parameter's step by its recent gradient magnitudes. Adam is the default for a reason, but SGD with momentum sometimes generalises better on vision tasks.", 'code': 'opt = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=0.01)\n# or: torch.optim.SGD(model.parameters(), lr=0.1, momentum=0.9)\n\nfor epoch in range(10):\n    for xb, yb in loader:\n        opt.zero_grad()\n        loss = loss_fn(model(xb), yb)\n        loss.backward()\n        opt.step()'}, {'name': 'Initialisation and the vanishing gradient', 'body': 'If weights start too small, gradients shrink layer by layer until the early layers stop learning; too large and they explode. Modern initialisers keep the variance roughly constant through depth, and residual connections give gradients a short path home.', 'code': '# default init is usually fine; when writing your own:\nnn.init.kaiming_normal_(layer.weight, nonlinearity="relu")   # for ReLU nets\nnn.init.xavier_uniform_(layer.weight)                        # for tanh nets\n\n# symptom of vanishing: early layers\' weights barely change while later ones move\nfor name, p in model.named_parameters():\n    print(name, p.grad.norm().item())     # compare first layer to last'}, {'name': 'Learning rate, batch size and what to watch', 'body': 'The learning rate is the one hyperparameter that decides whether training works at all: too high and the loss oscillates or diverges, too low and it crawls. Batch size trades noise for throughput, and the first hundred steps tell you which regime you are in.', 'code': '# the diagnostic every practitioner runs first\nfor lr in (1e-4, 3e-4, 1e-3, 3e-3):\n    losses = train_steps(lr, steps=100)\n    print(lr, losses[0], losses[-1])      # diverging, flat, or falling\n\n# batch 32 with lr 3e-4 is a sane default; scale lr roughly with batch size'}, {'name': 'Underfitting, overfitting, or a broken pipeline', 'body': 'A loss that never falls is a bug before it is a modelling problem: wrong labels, wrong shapes, a missing activation, gradients not applied. Once it falls, the train/validation gap tells you whether to regularise or to make the model bigger.', 'code': '# 1. can it overfit 100 examples? if not, the pipeline is broken\nsmall = torch.utils.data.Subset(train_ds, range(100))\ntrain_to_zero(model, small)               # loss should approach 0\n\n# 2. then the gap: train 0.02, val 0.31 -> overfitting -> dropout, weight decay, more data\n# 3. both high -> underfitting -> bigger model, longer training, better features'}], 'worked': [{'title': 'A classifier from scratch, then the same thing in PyTorch', 'problem': 'You want to see backprop once, by hand, on a problem small enough to check. Then the framework stops being magic.', 'steps': [{'text': 'Build a tiny two-layer network with numpy, forward pass only, and confirm the shapes.', 'code': 'W1, b1 = np.random.randn(4, 3) * 0.1, np.zeros(4)\nW2, b2 = np.random.randn(3, 4) * 0.1, np.zeros(3)\nh = np.maximum(0, X @ W1.T + b1)      # (n, 4)\nlogits = h @ W2.T + b2                # (n, 3)'}, {'text': 'Write the loss and its gradient by hand: softmax plus cross-entropy has a famously simple derivative.', 'code': 'probs = np.exp(logits) / np.exp(logits).sum(1, keepdims=True)\nloss = -np.log(probs[np.arange(n), y]).mean()\ndlogits = probs.copy(); dlogits[np.arange(n), y] -= 1; dlogits /= n   # (n, 3)'}, {'text': 'Propagate backwards with the chain rule: two matrix multiplies and a ReLU mask.', 'code': 'dW2 = dlogits.T @ h; db2 = dlogits.sum(0)\ndh = dlogits @ W2; dh[h <= 0] = 0      # ReLU mask\ndW1 = dh.T @ X; db1 = dh.sum(0)'}, {'text': "Step the parameters and watch the loss fall, then check the same numbers against PyTorch's autograd.", 'code': 'for p, g in ((W1, dW1), (b1, db1), (W2, dW2), (b2, db2)):\n    p -= lr * g\n\n# torch.autograd.gradcheck on the same computation should agree to ~1e-6'}], 'final': 'You have written backprop once, and you know why zero_grad exists, why ReLU has a mask, and why the softmax derivative is that simple.'}, {'title': 'Diagnosing a network that will not train', 'problem': "A model's loss stays at 2.3, the same as random guessing on 10 classes. You have an hour and no intuition about where to look.", 'steps': [{'text': 'Check the boring things first: labels aligned with inputs, the right number of classes, logits not softmax going into cross-entropy.', 'code': 'print(logits.shape, y.max(), logits[0])   # (32, 10) 9 tensor([ 0.10, -0.42, 2.13 ])\n# passing softmax output into CrossEntropyLoss is a classic: loss stuck at ~2.3'}, {'text': 'Overfit ten examples on purpose. If the loss does not go to near zero, the pipeline is broken, not the model.', 'code': 'tiny = torch.utils.data.Subset(train_ds, range(10))\n# 200 steps, no augmentation, no dropout -> loss should reach < 0.01'}, {'text': 'Check the gradient magnitudes per layer: all tiny means vanishing, exploding means the loss spikes or goes NaN.', 'code': 'for name, p in model.named_parameters():\n    if p.grad is not None: print(name, round(p.grad.norm().item(), 6))'}, {'text': 'Sweep the learning rate over four values for a hundred steps each, and look at the shape of the curve.', 'code': '# 1e-4: falls slowly; 3e-4: falls; 1e-3: oscillates; 3e-3: diverges'}, {'text': 'Only then change the architecture, because by now you know whether the problem is data, gradients or capacity.', 'code': '# the fix was a missing activation between two linear layers'}], 'final': 'A diagnosis rather than a guess: shapes, then a ten-example overfit, then gradients, then learning rate, and architecture last.'}, {'title': 'A small network that predicts delivery time', 'problem': 'A logistics team wants an ETA for orders. You have distance, pincode features, time of day and historical durations. A linear model gets you a baseline; can a network beat it enough to matter?', 'steps': [{'text': 'Build the baseline first, with the same split and metric, so the network has something to beat.', 'code': 'ridge = Ridge().fit(X_train, y_train)      # MAE 14.2 minutes'}, {'text': 'Standardise features and encode categoricals properly, because a network is sensitive to scale.', 'code': 'scaler = StandardScaler().fit(X_train_num)\n# time of day as sin/cos rather than a raw hour, so 23:00 and 00:00 are adjacent'}, {'text': 'Train a small MLP with early stopping on a validation split, watching the gap.', 'code': 'nn.Sequential(nn.Linear(d, 64), nn.ReLU(), nn.Dropout(0.1), nn.Linear(64, 1))\n# MAE 12.8 minutes -> 1.4 minutes better than ridge'}, {'text': 'Check the errors by segment: the aggregate gain can hide a regression on the group that matters.', 'code': '# better on long distances, worse on same-day orders -> keep the ridge for those'}, {'text': 'Decide whether 1.4 minutes is worth a second model in production, and say so in numbers.', 'code': '# 1.4 min x 8,000 orders/day -> the decision, not the metric'}], 'final': 'A network that earns its place with a measured gain over a baseline, plus a segment where it loses, handled by keeping both models.'}], 'mistakes': [{'title': 'Forgetting zero_grad', 'wrong': 'for xb, yb in loader:\n    loss = loss_fn(model(xb), yb)\n    loss.backward()\n    opt.step()', 'right': 'opt.zero_grad() at the top of each step', 'why': "PyTorch accumulates gradients into .grad, so without zeroing, each step uses the sum of every previous step's gradient and the effective learning rate grows without bound. You find it as a loss that falls and then explodes, or weights that jump to NaN after a few hundred steps, which looks exactly like a learning rate problem. Zero the gradients at the start of the step and it disappears."}, {'title': 'Softmax before cross-entropy', 'wrong': 'probs = softmax(logits)\nloss = nn.CrossEntropyLoss()(probs, y)', 'right': 'loss = nn.CrossEntropyLoss()(logits, y)   # raw logits', 'why': 'CrossEntropyLoss applies log-softmax internally, so pre-softmaxing squashes the logits and shrinks the gradient. You find it as a loss that plateaus at the value of random guessing (about 2.3 for ten classes) and never improves, no matter the learning rate. Pass raw logits and the same model starts learning immediately.'}, {'title': 'Judging a model by training loss', 'wrong': 'print(loss.item())   # 0.01, so it is working', 'right': 'training loss next to validation loss, on a held-out split, every epoch', 'why': 'Training loss measures memorisation, and a network with enough parameters can drive it to zero on pure noise. You find it when validation loss rises while training loss falls, which is overfitting, or when both are flat, which is a broken pipeline. Always plot the two curves together, and keep the checkpoint with the best validation loss rather than the last.'}, {'title': 'Tuning the architecture before the data pipeline', 'wrong': '# three days of layer counts and attention blocks, loss still 2.3', 'right': 'overfit ten examples first; if that fails, the bug is in the data or the gradients', 'why': 'A network that cannot memorise ten examples has a pipeline bug: misaligned labels, wrong shapes, a missing activation, or gradients not applied. You find it by overfitting a tiny subset on purpose, which takes two minutes and rules out most of the search space. Architecture changes after that are a real experiment; before it, they are guessing.'}], 'interview': [{'q': 'Explain backpropagation in a minute.', 'a': 'The forward pass computes the output and the loss. The backward pass applies the chain rule from the loss backwards, computing the derivative of the loss with respect to each weight, which is what the gradient is. The optimiser then moves each weight a small step opposite the gradient, and repeats.'}, {'q': 'Why do you need a non-linear activation?', 'a': 'Because a composition of linear maps is itself linear, so without a non-linearity a hundred layers have the same expressive power as one. The activation breaks that, which is what lets depth model interactions. ReLU is the default for its cheapness and its gradient behaviour.'}, {'q': 'What does the learning rate control, and what happens at the extremes?', 'a': 'The size of the step. Too high and the loss oscillates or diverges, because each step overshoots the valley; too low and training crawls and can stall in a flat region. I find it by sweeping a few values for a hundred steps and reading the shape of the loss curve.'}, {'q': 'SGD versus Adam?', 'a': "SGD uses the gradient directly, with momentum optionally smoothing the direction. Adam keeps per-parameter estimates of the gradient's first and second moments, so each parameter gets its own effective step size. Adam converges fast with little tuning and is my default; SGD with momentum can generalise slightly better on some vision tasks."}, {'q': 'What is the vanishing gradient and how do you fix it?', 'a': 'In deep networks with saturating activations, the gradient shrinks as it propagates back, so early layers barely learn. Fixes: ReLU-family activations, careful initialisation (He or Xavier), batch normalisation, and residual connections that give the gradient a short path to the input.'}, {'q': 'Why is your loss stuck at 2.3 on a ten-class problem?', 'a': 'That is the loss of a uniform prediction, so the model has learned nothing. The usual causes are softmax applied before cross-entropy, gradients not zeroed, labels misaligned with inputs, or a learning rate far too high. I would check those four before touching the architecture.'}, {'q': 'How do you tell overfitting from underfitting?', 'a': 'Compare training and validation loss. Overfitting: training keeps falling while validation rises, so regularise, add data, or reduce capacity. Underfitting: both stay high, so increase capacity, train longer, or improve the features. If training loss cannot reach near zero on ten examples, neither: the pipeline is broken.'}, {'q': 'What does batch size change?', 'a': 'It trades gradient noise for throughput. Small batches give noisier gradients, which can help generalisation, and use less memory; large batches are faster per example and need a larger learning rate. If I change batch size I scale the learning rate roughly in proportion.'}, {'q': 'Why initialise weights carefully instead of randomly?', 'a': 'Because the scale of the initial weights determines whether activations and gradients grow or shrink through the depth. Too small and the signal vanishes; too large and it explodes. He and Xavier initialisers set the variance so it stays roughly constant, which is the difference between a deep network that trains and one that does not.'}, {'q': 'How would you debug a network whose validation accuracy is worse than a logistic regression baseline?', 'a': 'First check the pipeline: preprocessing applied consistently to train and validation, no leakage, correct label mapping. Then overfit a small subset to prove the model can learn. Then look at the learning curves and the class balance. A network losing to logistic regression on tabular data usually has a preprocessing bug or is simply unnecessary.'}], 'practice': [{'task': 'Implement a two-layer network with numpy, including the backward pass, and verify the gradients against PyTorch autograd.', 'good': 'A forward pass, a hand-derived gradient for softmax cross-entropy, ReLU masking, and a numerical gradient check that agrees to about 1e-6. A good answer explains why the softmax derivative is that simple.'}, {'task': 'Take a network that will not train and diagnose it in the documented order: shapes, ten-example overfit, gradients, learning rate.', 'good': 'Each check with its output, the cause named, and the fix shown to work. A good answer says what it would have guessed wrongly before running the checks.'}, {'task': 'Beat a ridge baseline on a tabular regression with a small MLP, and report where the MLP loses.', 'good': "The same split and metric for both, the MLP's gain in the target's units, and the segment where it is worse with a plan for it. A good answer states whether the gain justifies a second model."}], 'next': [('3Blue1Brown, neural networks series', 'https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi'), ('PyTorch, autograd mechanics', 'https://pytorch.org/docs/stable/notes/autograd.html'), ('Deep Learning, Goodfellow et al. (chapter 6)', 'https://www.deeplearningbook.org/contents/mlp.html'), ('CS231n, backpropagation notes', 'https://cs231n.github.io/optimization-2/')]}

# Full rewrite: the page carried eight concepts at about 240 characters each, which is
# a sentence rather than a lesson. These are the same eight at the depth the rest of the
# site keeps, plus the four the page was missing, and every sample is plain numpy so it
# runs without a framework installed.
PAGE["concepts"] = [
 {"name": "A layer is a matrix multiply, and the shapes are the whole story",
  "body": 'A dense layer takes a batch of vectors and multiplies it by a weight matrix, then adds a bias: out = x @ W + b. The shapes carry the meaning. An input with 512 features and an output with 12 needs W of shape (512, 12), so the layer holds 512 times 12 weights plus 12 biases, and the batch dimension never appears in the parameters because every example uses the same weights. Stacking layers is function composition, which is why the output width of one must equal the input width of the next, and why the error message you will meet most often in practice is a shape mismatch at exactly that seam. Before you debug anything else, print the shape at every step: batch, features in, features out. If a shape error appears, print the shape at every layer boundary before changing anything else.',
  "code": r'''import numpy as np

rng = np.random.default_rng(0)
x = rng.normal(size=(32, 512))          # a batch of 32 examples, 512 features each
W = rng.normal(scale=0.02, size=(512, 12))
b = np.zeros(12)

out = x @ W + b                         # (32, 512) @ (512, 12) -> (32, 12)
print(out.shape)                        # (32, 12)
print("parameters", W.size + b.size)    # 6156, independent of the batch size

# the same layer twice, to see composition: the middle width must match
W2 = rng.normal(scale=0.02, size=(12, 1))
print((out @ W2).shape)                 # (32, 1)''',
  "lang": "python"},
 {"name": "Non-linearity: without it, depth buys nothing",
  "body": "Two linear layers in a row are still one linear map, because a matrix times a matrix is a matrix. That is not an intuition, it is an identity: (x @ W1) @ W2 equals x @ (W1 @ W2), so a hundred stacked linear layers can be collapsed into one and have exactly the same power. An activation between them breaks the identity and is the only reason depth means anything. ReLU, the maximum of zero and the input, is the default because it is cheap, does not saturate for positive values, and keeps gradients large. Its weakness is the dying unit: a neuron whose pre-activation is negative for every example gets zero gradient and never recovers, which is why a net can lose capacity quietly and why leaky ReLU exists. If a layer's outputs are all zero for a whole batch, that layer has stopped contributing anything.",
  "code": r'''import numpy as np

rng = np.random.default_rng(1)
X = rng.normal(size=(4, 10))
W1 = rng.normal(size=(10, 10))
W2 = rng.normal(size=(10, 10))

# two linear layers with nothing between them are one linear map
print(np.allclose((X @ W1) @ W2, X @ (W1 @ W2)))       # True

relu = lambda z: np.maximum(0.0, z)
print(np.allclose(relu(X @ W1) @ W2, X @ (W1 @ W2)))   # False: depth now buys something

# a dead unit: negative pre-activation for every row means zero gradient forever
h = X @ W1
print("dead units in this layer:", int((h <= 0).all(axis=0).sum()), "of", h.shape[1])''',
  "lang": "python"},
 {"name": "Loss: the number you minimise, and its numerical stability",
  "body": 'The loss defines the problem, and the model only ever gets good at the loss you gave it. Cross-entropy for classification, mean squared error for regression, and a weighted or custom loss when a false negative costs more than a false positive. Two practical rules save hours. Cross-entropy in a framework expects raw logits, not softmax output, because it fuses the two into one numerically stable step; applying softmax first and then taking the log is how you get infinities and a loss stuck at exactly log(number of classes). And every softmax you write by hand subtracts the row maximum before exponentiating, which changes nothing mathematically and prevents overflow. A loss that sits at 2.3 on a ten-class problem is the signature of that overflow. Print the loss on the first batch and compare it with log(classes): that one number catches most setup bugs.',
  "code": r'''import numpy as np

rng = np.random.default_rng(2)
logits = rng.normal(size=(3, 10)) * 2       # raw scores, one row per example
y = np.array([2, 7, 0])

def log_softmax(z):
    z = z - z.max(axis=1, keepdims=True)    # shift: same result, no overflow
    return z - np.log(np.exp(z).sum(axis=1, keepdims=True))

loss = -log_softmax(logits)[np.arange(3), y].mean()
print("cross entropy", round(float(loss), 3))

big = np.array([1000.0, 1001.0, 999.0])
print("exp without the shift", np.exp(big))            # inf
print("exp with the shift", np.exp(big - big.max()).round(3))
print("log(10) is the loss of a model that has learned nothing:", round(float(np.log(10)), 3))''',
  "lang": "python"},
 {"name": "The backward pass: the chain rule, one layer at a time",
  "body": 'Backpropagation is the chain rule applied from the output backwards, and it is mechanical once you write each step as a local derivative. For a loss L and an output o, dL/do is known. Each operation passes the gradient back with its own rule: a matrix multiply x @ W sends dL/dW = x transposed times dL/dout and dL/dx = dL/dout times W transposed; an add sums the gradient over the batch for the bias; a ReLU passes the gradient only where its input was positive, and zero elsewhere. Nothing else is happening. Frameworks record these operations in a graph and do exactly this, which is why .backward() fills .grad on every parameter and why forgetting to zero those gradients accumulates them across steps. A numerical gradient check on a tiny network is worth doing once, because it proves the chain rule is right.',
  "code": r'''import numpy as np

rng = np.random.default_rng(3)
X = rng.normal(size=(8, 3))
y = rng.normal(size=(8, 1))
W1 = rng.normal(scale=0.5, size=(3, 4)); b1 = np.zeros(4)
W2 = rng.normal(scale=0.5, size=(4, 1)); b2 = np.zeros(1)

h = X @ W1 + b1
a = np.maximum(0.0, h)
out = a @ W2 + b2
loss = ((out - y) ** 2).mean()

# backward, one local derivative per operation, in reverse
d_out = 2 * (out - y) / out.size        # dL/dout for mean squared error
d_W2 = a.T @ d_out                      # (4, 8) @ (8, 1) -> (4, 1)
d_b2 = d_out.sum(axis=0)
d_a = d_out @ W2.T
d_h = d_a * (h > 0)                     # ReLU passes gradient only where positive
d_W1 = X.T @ d_h
d_b1 = d_h.sum(axis=0)

print("loss", round(float(loss), 4))
for name, g in (("W1", d_W1), ("b1", d_b1), ("W2", d_W2), ("b2", d_b2)):
    print(name, g.shape, "mean |grad|", round(float(np.abs(g).mean()), 5))''',
  "lang": "python"},
 {"name": "A training loop by hand, so the framework stops being magic",
  "body": 'One pass of forward, loss, backward, step is the entire training loop, and writing it once in numpy removes the mystery from every framework you meet afterwards. Forward computes predictions and the loss. Backward computes a gradient per parameter. The step subtracts a small multiple of each gradient, because the gradient points uphill and you want to go down. Then the gradients are cleared, or the next backward pass adds to them. Four lines of framework code, optimizer.zero_grad(), loss.backward(), optimizer.step(), are exactly these operations in this order, which is why calling them in the wrong order produces a model that trains strangely rather than an error. If the loss falls for a hundred steps and then rises, the learning rate is too high for that scale.',
  "code": r'''import numpy as np

rng = np.random.default_rng(4)
X = rng.normal(size=(500, 2))
y = (3 * X[:, 0] - 2 * X[:, 1] + rng.normal(0, 0.1, 500)).reshape(-1, 1)

W1 = rng.normal(scale=0.5, size=(2, 16)); b1 = np.zeros(16)
W2 = rng.normal(scale=0.5, size=(16, 1)); b2 = np.zeros(1)
lr = 0.05

for step in range(501):
    h = X @ W1 + b1
    a = np.maximum(0.0, h)
    out = a @ W2 + b2
    loss = ((out - y) ** 2).mean()

    d_out = 2 * (out - y) / out.size
    d_W2 = a.T @ d_out; d_b2 = d_out.sum(axis=0)
    d_h = (d_out @ W2.T) * (h > 0)
    d_W1 = X.T @ d_h; d_b1 = d_h.sum(axis=0)

    W1 -= lr * d_W1; b1 -= lr * d_b1
    W2 -= lr * d_W2; b2 -= lr * d_b2

    if step % 100 == 0:
        print(step, round(float(loss), 4))
print("final", round(float(loss), 4))''',
  "lang": "python"},
 {"name": "Optimisers: SGD, momentum and Adam",
  "body": "Plain stochastic gradient descent steps along the current gradient, which is unbiased and slow when the loss surface is a long narrow valley: the gradient points across the valley more than along it, so the path zig-zags. Momentum keeps a running average of past gradients, which cancels the zig-zag and carries the step through flat regions. Adam additionally scales each parameter's step by a running average of its squared gradient, so a parameter with consistently small gradients gets a larger effective step and one with large gradients gets a smaller one, plus bias correction for the first steps. Adam is the sane default; SGD with momentum sometimes generalises a little better on vision tasks, and the difference is a tuning question, not a law. Watch the first fifty steps of each optimiser on your own loss before choosing one on reputation.",
  "code": r'''import numpy as np

# a badly conditioned quadratic: 10*w0^2 + 0.25*w1^2, so the two directions differ by 40x
def grad(w):
    return np.array([20.0 * w[0], 0.5 * w[1]])

def run(opt, steps=60, lr=0.05):
    w = np.array([1.0, 1.0]); m = np.zeros(2); v = np.zeros(2)
    for t in range(1, steps + 1):
        g = grad(w)
        if opt == "sgd":
            w = w - lr * g
        elif opt == "momentum":
            m = 0.9 * m + g
            w = w - lr * m
        else:
            m = 0.9 * m + 0.1 * g
            v = 0.999 * v + 0.001 * g * g
            mhat = m / (1 - 0.9 ** t)
            vhat = v / (1 - 0.999 ** t)
            w = w - lr * mhat / (np.sqrt(vhat) + 1e-8)
    return w

for opt in ("sgd", "momentum", "adam"):
    w = run(opt)
    loss = 10 * w[0] ** 2 + 0.25 * w[1] ** 2
    print(f"{opt:9s} w={w.round(3)} loss={loss:.4f}")''',
  "lang": "python"},
 {"name": "Initialisation and the vanishing gradient",
  "body": "Weights are not a detail. Start them too small and each layer's output shrinks, so the gradient reaching the first layer is orders of magnitude smaller than the one at the last and the early layers barely learn; start them too large and activations and gradients explode. The fix is to keep the variance of the signal roughly constant through depth: He initialisation scales by two over the fan-in for ReLU nets, Xavier by one over the fan-in for tanh. Residual connections attack the same problem from the other side by giving the gradient a short path back to the input, which is the main reason very deep networks train at all. If the first layer's gradient is a thousand times smaller than the last, the architecture is not learning what you think. Compare the gradient norm per layer once: it takes ten lines and explains a network that will not learn.",
  "code": r'''import numpy as np

rng = np.random.default_rng(6)

def gradient_norms(scale, depth=30, width=64):
    x = rng.normal(size=(128, width))
    acts = [x]
    Ws = [rng.normal(scale=scale, size=(width, width)) for _ in range(depth)]
    for W in Ws:
        acts.append(np.maximum(0.0, acts[-1] @ W))     # ReLU
    grad = np.ones_like(acts[-1])
    norms = []
    for i in range(depth - 1, -1, -1):
        grad = (grad @ Ws[i].T) * (acts[i + 1] > 0)
        norms.append(float(np.linalg.norm(grad)))
    return norms[-1], norms[0]          # first layer, last layer

for scale in (0.01, float(np.sqrt(2 / 64)), 0.5):
    first, last = gradient_norms(scale)
    print(f"scale {scale:.3f}: first layer {first:.2e}, last layer {last:.2e}")''',
  "lang": "python"},
]

PAGE["concepts"] += [
 {"name": "Learning rate, batch size and what to watch in the first hundred steps",
  "body": 'The learning rate is the one hyperparameter that decides whether training works at all. Too high and the loss oscillates, then diverges to NaN; too low and it falls so slowly that you conclude the model is broken. The first hundred steps tell you which regime you are in, so run a short sweep before you touch the architecture. Batch size trades noise for throughput: a small batch gives a noisy gradient that can help generalisation and makes each step cheap, a large batch gives a cleaner gradient and better hardware use. The two are coupled, and the useful rule is that when the batch grows by k, the learning rate can grow roughly with the square root of k, which is a starting point for a sweep rather than a law. Log the loss every ten steps of the first epoch, not once per epoch, because the regime shows up immediately.',
  "code": r'''import numpy as np

rng = np.random.default_rng(7)
X = rng.normal(size=(2000, 5))
y = (X @ np.array([2.0, -1.0, 0.5, 0.0, 0.0]) + rng.normal(0, 0.3, 2000)).reshape(-1, 1)

def run(lr, batch=32, n=200):
    w = np.zeros((5, 1)); b = 0.0
    first = last = None
    for step in range(n):
        idx = rng.integers(0, len(X), batch)
        xb, yb = X[idx], y[idx]
        pred = xb @ w + b
        g = 2 * (pred - yb) / len(idx)
        w = w - lr * (xb.T @ g)
        b = b - lr * g.sum()
        loss = float(((pred - yb) ** 2).mean())
        first = loss if step == 0 else first
        last = loss
    return first, last

for lr in (1e-4, 1e-2, 0.5):
    first, last = run(lr)
    print(f"lr {lr:g}: first {first:.3f} last {last:.3f}")
# flat means too small, falling means usable, nan or a jump means too large''',
  "lang": "python"},
 {"name": "Underfitting, overfitting, or a broken pipeline",
  "body": 'A loss that never falls is a bug before it is a modelling problem: labels misaligned with rows, a missing activation, gradients computed but never applied, a learning rate of zero, an input scaled to nothing. The first test is to fit twenty examples until the loss is near zero. If the model cannot memorise twenty rows, the pipeline is broken and no amount of architecture will help. Once the loss falls, compare training and validation: both high is underfitting, so add capacity or features; a large gap is overfitting, so regularise, get more data or simplify. Printing both numbers as training progresses is the whole diagnosis, and it is the step people skip before they start changing hyperparameters. Keep the canary in the test suite: twenty rows, three thousand steps, a loss near zero.',
  "code": r'''import numpy as np

rng = np.random.default_rng(8)

def make(n, noise=0.3):
    X = rng.normal(size=(n, 4))
    y = (X @ np.array([2.0, -1.0, 0.5, 0.0]) + rng.normal(0, noise, n)).reshape(-1, 1)
    return X, y

def fit(X, y, steps=400, lr=0.05, seed=0):
    r = np.random.default_rng(seed)
    W = r.normal(scale=0.3, size=(X.shape[1], 1)); b = 0.0
    for _ in range(steps):
        pred = X @ W + b
        g = 2 * (pred - y) / len(X)
        W -= lr * (X.T @ g); b -= lr * g.sum()
    return W, b

def mse(X, y, W, b):
    return float(((X @ W + b - y) ** 2).mean())

X_tr, y_tr = make(200)
X_va, y_va = make(100)
W, b = fit(X_tr, y_tr)
print("train", round(mse(X_tr, y_tr, W, b), 3),
      "val", round(mse(X_va, y_va, W, b), 3),
      "noise floor", round(0.3 ** 2, 3))

# the canary: if twenty rows cannot be memorised, the bug is in the pipeline
W2, b2 = fit(X_tr[:20], y_tr[:20], steps=3000)
print("twenty rows", round(mse(X_tr[:20], y_tr[:20], W2, b2), 4))''',
  "lang": "python"},
 {"name": "Regularisation: weight decay, dropout and early stopping",
  "body": 'Regularisation is anything that stops the model from fitting noise, and three forms cover most of it. Weight decay adds a penalty on the size of the weights to the loss, which pulls every parameter toward zero and is the same idea as ridge regression. Dropout randomly zeroes a fraction of activations during training, so the network cannot rely on any single unit, and it is switched off at inference. Early stopping watches the validation loss and keeps the weights from the epoch where it was lowest, which is free and surprisingly effective. All three trade a little training fit for held-out performance, so the validation split decides the strength: with a small dataset, weight decay and early stopping are safer than dropout, which needs more data to pay for the noise it adds. Tune the strength on the validation split, never on the test set, or the number you report is a memory.',
  "code": r'''import numpy as np

rng = np.random.default_rng(9)
X = rng.normal(size=(80, 12))                     # few rows, many columns
true_w = np.array([2.0, -1.0] + [0.0] * 10)
y = (X @ true_w + rng.normal(0, 0.5, 80)).reshape(-1, 1)
X_va = rng.normal(size=(200, 12))
y_va = (X_va @ true_w + rng.normal(0, 0.5, 200)).reshape(-1, 1)

def train(weight_decay=0.0, steps=800, lr=0.01):
    r = np.random.default_rng(0)
    W = r.normal(scale=0.1, size=(12, 1))
    for _ in range(steps):
        g = 2 * X.T @ (X @ W - y) / len(X) + 2 * weight_decay * W
        W -= lr * g
    return W

def mse(Xa, ya, W):
    return float(((Xa @ W - ya) ** 2).mean())

for wd in (0.0, 0.01, 0.1):
    W = train(weight_decay=wd)
    print(f"weight decay {wd}: train {mse(X, y, W):.3f} val {mse(X_va, y_va, W):.3f} "
          f"|W| {np.linalg.norm(W):.2f}")''',
  "lang": "python"},
 {"name": "Batch normalisation: what it actually stabilises",
  "body": "Batch normalisation standardises each feature across the batch, using the batch mean and variance, then applies a learned scale and shift so the layer can undo the normalisation if it wants to. The effect people notice is that a network with inputs on wildly different scales trains with one learning rate, because every layer receives activations of comparable size, so the gradient of one weight is no longer a thousand times the gradient of another. It also adds a little noise, since the statistics come from a sample, which regularises slightly. The catch is that the statistics depend on the batch, so training and inference behave differently and a very small batch makes the estimates noisy, which is why layer norm is preferred in sequence models. At inference use the running statistics from training, not the batch's own, which is why the mode matters.",
  "code": r'''import numpy as np

rng = np.random.default_rng(10)
# five features, two of them on a scale fifty times larger than the rest
X = np.hstack([rng.normal(0, 1, (200, 3)), rng.normal(0, 50, (200, 2))])
W0 = np.full((5, 1), 0.01)

for name, Z in (("raw", X), ("normalised", (X - X.mean(0)) / (X.std(0) + 1e-8))):
    g = 2 * Z.T @ (Z @ W0) / len(Z)
    print(name, "gradient per feature", np.abs(g).ravel().round(2))

# raw: the two large-scale features dominate every step, so one learning rate
# cannot serve them all. normalised: the five are on comparable footing.''',
  "lang": "python"},
 {"name": "Exploding gradients, and clipping as the seatbelt",
  "body": 'An exploding gradient is the mirror of the vanishing one: repeated multiplication by matrices whose largest singular value exceeds one makes the gradient grow with depth, and in a recurrent network with long sequences it can reach infinity in a few steps, turning the weights into NaN. The visible symptom is a loss that was falling and is suddenly NaN, or a gradient norm that jumps by orders of magnitude between steps. Gradient clipping caps the norm of the gradient vector while keeping its direction, which is a one-line change that makes training survive a spike. It does not fix a bad architecture, and it hides a learning rate that is too high, so log the gradient norm and treat a repeated clip as a signal rather than a solution. Log the fraction of steps that were clipped: a steady thirty percent means the learning rate is the problem.',
  "code": r'''import numpy as np

grad = np.array([0.4, -12.0, 3.0, 45.0])
norm = float(np.linalg.norm(grad))
print("norm", round(norm, 2))

max_norm = 1.0
if norm > max_norm:
    grad = grad * (max_norm / norm)
print("clipped", grad.round(3), "norm", round(float(np.linalg.norm(grad)), 3))

# direction preserved, length capped: the step stays informative instead of exploding
print("same direction:", np.allclose(grad / np.linalg.norm(grad), np.array([0.4, -12.0, 3.0, 45.0]) / norm))''',
  "lang": "python"},
 {"name": "Evaluation: the baseline, the split and the leak",
  "body": "A neural network is only interesting if it beats something, so the first number to compute is the dumb baseline: the majority class, the mean, last week's value, logistic regression. If the network cannot beat that, the honest report says so. The split has to happen before anything that reads the target, including scaling, feature selection and target encoding, or the held-out score is a memory of the training data. With time series, split by time and never shuffle, because a random split lets the model see the future. And keep a final test set that nobody touches until the end, since every comparison you make on the validation set is a small decision that fits it. Put the baseline in the same table as the model, or nobody will remember what it was.",
  "code": r'''import numpy as np

rng = np.random.default_rng(12)
y = rng.normal(100, 20, 1000)

# the baseline first: predicting the mean is the bar every model must clear
baseline = np.full_like(y, y.mean())
print("predict the mean, MSE", round(float(((y - baseline) ** 2).mean()), 1))

idx = rng.permutation(len(y))
train, test = idx[:800], idx[800:]
print("train mean", round(float(y[train].mean()), 1),
      "test mean", round(float(y[test].mean()), 1))

# a time series is split by time, never shuffled, or the model sees the future
ordered = np.arange(1000)
print("last train index", ordered[:800][-1], "first test index", ordered[800:][0])''',
  "lang": "python"},
]

PAGE["mistakes"] += [
 {"title": "Forgetting to clear gradients between steps",
  "wrong": "for xb, yb in loader:\n    loss = loss_fn(model(xb), yb)\n    loss.backward()\n    optimizer.step()            # .grad keeps accumulating",
  "right": "for xb, yb in loader:\n    optimizer.zero_grad()\n    loss = loss_fn(model(xb), yb)\n    loss.backward()\n    optimizer.step()",
  "why": "PyTorch adds each new gradient to whatever is already in .grad, so without zero_grad the step uses a running sum over every batch so far. Training still moves, which is what makes this expensive to notice: the effective learning rate grows through the epoch, the loss curve is noisy, and the last batches dominate. Call zero_grad at the top of the loop, or use set_to_none=True to also free the memory."},
 {"title": "Applying softmax before cross-entropy",
  "wrong": "probs = torch.softmax(logits, dim=1)\nloss = torch.nn.CrossEntropyLoss()(probs, y)      # log of a small number, twice",
  "right": "loss = torch.nn.CrossEntropyLoss()(logits, y)   # logits, not probabilities",
  "why": "CrossEntropyLoss applies log-softmax internally and expects raw logits. Feeding it probabilities applies the softmax twice, squashes the distribution toward uniform, and the loss lands near log(number of classes) and barely moves, which reads as a broken model. The framework does the stable version in one step; let it."},
 {"title": "Judging a model by its training loss",
  "wrong": "\"Training loss is 0.02, so the model is excellent.\"",
  "right": "\"Training loss 0.02, validation loss 0.31, so it is overfitting; the baseline is 0.29.\"",
  "why": "Training loss measures memory, not learning: a model with enough capacity can drive it to zero on noise. The number that decides anything is the loss on rows it never saw, compared against a dumb baseline. Report both, on the same metric, and treat a large gap as the finding rather than a footnote."},
 {"title": "Tuning the architecture before the data pipeline",
  "wrong": "for depth in (2, 4, 8):\n    for width in (64, 256):\n        train_and_score(depth, width)          # the labels are misaligned by one row",
  "right": "assert (X.iloc[0].name, y.iloc[0].name) == (X.iloc[1].name, y.iloc[1].name)\noverfit_20_rows()                               # must reach near-zero loss first",
  "why": "A misaligned label column, an unnormalised input or a missing activation makes every architecture score the same, and a sweep over a broken pipeline produces a table of noise that looks like a result. The cheap test first: can the model memorise twenty examples? If not, the bug is upstream of the architecture."},
 {"title": "A learning rate chosen by hope",
  "wrong": "opt = torch.optim.Adam(model.parameters(), lr=1e-2)   # and then watching a loss that jumps around",
  "right": "for lr in (1e-4, 3e-4, 1e-3, 3e-3):\n    print(lr, short_run(lr, steps=100))     # pick the largest rate that still falls",
  "why": "The learning rate decides whether training converges at all, and it is cheap to test: a hundred steps per candidate shows flat, falling, or diverging. Guessing costs a full training run and a wrong conclusion about the model, and the right value moves when you change the batch size or the optimiser."},
 {"title": "Reading a single train/validation gap as overfitting",
  "wrong": "\"Validation is worse than training, so add dropout.\"",
  "right": "\"Validation 0.31 against a 0.09 noise floor and a 0.29 baseline: the model has almost no signal, so the gap is not the problem.\"",
  "why": "Some gap is normal, and with a small validation set it is mostly noise. Compare both numbers against the irreducible error and the baseline: if validation is close to the noise floor, there is nothing left to overfit and more regularisation only makes it worse. A gap matters when validation is far above both the training loss and the floor."},
]

PAGE["interview"] += [
 {"q": "Explain backpropagation in a minute.",
  "a": "It is the chain rule applied backwards through the computation graph. The loss gives a gradient with respect to the output; each operation passes it back with its own local rule, a matrix multiply sends dL/dW as the input transposed times the incoming gradient, a ReLU passes it only where the input was positive, an add sums it over the batch. One forward pass caches the values, one backward pass computes every parameter gradient, and the optimiser steps against them."},
 {"q": "Why do you need a non-linear activation?",
  "a": "Because two linear layers compose into one linear map: (x @ W1) @ W2 equals x @ (W1 @ W2), so any depth of linear layers has the power of a single layer. An activation between them breaks that identity. ReLU is the default because it is cheap and keeps gradients large for positive inputs; its failure mode is the unit that stays negative for every example and stops learning."},
 {"q": "What does the learning rate control, and what happens at the extremes?",
  "a": "The size of the step along the negative gradient. Too large and the loss oscillates and then diverges to NaN; too small and it falls so slowly that the model looks broken. Test a few values for a hundred steps each and pick the largest that still falls, then adjust when the batch size or the optimiser changes."},
 {"q": "SGD or Adam?",
  "a": "Adam as the default, because it adapts each parameter's step and needs less tuning, which matters when you have one run and no budget for a sweep. SGD with momentum sometimes generalises slightly better on vision models, and it is cheaper per step, but it needs a schedule and a tuned learning rate. The honest answer is that the difference is usually smaller than the difference a good data pipeline makes."},
 {"q": "What is the vanishing gradient, and how do you fix it?",
  "a": "In a deep network the gradient shrinks as it is multiplied back through layers whose activations and weights are small, so early layers receive a gradient orders of magnitude smaller than late ones and stop learning. Fix it with an initialisation that preserves variance, He for ReLU and Xavier for tanh, with ReLU-family activations, with residual connections that give the gradient a short path, and with normalisation between layers."},
 {"q": "Your loss is stuck at 2.3 on a ten-class problem. What is wrong?",
  "a": "2.3 is log(10), the loss of a uniform prediction, so the model has learned nothing and the first suspect is the softmax applied before cross-entropy, which flattens the distribution. Check that you pass raw logits, that the labels match the class order, and that the learning rate is not so small that the loss is simply not moving yet."},
 {"q": "How do you tell overfitting from underfitting?",
  "a": "Print training and validation loss together. Both high and close is underfitting: more capacity, better features. Training low and validation far above both the noise floor and the baseline is overfitting: regularise, add data, simplify. Validation close to the irreducible error means there is nothing left to fix."},
 {"q": "What does batch size change?",
  "a": "The noise in the gradient and the throughput. A small batch gives a noisy estimate that can help generalisation and needs a smaller learning rate; a large batch gives a cleaner gradient and better hardware use, and can generalise slightly worse. When the batch grows by k, scale the learning rate up by roughly the square root of k as a starting point."},
 {"q": "Why not just start the weights at zero?",
  "a": "Because every unit in a layer would compute the same output and receive the same gradient, so the layer can never break its symmetry and behaves like a single neuron. Random initialisation breaks the symmetry, and scaling it by the fan-in keeps the variance of activations and gradients roughly constant through depth."},
 {"q": "Your network is worse than logistic regression. How do you debug it?",
  "a": "In order: can it overfit twenty examples, which tests the pipeline; is the input scaled and the label aligned; is the loss the right one for the task and fed logits; is the learning rate in a working range for a hundred steps; and is the validation split honest. A network that loses to logistic regression is usually a pipeline bug or an untuned learning rate, not a capacity problem."},
]
