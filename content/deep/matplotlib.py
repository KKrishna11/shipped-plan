# -*- coding: utf-8 -*-
"""Deep page: Matplotlib."""

from diagrams import chain, steps

PAGE = {
 "title": "Matplotlib",
 "standfirst": "Matplotlib is the plotting library everything else in Python is built on, and the one people fight with most. The fight is almost always about which of its two APIs you are using, and whether the figure has a backend to draw into.",
 "what": {
  "plain": "Matplotlib draws figures: a Figure is the whole canvas, an Axes is one plot inside it, and everything you see, lines, ticks, labels, legends, is an artist attached to an axes. You can drive it through pyplot, a state machine that keeps a current figure and axes for you, or through the object API, where you create the figure and the axes and call methods on them. The object API is what production code should use. Output goes to a file through savefig, or to a window through a backend, and on a server there is no window, which is the source of the blank image problem.",
  "picture": "A nightly report generates a chart and attaches a blank white PNG. The code runs without error on the developer's laptop, where a window opens for a moment, and produces an empty file on the server, where there is no display and no interactive backend.",
  "aside": "Matplotlib is the right tool for a figure you control completely, especially one that has to be a file. For a chart inside a web page, a JavaScript library is usually a better fit.",
 },
 "why": {
  "problem": "Reports, papers, dashboards and notebooks all need figures, and matplotlib is the default: it is in every scientific Python environment, it produces publication quality output, and every other Python charting library either wraps it or imitates its API. Knowing it well is the difference between a chart that took ten minutes and one that took an afternoon of fighting ticks. Most of that afternoon is usually spent on three things: layout, tick formatting, and the realisation that the code was drawing into the wrong axes. Each of those has a short answer, and this page is mostly those answers.",
  "before": "Before matplotlib, plotting in Python meant gnuplot wrappers or MATLAB, and a figure was something you exported from another program. Matplotlib brought MATLAB's model into Python, including the state machine that makes plt.plot work, which is convenient in a notebook and confusing in a script. The heritage is also why the defaults look dated, and why almost every project ends up with a style file or a house style module. That module is worth keeping small and reviewed, because a style that drifts quietly is how a report ends up with three different chart looks in one document.",
  "aside": "The cost of that heritage is two APIs in one library. Almost every confusing matplotlib question is really a question about which API the code is in and which object the method belongs to. Once you can answer that from the first few lines of a file, the library becomes predictable, and most of the frustration people report about matplotlib disappears with it.",
 },
 "concepts": [
  {"name": "Figures, axes, and the two APIs",
   "body": "A Figure is the canvas. An Axes is a plot area inside it, with its own data limits, ticks and children. Everything else hangs off an axes: lines, patches, text, legends. There are two ways to build that structure. pyplot keeps a current figure and a current axes and routes calls to them, so plt.plot, plt.title and plt.savefig all operate on whatever is current. The object API creates them explicitly, fig, ax = plt.subplots(), and every call is a method on a named object. The object API is the one to write: it is explicit about which axes you are drawing into, it works when several figures exist at once, and it is the only one that survives being called from a function. pyplot is fine for a three line exploration in a notebook, and it is the reason scripts produce figures with the wrong data on them. A quick way to tell which API a file is in: count the plt. calls after the figure exists. If there are any, the file is in both, and the ones that matter are the ones that draw.",
   "code": r"""import matplotlib.pyplot as plt

# the object API: explicit, safe to put in a function
fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
ax.plot(months, revenue, color='#2563eb', linewidth=2, label='Revenue')
ax.set_title('Revenue by month')
ax.set_xlabel('Month')
ax.set_ylabel('Revenue (thousands)')
ax.legend(frameon=False)
fig.savefig('revenue.png', bbox_inches='tight')
plt.close(fig)

# the pyplot state machine: shorter, and it draws into whatever is current
plt.plot(months, revenue)
plt.title('Revenue by month')
plt.savefig('revenue.png')""",
   "lang": "py"},
  {"name": "The plot types and the arguments that matter",
   "body": "The basic calls are few: plot for lines, scatter for points, bar and barh for categories, hist for distributions, imshow for a matrix, and errorbar or fill_between for uncertainty. The arguments that decide whether the chart is readable are fewer than the documentation suggests: colour, linewidth, marker, alpha, and label for the legend. Two habits pay off immediately. Set the figure size and dpi once at creation rather than scaling afterwards, because text and line widths are in points and do not scale with the figure. And pass data as arrays or Series rather than lists of lists, so that units, dates and categories keep their meaning and the axis formatters can do their job. It also helps to decide early whether the chart is for a screen or for print, because that decision sets the figure size and the line weights, and changing it later means redoing the numbers rather than the code.",
   "code": r"""fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)

ax.plot(dates, revenue, color='#2563eb', linewidth=2, label='Revenue')
ax.plot(dates, cost, color='#dc2626', linewidth=2, linestyle='--', label='Cost')

ax.scatter(users, sessions, s=18, alpha=0.6, color='#0f766e')
ax.bar(categories, values, color='#94a3b8', edgecolor='white')

# uncertainty as a band rather than a second line
ax.fill_between(dates, low, high, color='#2563eb', alpha=0.15, linewidth=0)

ax.hist(values, bins=30, color='#334155', edgecolor='white')""",
   "lang": "py"},
  {"name": "Layout: subplots, gridspec and the space between them",
   "body": "One figure with several axes is where layout problems start. subplots gives a regular grid, gridspec gives rows and columns of different sizes, and add_axes places an axes at exact coordinates when you need something unusual. The labels overlapping is the classic complaint, and there are two supported answers: constrained_layout, set at figure creation, which solves the layout on every draw, and tight_layout, which adjusts once when you call it. Use one of them, not both, and prefer constrained_layout for anything with a colorbar or a suptitle, because it accounts for them. Setting a figsize in inches and a dpi at creation is what makes the saved file the size you designed, and sharex or sharey keeps the axes aligned when the point of the figure is comparison. A figure with shared axes is also easier to read than two figures side by side, because the reader compares by looking rather than by remembering. For a report that has to print, a gridspec with a taller top row and a short bottom row for the notes is usually a better use of the page than two equal panels.",
   "code": r"""# a regular grid, with shared axes
fig, axes = plt.subplots(2, 2, figsize=(10, 7), dpi=150,
                         sharex=True, constrained_layout=True)
axes[0, 0].plot(dates, revenue)
axes[0, 1].plot(dates, cost)
axes[1, 0].scatter(users, sessions, s=10)
axes[1, 1].hist(values, bins=30)
fig.suptitle('Weekly operations')

# uneven rows: a gridspec with a height ratio
import matplotlib.gridspec as gridspec
fig = plt.figure(figsize=(10, 7), constrained_layout=True)
gs = gridspec.GridSpec(2, 1, height_ratios=[3, 1], figure=fig)
top = fig.add_subplot(gs[0]); bottom = fig.add_subplot(gs[1], sharex=top)""",
   "lang": "py"},
  {"name": "Ticks, formatters, legends and annotations",
   "body": "The difference between a chart and a good chart is usually in the details: ticks that read as money or percentages, a legend that does not cover the data, an annotation that points at the one value the reader should notice. Ticks are controlled with locators and formatters, which is how you get month names instead of numbers or thousands separators instead of raw digits. The legend is placed with loc and can be moved outside the axes with bbox_to_anchor when it would overlap the lines. Annotations use annotate with an arrow and a text position in data coordinates, which stays correct when the figure is resized. Spines, the box around the plot, can be removed selectively, which is the single most effective change for a chart that has to look modern rather than default. Grid lines are the other one: a light horizontal grid with the vertical ones removed helps a reader estimate values without competing with the data.",
   "code": r"""import matplotlib.dates as mdates
from matplotlib.ticker import FuncFormatter, MaxNLocator

ax.yaxis.set_major_formatter(FuncFormatter(lambda v, pos: f'{v/1000:.0f}k'))
ax.yaxis.set_major_locator(MaxNLocator(5))
ax.xaxis.set_major_locator(mdates.MonthLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter('%b'))

ax.legend(loc='upper left', frameon=False, ncol=2)
ax.legend(loc='center left', bbox_to_anchor=(1.02, 0.5), frameon=False)

ax.annotate('Launch', xy=(launch_date, peak), xytext=(10, 20),
            textcoords='offset points',
            arrowprops=dict(arrowstyle='->', color='#475569'))

for side in ('top', 'right'):
    ax.spines[side].set_visible(False)""",
   "lang": "py"},

  {"name": "Saving: formats, dpi and the difference between a file and a screenshot",
   "body": "savefig writes a file; show displays a window. On a server there is no window, so show does nothing and savefig is the only path that produces output. The format decides what you get: PNG for screens and reports, PDF and SVG for print and for anything a designer will scale, and the dpi argument decides the pixel size of a raster. Two arguments do most of the work in practice. bbox_inches='tight' crops the whitespace around the figure, which is what people mean when they say the saved chart has too much margin. transparent=True removes the background, which matters for a logo or a slide with a coloured background. Set the size in inches and the dpi at figure creation so the saved file matches what you laid out, and never screenshot a figure to get an image of it. A figure saved twice at different dpi is also a cheap way to produce a screen version and a print version from one script, without duplicating the plotting code. It is worth checking the saved file at the size it will be viewed, because a chart that is legible in a browser at full width can be unreadable in a two column layout or a slide thumbnail.",
   "code": r"""fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)

fig.savefig('chart.png', dpi=150, bbox_inches='tight')       # screens, reports
fig.savefig('chart.svg', bbox_inches='tight')                # print, scaling
fig.savefig('chart.pdf', bbox_inches='tight', transparent=True)

# 8 x 4.5 inches at 150 dpi is 1200 x 675 pixels
# a screenshot of the same figure is whatever the window happened to be""",
   "lang": "py"},
  {"name": "Backends, headless servers and the blank image",
   "body": "A backend is the thing that turns a figure into pixels: an interactive one that opens a window, or a non interactive one that writes files. On a laptop the default is interactive. On a server, in a container, in CI or in a scheduled job, there is no display, and the default falls back to a non interactive backend or fails. The reliable answer is to set the Agg backend before importing pyplot, which is why the first two lines of a plotting script often look odd. In a notebook, the inline backend renders figures into the output, and forgetting to close figures means they accumulate in memory for the life of the kernel. Setting matplotlib.use('Agg') in a script that only saves files is the one line that removes a whole class of environment bugs. It is worth putting it in the module that does the plotting rather than in the entry point, so a library import cannot reintroduce the interactive backend. A one line test that imports the plotting module and asserts the backend is Agg catches the regression before a scheduled job does.",
   "code": r"""# first, before pyplot is imported
import matplotlib
matplotlib.use('Agg')            # no display needed, writes files
import matplotlib.pyplot as plt

# or set it in the environment, which also covers libraries that import pyplot
# MPLBACKEND=Agg python report.py

# in a notebook, close figures you are done with
fig, ax = plt.subplots()
ax.plot(x, y)
plt.close(fig)""",
   "lang": "py"},
  {"name": "Plotting from pandas and time series",
   "body": "A DataFrame has a plot method that wraps matplotlib, which is convenient and occasionally surprising: it picks a default figure size, it uses the index as the x axis, and it returns an axes you can then customise. For a quick look that is perfect. For a report, create the figure and axes yourself and pass ax=df.plot(ax=ax) so the pandas defaults land inside your layout rather than creating a second figure. Time series need the date formatter and locator from matplotlib.dates, otherwise the axis shows raw numbers or a crowded month of ticks. And the pandas index has to be a DatetimeIndex for the date formatters to work, which is a consequence of the dtype decision made at read time. It is also why a chart that shows raw numbers on the x axis usually has a string date column behind it rather than a formatting problem in the plot.",
   "code": r"""fig, ax = plt.subplots(figsize=(9, 4.5), dpi=150)

# pandas draws into the axes you made, rather than creating its own
df.plot(ax=ax, y=['revenue', 'cost'], color=['#2563eb', '#dc2626'],
        linewidth=2, legend=False)

import matplotlib.dates as mdates
ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
ax.set_ylabel('Amount')
ax.legend(['Revenue', 'Cost'], frameon=False)
fig.autofmt_xdate(rotation=0, ha='center')""",
   "lang": "py"},
  {"name": "Honest charts: colour, axes and the choice of plot",
   "body": "A chart can be technically correct and still mislead. A y axis that starts at 90 makes a two percent change look like a cliff, a dual axis can be arranged to show any relationship you want, and a pie chart with eight slices communicates nothing. The habits that keep a chart honest are unglamorous: start a bar chart at zero because the length of the bar is the quantity, be explicit when a line chart does not, avoid dual axes unless the two series are genuinely comparable, and label units. Colour is an accessibility question as much as an aesthetic one: do not rely on red and green alone, check contrast, and use a palette that survives being printed in greyscale. None of this is enforced by the library, which is why it has to be a review habit. A short checklist of four questions, does the axis start where it should, are units labelled, is colour the only signal, would this survive greyscale, catches most of it.",
   "code": r"""# bars start at zero: the length is the value
ax.bar(categories, values)
ax.set_ylim(0, max(values) * 1.1)

# a line chart may start elsewhere, but say so in the label
ax.plot(dates, latency_ms)
ax.set_ylabel('Latency (ms)')
ax.set_ylim(80, 120)

# avoid a dual axis; if two series must share a figure, use two stacked axes
fig, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=(9, 6))

# colour that survives greyscale and colour blindness
palette = ['#1f4e79', '#d97706', '#4b5563']""",
   "lang": "py"},
  {
           'name': "Large data and rasterisation",
           'body': r"""A million points is a data problem before it is a plotting problem. Vector output stores every point as a path, so a scatter of a million points written to PDF or SVG produces a file measured in hundreds of megabytes and a viewer that gives up. Rasterising the collection keeps the axes, labels and text as vectors and turns the points into one embedded image, which is the single change that makes a large scatter printable. In code it is one argument: rasterized=True on the artist, or set_rasterized(True) on the collection.

Two other habits carry the rest. When the shape of a dense cloud is the question, a two-dimensional histogram (hexbin or hist2d) is smaller, faster and more honest than overplotting, because it shows density instead of the last point drawn. When the data is a line, path simplification removes points that do not change the drawn shape, controlled by the path.simplify rcParam and its threshold, and markevery draws a marker every nth sample so the legend still says what the line is.

A worked case: one million normally distributed points saved to PDF three ways, as a plain scatter, as a rasterised scatter, and as a hexbin. The first file is unusable, the second is a normal size, the third answers "where is the mass" without any of the ink. The mistake this prevents: shipping a vector chart that takes a browser ten seconds to open, then deciding the charting library is slow.""",
           'code': r"""import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

rng = np.random.default_rng(7)
x = rng.normal(size=1_000_000)
y = rng.normal(size=1_000_000)

# vector file, but the points become one embedded raster: axes and text stay sharp
fig, ax = plt.subplots(figsize=(6, 4), dpi=120)
ax.scatter(x, y, s=1, alpha=0.25, rasterized=True)
fig.savefig('big-scatter.pdf')
plt.close(fig)

# density instead of overplotting: smaller file, and the shape is the point
fig, ax = plt.subplots(figsize=(6, 4), dpi=120)
h = ax.hexbin(x, y, gridsize=60, cmap='viridis')
fig.colorbar(h, ax=ax, label='points')
fig.savefig('big-hexbin.png', bbox_inches='tight')
plt.close(fig)

# lines: simplify the path, and draw a marker every 50th sample
plt.rcParams['path.simplify'] = True
plt.rcParams['path.simplify_threshold'] = 0.5
t = np.linspace(0, 100, 200_000)
fig, ax = plt.subplots(figsize=(6, 3), dpi=120)
ax.plot(t, np.sin(t), markevery=5000, linewidth=1)
fig.savefig('big-line.svg', bbox_inches='tight')
plt.close(fig)""",
           'lang': "py",
  },
  {
           'name': "Twin axes and secondary y",
           'body': r"""A twin axis is a second y axis on the same plot area, sharing the x axis and nothing else: ax2 = ax.twinx() gives you an axes whose y scale is independent, and each axis has its own limits, ticks and colour. It is the right tool when two series have genuinely different units and the reader must compare their shapes. It is the wrong tool when the point is to imply a relationship, because the two scales can be set so the lines cross wherever you like: move either limit and the "correlation" reverses. That is why a chart with two y axes needs both axes labelled with their units and both tick sets coloured to match their series, and why it still deserves a second look before it goes into a report.

The honest version of the same need is a secondary axis with a conversion function: ax.secondary_yaxis('right', functions=(c_to_f, f_to_c)) draws a second set of ticks that is a function of the first, so the two scales cannot drift apart and the chart says the same thing at any zoom. A worked case: revenue in rupees on the left and the same revenue in thousands on the right, which is a unit change and not a second variable. The mistake this prevents: a margin line on a revenue chart with an auto-scaled right axis, which makes a flat margin look like a collapse in one quarter and a boom in the next, purely because the plot area was taller.""",
           'code': r"""import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

months = np.arange(1, 13)
revenue = np.array([820, 910, 880, 940, 1020, 990, 1100, 1180, 1140, 1210, 1290, 1350])  # thousands
margin_pct = np.array([21, 22, 20, 23, 22, 21, 24, 23, 22, 24, 23, 25])

# two units, two axes: label both, colour both tick sets to match their series
fig, ax = plt.subplots(figsize=(7, 4), dpi=120)
l1, = ax.plot(months, revenue, color='#2563eb', linewidth=2, label='Revenue')
ax.set_ylabel('Revenue (thousand INR)', color='#2563eb')
ax.tick_params(axis='y', colors='#2563eb')

ax2 = ax.twinx()
l2, = ax2.plot(months, margin_pct, color='#dc2626', linewidth=2, label='Margin')
ax2.set_ylabel('Margin (%)', color='#dc2626')
ax2.tick_params(axis='y', colors='#dc2626')
ax2.set_ylim(0, 40)              # set it deliberately; an auto limit invents a story
fig.legend(handles=[l1, l2], loc='upper left', frameon=False)
fig.savefig('twin.png', bbox_inches='tight')
plt.close(fig)

# the honest variant: one quantity, two units, a fixed conversion
fig, ax = plt.subplots(figsize=(7, 4), dpi=120)
ax.plot(months, revenue, color='#2563eb', linewidth=2)
ax.set_ylabel('Revenue (thousand INR)')
sec = ax.secondary_yaxis('right', functions=(lambda k: k / 1000, lambda m: m * 1000))
sec.set_ylabel('Revenue (million INR)')
fig.savefig('secondary.png', bbox_inches='tight')
plt.close(fig)""",
           'lang': "py",
  },
  {
           'name': "3D and animation",
           'body': r"""Matplotlib can draw a surface or a scatter in three dimensions, and it can animate a figure, but both are for explanation rather than exploration. A 3D axes is created with projection='3d' on add_subplot; it supports plot_surface, plot_wireframe and scatter with a colour mapped to a fourth value. The reading problem is real: perspective hides points behind others, the viewing angle decides which peak looks tallest, and a static image loses the rotation that made the shape obvious. Use it when the surface is the message, set a viewing angle deliberately, and add a colourbar so the height is not the only encoding.

Animation is a loop over frames: FuncAnimation calls a function per frame with the frame index, that function updates the artists in place, and returns them so blitting can redraw only what changed. Saving needs a writer, and the writer decides the format: PillowWriter for GIF, an ffmpeg writer for MP4, both of which work without a display when the Agg backend is set. A worked case is a line that grows one sample per frame, saved as a GIF in a scheduled job, with interval controlling playback speed and the writer's fps controlling the file. The mistake this prevents: creating a new figure inside the frame function, which produces a growing pile of figures, a memory leak and an animation that never updates.""",
           'code': r"""import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

# a surface: the height is the message, so it gets a colourbar and a fixed angle
u = np.linspace(-3, 3, 80)
X, Y = np.meshgrid(u, u)
Z = np.sin(np.sqrt(X**2 + Y**2))

fig = plt.figure(figsize=(6, 5), dpi=120)
ax = fig.add_subplot(projection='3d')
surf = ax.plot_surface(X, Y, Z, cmap='viridis', linewidth=0)
fig.colorbar(surf, ax=ax, shrink=0.6, label='height')
ax.view_init(elev=30, azim=-60)          # chosen, not the default
fig.savefig('surface.png', bbox_inches='tight')
plt.close(fig)

# animation: one artist, updated per frame, saved without a display
ts = np.linspace(0, 4 * np.pi, 200)
ys = np.sin(ts)
fig, ax = plt.subplots(figsize=(6, 3), dpi=120)
line, = ax.plot([], [], color='#2563eb', linewidth=2)
ax.set_xlim(0, ts[-1]); ax.set_ylim(-1.2, 1.2)

def frame(i):
    line.set_data(ts[:i + 1], ys[:i + 1])
    return (line,)

anim = FuncAnimation(fig, frame, frames=len(ts), interval=40, blit=True)
anim.save('wave.gif', writer=PillowWriter(fps=25))
plt.close(fig)""",
           'lang': "py",
  },
 ],
 "worked": [
  {"title": "The figure that was blank in production",
   "problem": "A scheduled report attaches a chart to an email. On a developer laptop the PNG has the chart. In the container it is a blank white image, and the job exits successfully.",
   "steps": [
    {"text": "Check where the file comes from. If the code calls show and then saves a screenshot, or saves after show has consumed the figure, there is nothing left to write.",
     "code": r"""plt.plot(x, y)
plt.show()                 # opens a window locally, does nothing headless
plt.savefig('chart.png')   # an empty figure by now"""},
    {"text": "Switch to the object API and save the figure object explicitly, before any close.",
     "code": r"""fig, ax = plt.subplots(figsize=(8, 4.5), dpi=150)
ax.plot(x, y)
fig.savefig('chart.png', bbox_inches='tight')
plt.close(fig)"""},
    {"text": "Set the backend to Agg before pyplot is imported, so the script never depends on a display.",
     "code": r"""import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
# or MPLBACKEND=Agg in the job's environment"""},
    {"text": "Verify the artefact, not the exit code: check the file size and dimensions, and open the image once in the test run.",
     "code": r"""from PIL import Image
im = Image.open('chart.png')
print(im.size)          # (1200, 675), not (640, 480)
print(len(open('chart.png','rb').read()))   # not a few hundred bytes"""},
   ],
   "final": "The script relied on an interactive backend that the container did not have. Agg plus saving the figure object fixes it, and asserting the image dimensions is what stops a blank chart from shipping quietly. The same check belongs in the test suite for the reporting code, because the failure mode here is not an exception, it is a file that exists and says nothing."},
  {"title": "The labels that overlapped only on the real data",
   "problem": "A four panel figure looks fine with the sample data. With the production series the x tick labels of the top row collide with the titles of the bottom row, and the colourbar covers the right hand labels.",
   "steps": [
    {"text": "Look at how the layout is managed. Calling tight_layout once, before adding a colorbar or a suptitle, leaves the new artist outside the calculation.",
     "code": r"""fig, axes = plt.subplots(2, 2, figsize=(10, 7))
fig.tight_layout()          # computed before the colorbar existed
fig.colorbar(im, ax=axes[1, 1])"""},
    {"text": "Use constrained_layout, which re-solves on every draw and accounts for artists added later.",
     "code": r"""fig, axes = plt.subplots(2, 2, figsize=(10, 7), constrained_layout=True)"""},
    {"text": "If the tick labels are long, rotate or reduce them rather than shrinking the font to nothing.",
     "code": r"""fig.autofmt_xdate(rotation=30, ha='right')
ax.xaxis.set_major_locator(MaxNLocator(6))"""},
    {"text": "Check the saved file, not the on screen preview, because the save path can crop differently.",
     "code": r"""fig.savefig('panel.png', dpi=150, bbox_inches='tight')
# open the PNG and look at the corners, where overlap shows first"""},
   ],
   "final": "Layout was computed once, too early. constrained_layout fixes the class of problem, and checking the saved PNG rather than the window is how you catch what the preview hides. Long labels make this worse, so it is worth rendering the figure with the longest real label you have rather than the shortest one in the sample."},
  {"title": "The loop that ran out of memory after two hundred charts",
   "problem": "A batch job renders one chart per store, about four hundred of them, and dies with a memory error two thirds of the way through. Each chart is small.",
   "steps": [
    {"text": "Count the open figures. Every plt.subplots creates a figure that pyplot keeps a reference to until it is closed, so a loop accumulates them all.",
     "code": r"""import matplotlib.pyplot as plt
print(len(plt.get_fignums()))     # grows by one per iteration"""},
    {"text": "Close the figure at the end of each iteration, after saving.",
     "code": r"""for store in stores:
    fig, ax = plt.subplots(figsize=(7, 4), dpi=120)
    ax.plot(store.dates, store.values)
    fig.savefig(f'out/{store.id}.png', bbox_inches='tight')
    plt.close(fig)"""},
    {"text": "Reuse one figure where the structure is identical, clearing the axes instead of rebuilding, which is faster as well as smaller.",
     "code": r"""fig, ax = plt.subplots(figsize=(7, 4), dpi=120)
for store in stores:
    ax.clear()
    ax.plot(store.dates, store.values)
    fig.savefig(f'out/{store.id}.png', bbox_inches='tight')
plt.close(fig)"""},
    {"text": "Watch the process memory rather than the wall clock, and assert that the figure count returns to zero at the end of the run.",
     "code": r"""assert len(plt.get_fignums()) == 0"""},
   ],
   "final": "Figures are objects with references, and pyplot holds them until closed. Closing in the loop, or reusing one figure, turns a job that died into one that finishes with flat memory. The reuse version is also faster, because creating a figure and an axes has a cost that a loop over hundreds of iterations multiplies."},
  {"title": "The chart that made a two percent change look like a cliff",
   "problem": "A latency chart shows a dramatic spike that turns out to be a change from 102 ms to 104 ms. The y axis starts at 101 because the library chose limits from the data.",
   "steps": [
    {"text": "Read the axis limits that matplotlib picked. It zooms to the data range by default, which is reasonable for a line and misleading for a small change.",
     "code": r"""ax.get_ylim()        # (101.4, 104.6) on a chart about milliseconds"""},
    {"text": "Decide what the chart is claiming. If the point is the trend, keep the zoom and label the axis honestly. If the point is the level, start at zero.",
     "code": r"""# trend: keep the zoom, say so in the label and the caption
ax.set_ylim(95, 110)
ax.set_ylabel('Latency (ms), zoomed to the observed range')

# level: start at zero so the magnitude is honest
ax.set_ylim(0, max(values) * 1.1)"""},
    {"text": "Check the other ways the same chart can lie: a dual axis, a log scale used to flatten a change, or a truncated bar chart where length no longer means value.",
     "code": r"""# bars always start at zero: the bar's length is the quantity
ax.bar(labels, values)
ax.set_ylim(0, max(values) * 1.1)"""},
    {"text": "Write the choice into the caption, so the reader knows what they are looking at without having to inspect the axis.",
     "code": r"""# caption: "Latency, y axis zoomed to 95 to 110 ms to show week to week movement\""""},
   ],
   "final": "The library zoomed to the data and the chart shouted. Deciding whether the chart is about level or trend, and labelling the axis accordingly, is the fix, and it is a decision rather than a setting. The same review applies to a dual axis, which can be arranged to show almost any relationship, and to a log scale that flattens a change the reader would otherwise notice."},
 ],
 "mistakes": [
  {"title": "Mixing pyplot state with the object API",
   "wrong": r"""fig, ax = plt.subplots()
plt.plot(x, y)            # draws on the current axes, not necessarily ax
plt.title('Revenue')      # same""",
   "right": r"""fig, ax = plt.subplots()
ax.plot(x, y)
ax.set_title('Revenue')""",
   "why": "pyplot routes to whatever figure and axes are current, so the moment a function creates a second figure the calls land somewhere else and the chart has the wrong data or the wrong labels. It never raises, because drawing into the current axes is a legitimate thing to do, and that is what makes it survive review, because the line looks like every other line of plotting code around it. Once the figure is created, use its methods and leave pyplot for creation and saving. A grep for plt. after the figure exists is a quick audit of any plotting module, and the count is usually a good proxy for how much of it is guesswork."},
  {"title": "Never closing figures in a loop",
   "wrong": r"""for store in stores:
    fig, ax = plt.subplots()
    ax.plot(store.dates, store.values)
    fig.savefig(f'{store.id}.png')""",
   "right": r"""for store in stores:
    fig, ax = plt.subplots()
    ax.plot(store.dates, store.values)
    fig.savefig(f'{store.id}.png', bbox_inches='tight')
    plt.close(fig)""",
   "why": "pyplot keeps a reference to every figure it created until it is closed, so a loop over four hundred stores holds four hundred figures in memory and dies partway through. The failure looks like a memory leak in the data rather than in the plotting. Closing in the loop, or reusing one figure and clearing its axes, keeps the process flat. It is also worth watching the process memory in the job rather than the wall clock, because the leak shows up as a slow climb that only becomes an error on the biggest input."},
  {"title": "Screenshotting a figure instead of saving it",
   "wrong": r"""# run the script, take a screenshot of the window, paste it into the deck""",
   "right": r"""fig.savefig('chart.png', dpi=200, bbox_inches='tight')
fig.savefig('chart.svg', bbox_inches='tight')""",
   "why": "A screenshot is whatever the window happened to be, at whatever scaling the display used, and it cannot be resized without blurring. savefig gives you a file at a size you chose, in a vector format when the output is print. The two lines are also the only version that works on a machine with no display, and the habit to build is that a chart is an artefact produced by code, with a size and a format chosen deliberately, rather than a picture of a window."},
  {"title": "Calling tight_layout and constrained_layout together",
   "wrong": r"""fig, axes = plt.subplots(2, 2, constrained_layout=True)
fig.tight_layout()""",
   "right": r"""fig, axes = plt.subplots(2, 2, constrained_layout=True)""",
   "why": "They solve the same problem in different ways, and running both makes the layout fight itself, which shows up as labels drifting or a warning about incompatible layout engines. Pick one at figure creation and let it run on every draw; constrained_layout is the better choice when a colorbar or a suptitle is involved."},
  {"title": "Letting the library choose the axis limits and never looking",
   "wrong": r"""ax.plot(dates, latency)
# y limits chosen from the data: a 2% change fills the chart""",
   "right": r"""ax.set_ylim(0, max(latency) * 1.1)          # when the level is the point
ax.set_ylim(95, 110); ax.set_ylabel('Latency (ms), zoomed')   # when the trend is""",
   "why": "Matplotlib zooms to the data by default, which is reasonable for a line chart and misleading when the range is small, because a two percent movement reads as a cliff. The axis limits are a claim about what the chart means, so they are a decision to make and to label rather than a default to accept."},
 ],
 "interview": [
  {"q": "What is the difference between a Figure and an Axes?",
   "a": "A Figure is the whole canvas, including its size in inches and its dpi. An Axes is one plot inside it, with its own data limits, ticks, labels and children. Everything you draw belongs to an axes, and a figure can hold several, which is why a chart with four panels is one figure and four axes rather than four figures, and why the layout engine belongs to the figure rather than to each panel. That is also why constrained_layout is set when the figure is created, before any axes exist. Set it later and the solve runs without the artists you were trying to fit around, which is the layout bug that keeps coming back. A figure created once with the engine set is the version that stays right as panels are added. Confusing the two is why people call set_title on a figure and wonder why nothing appears, when suptitle was the method they wanted."},
  {"q": "pyplot or the object API, and why?",
   "a": "The object API for anything that will be reused: it names the axes, so calls cannot land on the wrong figure, and it works when several figures exist or when the plotting code is inside a function. pyplot is a state machine that is convenient for three lines in a notebook and dangerous in a script, because the current figure is global state, and global state is exactly what fails when two functions plot in the same process."},
  {"q": "How do you stop subplot labels overlapping?",
   "a": "Use constrained_layout at figure creation, which re-solves the layout on every draw and accounts for artists added later such as a colorbar or a suptitle. tight_layout is the older alternative that adjusts once when called. Use one, never both, and check the saved file rather than the on screen preview, because the save path can crop differently from the window."},
  {"q": "Why is a chart blank on a server?",
   "a": "Because the default backend is interactive and there is no display, so show does nothing and anything relying on the window produces an empty file. Set matplotlib.use('Agg') before importing pyplot, or set MPLBACKEND=Agg in the environment, and save the figure object with savefig, so the script has no dependency on a display at all."},
  {"q": "How do you control the size and resolution of the saved image?",
   "a": "figsize in inches at figure creation, dpi at creation and in savefig, and bbox_inches='tight' to crop the surrounding whitespace. An 8 by 4.5 inch figure at 150 dpi is 1200 by 675 pixels. Screenshotting the window gives you whatever size the window happened to be, which is the reason decks end up with charts that look like they came from three different tools."},
  {"q": "How do you format ticks as currency, percentages or dates?",
   "a": "Locators and formatters: FuncFormatter for arbitrary formatting, MaxNLocator to control how many ticks, and matplotlib.dates with MonthLocator and DateFormatter for time. For dates to work the x values need to be datetimes, which starts with the dtype decision at read time rather than with the plotting code, and is the strongest argument for doing the read properly."},
  {"q": "What is the difference between savefig and show?",
   "a": "savefig writes a file in the format implied by the extension and works with no display. show hands the figure to the interactive backend, which opens a window, blocks until it closes in some environments, and does nothing headless. For a job that produces an artefact, savefig is the only call that matters, and the one to test in the environment that actually runs the job."},
  {"q": "How do you plot from a pandas DataFrame without fighting matplotlib?",
   "a": "Create the figure and axes yourself and pass ax= to the pandas plot call, so pandas draws into your layout instead of creating its own figure. The index becomes the x axis, so a DatetimeIndex plus a date formatter gives readable ticks. Anything pandas sets that you do not want, override on the axes afterwards, which is simpler than passing a long list of style arguments through the pandas call."},
  {"q": "What makes a chart misleading?",
   "a": "A truncated axis on a bar chart, where the bar length no longer represents the value; a zoomed y axis on a line chart presented without saying so; dual axes arranged to imply a relationship; pie charts with too many slices; and colour used as the only way to tell series apart. Each one is a labelling and design decision, not a library setting, which is why the library cannot warn you about it."},
  {"q": "A batch job renders four hundred charts and runs out of memory. What is happening?",
   "a": "Each figure stays referenced by pyplot until it is closed, so the loop accumulates every figure it created. Close each one after saving, or reuse a single figure and clear its axes between iterations, and assert that no figures are left open at the end of the run, so the next change to the loop cannot quietly reintroduce it."},
 ],
 "practice": [
  {"task": "Produce a two panel figure from a DataFrame: revenue on top, cost below, shared x axis, month ticks, one legend, and no spines on the right. Save it as PNG and SVG and compare the file sizes.",
   "good": "Both panels align on the x axis, the ticks read as months rather than numbers, the legend does not cover the data, and the SVG is small because the chart is lines and text rather than an embedded bitmap, which is the practical argument for vector output in anything a designer might rescale."},
  {"task": "Write a script that renders one chart per store into a folder, using Agg, closing each figure, and asserting at the end that no figures are open and every file has non zero size.",
   "good": "The job runs headless, memory stays flat across hundreds of iterations, and a blank or missing file fails the run rather than being emailed to a customer, which is the difference between a test that guards the artefact and a test that guards the code."},
  {"task": "Take a chart that exaggerates a small change and produce two honest versions: one that keeps the zoom with a labelled axis, and one that starts at zero. Write the caption for each.",
   "good": "Each version makes a different claim clear, the caption says which claim it is making, and neither relies on the reader knowing what the default axis limits were, which is the whole point of making the axis a decision."},
 ],
 "next": [
  ["Pandas", "pandas"],
  ["Tkinter", "tkinter"],
  ["Chart.js", "chartjs"],
 ],
}

