# -*- coding: utf-8 -*-
"""Deep page: Chart.js."""

from diagrams import chain, steps

PAGE = {
 "title": "Chart.js",
 "standfirst": "Chart.js draws charts on an HTML canvas with a config object and a handful of methods. It is the fastest way to put a real chart in a page, and it has sharp edges the moment your data updates, your container has no height, or you bundle it for production.",
 "what": {
  "plain": "Chart.js is a small JavaScript charting library. You give it a canvas element, a type such as bar or line, labels, and one or more datasets, and it draws the chart and handles tooltips, legends, animation and resizing. Version 4 is modular: when you install it from npm you import only the controllers, elements and scales you use and register them, which keeps the bundle small. Charts update through their data and an update call rather than by redrawing the DOM, so a live chart is a matter of changing an array and calling update.",
  "picture": "A dashboard shows a revenue line chart inside a card. The card is a flex child with no explicit height, the canvas has responsive turned on, and the chart renders at zero pixels tall. Nothing errors. The same chart works on the page where the card happens to have content that gives it height.",
  "aside": "Chart.js is the default choice for a chart that has to be in the page today. Reach for something heavier when you need millions of points, server rendered charts, or chart types it does not have.",
 },
 "why": {
  "problem": "Most product work eventually needs a chart: a trend, a breakdown, a comparison over time. Building axes, ticks, tooltips and hit testing from scratch is weeks of work that nobody sees. Chart.js is roughly a day of work and about 70 kilobytes when tree shaken, which is why it ends up in admin panels, dashboards and internal tools everywhere.",
  "before": "Before canvas libraries, charts were images generated on the server, or SVG built by hand or by D3. Server images could not respond to hover or to new data without a round trip, and D3 gave you full control at the cost of writing the scales, axes and interactions yourself. Chart.js took the middle position: a fixed set of chart types with a config object, on canvas, redrawn on demand.",
  "aside": "The trade is control for speed. You get sensible defaults and a small API, and you accept that anything unusual, custom axis labels with a second scale, annotations, complex tooltips, is done through options and plugins rather than by owning the rendering.",
 },
 "concepts": [
  {"name": "What Chart.js is, and where canvas stops being the right answer",
   "body": "Chart.js renders to a canvas element, which means the chart is a bitmap: no DOM nodes for bars or points, no CSS styling of individual marks, and no text selection inside the plot. That is why it is fast with a few thousand points and why it cannot be inspected in the elements panel. The library draws axes, ticks, legends, tooltips and hit testing for you, and redraws when you tell it to. It supports line, bar, radar, doughnut, pie, polar area, bubble and scatter, plus mixed charts where each dataset names its own type. It stops being the right answer when you need tens of thousands of interactive points without decimation, when charts must exist in an email or a PDF without a browser, when you need a chart type it lacks such as a true sankey or candlestick, or when you need full control of the rendering for design work. Knowing where that line sits saves a rewrite. A useful test before starting: if the requirement is a chart of a known type showing a known shape of data, with tooltips and a legend, Chart.js is a day of work. If the requirement is a bespoke visual where every mark is designed, or the chart is the product rather than a panel in it, the control you give up is the thing you will spend the next month asking for.",
   "code": r"""// the whole idea: a canvas, a config object, one call
<canvas id="revenue" width="600" height="300"></canvas>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<script>
const chart = new Chart(document.getElementById('revenue'), {
    type: 'line',
    data: {
        labels: ['Jan', 'Feb', 'Mar', 'Apr'],
        datasets: [{ label: 'Revenue', data: [12, 19, 14, 22] }],
    },
    options: { responsive: true, maintainAspectRatio: false },
});
</script>

// what canvas means in practice
// no DOM nodes for points: the elements panel shows one canvas
// no CSS per mark: colours come from the dataset config
// no text selection inside the plot, and no accessibility tree
// from the drawing itself, which is why the page covers aria labels""",
   "lang": "js"},
  {"name": "Setup: script tag, npm, and registering what you use",
   "body": "There are two ways in. A script tag from a CDN gives you a global Chart with everything registered, which is fine for a prototype or a server rendered page with one chart. A bundler gives you a tree shaken build, and version 4 does not register anything for you: you import the chart types, elements, scales and plugins you use and call Chart.register, or import the auto bundle when you would rather have everything. Forgetting the register step is the most common v4 error, because the chart type exists in your head and not in the bundle, and the error names a controller rather than the import you missed. With a framework, the wrapper packages, react-chartjs-2 and vue-chartjs, keep the lifecycle for you, but the registration rules are the same and the wrapper does not protect you from a missing scale.",
   "code": r"""// npm, tree shaken: register only what the page draws
import {
    Chart, LineController, LineElement, PointElement,
    LinearScale, CategoryScale, Legend, Tooltip, Filler,
} from 'chart.js';
Chart.register(LineController, LineElement, PointElement,
               LinearScale, CategoryScale, Legend, Tooltip, Filler);

// or take everything, larger but simpler
import Chart from 'chart.js/auto';

// the error you get when a piece is missing in v4
// Error: "line" is not a registered controller.
// Fix: import LineController and register it, or use chart.js/auto.

// with React, the wrapper owns create and destroy
import { Line } from 'react-chartjs-2';
<Line data={data} options={options} />""",
   "lang": "js"},
  {"name": "Datasets, labels and scales",
   "body": "A chart has labels along one axis and datasets along the other. A dataset is an object: label, data, and the colours for that series. The x values can be categories, which is what the category scale expects, or real values on a linear scale, which is what scatter and time series need. Mixing the two up is a quiet failure: dates passed as strings to a category scale are spaced evenly, so a gap of three months looks the same as a gap of one day, and the chart is wrong rather than broken. A time scale needs a date adapter package, chartjs-adapter-date-fns or equivalent, and the error when it is missing names the adapter rather than the chart. Parsing is the other lever: with plain arrays Chart.js guesses how to read the data, and for large or unusual data you set parsing to false and hand it points in the shape it expects, which is both faster and unambiguous.",
   "code": r"""new Chart(canvas, {
    type: 'bar',
    data: {
        labels: ['Q1', 'Q2', 'Q3', 'Q4'],          // category scale
        datasets: [{
            label: 'Revenue',
            data: [120, 190, 140, 220],
            backgroundColor: '#2563eb',
            borderColor: '#1e40af',
            borderWidth: 1,
        }],
    },
    options: {
        scales: {
            y: { beginAtZero: true, ticks: { callback: (v) => v + 'k' } },
            x: { grid: { display: false } },
        },
    },
});

// a real time axis needs an adapter, otherwise the dates are just strings
// npm i chartjs-adapter-date-fns
scales: { x: { type: 'time', time: { unit: 'month' } } }

// skip the guessing on big series
dataset: { data: [{ x: 1704067200000, y: 12 }], parsing: false }""",
   "lang": "js"},

  {"name": "Options: tooltips, legends, interaction and animation",
   "body": "Almost everything a user notices comes from options, and almost every complaint about a chart is an options default. The legend is on by default and takes space; tooltips are on by default and fire per element unless you set the interaction mode to index, which is what most people mean by hovering a line chart. Responsive is on and maintainAspectRatio is on, so a chart in a wide card keeps a fixed ratio and can end up shorter than the card. Animation is on by default, which is pleasant for one chart and expensive when twenty charts update every second. Interaction settings decide hit testing: mode, intersect, axis. The pattern worth internalising is that options are per chart, but the same defaults repeat across a dashboard, so a shared options object with the axis, tooltip and animation settings in it is what keeps a dashboard consistent and the code short. Write that object once per product, spread it into each chart, and override the few settings that genuinely differ.",
   "code": r"""const baseOptions = {
    responsive: true,
    maintainAspectRatio: false,          // let the container decide the height
    interaction: { mode: 'index', intersect: false },
    plugins: {
        legend: { position: 'bottom', labels: { boxWidth: 12 } },
        tooltip: {
            callbacks: {
                label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y}k`,
            },
        },
    },
    scales: { y: { beginAtZero: true } },
    animation: { duration: 300 },
};

// a live dashboard: turn animation off and let the frame budget go to data
const liveOptions = { ...baseOptions, animation: false };

// the option that catches people: with responsive on, the parent sets the size
// .chart-card { height: 320px; }  and the canvas fills it""",
   "lang": "js"},
  {"name": "Updating a chart without rebuilding it",
   "body": "A Chart.js chart is an object with a data property and an update method. To change what it shows, mutate the arrays and call update, which redraws and animates the difference. That is the whole live data story: push a point, shift the old one, call update. Rebuilding the chart, by calling new Chart again on the same canvas, is the mistake that produces the canvas already in use error and a leak of listeners and animation frames. update accepts a mode: none skips the animation entirely, which is what a chart refreshing every second wants, and resize recalculates layout after the container changed size. The other half of updating well is throttling: an update per message on a websocket is a redraw per message, so batch changes on a frame or a short interval and update once with the whole batch.",
   "code": r"""// live data: change the arrays, then update
function pushPoint(chart, label, value) {
    chart.data.labels.push(label);
    chart.data.datasets[0].data.push(value);
    if (chart.data.labels.length > 60) {          // keep a fixed window
        chart.data.labels.shift();
        chart.data.datasets[0].data.shift();
    }
    chart.update('none');                          // no animation, no jank
}

// replace the whole series and let the animation run
chart.data.datasets[0].data = newValues;
chart.update();

// after the container resized
chart.resize();

// batching a burst of messages into one redraw
let dirty = false;
socket.onmessage = (event) => {
    buffer.push(JSON.parse(event.data));
    if (dirty) { return; }
    dirty = true;
    requestAnimationFrame(() => { applyBuffer(chart, buffer); dirty = false; });
};""",
   "lang": "js"},
  {"name": "Plugins: the extension point you will actually use",
   "body": "A plugin is an object with an id and hooks that run at points in the draw cycle: beforeDraw, afterDatasetsDraw, beforeTooltipDraw and so on, with the chart and its context passed in. That is how you draw a shaded band, a target line, a label above a bar, or a watermark. There are two ways to install one: register it globally with Chart.register for every chart on the page, or pass it in the plugins array of a single chart's options, which is the right choice for anything specific to one screen. The community packages, chartjs-plugin-annotation for lines and boxes and chartjs-plugin-datalabels for values on the marks, are plugins in exactly this shape, and the rule that keeps them working is that their major version must match the Chart.js major version. A plugin built for v2 on a v4 chart does not throw a helpful error, it silently does nothing or draws in the wrong place.",
   "code": r"""// an inline plugin: a dashed target line at a fixed value
const targetLine = {
    id: 'targetLine',
    afterDatasetsDraw(chart, args, opts) {
        const { ctx, scales: { y } } = chart;
        const yPix = y.getPixelForValue(opts.value);
        ctx.save();
        ctx.setLineDash([6, 4]);
        ctx.strokeStyle = '#dc2626';
        ctx.beginPath();
        ctx.moveTo(chart.chartArea.left, yPix);
        ctx.lineTo(chart.chartArea.right, yPix);
        ctx.stroke();
        ctx.restore();
    },
};

new Chart(canvas, {
    type: 'line',
    data,
    options: { plugins: { targetLine: { value: 200 } } },
    plugins: [targetLine],                 // this chart only
});

// or globally, for every chart on the page
Chart.register(targetLine);

// community plugins: major version must match Chart.js
// chartjs-plugin-annotation, chartjs-plugin-datalabels""",
   "lang": "js"},
  {"name": "Sizing, colours and accessibility",
   "body": "Three practical problems show up on every real chart. Sizing: a responsive chart takes its size from its parent, so the parent needs a height, and the canvas is then sized in device pixels to stay sharp on high density screens. Setting the width and height attributes with CSS instead of the container is what produces a blurry or stretched chart. Colours: dataset colours are plain values, and a gradient needs the canvas context to build one, which means creating it after the chart exists or in a function that receives the context. Accessibility: a canvas is invisible to assistive technology, so a chart needs a text alternative, an aria label on the canvas or a visually hidden summary of the data, and a legend that does not rely on colour alone. None of this is automatic, and it is the part that gets skipped when a chart is built in an afternoon and then shipped to a client who has an accessibility audit.",
   "code": r"""/* the container owns the size, not the canvas */
.chart-card { position: relative; height: 320px; }
.chart-card canvas { width: 100% !important; height: 100% !important; }

// a gradient needs the canvas context
function gradient(ctx, area) {
    const g = ctx.createLinearGradient(0, area.top, 0, area.bottom);
    g.addColorStop(0, 'rgba(37, 99, 235, 0.35)');
    g.addColorStop(1, 'rgba(37, 99, 235, 0)');
    return g;
}
const chart = new Chart(canvas, {
    type: 'line',
    data: { labels, datasets: [{ label: 'Signups', data, fill: true,
        backgroundColor: (c) => gradient(c.chart.ctx, c.chart.chartArea) }] },
});

// the text alternative: the canvas alone says nothing to a screen reader
<canvas id="revenue" role="img"
        aria-label="Revenue by quarter, Q1 120 thousand to Q4 220 thousand"></canvas>
<p class="visually-hidden">Q1 120k, Q2 190k, Q3 140k, Q4 220k.</p>""",
   "lang": "js"},
  {"name": "Performance: decimation, point limits, and the leak in a single page app",
   "body": "Chart.js handles a few thousand points comfortably and starts to struggle in the tens of thousands, because every point is hit tested and drawn. The library ships a decimation plugin for line charts: with parsing off and a threshold, it drops points that would land in the same pixel column, which keeps a year of minute level data usable. Beyond that, the levers are turning animation off, removing point markers, and reducing what is drawn per frame. The other performance problem is not the drawing at all: in a single page app, navigating away and back creates a chart on a canvas that still has one, and the old chart keeps its resize observer and listeners alive. The error is explicit, canvas is already in use, and the fix is to destroy the chart in the component's cleanup. A dashboard left open for an hour with a leak like that will slow the whole tab. The same care applies to data: keeping a growing array of every point ever received is a leak too, so a live chart should hold a window and drop what has scrolled out of view.",
   "code": r"""// large line series: decimate instead of drawing every point
new Chart(canvas, {
    type: 'line',
    data: { datasets: [{ data: yearOfMinuteData, parsing: false }] },
    options: {
        animation: false,
        elements: { point: { radius: 0 } },
        plugins: { decimation: { enabled: true, algorithm: 'lttb', samples: 500 } },
        scales: { x: { type: 'linear' } },
    },
});

// single page app: destroy on unmount, or the canvas keeps its old chart
// Error: Canvas is already in use. Chart with ID '0' must be destroyed
// before the canvas with ID 'revenue' can be reused.
useEffect(() => {
    const chart = new Chart(ref.current, config);
    return () => chart.destroy();
}, []);""",
   "lang": "js"},
 ],
 "worked": [
  {"title": "The chart that rendered at zero height",
   "problem": "A revenue chart on a dashboard card is invisible. The canvas element is in the DOM, the data is right, and the console is empty. The same component renders correctly on a page where the card has other content.",
   "steps": [
    {"text": "Read the rendered size of the canvas and its parent. A responsive chart takes its size from the parent, so a parent with no height produces a canvas with no height.",
     "code": r"""// in the console
const c = document.querySelector('#revenue');
c.getBoundingClientRect();                 // height: 0
c.parentElement.getBoundingClientRect();   // height: 0
getComputedStyle(c.parentElement).height;  // '0px' or 'auto'"""},
    {"text": "Give the container an explicit height and let the canvas fill it. This is the fix for every responsive Chart.js sizing bug, and it belongs in the layout rather than in the chart config.",
     "code": r"""/* the card owns the height */
.chart-card { position: relative; height: 320px; }
.chart-card canvas { width: 100% !important; height: 100% !important; }"""},
    {"text": "Turn off the aspect ratio so the chart does not impose its own height on top of the container's.",
     "code": r"""options: { responsive: true, maintainAspectRatio: false }"""},
    {"text": "Verify the pixels rather than the config: the canvas should now report the container's height, and a resize of the window should keep it filled.",
     "code": r"""c.getBoundingClientRect();   // height: 320
// resize the window, then check again: still 320, not 150
// if it shrinks, a second rule is still setting a height on the canvas"""},
   ],
   "final": "The card had no height and the chart dutifully filled it. Three lines of CSS and one option later it renders, and the fix is in the layout where the next chart also benefits. In Chart.js, an invisible chart is nearly always a parent with no height."},
  {"title": "The v4 upgrade that threw not a registered controller",
   "problem": "After upgrading Chart.js from 3 to 4, a page that worked now throws a not a registered controller error and shows no chart. The same code works in another project that loads the library from a CDN.",
   "steps": [
    {"text": "Read the error precisely. It names the type, not the import, and it means the controller class was never registered with the Chart object in this bundle.",
     "code": r"""// Error: "line" is not a registered controller."""},
    {"text": "Compare the two loading paths. The CDN build registers everything; a bundler build in v4 registers nothing until you ask it to.",
     "code": r"""// CDN: global Chart with all controllers registered
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>

// bundler: you register, or you import the auto build
import Chart from 'chart.js/auto';"""},
    {"text": "Register the minimum the page draws, which keeps the bundle small and makes the dependency explicit.",
     "code": r"""import { Chart, LineController, LineElement, PointElement,
         LinearScale, CategoryScale, Legend, Tooltip } from 'chart.js';
Chart.register(LineController, LineElement, PointElement,
               LinearScale, CategoryScale, Legend, Tooltip);"""},
    {"text": "Check the same for plugins and adapters, which have the same rule and the same silent failure: a scale type or a plugin that is not registered does nothing until something asks for it.",
     "code": r"""// a time scale without its adapter fails at draw time, not at import
import 'chartjs-adapter-date-fns';
scales: { x: { type: 'time' } }

// a plugin in the options array is registered for that chart only
plugins: [annotationPlugin]"""},
   ],
   "final": "Two import lines and one register call. The lesson is that in a modular build the chart type is a dependency you declare, and an error naming a controller is an import you have not written yet."},
  {"title": "The dashboard that leaked until the tab froze",
   "problem": "An analytics dashboard in a single page app gets slower the more you navigate between pages. After twenty visits the tab stutters, and the console eventually logs that a canvas is already in use.",
   "steps": [
    {"text": "Reproduce with a count. Create the chart on each mount and log how many charts exist, which makes the leak visible rather than theoretical.",
     "code": r"""// Chart.instances is a live registry of every chart in the page
Object.keys(Chart.instances).length;   // grows by one on every visit"""},
    {"text": "Read the error in the console. It is the library telling you that the canvas already has a chart attached, which is what happens when the component re-mounts without cleanup.",
     "code": r"""// Canvas is already in use. Chart with ID '0' must be destroyed
// before the canvas with ID 'revenue' can be reused."""},
    {"text": "Destroy the chart when the component goes away, in the framework's own cleanup hook.",
     "code": r"""// React
useEffect(() => {
    const chart = new Chart(ref.current, config);
    return () => chart.destroy();
}, [deps]);

// Vue
onBeforeUnmount(() => chart.destroy());
// plain JS on a page with a router
router.on('beforeLeave', () => chart.destroy());"""},
    {"text": "If the chart is recreated because the config changed, destroy the old instance in the same effect that creates the new one, and prefer updating the existing chart over recreating it.",
     "code": r"""// prefer this
chart.data = nextData; chart.options = nextOptions; chart.update();

// over this, which throws once the canvas has a chart
new Chart(sameCanvas, nextConfig);"""},
   ],
   "final": "Charts are objects with listeners and observers, not markup. In a component based app the cleanup call is part of creating the chart, and the registry count is the cheapest way to prove the leak is gone."},
  {"title": "Fifty thousand points that froze the tab",
   "problem": "A monitoring screen plots a week of per minute readings, about ten thousand points per series and four series. Opening it locks the browser for several seconds and scrolling the page is unusable.",
   "steps": [
    {"text": "Confirm the cost is drawing rather than fetching. The response arrives quickly; the freeze happens when the chart draws and on every interaction.",
     "code": r"""console.time('draw');
chart.update('none');
console.timeEnd('draw');       // hundreds of milliseconds or more"""},
    {"text": "Turn on the decimation plugin and stop the library parsing what is already in the right shape. Decimation drops points that would share a pixel column.",
     "code": r"""options: {
    animation: false,
    plugins: { decimation: { enabled: true, algorithm: 'lttb', samples: 600 } },
    scales: { x: { type: 'linear' } },
}
dataset: { data: points, parsing: false }"""},
    {"text": "Remove what is drawn per point. Point markers on a dense line are invisible and expensive.",
     "code": r"""elements: { point: { radius: 0, hitRadius: 6 } }"""},
    {"text": "Measure again and set a budget, so the next dataset does not quietly regress it.",
     "code": r"""console.time('draw');
chart.update('none');
console.timeEnd('draw');       // target: under a frame or two, tens of milliseconds
// if it is still slow: aggregate on the server, or plot a rolling window"""},
   ],
   "final": "Decimation, no parsing, no point markers and no animation took the screen from unusable to responsive without changing a single query. The durable lesson is that a chart is a rendering budget, and the number that matters is points drawn, not rows returned."},
 ],
 "mistakes": [
  {"title": "Changing the data and expecting the chart to know",
   "wrong": r"""chart.data.datasets[0].data.push(nextValue);
// nothing on screen changes""",
   "right": r"""chart.data.datasets[0].data.push(nextValue);
chart.update();          // or chart.update('none') for a live feed""",
   "why": "Chart.js draws when you tell it to. The data object is a plain structure the chart reads at draw time, so mutating it changes nothing until update runs. The mirror mistake is calling update inside a loop over incoming messages, which queues a redraw per message; mutate the arrays freely and update once per batch."},
  {"title": "Sizing the canvas with CSS instead of the container",
   "wrong": r"""<canvas id="revenue" style="width: 100%; height: 240px"></canvas>
// responsive: true, and the chart is stretched or blurry""",
   "right": r"""<div class="chart-card"><canvas id="revenue"></canvas></div>
/* .chart-card { height: 240px; } with maintainAspectRatio: false */""",
   "why": "Chart.js sizes the canvas in device pixels from its container to keep lines sharp on high density screens. A CSS width and height on the canvas fights that calculation, so the bitmap is scaled and the text and lines blur. Let the container own the size and the chart own the pixels."},
  {"title": "Recreating the chart instead of updating it",
   "wrong": r"""function render(data) {
    new Chart(document.getElementById('revenue'), { type: 'line', data });
}""",
   "right": r"""const chart = new Chart(canvas, { type: 'line', data: initial });
function render(data) { chart.data = data; chart.update(); }""",
   "why": "Each new Chart on the same canvas leaves the previous instance holding its listeners and resize observer, and the library throws once the canvas is in use. The tab slows down over a session and the cause is invisible in a code review that only reads the render function. Create once, update after."},
  {"title": "Treating a time axis as a category axis",
   "wrong": r"""labels: ['2026-01-01', '2026-01-02', '2026-06-30']
// category scale: evenly spaced, so the six month gap looks like one day""",
   "right": r"""data: { datasets: [{ data: [{ x: '2026-01-01', y: 4 }, { x: '2026-06-30', y: 9 }] }] },
options: { scales: { x: { type: 'time' } } },
// plus a date adapter: npm i chartjs-adapter-date-fns""",
   "why": "A category scale spaces labels evenly regardless of what they mean, so a time series drawn on it is visually wrong while looking perfectly fine. The chart is not broken, it is lying, which is worse. A time scale needs an adapter package, and its absence produces an explicit error naming the adapter."},
  {"title": "Skipping the text alternative",
   "wrong": r"""<canvas id="revenue"></canvas>
// no label, no summary, legend by colour alone""",
   "right": r"""<canvas id="revenue" role="img" aria-label="Revenue by quarter, Q1 120k to Q4 220k"></canvas>
<p class="visually-hidden">Q1 120k, Q2 190k, Q3 140k, Q4 220k.</p>""",
   "why": "A canvas has no accessibility tree, so a screen reader announces nothing about the data and a keyboard user cannot reach the points. Colour alone fails for colour blind users as well. An aria label plus a hidden summary of the numbers is a small amount of work that decides whether the chart exists at all for some of the people using it."},
 ],
 "interview": [
  {"q": "What does Chart.js actually render to, and what does that cost you?",
   "a": "An HTML canvas, so the chart is a bitmap. You get speed and no DOM overhead, and you lose per element CSS, text selection inside the plot, and an accessibility tree, which is why a chart needs an aria label and a text summary. It also means the chart is redrawn by the library rather than by the browser's layout engine, so updates go through update rather than through markup."},
  {"q": "Why does a v4 build need Chart.register, and what error do you get without it?",
   "a": "Version 4 is tree shakeable, so nothing is registered until you ask. Importing the controller, elements and scales you use and calling Chart.register keeps the bundle small; importing chart.js/auto registers everything. Without it the error names the type, something like line is not a registered controller, which points at the chart type rather than the missing import."},
  {"q": "A chart renders at zero height. Walk me through the diagnosis.",
   "a": "A responsive chart takes its size from its container, so first measure the container and the canvas with getBoundingClientRect. If both are zero, the layout gives no height, and the fix is an explicit height on the container with maintainAspectRatio false and the canvas filling it. If the container has height and the canvas does not, a CSS rule or an attribute is fighting the library's sizing."},
  {"q": "How do you update a chart with live data without janking the page?",
   "a": "Mutate the data arrays, keep a bounded window, and call update with the none mode so no animation runs per tick. Batch incoming messages into one update per frame or per short interval rather than one per message, and turn animation off for the live chart while leaving it on for static ones."},
  {"q": "When would you use a category scale and when a time scale?",
   "a": "Category when the x values are labels that should be evenly spaced, such as quarters or product names. Time when the spacing carries meaning, because a category scale spaces a six month gap like a one day gap and the chart misleads while looking correct. A time scale needs an adapter package such as chartjs-adapter-date-fns."},
  {"q": "What is a plugin in Chart.js and when do you register one globally?",
   "a": "An object with an id and lifecycle hooks that receive the chart and its context, used to draw things the library does not: a target line, a shaded band, labels on the marks. Pass it in a single chart's plugins array when it is specific to that screen, and register it globally with Chart.register when every chart needs it, such as a watermark."},
  {"q": "How do you keep a large line chart usable?",
   "a": "Enable the decimation plugin with parsing off so points that share a pixel column are dropped, remove point markers, disable animation, and consider a linear axis rather than a category axis for dense data. Measure the draw time before and after, and if it is still slow aggregate on the server or plot a window rather than the whole history."},
  {"q": "What leaks when a chart component unmounts in a single page app?",
   "a": "The chart instance stays attached to the canvas with its listeners, resize observer and animation frames, so re-mounting throws canvas already in use and the tab slows over a session. Destroy the chart in the framework's cleanup hook, and prefer updating an existing chart over creating a new one when only the data changed."},
  {"q": "How do you make a Chart.js chart accessible?",
   "a": "Give the canvas a role of img and an aria label that describes what it shows, and provide a visually hidden text summary of the values so the numbers exist outside the bitmap. Do not rely on colour alone to distinguish series, keep the legend readable, and make sure any interactive filtering has a keyboard path outside the canvas."},
  {"q": "You need a chart type Chart.js does not have, or one that must render in a PDF. What do you do?",
   "a": "Recognise that canvas is the constraint. For server rendered output, draw on the server with a canvas implementation and export an image, or use a library that renders to SVG. For a chart type the library lacks, a plugin can draw on the canvas but only within the same draw cycle, so a genuinely different chart type usually means a different library rather than a fight with the framework."},
 ],
 "practice": [
  {"task": "Build a line chart from a JSON endpoint with a real time axis, a formatted tooltip, and a text alternative. Put it in a card with a fixed height, resize the window, and confirm the chart fills the card without blurring.",
   "good": "The x axis spaces dates by real intervals, the tooltip shows formatted values with a label, the canvas has an aria label plus a hidden summary, and the chart tracks the card's size on resize with no CSS sizing on the canvas itself."},
  {"task": "Take the same chart and drive it from a stream of updates: a bounded window of 60 points, one update per animation frame, animation off. Log the draw time every hundred updates.",
   "good": "The window stays at 60 points, the chart does not stutter when messages arrive in bursts, and the draw time stays within a frame or two. Without batching the same stream produces visible jank, which is the comparison worth having."},
  {"task": "Add an inline plugin that draws a dashed target line, and a second chart in the same page that does not have it. Then unmount and remount both charts ten times and log the count of live chart instances.",
   "good": "The target line appears on one chart only, the plugin is not registered globally, and the instance count returns to the same number after each unmount, which proves the destroy call is in the right place."},
 ],
 "next": [
  ["Pandas", "pandas"],
  ["Matplotlib", "matplotlib"],
  ["Wix", "wix"],
 ],
}

