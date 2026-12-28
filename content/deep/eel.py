# -*- coding: utf-8 -*-
"""Deep page: Eel."""

from diagrams import chain, steps

PAGE = {
  'title': 'Eel',
  'standfirst': 'Eel turns a Python script into a desktop app by putting a browser window in front of it. The interface is HTML, CSS and JavaScript, the logic is Python, and the two talk over a local socket, which is a small idea with a surprising number of sharp edges.',
  'what': {
   'plain': 'Eel starts a small web server on localhost, serves a folder of HTML and JavaScript, and opens a browser window pointed at it. Python functions you expose become callable from JavaScript, and JavaScript functions you expose become callable from Python, with arguments passed as JSON. There is no build step, no node, no bundler: the front end is the same HTML you would write for a web page, and the back end is the Python you already have. Packaging is PyInstaller, and the app runs in Chrome or Edge in application mode, so it looks like a window rather than a tab.',
   'picture': "A data tool ships as a desktop app with a nice interface. On the developer's machine it opens instantly. On a colleague's machine it opens a white window, because Chrome is installed somewhere else, and nothing in the Python log says so.",
   'aside': 'Eel is the shortest path from a Python script to a real interface for people who already know web basics. It is not a sandbox, and it is not Electron: there is no bundled browser, so it depends on one being installed.',
  },
  'why': {
   'problem': 'Python is good at the work and bad at the interface. tkinter looks dated, a web app needs a server and a deployment story, and a native toolkit needs a build per platform. Eel takes the path of least resistance: reuse the browser for rendering and keep the logic in Python, so one person can build a tool that looks modern in an afternoon, with skills they already have from web work and no new build tooling to learn beyond the packager you already use for Python.',
   'before': 'The alternative was Electron, which means learning node and shipping a hundred megabytes of runtime, or a Python GUI toolkit, which means giving up HTML and CSS. Eel sits between them: no node, no bundler, and the interface is a web page you can open in a browser to develop.',
   'aside': "The honest trade: you depend on the user's browser, you get no sandbox, and every security decision a web app makes about a server applies to you, except the server is on the user's own machine.",
  },
  'concepts': [
   {
    'name': 'What Eel actually is: a local server and a browser window',
    'body': 'Eel is two things glued together. The first is a small web server, a bottle app under the hood, that serves a folder of static files on a port on localhost. The second is a browser window opened in application mode, pointed at that address, with no address bar and no tabs. The bridge between them is a websocket: functions you expose in Python are registered as callable from JavaScript, and functions you expose in JavaScript are registered as callable from Python. That design explains almost every behaviour you will meet. The front end is a web page, so it can be developed in a normal browser and debugged with normal devtools. The back end is a normal Python process, so it can use any library. And the connection is local, so it is fast, but it is also a server listening on a port, which is a security surface rather than a detail. It is worth saying out loud when choosing Eel: the app you ship is a Python program with a web server inside it, and the interface is a web page talking to that server, which is worth explaining to whoever maintains it next because it explains every odd behaviour they will meet, from the port number in the log to the white window on a machine without Chrome. Everything good and everything risky about the tool follows from that one sentence.',
    'code': 'import eel\n\n\n@eel.expose\ndef greet(name):\n    return f"Hello, {name}"\n\n\neel.init("web")                                   # folder holding index.html\neel.start("index.html", size=(900, 640), mode="chrome")\n\n# web/index.html loads the bridge and calls a python function\n#   <script type="text/javascript" src="/eel.js"></script>\n#   <script>eel.greet(\'world\')(function (r) { document.title = r; });</script>',
    'lang': 'python',
   },
   {
    'name': 'Project layout and the startup sequence',
    'body': 'An Eel project has a Python entry point and a folder of web files. eel.init points at the folder, eel.start names the page and the window, and the exposed functions have to be registered before start is called, which is why the decorator order matters in a file that imports helpers. The folder is served as the web root, so index.html sits at the top and any CSS, JavaScript or image is referenced relative to it. Anything the Python side needs to read at runtime, a template, a data file, an icon, lives outside that folder and is read with a path, which is where packaging breaks first. The startup sequence is short enough to state: init the folder, register functions, start the window, and keep the process alive. When something does not appear, the order of those four is the first thing to check, before the JavaScript. A useful habit is to log the folder being served and the address the window opens, because those two lines answer most startup questions before any debugging begins, and they cost nothing to add.',
    'code': '# project/\n#   app.py\n#   web/index.html, web/main.js, web/style.css\n#   data/template.html\n\nfrom pathlib import Path\n\nimport eel\n\nHERE = Path(__file__).parent\n\n\n@eel.expose\ndef load_template():\n    return (HERE / "data" / "template.html").read_text()\n\n\neel.init(str(HERE / "web"))\neel.start("index.html", size=(1000, 700), mode="chrome")',
    'lang': 'python',
   },
   {
    'name': 'Exposed functions: the bridge in both directions',
    'body': 'eel.expose registers a Python function so JavaScript can call it, and the same decorator in JavaScript registers a function so Python can call it. The calling convention is the part that trips people up. From JavaScript, a Python function is called with two parentheses: eel.func(arg) sends the call and returns nothing useful, and the second pair attaches a callback for the result, eel.func(arg)(function (result) { }). That is a promise-shaped API written before promises were common, and it reads strangely until you see it as send then listen. From Python, a JavaScript function is called the same way, eel.jsfunc(arg), and it is fire and forget unless you await it with the right mode. Arguments and return values are JSON, so they have to be serialisable, which rules out dates, sets and arbitrary objects. A datetime is the one that catches everyone: it serialises to a string on the way out and arrives as a string on the way back, so a page that expects a date object gets text and a Python function that expects text gets a surprise, which is a five minute bug and a twenty minute explanation.',
    'code': 'import eel\n\n\n@eel.expose\ndef add(a, b):\n    return a + b\n\n\n@eel.expose\ndef report(path):\n    rows = [{"id": 1, "cents": 4990}, {"id": 2, "cents": 2100}]\n    return {"path": path, "rows": rows}          # a dict arrives in js as an object\n\n\n# calling into the page from python: the js function is exposed the same way\ndef progress(done, total):\n    eel.setProgress(done / total)                # fire and forget\n\n\neel.init("web")\neel.start("index.html", size=(900, 640), mode="chrome")\n\n# the javascript side, in web/main.js:\n#   eel.add(2, 3)(function (total) { document.querySelector(\'#out\').textContent = total; });\n#   eel.expose(setProgress);                     // now python can call setProgress(0.42)\n#   function setProgress(p) { document.querySelector(\'#bar\').style.width = (p * 100) + \'%\'; }',
    'lang': 'python',
   },
   {
    'name': 'Asynchrony, and what a slow Python function does to the window',
    'body': "Calls across the bridge are asynchronous. A JavaScript call to Python returns immediately, and the callback fires when the Python function returns, which means the interface stays responsive while the work runs. That is the good news and it is also the trap: code that reads a result straight after the call gets undefined, because the result has not arrived. The second trap is on the Python side. A long function blocks the server's thread, so a call that takes ten seconds delays every other call and any file the page is still loading, which shows up as an interface that freezes in pieces. The pattern that works is to keep exposed functions small, do heavy work in a worker or a thread, and report progress by calling a JavaScript function that updates the page. Anything that touches the filesystem or the network belongs in that category, and so does anything that could take more than a moment. It is worth setting that expectation with whoever is using the tool as well: a spinner and a moving progress bar make a slow operation feel deliberate, while a frozen window makes the same operation feel broken, even when the work is identical.",
    'code': 'import eel\n\n\ndef read_rows(path):\n    return [{"id": i, "cents": i * 10} for i in range(1, 201)]\n\n\ndef process(row):\n    return row["cents"] * 2\n\n\n@eel.expose\ndef run_import(path):\n    rows = read_rows(path)\n    for i, row in enumerate(rows, start=1):\n        process(row)\n        if i % 50 == 0:\n            eel.setProgress(i / len(rows))       # one call per fifty rows, not per row\n    eel.setProgress(1.0)\n    return {"rows": len(rows)}\n\n\neel.init("web")\neel.start("index.html", mode="chrome")\n\n# the javascript trap and its fix, in web/main.js:\n#   let total = eel.add(2, 3);                  // a call object, not 5: this is the bug\n#   eel.add(2, 3)(function (value) { total = value; });   // the callback shape\n#   eel.run_import(\'/tmp/orders.csv\')(function (result) { show(result.rows); });',
    'lang': 'python',
   },
   {
    'name': 'Security: it is a server, and it is on your machine',
    'body': 'Eel listens on a port. By default that port is bound to localhost, which limits the exposure to the machine, but it is still a web server with an API that can run Python functions. Two rules follow. Never expose a function that does something dangerous with a parameter it did not check, because the caller is a web page and a web page can be made to call it by any script that reaches the page. And never bind to a public interface or a network address to make it reachable from another machine, because there is no authentication in front of those exposed functions, and anyone who can reach the port can call them. The third, subtler rule is about content: a page served by Eel can load remote scripts, and a remote script can call every exposed function. If the tool loads a third party widget, that widget has your Python API. That is the single most underrated risk in an Eel app, because the script is usually added for a chart or a font and nobody thinks of it as code with full access to the machine, which is exactly why it deserves a second look.',
    'code': 'import subprocess\n\nimport eel\n\n\ndef do_import():\n    return {"action": "import", "rows": 120}\n\n\ndef do_export():\n    return {"action": "export", "path": "/tmp/out.csv"}\n\n\n# the dangerous shape: a parameter that becomes a command\n@eel.expose\ndef run(command):\n    return subprocess.run(command, shell=True, capture_output=True).stdout\n\n\n# the shape that is safe enough for a local tool: a name from a fixed set\n@eel.expose\ndef run_named(action):\n    allowed = {"import": do_import, "export": do_export}\n    if action not in allowed:\n        raise ValueError("unknown action")\n    return allowed[action]()\n\n\neel.init("web")\n# local only: the default host is 127.0.0.1, and changing it exposes every function\n# above to the network with no authentication in front of them\neel.start("index.html", host="127.0.0.1", port=0, mode="chrome")',
    'lang': 'python',
   },
   {
    'name': 'Packaging with PyInstaller, and the paths that break',
    'body': "An Eel app is a Python program, so it ships the way other Python programs ship: PyInstaller. Two things have to be right. The web folder and any data files must be bundled explicitly, because PyInstaller only follows imports and cannot see files referenced by string. And the paths used at runtime must be resolved relative to the executable rather than the working directory, because a shortcut and a terminal launch start in different places. The browser is the third variable: Eel opens Chrome or Edge in application mode, and if neither is where it expects, the window is blank or the default browser opens a tab instead. Packaging the app with a specific mode and testing the built artefact on a machine that has never had Python is the only way to know it works. A build that runs on the machine that produced it has tested almost nothing, because every path, every browser and every permission is the one that already worked on the developer's machine.",
    'code': 'import sys\nfrom pathlib import Path\n\nimport eel\n\n\ndef base_dir():\n    if getattr(sys, "frozen", False):        # running from a PyInstaller build\n        return Path(sys._MEIPASS)\n    return Path(__file__).parent\n\n\neel.init(str(base_dir() / "web"))\n\n# bundle the web folder and the data files with the app\n# pyinstaller --noconsole --onefile --add-data "web;web" app.py       (Windows)\n# pyinstaller --noconsole --onefile --add-data "web:web" app.py       (macOS, Linux)\n\n# if Chrome is not found, be explicit rather than showing a blank window\ntry:\n    eel.start("index.html", mode="chrome", size=(1000, 700))\nexcept OSError:\n    eel.start("index.html", mode="edge", size=(1000, 700))',
    'lang': 'python',
   },
   {
    'name': 'Debugging: devtools, ports and the blank window',
    'body': "The front end is a web page, so the browser's own tools are the debugger: open devtools in the app window, or point a normal browser at the address while the app runs and work there. That second option is underrated, because a normal browser reloads on save and the app window does not. On the Python side, the failures are almost always one of four: a port already in use from a previous run that did not exit, a page that 404s because the file name or the folder is wrong, an exposed function that raises so the JavaScript callback never fires, or a browser that was not found. Each has a distinct symptom, and each is visible in the terminal output if the app was started from a terminal rather than by double clicking, which is why the first debugging step is to start it from a shell. A packaged app that fails silently when double clicked will usually print the reason when started from a terminal, and that one habit saves hours.",
    'code': 'import eel\n\n\ndef do_work():\n    return 42\n\n\n@eel.expose\ndef risky():\n    try:\n        return do_work()\n    except Exception as exc:\n        eel.reportError(str(exc))       # tell the page, do not leave the callback waiting\n        raise\n\n\neel.init("web")\n\n# start from a terminal so the server log is visible: "Serving on http://localhost:8000"\n# a previous run still holding the port shows up as OSError: [Errno 98] Address already in use\n# port=0 asks the operating system for a free port instead of failing\neel.start("index.html", port=0, mode="chrome")',
    'lang': 'python',
   },
   {
    'name': 'Where Eel fits: against Electron, Tauri and tkinter',
    'body': "The choice is about what you are willing to ship and what the user already has. Eel starts a Python web server on a local port, serves your HTML and JavaScript, opens the user's browser in an app window, and exposes Python functions to the page over a websocket, so the program is a browser tab with a privileged backend on localhost. Electron ships a browser, so it works anywhere and costs a hundred megabytes or more plus a node toolchain, in exchange for a tray icon, auto-update, code signing and the same rendering engine on every machine. Tauri uses the system webview with a Rust core, so it is small and modern but needs a toolchain to build and inherits whatever webview the operating system has. pywebview is the closest neighbour to Eel: the same Python backend, no local server, a smaller footprint. tkinter ships with Python and needs nothing, at the cost of looking like tkinter. Three questions settle it. Can you name the browser and the version your users have? Does the app need OS integration, a tray, global shortcuts, file associations, an updater that installs without a browser download? And can you live with a local port, its firewall prompt and its security surface? An internal ops tool for forty analysts on managed Windows with Edge answers all three in Eel's favour and ships in a week. A consumer desktop app for unknown users on macOS and Windows does not: the browser version is not yours to control, there is no auto-update, and the installer has to be signed. The mistake it prevents is choosing Eel for a consumer product and discovering, at the first support ticket, that the user's browser is an old Safari or Edge in compatibility mode, and that the fix is a rewrite in Electron rather than a bug fix.",
    'code': "# the trade in one line each\n# eel      : python + user's browser   small download, browser dependency, a local port\n# electron : bundled chromium + node   large download, everything included, auto-update and signing\n# tauri    : system webview + rust     small download, rust toolchain to build, per-OS webview\n# pywebview: python + system webview   no local server, smallest of the three with a real window\n# tkinter  : stdlib only               no dependency, dated look\n\n# what to check before choosing eel, in the order that decides it\n# 1. can you name the browser and version every user has? if not, eel is not the answer\n# 2. does the app need a tray icon, global shortcuts, file associations or auto-update?\n#    those are electron and tauri features, not browser features\n# 3. can you accept a local port: a firewall prompt on first run, and a server that any\n#    local process can reach while the window is open\n\n# the install story, which is where the choice becomes visible to the user\n# eel     : a folder from pyinstaller, or a python install, and a browser already present\n# electron: one signed installer that updates itself\n# tauri   : one signed installer, smaller, updates itself",
    'lang': 'text',
   },
  ],
  'worked': [
   {
    'title': 'The window that opened white',
    'problem': "An Eel app works on the developer's laptop. On a colleague's machine the window opens completely white, and the terminal shows nothing unusual.",
    'steps': [
     {
      'text': 'Start it from a terminal rather than by double clicking, so the server log and any Python exception are visible.',
      'code': 'python app.py\n# Serving on http://localhost:8000\n# or: OSError, chrome not found',
     },
     {
      'text': 'Open the same address in a normal browser. If the page renders there, the server and the files are fine and the problem is the browser mode.',
      'code': '# http://localhost:8000 in a normal browser\n# renders: the front end is fine, the app window is the problem',
     },
     {
      'text': 'Make the browser mode explicit and fall back rather than assuming Chrome exists.',
      'code': "try:\n    eel.start('index.html', mode='chrome', size=(1000, 700))\nexcept (OSError, IOError):\n    eel.start('index.html', mode='edge', size=(1000, 700))",
     },
     {
      'text': 'If the page loads but is empty, check the path the folder was served from, especially in a packaged build.',
      'code': "# in a PyInstaller build, __file__ points inside the bundle\neel.init(str(base_dir() / 'web'))\n# and confirm the file exists before starting\nassert (base_dir() / 'web' / 'index.html').exists()",
     },
    ],
    'final': 'The app assumed a Chrome installation that the other machine did not have. An explicit mode with a fallback, a path resolved against the bundle, and starting from a terminal turns a white window into a message you can act on, and the same three checks cover every deployment machine you will meet.',
   },
   {
    'title': 'The button whose callback never fired',
    'problem': 'A button calls a Python function and nothing happens: no result, no error, no log line. The Python function works when called directly.',
    'steps': [
     {
      'text': 'Check the double call convention. eel.func(arg) sends and returns a call object; the result needs the second pair of parentheses with a callback.',
      'code': '// sends nothing useful: the call object is discarded\neel.do_work();\n\n// correct: send, then attach the callback\neel.do_work()(function (result) { console.log(result); });',
     },
     {
      'text': 'Check that the function is exposed before start, and that the names match exactly, including case.',
      'code': "@eel.expose\ndef do_work():          # javascript must call eel.do_work(...)\n    return {'ok': True}\n\neel.start('index.html')   # start after the decorators run",
     },
     {
      'text': 'Check for an exception on the Python side. A raise inside an exposed function leaves the JavaScript callback waiting rather than reporting a failure.',
      'code': '@eel.expose\ndef do_work():\n    try:\n        return run()\n    except Exception as exc:\n        eel.reportError(str(exc))\n        raise',
     },
     {
      'text': 'Open devtools in the app window and look at the console and the websocket frames, which show the call going out and the response coming back.',
      'code': '// devtools > network > ws > messages\n// {"call": {"i": 1, "name": "do_work", "args": []}}\n// {"return": {"i": 1, "value": {"ok": true}}}',
     },
    ],
    'final': 'The call was sent without a callback, so the result was dropped on the floor. The convention is send then listen, and a Python exception needs an explicit channel back to the page or it looks like silence, which is the hardest bug to explain to someone who is not a developer.',
   },
   {
    'title': 'The app that worked until it was packaged',
    'problem': 'A tool runs from source and fails as a packaged executable: the window opens, the interface loads, and every file the Python side reads is missing.',
    'steps': [
     {
      'text': 'Look at how the path is built. A path relative to the current working directory works from a terminal in the project folder and fails from a shortcut.',
      'code': "# the fragile version\nopen('data/template.html')          # relative to cwd, not to the app",
     },
     {
      'text': 'Resolve paths against the executable, and against the PyInstaller temporary folder when frozen.',
      'code': "import sys\nfrom pathlib import Path\n\ndef base_dir():\n    if getattr(sys, 'frozen', False):\n        return Path(sys._MEIPASS)\n    return Path(__file__).parent",
     },
     {
      'text': 'Bundle the files explicitly, because PyInstaller cannot see a path built from strings.',
      'code': '# Windows\npyinstaller --noconsole --onefile --add-data "web;web" --add-data "data;data" app.py\n# macOS and Linux use a colon\npyinstaller --noconsole --onefile --add-data "web:web" --add-data "data:data" app.py',
     },
     {
      'text': 'Test the built artefact on a machine that has never had the project, and assert the files exist at startup so a missing bundle fails loudly.',
      'code': "assert (base_dir() / 'data' / 'template.html').exists(), 'template not bundled'",
     },
    ],
    'final': 'Every path was relative to the working directory, and the bundle did not include the files at all. Resolving against the executable, adding the data explicitly, and asserting at startup is the whole fix, because a missing file that fails loudly takes a minute to diagnose and a missing file that fails quietly takes an afternoon.',
   },
   {
    'title': 'The tool that was reachable from the office network',
    'problem': "A colleague could open the internal tool's interface from another laptop by browsing to the developer's IP address, and could run every exposed function from the page.",
    'steps': [
     {
      'text': 'Check the host the server binds to. Binding to all interfaces makes the tool reachable from the network, which is not what a local tool means.',
      'code': "# reachable from anywhere on the network, with no authentication\neel.start('index.html', host='0.0.0.0', port=8000)\n\n# local only\neel.start('index.html', host='localhost', port=8000)",
     },
     {
      'text': 'Inventory the exposed functions and treat each one as a public endpoint, because from the network it is one.',
      'code': '# every exposed function is callable by anything that reaches the port\n@eel.expose\ndef delete_all():\n    ...',
     },
     {
      'text': 'Remove the dangerous ones, and validate the parameters of the ones that remain against an allow list rather than passing them through.',
      'code': "@eel.expose\ndef run_named(action):\n    allowed = {'import': do_import, 'export': do_export}\n    if action not in allowed:\n        raise ValueError('unknown action')\n    return allowed[action]()",
     },
     {
      'text': 'Confirm with a network check rather than by reading the code: from another machine, try the port and expect a refusal.',
      'code': '# from another machine\ncurl --max-time 3 http://<developer-ip>:8000/    # should fail to connect',
     },
    ],
    'final': 'The server was bound to every interface, so a local tool was a network service with no authentication. Localhost binding plus an allow list on the exposed functions is the minimum, and the check belongs on the network rather than in the code, because the code says localhost in one place and the binding says something else in another.',
   },
  ],
  'mistakes': [
   {
    'title': 'Exposing a function that takes a command or a path',
    'wrong': '@eel.expose\ndef run(command):\n    return subprocess.run(command, shell=True, capture_output=True).stdout',
    'right': "@eel.expose\ndef run_named(action):\n    allowed = {'import': do_import, 'export': do_export}\n    if action not in allowed:\n        raise ValueError('unknown action')\n    return allowed[action]()",
    'why': 'Every exposed function is an endpoint that any script reaching the page can call, and a parameter that becomes a shell command or a file path is a remote execution hole in a local tool. An allow list of named actions, with the arguments built on the Python side, is the pattern that keeps the API small enough to reason about.',
   },
   {
    'title': 'Reading a result straight after the call',
    'wrong': "const total = eel.add(2, 3);\ndocument.querySelector('#out').textContent = total;      // undefined",
    'right': "eel.add(2, 3)(function (total) {\n    document.querySelector('#out').textContent = total;\n});",
    'why': 'Calls across the bridge are asynchronous: the first pair of parentheses sends and returns a call object, and the result arrives later through the callback. Code that reads the value immediately gets something useless and no error, which is why the double call convention is the first thing to learn about Eel, and the first thing to look for when a button does nothing at all.',
   },
   {
    'title': 'Doing long work inside an exposed function',
    'wrong': "@eel.expose\ndef import_file(path):\n    for row in read_rows(path):        # two minutes\n        process(row)\n    return {'ok': True}",
    'right': "@eel.expose\ndef import_file(path):\n    thread = threading.Thread(target=work, args=(path,), daemon=True)\n    thread.start()\n    return {'started': True}\n\ndef work(path):\n    for i, row in enumerate(read_rows(path)):\n        process(row)\n        if i % 100 == 0:\n            eel.setProgress(i)",
    'why': "A long function blocks the server's thread, so every other call and every remaining file waits behind it and the interface freezes in pieces. Starting a thread and reporting progress back through an exposed JavaScript function keeps the window alive, and it gives you a place to put a cancel flag.",
   },
   {
    'title': 'Building paths from the working directory',
    'wrong': "eel.init('web')\nopen('data/template.html').read()",
    'right': "base = Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else Path(__file__).parent\neel.init(str(base / 'web'))\n(base / 'data' / 'template.html').read_text()",
    'why': 'A path relative to the working directory works from a terminal in the project folder and fails from a shortcut or a packaged executable, which is the difference between a demo and a tool someone else runs. Resolving against the executable is the fix, and bundling the files explicitly is the other half.',
   },
   {
    'title': 'Assuming a browser without checking',
    'wrong': "eel.start('index.html')      # default mode, whatever that opens",
    'right': "try:\n    eel.start('index.html', mode='chrome', size=(1000, 700))\nexcept (OSError, IOError):\n    eel.start('index.html', mode='edge', size=(1000, 700))",
    'why': 'Eel does not bundle a browser, so the app depends on Chrome or Edge being installed and findable. On a machine without it the window is blank or a tab opens in the default browser, and nothing in the Python log explains it. An explicit mode with a fallback makes the dependency visible and the failure actionable, instead of a window that shows nothing and a log that says nothing about why.',
   },
  ],
  'interview': [
   {
    'q': 'What is Eel, mechanically?',
    'a': 'A small local web server that serves a folder of static files, plus a browser window opened in application mode pointed at it, with a websocket bridge that makes Python functions callable from JavaScript and JavaScript functions callable from Python. There is no bundled browser and no build step, so the interface is ordinary HTML and the logic is ordinary Python, and neither side needs a framework to be useful, which is the whole argument for a tool this small and this quick to pick up when the alternative is a node toolchain and a bundler to configure.',
   },
   {
    'q': 'How does calling across the bridge work?',
    'a': 'From JavaScript, eel.func(args) sends the call and returns a call object; the second pair of parentheses attaches a callback for the result, which arrives later. From Python, eel.jsfunc(args) is fire and forget unless you await it. Arguments and return values are JSON, so they must be serialisable, which rules out dates and arbitrary objects, and makes a plain dict the natural shape for anything crossing the bridge, with the page doing the formatting.',
   },
   {
    'q': 'What happens to the interface during a slow Python function?',
    'a': "The server's thread is blocked, so other calls and pending file requests wait behind it and the interface freezes in pieces rather than all at once. The fix is to keep exposed functions small, run the work in a thread, and report progress by calling a JavaScript function from Python, which also gives you a natural place for a cancel flag and for a message when the work fails partway.",
   },
   {
    'q': 'What is the security model of an Eel app?',
    'a': 'There is effectively none by default. It is a web server with an API that runs Python functions, so every exposed function is an endpoint. Keep the server bound to localhost, never expose a function that turns a parameter into a shell command or a file path, and remember that a page which loads a remote script gives that script your whole API, which is the failure mode nobody plans for and everybody ships at least once.',
   },
   {
    'q': 'Why does an Eel app show a blank window on another machine?',
    'a': 'Usually because the browser it expects is not installed or not found, so nothing is pointed at the local server. Sometimes because the page 404s: a wrong file name, a folder served from the wrong path, or a packaged build that did not bundle the web folder. Starting from a terminal and opening the same address in a normal browser separates the two cases quickly, before any code changes, and it costs one browser tab.',
   },
   {
    'q': 'How do you package an Eel app?',
    'a': 'With PyInstaller, adding the web folder and any data files explicitly because PyInstaller only follows imports. Resolve runtime paths against sys._MEIPASS when frozen, start the app with an explicit browser mode and a fallback, and test the built artefact on a machine that has never had Python, because that is the only environment that proves the bundle is complete and the paths are right.',
   },
   {
    'q': 'How do you debug the front end?',
    'a': "With the browser's own devtools, either inside the app window or by pointing a normal browser at the local address while the app runs, which has the advantage of reloading on save. The websocket frames show the calls going out and the responses coming back, which is the fastest way to see a missing callback, since the request goes out and nothing comes back, which is unmistakable once you know to look for it.",
   },
   {
    'q': 'What breaks when the page loads a third party script?',
    'a': 'That script runs on your origin, so it can call every exposed Python function, including the ones you assumed were internal. A widget or an analytics snippet is a dependency with full access to your API. The options are to vendor the script, to run it in an iframe on another origin, or to not load it.',
   },
   {
    'q': 'Eel, Electron or Tauri?',
    'a': 'Eel when the team writes HTML and the users have a modern Chrome or Edge, and the download should stay small. Electron when the app must work on any machine and you can afford a hundred megabytes and a node toolchain. Tauri when you want a small binary and are willing to build with Rust. tkinter when there is no interface requirement beyond a form and a table.',
   },
   {
    'q': 'How would you test an Eel app?',
    'a': 'Test the Python functions directly as ordinary functions, since the bridge is only transport. Then test the front end in a browser against the running server, and add one end to end check that starts the app and confirms the window loads a known element. The bridge itself is worth one test: an exposed function called from a page returns the expected JSON.',
   },
  ],
  'practice': [
   {
    'task': 'Build a two page app: an index with a form, and a results view. Expose one Python function that takes the form values and returns a dict, and render the result with the callback convention.',
    'good': 'The form submits, the Python function is called once, the result renders without a reload, and a Python exception shows a message on the page rather than a silent failure. Break the function on purpose once to see what a failure looks like, because the silent version is what ships, and nobody can debug a failure they cannot see, least of all the person using the tool.',
   },
   {
    'task': 'Add a long import with progress: a thread in Python, progress reported through an exposed JavaScript function, and a cancel button that sets a flag the worker checks.',
    'good': 'The window stays responsive, the progress bar moves, cancel stops the work within a second, and no exposed function blocks the server thread, which is the property that makes the difference between a tool people trust and one they click twice, and it costs a thread, a flag and one exposed function that reports progress.',
   },
   {
    'task': 'Package the app with PyInstaller, including the web folder and one data file, and run the executable on a machine with no Python and no project folder.',
    'good': 'The window opens, the interface loads, the data file is found, and the build works from a shortcut as well as a terminal because every path resolves against the executable and the bundle carries what the app needs, which is the whole of the packaging problem in one sentence, and the reason a build that works on the build machine proves so little.',
   },
  ],
  'next': [
   [
    'Tkinter',
    'tkinter',
   ],
   [
    'OpenCV',
    'opencv',
   ],
   [
    'Turtle',
    'turtle',
   ],
  ],
 }