COMPANY = [
 {"title": "A weekly operations report built from one script",
  "context": "A team of three analysts produces a weekly PDF report with six figures, generated by a script that runs on a schedule and emails the result to about forty people.",
  "flow": [
   "The script reads the week's data and builds one figure per section",
   "Each figure is created with an explicit size and saved as PNG and PDF",
   "Layout uses constrained_layout so labels do not collide on real data",
   "The report is assembled, the figures are closed, and the PDF is emailed"],
  "failures": [
   {"what": "The report arrived with four blank charts and the job reported success.",
    "why": "The script called show before savefig and relied on the interactive backend, which does not exist on the scheduled machine.",
    "fix": "Set the Agg backend before importing pyplot, saved the figure objects explicitly, and added an assertion that each output file is above a minimum size."},
   {"what": "Memory grew through the run and the job was killed on the larger weeks.",
    "why": "Every figure stayed referenced by pyplot because none were closed, so a week with more segments produced more figures and crossed the limit.",
    "fix": "Closed each figure after saving and reused one figure where the structure was identical, then asserted the open figure count was zero at the end."},
   {"what": "A chart made a small drop in conversion look like a collapse, and a reader escalated it.",
    "why": "The y axis was left to the library default, which zoomed to the data range on a series that moved by two percent.",
    "fix": "Made the axis limits an explicit decision per chart, labelled the zoom in the axis title and caption, and reviewed the figures against their captions before sending."},
  ],
  "question": "Which of these charts would still be honest if a reader saw only the image, with no caption?"},
 {"title": "A research group publishing figures",
  "context": "A research group produces figures for papers and slides from analysis scripts, where the same figure has to be a vector PDF for the journal, a PNG for the slide deck, and legible in greyscale print.",
  "flow": [
   "Analysis writes tidy DataFrames that the plotting script reads",
   "The plotting script builds figures with an explicit size in inches and a chosen dpi",
   "Outputs are written as PDF for the journal and PNG for slides from the same figure",
   "A greyscale check and a colour blind check run before submission"],
  "failures": [
   {"what": "The journal rejected figures for unreadable small text at print size.",
    "why": "Figures had been designed on screen at a large size and saved at a low dpi, so text that looked fine in the notebook was a few points at print scale.",
    "fix": "Set the figure size in inches to the journal's column width, set fonts in points relative to that size, and saved PDF so the text stayed vector."},
   {"what": "Two series were indistinguishable in greyscale print.",
    "why": "The palette relied on a red and green pair with similar lightness, which collapses to the same grey.",
    "fix": "Switched to a palette with different lightness plus distinct line styles and markers, and added a greyscale conversion check to the figure review."},
   {"what": "The same figure looked different in every paper because each was regenerated by hand.",
    "why": "Each author had their own copy of the plotting code with slightly different sizes, fonts and limits.",
    "fix": "Moved the figure code into one module with a style file, so every figure in the group comes from the same function and the same settings."},
  ],
  "question": "If someone reproduced this figure from the raw data tomorrow, would they get the same image?"},
]

