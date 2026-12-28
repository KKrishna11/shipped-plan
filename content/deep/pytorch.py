# -*- coding: utf-8 -*-
"""Deep page: PyTorch."""

PAGE = {
 'title': 'PyTorch',
 'standfirst': 'PyTorch is the library you will actually train in: tensors that track their own gradients, a training loop you write yourself, and enough escape hatches to debug anything. Learn the loop once and every model card becomes readable.',
 'what': {
  'plain': 'PyTorch is a tensor library with automatic differentiation and a small set of building blocks for neural networks. You write the training loop, so every step is visible: forward, loss, backward, step, zero. That visibility is why it won over the frameworks that hid the loop.',
  'picture': 'A support-ticket classifier trains on 40,000 labelled tickets. Each epoch, the DataLoader hands over batches of 64, the model produces logits, cross-entropy turns them into a number, backward fills a gradient on every weight, AdamW moves each weight, and the loop zeroes the gradients and repeats. Every one of those five lines is yours to inspect.',
  'aside': 'Most production PyTorch code is not model architecture. It is dataset code, checkpointing, device handling and the twenty lines of loop that decide whether a run is reproducible.',
 },
 'why': {
  'problem': 'Frameworks that hide the loop also hide the bugs. When the loss will not move, you need to see the gradients, the batch, the mode the model is in and the exact tensor on the GPU. PyTorch exposes all four without patching internals.',
  'before': 'Before PyTorch, training in Theano or early TensorFlow meant building a graph first and running it later, so a shape error surfaced far from its cause. Define-by-run changed that: the graph is built as your Python runs, so a stack trace points at the line that broke.',
  'aside': 'The 2019 shift to eager mode in TensorFlow 2 was an admission that the define-by-run loop, which PyTorch had from the start, is the better interface for research and debugging.',
 },
 'concepts': [
  {'name': 'Tensors: shape, dtype, device',
   'body': 'A tensor is a typed block of memory with a shape, and every bug you will hit is one of those three disagreeing with what you assumed. Float32 is the default and the right default; the device decides whether the operation runs on the CPU or a GPU, and mixing devices is an error rather than a slow path.',
   'code': 'import torch\n\nx = torch.randn(32, 512)                 # batch of 32, 512 features\nprint(x.shape, x.dtype, x.device)        # torch.Size([32, 512]) torch.float32 cpu\n\nw = torch.randn(512, 12, requires_grad=True)\nprint((x @ w).shape)                     # torch.Size([32, 12])\n\n# shape changes that copy vs share memory\nprint(x.view(32, 16, 32).shape)          # needs contiguous memory\nprint(x.reshape(32, 16, 32).shape)       # copies if it must\nprint(x.T.shape, x.T.is_contiguous())    # transpose is a view, not contiguous'},
  {'name': 'Autograd: the graph and the gradient',
   'body': 'Every operation on a tensor with requires_grad=True records itself, building a graph as the forward pass runs. Calling backward on a scalar walks that graph in reverse and fills .grad on every leaf. The graph is freed after backward by default, which is why a second backward on the same graph raises an error.',
   'code': 'w = torch.tensor([2.0, 3.0], requires_grad=True)\nloss = (w ** 2).sum()                    # 4 + 9\nloss.backward()\nprint(w.grad)                            # tensor([4., 6.]) = 2w\n\n# leaves accumulate: two backwards add up unless you zero\nw.grad.zero_()\n\n# inside the graph, no grad is tracked for the data\nwith torch.no_grad():\n    y = w * 2                            # y.requires_grad is False\n\nprint(loss.grad_fn)                      # <SumBackward0>, the graph node'},
  {'name': 'nn.Module: parameters, buffers and state_dict',
   'body': 'A module is a class with a forward method that registers its tensors. Parameters are trainable and appear in .parameters(); buffers are state that is not trained, like running statistics. state_dict() is the mapping of names to tensors, and it, not the Python object, is what you save and ship.',
   'code': 'import torch.nn as nn\n\nclass Net(nn.Module):\n    def __init__(self, d_in=512, d_hidden=128, d_out=12):\n        super().__init__()\n        self.fc1 = nn.Linear(d_in, d_hidden)\n        self.drop = nn.Dropout(0.1)\n        self.fc2 = nn.Linear(d_hidden, d_out)\n\n    def forward(self, x):\n        return self.fc2(self.drop(torch.relu(self.fc1(x))))\n\nm = Net()\nprint(sum(p.numel() for p in m.parameters()))     # 512*128+128 + 128*12+12\nprint(list(m.state_dict())[:3])                   # fc1.weight, fc1.bias, fc2.weight'},
  {'name': 'Dataset, DataLoader and the loop you own',
   'body': 'A Dataset answers two questions: how many examples, and give me example i. A DataLoader turns that into batches, shuffles, and loads in worker processes so the GPU is not waiting on disk. The training loop is five lines in a fixed order, and the order is the part people get wrong.',
   'code': 'from torch.utils.data import Dataset, DataLoader\n\nclass Tickets(Dataset):\n    def __init__(self, X, y):\n        self.X, self.y = X, y\n    def __len__(self):\n        return len(self.X)\n    def __getitem__(self, i):\n        return self.X[i], self.y[i]\n\ndl = DataLoader(Tickets(X, y), batch_size=64, shuffle=True, num_workers=4)\n\nfor xb, yb in dl:\n    opt.zero_grad()          # 1. clear last step\'s gradients\n    loss = loss_fn(model(xb), yb)   # 2. forward + loss\n    loss.backward()          # 3. fill .grad\n    opt.step()               # 4. move the weights'},
  {'name': 'eval() and no_grad(): inference is a different mode',
   'body': 'eval() switches dropout off and makes batch norm use its stored statistics; no_grad() stops the graph being built. They do different things and you need both at inference. Leaving dropout on makes predictions random and inconsistent between identical requests, which is the kind of bug that survives a code review and dies in a demo.',
   'code': 'model.eval()\nwith torch.no_grad():\n    logits = model(xb)\n    preds = logits.argmax(dim=-1)\n\n# torch.inference_mode() is stricter and faster than no_grad\nwith torch.inference_mode():\n    logits = model(xb)\n\nmodel.train()      # remember to switch back, or the next epoch trains with dropout off'},
  {'name': 'Checkpointing: save the state_dict, not the object',
   'body': 'A checkpoint should contain everything needed to resume: model weights, optimiser state, the epoch, and the best metric so far. Saving the whole module with pickle ties the file to a class path in your code, so a refactor breaks every saved model. Save dictionaries of tensors and reconstruct the class yourself.',
   'code': 'torch.save({\n    "model": model.state_dict(),\n    "opt": opt.state_dict(),\n    "epoch": epoch,\n    "best_val": best_val,\n}, "ckpt.pt")\n\nckpt = torch.load("ckpt.pt", map_location="cpu")\nmodel.load_state_dict(ckpt["model"])\nopt.load_state_dict(ckpt["opt"])\nstart_epoch = ckpt["epoch"] + 1\n\n# map_location matters: a checkpoint saved on GPU will not load on a CPU-only box'},
  {'name': 'Transfer learning: freeze, replace the head, unfreeze',
   'body': 'You almost never train from scratch. Load a pretrained backbone, freeze its parameters, replace the final layer for your number of classes, train the head, then unfreeze the last block with a smaller learning rate. Parameter groups are how you give different layers different learning rates.',
   'code': 'import torchvision\n\nbackbone = torchvision.models.resnet18(weights="IMAGENET1K_V1")\nfor p in backbone.parameters():\n    p.requires_grad = False\n\nbackbone.fc = nn.Linear(backbone.fc.in_features, 5)   # your 5 classes\n\nopt = torch.optim.AdamW([\n    {"params": backbone.fc.parameters(), "lr": 1e-3},\n    {"params": backbone.layer4.parameters(), "lr": 1e-4},\n], weight_decay=0.01)\n\n# frozen batch norm still updates running stats in train mode: keep it in eval\nbackbone.layer1.eval()'},
  {'name': 'Profiling: where the step time actually goes',
   'body': 'A slow training run is usually not the model. It is the dataloader starved by a Python transform, a .item() inside the loop forcing a GPU sync, or a batch too small to fill the device. Measure before you optimise, and measure the step, not the epoch.',
   'code': 'from torch.profiler import profile, ProfilerActivity\n\nwith profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:\n    for xb, yb in dl:\n        loss = loss_fn(model(xb), yb)\n        loss.backward(); opt.step(); opt.zero_grad()\n        break\nprint(prof.key_averages().table(sort_by="cuda_time_total", row_limit=10))\n\n# cheap check: is the GPU idle between steps? then the loader is the bottleneck\n# num_workers=0 vs 4 vs 8, same batch, compare steps per second'},
 ],
 'worked': [
  {'title': 'A training loop you can trust, with resume',
   'problem': 'You want one loop you can reuse: correct order, validation every epoch, best-checkpoint saving, early stopping, and the ability to resume after the spot instance is killed.',
   'steps': [
    {'text': 'Split by time or by group before anything else, and build two loaders from the same Dataset class.',
     'code': 'train_ds, val_ds = split(X, y, by="time")\ntrain_dl = DataLoader(train_ds, batch_size=64, shuffle=True, num_workers=4)\nval_dl = DataLoader(val_ds, batch_size=256, shuffle=False, num_workers=4)'},
    {'text': 'Write one epoch as a function that returns the mean loss, so training and validation share the same code path.',
     'code': 'def run_epoch(dl, train):\n    model.train(train)\n    total, n = 0.0, 0\n    for xb, yb in dl:\n        if train: opt.zero_grad()\n        with torch.set_grad_enabled(train):\n            loss = loss_fn(model(xb), yb)\n        if train:\n            loss.backward()\n            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)\n            opt.step()\n        total += loss.item() * len(xb); n += len(xb)\n    return total / n'},
    {'text': 'Loop over epochs, validate, and save only when validation improves.',
     'code': 'for epoch in range(start_epoch, epochs):\n    tr = run_epoch(train_dl, True)\n    va = run_epoch(val_dl, False)\n    print(epoch, round(tr, 4), round(va, 4))\n    if va < best_val:\n        best_val = va\n        torch.save({"model": model.state_dict(), "opt": opt.state_dict(),\n                    "epoch": epoch, "best_val": best_val}, "ckpt.pt")'},
    {'text': 'Add early stopping and a resume path, then prove the resume works by killing the run yourself.',
     'code': 'if epoch - best_epoch >= patience:\n    break\n\nif os.path.exists("ckpt.pt"):\n    ckpt = torch.load("ckpt.pt", map_location=device)\n    model.load_state_dict(ckpt["model"]); opt.load_state_dict(ckpt["opt"])\n    start_epoch, best_val = ckpt["epoch"] + 1, ckpt["best_val"]'}],
   'final': 'A loop with the right order, a validation number you trust, a checkpoint that resumes, and no silent dependence on the last epoch being the best.'},
  {'title': 'Fine-tune a pretrained model without wrecking it',
   'problem': 'You have 3,000 labelled images across 5 classes and a ResNet that already knows what edges and textures are. Training it end to end from a random head with one learning rate destroys what it knows in the first epoch.',
   'steps': [
    {'text': 'Measure the frozen-backbone baseline first: train only the new head, and write the number down.',
     'code': 'for p in backbone.parameters(): p.requires_grad = False\nbackbone.fc = nn.Linear(backbone.fc.in_features, 5)\n# head only: val accuracy 0.81 after 3 epochs'},
    {'text': 'Unfreeze the last block with a tenth of the learning rate, and keep frozen batch norm in eval mode.',
     'code': 'for p in backbone.layer4.parameters(): p.requires_grad = True\nopt = torch.optim.AdamW([\n    {"params": backbone.fc.parameters(), "lr": 1e-3},\n    {"params": backbone.layer4.parameters(), "lr": 1e-4},\n])\nfor m in backbone.modules():\n    if isinstance(m, nn.BatchNorm2d) and not any(p.requires_grad for p in m.parameters()):\n        m.eval()   # frozen stats, not updated by your small dataset'},
    {'text': 'Use augmentation that matches the domain, and watch the train and validation curves together.',
     'code': 'train_tf = T.Compose([T.RandomResizedCrop(224), T.RandomHorizontalFlip(), T.ToTensor()])\n# val 0.86 with layer4 unfrozen; train 0.95 -> the gap says regularise, not train longer'},
    {'text': 'Save the state_dict and record the exact preprocessing next to it, because a model without its transforms is not reproducible.',
     'code': 'torch.save({"model": backbone.state_dict(), "classes": classes,\n            "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225]}, "clf.pt")'}],
   'final': 'A fine-tune that improves on the frozen baseline, with the learning rates and frozen statistics chosen on purpose rather than copied from a tutorial.'},
  {'title': 'When the loss goes NaN or the GPU runs out of memory',
   'problem': 'Training dies at step 400 with loss=nan, or with CUDA out of memory on a batch that fit yesterday. Both have short lists of causes, and guessing is slower than checking them in order.',
   'steps': [
    {'text': 'For NaN: print the loss every step and find the first step it happens, then check the learning rate and the inputs.',
     'code': '# the first nan usually comes from: lr too high, log(0), division by a zero count, or an fp16 overflow\nprint(step, loss.item(), [p.grad.norm().item() for p in model.parameters()][:3])'},
    {'text': 'Clip gradients and switch to mixed precision with a loss scale, which is the fix for fp16 overflow.',
     'code': 'scaler = torch.cuda.amp.GradScaler()\nwith torch.autocast(device_type="cuda", dtype=torch.float16):\n    loss = loss_fn(model(xb), yb)\nscaler.scale(loss).backward()\nscaler.unscale_(opt)\ntorch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)\nscaler.step(opt); scaler.update(); opt.zero_grad()'},
    {'text': 'For memory: halve the batch, and check whether the growth is per-step (a leak) or constant (just too big).',
     'code': 'import torch\ntorch.cuda.memory_allocated() / 1e9    # GB in use, printed each step\n# constant and rising every step -> you are keeping tensors alive'},
    {'text': 'Find the leak: a list of losses without .item(), a retained graph, or validation run without no_grad.',
     'code': '# wrong: keeps the whole graph alive for every step\nlosses.append(loss)\n# right\nlosses.append(loss.item())\n\n# and wrap every evaluation\nwith torch.no_grad():\n    val_loss = run_epoch(val_dl, False)'},
    {'text': 'If it is genuinely the model, use gradient accumulation or activation checkpointing instead of a smaller batch.',
     'code': 'from torch.utils.checkpoint import checkpoint\nx = checkpoint(self.block, x)   # recompute activations in backward, ~30% slower, far less memory'}],
   'final': 'A short ordered checklist for both failures, with the memory one answered by measurement rather than by shrinking the model until it fits.'},
 ],
 'mistakes': [
  {'title': 'Running inference without eval() or no_grad()',
   'wrong': 'logits = model(xb)          # dropout still on, graph still built',
   'right': 'model.eval()\nwith torch.no_grad():\n    logits = model(xb)',
   'why': 'Two separate bugs with one symptom. Without eval(), dropout scales activations randomly at inference, so the same input gives different answers on every call and accuracy drops a few points in a way nobody can reproduce. Without no_grad(), every prediction keeps its graph alive, so memory grows with the number of requests until the process is killed. You find the first by running the same batch twice and comparing; you find the second by watching memory across a hundred requests. Both are one line, and both are the most common bug in a first deployment.'},
  {'title': 'Saving the whole model object',
   'wrong': 'torch.save(model, "model.pt")\nmodel = torch.load("model.pt")',
   'right': 'torch.save(model.state_dict(), "model.pt")\nmodel = Net(); model.load_state_dict(torch.load("model.pt"))',
   'why': 'Saving the module pickles a reference to your class, so the file only loads where that exact class path still exists, and a refactor of your own code breaks every model already in production. It also hides what the model needs: preprocessing, class order, and thresholds are not in it. You find it when a model that worked in a notebook fails to load in a service with a different import path. Save the state_dict plus the metadata you actually need, and reconstruct the class in code where you can see it.'},
  {'title': 'Keeping the graph alive in a list of losses',
   'wrong': 'losses.append(loss)                 # tensor with grad_fn attached\nprint(sum(losses) / len(losses))',
   'right': 'losses.append(loss.item())          # a float',
   'why': 'A loss tensor holds a reference to the graph that produced it, so appending it to a list keeps every activation of every step in memory. You find it as memory that climbs steadily through an epoch and then dies, on a model that trained fine on a smaller dataset, or as a run that gets slower the longer it goes. The fix is .item(), which forces the sync and drops the graph. The same leak appears when you average losses as tensors, or log a tensor that requires grad to a tracker that keeps it.'},
  {'title': 'Tuning the model while the dataloader is the bottleneck',
   'wrong': 'num_workers=0, and a Python augmentation pipeline per sample, then three days of architecture search',
   'right': 'measure steps per second at num_workers 0, 4 and 8 before changing the model',
   'why': 'If the GPU sits idle between steps, a bigger model only makes the idle time shorter relative to compute and hides the real cost. You find it by comparing steps per second across worker counts, and by profiling one step to see whether the top entry is a CUDA kernel or a Python transform. Fix the loader first, with more workers, cheaper transforms, and pinned memory. Model changes made before that measurement are experiments on the wrong variable, and the conclusion is usually wrong.'},
 ],
 'interview': [
  {'q': 'What does autograd actually do?',
   'a': 'It records every operation on tensors that require gradients, building a graph as the forward pass runs. Calling backward on a scalar walks that graph in reverse, applying the chain rule at each node, and fills .grad on every leaf tensor. The graph is freed after backward unless you keep it, which is why a second backward raises.'},
  {'q': 'Why do you call zero_grad, and what happens if you forget?',
   'a': 'PyTorch accumulates gradients into .grad rather than replacing them, which is useful for gradient accumulation across micro-batches. If you forget to zero, each step uses the sum of all previous gradients, so the effective step size grows without bound. It shows up as a loss that falls and then explodes, or weights that become NaN, which looks exactly like a learning rate problem.'},
  {'q': 'eval() versus no_grad()?',
   'a': 'eval() changes layer behaviour: dropout off, batch norm using running statistics. no_grad() stops the graph being built, saving memory and time. You need both at inference. Getting only the first wastes memory, getting only the second gives random predictions.'},
  {'q': 'state_dict versus saving the whole model?',
   'a': 'state_dict is a plain mapping of parameter names to tensors, so it loads anywhere as long as you reconstruct the class. Saving the module pickles a reference to your class path, so a refactor breaks existing artefacts. I save state_dict plus the metadata a service needs: class order, preprocessing constants, and the threshold.'},
  {'q': 'How do you make a training run reproducible?',
   'a': 'Seed Python, numpy and torch, set the DataLoader generator and worker seeding, enable deterministic algorithms where the cost is acceptable, and record the versions and the data snapshot. Some CUDA kernels are non-deterministic by design, so I aim for reproducible within a machine class rather than bit-identical everywhere.'},
  {'q': 'What does num_workers change, and when does it hurt?',
   'a': 'It moves batch loading into worker processes so the GPU is not waiting on Python transforms or disk. It hurts when the dataset is small enough to be cached, when transforms are cheap, or on a machine with few cores, where the process overhead and memory duplication cost more than they save. I measure steps per second at 0, 4 and 8.'},
  {'q': 'How would you train a model that does not fit on one GPU?',
   'a': 'Start with the cheap wins: mixed precision, a smaller batch with gradient accumulation, activation checkpointing, and freezing what does not need training. If the weights still do not fit, use DDP for data parallelism across machines, or sharding such as FSDP when a single copy of the model is too large. DDP is the default answer for multi-GPU because it scales well and needs no model changes.'},
  {'q': 'What does mixed precision buy and what does it cost?',
   'a': 'Float16 or bfloat16 halves memory for activations and weights and uses faster kernels, often giving a large speedup on modern GPUs. The cost is numerical: fp16 overflows in the backward pass, which is why a loss scaler exists, and some ops stay in fp32 for stability. I always check the metric, not just the speed, because a small accuracy drop can hide in the noise of one run.'},
  {'q': 'Why is .item() inside the training loop slow?',
   'a': 'It forces a device synchronisation: the CPU waits for the GPU queue to finish so it can read the number. Once per step is fine; once per layer, or once per element, serialises the pipeline and can halve throughput. I accumulate tensors and call .item() once per step, or log every N steps.'},
  {'q': 'A model trains to 99% on train and 71% on validation. What do you do?',
   'a': 'First confirm the split has no leakage, since that is more common than real overfitting. Then regularise: augmentation, weight decay, dropout, early stopping on validation. Then add data or reduce capacity. If the gap stays, check whether the validation distribution differs from training, because that is a data problem that no amount of regularisation fixes.'},
 ],
 'practice': [
  {'task': 'Write a reusable training loop with validation, best-checkpoint saving, early stopping and resume, then kill the process mid-run and resume it.',
   'good': 'The loop order is right, the checkpoint holds model, optimiser, epoch and best metric, and the resumed run continues from the same validation number rather than restarting. A good answer shows the log of both runs and the same final metric.'},
  {'task': 'Fine-tune a pretrained model on a small dataset and beat a frozen-backbone baseline, reporting the gap and the cost.',
   'good': 'A baseline number first, then the unfrozen number with the learning rates used, plus wall-clock cost per epoch. A good answer says which layers were unfrozen and why, and whether the gain was worth the extra training time.'},
  {'task': 'Take a training script and find its real bottleneck with the profiler, then fix it and report steps per second before and after.',
   'good': 'A profile table naming the top entry, a measured before and after, and the change that produced it. A good answer distinguishes a GPU-bound run from a loader-bound one with evidence rather than intuition.'},
 ],
 'next': [
  ('PyTorch tutorials, Learn the Basics', 'https://pytorch.org/tutorials/beginner/basics/intro.html'),
  ('PyTorch notes on autograd mechanics', 'https://pytorch.org/docs/stable/notes/autograd.html'),
  ('PyTorch performance tuning guide', 'https://pytorch.org/tutorials/recipes/recipes/tuning_guide.html'),
  ('PyTorch distributed training overview', 'https://pytorch.org/tutorials/beginner/dist_overview.html'),
 ],
}