COMPANY = [
 {"title": "An internal operations tool shipped as a desktop app",
  "context": "A logistics team has a Python script that reconciles shipment manifests against a carrier API. Two people run it from a terminal today; the team wants a small desktop app so the shift supervisors can run it without help.",
  "flow": [
   "A supervisor opens the app and picks a manifest file",
   "The app calls a Python function that validates the file and shows the rejected rows",
   "A second call reconciles against the carrier API and reports progress as it goes",
   "The result is written next to the manifest and the path is shown in the window"],
  "failures": [
   {"what": "The app opened a white window on two of the six supervisor machines.",
    "why": "Eel was starting Chrome by default, and those machines had Edge only, so nothing pointed at the local server.",
    "fix": "Set the browser mode explicitly with a fallback to Edge, logged which mode was used at startup, and tested the packaged build on a machine from each group."},
   {"what": "The window froze for the length of the carrier API call and supervisors clicked the button again.",
    "why": "The reconciliation ran inside the exposed function on the server thread, and nothing disabled the button while it ran.",
    "fix": "Moved the work to a thread with progress reported through an exposed JavaScript function, and disabled the button until the completion callback arrived."},
   {"what": "A supervisor's app could not find its template file after an update.",
    "why": "The path was relative to the working directory, and the shortcut started in a different folder from the terminal.",
    "fix": "Resolved every path against the executable, added the data files to the PyInstaller build explicitly, and asserted the files exist at startup."},
  ],
  "question": "If this app has to run on a machine with no internet and no Chrome, what has to change?"},
 {"title": "A research group's data annotation tool",
  "context": "A research group needs to annotate several thousand text records with a controlled vocabulary. They already have a Python pipeline and want a keyboard driven interface, so they build an Eel app that runs locally and writes to a SQLite file.",
  "flow": [
   "The app loads the next unannotated record through an exposed Python function",
   "The annotator picks labels with keyboard shortcuts, which call Python to save",
   "A running count and a progress bar update from Python calls back into the page",
   "Exports run in a thread and write a CSV next to the database"],
  "failures": [
   {"what": "Two annotators ran the app at once and overwrote each other's labels.",
    "why": "Both instances opened the same SQLite file and the write path used last write wins, with no locking or ownership.",
    "fix": "Added a claim column with a conditional update, so a record could only be saved by the annotator who claimed it, and surfaced a conflict message in the interface."},
   {"what": "The interface lost a label when the annotator typed quickly.",
    "why": "Each keypress sent a call, the calls arrived out of order, and the last response overwrote the newer state on the page.",
    "fix": "Moved the state into Python as the single source of truth, made each save return the record it wrote, and ignored responses older than the current record id."},
   {"what": "The export blocked the window for a minute at the end of a session.",
    "why": "The CSV export ran inside an exposed function, blocking the server thread while the interface waited.",
    "fix": "Ran the export in a thread, reported progress, and showed the output path when the completion callback fired."},
  ],
  "question": "Where is the single source of truth for an annotation, and what happens if two windows disagree?"},
]

