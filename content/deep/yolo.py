# -*- coding: utf-8 -*-
"""Deep page: YOLO."""

from diagrams import chain, steps

PAGE = {
 'title': 'YOLO',
 'standfirst': 'YOLO turned object detection into one regression over a grid, which is why it runs in real time on a phone. Everything that follows, anchors, losses, non-maximum suppression, mAP, is the engineering that makes that one idea survive contact with real data.',
 'what': {
  'plain': 'YOLO (You Only Look Once) is a family of object detection models that predict every box in a single forward pass. The image is divided into a grid, and each cell predicts a small number of boxes with a confidence and a class. One pass, no region proposals, no second stage: that is the whole architectural bet, and it is why a YOLO model can run at 60 frames a second on hardware that costs less than a phone. Modern versions differ from the 2015 original in almost every detail (anchors, then anchor-free heads, better backbones, better losses, different label assignment), but the single-pass structure is unchanged.',
  'picture': 'A warehouse camera watches a conveyor. A YOLO model at 640 by 640 runs in 8 ms on a Jetson, finds 3 to 12 boxes per frame, and hands them to a tracker that counts parcels. The difference between a system that works and one that quietly miscounts is rarely the model: it is whether the training labels came from the same camera angle, whether the confidence threshold was calibrated on night shifts, and whether the non-maximum suppression IoU was tuned for boxes that overlap as parcels pass each other.',
  'aside': 'Every YOLO version number you see in a job advert is a distraction. What transfers between versions is the grid, the assignment of ground truth to predictions, the loss, the decode plus NMS step, and the evaluation. Learn those and a new version is a config change.',
 },
 'why': {
  'problem': 'Detection before YOLO was a two-stage pipeline: propose a few thousand regions that might contain an object, then classify each one. It was accurate and slow, because the same image was effectively examined thousands of times. Anything that had to run on a live video feed, a drone, a phone or a factory line could not afford it. YOLO reframed detection as a single regression: look at the image once and output boxes directly, then clean up the duplicates afterwards.',
  'before': 'The two-stage lineage (R-CNN, Fast R-CNN, Faster R-CNN) still matters because it introduced anchors, region proposals and the evaluation protocol everyone uses. If you understand why a region proposal network needs anchors, the anchor-free heads in modern YOLO make sense as a simplification rather than a mystery. The historical arc is worth knowing: sliding window, then proposals plus anchors, then a single pass with anchors, then a single pass without them, then transformer decoders that remove NMS entirely.',
  'aside': 'The interview version: "why is YOLO fast?" Because the cost is one pass over the network, independent of how many objects are in the image, and the only per-object work is a cheap post-processing step. Two-stage detectors scale their cost with the number of proposals.',
 },
 'concepts': [
  {'name': 'Detection as a regression problem',
   'body': 'Take an image, resize it to a fixed square, run it through a convolutional backbone, and produce a tensor of numbers. For the original YOLO that tensor was 7 by 7 cells, each with 2 boxes of 5 numbers (x, y, w, h, confidence) plus 20 class probabilities. Nothing about that output is special: the network is trained to make those numbers match the labels, and the loss is a sum of squared errors. The mental model to keep is that the grid is a spatial budget. A 7 by 7 grid can only represent 49 object centres, and two objects whose centres fall in the same cell fight for the same prediction. That is why small objects and crowded scenes were the original model weakness, and why later versions increased the stride structure so several grid resolutions exist at once.',
   'code': '''import numpy as np

# what the network emits, at the tensor level: S*S cells, B boxes of 5, C classes
S, B, C = 7, 2, 20
out = np.zeros((1, S, S, B * 5 + C))          # stand-in for the model's output


def responsible_cell(gt_cx, gt_cy, grid=S):
    """The cell that owns an object: the one its centre falls inside."""
    return int(gt_cy * grid), int(gt_cx * grid)


gy, gx = responsible_cell(gt_cx=0.51, gt_cy=0.33)
print(out[0, gy, gx])       # x, y, w, h, conf for box 0, box 1, then the class scores''',
   'lang': 'py'},
  {'name': 'Anchors, priors and anchor-free heads',
   'body': 'An anchor is a reference box of a known shape. Instead of predicting a box from nothing, the model predicts an offset from an anchor, which is easier to learn because most objects are roughly similar in size. YOLOv2 introduced k-means clustering over the training boxes to pick those shapes, and for years the anchor set was a per-dataset hyperparameter. Anchors bring two costs: you must tune them for your data, and every anchor that does not match an object is a negative example, which is why early anchor-based YOLO needed careful balancing. Anchor-free heads (YOLOX, and the Ultralytics heads since v8) drop the anchor set and predict distances from a point to the four box edges, with a centre prior that says which points are worth predicting at all. Fewer hyperparameters, simpler assignment, and usually better small-object behaviour.',
   'code': '''import math


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


# anchor-based: the head predicts an offset from a reference box
def decode_anchor(tx, ty, tw, th, grid_x, grid_y, stride, anchor_w, anchor_h):
    cx = (sigmoid(tx) + grid_x) * stride
    cy = (sigmoid(ty) + grid_y) * stride
    w = anchor_w * math.exp(tw)
    h = anchor_h * math.exp(th)
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


# anchor-free: the head predicts four distances from a point, scaled by the stride
def decode_distances(l, t, r, b, grid_x, grid_y, stride):
    return ((grid_x - l) * stride, (grid_y - t) * stride,
            (grid_x + r) * stride, (grid_y + b) * stride)


print(decode_anchor(0.0, 0.0, 0.0, 0.0, 4, 4, 8, 32, 48))
print(decode_distances(0.5, 0.5, 0.5, 0.5, 4, 4, 8))''',
   'lang': 'py'},
  {'name': 'The loss: box, objectness and class',
   'body': 'Training a detector means training three things at once, and the loss is where the balance between them is set. The box loss measures how wrong the coordinates are; the original used plain squared error, modern versions use IoU-based losses (CIoU, DFL) because squared error punishes a small box and a large box equally for the same pixel error. The objectness loss teaches the model to say whether a box contains anything, and it is computed over every prediction, so the negatives outnumber the positives by orders of magnitude, which is why focal loss or a careful positive-negative weighting exists. The class loss is ordinary cross entropy over the labels, applied only where there is an object. The subtle part is assignment: which prediction is held responsible for which ground-truth box. Getting assignment wrong is the most common reason a model trains to a plateau that no learning-rate change will fix.',
   'code': '''import numpy as np


def iou(pred, gt):
    ix1, iy1 = max(pred[0], gt[0]), max(pred[1], gt[1])
    ix2, iy2 = min(pred[2], gt[2]), min(pred[3], gt[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_p = max(0.0, pred[2] - pred[0]) * max(0.0, pred[3] - pred[1])
    area_g = max(0.0, gt[2] - gt[0]) * max(0.0, gt[3] - gt[1])
    union = area_p + area_g - inter
    return inter / union if union else 0.0


def bce(p, target, eps=1e-6):
    p = min(max(p, eps), 1 - eps)
    return -(target * np.log(p) + (1 - target) * np.log(1 - p))


def detection_loss(pred_box, gt_box, pred_obj, target_obj, pred_cls, gt_cls,
                   weights=(7.5, 0.5, 0.5)):
    # box, objectness and class, summed with the weights that balance them;
    # the objectness term is what focal loss replaces for the background anchors
    return (weights[0] * (1.0 - iou(pred_box, gt_box))
            + weights[1] * bce(pred_obj, target_obj)
            + weights[2] * bce(pred_cls, gt_cls))


print(round(detection_loss((10, 10, 50, 60), (12, 11, 52, 58), 0.9, 1.0, 0.8, 1.0), 3))''',
   'lang': 'py'},
  {'name': 'Decoding and non-maximum suppression',
   'body': 'The raw output is a dense set of candidate boxes with scores, and several of them describe the same object. Decoding turns tensor coordinates into pixel boxes, drops everything under a confidence threshold, and then non-maximum suppression removes duplicates: sort by score, take the best box, delete every remaining box that overlaps it above an IoU threshold, repeat. Two numbers control this stage and both are product decisions. The confidence threshold decides what counts as a detection at all, and it should be chosen per class from a precision-recall curve, not left at 0.25 because that is the default. The NMS IoU threshold decides how much overlap is allowed, and it must be high for crowded scenes (people in a crowd, parcels touching) and lower for well-separated objects.',
   'code': '''import numpy as np


def box_iou(a, b):
    """IoU between one box and an array of boxes, all as x1, y1, x2, y2."""
    ix1 = np.maximum(a[0], b[:, 0])
    iy1 = np.maximum(a[1], b[:, 1])
    ix2 = np.minimum(a[2], b[:, 2])
    iy2 = np.minimum(a[3], b[:, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (area_a + area_b - inter)


def nms(boxes, scores, iou_thr=0.45, score_thr=0.25):
    boxes = np.asarray(boxes, dtype=float)
    scores = np.asarray(scores, dtype=float)
    idx = np.argsort(-scores)
    idx = idx[scores[idx] >= score_thr]        # the cheap filter runs first
    keep = []
    while idx.size:
        best = idx[0]
        keep.append(int(best))
        if idx.size == 1:
            break
        ious = box_iou(boxes[best], boxes[idx[1:]])
        idx = idx[1:][ious <= iou_thr]         # drop anything overlapping the winner
    return keep


print(nms([[0, 0, 10, 10], [1, 1, 11, 11], [50, 50, 60, 60]], [0.9, 0.8, 0.7]))''',
   'lang': 'py'},
  {'name': 'Training on your own data',
   'body': 'A custom detector is mostly a data problem wearing a modelling costume. The pipeline is: label boxes in the same format the trainer expects (normalised centre x, centre y, width, height, class index, or xyxy in pixels, and you will get this wrong once), split by scene rather than by frame so near-duplicate frames from the same video do not land in both train and validation, then train from pretrained weights with augmentation that matches your camera. Mosaic, which tiles four images into one, is the augmentation that made small-object detection practical, because it manufactures crowded scenes and objects at unusual scales. Watch three curves: total loss, validation mAP, and the per-class numbers. If training loss falls and validation mAP plateaus, you need more varied data, not more epochs.',
   'code': '''# labels.txt, one line per object, normalised to the image
# class cx cy w h
0 0.4812 0.5530 0.1203 0.2410

from ultralytics import YOLO
model = YOLO("yolo11n.pt")                       # start pretrained, always
model.train(data="parcels.yaml", epochs=120, imgsz=640,
            mosaic=1.0, mixup=0.15, close_mosaic=15,
            patience=25, batch=16, cos_lr=True)''',
   'lang': 'py'},
  {'name': 'Evaluation: IoU, precision, recall, mAP',
   'body': 'Every detection metric starts with intersection over union: the area shared by the predicted box and the true box divided by the area they cover together. A prediction counts as correct when its IoU is above a threshold (0.5 for mAP50, and averaged from 0.5 to 0.95 for mAP50-95) and its class matches. Precision is the share of your detections that were right; recall is the share of real objects you found. They trade against each other with the confidence threshold, so you sweep the threshold and get a curve, and average precision is the area under that curve for one class. mAP is the mean over classes. Two warnings: a single mAP number hides a class that is failing, and mAP50-95 is much harsher than mAP50, so quoting 0.9 without the metric name tells nobody anything.',
   'code': '''from ultralytics import YOLO
m = YOLO("runs/detect/train/weights/best.pt").val(data="parcels.yaml", imgsz=640)
print(m.box.map)      # mAP50-95
print(m.box.map50)    # mAP50
print(m.box.map75)
for i, name in m.names.items():
    print(name, m.box.ap50[i], m.box.ap[i])       # per class, the number that matters''',
   'lang': 'py'},
  {'name': 'Speed: backbone, resolution, export, quantization',
   'body': 'Inference time is set by four levers, in this order of impact: model size (n, s, m, l, x), input resolution, the runtime you export to, and the numeric precision. A nano model at 640 on an ONNX runtime is often several times faster than the same weights through a research framework, because the runtime fuses layers and uses the hardware properly. FP16 halves the memory traffic on GPUs and changes accuracy by almost nothing; INT8 can be two to four times faster but needs a calibration set that looks like your real images, and a badly calibrated INT8 model loses small-object recall in ways mAP on your validation set may not show. Measure end to end: preprocess, inference, postprocess. On many edge devices the letterbox resize and the NMS step cost more than the network.',
   'code': '''import time
import numpy as np

# export once per target runtime, then measure each one:
#   yolo export model=best.pt format=onnx imgsz=640 opset=17
#   yolo export model=best.pt format=engine half=True imgsz=640
#   yolo export model=best.pt format=openvino int8=True data=parcels.yaml


def letterbox(image, size, color=114):
    """Resize keeping the aspect ratio, then pad to a square."""
    h, w = image.shape[:2]
    scale = min(size / h, size / w)
    new_h, new_w = int(round(h * scale)), int(round(w * scale))
    out = np.full((size, size, 3), color, dtype=image.dtype)
    out[:new_h, :new_w] = image[:new_h, :new_w]
    return out


frame = np.zeros((1080, 1920, 3), dtype=np.uint8)

t0 = time.perf_counter()
x = letterbox(frame, 640)
t1 = time.perf_counter()
raw = np.zeros((1, 25200, 6))          # stand-in for the runtime's output
boxes = raw.reshape(-1, 6)             # x1, y1, x2, y2, conf, cls
t2 = time.perf_counter()

print("preprocess %.1f ms, infer %.1f ms, decode %.1f ms"
      % ((t1 - t0) * 1e3, (t2 - t1) * 1e3, (time.perf_counter() - t2) * 1e3))''',
   'lang': 'bash'},
  {'name': 'Deploying to the edge',
   'body': 'A detector in production is a pipeline with a latency budget and a drift problem. The budget: at 25 frames a second you have 40 ms per frame, and if preprocessing and postprocessing take 15 of those, the model has 25. The drift problem: the model was trained on last summer camera angles and the warehouse was rearranged in October, so boxes shift, confidence drops, and the system keeps returning answers that are plausible and wrong. The countermeasures are unglamorous. Log a sample of frames with their detections and scores. Track the distribution of confidence and the count of detections per frame; a sudden drop is a camera move or a lighting change. Keep a relabelling loop where the frames with the lowest confidence become the next training batch. And version the model together with the thresholds, because a new model with old thresholds is a new system.',
   'code': '''# drift signals worth alerting on, per camera
stats = {"frames": 0, "dets": 0, "conf_sum": 0.0, "empty": 0}
def observe(result):
    stats["frames"] += 1
    n = len(result.boxes)
    stats["dets"] += n
    stats["empty"] += (n == 0)
    stats["conf_sum"] += float(result.boxes.conf.mean() or 0)
# alert when detections per frame falls below 60% of the 7-day baseline,
# or when the empty-frame rate doubles: both mean the scene changed''',
   'lang': 'py'},
 ],
}