# The eight concepts above were written at about 300 characters each, which is a caption
# rather than a lesson. Their code samples are good, so the samples stay and the bodies
# are replaced here with the depth the rest of the site keeps. Six concepts the page was
# missing follow, then the mistakes and questions that go with them.
_NEW_BODIES = {
 0: "A tensor is a typed block of memory with a shape, a dtype and a device, and almost every bug you will hit is one of those three disagreeing with what you assumed. Float32 is the default and usually the right choice; float64 doubles memory and is slower on a GPU for no accuracy you need. The device decides where the arithmetic happens, and mixing a CPU tensor with a CUDA tensor raises an error rather than moving data for you, which is why the first line of a training script usually picks the device once and every tensor is created with it. A shape error is the same story in a different costume: a batch of 32 with 512 features is (32, 512), and a linear layer that expects 512 inputs will reject (512, 32). Print shape, dtype and device at the boundary of anything you did not write.",
 1: "Autograd builds a graph as the forward pass runs. Every operation on a tensor with requires_grad=True records itself, and calling backward on a scalar walks that graph in reverse applying the chain rule, filling .grad on every leaf tensor. The graph is freed after backward by default, so a second backward on the same loss raises an error unless you pass retain_graph=True. Two habits follow. Gradients accumulate into .grad rather than replacing it, which is why zero_grad comes before each backward, and that accumulation is also the mechanism behind gradient accumulation over micro-batches. And wrapping a block in torch.no_grad tells autograd not to record it, which is how evaluation avoids building a graph you will never use.",
 2: "A module is a class with a forward method that registers its tensors: anything assigned as an nn.Parameter becomes trainable and appears in .parameters(), anything registered as a buffer is state that is saved but not trained, such as batch-norm running statistics. state_dict() is the mapping from name to tensor, and it is the portable part of a model: weights without the class, which is why checkpoints store it rather than the object. Calling the module runs __call__, not forward, which is what invokes the hooks, so never call forward directly. train() and eval() flip a flag that dropout and batch norm read, and they do not change anything else, which is why they are not a substitute for no_grad.",
 3: "A Dataset answers two questions: how many examples, and give me example i. A DataLoader turns that into batches, shuffles between epochs, and with num_workers above zero loads in separate processes so the device is not waiting on a Python transform. The training loop is five lines in a fixed order: zero the gradients, forward, loss, backward, step. Getting the order wrong is the most common silent bug, because the loop still runs and the loss still moves, just toward the wrong thing. Two details matter in practice: worker processes duplicate memory and need their own seed, and the last batch is smaller unless you drop it, which can upset batch norm with a batch of one.",
 4: "eval() and no_grad() do different things and inference needs both. eval() switches dropout off and makes batch norm use its stored running statistics instead of the batch's own, so predictions stop depending on what else is in the batch. no_grad() stops autograd recording, which saves memory and time; torch.inference_mode() goes further and also skips version counting, so it is faster again and the right default for a served model. Forgetting eval() makes the same input give different answers, which looks like a broken model rather than a missing line. Forgetting no_grad() still works and quietly allocates a graph per request, which shows up as memory growth under load.",
 5: "A checkpoint should contain everything needed to resume: model weights, optimiser state, the epoch or step, the best validation metric so far, and the seed if you care about reproducing the run. Save state_dict() rather than the module, because pickling the object ties the file to a class path in your code, so a rename or a refactor makes every old checkpoint unloadable. Load with map_location so a GPU checkpoint opens on a CPU machine, and call model.load_state_dict before you trust a resumed run: a silent key mismatch is why some resumed runs start from random weights. The optimiser state is not optional, since Adam's moments are half of what makes a resume seamless.",
 6: "Training from scratch is the exception. Load a pretrained backbone, freeze its parameters so the first pass only trains the new head, replace the final layer to match your number of classes, then unfreeze the last block with a learning rate ten times smaller than the head's. Parameter groups are how you give different parts of the model different learning rates, and they are the difference between fine-tuning and destroying the pretrained features in the first epoch. Freezing still runs the forward pass through the frozen layers, so it saves gradient memory but not compute; if inference speed matters, that is a different job.",
 7: "A slow training run is usually not the model. It is the dataloader starved by a Python transform, a .item() or .cpu() inside the loop forcing a synchronisation with the device, or a batch too small to fill it. The profiler tells you which, by attributing time to CPU and device work separately. Read it top down: if the device is idle between steps, the input pipeline is the bottleneck and num_workers, pinned memory or a simpler transform is the fix. If the device is busy, the model or the batch size is. Optimising before measuring usually makes the wrong thing faster, and a faster dataloader that changes the augmentation silently changes the model.",
}

