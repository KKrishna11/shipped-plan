# -*- coding: utf-8 -*-
"""Deep page: OpenCV in Python."""

from diagrams import chain, steps

PAGE = {
 "title": "OpenCV",
 "standfirst": "OpenCV is the standard computer vision library, and in Python it is mostly NumPy with opinions. Images are arrays, filters are array operations, and almost every confusing bug is a shape, a channel order or a colour range. This page is the practical path through it: what the data actually is, how to read and write it without silent failures, how to build a mask and a contour pipeline you can debug, and where the library stops and a model has to start. The code is runnable and the failure modes are named, because most of the skill with OpenCV is recognising which of five familiar problems you are looking at.",
 "what": {
  "plain": "OpenCV is a C++ library for image and video processing with Python bindings. An image arrives as a NumPy array of shape height by width by channels, in BGR order, with 8 bit unsigned integers by default. You read an image with imread, process it with functions that take and return arrays, and write it with imwrite. Video is a loop over frames from a VideoCapture, which can be a file, a camera index or a stream URL. The library covers filtering, colour conversion, thresholds, contours, feature detection, camera calibration and basic machine learning, and it does all of it fast because the work happens in C++. The Python layer is a thin wrapper over arrays, which is why the same functions appear in tutorials for robotics, medical imaging, retail analytics and document scanning, and why the first thing to learn is not a function but the shape of the data those functions expect.",
  "picture": "A script reads a photograph, draws boxes around detected shapes and writes the result. The output file is a black square. The path was wrong, imread returned None instead of raising, and the first operation turned None into an empty array that every later step happily accepted. The fix was two lines at the read, and the lesson is that a library which signals failure with a value rather than an exception needs its return values checked at the boundary, every time, with the resolved path in the error so the next person does not have to guess.",
  "aside": "OpenCV is a toolbox, not a solution. It gives you the classical operations, thresholds, edges, contours, features, and it does not tell you which of them your problem needs. That judgement is the skill, and it comes from looking at the actual images a tool will receive rather than at the three tidy samples in a tutorial. A hundred real photos, with their lighting and their clutter, tell you more about which approach to take than any amount of reading.",
 },
 "why": {
  "problem": "Images and video are everywhere in real work: a scanned form, a photo of a receipt, a camera watching a queue, a screen recording that needs cropping. Doing anything with them by hand means writing filters and geometry, which is weeks of work and easy to get wrong. OpenCV gives you the operations as functions, in a language you already use, with documentation that assumes you know what a convolution is. What it does not give you is a pipeline, and a pipeline is what a working tool actually is. A pipeline here means a fixed order of small steps, each one saved to a file while you build it, each one with a parameter you can explain, and a check at the end that says whether the output is plausible.",
  "before": "Before OpenCV, this work meant MATLAB, or a commercial library, or writing convolution loops in C. OpenCV made it open, fast and scriptable, and the Python bindings made it accessible to people who are not C++ programmers, which is why it is the default in research and in industry alike. The other half of the story is that the classical operations have not changed much in a decade, so what you learn here keeps working even as the model based tools come and go around it. Most production vision systems are still a preprocessing chain, a model, and a postprocessing chain, and OpenCV is the first and last of those three.",
  "aside": "The honest limit: classical computer vision solves well defined, controlled problems. The moment the task is recognise this object in any photo, the answer is a model, and OpenCV becomes the plumbing around it rather than the intelligence.",
 },
 "concepts": [
  {"name": "An image is a NumPy array, in BGR",
   "body": "The single most useful thing to know about OpenCV in Python is that an image is an array. A colour image is height by width by 3, a grayscale image is height by width, and every operation returns a new array or modifies one in place if you ask it to. The channels are blue, green and red in that order, which is a historical choice from the camera world and the opposite of what almost every other library expects. The dtype is usually uint8, so values run from 0 to 255 and arithmetic wraps rather than saturating, which means adding 10 to a bright pixel can turn it dark. Shapes are rows then columns, so an image is indexed image[y, x], which is the opposite of the coordinate order you draw in. Getting these four facts straight, array, BGR, dtype, row column, removes most of the surprise from everything that follows. A useful first exercise with any new image is to print the shape, the dtype, the minimum and maximum, and the pixel at a known coordinate, because those four numbers tell you whether the file loaded as you think it did, and they take ten seconds to print.",
   "code": r"""import cv2
import numpy as np

img = cv2.imread('photo.jpg')            # BGR, uint8, shape (h, w, 3)
print(img.shape, img.dtype)               # (1080, 1920, 3) uint8

b, g, r = img[0, 0]                       # channels in BGR order
print(img[100, 200])                      # pixel at row 100, column 200

gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)     # (h, w)
rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)       # for matplotlib, PIL

# arithmetic saturates with cv2, wraps with numpy
bright = cv2.add(img, np.uint8(30))       # clipped at 255
wrapped = img + np.uint8(30)              # wraps around: 250 becomes 24""",
   "lang": "py"},
  {"name": "Reading, writing and the None that is not an error",
   "body": "imread returns None when it cannot read the file. It does not raise, it does not print a warning, and the failure appears later as an error about a shape or an empty array, usually several functions away from the cause. The habit worth building is to check the return value immediately and to fail with the path in the message, because the reason is almost always a path, a permissions problem or an unsupported format. imwrite has its own behaviour: it returns True or False rather than raising, and the format is chosen from the extension, so writing a JPEG to a .png name produces a PNG. Video is different again: a VideoCapture opens a file or a camera, read returns a tuple of a success flag and a frame, and the flag is the only way to know you have reached the end or that the camera stopped delivering. It is worth writing the three line guard once and reusing it, because the failure it prevents is a black output file that nobody notices until a report is built on it, and by then the input is long gone.",
   "code": r"""import cv2
from pathlib import Path

path = Path('images/photo.jpg')
img = cv2.imread(str(path), cv2.IMREAD_COLOR)
if img is None:
    raise FileNotFoundError(f'could not read {path.resolve()}')

ok = cv2.imwrite('out/result.png', img)     # returns a bool
if not ok:
    raise OSError('write failed, check the directory exists')

cap = cv2.VideoCapture(0)                   # 0 is the first camera
ok, frame = cap.read()                      # ok is False at the end or on failure
if not ok:
    raise RuntimeError('camera did not deliver a frame')
cap.release()""",
   "lang": "py"},
  {"name": "Colour spaces, thresholds and masks",
   "body": "Colour work is where OpenCV earns its keep and where the ranges bite. Converting to grayscale is the first step for most pipelines because it removes the colour question and reduces the data by two thirds. HSV is the space to use when the thing you want to find is a colour, because hue is stable under changes in brightness in a way that BGR is not, and inRange with a low and high pair produces a mask of the pixels that fall inside. The catch is the scale: hue runs 0 to 179 in OpenCV rather than 0 to 360, and saturation and value run 0 to 255, so ranges copied from elsewhere are wrong by a factor of two. A red object is also the classic trap, because red wraps around the end of the hue range, so it needs two ranges and two masks combined rather than one. It is worth sampling the hue of the object you care about before writing the range, and doing it under the lighting the tool will actually run in rather than in a bright office, because hue shifts with colour temperature more than most people expect.",
   "code": r"""import cv2
import numpy as np

img = cv2.imread('photo.jpg')
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

# hue is 0-179 in OpenCV, not 0-360
lower = np.array([35, 80, 60])          # green-ish
upper = np.array([85, 255, 255])
mask = cv2.inRange(hsv, lower, upper)

# red wraps around the hue range: two masks, combined
red1 = cv2.inRange(hsv, np.array([0, 80, 60]), np.array([10, 255, 255]))
red2 = cv2.inRange(hsv, np.array([170, 80, 60]), np.array([179, 255, 255]))
red = cv2.bitwise_or(red1, red2)

result = cv2.bitwise_and(img, img, mask=mask)""",
   "lang": "py"},
  {"name": "Filtering, edges and morphology",
   "body": "A mask or an edge map from a real photograph is noisy, and the classical answer is a chain of small operations. A blur reduces noise before an edge detector runs, because Canny finds noise as eagerly as it finds edges. Canny itself takes two thresholds, and the ratio between them matters more than the absolute values: the usual advice is one to three, and a low pair finds everything and a high pair finds only strong edges. Morphology is the cleanup step: erode shrinks bright regions, dilate grows them, and opening, which is erode then dilate, removes small specks while keeping the shapes you care about. The order of the chain is the design: blur, convert, threshold or edge, then morphology, then contours. Changing the order changes the result, and most of the debugging is choosing the parameters one at a time rather than all at once. Saving the intermediate image at each step is the technique that makes that possible, and it costs one line per stage, which is the cheapest debugging there is.",
   "code": r"""import cv2

gray = cv2.cvtColor(cv2.imread('photo.jpg'), cv2.COLOR_BGR2GRAY)

blurred = cv2.GaussianBlur(gray, (5, 5), 0)          # reduce noise first
edges = cv2.Canny(blurred, 50, 150)                  # ratio about 1:3

kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
opened = cv2.morphologyEx(edges, cv2.MORPH_OPEN, kernel)     # remove specks
closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, kernel)   # fill gaps

_, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
print(cv2.countNonZero(closed), 'edge pixels')""",
   "lang": "py"},

  {"name": "Contours, shapes and measurement",
   "body": "A contour is an outline of a connected region in a binary image, and contours are how classical vision measures things. findContours takes a binary image and returns a list of outlines, and then you filter them: by area to remove noise, by perimeter, by circularity, by the number of vertices after approximation. boundingRect gives the axis aligned box, minAreaRect a rotated one, and contourArea the area in pixels, which becomes a real measurement only when you know the scale of the image. Approximating a contour with approxPolyDP is how a blob becomes a rectangle or a triangle: the epsilon parameter decides how much detail is thrown away, and it is usually set as a fraction of the perimeter. The failure mode is the same every time: a threshold that is slightly wrong produces hundreds of contours instead of three, and the loop then draws boxes on noise. Printing the ten largest contour areas before choosing a filter threshold is the fastest way to see whether the pipeline is finding shapes or texture, which is the difference between a parameter problem and a lighting problem.",
   "code": r"""import cv2

gray = cv2.cvtColor(cv2.imread('photo.jpg'), cv2.COLOR_BGR2GRAY)
_, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

for c in contours:
    area = cv2.contourArea(c)
    if area < 500:                        # filter noise by area
        continue
    x, y, w, h = cv2.boundingRect(c)
    peri = cv2.arcLength(c, True)
    approx = cv2.approxPolyDP(c, 0.02 * peri, True)     # vertices
    shape = {3: 'triangle', 4: 'rectangle'}.get(len(approx), f'{len(approx)} sides')
    cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
    cv2.putText(img, f'{shape} {area:.0f}', (x, y - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)""",
   "lang": "py"},
  {"name": "Features and template matching",
   "body": "When the thing you want to find has no simple colour or shape, the classical tools are features and templates. Template matching slides a small image over a larger one and scores the overlap, which works when the appearance is fixed and the scale and rotation are not, and fails as soon as either changes. Feature matching is more robust: a detector finds keypoints and descriptors, ORB is the fast free one, and a matcher compares descriptors between two images. Good matches can then estimate a homography, which is the transformation between two views of the same flat surface, and that is how document scanning and panorama stitching work. Both approaches are worth knowing because they solve different problems: template matching finds a known patch in a controlled image, feature matching finds a known object in an uncontrolled one, and neither understands what it is looking at, which is why a result from either is a geometric fact rather than a decision. The decision is yours, and it is usually a threshold on a score, chosen by looking at a few dozen real cases rather than at one.",
   "code": r"""import cv2

# template matching: fixed appearance, fixed scale
img = cv2.imread('page.png', cv2.IMREAD_GRAYSCALE)
tpl = cv2.imread('stamp.png', cv2.IMREAD_GRAYSCALE)
res = cv2.matchTemplate(img, tpl, cv2.TM_CCOEFF_NORMED)
_, score, _, loc = cv2.minMaxLoc(res)      # score, best location

# feature matching: ORB, free and fast
orb = cv2.ORB_create(nfeatures=1000)
k1, d1 = orb.detectAndCompute(img, None)
k2, d2 = orb.detectAndCompute(cv2.imread('scene.png', 0), None)
matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
matches = sorted(matcher.match(d1, d2), key=lambda m: m.distance)[:50]

# a homography needs four good matches at least
if len(matches) >= 4:
    src = np.float32([k1[m.queryIdx].pt for m in matches]).reshape(-1, 1, 2)
    dst = np.float32([k2[m.trainIdx].pt for m in matches]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)""",
   "lang": "py"},
  {"name": "Video: capture loops, timing and release",
   "body": "A video pipeline is a loop with three obligations. Read returns a success flag, and the loop must stop when it is false, which is how a file ends and how a camera failure surfaces. Every frame is an image, so the processing code is the same as for a still image, and the temptation is to run the expensive version on every frame; resizing before processing is usually the single biggest speedup available. And the capture has to be released, along with any windows, or the camera stays locked and the next run cannot open it. Timing matters too: a file plays as fast as the loop runs rather than at its real frame rate unless you pace it, and a live camera delivers frames at its own rate, so the loop should drop work rather than queue it. Writing video needs a codec and a frame size that match the frames you write, which is a common silent failure: the writer accepts the frames and produces a file that plays as a corrupt or empty video, and nothing raises, so the only way to catch it is to open the output once before shipping the tool.",
   "code": r"""import cv2, time

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    raise RuntimeError('cannot open the camera')

writer = None
try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break                                  # end of file or camera failure
        small = cv2.resize(frame, (640, 360))      # shrink before processing
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)

        if writer is None:
            h, w = edges.shape
            writer = cv2.VideoWriter('out.avi', cv2.VideoWriter_fourcc(*'MJPG'),
                                     20, (w, h), False)
        writer.write(edges)
finally:
    cap.release()
    if writer is not None:
        writer.release()
    cv2.destroyAllWindows()""",
   "lang": "py"},
  {"name": "Running headless, and where OpenCV stops",
   "body": "OpenCV has two kinds of function and only one of them works on a server. The processing functions take arrays and return arrays and need nothing but memory. The GUI functions, imshow, waitKey and the window helpers, need a display, and on a headless machine they either raise or return without showing anything, which is why the packaged build for a server uses the headless variant of the package. The other boundary is the problem itself. Classical operations work when the conditions are controlled: a fixed camera, a known background, a consistent light. They degrade quickly when the task needs to recognise an object in any pose, read handwriting or understand a scene, which is where a trained model takes over and OpenCV becomes the code that loads the image, resizes it and draws the boxes. Knowing which side of that line a problem sits on is the difference between a week and a quarter, and it is worth writing down explicitly before a project starts rather than discovering it after the first demo, when the expectation has already been set.",
   "code": r"""# headless: no GUI functions, no display needed
# pip install opencv-python-headless
import cv2
print(cv2.__version__)

# on a server: process, write, never imshow
img = cv2.imread('in.jpg')
cv2.imwrite('out.jpg', cv2.Canny(img, 50, 150))

# the boundary
# controlled conditions, geometry, colour, motion  -> classical OpenCV
# recognise this object in any photo, read text      -> a model, with OpenCV
#                                                       as the plumbing""",
   "lang": "py"},
 ],
 "worked": [
  {"title": "The image that loaded as None",
   "problem": "A batch script processes a folder of photographs and writes black output files. No error is printed and every file is produced.",
   "steps": [
    {"text": "Check the return value of imread. It returns None rather than raising, so a wrong path produces a None that flows onward.",
     "code": r"""img = cv2.imread('images/IMG_0001.jpg')
print(img)            # None"""},
    {"text": "Make the failure explicit, with the resolved path in the message, and fail the batch rather than writing a black file.",
     "code": r"""from pathlib import Path
path = Path('images') / 'IMG_0001.jpg'
img = cv2.imread(str(path))
if img is None:
    raise FileNotFoundError(f'cannot read {path.resolve()}')"""},
    {"text": "Check the reason: a path with a different case on a case sensitive filesystem, a relative path resolved from the wrong working directory, or an unsupported format.",
     "code": r"""Path('images').exists(), Path('images/IMG_0001.jpg').stat().st_size"""},
    {"text": "Add a guard at the end of the pipeline too, so a black output cannot be written even if the input changes.",
     "code": r"""if img is None or img.size == 0:
    raise ValueError('empty image')
ok = cv2.imwrite('out.jpg', img)
assert ok, 'write failed'"""},
   ],
   "final": "imread returned None and every later step accepted it. Checking the return value, failing with the resolved path, and asserting on write turns a silent black file into a one line error that names the cause. The same guard at the write end means a pipeline cannot produce an output it did not mean to produce."},
  {"title": "The faces that came out blue",
   "problem": "An image processed with OpenCV and displayed with matplotlib has blue skin. The same file looks correct when opened in any image viewer.",
   "steps": [
    {"text": "Recall the channel order. OpenCV reads BGR; matplotlib, PIL and most browsers expect RGB.",
     "code": r"""img = cv2.imread('portrait.jpg')      # BGR
plt.imshow(img)                        # interpreted as RGB: blue skin"""},
    {"text": "Convert once, at the boundary, and name the variable so the order is obvious.",
     "code": r"""rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
plt.imshow(rgb)"""},
    {"text": "Do the same at every boundary: saving with another library, sending to a web canvas, or passing to a model trained on RGB.",
     "code": r"""from PIL import Image
Image.fromarray(rgb).save('out.png')     # PIL expects RGB"""},
    {"text": "Write a test that catches it, because a colour swap is invisible in a grayscale pipeline and obvious only to a person.",
     "code": r"""# a red patch in BGR is (0, 0, 255)
patch = np.zeros((10, 10, 3), np.uint8); patch[:, :] = (0, 0, 255)
assert patch[0, 0, 2] == 255            # red lives in channel 2 in BGR"""},
   ],
   "final": "The image was BGR and the display expected RGB. One conversion at the boundary fixes it, and a two line test on a known colour stops it coming back when the next library is added to the pipeline."},
  {"title": "The contour loop that found four thousand shapes",
  "problem": "A shape counter draws boxes on almost everything. The image has three rectangles and the code reports four thousand contours, most of them a few pixels.",
   "steps": [
    {"text": "Look at the binary image the contours came from. A threshold on a noisy photograph produces thousands of small regions.",
     "code": r"""cv2.imwrite('debug-binary.png', binary)"""},
    {"text": "Blur before thresholding, and clean the mask with morphology, so the noise never becomes a contour.",
     "code": r"""blurred = cv2.GaussianBlur(gray, (5, 5), 0)
_, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
clean = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)"""},
    {"text": "Filter the contours by area rather than trusting the detector, and print the distribution so the threshold is a decision.",
     "code": r"""areas = sorted((cv2.contourArea(c) for c in contours), reverse=True)
print(areas[:10])                       # three large, then hundreds of tiny
kept = [c for c in contours if cv2.contourArea(c) > 500]"""},
    {"text": "Count the kept contours and assert against the expected number for a known test image.",
     "code": r"""assert len(kept) == 3, f'expected 3 shapes, found {len(kept)}'"""},
   ],
   "final": "Noise became contours because nothing cleaned the mask and nothing filtered by size. Blur, morphology, an area filter and an assertion on a known image turn a mystery into a pipeline with checkpoints, and every checkpoint is one line and one saved image."},
  {"title": "The camera that stayed locked",
  "problem": "A capture script crashes, and from then on every run fails with a camera that cannot be opened, until the machine is rebooted.",
   "steps": [
    {"text": "Release the capture in a finally block, so a crash in the loop does not leave the device open.",
     "code": r"""cap = cv2.VideoCapture(0)
try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        process(frame)
finally:
    cap.release()"""},
    {"text": "Check that the device opened at all, rather than assuming the index is right.",
     "code": r"""if not cap.isOpened():
    raise RuntimeError('camera 0 did not open')"""},
    {"text": "Treat the read flag as the only reliable signal, because a camera that is unplugged mid-run returns False rather than raising.",
     "code": r"""ok, frame = cap.read()
if not ok:
    break"""},
    {"text": "Close the windows as well, and verify the device is free by opening it again in the same session.",
     "code": r"""cv2.destroyAllWindows()
cap.release()
probe = cv2.VideoCapture(0); print(probe.isOpened()); probe.release()"""},
   ],
   "final": "The capture was never released, so the device stayed claimed. A finally block, an open check and treating the read flag as the signal makes the script safe to interrupt and rerun, which matters when the alternative is a reboot on a machine someone else is using."},
 ],
 "mistakes": [
  {"title": "Assuming imread raises on a bad path",
   "wrong": r"""img = cv2.imread('photo.jpg')
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)     # TypeError much later""",
   "right": r"""img = cv2.imread('photo.jpg')
if img is None:
    raise FileNotFoundError('photo.jpg')""",
   "why": "imread returns None instead of raising, so a wrong path becomes a None that travels through the pipeline until something fails with an unrelated message about a shape. Checking the return value with the resolved path in the error turns a hunt into a one line diagnosis, and it is the single habit that saves the most time with this library."},
  {"title": "Calling imshow on a server",
   "wrong": r"""cv2.imshow('debug', edges)
cv2.waitKey(0)""",
   "right": r"""cv2.imwrite('/tmp/debug.png', edges)     # or the headless package""",
   "why": "The GUI functions need a display, and on a headless machine they fail or silently do nothing, which is why a container build needs opencv-python-headless and a debugging strategy that writes files instead of windows. Writing the intermediate image to a file is the debugging technique that works everywhere, including in CI."},
  {"title": "Processing at full resolution",
   "wrong": r"""edges = cv2.Canny(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), 50, 150)""",
   "right": r"""small = cv2.resize(frame, (640, 360))
edges = cv2.Canny(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), 50, 150)""",
   "why": "Cost scales with pixels, and a 4K frame has roughly nine times the pixels of a 720p one for no extra information about where a large object is. Resizing before the expensive steps is usually the biggest single speedup in a video pipeline, and the coordinates can be scaled back if needed."},
  {"title": "Mixing BGR with libraries that expect RGB",
   "wrong": r"""plt.imshow(cv2.imread('photo.jpg'))""",
   "right": r"""plt.imshow(cv2.cvtColor(cv2.imread('photo.jpg'), cv2.COLOR_BGR2RGB))""",
   "why": "OpenCV reads in BGR and almost everything else expects RGB, so colours come out swapped at the boundary and nowhere else. A blue face is the visible symptom; the invisible version is a model trained on RGB receiving swapped channels and performing slightly worse for reasons nobody can explain, which is a much harder bug to find than a blue face."},
  {"title": "Ignoring the success flag from read",
   "wrong": r"""while True:
    frame = cap.read()[1]
    process(frame)""",
   "right": r"""while True:
    ok, frame = cap.read()
    if not ok:
        break
    process(frame)""",
   "why": "read returns a flag and a frame, and the flag is how a file ends and how a camera failure arrives. Ignoring it means processing None or a stale frame forever, which shows up as a loop that never stops or a pipeline that silently repeats the last frame it saw, which looks like a frozen camera rather than a code bug."},
 ],
 "interview": [
  {"q": "What is an image in OpenCV Python?",
   "a": "A NumPy array. A colour image is height by width by three channels in BGR order with uint8 values by default, and grayscale is height by width. Indexing is image[y, x], rows then columns, which is the opposite of drawing coordinates and the source of more off by one errors than any other detail in the library, which is why a first debug print of a shape is never wasted. Every operation takes and returns arrays, so the whole NumPy toolbox is available alongside the OpenCV functions."},
  {"q": "Why does imread return None instead of raising?",
   "a": "Because the C++ API signals failure with an empty matrix, and the Python binding maps that to None. The consequence is that a bad path, a permissions problem or an unsupported format all become a None that fails later with an unrelated error. Checking the return value immediately and raising with the resolved path is the habit that prevents it."},
  {"q": "Why do colours come out swapped?",
   "a": "Because OpenCV reads and writes BGR while matplotlib, PIL and browsers use RGB. The conversion belongs at the boundary, with cv2.cvtColor(img, cv2.COLOR_BGR2RGB), and the variable should be named so the order is obvious. It matters most when passing images to a model trained on RGB, where the symptom is a small accuracy loss rather than a blue face."},
  {"q": "When do you use HSV rather than BGR?",
   "a": "When the thing you want to find is a colour, because hue stays stable when brightness changes and BGR does not. The trap is the scale: hue runs 0 to 179 in OpenCV rather than 0 to 360, and red wraps around the end, so a red mask needs two ranges combined rather than one, and a single range will silently find only half the object, which reads as a detection bug rather than a colour bug and sends you tuning thresholds that were never the problem."},
  {"q": "How do you make a video pipeline faster?",
   "a": "Resize before the expensive steps, process grayscale where colour is not needed, do the work on every nth frame if the object moves slowly, and avoid converting between formats more than once. Cost scales with pixels, so a 640 wide frame does the same job as a 4K frame for most detection tasks and costs a fraction of the time."},
  {"q": "What does findContours give you and how do you use it?",
   "a": "A list of outlines from a binary image, which you then filter: by area to remove noise, by perimeter, by circularity, and by the vertex count after approxPolyDP to classify a shape. The area is in pixels, so it becomes a real measurement only when the scale of the image is known."},
  {"q": "Template matching or feature matching?",
   "a": "Template matching when the appearance, scale and rotation of the target are fixed, because it is simple and fast and fails as soon as any of those change. Feature matching with ORB or SIFT when the target appears in an uncontrolled image, because keypoints survive scale and rotation changes, and a homography can then map between the two views, which is how a phone photo of a document becomes a flat scan."},
  {"q": "What does the read flag from VideoCapture tell you?",
   "a": "Whether a frame was actually returned. It is how a video file signals the end and how a camera signals that it stopped delivering, and it is the only reliable signal in the loop. Ignoring it produces a loop that never terminates or a pipeline that silently repeats the last frame."},
  {"q": "Why does a packaged OpenCV app fail on a server?",
   "a": "Because the GUI functions need a display, and a server has none. The fix is the headless package, opencv-python-headless, and writing intermediate images to files rather than showing them. The processing functions are unaffected, since they only need arrays."},
  {"q": "When is OpenCV the wrong tool?",
   "a": "When the task needs to recognise an object in any pose, read handwriting, or understand a scene. Classical operations assume controlled conditions, a consistent background and stable lighting, and they degrade quickly outside them. At that point a trained model does the recognition and OpenCV becomes the code that loads, resizes and annotates, which is still most of the lines in the file and still where the bugs are, because the model is the part that has tests written for it."},
 ],
 "practice": [
  {"task": "Load a photograph, print its shape and dtype, convert it to grayscale and to RGB, and save three versions. Confirm the RGB version looks right in a normal image viewer.",
   "good": "The shapes are what you expect, the saved RGB file is not colour swapped, and the code fails loudly with a resolved path if the input is missing."},
  {"task": "Count the shapes in a photo of three objects on a plain background: blur, threshold, clean with morphology, find contours, filter by area, and assert the count.",
   "good": "The count is three, the assertion fails when the threshold is deliberately broken, and the intermediate binary image was saved once to prove where the contours came from."},
  {"task": "Build a camera loop that draws edges live, resizes before processing, releases the capture in a finally block, and reports the frames per second.",
   "good": "The window stays smooth, the camera is free after a crash, and the FPS number makes the cost of processing at full resolution visible rather than guessed."},
 ],
 "next": [
  ["Matplotlib", "matplotlib"],
  ["Eel", "eel"],
  ["Pandas", "pandas"],
 ],
}