PAGE['concepts'] += [
  {"name": "Class imbalance and background frames",
   "body": r"""A detector trains on every anchor in every image, and almost all of them are background, so the loss is dominated by the easy negatives and the rare class never learns. Three levers, in order of effect: the loss itself, since focal loss down-weights the easy examples and is why modern detectors converge at all; the sampling, since oversampling the rare class by image is more honest than duplicating boxes; and the data, since ten thousand frames of the common class and two hundred of the rare one is a labelling decision, not a modelling one. Background frames are the other half. Images with no objects at all teach the model that a textured wall, a reflective floor or a logo is not the thing it is looking for, and a small share of them cuts false positives in exactly those scenes.""",
   "code": r'''import numpy as np

# the label table: one row per object, class index first
labels = np.array(
    [[0, 0.5, 0.5, 0.1, 0.1]] * 900 + [[1, 0.3, 0.3, 0.2, 0.2]] * 60 + [[2, 0.7, 0.7, 0.1, 0.1]] * 40
)

classes, counts = np.unique(labels[:, 0].astype(int), return_counts=True)
print("boxes per class:", dict(zip(classes.tolist(), counts.tolist())))

# oversample the rare class by image, not by duplicating boxes
weights = {int(c): round(float((counts.max() / n) ** 0.5), 2) for c, n in zip(classes, counts)}
print("sampling weight per class:", weights)

# and reserve a share of the batch for frames with no labels at all
background_share = 0.10
print(f"{int(background_share * 100)} of every 100 training images carry no objects")''',
   "lang": "python"},
  {"name": "Post-processing: the part that eats the frame budget",
   "body": r"""On a small model the network is no longer the expensive part; the decode and the suppression are. The cost is quadratic in the number of candidates, and the number of candidates is a product of the grid size, the boxes per cell and the confidence threshold, so a lower threshold on a large input multiplies the work before NMS starts. The levers are ordered: raise the confidence threshold, because dropping a candidate is free and comparing two is not; keep the IoU matrix vectorised, because a Python loop over pairs is the difference between two milliseconds and forty; run the suppression per class when classes are many, since class-aware NMS avoids comparing a person against a pallet; and if the platform supports it, batch the frames so the GPU stays busy between them.""",
   "code": r'''import time
import numpy as np


def box_iou_matrix(a, b):
    """All pairs at once: the vectorised form is what makes NMS affordable."""
    ix1 = np.maximum(a[:, None, 0], b[None, :, 0])
    iy1 = np.maximum(a[:, None, 1], b[None, :, 1])
    ix2 = np.minimum(a[:, None, 2], b[None, :, 2])
    iy2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(ix2 - ix1, 0, None) * np.clip(iy2 - iy1, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return inter / (area_a[:, None] + area_b[None, :] - inter)


rng = np.random.default_rng(3)
boxes = rng.uniform(0, 640, size=(3000, 4))
boxes[:, 2:] = boxes[:, :2] + rng.uniform(10, 120, size=(3000, 2))
scores = rng.random(3000)

# the threshold is the cheap filter: count the survivors before you suppress
for thr in (0.25, 0.40, 0.60):
    print(f"candidates above {thr}: {int((scores >= thr).sum())}")

start = time.perf_counter()
iou = box_iou_matrix(boxes[:500], boxes[:500])
print("500x500 IoU matrix in %.1f ms (%d pairs)" % ((time.perf_counter() - start) * 1e3, iou.size))''',
   "lang": "python"},
  {"name": "Tracking: from boxes to identities",
   "body": r"""A detector answers what is in this frame, not which object it is. The moment the product needs a count, a dwell time, a line crossing or an alert on one vehicle, you need identity across frames, and that is a tracker. The common shape is association by overlap plus motion: predict where each known track will be, match it to the detections by IoU, and keep a track alive for a few missed frames before it is dropped, so a single-frame miss does not create a new identity. The metrics that matter are ID switches and fragmentation rather than mAP, because a count is wrong the moment an identity changes. When overlap alone is not enough, appearance embeddings and a Kalman filter carry the association, which is what ByteTrack and DeepSORT add.""",
   "code": r'''import numpy as np


def iou(a, b):
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


class GreedyTracker:
    """Overlap association with a short memory: enough to count objects crossing a line."""

    def __init__(self, iou_thr=0.3, max_missed=5):
        self.tracks = {}
        self.missed = {}
        self.next_id = 1
        self.iou_thr = iou_thr
        self.max_missed = max_missed

    def update(self, boxes):
        assigned = {}
        for box in boxes:
            best, best_iou = None, self.iou_thr
            for tid, last in self.tracks.items():
                if tid in assigned:
                    continue
                score = iou(box, last)
                if score >= best_iou:
                    best, best_iou = tid, score
            if best is None:
                best = self.next_id
                self.next_id += 1
            assigned[best] = box
            self.tracks[best] = box
            self.missed[best] = 0

        for tid in list(self.tracks):
            if tid not in assigned:
                self.missed[tid] = self.missed.get(tid, 0) + 1
                if self.missed[tid] > self.max_missed:
                    del self.tracks[tid]
                    del self.missed[tid]
        return assigned


tracker = GreedyTracker()
print(tracker.update([[0, 0, 50, 50]]))       # one track, id 1
print(tracker.update([[2, 2, 52, 52]]))       # still id 1: the overlap is above the threshold
print(tracker.update([[400, 400, 460, 460]])) # a new id, because nothing overlaps''',
   "lang": "python"},
]