for _i, _body in _NEW_BODIES.items():
    PAGE["concepts"][_i]["body"] = _body

PAGE["concepts"] += [
 {"name": "Mixed precision: the cheapest speedup that still trains",
  "body": "Mixed precision runs the bulk of the arithmetic in float16 or bfloat16 while keeping a float32 copy of the weights, which roughly halves memory traffic and uses the tensor cores a modern GPU has. The pattern is autocast around the forward pass plus a gradient scaler, because float16 gradients underflow to zero: the scaler multiplies the loss up before backward and divides it back after, so small gradients survive. bfloat16 has the same exponent range as float32 and usually needs no scaler, which is why it is the safer default where the hardware supports it. Two things still need float32: the optimiser's own state and any reduction that sums many values, such as a loss across a long sequence.",
  "code": r'''import torch
from torch import nn

model = nn.Linear(512, 12).cuda()
opt = torch.optim.AdamW(model.parameters(), lr=3e-4)
scaler = torch.cuda.amp.GradScaler()          # not needed for bfloat16

for xb, yb in loader:
    xb, yb = xb.cuda(), yb.cuda()
    opt.zero_grad(set_to_none=True)
    with torch.autocast(device_type="cuda", dtype=torch.float16):
        loss = nn.functional.cross_entropy(model(xb), yb)
    scaler.scale(loss).backward()              # scale up before backward
    scaler.step(opt)                           # unscale, then step
    scaler.update()                            # adjust the scale for next time

# on CPU or for bfloat16: same autocast block, no scaler, plain loss.backward()''',
  "lang": "python"},
 {"name": "Gradient accumulation: a big batch on a small device",
  "body": "When the batch you want does not fit in memory, run several micro-batches, let the gradients accumulate in .grad, and step once. The loop is the same except the optimiser step and zero_grad move outside the inner loop, and the loss is divided by the number of accumulation steps so the summed gradient equals the gradient of the full batch. Batch norm breaks the illusion, because its statistics come from the micro-batch and not the effective batch, which is one reason layer norm is preferred in models trained this way. The other consequence is that learning rate schedules count optimiser steps, not micro-batches, so a scheduler that steps every batch will run the schedule k times too fast.",
  "code": r'''import torch
from torch import nn

accum = 4                                    # effective batch = accum * micro_batch
opt = torch.optim.AdamW(model.parameters(), lr=3e-4)
loss_fn = nn.functional.cross_entropy

opt.zero_grad(set_to_none=True)
for step, (xb, yb) in enumerate(loader):
    loss = loss_fn(model(xb), yb) / accum    # divide so the sum is the full-batch gradient
    loss.backward()

    if (step + 1) % accum == 0:
        opt.step()
        opt.zero_grad(set_to_none=True)      # clear only after the real step

# the scheduler, if you have one, steps here too, not inside the inner loop''',
  "lang": "python"},
 {"name": "Learning rate schedules: warmup, then decay",
  "body": "A constant learning rate is rarely the best choice. Warmup ramps it from near zero over the first few hundred steps, which stops the large early gradients from destroying a freshly initialised model, and it is close to mandatory for transformers. After that a decay, cosine or step, lets the model settle into a minimum instead of bouncing around it. The scheduler reads the optimiser's step count, so it must be stepped exactly once per optimiser step, which is a different place from the batch loop when you accumulate gradients. Plot the learning rate against the step once in your life: a schedule that looks sensible in code often turns out to reach its final value in the first epoch.",
  "code": r'''import torch
from torch import nn

opt = torch.optim.AdamW(model.parameters(), lr=3e-4)
total_steps = len(loader) * epochs
warmup = 200

def lr_lambda(step):
    if step < warmup:
        return (step + 1) / warmup
    progress = (step - warmup) / max(1, total_steps - warmup)
    return 0.5 * (1 + __import__("math").cos(3.141592653589793 * progress))

sched = torch.optim.lr_scheduler.LambdaLR(opt, lr_lambda)

for epoch in range(epochs):
    for xb, yb in loader:
        opt.zero_grad(set_to_none=True)
        loss = nn.functional.cross_entropy(model(xb), yb)
        loss.backward()
        opt.step()
        sched.step()                          # once per optimiser step

print("first lr", sched.get_last_lr())''',
  "lang": "python"},
]