COMPANY = [
 {"title": "A document intake pipeline at an insurer",
  "context": "An insurer receives scanned claim forms as PDFs and photographs. A team uses OpenCV to find the form boundary, deskew the page, crop the fields and hand clean images to an OCR step, processing a few thousand pages a night.",
  "flow": [
   "Each page is rasterised and loaded as an array",
   "Edges and contours find the largest quadrilateral, which is the form",
   "A perspective transform warps the form to a straight rectangle",
   "Fields are cropped by relative coordinates and passed to OCR"],
  "failures": [
   {"what": "A night's batch produced black images and the pipeline reported success.",
    "why": "Some PDFs rasterised to an empty array, imread and the converter returned None, and nothing checked before processing.",
    "fix": "Added a None and empty check at every load, failed the individual item rather than the batch, and counted failures in the run report."},
   {"what": "The deskew step rotated some forms upside down.",
    "why": "The quadrilateral was ordered by contour position rather than by a consistent corner convention, so the warp flipped when the page was scanned from the other side.",
    "fix": "Ordered the four corners by their sum and difference, added an orientation check on the resulting text density, and rotated when the check failed."},
   {"what": "Processing time tripled after the scanners were upgraded.",
    "why": "The new scans were 600 dpi, and every step ran at full resolution including the contour search.",
    "fix": "Downscaled to a working resolution for detection, scaled the found quadrilateral back up, and cropped the fields from the original image at full resolution."},
  ],
  "question": "What fraction of pages can this pipeline fail on before a human has to look at every one?"},
 {"title": "A retail shelf monitoring tool",
  "context": "A small retail chain uses a phone camera to photograph shelves and a Python tool to count facings per product, comparing against a planogram, with the images processed on a laptop in each store.",
  "flow": [
   "An operator photographs a shelf section and the tool loads the image",
   "Colour thresholds and morphology isolate the product labels",
   "Contours and bounding boxes give the count per product area",
   "The counts are compared with the planogram and gaps are reported"],
  "failures": [
   {"what": "Counts were wildly different under the store's evening lighting.",
    "why": "The HSV thresholds were tuned on daylight photographs, and hue ranges that worked at 5500 K missed the labels under warm lighting.",
    "fix": "Moved to a per image white balance before thresholding, widened the value range, and added a calibration step with a reference card in the first photo of each session."},
   {"what": "The tool counted price tags and shelf edges as products.",
    "why": "Contours were filtered by area alone, and tags and edges fall in the same area range as small labels.",
    "fix": "Added an aspect ratio filter and a template check against a known label image, so a contour had to match shape as well as size."},
   {"what": "Processing one photo took twelve seconds on the store laptop.",
    "why": "The phone produced 12 megapixel images and every step ran at full resolution, including three passes of morphology.",
    "fix": "Resized to 1280 wide for detection, ran morphology once with a larger kernel, and kept the full resolution image only for the final crop."},
  ],
  "question": "What would have to be true about the photos for this to work without a person checking the count?"},
]