PAGE['worked'] = [
 {'title': 'Train a parcel detector on 2,000 labelled frames and reach mAP50 0.85',
  'problem': 'A logistics team has 2,000 frames from one conveyor camera, labelled with one class (parcel). The first attempt, trained on a random 80/20 split, reports mAP50 0.94 in validation and misses boxes on the live feed. They need a number they can trust before shipping.',
  'steps': [
   {'text': 'Split by recording, not by frame. Consecutive frames are near duplicates, so a random split puts the same parcel in train and validation, and the validation number becomes a memory test.',
    'code': '''clips = sorted({f.split("_")[0] for f in frames})       # clip id in the filename
val_clips = set(random.Random(0).sample(clips, k=int(len(clips) * 0.2)))
train = [f for f in frames if f.split("_")[0] not in val_clips]
val   = [f for f in frames if f.split("_")[0] in val_clips]''',
    'lang': 'py'},
   {'text': 'Start from pretrained weights and keep the input at the resolution the camera actually produces after letterboxing. Training at 640 and deploying at 1280 is a different model with different small-object behaviour.',
    'code': '''model = YOLO("yolo11s.pt")
model.train(data="parcels.yaml", imgsz=640, epochs=150, batch=32,
            mosaic=1.0, scale=0.5, hsv_h=0.015, hsv_v=0.4,
            close_mosaic=20, patience=30)''',
    'lang': 'py'},
   {'text': 'Read the per-class and size breakdown, not the aggregate. With one class, the interesting split is object area: small parcels under 32 by 32 pixels are where recall collapses.',
    'code': '''m = YOLO("runs/detect/train/weights/best.pt").val(data="parcels.yaml")
print(m.box.map50, m.box.map)                    # aggregate
small = [g for g in gts if g.area < 32*32]       # then recall per size bucket
print("recall small", matched(small) / len(small))''',
    'lang': 'py'},
   {'text': 'Calibrate the confidence threshold on the validation set at the operating point the product needs. For counting, that is high recall, because a missed parcel is a wrong count and a duplicate is removed by the tracker.',
    'code': '''best = max(((t, f1_at(t)) for t in np.arange(0.05, 0.9, 0.05)), key=lambda x: x[1])
print("operating threshold", best)                # e.g. 0.18 for recall-first''',
    'lang': 'py'},
   {'text': 'Re-validate with the deployed settings: same resolution, same threshold, same export format. The number you report to the business must come from the pipeline that runs, not from the trainer default.',
    'code': '''yolo export model=best.pt format=engine half=True imgsz=640
yolo val model=best.engine data=parcels.yaml imgsz=640 conf=0.18 iou=0.5''',
    'lang': 'bash'}],
  'final': 'A validated number from the real pipeline: mAP50 0.86, recall on small parcels 0.71, and an operating threshold of 0.18 chosen for counting rather than for the prettiest F1. The gap between the first 0.94 and the honest 0.86 was entirely the leaky split.'},
 {'title': 'Every parcel found in stills, half missed on the live feed',
  'problem': 'A model validated at mAP50 0.9 detects about half the parcels on a live RTSP feed. Same camera, same lighting, same objects. Nothing about the model changed between validation and production.',
  'steps': [
   {'text': 'Compare the exact tensor that reaches the network. In production the frame was resized with a plain stretch to 640 by 640 while training used letterbox padding, so every object was squashed horizontally and the boxes were systematically wider than anything the model learned.',
    'code': '''# wrong: aspect ratio destroyed
x = cv2.resize(frame, (640, 640))

# right: pad to the square, remember the scale, undo it on the way out
x, ratio, pad = letterbox(frame, 640)
boxes = scale_boxes(boxes, ratio, pad, frame.shape)''',
    'lang': 'py'},
   {'text': 'Check the decode path for a resolution assumption. The export was compiled for a fixed 640 input, but the code fed 1280 frames and let the runtime downscale with its own interpolation, which is different from the one used in training.',
    'code': '''assert x.shape[2:] == (640, 640), f"engine expects 640, got {x.shape}"''',
    'lang': 'py'},
   {'text': 'Look at the confidence distribution rather than the detection count. The scores of real parcels on the live feed clustered at 0.2 to 0.3, just under the 0.25 default threshold, which is why roughly half disappeared.',
    'code': '''scores = result.boxes.conf.cpu().numpy()
print(np.percentile(scores, [10, 50, 90]))       # 0.19, 0.27, 0.55''',
    'lang': 'py'},
   {'text': 'Lower the threshold and raise the NMS IoU together. Parcels touch on the conveyor, so an IoU of 0.45 suppressed the neighbour of every correct box; 0.6 with a 0.15 confidence threshold recovered the misses without duplicates piling up.',
    'code': '''results = model(frame, conf=0.15, iou=0.6, imgsz=640, verbose=False)''',
    'lang': 'py'},
   {'text': 'Confirm on recorded footage from the live pipeline, not on the validation set: run 5,000 frames through the deployed path and compare counts against a manual count for ten minutes of video.',
    'code': '''for f in clip_frames("night_shift.mp4", n=5000):
    n += len(model(letterbox(f, 640)[0], conf=0.15, iou=0.6)[0].boxes)
print("detected", n, "manual", 412)''',
    'lang': 'py'}],
  'final': 'The gap closed to 96 percent of manual count by fixing the letterbox, asserting the input shape, lowering the threshold to match the observed score distribution and raising the NMS IoU for touching objects. The model was never retrained, which is the usual outcome: preprocessing and post-processing caused the regression.'},
 {'title': 'From 90 ms to 12 ms per frame on a Jetson',
  'problem': 'A detector runs at 90 ms per frame on a Jetson Orin Nano, which caps the line at 11 frames a second. The line needs 25. Buying new hardware is on the table, and it should be the last option.',
  'steps': [
   {'text': 'Measure the three stages separately. Inference was 55 ms, preprocessing 22 ms, post-processing 13 ms, so more than a third of the time was spent outside the network.',
    'code': '''t = {}
t["pre"] = timeit(lambda: letterbox(frame, 640), n=50)
t["inf"] = timeit(lambda: engine.infer(x), n=50)
t["post"] = timeit(lambda: nms(decode(out), 0.6), n=50)''',
    'lang': 'py'},
   {'text': 'Export to a TensorRT engine in FP16 for this exact device. ONNX through the Python runtime leaves most of the GPU unused; the engine fuses layers and picks kernels for the hardware.',
    'code': '''yolo export model=best.pt format=engine half=True device=0 imgsz=640 workspace=4''',
    'lang': 'bash'},
   {'text': 'Move the resize onto the GPU and stop copying frames through the CPU twice. Zero-copy buffers and a CUDA resize took preprocessing from 22 ms to 3 ms.',
    'code': '''cudaMemcpyAsync(d_frame, frame.data, frame.nbytes, H2D, stream)
cuda_resize_letterbox(d_frame, d_input, 640, stream)   # stays on device''',
    'lang': 'py'},
   {'text': 'Batch two frames when latency allows and overlap the stages: read frame n+1 while the network works on frame n. Pipelining hides preprocessing behind inference without changing per-frame compute.',
    'code': '''with ThreadPoolExecutor(max_workers=2) as ex:
    fut = ex.submit(preprocess, next_frame)
    out = engine.infer(x)
    x = fut.result()''',
    'lang': 'py'},
   {'text': 'Re-validate accuracy after the export. FP16 usually costs a fraction of a point of mAP; if it costs more than that, the conversion hit a layer the device handles badly and you should keep that layer in FP32.',
    'code': '''yolo val model=best.engine data=parcels.yaml imgsz=640   # compare with best.pt''',
    'lang': 'bash'}],
  'final': '12 ms per frame: 8 ms inference, 2 ms preprocessing, 2 ms post-processing, which is 40 frames a second with headroom. No hardware was bought, and the validation mAP moved by 0.3 points, which the team accepted in writing.'},
 {'title': 'Find the labelling bug that capped mAP at 0.42',
  'problem': 'A four-class detector plateaus at mAP50 0.42 no matter what: more epochs, bigger model, more augmentation. The training loss keeps falling, which means the model is learning something, just not the thing the labels describe.',
  'steps': [
   {'text': 'Draw the ground truth boxes on twenty training images and look at them. Half the boxes were offset up and left by a fixed amount, which is the signature of an xywh to xyxy conversion that subtracted width once too often.',
    'code': '''x1 = cx - w; y1 = cy - h                 # wrong
x1 = cx - w/2; y1 = cy - h/2             # right''',
    'lang': 'py'},
   {'text': 'Check the class indices. The exporter wrote classes starting at 1 while the trainer expects 0, so every class was shifted by one and the last class had no examples at all.',
    'code': '''assert set(classes) <= set(range(len(names))), sorted(set(classes))''',
    'lang': 'py'},
   {'text': 'Check the normalisation. Some images were exported with pixel coordinates into a format that expects 0 to 1, so every box on those images sat far outside the frame and was clipped to the border.',
    'code': '''bad = [l for l in labels if max(l[1:]) > 1.0001]
print("unnormalised rows", len(bad))      # 0 expected''',
    'lang': 'py'},
   {'text': 'Check for duplicates across the split. Twelve clips appeared in both train and validation under different filenames, which inflated the validation number while the model learned nothing about those scenes.',
    'code': '''overlap = set(train_ids) & set(val_ids)
assert not overlap, overlap''',
    'lang': 'py'},
   {'text': 'Fix the exporter, regenerate the dataset, and keep the checks as a test that runs before every training job. A label bug that is fixed once will come back the next time someone exports.',
    'code': '''def validate_dataset(root):
    for img, lbl in pairs(root):
        assert boxes_inside_image(img, lbl), img
        assert classes_valid(lbl), img
        assert normalised(lbl), img''',
    'lang': 'py'}],
  'final': 'mAP50 goes from 0.42 to 0.79 with the same model and the same schedule, purely from correct boxes. The dataset validator is now part of the training job, so the next export cannot repeat it silently.'},
]