PAGE["concepts"] += [
 {"name": "Reproducibility: the seeds you control and the ones you do not",
  "body": "A run is reproducible when the same code, data and seed give the same weights, and in PyTorch that takes four seeds and one flag: torch.manual_seed for the CPU, torch.cuda.manual_seed_all for every device, a numpy seed, and a Python random seed, because a DataLoader worker uses its own generator. torch.use_deterministic_algorithms(True) removes the last sources of nondeterminism in the kernels, at the cost of speed and, for some operations, an error telling you the deterministic version does not exist. Even then, a different GPU count, a different driver or a different batch order changes the result, so the practical goal is a run you can compare against another run on the same machine, not bit-exactness across the world.",
  "code": r'''import os, random
import numpy as np
import torch

def seed_everything(seed=0):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True)
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"   # required for deterministic cuBLAS

seed_everything(0)

g = torch.Generator()
g.manual_seed(0)
loader = torch.utils.data.DataLoader(dataset, batch_size=32, shuffle=True, generator=g,
                                     worker_init_fn=lambda wid: np.random.seed(0))

# a second run with the same seed gives the same first batch, which is the test
first = next(iter(loader))[0][0]
print(first)''',
  "lang": "python"},
 {"name": "Multi-GPU: DistributedDataParallel, and what it changes",
  "body": "One process per GPU is the model that works: launch with torchrun, each process initialises a process group, wraps its model in DistributedDataParallel, and every process reads a different shard of the data through a DistributedSampler. DDP averages gradients across processes on every backward, so the effective batch is the local batch times the number of processes, and the learning rate usually has to grow with it. Three details catch people. The sampler must be told the epoch with set_epoch, or every epoch shuffles identically. Only rank zero should write checkpoints and logs, or every process overwrites the same file. And the loss must be divided consistently, since DDP averages gradients and a per-process mean of a differently sized last batch is a silent bias.",
  "code": r'''import os
import torch
import torch.distributed as dist
from torch.nn.parallel import DistributedDataParallel as DDP

def main():
    dist.init_process_group("nccl")                 # launched with torchrun
    rank = dist.get_rank()
    torch.cuda.set_device(rank)

    model = Net().cuda()
    model = DDP(model, device_ids=[rank])

    sampler = torch.utils.data.DistributedSampler(dataset, shuffle=True)
    loader = torch.utils.data.DataLoader(dataset, batch_size=64, sampler=sampler)

    for epoch in range(epochs):
        sampler.set_epoch(epoch)                    # different shuffle per epoch
        for xb, yb in loader:
            loss = loss_fn(model(xb.cuda()), yb.cuda())
            loss.backward()
            opt.step()
            opt.zero_grad(set_to_none=True)

        if rank == 0:                               # one writer, not eight
            torch.save(model.module.state_dict(), f"ckpt-{epoch}.pt")

    dist.destroy_process_group()

# run: torchrun --nproc_per_node=8 train.py''',
  "lang": "python"},
 {"name": "Serving the model: script it, export it, then measure it",
  "body": "A trained module is not a deployable artefact on its own. torch.jit.script compiles the module to TorchScript, which runs without the Python interpreter and is the cheapest way to serve a model from C++ or a latency-sensitive Python service; torch.export produces an ahead-of-time graph that is the modern path and is stricter about dynamic shapes. ONNX export moves the model to another runtime entirely, which is what you do when the serving stack is not PyTorch. Whichever you choose, the export is a separate artefact that can be wrong: compare its outputs against eager mode on a fixed batch, check the dtype and device, and re-measure latency, because a scripted model is not automatically faster. The class definition still has to exist for loading unless you export to a format that carries the graph.",
  "code": r'''import torch
from torch import nn

class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc = nn.Linear(512, 12)

    def forward(self, x):
        return self.fc(x)

model = Net().eval()
example = torch.randn(1, 512)

scripted = torch.jit.script(model)              # compiles the Python module
torch.jit.save(scripted, "net.pt")
loaded = torch.jit.load("net.pt")

with torch.inference_mode():
    eager = model(example)
    jitted = loaded(example)
print("max difference", (eager - jitted).abs().max().item())

torch.onnx.export(model, example, "net.onnx", input_names=["x"], output_names=["logits"],
                  dynamic_axes={"x": {0: "batch"}, "logits": {0: "batch"}})''',
  "lang": "python"},
]