PROJECTS = [
 {"title": "A shape counter with an assertion",
  "brief": "Photograph three objects on a plain background, blur, threshold, clean with morphology, find contours, filter by area, and assert the count is three.",
  "time": "",
  "stack": "thresholding, morphology, contours, assertions",
  "steps": ["Load and convert to grayscale, checking the load succeeded",
            "Blur, threshold with Otsu, and open the mask",
            "Find contours and filter by area",
            "Assert the count and save an annotated image"],
  "done": ["The count is three on the test image",
           "Breaking the threshold makes the assertion fail",
           "The annotated image shows the boxes that were counted"],
  "learn": ""},
 {"title": "A colour detector that survives lighting",
  "brief": "Detect one coloured object with an HSV mask, including a colour whose hue wraps around the range, and check it under two lighting conditions.",
  "time": "",
  "stack": "HSV, inRange, masks, white balance",
  "steps": ["Convert to HSV and print the hue of a sample of the object",
            "Build the range, using two masks for a wrapped hue",
            "Apply the mask and draw the bounding box of the largest region",
            "Repeat under warmer light and adjust the value range"],
  "done": ["The object is found under both lighting conditions",
           "The wrapped hue is handled with two ranges",
           "The mask and the result are both saved for inspection"],
  "learn": ""},
 {"title": "A camera loop that cleans up after itself",
  "brief": "A live edge view from the camera that resizes before processing, reports FPS, and releases the device even when it crashes.",
  "time": "",
  "stack": "VideoCapture, resize, timing, finally",
  "steps": ["Open the capture and check isOpened",
            "Loop with the read flag, resizing before Canny",
            "Compute and display frames per second",
            "Release in a finally block and verify the device is free"],
  "done": ["The loop runs smoothly at the reduced resolution",
           "Interrupting the script leaves the camera free",
           "The FPS number shows the cost of the full resolution version"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "debugging", "debugging", "practical", "practical",
 "practical", "practical", "debugging", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  "An image is a NumPy array, in BGR": {
   "svg": chain([
    {"t": "File", "s": "jpg, png, tiff", "f": "path wrong, imread returns None"},
    {"t": "Array", "s": "height, width, channels", "f": "indexed image[x, y] instead of image[y, x]"},
    {"t": "Channels", "s": "blue, green, red", "f": "assumed RGB, colours swapped"},
    {"t": "dtype", "s": "uint8, values wrap", "f": "numpy addition wraps, bright pixels go dark"},
   ]),
   "caption": "Four facts about the array explain most OpenCV surprises.",
   "steps": steps(
    ("Read the file", "decode to an array", "an array or None", "None accepted and used"),
    ("Check the shape", "rows, columns, channels", "h by w by 3", "coordinates passed as x, y"),
    ("Mind the order", "BGR, not RGB", "correct colours at the boundary", "blue skin in matplotlib"),
    ("Mind the dtype", "uint8 wraps, cv2 saturates", "values clipped at 255", "bright pixels turning dark"),
   ),
  },
  "Colour spaces, thresholds and masks": {
   "svg": chain([
    {"t": "BGR image", "s": "as read", "f": "thresholding in BGR by brightness only"},
    {"t": "HSV", "s": "hue 0 to 179", "f": "ranges copied on a 0 to 360 scale"},
    {"t": "inRange", "s": "low and high pair", "f": "one range for a colour that wraps"},
    {"t": "Mask", "s": "white where it matched", "f": "noise counted as signal"},
   ]),
   "caption": "A mask is a claim about which pixels matter, and the ranges are the whole argument.",
   "steps": steps(
    ("Convert", "separate colour from brightness", "an HSV image", "ranges tuned in BGR"),
    ("Choose the range", "hue, saturation, value", "a low and a high triple", "0 to 360 hue assumed"),
    ("Wrap the hue", "red lives at both ends", "two masks combined", "half the object missed"),
    ("Clean the mask", "remove specks", "a mask worth counting", "noise becoming contours"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "An image is a NumPy array, in BGR": {
  "id": "qCR2Weh64h4",
  "title": "OpenCV Python Tutorial #1 - Introduction & Images",
  "channel": "Tech With Tim",
  "length": "14:52",
  "views": "492.5K",
  "why": "Starts from reading an image and inspecting it as an array, which is the mental model this section is built on. Five years old and still the clearest first fifteen minutes in the pool.",
 },
 "Reading, writing and the None that is not an error": {
  "id": "PeMM80WimN4",
  "title": "OpenCV Tutorial in 5 minutes - All Modules Overview",
  "channel": "The Data Science Channel",
  "length": "5:33",
  "views": "50.9K",
  "why": "Five minutes that show how wide the library is, which helps when you are deciding which part of it you need. It is an overview rather than a tutorial, so use it for orientation.",
 },
 "Colour spaces, thresholds and masks": {
  "id": "oXlwWbU8l2o",
  "title": "OpenCV Course - Full Tutorial with Python",
  "channel": "freeCodeCamp.org",
  "length": "3:41:42",
  "views": "5.7M",
  "why": "The most complete free course on the library, with a long section on colour spaces and thresholding. Too long to watch whole, but it is the reference to jump into when a specific operation is unfamiliar.",
 },
 "Filtering, edges and morphology": {
  "id": "zSa-fOGh8es",
  "title": "What is OpenCV? - Python Beginners Tutorial #1",
  "channel": "Sam Westby Tech",
  "length": "12:39",
  "views": "40.2K",
  "why": "Covers loading, blurring and edge detection in a single pass, which is the shape of a real preprocessing chain. Small channel, and the pacing suits someone meeting the library for the first time.",
 },
 "Contours, shapes and measurement": {
  "id": "eDIj5LuIL4A",
  "title": "OpenCV tutorial for beginners | FULL COURSE in 3 hours with Python",
  "channel": "Felipe Tambasco",
  "length": "3:11:10",
  "views": "262.5K",
  "why": "A three hour course with dedicated contour and shape work, which is where counting and measurement live. Long, structured, and easier to navigate than the freeCodeCamp course if you want one topic.",
 },
 "Features and template matching": {
  "id": "fu2tfOV9vbY",
  "title": "Object Detection in 10 minutes with YOLOv5 & Python",
  "channel": "Rob Mulla",
  "length": "10:45",
  "views": "428.8K",
  "why": "Ten minutes on detection with a model, which is the honest contrast to classical features: this is what you reach for when template matching stops working. It is not a features tutorial, and it is the right thing to watch before choosing an approach.",
 },
 "Video: capture loops, timing and release": {
  "id": "lE9eZ-FGwoE",
  "title": "Live Object Detection in Python",
  "channel": "NeuralNine",
  "length": "25:05",
  "views": "166.8K",
  "why": "A real capture loop with detection per frame, which shows the structure: read, check the flag, process, draw, release. The model is incidental; the loop is the lesson.",
 },
 "Running headless, and where OpenCV stops": {
  "id": "O3b8lVF93jU",
  "title": "Object Tracking with Opencv and Python",
  "channel": "Pysource",
  "length": "30:02",
  "views": "680.4K",
  "why": "Tracking across frames, which is the step past single image processing and the point where classical methods start to strain. Useful for seeing the boundary this section describes, and it assumes you already have the basics.",
 },
}