COMPANY = [
 {
  "title": "Merchant analytics inside a payments platform",
  "context": "A dashboard for merchants showing settlement volume, refunds and dispute rates over time, built with Chart.js on top of an existing reporting API, embedded in a merchant portal used daily by finance teams.",
  "flow": [
   "The merchant opens the portal and each card creates one chart on a sized container",
   "The reporting API returns JSON and the store of charts is filled once",
   "A date filter changes the data arrays and each chart updates in place",
   "Switching merchant updates the same instances instead of creating new ones"
  ],
  "failures": [
   {
    "what": "Every card rendered blank on the first load of the portal, while charts appeared correctly after a refresh.",
    "why": "The charts were created before the tab panel made their containers visible, so the containers had no height and the responsive canvas took that height.",
    "fix": "Moved chart creation to the container's shown event, and gave each card a fixed height in the layout so a hidden container never determined the size."
   },
   {
    "what": "The portal slowed down noticeably after ten minutes of use, and switching between merchant accounts sometimes threw an error.",
    "why": "Each account switch created a new chart on the same canvas without destroying the previous one, so instances accumulated and the canvas ended up with two owners.",
    "fix": "Held one chart per card and updated its data on switch, destroying and recreating only when the chart type changed, and added an instance count assertion in the end to end test."
   },
   {
    "what": "A year of daily settlement data took several seconds to draw on a laptop.",
    "why": "Every point was drawn with a marker and animated on first paint, and the library was parsing data that was already in the right shape.",
    "fix": "Turned on decimation, set parsing to false, removed point markers and disabled the initial animation, which brought the draw time down to a fraction of a second."
   }
  ],
  "question": "The team needed many small charts in one page, fast, with tooltips and legends they did not want to build, and the reporting data already existed as JSON."
 },
 {
  "title": "A public sector reporting portal",
  "context": "A published statistics portal where each indicator page shows a Chart.js chart plus the underlying table, with a data download and a print friendly view, and where the charts must meet the government accessibility standard.",
  "flow": [
   "A visitor opens an indicator page and the chart draws from published figures",
   "The same numbers are rendered as a table and a text summary for assistive technology",
   "A monthly data refresh replaces labels and datasets together",
   "Print styles swap the canvas for an image and keep the table visible"
  ],
  "failures": [
   {
    "what": "An accessibility audit failed every chart on the site.",
    "why": "The canvases had no accessible name and no text alternative, so screen reader users got an unlabelled image, and series were distinguished by colour alone.",
    "fix": "Added a role and aria label to each canvas generated from the chart's title, shipped a visually hidden summary and a linked data table, and switched to colour palettes checked for contrast and colour blindness."
   },
   {
    "what": "Printed pages showed empty boxes where charts should be.",
    "why": "A canvas does not print reliably and the print stylesheet hid the table, which was the only accessible copy of the data.",
    "fix": "Rendered the chart to an image at print time, kept the table visible in print styles, and made the chart's image the printed fallback with the same caption."
   },
   {
    "what": "A data refresh left some charts showing the previous month's figures.",
    "why": "The refresh replaced the labels array but not the dataset arrays, and the update call redrew a chart with mismatched lengths, which silently truncated the series.",
    "fix": "Replaced labels and datasets together in one function, validated that lengths matched before drawing, and surfaced a visible warning instead of drawing a partial series."
   }
  ],
  "question": "The charts had to work without a build step on a legacy CMS, and every chart needed a text alternative and a table for the same numbers."
 }
]