_MORE = {
 0: " If a tensor surprises you, print all three properties before reading the next line of code.",
 1: " The graph is a record of operations, not of values, so changing a value after the forward pass does not change the gradient.",
 2: " A module that holds another module as a plain attribute is invisible to .parameters(), which is why nn.ModuleList exists.",
 3: " Time one epoch of loading with the model removed: if it is most of the step time, no optimiser change will help.",
 4: " Set the mode explicitly at the top of the function that predicts, so the caller cannot leave it in the wrong state.",
 5: " Write the checkpoint path with the metric in the name, so the file you resume from is a decision rather than a guess.",
 6: " Check the head's input size against the backbone's output: a mismatch here is the most common fine-tuning error.",
 7: " Keep a one-batch benchmark in the repository, so a regression in step time is caught by a test rather than by a user.",
 8: " If the loss goes to NaN in the first steps, the scaler is the first thing to check, not the model.",
 9: " Print the effective batch size at the top of the run, because it is the number the learning rate was tuned for.",
 10: " Log the learning rate next to the loss; a schedule that ends too early looks exactly like a model that stopped improving.",
 11: " Put the seed in the run's config and in the checkpoint, so a result can be re-derived months later.",
 12: " A DDP run that is slower than one GPU is usually a dataloader or a per-batch synchronisation, not the all-reduce.",
 13: " Keep the eager model next to the exported one in the repository, so the comparison is a test rather than a memory.",
}

