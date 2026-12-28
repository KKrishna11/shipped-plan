# -*- coding: utf-8 -*-
"""Deep page: Tkinter."""

from diagrams import chain, steps

PAGE = {
 "title": "Tkinter",
 "standfirst": "Tkinter is the GUI toolkit that ships with Python. It is not pretty and it is not modern, and it is the fastest way to put a real window, a form and a table in front of someone without adding a dependency or a web server.",
 "what": {
  "plain": "Tkinter is Python's binding to Tk, a small cross platform toolkit. You create a root window, add widgets to it, choose a geometry manager to lay them out, and hand control to an event loop that redraws and dispatches clicks. ttk is the themed widget set that looks native on each platform, and it is what you should be building with. There is no markup, no CSS and no separate UI file unless you choose one: the interface is Python code that builds a widget tree, which makes it easy to write and easy to make a mess of.",
  "picture": "A data entry tool freezes for eight seconds whenever someone imports a file. The window greys out, Windows offers to close it, and the only fix anybody finds is to import smaller files. The work was running on the same thread as the event loop.",
  "aside": "Tkinter is for internal tools, scripts with a face, and quick utilities. For anything a stranger will use, a web interface or a native toolkit is usually the better investment.",
 },
 "why": {
  "problem": "A lot of useful work sits behind a folder of scripts that only their author can run. A small window with three fields and a button turns that into something a colleague can use, and tkinter does it with no install, no build step and no dependency that can break. That is why it survives: it is already there, on every machine that has Python, including the locked down ones where nothing else can be installed. The flip side is that the interface will look like tkinter, and no amount of theming changes that for a user who spends their day in a modern web app.",
  "before": "The alternatives were a web app, which needs a server and a browser and a deployment story, or a native toolkit binding, which needs wheels that match the platform. tkinter needs neither, at the cost of looking like it was designed in 2005 and behaving differently in a few places on each platform, mostly around fonts, scaling and the file dialogs. Those three are also where a bug will be reported, so they are worth checking on the target machine before anyone else does.",
  "aside": "The honest trade: you get zero dependencies and a real window, and you accept an older look, a small widget set, and layout that you control by hand rather than with a stylesheet, which is more work per screen and less work per dependency. For a tool with three screens that trade is obvious; for a product with thirty it is the wrong way round.",
 },
 "concepts": [
  {"name": "What tkinter is, and where it stops being enough",
   "body": "tkinter is a thin wrapper over Tcl/Tk, shipped with Python, which is why it is the fastest way to put a window on a script. It gives you the widget set, a geometry manager, an event loop and a canvas, and it needs no dependency at install time. That is enough for an internal tool, a data importer, a form over a database, a small dashboard, or a script that needs a file picker. It stops being enough when the interface has to look like the rest of the product, when it needs a modern table with sorting and virtual scrolling, when it has to be accessible to a screen reader, or when several people have to work on the interface at once. The honest split: use tkinter for a tool that one team runs on their own machines, and reach for something else when the interface is the product. Packaging is part of the decision: PyInstaller turns a tkinter script into an executable, and the first time you ship one you discover the platform differences in fonts, DPI and icon handling that a web page hides from you.",
   "code": r"""import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.title('Importer')
root.geometry('520x320')

frame = ttk.Frame(root, padding=12)
frame.grid(row=0, column=0, sticky='nsew')

ttk.Label(frame, text='File').grid(row=0, column=0, sticky='w')
ttk.Entry(frame, textvariable=tk.StringVar()).grid(row=0, column=1, sticky='ew')
ttk.Button(frame, text='Import').grid(row=1, column=1, sticky='e')

root.mainloop()

# packaging, when the tool has to run on someone else's machine
# pip install pyinstaller
# pyinstaller --noconsole --onefile importer.py""",
   "lang": "py"},
  {"name": "Widgets and the widget tree",
   "body": "Every widget has a parent, and the tree that results is the whole structure of the interface. A Frame is the container you will use most, because grouping widgets into frames is how you get independent layout regions. The widgets you will actually reach for are Label, Entry, Button, Checkbutton, Combobox, Treeview for tables and trees, Text for multi line input, and Canvas for drawing. A widget's options are set at creation or with configure later, and its state is read through a variable rather than by asking the widget, which is the pattern that keeps code readable. Two practical rules: give every widget an explicit parent rather than relying on the default root, and keep a reference to any widget you will need to update, because a widget with no reference can be garbage collected while still on screen. The same applies to images and to any object you create inline: assign it to a variable on the frame or the window, and the reference lives as long as the interface does. It is a bug that shows up as a blank label or a missing image on one platform and not another, which makes it expensive to find later.",
   "code": r"""import tkinter as tk
from tkinter import ttk

root = tk.Tk()
form = ttk.Frame(root, padding=12)
form.grid(row=0, column=0, sticky='nsew')

name = tk.StringVar()
ttk.Label(form, text='Name').grid(row=0, column=0, sticky='w')
ttk.Entry(form, textvariable=name).grid(row=0, column=1, sticky='ew')

active = tk.BooleanVar(value=True)
ttk.Checkbutton(form, text='Active', variable=active).grid(row=1, column=1, sticky='w')

choice = tk.StringVar()
ttk.Combobox(form, textvariable=choice, values=['draft', 'live']).grid(row=2, column=1, sticky='ew')

table = ttk.Treeview(form, columns=('name', 'status'), show='headings', height=8)
table.heading('name', text='Name'); table.column('name', width=200)
table.grid(row=3, column=0, columnspan=2, sticky='nsew')""",
   "lang": "py"},
  {"name": "pack, grid and place, and never two in one container",
   "body": "There are three geometry managers and one rule: a container uses one of them, not two. pack stacks widgets along a side, grid places them in rows and columns, place puts them at absolute coordinates. Mixing pack and grid in the same parent is the error that produces a window that will not appear, or appears with nothing in it, and it is the single most common tkinter mistake. In practice grid is the right choice for forms and tables because it matches how people describe layouts, pack is fine for a toolbar or a stack of buttons, and place is for overlays and canvases. grid also supports padding, sticky to control which edges a widget sticks to, and columnspan or rowspan for cells that cover more than one row or column. Padding is set per cell rather than per widget, which is a useful habit: the spacing belongs to the layout, so changing it does not mean touching every widget. When a layout looks wrong, the fix is usually a missing sticky or a column that has no weight, not a different geometry manager. Switching managers to fix a spacing problem is the most common way a working window becomes two broken ones. One manager per container, weights on the rows that should grow, sticky on the children that should fill, and the layout stops being a mystery, which is the whole of the resize problem and the reason this section exists, since every tkinter layout question eventually reduces to which rows grow and what fills the cells, and almost never to a choice of geometry manager.",
   "code": r"""# grid: rows and columns, sticky controls which edges a widget fills
ttk.Label(form, text='Name').grid(row=0, column=0, sticky='w', padx=(0, 8), pady=4)
ttk.Entry(form, textvariable=name).grid(row=0, column=1, sticky='ew')
ttk.Button(form, text='Save').grid(row=1, column=1, sticky='e')

# pack: a vertical stack, or a toolbar across the top
toolbar = ttk.Frame(root)
toolbar.pack(side='top', fill='x')
ttk.Button(toolbar, text='Open').pack(side='left', padx=4)

# the error: two managers in one container
# TclError: cannot use geometry manager grid inside .frame which already has
# slaves managed by pack""",
   "lang": "py"},
  {"name": "Layout that survives resizing",
   "body": "A window that looks right at its first size and falls apart when it is resized has one cause: the container was never told which rows and columns should absorb the extra space. grid does that with rowconfigure and columnconfigure and a weight; a weight of zero means the row keeps its size, and a positive weight means it takes a share of what is left. The other half is making the container itself expand: the root needs a grid row and column with weight, and the frame inside it needs sticky='nsew' so it fills the cell. A minimum size with minsize stops a layout collapsing to nothing, and geometry sets the starting size. Once those three are right, the interface behaves like an application rather than a dialog that only works at one size. It is worth testing at the minimum size and at a maximised window, because those are the two extremes that expose a missing weight, and it is worth setting the minimum size before anyone else runs the tool on a laptop with a smaller screen than yours.",
   "code": r"""root = tk.Tk()
root.geometry('640x420')
root.minsize(480, 320)

root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=1)

frame = ttk.Frame(root, padding=12)
frame.grid(row=0, column=0, sticky='nsew')

frame.columnconfigure(1, weight=1)      # the entry column grows
frame.rowconfigure(3, weight=1)         # the table absorbs vertical space

table.grid(row=3, column=0, columnspan=2, sticky='nsew')""",
   "lang": "py"},

  {"name": "Events, callbacks and the event loop",
   "body": "A Tk application is a loop that waits for events and calls your functions. The pieces worth knowing are four. `command=` takes a callable with no arguments, which is why passing a function call instead of the function is the classic bug: `command=on_save()` runs at build time and passes its return value. `bind` gives you an event object, and returning the string 'break' stops Tk's own handler, which is what you want when Enter in an entry should save rather than insert a newline. `after` schedules a function to run later without blocking, which is how animations, polling and debounces are written. And the event object carries what you need to decide: `event.widget` is the widget that fired, `event.keysym` is which key, `event.x` and `event.y` are the position. Two habits prevent most of the confusion: keep a reference to every widget you bind to, because a widget with no Python reference can be garbage collected while still on screen, and do not call `update()` inside a callback to force a redraw, because that re-enters the loop and can run the same handler again.",
   "code": r"""import datetime

status = tk.StringVar(value='Ready')
entry = ttk.Entry(form, textvariable=name)
entry.grid(row=0, column=1, sticky='ew')

def on_save():
    record = {'name': name.get(), 'active': active.get()}
    status.set('Saved')

ttk.Button(form, text='Save', command=on_save).grid(row=1, column=1)

# bind gives you the event object
def on_return(event):
    on_save()
    return 'break'          # stop the default handler

entry.bind('<Return>', on_return)
root.bind('<Control-s>', lambda e: on_save())

# after: schedule work without blocking the loop
def tick():
    status.set(datetime.now().strftime('%H:%M:%S'))
    root.after(1000, tick)      # reschedules itself every second
tick()""",
   "lang": "py"},
  {"name": "Variables and validation",
   "body": "Tkinter's variables, StringVar, IntVar, BooleanVar and DoubleVar, are the bridge between a widget and your code. A widget shows the variable's value, and reading or writing the variable updates the widget, which removes most of the code people write to copy values in and out. They also give you trace_add, which fires a callback when the value changes, and that is how a form updates a preview or a total as someone types. Validation is the part people skip: validatecommand on an Entry runs a function before the text is accepted, and returning False rejects the change, which is the difference between an entry that only accepts digits and one that accepts anything and complains afterwards. The catch is that the validation function must be registered with register, and that it can be called with different arguments depending on the substitution codes you ask for. A field that must be validated against another field is the case where this gets awkward, and the simpler answer there is to validate on submit and mark the field with a state, rather than trying to prevent every intermediate keystroke.",
   "code": r"""qty = tk.StringVar(value='1')
total = tk.StringVar(value='0.00')

def only_digits(proposed):
    return proposed == '' or proposed.isdigit()

check = root.register(only_digits)
ttk.Entry(form, textvariable=qty, validate='key',
          validatecommand=(check, '%P')).grid(row=0, column=1)

def recalc(*_):
    try:
        total.set(f'{int(qty.get() or 0) * 250:.2f}')
    except ValueError:
        total.set('0.00')

qty.trace_add('write', recalc)""",
   "lang": "py"},
  {"name": "ttk styling and themes",
   "body": "tk widgets look dated because they draw themselves; ttk widgets take their look from a theme, and a theme is a set of styles rather than a pile of per widget options. Three things are worth knowing. theme_use switches the theme, with the available names depending on the platform, so a Windows build can look like Windows and a Linux build like clam. A style is configured once through ttk.Style and then applied by name, which is how you get a consistent accent colour or a larger font across the whole application. And widget state is expressed as flags, so a disabled or invalid field is a state on the style rather than a different widget, which is what makes form feedback consistent. Fonts are set by family, size and weight, and the defaults differ per platform, so a layout tested on one machine can shift on another. The practical response is to set the theme, the font family and the size explicitly rather than trusting the defaults, and to look at the built executable on the platform you are shipping to before you hand it over.",
   "code": r"""from tkinter import ttk

style = ttk.Style()
style.theme_use('clam')            # platform dependent names

style.configure('TButton', padding=6, font=('Segoe UI', 10))
style.configure('Accent.TButton', background='#2563eb', foreground='white')
style.map('Accent.TButton',
          background=[('active', '#1e40af'), ('disabled', '#94a3b8')])

button = ttk.Button(form, text='Save', style='Accent.TButton')
button.grid(row=1, column=1)

# a widget's state is a flag, not a different widget
button.state(['disabled'])
button.state(['!disabled'])     # re-enabled when the form becomes valid""",
   "lang": "py"},
  {"name": "Long tasks, threads and a window that does not freeze",
   "body": "Tk runs one event loop, and everything you do in a callback happens inside it. A callback that reads a file for four seconds stops the window redrawing, stops it responding to the close button, and makes the operating system mark it as not responding. Two rules fix that, and they are both simple. Move the slow work to a thread, and never touch a widget from that thread: Tk is not thread safe, and a widget call from a worker thread either corrupts the display or raises at random. The pattern that works is a queue in each direction. The worker takes jobs from a work queue, does the slow part, and puts results on a result queue. The main thread polls the result queue on a timer with `after`, and every widget update happens there, in the loop, where it belongs. Keep the poll interval short enough to feel live, around 50 to 100 milliseconds, and do not drain an unbounded queue in one pass or the poll itself becomes the freeze. For anything with a progress bar, put the fraction on the queue rather than reading a shared variable, so the ordering is the queue's job.",
   "code": r"""import queue, threading

root = tk.Tk()
bar = ttk.Progressbar(root, maximum=100)
bar.pack(fill='x')
status = tk.StringVar()
ttk.Label(root, textvariable=status).pack()

work = queue.Queue()
results = queue.Queue()

def process(chunk):
    sum(i * i for i in range(200_000))      # stand-in for the slow work

def worker():
    while True:
        job = work.get()
        if job is None:
            break
        for i, chunk in enumerate(job['chunks']):
            process(chunk)
            results.put(('progress', i / len(job['chunks'])))
        results.put(('done', job['name']))

threading.Thread(target=worker, daemon=True).start()

def poll():
    while not results.empty():
        kind, value = results.get_nowait()
        if kind == 'progress':
            bar['value'] = value * 100
        elif kind == 'done':
            status.set(f'Finished {value}')
    root.after(100, poll)          # the only place widgets are touched

poll()""",
   "lang": "py"},
 ],
 "worked": [
  {"title": "The window that froze during an import",
   "problem": "A data import tool locks up for eight seconds when a file is loaded. The window greys out, the progress bar never moves, and on Windows the title bar says the program is not responding.",
   "steps": [
    {"text": "Find where the work runs. It is in the button's command, which the event loop calls, so the loop cannot repaint or dispatch anything until the callback returns.",
     "code": r"""def on_import():
    for row in rows:            # eight seconds inside a callback
        process(row)
    status.set('Done')

ttk.Button(form, text='Import', command=on_import)"""},
    {"text": "Move the work to a worker thread, and have it report through a queue rather than touching widgets.",
     "code": r"""def run_import(path):
    threading.Thread(target=lambda: (
        [work_queue.put(('progress', i / len(rows))) for i, row in enumerate(rows)],
        work_queue.put(('done', path)),
    ), daemon=True).start()"""},
    {"text": "Poll the queue from the main thread with after, and update the widgets only there.",
     "code": r"""def poll():
    while not work_queue.empty():
        kind, value = work_queue.get_nowait()
        if kind == 'progress':
            bar['value'] = value * 100
        elif kind == 'done':
            status.set(f'Imported {value}')
            button.state(['!disabled'])
    root.after(100, poll)"""},
    {"text": "Disable the button while the work runs, so a second click cannot start a second import on the same data.",
     "code": r"""def on_import():
    button.state(['disabled'])
    run_import(path)"""},
   ],
   "final": "The import ran on the event loop's thread, so the loop could not repaint. A worker thread, a queue and a poller fix it, and disabling the button removes the double start that the freeze was hiding. The same three pieces, thread, queue and poller, are the answer to almost every freezing tkinter tool, which is why the pattern is worth writing once and reusing."},
  {"title": "The layout that fell apart when the window was resized",
   "problem": "A form looks correct at 640 by 420 and breaks at any other size: the table shrinks to nothing, the entry stays 20 characters wide, and the padding collapses.",
   "steps": [
    {"text": "Check the weights. Rows and columns with a weight of zero keep their size, so the extra space goes nowhere.",
     "code": r"""root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=1)
frame.columnconfigure(1, weight=1)     # the column with the entry and table
frame.rowconfigure(3, weight=1)"""},
    {"text": "Make the containers fill their cells. A frame without sticky stays at its natural size in the middle of the cell.",
     "code": r"""frame.grid(row=0, column=0, sticky='nsew')
table.grid(row=3, column=0, columnspan=2, sticky='nsew')"""},
    {"text": "Set a minimum size so the layout cannot be squeezed into nonsense, and a starting size that matches the design.",
     "code": r"""root.geometry('640x420')
root.minsize(480, 320)"""},
    {"text": "Verify by resizing to the extremes rather than to a comfortable middle, and check the table's columns still line up with their headings.",
     "code": r"""# 480x320, 1200x800, then maximise
# the table fills the space and the entry keeps its label aligned"""},
   ],
   "final": "No weights and no sticky, so nothing was told to grow. Weights on the container and the flexible rows, sticky on the children, and a minimum size make the layout behave at any size. It is worth knowing which widget is supposed to grow: in a form it is usually the table, and in a text tool it is the text area, so the weight belongs on that row rather than distributed evenly."},
  {"title": "The entry that accepted anything",
   "problem": "A quantity field accepts letters. The code that uses the value raises a ValueError later, in a different place, and the error message means nothing to the person typing.",
   "steps": [
    {"text": "Register a validation function and attach it to the entry with the substitution code for the proposed text.",
     "code": r"""def only_digits(proposed):
    return proposed == '' or proposed.isdigit()

check = root.register(only_digits)
ttk.Entry(form, textvariable=qty, validate='key',
          validatecommand=(check, '%P'))"""},
    {"text": "Decide what an empty field means, because validate='key' will fire on deletion and rejecting the empty string traps the user.",
     "code": r"""def only_digits(proposed):
    return proposed == '' or (proposed.isdigit() and int(proposed) <= 9999)"""},
    {"text": "Keep the parse defensive anyway. Validation runs in the widget, and the value can still arrive from a paste, a programmatic set, or a code path that bypasses the entry.",
     "code": r"""def read_qty():
    try:
        return int(qty.get() or 0)
    except ValueError:
        return 0"""},
    {"text": "Show the problem where the user is looking, with a state on the widget rather than a dialog.",
     "code": r"""if not qty.get().isdigit():
    entry.state(['invalid'])
    status.set('Quantity must be a whole number')
else:
    entry.state(['!invalid'])"""},
   ],
   "final": "Validation belongs on the entry and parsing stays defensive, because the widget is not the only way a value can arrive. The error appears next to the field rather than as a traceback in a terminal nobody sees. A state flag on the widget is also the cheapest accessibility improvement in tkinter, because it is visible without relying on colour alone."},
  {"title": "The app that looked right on one machine and wrong on another",
  "problem": "A tool built on a Linux laptop ships to Windows and the fonts are a different size, the buttons are cramped, and the accent colour has gone.",
  "steps": [
    {"text": "Check which theme is active and which widgets are in use. Classic tk widgets ignore ttk styles, so a mixed interface will only partly respond to a theme.",
     "code": r"""style = ttk.Style()
style.theme_use()        # 'clam' on Linux, 'vista' on Windows"""},
    {"text": "Pick a theme explicitly rather than relying on the platform default, and set fonts by name and size once.",
     "code": r"""style.theme_use('clam')
style.configure('.', font=('Segoe UI', 10))
style.configure('Accent.TButton', background='#2563eb', foreground='white')"""},
    {"text": "Check the scaling. Tk reports a scaling factor from the display, and mixed scaling settings produce the cramped buttons.",
     "code": r"""root.tk.call('tk', 'scaling')     # compare across machines
# set it deliberately when the design depends on it
root.tk.call('tk', 'scaling', 1.33)"""},
    {"text": "Test the build on the target platform, not on yours. A packaged executable carries the interpreter and Tcl, so the look is decided by the platform it runs on.",
     "code": r"""# build on the platform you ship to, or in a matching container
pyinstaller --noconsole --onefile --icon app.ico app.py"""},
   ],
   "final": "A theme left to the platform, fonts left to the default, and a scaling factor nobody checked. Setting the theme and the fonts explicitly, and building on the target platform, makes the interface predictable. The build step is where most of the surprises live, so testing the executable rather than the script is the habit that catches them."},
 ],
 "mistakes": [
  {"title": "Mixing pack and grid in the same container",
   "wrong": r"""header = ttk.Frame(root)
header.pack(side='top')
ttk.Label(header, text='Title').grid(row=0, column=0)     # same parent, two managers""",
   "right": r"""header = ttk.Frame(root)
header.pack(side='top', fill='x')
ttk.Label(header, text='Title').pack(side='left')          # one manager per container""",
   "why": "A container can be managed by one geometry manager, and mixing them raises a TclError that many people never see because the window simply never appears. The rule is per container, not per application, so a packed header can contain a gridded body as long as each frame is consistent inside itself. The error is worth recognising by sight: a window that opens with nothing in it, or does not open at all, is usually this, and it is worth checking the two manager calls in the same frame before reading any further, because the rest of the file is usually fine."},
  {"title": "Doing slow work inside a callback",
   "wrong": r"""def on_import():
    for row in rows:          # eight seconds on the event loop's thread
        process(row)""",
   "right": r"""def on_import():
    threading.Thread(target=work, daemon=True).start()
    root.after(100, poll)""",
   "why": "Callbacks run on the thread that runs the event loop, so the loop cannot repaint or dispatch while your code is working, and the operating system reports the window as not responding. Moving the work to a thread and reporting through a queue keeps the interface alive, and it is the only way a progress bar can move, because the bar is redrawn by the same loop your work was blocking."},
  {"title": "Touching widgets from a worker thread",
   "wrong": r"""def work():
    for i, row in enumerate(rows):
        process(row)
        bar['value'] = i          # widget call from another thread""",
   "right": r"""def work():
    for i, row in enumerate(rows):
        process(row)
        queue.put(('progress', i))    # the main thread updates the widget""",
   "why": "Tk is not thread safe: a widget call from a worker thread can corrupt the Tcl interpreter or crash the process in a way that is impossible to reproduce. The queue plus after pattern exists for exactly this reason, and it is worth following even when the direct call appears to work, because the failures are intermittent and appear under load rather than on the first click, and by then the traceback points at a Tcl call that means nothing on its own, which is why the rule is worth following even when the code appears to work on a fast machine."},
  {"title": "Forgetting the weights on rows and columns",
   "wrong": r"""frame.grid(row=0, column=0)
table.grid(row=3, column=0, columnspan=2)      # stays at its natural size""",
   "right": r"""frame.grid(row=0, column=0, sticky='nsew')
frame.rowconfigure(3, weight=1)
frame.columnconfigure(1, weight=1)""",
   "why": "grid gives extra space only to rows and columns with a positive weight, and a widget fills its cell only with sticky. Without both, the layout is fixed at the size it was designed and falls apart on resize. The failure looks like a styling problem and is a configuration one, which is why it survives a code review that only reads the widget calls, because nothing in the widget calls is wrong."},
  {"title": "Building on classic tk widgets instead of ttk",
   "wrong": r"""import tkinter as tk
tk.Button(form, text='Save').grid(row=1, column=1)      # ignores ttk styles""",
   "right": r"""from tkinter import ttk
ttk.Button(form, text='Save', style='Accent.TButton').grid(row=1, column=1)""",
   "why": "Classic tk widgets draw themselves and do not take part in ttk theming, so an interface that mixes the two ends up with two visual languages and a theme that only half applies. ttk widgets also carry state flags, which is what makes disabled and invalid states consistent across a form."},
 ],
 "interview": [
  {"q": "What is tkinter, and what is it built on?",
   "a": "Python's binding to Tk, a small cross platform toolkit written in C and Tcl. That is why it is in the standard library and starts instantly, and why its widgets draw themselves rather than using the platform's native controls, which is the source of both its portability and its dated look, and the reason ttk exists."},
  {"q": "What is the difference between tk and ttk widgets?",
   "a": "tk widgets draw themselves with their own look and ignore themes; ttk widgets take their appearance from a theme and support styles and state flags. ttk is what you should build with: it looks closer to native, it can be restyled centrally, and it expresses disabled and invalid states consistently. Mixing the two in one interface gives you two visual languages and a theme that applies to half the window."},
  {"q": "Why does mixing pack and grid break a window?",
   "a": "Because a container can only be managed by one geometry manager at a time, and doing otherwise raises a TclError that often shows up as a window that never appears. The rule is per container: a packed toolbar can sit above a gridded body as long as each frame uses one manager internally, and that is the usual shape of a real application."},
  {"q": "How do you make a layout resize properly?",
   "a": "Give weights to the rows and columns that should absorb extra space with rowconfigure and columnconfigure, make containers fill their cells with sticky, and set a geometry and a minsize on the root. Without weights the layout keeps its designed size, and without sticky a child sits at its natural size inside a larger cell, which is the layout that looks correct once and never again."},
  {"q": "What does mainloop actually do?",
   "a": "It runs the event loop: wait for events, dispatch them to callbacks, redraw what changed, repeat until the window closes. Everything you write runs inside a callback that the loop called, which is why a slow callback freezes the interface and why widget changes only appear once your callback returns, which is the mechanism behind the frozen window."},
  {"q": "How do you keep the interface responsive during a long task?",
   "a": "Run the work in a worker thread, report results and progress through a queue, and poll that queue from the main thread with after. Widgets are only touched on the main thread. That pattern also gives you cancellation, as a flag the worker checks between units of work, which is simple enough that there is no excuse for a tool that cannot be stopped."},
  {"q": "What are tkinter variables for?",
   "a": "They are the binding between a widget and a value: StringVar, IntVar, BooleanVar, DoubleVar. A widget displays the variable and writing the variable updates the widget, which removes most of the copy in and copy out code. trace_add fires a callback on change, which is how a form updates a total or a preview as someone types, without a single line of code in the widget's own handler."},
  {"q": "How does input validation work in tkinter?",
   "a": "Register a function with root.register and attach it to an Entry with validatecommand and substitution codes, such as the proposed text. Returning False rejects the change, so the field never contains invalid input. Keep the parse defensive anyway, because values also arrive from pastes, programmatic sets, and code paths that never touch the entry at all."},
  {"q": "What are the limits of tkinter as an application toolkit?",
   "a": "A small widget set with no real data grid, no rich text editor and no charting, a look that is close to native rather than native, and platform differences in fonts and scaling. When the interface needs any of those, the options are embedding a browser, moving to a native toolkit, or writing the widget yourself, and the last one is usually the expensive answer."},
  {"q": "How do you ship a tkinter tool to someone who does not have Python?",
   "a": "Package it with PyInstaller, which bundles the interpreter, Tcl and Tk into an executable. Build on the platform you are shipping to, because the look and the Tcl libraries come from that platform, include the icon and any data files explicitly, and test the built executable rather than the script."},
 ],
 "practice": [
  {"task": "Build a two field form with a save button that writes a JSON line, a status label, and validation that rejects anything but digits in the quantity field.",
   "good": "The window resizes without breaking, the quantity field never holds letters, the status label confirms the save, and the JSON on disk has the values that were on screen, which is the check that catches a variable bound to the wrong widget."},
  {"task": "Add an import button that processes a thousand rows with a progress bar, using a worker thread and a queue, and a cancel button that stops it.",
   "good": "The window stays responsive, the progress bar moves, the cancel button stops the work within a second, and no widget is touched from the worker thread, which is the part that turns a working demo into something that does not crash on the third run, and the reason the pattern is worth writing down once for the whole codebase rather than rediscovering it in each tool."},
  {"task": "Theme the tool: one ttk theme chosen explicitly, a named accent style, a consistent font, and a disabled state on the buttons while work runs. Build it with PyInstaller and run the executable.",
   "good": "The built executable looks like the design on the target platform, the accent style applies to every primary button, and the disabled state is visible rather than implied, which matters when a click is expensive."},
 ],
 "next": [
  ["Matplotlib", "matplotlib"],
  ["Pandas", "pandas"],
  ["Eel", "eel"],
 ],
}