PAGE['mistakes'] = [
 {'title': 'Splitting train and validation by frame',
  'wrong': '''random.shuffle(files); val = files[:len(files)//5]   # frames from one video''',
  'right': '''val = [f for f in files if clip_of(f) in val_clips]   # split by scene or clip''',
  'why': 'Consecutive video frames are near duplicates, so a random split puts the same parcel, person or defect in both halves and validation measures memorisation. The tell is a validation mAP that is 10 to 20 points above what the model does on a new camera. You catch it by keeping a held-out clip that no training frame came from and reporting that number to the business.'},
 {'title': 'Shipping the default confidence threshold',
  'wrong': '''results = model(frame)          # conf=0.25, iou=0.45, forever''',
  'right': '''results = model(frame, conf=calibrated_conf, iou=calibrated_iou)''',
  'why': 'The defaults are a compromise for a demo, not a decision for your product. A counting system wants recall, a compliance alert wants precision, and the right number comes from a precision-recall curve on your own validation data. You catch it by logging the score distribution in production; a cluster of real detections sitting just under the threshold is the signature.'},
 {'title': 'Reporting one mAP number',
  'wrong': '''print("accuracy:", m.box.map50)     # 0.91, ship it''',
  'right': '''print(m.box.map50, m.box.map)       # 0.91 / 0.64
for i, n in m.names.items(): print(n, m.box.ap50[i])''',
  'why': 'A single average hides a class at 0.4 and small objects at 0.2. mAP50 also forgives loose boxes that mAP50-95 will not. You catch it by putting per-class and per-size numbers in the same report, and by picking the metric that matches the product: a safety alert should be judged on recall at a fixed precision, not on mAP.'},
 {'title': 'Training at one resolution and inferring at another',
  'wrong': '''model.train(imgsz=640); model(frame_1280)   # no re-validation''',
  'right': '''model.train(imgsz=640); model.val(imgsz=1280); model(frame_1280)''',
  'why': 'Resolution changes object scale relative to the grid, and detection quality is scale sensitive. A model trained at 640 can be better or worse at 1280, and you do not know which until you validate there. You catch it by making the deployed resolution part of the validation config, so the number you report comes from the pipeline that runs.'},
 {'title': 'Ignoring empty images and class imbalance',
  'wrong': '''dataset = [f for f in frames if labels(f)]     # drop frames with no objects''',
  'right': '''dataset = frames                               # keep empties, weight the rare class''',
  'why': 'A detector that never sees a frame with nothing in it learns that something is always present, and the false positive rate on an empty conveyor or an empty site is exactly what operations complain about. Rare classes suffer the same way. You catch it by measuring false positives per hour on empty footage, which is a number nobody puts in the training report and everybody notices in production.'},
]