for _i, _sentence in _MORE.items():
    PAGE["concepts"][_i]["body"] = PAGE["concepts"][_i]["body"] + _sentence

PAGE["mistakes"] += [
 {"title": "Calling .item() inside the training loop",
  "wrong": "for xb, yb in loader:\n    loss = loss_fn(model(xb), yb)\n    running += loss.item()          # forces a device synchronisation every step\n    loss.backward()",
  "right": "for xb, yb in loader:\n    loss = loss_fn(model(xb), yb)\n    running += loss.detach()        # stays on the device, no sync\n    loss.backward()\n# read it once per epoch: (running / len(loader)).item()",
  "why": "A device kernel runs asynchronously; .item() has to wait for the whole queue to finish before it can return a Python float, so every call turns the pipeline into stop-and-wait. The loss is identical, the throughput is not. Accumulate the detached tensor and read it once, and the same applies to .cpu() and to printing a tensor inside the loop."},
 {"title": "Saving the model object instead of the state_dict",
  "wrong": "torch.save(model, \"model.pt\")\nmodel = torch.load(\"model.pt\")",
  "right": "torch.save({\"model\": model.state_dict(), \"opt\": opt.state_dict(), \"epoch\": epoch}, \"ckpt.pt\")\nckpt = torch.load(\"ckpt.pt\", map_location=\"cpu\")\nmodel.load_state_dict(ckpt[\"model\"])",
  "why": "Pickling the module stores a reference to the class path, so renaming or moving the class makes every old checkpoint unloadable, and loading executes code from the file. The state_dict is plain tensors with names, portable across refactors and safe to load with map_location. Saving the optimiser state as well is what makes a resume continue rather than restart."},
 {"title": "Keeping the graph alive by accumulating losses",
  "wrong": "losses = []\nfor xb, yb in loader:\n    loss = loss_fn(model(xb), yb)\n    losses.append(loss)             # every graph stays in memory\n    loss.backward()",
  "right": "losses = []\nfor xb, yb in loader:\n    loss = loss_fn(model(xb), yb)\n    losses.append(loss.detach())    # a value, not a graph\n    loss.backward()",
  "why": "A loss tensor holds the whole computation graph that produced it, so a list of them keeps every activation of every step alive and memory grows until the process dies. .detach() returns a tensor that shares the value but not the graph. The same leak appears when a validation metric is stored without detach or no_grad."},
 {"title": "Tuning the model when the dataloader is the bottleneck",
  "wrong": "for lr in (1e-4, 3e-4, 1e-3):\n    train(lr)                       # each run spends most of its time decoding JPEGs",
  "right": "with profile(activities=[ProfilerActivity.CPU, ProfilerActivity.CUDA]) as prof:\n    train_one_epoch()\nprint(prof.key_averages().table(sort_by=\"self_cuda_time_total\"))",
  "why": "If the device is idle between steps, the input pipeline is the limit and no hyperparameter will change the wall clock. The profiler shows device time against CPU time, which is the difference between a model problem and a loading problem. Fix the loader first, then tune, or you will tune against noise."},
]