COMPANY = [
 {"title": "An internal data entry tool for an operations team",
  "context": "A four person operations team needs to enter and correct records that arrive as spreadsheets, without anyone installing Python or learning a command line, so a tkinter tool is packaged as a single executable and dropped on their machines.",
  "flow": [
   "An operator opens the executable and picks a spreadsheet with a file dialog",
   "The tool validates each row in the interface and shows the rejects with reasons",
   "Accepted rows are written to the database through an API call",
   "A status line reports progress and the row count, and the window stays responsive"],
  "failures": [
   {"what": "The window froze on larger files and Windows offered to close it.",
    "why": "The import ran inside the button callback on the event loop's thread, so the loop could not repaint.",
    "fix": "Moved the work to a worker thread with a queue, polled it with after, and disabled the import button while it ran."},
   {"what": "Operators re-imported the same file and created duplicate records.",
    "why": "Nothing stopped a second click, and the API had no idempotency key, so a slow first import and an impatient second click both succeeded.",
    "fix": "Disabled the button for the duration, added a file hash check against recent imports, and sent a request id the API used to ignore a repeat."},
   {"what": "The tool looked wrong on the team's Windows laptops after being developed on Linux.",
    "why": "Classic tk widgets were mixed with ttk, fonts were left at the platform default, and the scaling factor differed.",
    "fix": "Moved every widget to ttk, set one theme and one font explicitly, and built the executable on Windows rather than shipping the Linux build."},
  ],
  "question": "If this tool is still in use in a year, who can change it, and what happens when the API it calls changes?"},
 {"title": "A field engineering utility that runs offline",
  "context": "A field engineer needs a small tool on a laptop with no network to read device logs, summarise errors and export a report, so a tkinter interface over a local script is packaged with PyInstaller.",
  "flow": [
   "The engineer selects a log folder and the tool parses each file",
   "Errors are grouped and shown in a tree with counts",
   "The engineer selects a group to see the raw lines behind it",
   "A report is written as a file next to the logs and the tool confirms the path"],
  "failures": [
   {"what": "Parsing a large folder made the tool unusable for minutes at a time.",
    "why": "Every file was parsed on the event loop thread and the tree was rebuilt after each one, so the interface could not respond.",
    "fix": "Parsed in a worker thread, batched tree updates once per second through a queue, and added a cancel button that stops between files."},
   {"what": "The packaged executable failed on a machine with no Python while working on the developer's laptop.",
    "why": "The build had been made on the developer's machine and relied on a data file that was not included, so the first run looked for a path that did not exist.",
    "fix": "Bundled the data file explicitly with the build, resolved paths relative to the executable rather than the working directory, and tested the built artefact on a clean machine."},
   {"what": "The report path was wrong when the tool was launched from a shortcut.",
    "why": "Relative paths were resolved against the process working directory, which differs between a terminal launch and a shortcut.",
    "fix": "Resolved all paths against the selected folder and the executable's own location, and showed the full output path in the interface before writing."},
  ],
  "question": "What does this tool depend on that will not exist on a fresh laptop in two years?"},
]