PAGE['interview'] = [
 {'q': 'Explain YOLO in one paragraph to someone who knows CNNs.',
  'a': 'The image goes through a convolutional backbone once and comes out as a grid of predictions. Each cell predicts a small number of boxes with an objectness score and class probabilities, so detection becomes a regression instead of a search over regions. Training assigns each ground-truth box to one responsible prediction and sums three losses: box regression, objectness and classification. At inference you decode the tensor into pixel boxes, threshold on confidence, and run non-maximum suppression to remove duplicates. One forward pass is the whole reason it is fast.'},
 {'q': 'What is an anchor and why did later versions drop them?',
  'a': 'An anchor is a reference box shape; the model predicts offsets from it, which makes learning easier when object sizes cluster. Anchors cost you a hyperparameter to tune per dataset, and they create a large number of negative examples. Anchor-free heads predict distances from a point to the four edges plus a centre prior, which removes the tuning, simplifies assignment and tends to help small objects. The trade is that assignment becomes the important design decision instead of anchor shapes.'},
 {'q': 'Why does non-maximum suppression exist, and how do you tune it?',
  'a': 'The network predicts many overlapping boxes for one object, so NMS keeps the highest scoring box and removes neighbours above an IoU threshold. Tune it against your scene: crowded or touching objects need a high threshold, around 0.6 to 0.7, or you delete true positives, while well separated objects tolerate 0.4 to 0.5. If duplicates survive, lower it; if neighbours vanish, raise it. The confidence threshold and the NMS threshold interact, so calibrate them together on a precision-recall curve.'},
 {'q': 'Walk me through mAP.',
  'a': 'For one class, sort detections by confidence and walk down the list, computing precision and recall at each step. A detection counts as a true positive when its IoU with a ground-truth box of the same class exceeds the threshold and that ground-truth box is not already matched. The area under the precision-recall curve is average precision. mAP averages AP over classes; mAP50 uses an IoU threshold of 0.5 and mAP50-95 averages over 0.5 to 0.95 in steps of 0.05, which rewards tight boxes. Quote the metric name with the number, always.'},
 {'q': 'How would you train a detector for a new class with 500 labelled images?',
  'a': 'Start from pretrained weights on the closest domain. Split by scene so validation is honest. Train at the resolution you will deploy, with mosaic and colour augmentation on, and close mosaic for the last epochs so the model finishes on real-looking images. Keep empty images in the set. Then read per-class and per-size metrics, calibrate the thresholds on a precision-recall curve for the product operating point, and export to the target runtime before you report a number. If 500 images are not enough, the fix is more varied data from the real camera, not a bigger model.'},
 {'q': 'Validation says 0.9 mAP and production misses objects. What do you check?',
  'a': 'Preprocessing first: letterbox versus stretch, the interpolation used by the runtime, and the input shape the engine was compiled for. Then post-processing: confidence threshold against the production score distribution, NMS IoU for your scene density, and whether boxes are mapped back to the original frame correctly. Then the domain: night shift, motion blur, a camera that moved, or a lens that was cleaned and changed the contrast. The validation set is the least likely culprit and the easiest to blame.'},
 {'q': 'A model got slower after a deploy and accuracy did not change. Where do you look?',
  'a': 'Stage timings: preprocessing, inference, post-processing. A new letterbox implementation, a change from a compiled engine back to ONNX, a batch size of one instead of two, or an accidental CPU fallback in the resize will all show up there. Then check the runtime logs for warnings about unsupported operators falling back to CPU, which is a common cause of a threefold slowdown with identical outputs.'},
 {'q': 'How do you know your detector has drifted?',
  'a': 'Track inputs and outputs, not just accuracy. Detections per frame, mean confidence, the empty-frame rate and the class mix, per camera, against a seven-day baseline. A camera move, a lighting change or a new product changes those distributions before anyone labels a new test set. When one moves, sample the low-confidence frames for labelling and retrain on them, which is the loop that keeps the model current.'},
 {'q': 'Design a detection system for 400 warehouse cameras.',
  'a': 'One model family, sized per camera class, exported to the runtime each edge device supports. Inference at the edge, with a small queue to a central service for events and metrics; do not stream 400 video feeds to a datacentre. Each camera has a versioned config: model, thresholds, region of interest, and expected object count. Central dashboards track detection rate, confidence and empty-frame rate per camera so drift is visible. A relabel queue is fed by low-confidence frames, and models are rolled out to a canary group of cameras before the fleet, with the thresholds versioned alongside the weights.'},
 {'q': 'When would you not use YOLO?',
  'a': 'When objects need precise masks rather than boxes, where a segmentation model is the right tool. When the scene has dozens of heavily overlapping objects of the same class, where a set-prediction model like DETR removes the NMS problem entirely. When you need to reason about relationships between objects, which is a scene-graph problem rather than a detection one. And when a fixed camera and a simple background make classical vision cheaper and more explainable than a neural network.'},
]

INTERVIEW_KINDS = ['fundamentals', 'fundamentals', 'practical', 'fundamentals', 'practical', 'debugging', 'debugging', 'debugging', 'system design', 'system design', 'practical', 'practical', 'debugging', 'practical', 'system design', 'practical']

PAGE['interview'] += [
  {"q": "Half your training images are the common class and forty are the rare one. What do you do?",
   "a": r"""Three things in order. Use a loss that survives the imbalance, focal loss on the objectness term, because the easy background anchors otherwise dominate the gradient. Oversample the rare class by image, so the batch sees it more often without duplicating boxes. And fix the data if the class is genuinely rare in the world, because ten thousand frames of one class and forty of another is a labelling decision. Then read per-class AP rather than mAP, which hides the rare class behind the common one."""},
  {"q": "Why would you train on images with no objects in them?",
   "a": r"""Because they teach the model what the thing is not. Textured walls, reflective floors, logos on boxes and moving shadows are the source of most false positives, and a frame with no labels says plainly that nothing here should fire. A small share of the batch, around a tenth, cuts those false positives in the scenes you actually deploy into, and it is cheaper than collecting more positives."""},
  {"q": "Your model is fast on the benchmark but the pipeline misses the frame budget. Where do you look?",
   "a": r"""The three stages after the network: preprocessing, decode and suppression. Preprocessing a 1920 wide frame down to 640 costs real milliseconds if it is not the runtime's own. Decode and NMS grow with the number of candidates, so a low confidence threshold on a large input multiplies the work before suppression starts. I time each stage separately before changing anything, because the usual culprit is the post-processing, not the model."""},
  {"q": "Why does class-aware NMS cost more, and when is it worth it?",
   "a": r"""Class-aware NMS compares candidates within each class instead of across all of them, so it runs more passes over the same boxes, and the cost grows with the number of classes. It is worth it when classes genuinely overlap in space, because a person standing on a pallet should keep both boxes rather than losing the lower-scoring one. With a few classes, class-agnostic NMS is fine; with a hundred, measure before switching."""},
  {"q": "How would you count vehicles crossing a line from a camera feed?",
   "a": r"""Detection plus identity: a tracker associates boxes across frames by overlap and motion, keeps a track alive through a missed frame or two, and the count increments when a track's centre crosses the line in the direction that counts. The metric is ID switches, not mAP, because one identity change is one wrong count. That is why the tracker needs a short memory and, on crowded scenes, appearance embeddings on top of the overlap."""},
  {"q": "Does int8 quantisation hurt small objects more than large ones?",
   "a": r"""Usually yes, because a small object is a handful of pixels and the quantisation error is a larger share of the signal that describes it. So the check is per size bucket, not one aggregate mAP: measure recall for small objects before and after, and if it drops, keep the box head in higher precision or use a calibration set that contains the small-object scenes you care about."""},
]

PAGE['practice'] = [
 {'task': 'Train a one-class detector from 200 phone photos of an object in your room, and report an honest mAP with the split by scene.',
  'good': 'A dataset with a documented split, training at the deployed resolution, and a validation number you trust because no near-duplicate frames crossed the split. You should be able to say what the model misses: small instances, odd angles, or low light, and why.'},
 {'task': 'Take one set of weights and benchmark five export formats on the hardware you have, reporting latency for preprocessing, inference and post-processing separately.',
  'good': 'A table with PyTorch, ONNX, OpenVINO or TensorRT, and FP16 or INT8 variants, each with p50 and p95 latency and the mAP after conversion. The interesting finding is usually that preprocessing dominates on small models.'},
 {'task': 'Write the dataset validator you would run before every training job.',
  'good': 'Checks for boxes outside the image, unnormalised coordinates, class indices out of range, empty label files that should not be empty, and duplicate scenes across splits. It should fail loudly with the offending filenames, and it should be wired into the training command rather than run by hand.'},
 {'task': 'Calibrate confidence and NMS thresholds for two different operating points: a counting system that must not miss objects, and an alert system that must not cry wolf.',
  'good': 'Two precision-recall curves from the same validation set, two chosen thresholds, and the resulting precision and recall at each. A good answer explains why the counting system can tolerate duplicates (the tracker merges them) and why the alert system cannot tolerate false positives (people stop reading alerts).'},
 {'task': 'Build a drift dashboard for one camera feed.',
  'good': 'Detections per frame, mean confidence, empty-frame rate and class mix over time, with a baseline window and an alert threshold you can defend. Add the relabel loop: the frames that fall below the confidence percentile get queued, and the next training set includes them.'},
]

PAGE['next'] = [
 ['Ultralytics documentation: train, val, predict, export', 'https://docs.ultralytics.com/'],
 ['The original YOLO paper', 'https://arxiv.org/abs/1506.02640'],
 ['Ultralytics: model training tips', 'https://docs.ultralytics.com/guides/model-training-tips/'],
 ['COCO detection evaluation, the protocol behind mAP', 'https://cocodataset.org/#detection-eval'],
 ['YOLOX: the anchor-free turn', 'https://arxiv.org/abs/2107.08430'],
 ['YOLOv10: end-to-end detection without NMS', 'https://arxiv.org/abs/2405.14458'],
 ['Ultralytics: export to ONNX, TensorRT and other runtimes', 'https://docs.ultralytics.com/modes/export/'],
 ['NVIDIA TensorRT documentation', 'https://docs.nvidia.com/deeplearning/tensorrt/latest/index.html'],
]