PROJECTS = [
 {"title": "A form to a result, through Python",
  "brief": "An index page with a form, one exposed Python function that validates and returns a dict, and a results view rendered from the callback.",
   "time": "",
  "stack": "eel.init, eel.expose, callbacks, JSON",
  "steps": ["Serve a web folder with an index page",
            "Expose a function that validates the form and returns a dict",
            "Call it from JavaScript with the callback convention",
            "Show a Python exception on the page rather than in the console"],
  "done": ["The form round trips without a reload",
           "Invalid input produces a visible message",
           "The Python function is the only place validation happens"],
  "learn": ""},
 {"title": "A threaded import with progress and cancel",
  "brief": "A long import that runs in a thread, reports progress through an exposed JavaScript function, and can be cancelled.",
  "time": "",
  "stack": "threading, eel.js calls, state flags",
  "steps": ["Start the work in a thread from the exposed function",
            "Report progress by calling a JavaScript function from Python",
            "Add a cancel button that sets a flag the worker checks",
            "Disable the start button until completion"],
  "done": ["The window stays responsive",
           "Progress moves and cancel stops the work",
           "No exposed function blocks the server thread"],
  "learn": ""},
 {"title": "A packaged build that runs anywhere",
  "brief": "Bundle the app with PyInstaller, including the web folder and a data file, and run it from a shortcut on a machine without Python.",
  "time": "",
  "stack": "PyInstaller, sys._MEIPASS, browser modes",
  "steps": ["Resolve all paths against the executable",
            "Add the web folder and data files to the build",
            "Start with an explicit browser mode and a fallback",
            "Test from a shortcut and from a terminal"],
  "done": ["The app opens on a machine with no Python",
           "The data file is found from either launch route",
           "The browser mode is logged at startup"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "system design", "debugging",
 "practical", "practical", "practical", "system design", "practical",
]

DIAGRAMS = {
 "concept": {
  "What Eel actually is: a local server and a browser window": {
   "svg": chain([
    {"t": "Python process", "s": "exposed functions", "f": "function raises, page waits forever"},
    {"t": "Local server", "s": "serves the web folder", "f": "wrong folder, 404, blank window"},
    {"t": "Websocket bridge", "s": "JSON in both directions", "f": "no callback attached, result dropped"},
    {"t": "Browser window", "s": "app mode, devtools", "f": "no Chrome installed, white window"},
   ]),
   "caption": "Four parts, and every Eel bug lives at one of the joins.",
   "steps": steps(
    ("Register functions", "what the page may call", "an exposed API", "decorator after start"),
    ("Serve files", "the web root", "index.html at the address", "folder path wrong, 404"),
    ("Bridge calls", "JSON over a websocket", "a call and a callback", "callback never attached"),
    ("Render", "the browser window", "a visible interface", "browser missing, blank window"),
   ),
  },
  "Asynchrony, and what a slow Python function does to the window": {
   "svg": chain([
    {"t": "Click", "s": "sends a call", "f": "double call convention ignored"},
    {"t": "Server thread", "s": "runs the function", "f": "long work blocks every call"},
    {"t": "Callback", "s": "result arrives later", "f": "read immediately, undefined"},
    {"t": "Render", "s": "the page updates", "f": "progress never reported"},
   ]),
   "caption": "The call is asynchronous in both directions, which is the feature and the trap.",
   "steps": steps(
    ("Send", "one call object", "a request on the bridge", "value read from the call object"),
    ("Run", "on the server thread", "a short function", "two minutes of work in the handler"),
    ("Return", "callback fires", "the result in the page", "exception swallowed, silence"),
    ("Update", "state to screen", "a rendered result", "no progress until the end"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What Eel actually is: a local server and a browser window": {
  "id": "iy2aKf9AAvc",
  "title": "Python Eel - Create and Package Desktop Apps | Modern GUIs with HTML and JavaScript",
  "channel": "Sourav Johar",
  "length": "12:01",
  "views": "103.1K",
  "why": "The clearest explanation of the model in the pool: a Python file, a web folder, and a window, built and then packaged. Seven years old and the API it shows is the one you still use.",
 },
 "Project layout and the startup sequence": {
  "id": "m0lAYam4y1A",
  "title": "Python Gui Eel | Introduction To Python Gui Using Eel, html, css & javascript | Part 1",
  "channel": "Total Technology Zonne",
  "length": "28:12",
  "views": "7.9K",
  "why": "A slow, complete setup from an empty folder, which is useful when the project layout is the thing confusing you. Small channel and a long video, so watch the first ten minutes rather than all of it.",
 },
 "Exposed functions: the bridge in both directions": {
  "id": "Bh8pYfwFjA0",
  "title": "How To Create Modern GUI In Python | Python Eel Tutorial",
  "channel": "All About Python",
  "length": "23:36",
  "views": "36.7K",
  "why": "Shows Python functions called from JavaScript and the reverse, which is the part most tutorials skip. It predates some current defaults, so check names against the docs as you follow.",
 },
 "Asynchrony, and what a slow Python function does to the window": {
  "id": "8eeUV1RHkmw",
  "title": "Eel for Python - Quick and Easy GUI!",
  "channel": "0612 TV w/ NERDfirst",
  "length": "19:09",
  "views": "35.2K",
  "why": "A measured walkthrough that shows the call and callback pattern in use, including what happens when a call is slow. Older, and the explanation of asynchrony still holds.",
 },
 "Security: it is a server, and it is on your machine": {
  "id": "cp_IwVltdOA",
  "title": "Python Eel desktop app tutorial | Great GUI apps using Python, HTML, CSS and JS",
  "channel": "lemonade in tech",
  "length": "12:25",
  "views": "36.4K",
  "why": "Builds a todo app end to end, which is the right size for seeing the whole shape. Honest gap: nothing in this pool covers the security model, so that material comes from thinking about it as a server.",
 },
 "Packaging with PyInstaller, and the paths that break": {
  "id": "pyeHO38C9CE",
  "title": "Python Eel Gui | How To Create & Package Python EEL Gui For Desktop APP | Python Eel To Exe: Part 3",
  "channel": "Total Technology Zonne",
  "length": "14:49",
  "views": "3.5K",
  "why": "The only video here dedicated to turning an Eel app into an executable, which is the step where most tools break. Low view count and worth it for the packaging flags alone.",
 },
 "Debugging: devtools, ports and the blank window": {
  "id": "8QfOMfB2hmE",
  "title": "Python Eel Tutorial - Website, Splash Screen, Real Time Code Editor",
  "channel": "Code Like A Pro",
  "length": "7:56",
  "views": "5.9K",
  "why": "Short, and it shows an app with more than one page and a splash screen, which is where port and load order problems appear. Use it for the shape rather than as a debugging guide.",
 },
 "Where Eel fits: against Electron, Tauri and tkinter": {
  "id": "ps3bobhls98",
  "title": "Python EEL Gui App | System Utility App Using Python, Html, Css, javascript | Part 2",
  "channel": "Total Technology Zonne",
  "length": "1:33:07",
  "views": "4.3K",
  "why": "A long build of a real utility, useful for seeing how much interface you get for the effort compared with a toolkit. Honest gap: no video in this pool compares the options, so the comparison here is written rather than watched.",
 },
}