PROJECTS = [
 {"title": "A validated form that writes a record",
  "brief": "Two fields, a quantity that only accepts digits, a save button, and a status label. Prove the window resizes and the file on disk matches the screen.",
  "time": "",
  "stack": "ttk widgets, grid weights, variables, validatecommand",
  "steps": ["Build the frame with weights and sticky so it resizes",
            "Bind StringVar values to the fields",
            "Add validatecommand so the quantity field only accepts digits",
            "Write the record as JSON and confirm it on disk"],
  "done": ["The layout holds at small and large window sizes",
           "Invalid input never appears in the field",
           "The saved record matches what was on screen"],
  "learn": ""},
 {"title": "A threaded import with progress and cancel",
  "brief": "Import a thousand rows with a worker thread, a queue and a poller, showing progress and allowing cancel, with widgets touched only on the main thread.",
  "time": "",
  "stack": "threading, queue, after, state flags",
  "steps": ["Move the work into a worker function that reports on a queue",
            "Poll the queue with after and update the progress bar there",
            "Disable the button while the work runs",
            "Add a cancel flag the worker checks between rows"],
  "done": ["The window stays responsive throughout",
           "Progress moves and cancel stops within a second",
           "No widget call happens off the main thread"],
  "learn": ""},
 {"title": "A themed build that ships",
  "brief": "Set one ttk theme and a named accent style, package with PyInstaller, and run the executable on a machine without Python.",
  "time": "",
  "stack": "ttk.Style, fonts, PyInstaller, platform checks",
  "steps": ["Choose the theme explicitly and set one font across the app",
            "Define an accent style and apply it to primary buttons",
            "Package with an icon and the data files the tool needs",
            "Run the executable on a clean machine and compare the look"],
  "done": ["The built executable looks like the design on the target platform",
           "Every primary button shares one style",
           "No path depends on the working directory"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "practical", "fundamentals",
 "debugging", "practical", "practical", "system design", "practical",
]

DIAGRAMS = {
 "concept": {
  "Events, callbacks and the event loop": {
   "svg": chain([
    {"t": "mainloop", "s": "waits for events", "f": "no loop started, window never appears"},
    {"t": "Callback", "s": "your code, on the loop thread", "f": "eight seconds of work, window frozen"},
    {"t": "State change", "s": "variable or widget updated", "f": "updated from a worker thread, crash"},
    {"t": "Redraw", "s": "next pass of the loop", "f": "nothing repaints until the callback returns"},
   ]),
   "caption": "Everything happens inside the loop, one callback at a time.",
   "steps": steps(
    ("Start the loop", "owns dispatch and redraw", "a running mainloop", "work done before mainloop"),
    ("Dispatch an event", "calls your handler", "a callback running", "slow work inside the callback"),
    ("Change state", "on the main thread only", "a variable or widget updated", "widget touched from a thread"),
    ("Redraw", "when the loop gets control", "a visible update", "progress that never moves"),
   ),
  },
  "Layout that survives resizing": {
   "svg": chain([
    {"t": "Root", "s": "geometry and minsize", "f": "no geometry, tiny default window"},
    {"t": "Container", "s": "grid row and column", "f": "frame at natural size in the middle"},
    {"t": "Weights", "s": "which cells absorb space", "f": "all weights zero, layout frozen"},
    {"t": "Sticky", "s": "child fills its cell", "f": "table floating in a large empty cell"},
   ]),
   "caption": "Space is given, not taken: weights decide where it goes, sticky decides what fills it.",
   "steps": steps(
    ("Size the window", "starting and minimum size", "a window that opens sensibly", "default size, unusable layout"),
    ("Place the container", "grid cell with sticky", "a frame filling the window", "frame floating in the middle"),
    ("Distribute space", "weights on rows and columns", "flexible rows that grow", "everything fixed, gaps at the edges"),
    ("Fill the cells", "sticky on children", "a table that fills its area", "widgets stuck at natural size"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What tkinter is, and where it stops being enough": {
  "id": "ibf5cx221hk",
  "title": "Tkinter Beginner Course - Python GUI Development",
  "channel": "NeuralNine",
  "length": "38:59",
  "views": "827K",
  "why": "The best single introduction in the pool: a window, widgets, layout and an event, built in order. Five years old and still accurate, because the API it teaches has not changed.",
 },
 "Widgets and the widget tree": {
  "id": "epDKamC-V-8",
  "title": "Python Tkinter Tutorial (Part 1): Getting Started, Elements, Layouts, and Events",
  "channel": "Corey Schafer",
  "length": "41:08",
  "views": "183K",
  "why": "A careful walk through the widget set and the tree they form, including the details that trip people up such as keeping references. Recent for a tkinter tutorial, and the pacing suits someone who wants to understand rather than copy.",
 },
 "pack, grid and place, and never two in one container": {
  "id": "BSfbjrqIw20",
  "title": "Positioning With Tkinter's Grid System",
  "channel": "John Elder",
  "length": "9:52",
  "views": "423K",
  "why": "Ten minutes dedicated to grid: rows, columns, sticky and padding, with the errors shown rather than described. Old, and the grid rules have not changed since.",
 },
 "Layout that survives resizing": {
  "id": "IJ-iVnN09-8",
  "title": "The grid layout method in tkinter",
  "channel": "Atlas",
  "length": "22:44",
  "views": "57K",
  "why": "Goes past placement into how grid distributes space, which is the part that decides whether a window resizes properly. Small channel, and the clearest treatment of weights in the pool.",
 },
 "Events, callbacks and the event loop": {
  "id": "VmCbkSEyMM0",
  "title": "tkinter - Building UIs with Python",
  "channel": "Socratica",
  "length": "11:02",
  "views": "34.8K",
  "why": "A concise, well produced introduction that covers widgets and callbacks together, which is the right pairing for understanding the loop. Eleven minutes, so it is a starting point rather than a reference.",
 },
 "Variables and validation": {
  "id": "lyoyTlltFVU",
  "title": "Python tkinter setup a basic GUI",
  "channel": "Bro Code",
  "length": "8:06",
  "views": "364K",
  "why": "Eight minutes to a working window with widgets and variables, which is enough to see how a StringVar drives an entry. It does not cover validatecommand, so the validation pattern here comes from the docs.",
 },
 "ttk styling and themes": {
  "id": "TuLxsvK4svQ",
  "title": "Python Tkinter Full Course for free",
  "channel": "Bro Code",
  "length": "4:00:25",
  "views": "593K",
  "why": "A four hour course that includes ttk widgets and styling alongside everything else. Too long to watch whole, so use it when you need to see a specific widget rather than read about it.",
 },
 "Long tasks, threads and a window that does not freeze": {
  "id": "YXPyB4XeYLA",
  "title": "Tkinter Course - Create Graphic User Interfaces in Python Tutorial",
  "channel": "freeCodeCamp.org",
  "length": "5:37:31",
  "views": "3.5M",
  "why": "The most watched tkinter course by a wide margin, and a full reference for widgets and events. Honest gap: threading and the queue pattern are thin in it and in the rest of this pool, so that material comes from the docs and from the pattern in this page.",
 },
}

PAGE["concepts"].extend([
 {"name": "File dialogs and message boxes",
  "body": "The dialogs are the part of a desktop tool that makes it feel native, and they are four calls. `filedialog.askopenfilename` returns a path or an empty string, and the empty string is the case that breaks scripts: a user pressing Cancel is not an error, and a program that then opens `''` reports a confusing failure. Pass `filetypes` so the picker filters, `initialdir` so it opens where the user last was, and `parent=root` so the dialog is modal to your window rather than to the desktop. Saving needs `asksaveasfilename` plus `defaultextension`, because a name typed without an extension otherwise saves a file nobody can open. `messagebox.showinfo`, `showwarning` and `showerror` are notifications; `askyesno` and `askokcancel` return a boolean, and the boolean is the whole point, because a destructive action that ignores the answer deletes the file the user was trying to protect. Two smaller things: `messagebox` functions return strings like 'yes' in some Tk versions, so compare against the documented return rather than truthiness, and use `askyesno` before an overwrite rather than after.",
  "code": r"""import tkinter as tk
from tkinter import filedialog, messagebox, ttk

root = tk.Tk()

def open_file():
    path = filedialog.askopenfilename(
        parent=root,
        title='Choose a CSV',
        initialdir='~',
        filetypes=[('CSV files', '*.csv'), ('All files', '*.*')],
    )
    if not path:                       # Cancel returns an empty string, not an error
        return
    rows = sum(1 for _ in open(path, encoding='utf-8'))
    messagebox.showinfo('Imported', f'{rows} rows read from {path}', parent=root)

def save_file():
    path = filedialog.asksaveasfilename(
        parent=root, defaultextension='.csv',
        filetypes=[('CSV files', '*.csv')])
    if not path:
        return
    if messagebox.askyesno('Overwrite?', f'{path} exists. Replace it?', parent=root):
        open(path, 'w', encoding='utf-8').write('name,status\n')

ttk.Button(root, text='Open', command=open_file).pack(side='left')
ttk.Button(root, text='Save as', command=save_file).pack(side='left')
root.mainloop()""",
  "lang": "py"},
 {"name": "Scrolling: the frame, the tree and the wheel",
  "body": "Tk has no scrollable frame, so the standard recipe is a canvas with a frame inside it, a scrollbar driving the canvas, and a binding that keeps the inner frame's scrollregion equal to its size. The three lines people forget are the ones that make it work: `create_window` to put the frame on the canvas, `itemconfigure(scrollregion=...)` after the frame changes size, and `configure(width=...)` on the inner frame so it matches the canvas width instead of collapsing to its content. Tables and lists are easier: a Treeview, a Listbox and a Text widget each take a scrollbar through `yscrollcommand` and `yview`, and the scrollbar must be packed before the widget or it gets squeezed out when the window is resized. The mouse wheel is platform specific: on Windows and macOS it is `<MouseWheel>` with `event.delta`, on X11 it is `<Button-4>` and `<Button-5>`. Bind the wheel to the widget that scrolls rather than to `bind_all`, because a global binding steals the wheel from every other scrollable area in the window, which is the bug users notice first.",
  "code": r"""import tkinter as tk
from tkinter import ttk

root = tk.Tk()

# a scrollable frame: canvas + inner frame + scrollbar
canvas = tk.Canvas(root, highlightthickness=0)
bar = ttk.Scrollbar(root, orient='vertical', command=canvas.yview)
inner = ttk.Frame(canvas)

canvas.configure(yscrollcommand=bar.set)
bar.pack(side='right', fill='y')            # the scrollbar first, or it gets squeezed
canvas.pack(side='left', fill='both', expand=True)

window = canvas.create_window((0, 0), window=inner, anchor='nw')
inner.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))

for i in range(40):
    ttk.Label(inner, text=f'Row {i}').pack(anchor='w')

# the wheel, bound to the thing that scrolls rather than to bind_all
canvas.bind_all('<MouseWheel>', lambda e: canvas.yview_scroll(int(-e.delta / 120), 'units'))
canvas.bind_all('<Button-4>', lambda e: canvas.yview_scroll(-1, 'units'))   # X11 up
canvas.bind_all('<Button-5>', lambda e: canvas.yview_scroll(1, 'units'))    # X11 down

root.mainloop()""",
  "lang": "py"},
 {"name": "Clipboard: copy, paste and the X11 trap",
  "body": "Tk's clipboard is three calls: `clipboard_clear()` then `clipboard_append(text)` to copy, and `clipboard_get()` to read. The trap is on X11, where the clipboard is owned by the application rather than copied into a manager: when your process exits, the clipboard content disappears, so a copy button in a tool that closes on success appears to do nothing. The fix is `root.update()` after the append, which pushes the selection to the manager, and keeping the Tk instance alive while the app runs. Reading is a second trap: `clipboard_get()` raises `TclError` when the clipboard is empty or holds something that is not text, so wrap it. For a paste into an entry, the default Control-v binding already works, and adding your own handler usually breaks it. If you want a copy shortcut, bind Control-c on the widget that owns the selection and return 'break' so the default does not also run. And for anything sensitive, clear the clipboard on exit, because it outlives your process by design.",
  "code": r"""import tkinter as tk

root = tk.Tk()
text = tk.Text(root, height=6, width=40)
text.pack()

def copy_all():
    root.clipboard_clear()
    root.clipboard_append(text.get('1.0', 'end-1c'))
    root.update()                 # X11: hand the selection to the manager now
    status.set('Copied')

def paste():
    try:
        content = root.clipboard_get()
    except tk.TclError:
        content = ''              # empty clipboard, or not text
    text.insert('insert', content)

status = tk.StringVar(value='Ready')
tk.Label(root, textvariable=status).pack()
tk.Button(root, text='Copy', command=copy_all).pack(side='left')
tk.Button(root, text='Paste', command=paste).pack(side='left')

# the default Control-v already works in an Entry or Text; only bind Control-c
# when you want the whole buffer rather than the selection
root.bind('<Control-c>', lambda e: (copy_all(), 'break')[1])
root.mainloop()""",
  "lang": "py"},
 {"name": "DPI scaling and fonts that fit",
  "body": "A tkinter window on a high-DPI screen either looks tiny or looks blurry, and the difference is whether the process told Windows it handles scaling. Without the call, Windows renders your window at 96 DPI and stretches it, which is the blur. With it, Tk draws at the real resolution, and then the default font is too small, which is the second half of the fix: set `tk scaling` from the actual DPI, and size fonts in points rather than pixels. On Windows the call is `ctypes.windll.shcore.SetProcessDpiAwareness(1)` before `Tk()` is created; on macOS Tk handles Retina itself; on Linux it depends on the toolkit and the desktop's settings. Two consequences for layout. Pixel geometry like `geometry('520x320')` is now in scaled units, so a hardcoded size that looked right on one machine is wrong on another, and `winfo_fpixels('1i')` is how you convert inches to pixels if you need a physical size. And a font set with a negative size means pixels rather than points, which is the trick used to keep a font exactly as large as you asked.",
  "code": r"""import ctypes, sys, tkinter as tk
from tkinter import font, ttk

if sys.platform == 'win32':
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # per-monitor aware
    except (AttributeError, OSError):
        ctypes.windll.user32.SetProcessDPIAware()        # older Windows

root = tk.Tk()

# Tk's own scale: pixels per point, 96 DPI is 1.333
dpi = root.winfo_fpixels('1i')
root.tk.call('tk', 'scaling', dpi / 72.0)
print(dpi, 'DPI ->', root.tk.call('tk', 'scaling'), 'pixels per point')

# size in points, so the text follows the system scale
base = font.nametofont('TkDefaultFont')
base.configure(size=10)
heading = font.Font(family=base.actual('family'), size=14, weight='bold')

ttk.Label(root, text='Importer', font=heading).pack(anchor='w', padx=12, pady=(12, 4))
ttk.Label(root, text='Sizes in points, not pixels', font=base).pack(anchor='w', padx=12)
root.geometry(f'{int(6 * dpi)}x{int(2.5 * dpi)}')      # inches, not pixels
root.mainloop()""",
  "lang": "py"},
 {"name": "Accessibility: what Tk gives you and what it does not",
  "body": "Tk's accessibility story is thin and worth stating plainly: on Windows the widget set exposes limited UI Automation information, on Linux it depends on the build, and a screen reader user cannot rely on it the way they can on a native toolkit. That does not mean nothing can be done. Keyboard access is the part you control: every interactive widget should be reachable by Tab, which means `takefocus=True` on anything custom, a sensible creation order because Tk's tab order follows it, and `focus_set()` on the first field when a dialog opens. Labels should sit next to their fields with `sticky='w'`, not be replaced by placeholder text that disappears on typing, because a label is what a low-vision user magnifies and what an assistive tool can read. Never signal state with colour alone: pair it with text or an icon, since red and green are the same grey to a lot of people. Respect the system font size rather than hardcoding a small one, and make targets big enough to click, which is also what makes a tool usable on a touch screen. If accessibility is a requirement rather than a preference, that is the moment to choose a different toolkit.",
  "code": r"""import tkinter as tk
from tkinter import font, ttk

root = tk.Tk()
form = ttk.Frame(root, padding=12)
form.grid(row=0, column=0, sticky='nsew')

# a visible label per field, in the tab order, with the first one focused
name = tk.StringVar()
ttk.Label(form, text='Full name').grid(row=0, column=0, sticky='w')
name_entry = ttk.Entry(form, textvariable=name, takefocus=True)
name_entry.grid(row=0, column=1, sticky='ew')

email = tk.StringVar()
ttk.Label(form, text='Email').grid(row=1, column=0, sticky='w')
email_entry = ttk.Entry(form, textvariable=email, takefocus=True)
email_entry.grid(row=1, column=1, sticky='ew')

# state signalled by text as well as colour
state = tk.StringVar(value='Not saved')
state_label = ttk.Label(form, textvariable=state)
state_label.grid(row=2, column=0, columnspan=2, sticky='w')

def mark_error(message):
    state.set(f'Error: {message}')        # the words carry the meaning, not the colour
    state_label.configure(foreground='#b91c1c')

form.columnconfigure(1, weight=1)
name_entry.focus_set()
root.bind('<Escape>', lambda e: root.destroy())
root.mainloop()""",
  "lang": "py"},
 {"name": "Alternatives, and how to choose between them",
  "body": "The choice is usually between four things, and it is decided by who uses the tool rather than by taste. tkinter when the tool is internal, small, and has to ship with no dependency: it is in the standard library, it packages into one executable, and nobody has to learn a framework. PyQt or PySide when the interface needs to look professional and behave like a native application: a real table model, docking, drag and drop, accessibility support, and a designer; PySide is the LGPL build, which matters if the tool is distributed commercially. wxPython when you want native widgets and do not need Qt's size. And a local web interface, which for many tools is now the right answer: a small FastAPI or Flask service and a browser page, because the interface is HTML, the tool works on any machine with a browser, and there is nothing to package. Dear PyGui exists for tooling that needs immediate mode rendering and high frame rates. The question that decides is who has to run it: if it is engineers on their own machines, a script plus a browser page is often less work than any desktop toolkit.",
  "code": r"""# the decision, as the questions that actually decide it
#
# internal tool, ships as one file, no dependencies      -> tkinter + PyInstaller
# native look, big tables, accessibility required        -> PySide6 (LGPL) or PyQt6
# native widgets, smaller footprint                      -> wxPython
# used by people on any machine, over a browser          -> FastAPI + HTML page
# real-time plotting at high frame rates                 -> Dear PyGui
#
# and the two that are usually wrong:
# a desktop app for something a browser page could do
# a browser page for something that needs filesystem access on a locked-down machine

# the packaging step for the tkinter case
# pyinstaller --noconsole --onefile --name importer importer.py
# the output is one file per platform: you build on the OS you ship to""",
  "lang": "bash"}
])