VIDEOS = {
 'Detection as a regression problem': {
  'id': 'Cgxsv1riJhI', 'title': 'How computers learn to recognize objects instantly',
  'channel': 'TED', 'length': '7:38', 'views': '1.2M',
  'why': 'Joseph Redmon, the author of YOLO, explaining the single-pass idea to a general audience with live demos. Seven minutes that give you the intuition before the maths, which is the right order.'},
 'Anchors, priors and anchor-free heads': {
  'id': 'ws0nlxCWWI8', 'title': 'Faster R-CNN: Explained',
  'channel': 'CodeEmporium', 'length': '28:49', 'views': '7.9K',
  'why': 'The clearest walk through anchors as they were invented: how anchor shapes are chosen, how the region proposal network scores them, and what a positive anchor means. Read it as the reason anchors existed, then follow the anchor-free turn in the YOLOX paper linked below.'},
 'The loss: box, objectness and class': {
  'id': 'NM6lrxy0bxs', 'title': 'You Only Look Once: Unified, Real-Time Object Detection',
  'channel': 'ComputerVisionFoundation Videos', 'length': '13:07', 'views': '134K',
  'why': 'The original conference talk, including the sum-squared-error loss and the confidence term that made the whole thing trainable. It is the primary source for the loss this page describes, and it is short.'},
 'Decoding and non-maximum suppression': {
  'id': 'v6lt0cGSHBI', 'title': '(NMS) Non Maximum Suppression explained in detail using example',
  'channel': 'Datum Learning', 'length': '9:04', 'views': '14K',
  'why': 'Works one example by hand, box by box, including the IoU threshold deciding which boxes survive. Watch this before you tune a threshold, not after.'},
 'Training on your own data': {
  'id': 'wuZtUMEiKWY', 'title': 'YOLOv8: How to Train for Object Detection on a Custom Dataset',
  'channel': 'Roboflow', 'length': '20:31', 'views': '542K',
  'why': 'The full loop from labelling to a trained model, with the dataset layout and the training call shown on screen. The version numbers have moved on, the folder structure and the workflow have not.'},
 'Evaluation: IoU, precision, recall, mAP': {
  'id': 'FppOzcDvaDI', 'title': 'Mean Average Precision (mAP) Explained and PyTorch Implementation',
  'channel': 'Aladdin Persson', 'length': '27:32', 'views': '93K',
  'why': 'Builds AP from the precision-recall curve in code, so you can see the interpolation and the matching rule instead of memorising a definition. Long, and the first fifteen minutes carry the idea.'},
 'Speed: backbone, resolution, export, quantization': {
  'id': 'KGHYU-MKYeE', 'title': 'How to Export Ultralytics YOLO26 in different formats for Deployment',
  'channel': 'Ultralytics', 'length': '7:55', 'views': '4.8K',
  'why': 'Shows ONNX, TensorRT, CoreML and the rest exported from one model with the commands on screen, which is exactly the lever list this concept describes.'},
 'Deploying to the edge': {
  'id': 'lWEdgNX2uWk', 'title': 'How to Run YOLO 26 Detection Models on the NVIDIA Jetson Orin Nano',
  'channel': 'Edje Electronics', 'length': '11:46', 'views': '33K',
  'why': 'A real edge deployment on the device most prototypes end up on, including the export step and the measured frame rate. It is the practical companion to the latency budget on this page.'},
}

DIAGRAMS = {"concept": {
 'Detection as a regression problem': {
  'svg': chain([
   {"t": "Frame", "s": "1280x720 RGB from the camera", "f": "fails here: a stretched resize squashes the aspect ratio and every learned box shape is wrong"},
   {"t": "Backbone and neck", "s": "convolutional features at three scales", "f": "fails here: the small-object level is dropped to save compute, so parcels under 32px vanish"},
   {"t": "Head", "s": "per-cell boxes, objectness, class scores", "f": "fails here: two objects share a cell and only one can win the assignment"},
   {"t": "Decode", "s": "tensor coordinates to pixel boxes", "f": "fails here: the stride is applied once instead of per level, so half the boxes land in the wrong place"},
   {"t": "Threshold and NMS", "s": "drop low confidence, remove overlaps", "f": "fails here: the default 0.25 confidence is kept and real detections sit at 0.2"},
   {"t": "Tracker and count", "s": "assign ids across frames, count once", "f": "fails here: no tracker, so one parcel is counted eleven times as it moves"},
  ]),
  'caption': "One frame through a detector: the model is the middle box, and most production misses happen on either side of it.",
  'steps': steps(
   ("Frame", "deliver the pixels in the colour order, scale and orientation the model was trained on", "a 640x640 letterboxed tensor plus the scale and pad to undo later", "a plain resize destroys the aspect ratio, so every box is systematically wider than anything in the training data"),
   ("Backbone and neck", "turn pixels into features at several resolutions, coarse for large objects and fine for small ones", "three feature maps", "the highest-resolution level is pruned for speed and small objects lose their only representation"),
   ("Head", "predict boxes, objectness and classes per cell", "a dense tensor of candidates", "two objects whose centres share a cell compete for one prediction, so crowded scenes lose the second object"),
   ("Decode", "convert cell-relative coordinates to pixels with the right stride per level", "boxes in image coordinates with scores", "the stride of the fine level is applied to all levels, so boxes come out half or double the right size"),
   ("Threshold and NMS", "keep confident boxes and remove duplicates of the same object", "one box per object", "the confidence threshold is left at the library default and the NMS IoU is too low for touching objects, so neighbours are deleted"),
   ("Tracker and count", "give each object an id across frames so it is counted once", "a count per minute and a track per object", "without a tracker the same parcel is counted on every frame it appears in, and the count is wrong by the number of frames it was visible"),
  ),
 },
 'Decoding and non-maximum suppression': {
  'svg': chain([
   {"t": "Raw predictions", "s": "8400 candidates for a 640 input", "f": "fails here: candidates are treated as detections and the count is in the thousands"},
   {"t": "Confidence filter", "s": "keep scores above the calibrated threshold", "f": "fails here: the threshold is per dataset, not per class, so the rare class disappears"},
   {"t": "Class split", "s": "NMS runs per class, not across classes", "f": "fails here: a person and a parcel overlapping suppress each other"},
   {"t": "Greedy NMS", "s": "keep the best, drop IoU above 0.6", "f": "fails here: the threshold is too low for touching objects, or too high for duplicates"},
   {"t": "Box mapping", "s": "undo letterbox scale and pad", "f": "fails here: boxes are drawn on the resized frame and look correct in the debug view only"},
   {"t": "Tracker", "s": "match boxes to existing tracks by IoU", "f": "fails here: no motion model, so a briefly occluded object gets a new id and is counted twice"},
  ]),
  'caption': "The cleanup stage: cheap arithmetic that decides whether the boxes the network found become the objects the product counts.",
  'steps': steps(
   ("Raw predictions", "carry every candidate forward with its score and class", "a tensor of thousands of boxes", "someone reports the length of the raw tensor as a detection count and the dashboard shows 8,400 objects"),
   ("Confidence filter", "drop candidates the model is not confident about", "a much shorter list", "one global threshold is used for all classes, so a class that scores lower on average is filtered out entirely"),
   ("Class split", "run suppression within each class so different classes do not compete", "per-class candidate lists", "suppression runs across classes and a person standing in front of a parcel removes the parcel"),
   ("Greedy NMS", "remove duplicates of the same object while keeping genuinely separate objects", "one box per object", "the IoU threshold is tuned for separated objects and touching parcels on a conveyor delete each other"),
   ("Box mapping", "map boxes back through the letterbox transform to the original frame", "boxes in the camera's own coordinates", "the mapping is skipped, so boxes look right on the resized debug image and are offset in the product"),
   ("Tracker", "give each object an identity across frames so it is counted once", "a stable id per object", "there is no tracker, so the same object is counted on every frame and the count scales with frame rate"),
  ),
 },
}, "company": {
 'A conveyor counting system across 400 warehouse cameras': {
  'svg': chain([
   {"t": "Camera and edge box", "s": "one Jetson per four cameras, 25 fps", "f": "fails here: the box throttles under thermal load and silently drops frames"},
   {"t": "Detector", "s": "one class, 640 input, FP16 engine", "f": "fails here: a new parcel type is not in the training data and scores 0.1"},
   {"t": "Tracker", "s": "assigns ids, counts each object once", "f": "fails here: a parcel stops on the belt and gets a new id after occlusion"},
   {"t": "Event stream", "s": "count events with camera id and timestamp", "f": "fails here: events are duplicated when the edge box retries a send"},
   {"t": "Central counter", "s": "dedupes by event id, reconciles with the warehouse system", "f": "fails here: reconciliation runs hourly, so a drift is found hours late"},
  ]),
  'caption': "Edge to warehouse management: the detector is one box in a chain that can lose a count at every hop.",
  'steps': steps(
   ("Camera and edge box", "capture frames and run inference locally so video never crosses the network", "detections with timestamps", "the box thermal-throttles in a hot aisle and drops to 12 fps, which the tracker interprets as fast movement and loses ids"),
   ("Detector", "find parcels in the frame with a calibrated confidence", "boxes and scores", "a parcel type introduced after training scores below the threshold, so an entire SKU is invisible to the system"),
   ("Tracker", "maintain identity across frames so a parcel is counted once", "track ids with entry and exit events", "a parcel that stops for twenty seconds is aged out of the track and counted again when it moves"),
   ("Event stream", "deliver count events reliably to the central service", "count events keyed by event id", "the edge retries after a timeout without an idempotency key and the parcel is counted twice"),
   ("Central counter", "reconcile counts against the warehouse system and alert on drift", "a daily and hourly count per camera", "reconciliation runs once an hour, so a camera that has been under-counting since the morning shift is discovered at the end of it"),
  ),
 },
 'PPE compliance detection on construction sites': {
  'svg': chain([
   {"t": "Site cameras", "s": "fixed and body-worn, mixed quality", "f": "fails here: a dirty lens looks like fog and the model sees nothing at all"},
   {"t": "Person detector", "s": "finds people, ignores equipment", "f": "fails here: workers in high-vis merge with the background at distance"},
   {"t": "PPE classifier", "s": "helmet and vest per person crop", "f": "fails here: the crop is 20px wide at distance and the classifier guesses"},
   {"t": "Rule engine", "s": "violation only if the person is in a work zone", "f": "fails here: the zone polygon is stale after the site layout changed"},
   {"t": "Alert and review", "s": "photo to the supervisor with a confidence", "f": "fails here: alerts without confidence get ignored, then the whole system gets ignored"},
  ]),
  'caption': "A safety detector is judged on what it misses and on whether anyone still reads its alerts.",
  'steps': steps(
   ("Site cameras", "provide usable pixels at the distance where people actually work", "frames with time and camera id", "a lens that is never cleaned degrades contrast until detection rate halves and nobody notices because the alert count looks normal"),
   ("Person detector", "find every person in frame, including at the far end of the site", "person boxes", "the detector is tuned for close range and misses everyone beyond fifteen metres, which is where most of the site is"),
   ("PPE classifier", "decide helmet and vest for each person crop", "a class and a confidence per crop", "the crop is a few pixels wide at distance, so the classifier returns the majority class and reports compliance that is not there"),
   ("Rule engine", "fire only for people inside a defined work zone", "a candidate violation", "the zone polygon is drawn once and never updated, so a new excavation area generates violations that are not violations"),
   ("Alert and review", "send a reviewable photo with a confidence to a human", "a confirmed or dismissed violation", "alerts arrive without a confidence and with no feedback loop, so supervisors stop reading them and the recall problem becomes invisible"),
  ),
 },
}}