PROJECTS = [
 {
  "title": "A responsive dashboard card",
  "brief": "One line chart in a fixed height card fed from an API, with a formatted tooltip, a time axis with an adapter, and a text alternative. Resize the window and check the pixels.",
  "time": "",
  "stack": "config and datasets, scales and adapters, options, sizing and accessibility",
  "steps": [
   "Create the chart inside a container with a fixed height",
   "Feed it from an API with a time scale and an adapter",
   "Add a formatted tooltip and a text alternative",
   "Resize the window and measure the canvas"
  ],
  "done": [
   "The chart fills the card at every width without blurring",
   "Dates are spaced by real intervals",
   "The canvas has an aria label and a hidden summary"
  ],
  "learn": ""
 },
 {
  "title": "A live chart with a bounded window",
  "brief": "Push points from a websocket into a 60 point window, batch updates on animation frames, and log draw times. Compare with an unbatched version to see the jank.",
  "time": "",
  "stack": "update modes, batching, performance measurement, cleanup",
  "steps": [
   "Push points from a socket into a 60 point window",
   "Batch updates on animation frames and disable animation",
   "Log draw times every hundred updates"
  ],
  "done": [
   "The window stays bounded as messages arrive",
   "No visible jank during bursts",
   "Draw time stays within a frame or two"
  ],
  "learn": ""
 },
 {
  "title": "A plugin and a leak test",
  "brief": "Write an inline plugin that draws a target line, then mount and unmount two charts ten times and assert the live instance count returns to zero.",
  "time": "",
  "stack": "plugin hooks, per chart plugins, destroy lifecycle, test assertions",
  "steps": [
   "Write an inline plugin that draws a dashed target line",
   "Attach it to one chart only and add a second chart without it",
   "Mount and unmount both charts ten times and log the instance count"
  ],
  "done": [
   "The target line appears on one chart",
   "The plugin is not registered globally",
   "The instance count returns to its starting number"
  ],
  "learn": ""
 }
]


INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "practical", "fundamentals",
 "practical", "practical", "debugging", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  'Sizing, colours and accessibility': {
   "svg": chain([{'t': 'Card layout', 's': 'gives the container a height', 'f': 'no height, chart renders at 0px'}, {'t': 'Container', 's': 'measured by the chart', 'f': 'height set by content only, collapses'}, {'t': 'Canvas', 's': 'sized in device pixels', 'f': 'CSS width and height, blurry bitmap'}, {'t': 'Screen reader', 's': 'reads the aria label', 'f': 'no label, chart does not exist for it'}]),
   "caption": 'The chart draws what its container gives it, and says nothing the canvas cannot carry.',
   "steps": steps(('Give a box', 'layout owns the size', 'a container with a fixed height', 'height auto, the canvas gets nothing'), ('Measure the box', 'chart reads the container', 'a size in CSS pixels', 'hidden tab, container reports zero'), ('Draw in device pixels', 'keeps lines sharp', 'a canvas matching the box', 'CSS sizing, scaled bitmap, blurry text'), ('Describe the data', 'text alternative', 'a label and a hidden summary', 'canvas only, nothing announced')),
  },
  'Updating a chart without rebuilding it': {
   "svg": chain([{'t': 'Data source', 's': 'websocket or poll', 'f': 'a redraw per message'}, {'t': 'Batch', 's': 'one update per frame', 'f': 'update inside the message loop'}, {'t': 'Chart data', 's': 'arrays mutated in place', 'f': 'new Chart on the same canvas'}, {'t': "update('none')", 's': 'redraw without animation', 'f': 'animation on every tick, jank'}]),
   "caption": 'One chart instance for the life of the screen, one redraw per batch of changes.',
   "steps": steps(('Receive', 'message arrives', 'a parsed point', 'parsing on the render path'), ('Buffer', "collect a frame's worth", 'a small batch', 'sync update per message'), ('Mutate', 'bounded window of points', 'arrays of equal length', 'labels replaced, datasets stale'), ('Redraw', 'one update call', 'a chart with no animation', 'recreating the chart, leaked instance')),
  },
 },
 "company": {},
}

