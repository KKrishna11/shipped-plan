# -*- coding: utf-8 -*-
"""Deep page: Python Turtle."""

from diagrams import chain, steps

PAGE = {
 "title": "Turtle",
 "standfirst": "Turtle is a drawing canvas where a small cursor moves and leaves a trail. It is the gentlest way into programming there is, and it is also a real coordinate system, a real event loop and a real rendering pipeline, which is why it still teaches something at every level.",
 "what": {
  "plain": "Turtle is part of the Python standard library. You get a window with a cursor called a turtle, and you drive it with commands: forward, right, penup, color, circle. Every command moves the turtle and draws a line, so a program becomes a drawing and a drawing becomes a program. Behind the window is Tk, the same toolkit as tkinter, which means turtle has an event loop, a canvas and a screen object you can configure. The drawing is vector like: you describe shapes with angles and distances rather than pixels.",
  "picture": "A first lesson draws a square with four forward and right calls. The second lesson draws a spiral with the same two calls inside a loop and a growing distance, and the shape that appears is the first time a beginner sees a loop do something they could not have written by hand.",
  "aside": "Turtle is a teaching tool, not a graphics library. The moment a drawing needs thousands of segments or sixty frames a second, the answer is a different tool, and knowing where that line is saves a lot of frustration.",
 },
 "why": {
  "problem": "Teaching programming is hard because the first programs produce text nobody can see. Turtle gives an immediate, visual, unambiguous result: the code either draws the shape or it does not, and the bug is visible as a wrong angle rather than as a wrong number in a terminal. That immediacy is worth more in the first hour than any amount of explanation about variables. That feedback loop is why it has survived since the Logo language.",
  "before": "Before turtle, a first lesson was printing numbers or strings, and the connection between a loop and an outcome was abstract. Turtle made geometry the carrier for sequencing, loops, functions, variables and recursion, which is why it appears in school curricula and in every Python course's first hour. The other thing it teaches without saying so is state: the turtle remembers where it is, and the program's meaning depends on the order of commands, which is the same lesson a debugger teaches later and less gently. That combination of instant feedback and honest state is hard to reproduce with any other first tool, which is the real reason it is still taught.",
  "aside": "The honest limit: it is slow, single threaded and tied to a window. Anything interactive, animated at speed, or headless needs a different approach, and a page about turtle that pretends otherwise is not much use. What is worth knowing is where the boundary sits, so the tool can be used with confidence up to it and swapped out deliberately past it.",
 },
 "concepts": [
  {"name": "The turtle model: a stateful cursor on a canvas",
   "body": "The turtle is an object with a position, a heading and a pen. Every command changes one of those: forward moves along the heading, right turns the heading, penup stops drawing while the position still changes, color sets the pen and fill colour. That statefulness is the thing to understand, because it is what makes turtle programs read as instructions rather than as descriptions: you are not declaring a shape, you are walking one out. The window is a Tk canvas, and the turtle draws onto it through a screen object. Two consequences follow. The drawing is retained rather than redrawn from a scene graph, so anything you want to change later you redraw deliberately. And the screen is a window, so the program depends on a display, which is why a turtle script on a server needs to be told not to open one. It also explains why the object is called a turtle rather than a pen: the original Logo machine was a robot that walked on paper, and the state model in the software is a direct copy of that physical device, which is a good story to tell a beginner because it makes the abstraction concrete, and because it explains why the commands are named after walking rather than after drawing.",
   "code": r"""import turtle

t = turtle.Turtle()
t.speed(0)                  # fastest drawing, no animation per step
t.forward(100)              # move along the heading, drawing
t.right(90)                 # turn 90 degrees clockwise
t.forward(100)
t.penup()                   # move without drawing
t.goto(-50, -50)
t.pendown()
t.color('navy', 'lightblue')
t.begin_fill()
t.circle(40)
t.end_fill()

screen = turtle.Screen()
screen.title('First drawing')
screen.bgcolor('white')
screen.exitonclick()""",
   "lang": "py"},
  {"name": "Coordinates, headings and the shapes they produce",
   "body": "The canvas is a plane with the origin at the centre, x to the right and y upwards, which surprises people who are used to screen coordinates where y grows downwards. The heading starts at zero pointing east and increases counterclockwise, so right(90) turns to south and left(90) turns to north. Almost every turtle exercise is an angle fact: a full turn is 360, so a regular polygon with n sides turns 360/n at each corner, which is why a triangle turns 120 and a hexagon turns 60. Once that relationship is clear, a loop that draws any polygon is three lines, and the same reasoning produces stars, spirals and circles. setheading and towards let you aim at an absolute direction or at a point, which is how you draw between two known coordinates rather than by dead reckoning. It is worth drawing one figure by dead reckoning and the same figure with absolute headings, because the second version is shorter and easier to change, and that comparison teaches something about coordinates that a diagram cannot.",
   "code": r"""import turtle

t = turtle.Turtle()
t.speed(0)

# any regular polygon: exterior angle is 360 / sides
def polygon(sides, size):
    for _ in range(sides):
        t.forward(size)
        t.right(360 / sides)

polygon(3, 120)
polygon(6, 80)

# absolute aiming
t.penup(); t.goto(-150, 100); t.pendown()
t.setheading(t.towards(150, -100))     # point at a coordinate
t.forward(300)

# a star: turn by 144, which is 360 * 2 / 5
for _ in range(5):
    t.forward(160); t.right(144)""",
   "lang": "py"},
  {"name": "Loops, variables and the shapes that emerge",
   "body": "The step from a square to a spiral is one variable. A loop that increases the side length by a few pixels each iteration produces a spiral, and changing the turn angle produces a different family of curves. That is the pedagogical heart of turtle: small changes to a number produce visibly different results, so the learner can experiment and predict. The same loop structure gives you nested loops for grids and tiled patterns, where the outer loop moves the starting position and the inner loop draws one motif. Naming the parameters, sides, size, angle, step, turns a one off drawing into a function that can be reused, and it is the first time many people feel why a function with arguments is worth writing. The exercise worth doing is to draw the same motif at four positions by changing one argument, then to notice that the code got shorter as the flexibility went up, which is the trade functions exist to make.",
   "code": r"""import turtle

t = turtle.Turtle()
t.speed(0)

# spiral: the same two commands, one changing number
for i in range(120):
    t.forward(i * 2)
    t.right(59)

# nested loops: a grid of small squares
t.reset()
t.speed(0)
for row in range(4):
    for col in range(4):
        t.penup()
        t.goto(-180 + col * 90, 120 - row * 90)
        t.pendown()
        for _ in range(4):
            t.forward(60); t.right(90)""",
   "lang": "py"},
  {"name": "Functions and recursion: trees, fractals and why they work",
   "body": "Recursion is where turtle stops being a toy. A tree is a branch that draws a line, turns, draws two smaller trees, and returns; the base case is a branch too short to continue. The code is a dozen lines and the output looks like a plant, which is the clearest demonstration of self similarity most people ever get. The mechanics matter as much as the picture: each recursive call saves the turtle's position and heading, draws, and restores them, which is what a function returning to its caller means in a physical form. Getting the restore wrong produces a drawing that drifts, and the bug is visible immediately. Beyond trees, the same pattern draws the Koch snowflake and the Sierpinski triangle, and each one is a small edit to the previous. The tree is also the best argument for a debugger or a print statement, because the shape tells you which branch went wrong before you have read the code: a figure that leans left means the left call returned without restoring the heading.",
   "code": r"""import turtle

t = turtle.Turtle()
t.speed(0)
t.left(90)                      # point upwards

def branch(length, depth):
    if depth == 0 or length < 5:
        return
    t.forward(length)
    t.right(30)
    branch(length * 0.7, depth - 1)
    t.left(60)
    branch(length * 0.7, depth - 1)
    t.right(30)
    t.backward(length)          # restore position and heading

branch(120, 7)""",
   "lang": "py"},

  {"name": "Speed, animation and the tracer",
   "body": "A turtle drawing that takes a minute is not teaching anything after the first ten seconds. Three settings fix that. speed(0) removes the per step animation and draws as fast as it can. tracer(0) turns off automatic screen updates entirely, so you draw the whole picture and then call update() once, which is the difference between a spiral that takes seconds and one that takes a frame. And hideturtle removes the cursor from the drawing when you only want the marks. The other direction is animation: with tracer on, a loop with a small delay produces motion, which is how turtle games and simulations work. The trade is always the same one: update the screen often and it is smooth but slow, update rarely and it is fast but shows nothing until the end. The other limit is scale: every segment is a retained item on the canvas, so a few thousand are fine and tens of thousands make the window sluggish and the memory climb. Sixty frames a second is not what this toolkit does. When a drawing takes minutes, an animation stutters, or the scene has to be saved and reloaded, the next tool depends on the goal: pygame for games and animation, matplotlib for data driven plots, a web canvas for browser graphics, and a GPU library for anything 3D. Knowing that boundary is part of learning turtle, and it is worth saying to a learner rather than letting them conclude that Python is slow. A useful exercise is to time a two thousand segment drawing and then time the same drawing with tracing off, because the difference is entirely in the redraw and it makes the retained canvas model obvious.",
   "code": r"""import turtle

screen = turtle.Screen()
t = turtle.Turtle()
t.speed(0)

# draw fast: no automatic updates, one update at the end
screen.tracer(0)
for i in range(400):
    t.forward(i * 0.6)
    t.right(59)
screen.update()

# animate: update every step, with a delay
screen.tracer(1, 10)          # redraw every step, 10 ms delay
for _ in range(36):
    t.forward(10)
    t.right(10)

# hide the cursor when the marks are the point
t.hideturtle()""",
   "lang": "py"},
  {"name": "Performance limits: what the canvas can hold, and how to measure it",
   "body": "Turtle keeps every mark as a retained item on a Tk canvas, so the cost of a drawing is the number of items, not the number of pixels. A few thousand segments draw in well under a second; tens of thousands make the window sluggish, make every screen update slower, and climb in memory because each item holds its coordinates. Three settings and one habit keep a drawing inside that budget. tracer(0) with a single update removes the redraw per command, which is where most of the time goes. Fewer, longer segments do the same work with fewer items: a circle drawn with a large steps value is a polygon with that many items, and goto between known points beats a hundred tiny forwards. And the turtle itself can be hidden, which removes one item and the cursor redraw. The habit is to measure instead of guessing: time the drawing, and count the canvas items, because those two numbers tell you whether the problem is arithmetic or rendering, and only one of them is fixed by a faster loop.",
   "code": r"""import time
import turtle

screen = turtle.Screen()
t = turtle.Turtle()
t.speed(0)
screen.tracer(0)                 # no redraw per command: the biggest single win

start = time.perf_counter()
for i in range(2000):
    t.forward(i * 0.2)
    t.right(59)
screen.update()                  # one redraw for the whole drawing
elapsed = time.perf_counter() - start

canvas = screen.getcanvas()
items = len(canvas.find_all())   # one item per segment, plus the turtle
print("segments drawn: 2000, canvas items: %d, %.2fs" % (items, elapsed))

# the same shape with a quarter of the items: fewer, longer segments
t.reset(); t.hideturtle()
screen.tracer(0)
for i in range(0, 2000, 4):
    t.goto(i * 0.2, i * 0.05)
screen.update()
print("canvas items now: %d" % len(screen.getcanvas().find_all()))

# and the check that says the drawing is the limit, not the loop
start = time.perf_counter()
for i in range(2000):
    t.forward(0)                 # arithmetic only, no new items
print("2000 empty iterations: %.4fs" % (time.perf_counter() - start))""",
   "lang": "py"},
  {"name": "Events, keys and a program that responds",
   "body": "Turtle is not only drawing: the screen dispatches events, so a program can respond to keys and clicks. onkey binds a function to a key name, listen makes the window receive key events, and onclick or onscreenclick gives you the coordinates of a click. That is enough to build the classic turtle games: a player that moves with arrow keys, a target that moves when clicked, a race where several turtles advance by random amounts. The structure matters more than the API: the handlers change state, and a loop or a timer redraws. With tracer on, the redraw happens automatically; with tracer off, you call update yourself. This is the same event loop idea as any GUI toolkit, which is why turtle is a reasonable first encounter with event driven programming. The habit to build is that handlers stay small and only change state, while a loop or a timer does the drawing, because a handler that draws a long figure blocks the window exactly as a slow callback blocks a tkinter application.",
   "code": r"""import turtle

screen = turtle.Screen()
player = turtle.Turtle(shape='turtle')
player.penup()

step = 20

def up():    player.sety(player.ycor() + step)
def down():  player.sety(player.ycor() - step)
def left():  player.setx(player.xcor() - step)
def right(): player.setx(player.xcor() + step)

screen.onkey(up, 'Up'); screen.onkey(down, 'Down')
screen.onkey(left, 'Left'); screen.onkey(right, 'Right')
screen.listen()                    # the window now receives key events

def place(x, y):
    player.goto(x, y)
screen.onscreenclick(place)

screen.mainloop()""",
   "lang": "py"},
  {"name": "Multiple turtles: clones, roles and a race",
   "body": "One turtle is a pen, several turtles are actors, and the difference is the moment turtle stops being a drawing tool and becomes a simulation. Each Turtle() instance keeps its own position, heading, pen and colour, and they all draw on the same screen. clone() copies the current turtle's shape and state, which is how you make a set of identical agents without repeating the setup. The trap that catches everyone is the module level functions: turtle.forward(10) moves the default turtle, not the object you created, so a program that mixes the two moves two different cursors and the drawing looks possessed. The second trap is speed, because every turtle is another canvas item to redraw, so a race of five is fine and a swarm of five hundred needs tracer(0) and a redraw per frame rather than per move. The use that teaches the most is a race: several turtles, random steps, a finish line, and a winner printed at the end, because it needs state per turtle, a loop, a random number and a condition all at once.",
   "code": r"""import random
import turtle

screen = turtle.Screen()
screen.setup(width=600, height=400)
screen.tracer(0)                         # redraw once per frame, not per move

track = turtle.Turtle(visible=False)     # the finish line is a turtle too
track.penup(); track.goto(250, -180); track.pendown()
track.left(90)
for _ in range(9):                       # a dashed finish line
    track.forward(20); track.penup(); track.forward(20); track.pendown()

runners = []
colours = ['crimson', 'navy', 'seagreen', 'orange', 'purple']
for i, colour in enumerate(colours):
    r = turtle.Turtle(shape='turtle')
    r.color(colour)
    r.penup()
    r.goto(-280, 160 - i * 60)
    runners.append(r)

# clone() is the other way to make an actor: a copy of the current state
leader = turtle.Turtle(shape='turtle')
leader.penup(); leader.goto(-280, -160)
follower = leader.clone()
follower.color('grey')

winner = None
while winner is None:
    for r in runners:
        r.forward(random.randint(1, 12))
        if r.xcor() >= 250:
            winner = r.pencolor()
            break
    screen.update()                      # one redraw for the whole frame

print('winner:', winner)
screen.exitonclick()""",
   "lang": "py"},
  {"name": "Colour, fills and text",
   "body": "Colour in turtle has two channels: the pen colour and the fill colour, set together with color(pencolor, fillcolor) or separately. A filled shape needs begin_fill before the outline and end_fill after it, and the fill follows the path the turtle walked, which is why a shape drawn with penup has no fill. Colour can be a name, a hex string or an rgb tuple, and the range for rgb depends on the colour mode, which is a common source of wrong colours when values are passed in the wrong scale. Text is written with write, with a font tuple and an alignment, and it is drawn at the turtle's position like any other mark. These are the details that separate a diagram from a doodle, and they are also the first place a learner meets the idea of an API with options rather than a single command. The practical test of a legible figure is whether it survives being printed in greyscale: a fill that looked distinct in colour becomes the same grey as the outline, and a label that sat on a light background disappears entirely.",
   "code": r"""import turtle

t = turtle.Turtle()
t.speed(0)

# pen and fill colours
t.color('#1f4e79', '#a8c6e8')
t.begin_fill()
for _ in range(4):
    t.forward(120); t.right(90)
t.end_fill()

# rgb, with the mode set explicitly
turtle.colormode(255)
t.color((220, 90, 60))
t.circle(30)

# text with a font and alignment
t.penup(); t.goto(0, -160); t.pendown()
t.write('Figure 1: a square', align='center', font=('Arial', 14, 'normal'))""",
   "lang": "py"},
  {"name": "Saving the drawing, and running without a window",
   "body": "A turtle drawing lives on a Tk canvas, and saving it is not a file format feature: there is no save as PNG. What you have is the canvas, and the canvas can be exported as a PostScript file with getcanvas().postscript(), which you can then convert. That is the honest answer, and it is why most turtle output ends up as a screenshot. On a machine with no display, turtle needs a backend that does not open a window, which on Linux means an X virtual framebuffer, and the program also has to avoid exitonclick and mainloop, which wait for a person who is not there. Knowing this before writing a headless test saves an afternoon: the drawing code can be tested by checking the turtle's final position and heading rather than by comparing images. That distinction is worth teaching early: a test that asserts geometry is fast, stable and readable, while a test that compares pixels fails on a font change and teaches nothing about the bug.",
   "code": r"""import turtle

t = turtle.Turtle()
for _ in range(4):
    t.forward(100); t.right(90)

# the canvas can write PostScript, which converts to PDF or PNG
canvas = turtle.getcanvas()
canvas.postscript(file='drawing.eps', colormode='color')
# then, outside Python: ps2pdf drawing.eps drawing.pdf

# headless on Linux: xvfb-run python drawing.py
# and do not call exitonclick or mainloop in that mode

# test the geometry rather than the picture
assert abs(t.xcor()) < 1e-6 and abs(t.ycor()) < 1e-6
assert t.heading() % 360 == 0""",
   "lang": "py"},
 ],
 "worked": [
  {"title": "The square that came out as a triangle",
   "problem": "A first lesson asks for a square. The program runs and draws three sides and a diagonal, and the learner cannot see why. The code looks like four sides to them.",
   "steps": [
    {"text": "Count the iterations rather than the lines of code. A loop of range(3) draws three sides, and the diagonal is the fourth segment closing the shape.",
     "code": r"""for _ in range(3):        # three sides, not four
    t.forward(100)
    t.right(90)"""},
    {"text": "Check the angle as a fact about polygons rather than a guess: a regular polygon with n sides turns 360/n at each corner.",
     "code": r"""def polygon(sides, size=100):
    for _ in range(sides):
        t.forward(size)
        t.right(360 / sides)

polygon(4)     # square: 90 degrees
polygon(3)     # triangle: 120 degrees"""},
    {"text": "Make the drawing legible while debugging: slower speed, a visible cursor, and a print of the heading after each turn.",
     "code": r"""t.speed(1)
for i in range(4):
    t.forward(100)
    t.right(90)
    print(i, t.heading())"""},
    {"text": "Confirm the shape closes by checking the turtle is back where it started, which is the assertion that turns a drawing exercise into a test.",
     "code": r"""assert abs(t.xcor()) < 1e-6 and abs(t.ycor()) < 1e-6"""},
   ],
   "final": "Three iterations and a 90 degree turn produce a triangle with a closing segment. The fix is a loop count and an angle rule, and the habit worth keeping is asserting the final position rather than judging the picture by eye. The same habit catches the next three lessons: a shape that nearly closes, a loop that runs one time too many, and a turn that should have been a multiple of the polygon angle."},
  {"title": "The spiral that took four minutes to draw",
  "problem": "A program draws a 400 segment spiral. It is correct and unusable: the class has moved on by the time it finishes, and the window flickers the whole time.",
  "steps": [
    {"text": "Turn off the per step animation. speed(0) removes the delay between commands, which is most of the wall clock time.",
     "code": r"""t.speed(0)"""},
    {"text": "Turn off automatic screen updates and draw the whole figure, then update once. This is the change that takes minutes down to a second.",
     "code": r"""screen.tracer(0)
for i in range(400):
    t.forward(i * 0.6); t.right(59)
screen.update()"""},
    {"text": "Hide the cursor if the marks are the point, and check that nothing else in the program relies on watching the turtle move.",
     "code": r"""t.hideturtle()"""},
    {"text": "Measure it, so the improvement is a number rather than a feeling.",
     "code": r"""import time
import turtle

screen = turtle.Screen()
t = turtle.Turtle()
t.speed(0)

start = time.perf_counter()
screen.tracer(0)
for i in range(400):
    t.forward(i * 0.6)
    t.right(59)
screen.update()
print(f'{time.perf_counter() - start:.2f}s')"""},
   ],
   "final": "Animation was on for every one of four hundred segments. speed(0) plus tracer(0) with a single update turns a four minute drawing into a fraction of a second, and the measurement is what stops the setting being removed by accident. It is worth printing the time next to the drawing in the lesson notes, because a number is more convincing than an instruction."},
  {"title": "The tree that grew sideways",
  "problem": "A recursive tree draws the trunk and the first pair of branches, then the whole figure drifts across the canvas and the branches do not meet the trunk.",
   "steps": [
    {"text": "Check that every recursive call returns the turtle to where it started. The usual bug is turning without turning back, or forward without a matching backward.",
     "code": r"""def branch(length, depth):
    if depth == 0:
        return
    t.forward(length)
    t.right(30)
    branch(length * 0.7, depth - 1)
    t.left(60)                     # undo the right, then go left
    branch(length * 0.7, depth - 1)
    t.right(30)                    # undo the left
    t.backward(length)             # back to the start point"""},
    {"text": "Print the position and heading at the start and end of a call to prove the restore works, rather than reading the code again.",
     "code": r"""def branch(length, depth):
    start = (t.xcor(), t.ycor(), t.heading())
    if depth > 0 and length >= 5:
        t.forward(length)
        t.right(30)
        branch(length * 0.7, depth - 1)
        t.left(60)
        branch(length * 0.7, depth - 1)
        t.right(30)
        t.backward(length)
    end = (t.xcor(), t.ycor(), t.heading())
    assert all(abs(a - b) < 1e-6 for a, b in zip(start, end)), (start, end)"""},
    {"text": "Reduce the depth to two or three while debugging, so the shape is small enough to reason about.",
     "code": r"""branch(120, 2)      # debug
branch(120, 7)      # the real drawing"""},
    {"text": "Only then tune the angles and the length ratio, because those change the look rather than the correctness.",
     "code": r"""branch(length * 0.7, depth - 1)     # ratio controls the taper
t.right(30)                          # angle controls the spread"""},
   ],
   "final": "The turn was not undone before the second recursive call, so each branch started from the wrong heading. A matching turn and a backward, plus an assertion on position and heading, makes the recursion provably balanced. Once the balance is right, the angle and the length ratio become design decisions rather than debugging, which is where the fun starts."},
  {"title": "The drawing that would not save",
  "problem": "A learner finishes a drawing and wants a PNG for a report. There is no save option, the screenshot is low resolution, and the same script fails on the school's server with no display.",
  "steps": [
    {"text": "Export the canvas rather than looking for a save command. Turtle has no image format of its own, but the Tk canvas underneath can write PostScript.",
     "code": r"""canvas = turtle.getcanvas()
canvas.postscript(file='drawing.eps', colormode='color')"""},
    {"text": "Convert the PostScript to a format the report accepts, outside Python.",
     "code": r"""ps2pdf drawing.eps drawing.pdf
# or, for a raster: ghostscript or ImageMagick, at a chosen dpi"""},
    {"text": "For the headless machine, provide a virtual display and remove the calls that wait for a person.",
     "code": r"""# no exitonclick, no mainloop in this mode
xvfb-run -a python drawing.py"""},
    {"text": "Test the geometry rather than the image, so the drawing is verifiable in CI where there is no window.",
     "code": r"""assert abs(t.xcor()) < 1e-6 and abs(t.ycor()) < 1e-6
assert round(t.heading()) % 360 == 0"""},
   ],
   "final": "There is no PNG, and looking for one wastes an afternoon. The canvas writes PostScript, the server needs a virtual display, and the geometry assertions are what make the drawing testable without a screen, which matters more as the drawings get bigger and a pixel comparison becomes slower and more brittle than the geometry check. That is the part that survives into other graphics work: assert the model, not the pixels."},
 ],
 "mistakes": [
  {"title": "Forgetting the 360 degrees rule",
   "wrong": r"""for _ in range(5):
    t.forward(100); t.right(72)     # guessing at the angle""",
   "right": r"""def polygon(sides, size):
    for _ in range(sides):
        t.forward(size); t.right(360 / sides)""",
   "why": "A closed regular polygon turns through a full circle once, so the exterior angle is 360 divided by the number of sides. Guessing produces shapes that nearly close, which looks like a rounding problem rather than an angle one. Writing the rule as a function makes every polygon a parameter rather than a memory test, and it is the first place a beginner sees a formula earn its keep."},
  {"title": "Animating every segment of a large drawing",
   "wrong": r"""t.speed(1)
for i in range(400):
    t.forward(i); t.right(59)""",
   "right": r"""screen.tracer(0)
t.speed(0)
for i in range(400):
    t.forward(i); t.right(59)
screen.update()""",
   "why": "Each command triggers a canvas update and a delay, so a large drawing takes minutes and flickers the whole time. tracer(0) suspends the automatic redraw and update() draws once at the end, which is the single biggest speed change available in turtle, and the one most tutorials mention last, usually after a class has already given up on a slow spiral, which is the wrong order to learn it in and the reason the setting belongs in the starter template rather than in the notes."},
  {"title": "Recursing without restoring the turtle's state",
   "wrong": r"""def branch(length, depth):
    if depth == 0: return
    t.forward(length); t.right(30)
    branch(length * 0.7, depth - 1)
    branch(length * 0.7, depth - 1)     # heading already turned""",
   "right": r"""def branch(length, depth):
    if depth == 0: return
    t.forward(length); t.right(30)
    branch(length * 0.7, depth - 1)
    t.left(60)
    branch(length * 0.7, depth - 1)
    t.right(30); t.backward(length)""",
   "why": "A recursive call inherits the turtle's position and heading, so the second call starts wherever the first one left off and the figure drifts. Every turn needs an equal and opposite turn before the next branch, and every forward needs a backward before returning. An assertion comparing position and heading at entry and exit catches it immediately."},
  {"title": "Drawing a filled shape with the pen up",
   "wrong": r"""t.penup()
t.begin_fill()
t.circle(40)
t.end_fill()          # nothing to fill: no path was drawn""",
   "right": r"""t.pendown()
t.begin_fill()
t.circle(40)
t.end_fill()""",
   "why": "A fill follows the path the turtle actually walked, so a shape drawn with the pen up has no path and fills nothing. The same confusion appears with a shape drawn in pieces: begin_fill has to wrap the whole outline, not each segment, or you get several fills with visible seams."},
  {"title": "Assuming a window exists",
   "wrong": r"""# in a test suite or on a server
screen.exitonclick()
screen.mainloop()""",
   "right": r"""# headless: xvfb-run -a python script.py, and no mainloop
# and test the geometry, not the picture
assert abs(t.xcor()) < 1e-6""",
   "why": "Turtle draws into a Tk window, so a machine with no display either fails or hangs waiting for a click that will never come. Providing a virtual display makes the drawing code runnable, and asserting on position and heading makes it testable without comparing images, which is what makes a drawing script fit into a test suite at all."},
 ],
 "interview": [
  {"q": "What is the turtle, in terms of state?",
   "a": "An object with a position, a heading and a pen state, drawing onto a Tk canvas. Commands change that state rather than declaring a shape, so a turtle program is a walk rather than a description. That is why the same two commands in a loop produce different shapes depending on the numbers, and why reading a turtle program means tracking state rather than reading a declaration, which is a skill that transfers to every imperative program afterwards."},
  {"q": "Why does a polygon turn by 360 divided by its number of sides?",
   "a": "Because walking a closed regular polygon turns the turtle through one full circle in total, so each of the n corners accounts for 360/n of that turn. A triangle turns 120, a square 90, a hexagon 60. Stars use a multiple of that step, which is why a five pointed star turns 144, two fifths of a full turn rather than one fifth, which is the kind of arithmetic that makes a shape work or nearly work."},
  {"q": "How do you make a large turtle drawing fast?",
   "a": "Set speed(0) to remove the per command delay, and tracer(0) to suspend automatic screen updates, drawing the whole figure and calling update() once. Hiding the turtle removes the cursor from the drawing. Those three take a four minute spiral down to well under a second, and the difference is almost entirely the redraw rather than the arithmetic, which is worth knowing when the same trick is needed in another canvas library."},
  {"q": "How does recursion produce a tree?",
   "a": "A branch draws a line, turns, calls itself twice with a shorter length, and returns. The base case is a length or depth too small to continue. Each call inherits the turtle's position and heading, so the function has to undo its turns and step back before returning, which is what makes the recursion visually balanced, and what a position and heading assertion proves in a test rather than in a comment."},
  {"q": "How do you handle events in turtle?",
   "a": "Bind handlers with onkey, onscreenclick or onclick, call listen so the window receives key events, and keep the program alive with mainloop. Handlers change state and the screen redraws, either automatically with tracer on or when you call update. It is the same event loop model as any GUI toolkit, which is why turtle works as a first introduction to event driven code without needing a toolkit's worth of concepts first, and without a framework to install."},
  {"q": "How do you save a turtle drawing as an image?",
   "a": "Turtle has no image format of its own. The underlying Tk canvas can write PostScript with getcanvas().postscript(), which you convert to PDF or a raster with an external tool. Everything else is a screenshot, which is why the honest answer includes the conversion step rather than a single function name, because the export and the conversion are two steps and only one of them is Python."},
  {"q": "How would you test a turtle program?",
   "a": "Assert on the turtle's state rather than the pixels: final position, heading, and the number of segments drawn. Those assertions run headless and catch the geometry bugs that matter. Image comparison is possible but brittle, and it needs a display or a virtual one."},
  {"q": "What is the difference between penup and hideturtle?",
   "a": "penup stops the turtle drawing while it still moves, so the position changes without a mark. hideturtle hides the cursor itself and leaves the drawing behaviour unchanged. Confusing them is why a shape sometimes has an unexpected line across it, or why the turtle is visible in a finished figure."},
  {"q": "Where does turtle stop being the right tool?",
   "a": "When the drawing has tens of thousands of segments, when the animation needs to be smooth, or when the scene has to be saved and reloaded. The canvas retains every item, so redraws get slower and memory climbs. Games go to pygame, data plots to matplotlib, and anything with sprites or shaders to a real graphics library."},
  {"q": "How does turtle relate to tkinter?",
   "a": "Turtle is built on tkinter: the window is a Tk window, the drawing surface is a Canvas, and the loop is Tk's event loop. That is why turtle inherits tkinter's strengths, cross platform and no dependencies, and its limits, a single threaded loop and a retained canvas. It also means the canvas tricks, like the PostScript export, are tkinter tricks."},
 ],
 "practice": [
  {"task": "Write a polygon function that takes sides and size, draw three polygons with it, and assert that the turtle returns to its starting position after each one.",
   "good": "Every shape closes, the function has no magic numbers, and the assertions pass for a triangle, a square and a hexagon, which proves the angle rule rather than a remembered constant. Add a seven sided shape afterwards and the rule is doing real work, because nobody remembers 51.4 degrees and the formula does."},
  {"task": "Draw a spiral of four hundred segments twice: once with the default animation and once with tracer off and a single update. Time both.",
   "good": "The second version finishes in a fraction of the time, the two drawings are identical, and you can say which setting caused the difference rather than guessing, which is the whole point of timing it twice rather than trusting a feeling about speed."},
  {"task": "Build a small clickable scene: arrow keys move a turtle, a click moves it to the pointer, and a key resets it to the centre. Then add a text label with a font and a colour.",
   "good": "The handlers change state, the redraw is visible immediately, and the label is legible at the default window size, which is the point where turtle starts to feel like a small application rather than a drawing exercise, and where the next step stops being turtle and starts being pygame, matplotlib or a browser canvas, depending on what the drawing is for, and knowing that is more useful than defending the tool to someone who has outgrown it."},
 ],
 "next": [
  ["Matplotlib", "matplotlib"],
  ["Tkinter", "tkinter"],
  ["Pandas", "pandas"],
 ],
}