COMPANY = [
 {'title': 'A conveyor counting system across 400 warehouse cameras',
  'context': 'A logistics operator counts parcels at 400 points across nine warehouses. Each camera sees one conveyor; the count feeds the warehouse management system and a wrong count becomes a customer dispute. Before the model there was a laser curtain, which was accurate for single-file parcels and useless when two went through side by side. The team runs one model class, four cameras per edge box, and a central service that reconciles counts.',
  'flow': [
   {'step': 'Each edge box captures four RTSP streams, letterboxes each frame to 640, and runs a TensorRT FP16 engine. Frames never leave the site; only events do.',
    'code': '''cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)              # always the newest frame
x, ratio, pad = letterbox(frame, 640)
out = engine.infer(x)''',
    'lang': 'py'},
   {'step': 'Detections are decoded and suppressed per class, with a confidence threshold calibrated for recall because the tracker removes duplicates.',
    'code': '''boxes = nms(decode(out), iou_thr=0.6, score_thr=0.18)
boxes = scale_boxes(boxes, ratio, pad, frame.shape)''',
    'lang': 'py'},
   {'step': 'A tracker assigns ids and emits one event when a track crosses the counting line, which is a line in image coordinates, not a frame boundary.',
    'code': '''for box, tid in tracker.update(boxes):
    if crossed(counting_line, prev[tid], centre(box)):
        emit({"event_id": uuid4().hex, "camera": cam_id, "track": tid,
              "at": now_iso(), "conf": float(box.conf)})''',
    'lang': 'py'},
   {'step': 'The edge buffers events locally and sends them with an idempotency key, so a retry after a network blip cannot double count.',
    'code': '''curl -sS -X POST "$INGEST/events" -H "Idempotency-Key: $EVENT_ID" \\
     -H "Content-Type: application/json" -d @event.json''',
    'lang': 'bash'},
   {'step': 'The central service dedupes by event id and reconciles against the warehouse system every fifteen minutes, alerting when the gap per camera exceeds a tolerance.',
    'code': '''SELECT camera, count(*) AS counted, wms.expected,
       count(*) - wms.expected AS drift
FROM events JOIN wms USING (camera, hour)
WHERE hour = date_trunc('hour', now())
GROUP BY camera, wms.expected
HAVING abs(count(*) - wms.expected) > 2;''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'One warehouse under-counted by about 4 percent for a week',
    'why': 'A new parcel size was introduced that the model had never seen, and its scores sat at 0.1 to 0.15, under the threshold. Every other camera was fine, so the fleet average looked healthy.',
    'fix': 'Alert on drift per camera rather than on the fleet: detections per frame against a seven-day baseline, and the share of frames with no detections. The frames below the confidence percentile now go into a relabelling queue that feeds the next training run.'},
   {'what': 'Counts doubled for two hours after a network outage',
    'why': 'The edge box buffered events during the outage and replayed them without a stable idempotency key, so the central service counted the same physical parcel twice. The retry logic treated a timeout as a failure even when the write had succeeded.',
    'fix': 'Generate the event id at the moment of the crossing and use it as the idempotency key on every retry, with a unique index on the server. Replay is now safe by construction rather than by luck.'},
   {'what': 'Throughput fell from 25 to 11 frames a second in the hottest aisle, and the count drifted',
    'why': 'The edge box thermal-throttled, frames were dropped, and the tracker saw objects jump between frames, so tracks were broken and re-created. Nothing in the system measured frames processed per second, only events emitted.',
    'fix': 'Export frames processed, inference latency and throttle state from each edge box, alert when frames per second falls below the configured rate, and place the boxes outside the hot aisle with active cooling.'}],
  'question': 'A camera reports 12 percent fewer parcels than the warehouse system every day at the same hour. What are the first three things you would look at, and which one would you fix first?'},
 {'title': 'PPE compliance detection on construction sites',
  'context': 'A construction contractor runs helmet and high-visibility vest detection on 60 fixed and body-worn cameras across nine sites. The output is a daily review queue for safety officers, not live enforcement: a supervisor reviews flagged frames and confirms or dismisses them. False negatives are the expensive error, because a missed violation is a safety event that the system was bought to prevent, and false positives are the reason people stop using it.',
  'flow': [
   {'step': 'A person detector runs first, tuned for distance, and only person crops go to the PPE stage. Detecting helmets directly on the full frame at distance fails because a helmet is a few pixels.',
    'code': '''people = person_model(frame, conf=0.35, iou=0.6, imgsz=1280)
crops = [crop(frame, b.xyxy) for b in people.boxes if b.xyxy_area > 400]''',
    'lang': 'py'},
   {'step': 'The PPE classifier scores helmet and vest per crop, and the result is combined with the person detection rather than treated as an independent detection.',
    'code': '''for person, c in zip(people.boxes, crops):
    ppe = ppe_model(c, imgsz=224)[0].probs
    record(person.id, helmet=float(ppe[HELMET]), vest=float(ppe[VEST]))''',
    'lang': 'py'},
   {'step': 'A rule engine decides whether the person is in a work zone and whether the site requires vests at that hour, so the model does not have to encode policy.',
    'code': '''if in_polygon(person.centre, site.zones["active"]) and site.requires_vest(now()):
    if record.vest < 0.5 or record.helmet < 0.5:
        candidates.append(record)''',
    'lang': 'py'},
   {'step': 'Candidates are sampled, not streamed: one frame per tracked person per minute, with the crop and a confidence, so the review queue stays small enough to be read.',
    'code': '''if last_seen.get(person.id, 0) < now - 60:
    queue.push({"site": site.id, "crop": crop_url, "conf": record.conf,
                "at": now, "camera": cam.id})''',
    'lang': 'py'},
   {'step': 'Supervisor decisions feed back as labels, which is how the classifier learns this site clothing, this lighting and these camera angles.',
    'code': '''UPDATE review SET verdict = $1, reviewer = $2 WHERE id = $3;
-- confirmed violations and dismissed false positives both become training rows''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'The system reported 96 percent compliance on a site where the safety officer knew it was closer to 70',
    'why': 'Workers at distance were detected as people but their crops were 20 pixels wide, and the classifier returned the majority class (helmet present) with high confidence. Distance was the unmeasured variable.',
    'fix': 'Refuse to judge crops under a minimum pixel size and record how many people per frame fall below it, so the site knows its coverage. Then add distance-banded metrics, because a single compliance number across near and far people is meaningless.'},
   {'what': 'Supervisors stopped opening the review queue after three weeks',
    'why': 'Sixty percent of the queued frames were false positives caused by a stale work-zone polygon after the site layout changed, and each frame arrived without a confidence, so there was no way to triage.',
    'fix': 'Make the zone a versioned config with an owner and a review date, sort the queue by confidence, and show the crop with the confidence on it. Precision on the queue, not recall on the whole site, is what keeps people reading it.'},
   {'what': 'A missed violation after a camera was moved to cover a new gate',
    'why': 'The camera was moved ninety degrees and the model had never seen that background; helmets against a bright sky scored low. Nothing detected the change because only alert counts were monitored, and a quiet camera looks like a compliant site.',
    'fix': 'Monitor input drift per camera (mean brightness, detection rate per frame, share of person crops below the size floor) and flag a camera whose distribution shifts more than a set amount week over week. A camera move is a config change and should trigger a re-validation.'}],
  'question': 'The safety officer asks for live alerts instead of a daily queue. What would you need to know before agreeing, and what would you change in the pipeline first?'},
]