VIDEOS = {
 "What Chart.js is, and where canvas stops being the right answer": {
  "id": "sE08f4iuOhA",
  "title": "Getting Started With Chart.js",
  "channel": "Traversy Media",
  "length": "19:26",
  "views": "516K",
  "why": "The most watched introduction in the pool, and still the clearest single pass over canvas, config, datasets and options. Nine years old and written against Chart.js 2, so the shape is right and the API details are not: check register and options against v4 docs before copying.",
 },
 "Setup: script tag, npm, and registering what you use": {
  "id": "yD3kXXJTqsc",
  "title": "Chart JS Crash Course for Beginners | ChartJS Tutorial",
  "channel": "Vince Polston",
  "length": "27:49",
  "views": "17K",
  "why": "A build from an empty page: canvas, script, first chart, then options and a second chart type. Closest in the pool to the setup sequence on this page, though it predates the v4 registration rule, so treat register as an addition.",
 },
 "Datasets, labels and scales": {
  "id": "ZWetNrDYK3U",
  "title": "How to Create Charts Using ChartJS | Getting Started With Chart.js",
  "channel": "Fabio Musanni - Programming Channel",
  "length": "21:35",
  "views": "8.4K",
  "why": "Spends its time on datasets, labels and axis configuration rather than on project setup, which is the part the other videos skip. Small channel and a modest view count, but the content matches this section.",
 },
 "Options: tooltips, legends, interaction and animation": {
  "id": "BQY17Zp-yro",
  "title": "Customize your charts with Chart.js and React Lesson 2 - Options",
  "channel": "SmartWebKit",
  "length": "15:48",
  "views": "904",
  "why": "A dedicated walk through the options object: legend, tooltips, scales, animation. The lowest view count in this list and it is React framed, but the options mechanics are the same in plain JavaScript and no other video in the pool covers them as directly.",
 },
 "Updating a chart without rebuilding it": {
  "id": "XPOSEf40SkQ",
  "title": "Create Dynamic Charts with JSON, JavaScript, and Chart.js",
  "channel": "Digital Fox",
  "length": "9:49",
  "views": "29.5K",
  "why": "Shows a chart fed from JSON and updated rather than recreated, which is exactly the update discipline this section is about. Short enough to watch before writing your first live chart.",
 },
 "Plugins: the extension point you will actually use": {
  "id": "X0nXI9sPMgA",
  "title": "8 How to create a Plugin in Chart JS | Chart JS Plugin Series",
  "channel": "Mommy Benefits PH",
  "length": "12:04",
  "views": "4.2K",
  "why": "A plugin written from scratch with hooks, which is the part that is hard to learn from documentation alone. Part of a long series, so it assumes the earlier episodes, and it is written against an older version: check hook names against v4.",
 },
 "Sizing, colours and accessibility": {
  "id": "fqARSwfsV9w",
  "title": "Beautiful Chart Animation with Chart Js Tutorial",
  "channel": "developedbyed",
  "length": "23:08",
  "views": "96K",
  "why": "About the visual side: gradients, styling, animation and layout inside a styled card, which is the closest thing here to the sizing and colour material. It says nothing about accessibility, so use the section's aria guidance alongside it.",
 },
 "Performance: decimation, point limits, and the leak in a single page app": {
  "id": "5-ptp9tRApM",
  "title": "1.3: Graphing with Chart.js - Working With Data & APIs in JavaScript",
  "channel": "The Coding Train",
  "length": "19:46",
  "views": "440K",
  "why": "A friendly, well paced introduction to charting data from an API, useful for the data flow and for seeing a chart change over time. It does not cover decimation or large data sets, so the performance material here has no good video in this pool.",
 },
}