COMPANY = [
 {"title": "A school's introduction to programming course",
  "context": "A secondary school teaches a first term of programming with turtle: sequencing, loops, functions and recursion, with students on shared machines and a mix of Windows laptops and a Linux lab.",
  "flow": [
   "Each lesson starts from a drawing the students can see and reproduce",
   "The teacher introduces one construct at a time and the drawing changes",
   "Students work in pairs on a shared machine, with the teacher circulating",
   "Work is saved as PostScript converted to PDF, because the lab has no screenshot tooling"],
  "failures": [
   {"what": "A class of thirty machines spent most of a lesson watching a spiral draw itself.",
    "why": "The starter code had the default animation speed, so a four hundred segment spiral took minutes on every machine.",
    "fix": "Put speed(0) and tracer(0) in the starter template, with a single update at the end, and taught the setting explicitly in the second lesson."},
   {"what": "Students lost work when the lab machines were reset overnight.",
    "why": "Drawings existed only in a window, and nothing had been exported, because turtle has no save command and nobody had shown the canvas export.",
    "fix": "Added a three line save step to the template that writes PostScript, and a conversion command the students run to get a PDF for their folder."},
   {"what": "The recursion lesson failed for the whole class on the Linux lab machines.",
    "why": "The example called mainloop at the end, and on a machine without a display the program hung rather than drawing.",
    "fix": "Removed the blocking calls from the lesson code, ran the drawing examples under a virtual display, and kept mainloop only for the interactive examples."},
  ],
  "question": "If a student cannot see the drawing on their machine, what is the first thing they should check?"},
 {"title": "An internal tool that generates diagrams",
  "context": "A small engineering team generates simple annotated diagrams, boxes, arrows and labels, from data with turtle, then converts them to PDF for documentation, because nobody wanted to add a graphics dependency.",
  "flow": [
   "A script reads a small data file describing boxes and connections",
   "Turtle draws boxes at computed coordinates with labels inside them",
   "Arrows are drawn with setheading and towards between box edges",
   "The canvas is exported as PostScript and converted to PDF for the docs build"],
  "failures": [
   {"what": "The documentation build failed on the CI runner.",
    "why": "The script opened a turtle window and called mainloop, and the CI machine has no display.",
    "fix": "Ran the generator under a virtual display, removed the blocking calls, and asserted the final turtle state instead of waiting for a click."},
   {"what": "Diagrams came out with arrows pointing away from the target box.",
    "why": "The heading was set with towards before the turtle had been moved to the source point, so the angle was computed from the wrong origin.",
    "fix": "Moved to the source point with penup, then set heading with towards the target, and added a unit test on the computed angle for two known points."},
   {"what": "A diagram with two hundred boxes took twenty seconds and the CI job timed out.",
    "why": "Every segment and label was drawn with animation on, and the canvas redrew after each item.",
    "fix": "Turned off tracing for the whole drawing and updated once at the end, which brought the build under a second."},
  ],
  "question": "Is turtle still the right tool for this generator, and what would replacing it cost?"},
]