PROJECTS = [
 {'title': 'One-class detector from 200 phone photos',
  'brief': 'Pick an object you can photograph in many conditions (a mug, a bike, a specific tool). Label 200 photos, train a small YOLO model, and report an honest mAP with a scene-based split. Then break it on purpose and write down how it fails.',
  'time': 'One weekend',
  'stack': 'Ultralytics YOLO, Python, any labelling tool (Label Studio, CVAT, Roboflow)',
  'steps': [
   {'text': 'Photograph the object in at least five settings and two lighting conditions, and include frames with no object at all. Empties are training data.',
    'code': '''frames = capture(n=240, settings=["desk", "window", "floor", "outdoor", "cluttered"])
# keep 40 of them empty on purpose''',
    'lang': 'py'},
   {'text': 'Label in the trainer format and validate the export before training: boxes inside the image, coordinates normalised, class indices from zero.',
    'code': '''assert all(0 <= v <= 1 for row in labels for v in row[1:])
assert {int(r[0]) for r in labels} == {0}''',
    'lang': 'py'},
   {'text': 'Split by setting, not by file, so validation contains a scene the model has never seen. That number is the only honest one.',
    'code': '''val = [f for f in files if scene_of(f) == "outdoor"]
train = [f for f in files if scene_of(f) != "outdoor"]''',
    'lang': 'py'},
   {'text': 'Train from pretrained weights, then validate at the resolution you will deploy at, and calibrate the confidence threshold on the precision-recall curve.',
    'code': '''model = YOLO("yolo11n.pt")
model.train(data="obj.yaml", imgsz=640, epochs=100, mosaic=1.0, close_mosaic=15)
model.val(data="obj.yaml", imgsz=640)''',
    'lang': 'py'},
   {'text': 'Export and run it on a video or a webcam, then write a short failure note: which conditions broke it, and what data you would collect to fix them.',
    'code': '''yolo export model=runs/detect/train/weights/best.pt format=onnx imgsz=640
python demo.py --source 0 --conf 0.3''',
    'lang': 'bash'}],
  'done': ['A trained model and a validation number from a scene it has never seen',
           'A threshold chosen from a precision-recall curve, with the reasoning written down',
           'A short video demo where the boxes are visibly correct on a new scene',
           'A failure note naming three conditions that break it and the data you would collect',
           'The dataset validator committed next to the training script'],
  'learn': 'You will have run the whole loop once, including the parts tutorials skip: empty images, honest splits, threshold calibration and the failure note. That note is the interview material.'},
 {'title': 'Export benchmark: five runtimes, one model, real numbers',
  'brief': 'Take one trained model and measure latency and accuracy across PyTorch, ONNX Runtime, OpenVINO or TensorRT, and an INT8 variant of one of them. Report p50 and p95 for preprocessing, inference and post-processing separately, and the mAP after each conversion.',
  'time': 'Two evenings',
  'stack': 'Ultralytics export, onnxruntime, openvino or tensorrt, a calibration set of 200 images',
  'steps': [
   {'text': 'Write one timing harness that takes a callable and runs it over 200 frames with warmup, reporting p50 and p95. Never report a single average.',
    'code': '''def bench(fn, frames, warmup=20):
    for f in frames[:warmup]: fn(f)
    ts = []
    for f in frames:
        t0 = time.perf_counter(); fn(f); ts.append(time.perf_counter() - t0)
    return np.percentile(ts, 50) * 1e3, np.percentile(ts, 95) * 1e3''',
    'lang': 'py'},
   {'text': 'Export each format with the same input size and opset, and record the export command next to the result so the table is reproducible.',
    'code': '''yolo export model=best.pt format=onnx imgsz=640 opset=17
yolo export model=best.pt format=openvino int8=True data=obj.yaml''',
    'lang': 'bash'},
   {'text': 'Measure the three stages separately. On small models the letterbox resize and the NMS often cost more than the network, which changes what you optimise.',
    'code': '''pre = bench(lambda f: letterbox(f, 640), frames)
inf = bench(lambda f: sess.run(None, {inp: letterbox(f, 640)[0]}), frames)''',
    'lang': 'py'},
   {'text': 'Re-validate accuracy per format, especially INT8, on the same validation set. Quantisation that costs two points of mAP is a decision, not a detail.',
    'code': '''for fmt in ["best.pt", "best.onnx", "best_int8_openvino_model"]:
    print(fmt, YOLO(fmt).val(data="obj.yaml").box.map50)''',
    'lang': 'py'},
   {'text': 'Write the table with a recommendation and the condition under which you would change it, for example if the device has an NPU.',
    'code': '''| format | p50 inf | p95 inf | mAP50 | notes |
|--------|---------|---------|-------|-------|
| pt     | 41 ms   | 47 ms   | 0.86  | baseline |
| onnx   | 19 ms   | 23 ms   | 0.86  | best CPU option |
| int8   | 7 ms    | 9 ms    | 0.81  | loses small objects |''',
    'lang': 'md'}],
  'done': ['A reproducible table with the export commands next to the numbers',
           'p50 and p95 for preprocessing, inference and post-processing per format',
           'Validation mAP per format, including the quantised one',
           'A written recommendation with the condition that would change it',
           'One surprise you can explain, such as preprocessing dominating on the nano model'],
  'learn': 'You will have the numbers that make a deployment conversation concrete, and you will know why "we will optimise later" usually means "we will discover preprocessing costs more than the model".'},
 {'title': 'A camera pipeline with drift monitoring and a relabel loop',
  'brief': 'Build the operational shell around a detector: a frame source, inference, a tracker, an event sink, and a metrics endpoint that tracks detections per frame, mean confidence and empty-frame rate per camera. Then simulate a camera move and show the alert firing.',
  'time': 'A week of evenings',
  'stack': 'Python, OpenCV, a tracker (ByteTrack or a simple IoU tracker), Prometheus or a JSON metrics file',
  'steps': [
   {'text': 'Separate capture from inference with a single-slot buffer, so the pipeline always processes the newest frame and never builds a backlog.',
    'code': '''latest = None
def reader():
    global latest
    while True:
        ok, f = cap.read()
        if ok: latest = f                     # overwrite, never queue''',
    'lang': 'py'},
   {'text': 'Emit a metrics record per frame and per camera: detections, mean confidence, empty flag, inference latency, frames dropped.',
    'code': '''metrics.observe(camera=cam_id, dets=len(boxes), conf=float(conf_mean),
                empty=int(len(boxes) == 0), inf_ms=inf_ms, dropped=dropped)''',
    'lang': 'py'},
   {'text': 'Build a baseline from the first 24 hours and alert on a sustained deviation: detections per frame below 60 percent of baseline, or the empty rate doubling.',
    'code': '''base = baseline["dets_per_frame"]
if window_mean("dets_per_frame", "30m") < 0.6 * base:
    alert("detection rate collapsed", camera=cam_id)''',
    'lang': 'py'},
   {'text': 'Queue the low-confidence frames as relabel candidates, with the crop and the model version, so the next training set is built from real failures.',
    'code': '''if conf < np.percentile(window_conf, 10):
    relabel_queue.push({"camera": cam_id, "frame": key, "model": model_version})''',
    'lang': 'py'},
   {'text': 'Prove it works: cover the lens, move the camera, change the lighting, and check that each event produces the alert you designed and not a flood of unrelated ones.',
    'code': '''# scenario script: baseline 60s, occlude 60s, restore 60s
# expect exactly one alert per camera, and a recovery when restored''',
    'lang': 'py'}],
  'done': ['A running pipeline with per-camera metrics and a 24 hour baseline',
           'Three simulated incidents that each produce one clear alert',
           'A relabel queue populated by real low-confidence frames',
           'A model version recorded with every metric so a regression can be traced to a deploy',
           'A short write-up of what you would page on versus what you would review weekly'],
  'learn': 'This is the difference between a model and a system. Drift, alerting and the relabel loop are what an interviewer means by "have you run one of these in production", and now you can answer with specifics.'},
]