# the two standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Stacking and grouping",
  "body": "A stacked chart shows a total and its parts in one shape, and the decision that matters is whether the parts are comparable. Stack the things that add up to a meaningful whole, revenue by channel, tickets by severity, and never stack things that do not, two conversion rates or a price and a count, because the top of the stack is then a number that means nothing. In Chart.js stacking is a scale option, not a dataset one: set stacked to true on the x and y scales and every dataset stacks on that axis, while setting it on the dataset alone changes nothing, which is the mistake people make first. A mixed chart is where grouping shows up: two y axes, one stacked set on the left and a line on the right, with yAxisID on each dataset so the line is not stacked into the bars. Keep it to two axes, label both, and put the units in the axis title, because a reader cannot tell a percentage from a count by colour.",
  "code": r'''const ctx = document.getElementById('revenue').getContext('2d');

new Chart(ctx, {
  type: 'bar',
  data: {
    labels: ['Jul', 'Aug', 'Sep', 'Oct'],
    datasets: [
      { label: 'Web',   data: [120, 140, 155, 170], backgroundColor: '#1f6feb' },
      { label: 'App',   data: [80, 95, 130, 150],   backgroundColor: '#2ea043' },
      { label: 'Store', data: [40, 45, 42, 60],     backgroundColor: '#d29922' },
      { label: 'Conversion %', data: [2.1, 2.3, 2.2, 2.6], type: 'line',
        yAxisID: 'pct', borderColor: '#f85149', tension: 0.3 },
    ],
  },
  options: {
    scales: {
      x: { stacked: true },                  // stacking is a scale option, not a dataset one
      y: { stacked: true, title: { display: true, text: 'Revenue (thousands)' } },
      pct: { position: 'right', stacked: false, min: 0, max: 5,   // the line keeps its own axis
             title: { display: true, text: 'Conversion %' },
             grid: { drawOnChartArea: false } },
    },
    plugins: { tooltip: { mode: 'index', intersect: false } },
  },
});''',
  "lang": "javascript"},
 {"name": "Exporting images",
  "body": "A Chart.js chart is already a canvas, so exporting is toDataURL or toBlob on that canvas, and the detail that decides whether it works is timing: the chart draws asynchronously, so an export taken immediately after construction is a blank image. Wait for the animation to finish, either by disabling it or by hooking the animation's onComplete, then export. Two further problems appear the moment the image leaves the page. A responsive chart exports at its current pixel size, so a chart on a phone exports small, and the fix is a temporary resize or a second hidden chart rendered at the size you want. And a canvas with text in a custom font exports with the fallback font if the font has not finished loading, which is why document.fonts.ready is worth awaiting. For a report, export a PNG at two or three times the display size and put the numbers in a caption, because a chart image whose axis labels do not survive the resize is not evidence.",
  "code": r'''async function exportChart(chart, { width = 1200, height = 600, scale = 2 } = {}) {
  await document.fonts.ready;                 // a custom font that has not loaded exports as fallback

  const canvas = chart.canvas;
  const before = { w: canvas.width, h: canvas.height };

  canvas.width = width * scale;               // render at the size the image needs
  canvas.height = height * scale;
  chart.resize(width, height);
  chart.update('none');                       // 'none' skips the animation, so nothing is mid-draw

  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png', 1.0));

  canvas.width = before.w;                    // restore the chart on the page
  canvas.height = before.h;
  chart.resize();
  chart.update('none');

  return blob;
}

document.getElementById('download').addEventListener('click', async () => {
  const chart = Chart.getChart('revenue');
  const blob = await exportChart(chart, { width: 1200, height: 600, scale: 2 });
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement('a'), { href: url, download: 'revenue.png' });
  a.click();
  URL.revokeObjectURL(url);
});''',
  "lang": "javascript"},
]