PROJECTS = [
 {"title": "A polygon function with assertions",
  "brief": "Write polygon(sides, size), draw three shapes with it, and assert that the turtle returns to its starting point after each one.",
  "time": "",
  "stack": "functions, angles, assertions",
  "steps": ["Write the function with the 360/sides rule",
            "Draw a triangle, square and hexagon with it",
            "Assert the final position and heading after each",
            "Change the turn to a multiple and draw a star"],
  "done": ["Every shape closes exactly",
           "The function has no hard coded angles",
           "The assertions pass for all three shapes"],
  "learn": ""},
 {"title": "The same spiral, twice as fast",
  "brief": "Draw a four hundred segment spiral with animation, then with tracer off and a single update, and time both.",
  "time": "",
  "stack": "tracer, speed, timing",
  "steps": ["Draw with the defaults and time it",
            "Set speed(0) and tracer(0), draw, then update once",
            "Time the second version and compare",
            "Confirm the two images are identical"],
  "done": ["The second version is an order of magnitude faster",
           "Both drawings look the same",
           "You can name which setting did what"],
  "learn": ""},
 {"title": "A clickable scene with keys and text",
  "brief": "Arrow keys move a turtle, a click moves it to the pointer, a key resets it, and a labelled caption sits under the scene.",
  "time": "",
  "stack": "onkey, onscreenclick, listen, write",
  "steps": ["Bind the arrow keys and call listen",
            "Add a click handler that moves to the coordinates",
            "Add a reset key that returns to the centre",
            "Write a caption with a font and an alignment"],
  "done": ["Keys and clicks both move the turtle",
           "Reset returns position and heading to the start",
           "The caption is legible at the default window size"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "debugging", "practical",
 "practical", "debugging", "fundamentals", "system design", "fundamentals",
]

DIAGRAMS = {
 "concept": {
  "The turtle model: a stateful cursor on a canvas": {
   "svg": chain([
    {"t": "Position", "s": "x and y on the plane", "f": "y assumed to grow downwards"},
    {"t": "Heading", "s": "degrees, zero is east", "f": "angle guessed, shape nearly closes"},
    {"t": "Pen", "s": "up or down, colour", "f": "pen up while filling, nothing fills"},
    {"t": "Canvas", "s": "retained marks on Tk", "f": "redraws pile up, window slows"},
   ]),
   "caption": "Three pieces of state and a canvas: every turtle bug is in one of the four.",
   "steps": steps(
    ("Set the position", "where the mark starts", "a start point on the plane", "origin assumed at the top left"),
    ("Set the heading", "which way forward is", "an angle in degrees", "turn guessed rather than computed"),
    ("Choose the pen", "draw or just move", "a path with a colour", "pen up during a fill"),
    ("Draw on the canvas", "marks are retained", "a finished figure", "thousands of items, slow redraw"),
   ),
  },
  "Speed, animation and the tracer": {
   "svg": chain([
    {"t": "Command", "s": "forward, right, circle", "f": "one command per frame, minutes of drawing"},
    {"t": "Tracer", "s": "automatic redraw on or off", "f": "left on for a large figure"},
    {"t": "Canvas", "s": "collects the items", "f": "redraw after every segment"},
    {"t": "update()", "s": "draws once at the end", "f": "never called, blank window"},
   ]),
   "caption": "Turtle is slow by default because it redraws as it walks. The tracer decides when it draws.",
   "steps": steps(
    ("Issue commands", "state changes", "a path in progress", "speed left at the default"),
    ("Suspend redraws", "tracer(0)", "a canvas not yet updated", "tracer off and no update"),
    ("Draw the figure", "as fast as possible", "all segments on the canvas", "animation per segment"),
    ("Update once", "one redraw", "a visible finished drawing", "a blank window that never updates"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "The turtle model: a stateful cursor on a canvas": {
  "id": "p7CiFhiTdvY",
  "title": "Python Turtle Graphics Tutorial #1 - Introduction",
  "channel": "Tech With Tim",
  "length": "8:37",
  "views": "340K",
  "why": "Eight minutes to a first drawing with the commands explained one at a time, which is the right pace for the state model. Eight years old, and nothing in it has changed.",
 },
 "Coordinates, headings and the shapes they produce": {
  "id": "pxKu2pQ7ILo",
  "title": "Complete Python Turtle Graphics Overview! (From Beginner to Advanced)",
  "channel": "Keith Galli",
  "length": "39:29",
  "views": "827K",
  "why": "The most thorough single turtle video in the pool: coordinates, headings, polygons, fills and events, in order. Long, but it is the one to watch if you only watch one.",
 },
 "Loops, variables and the shapes that emerge": {
  "id": "xoKKzncO8Xo",
  "title": "Graphical Python Programming For Beginners with Turtle",
  "channel": "NeuralNine",
  "length": "26:40",
  "views": "39.9K",
  "why": "Builds from single commands to loops that produce patterns, which is exactly the step this section describes. Recent enough to match the current API.",
 },
 "Functions and recursion: trees, fractals and why they work": {
  "id": "WEUloPdIfRk",
  "title": "Python Turtle - Code a House Tutorial",
  "channel": "Geek Tutorials",
  "length": "23:43",
  "views": "105.6K",
  "why": "A structured drawing built from functions rather than one long script, which is the habit before recursion. It does not cover recursion itself, so pair it with the tree example here.",
 },
 "Speed, animation and the tracer": {
  "id": "TUey8tDONiI",
  "title": "Introduction - Python Turtle Graphics Tutorial 1",
  "channel": "Turtle Code",
  "length": "2:09",
  "views": "69K",
  "why": "Two minutes that show the window, the turtle and the speed setting, which is the fastest way to see why the default feels slow. Honest gap: nothing in this pool explains the tracer properly, so that material comes from the docs.",
 },
 "Events, keys and a program that responds": {
  "id": "gQP0geNsO4A",
  "title": "Python Beginner Project Tutorial - Turtle Racing!",
  "channel": "Tech With Tim",
  "length": "55:36",
  "views": "65.3K",
  "why": "A complete project with several turtles, random movement and a finish line, which is the clearest demonstration of state plus a loop in turtle. Long, and worth it if you want to see a whole program assembled.",
 },
 "Colour, fills and text": {
  "id": "0nGwqUT43TA",
  "title": "Python Turtle Tutorial - Code Your First Game!",
  "channel": "Code of the Future",
  "length": "31:51",
  "views": "66.4K",
  "why": "Uses colours, fills and text in the course of building something, which is how those details stick. It is a game rather than a figure, so the styling is practical rather than precise.",
 },
 "Saving the drawing, and running without a window": {
  "id": "Tk2Dhp876UY",
  "title": "Introduction to Python Turtle",
  "channel": "Geek Tutorials",
  "length": "16:07",
  "views": "94.2K",
  "why": "Covers the window, the screen settings and the basic commands, which is the context you need before exporting a canvas. Honest gap: no video here covers the PostScript export or headless running.",
 },
}