PROJECTS = [
 {"title": "A two panel figure with a real layout",
  "brief": "Revenue and cost panels sharing an x axis, month ticks, one legend, no right spine, saved as PNG and SVG. Compare the file sizes and explain the difference.",
  "time": "",
  "stack": "subplots, constrained_layout, date formatters, savefig",
  "steps": ["Create the figure with a size in inches and constrained_layout",
            "Plot both panels and share the x axis",
            "Format ticks as months and place the legend outside the data",
            "Save as PNG and SVG and compare"],
  "done": ["Panels align and nothing overlaps in the saved files",
           "Ticks read as months",
           "Both formats exist and you can say why the SVG is smaller"],
  "learn": ""},
 {"title": "A headless chart batch with a guard",
  "brief": "Render one chart per store with the Agg backend, close every figure, and assert that no figures are open and no output file is empty.",
  "time": "",
  "stack": "Agg backend, figure lifecycle, assertions",
  "steps": ["Set the backend before importing pyplot",
            "Loop over stores, saving and closing each figure",
            "Assert the open figure count is zero at the end",
            "Assert each PNG is above a minimum size"],
  "done": ["The job runs with no display",
           "Memory stays flat across hundreds of iterations",
           "A blank chart fails the run"],
  "learn": ""},
 {"title": "Two honest versions of a misleading chart",
  "brief": "Take a chart that exaggerates a small change, produce a zoomed version with a labelled axis and a zero based version, and write the caption for each.",
  "time": "",
  "stack": "axis limits, labelling, captions",
  "steps": ["Read the limits the library chose and describe what they imply",
            "Produce the zoomed version with an explicit label",
            "Produce the zero based version",
            "Write a caption for each that states the claim"],
  "done": ["Each version makes one claim clearly",
           "The captions name what the axis is doing",
           "Neither version depends on the reader guessing"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "debugging", "practical",
 "practical", "fundamentals", "practical", "system design", "debugging",
]

DIAGRAMS = {
 "concept": {
  "Figures, axes, and the two APIs": {
   "svg": chain([
    {"t": "Figure", "s": "canvas, inches and dpi", "f": "size set after creation, text does not scale"},
    {"t": "Axes", "s": "one plot, its own limits", "f": "calls routed to the current axes instead"},
    {"t": "Artists", "s": "lines, text, legend", "f": "legend over the data, unreadable"},
    {"t": "savefig", "s": "a file at the size you chose", "f": "screenshot of a window, blurry"},
   ]),
   "caption": "Name the axes once and everything else has somewhere to belong.",
   "steps": steps(
    ("Create the figure", "owns size and resolution", "a canvas in inches", "figure size changed later"),
    ("Add an axes", "owns the plot", "an axes with limits", "pyplot drawing into another figure"),
    ("Attach artists", "draw into that axes", "a labelled plot", "legend covering the data"),
    ("Write the file", "save the object", "a PNG at the size chosen", "blank image on a server"),
   ),
  },
  "Layout: subplots, gridspec and the space between them": {
   "svg": chain([
    {"t": "Grid", "s": "subplots or gridspec", "f": "rows of different sizes forced into one grid"},
    {"t": "Layout engine", "s": "constrained_layout", "f": "tight_layout called too early"},
    {"t": "Extra artists", "s": "colorbar, suptitle", "f": "added after layout was computed"},
    {"t": "Saved file", "s": "checked at the corners", "f": "overlap only visible in the PNG"},
   ]),
   "caption": "Layout is a solve, and it has to run after the last artist is added.",
   "steps": steps(
    ("Choose the grid", "shape of the figure", "axes in position", "uneven panels squeezed"),
    ("Pick one engine", "constrained or tight", "a layout that re-solves", "both enabled, labels drift"),
    ("Add the extras", "colorbar and titles", "artists inside the solve", "colorbar outside the calculation"),
    ("Inspect the file", "what the reader sees", "a clean PNG", "overlap caught after sending"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "Figures, axes, and the two APIs": {
  "id": "UO98lJQ3QGI",
  "title": "Matplotlib Tutorial (Part 1): Creating and Customizing Our First Plots",
  "channel": "Corey Schafer",
  "length": "35:01",
  "views": "1.2M",
  "why": "The most watched matplotlib tutorial, and the clearest on the figure and axes model, including why the object API is what you want in scripts. Seven years old and still accurate for everything this section covers.",
 },
 "The plot types and the arguments that matter": {
  "id": "7Lc2AxiM17o",
  "title": "Learn Matplotlib in 30 Minutes - Python Matplotlib Tutorial",
  "channel": "Tech With Tim",
  "length": "30:51",
  "views": "92K",
  "why": "A fast pass over line, bar, scatter and histogram with the arguments that change how they look. Recent, paced for someone who wants to see each call once rather than a deep dive.",
 },
 "Layout: subplots, gridspec and the space between them": {
  "id": "XFZRVnP-MTU",
  "title": "Matplotlib Tutorial (Part 10): Subplots",
  "channel": "Corey Schafer",
  "length": "21:22",
  "views": "268K",
  "why": "Dedicated to subplots and the layout problem, which is the part people get stuck on. It predates constrained_layout being the default advice, so read the section notes alongside it.",
 },
 "Ticks, formatters, legends and annotations": {
  "id": "hunq_UOdmoo",
  "title": "Matplotlib customization is easy!",
  "channel": "Bro Code",
  "length": "9:13",
  "views": "15.8K",
  "why": "Nine minutes on the details that make a chart look deliberate: ticks, labels, legends, colours. Fast and practical, and it does not cover formatters or date ticks in depth.",
 },
 "Saving: formats, dpi and the difference between a file and a screenshot": {
  "id": "3Xc3CA655Y4",
  "title": "Matplotlib Crash Course",
  "channel": "freeCodeCamp.org",
  "length": "1:31:40",
  "views": "463K",
  "why": "A full course that includes saving figures and the file format question, alongside everything else. Long, and the useful part for this section is near the end, so treat it as a reference rather than a watch.",
 },
 "Backends, headless servers and the blank image": {
  "id": "OZOOLe2imFo",
  "title": "Matplotlib Full Python Course - Data Science Fundamentals",
  "channel": "NeuralNine",
  "length": "1:02:41",
  "views": "314K",
  "why": "Covers the plotting API end to end, which is useful context for why the backend matters. It does not cover headless deployment, so the Agg material in this section comes from the documentation.",
 },
 "Plotting from pandas and time series": {
  "id": "c9vhHUGdav0",
  "title": "Learn Matplotlib in 1 hour!",
  "channel": "Bro Code",
  "length": "1:00:00",
  "views": "298K",
  "why": "An hour of plotting calls with examples, useful for seeing the range of what exists. The pandas integration and date formatting are thin in it, so pair it with the section's code.",
 },
 "Honest charts: colour, axes and the choice of plot": {
  "id": "KFMs_ZZNgmo",
  "title": "Matplotlib subplots in 6 minutes!",
  "channel": "Bro Code",
  "length": "6:54",
  "views": "18.8K",
  "why": "Honest gap: nothing in this pool covers chart honesty or accessibility. This six minute subplots video is here because layout is the mechanical part of a readable figure, and the judgement about axes and colour is not something a tutorial can settle for you.",
 },
}