PAGE["interview"] += [
 {"q": "What does autograd actually do?",
  "a": "It records every operation on a tensor that requires grad, building a graph as the forward pass runs, and backward walks that graph in reverse applying the chain rule to fill .grad on every leaf. The graph is freed after backward, gradients accumulate into .grad rather than replacing it, and torch.no_grad turns the recording off for work whose gradients you will never use."},
 {"q": "Why call zero_grad, and what happens if you forget?",
  "a": "Because backward adds into .grad instead of replacing it. Forgetting it means each step uses the sum of every gradient so far, so the effective learning rate grows through the epoch and the later batches dominate. The same accumulation is deliberate when you use gradient accumulation over micro-batches, where you step and clear once per effective batch."},
 {"q": "eval() versus no_grad()?",
  "a": "eval() changes behaviour: dropout off, batch norm using stored statistics. no_grad() changes bookkeeping: no graph is recorded, which saves memory and time. Inference needs both, and torch.inference_mode() is the faster replacement for no_grad in a served model. Forgetting eval() gives inconsistent predictions; forgetting no_grad() quietly allocates a graph per request."},
 {"q": "state_dict or the whole model?",
  "a": "state_dict. It is plain tensors keyed by name, so a refactor of the class does not break old files, and loading it does not execute arbitrary code from the checkpoint. Save the optimiser state, the epoch and the best metric alongside it, and load with map_location so a GPU checkpoint opens on a CPU machine."},
 {"q": "How do you make a training run reproducible?",
  "a": "Seed Python, numpy, torch and every CUDA device, pass a seeded generator to the DataLoader, and turn on deterministic algorithms. That gets you comparable runs on the same hardware. Bit-exactness across different GPU counts or drivers is not achievable in general, so compare runs on the same machine and record the seed with the result."},
 {"q": "What does num_workers change, and when does it hurt?",
  "a": "It loads batches in separate processes so the device is not waiting on Python transforms. It helps when decoding or augmentation is the bottleneck, and hurts when the dataset is tiny, when workers duplicate a large in-memory dataset, or when each worker opens its own database connection. Above zero, every worker needs its own seed or the augmentation is correlated across batches."},
 {"q": "How would you train a model that does not fit in one device's memory?",
  "a": "Reduce the per-step memory first: mixed precision, a smaller micro-batch with gradient accumulation, gradient checkpointing, or freezing part of the model. If it still does not fit, shard the model itself with pipeline or tensor parallelism, which is a much more invasive change than DDP, which only replicates the model and splits the data."},
 {"q": "What does mixed precision buy, and what does it cost?",
  "a": "Roughly half the memory traffic and a large speedup on tensor cores, at the cost of numerical care: float16 gradients underflow, so a loss scaler multiplies before backward and divides after, and reductions and optimiser state stay in float32. bfloat16 has float32's exponent range and usually needs no scaler, which makes it the safer default where it is supported."},
 {"q": "Why is .item() inside the training loop slow?",
  "a": "Because it forces a synchronisation: the device queue must finish before Python can read the number, so the pipeline stops every step. Accumulate detached tensors and read them once per epoch. The same applies to .cpu(), to printing a tensor, and to any branch in Python that depends on a tensor value."},
 {"q": "A model trains to 99 percent on train and 71 percent on validation. What do you do?",
  "a": "Treat it as overfitting and check the cheap things first: is the split honest, is augmentation applied only to training, is the validation set big enough to trust. Then regularise, add data or reduce capacity, and watch the validation curve rather than the training one. If validation is also close to the irreducible error for the task, the gap is not the problem."},
]
