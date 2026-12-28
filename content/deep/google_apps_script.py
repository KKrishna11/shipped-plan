# -*- coding: utf-8 -*-
"""Deep page: Google Apps Script."""

from diagrams import chain, steps

PAGE = {
  'title': 'Google Apps Script',
  'standfirst': 'Apps Script is JavaScript that runs inside your Google account, with direct access to Sheets, Gmail, Drive and Calendar, and a six minute ceiling on every run. It is the fastest way to automate real office work and the easiest place to build something that quietly stops working.',
  'what': {
   'plain': 'Apps Script is a hosted JavaScript runtime attached to a Google account. A script can be bound to a document, so it travels with that Sheet or Form, or standalone, so it can be scheduled or published. Google handles hosting, auth, and the OAuth consent screen. The language is modern JavaScript on the V8 engine, plus a set of services: SpreadsheetApp, GmailApp, DriveApp, CalendarApp, UrlFetchApp for HTTP, PropertiesService for storage, LockService for concurrency, and triggers that run your function on an edit, on a schedule, or on a form submit.',
   'picture': "An ops team runs a stock sheet: a form writes rows, an onEdit trigger emails the warehouse, and a nightly trigger rebuilds a summary. It works for a year. Then the sheet reaches 40,000 rows, the nightly rebuild takes 11 minutes, Google kills it at 6, nothing is written, and the team assumes the summary is right because the cell has yesterday's numbers in it.",
   'aside': "Everything surprising about Apps Script comes from two facts: it runs on Google's servers with your permissions, and every execution is killed at six minutes. Quotas, locks, triggers and continuation exist because of those two facts.",
  },
  'why': {
   'problem': 'A huge amount of real operational work lives in a spreadsheet: approvals, stock, rota, invoicing, reporting. The person who can automate that sheet without a server, a deploy or a budget is the person who gets asked to build the internal tool, and Apps Script is the only tool that plugs straight into the file the work already lives in.',
   'before': "Before Apps Script, automating a spreadsheet meant a desktop macro, which only ran on one machine, or a server that had to authenticate to Google and be maintained. A hosted runtime with the account's own permissions removed both problems, which is why so many small companies run their operations on a Sheet plus a script.",
   'aside': "The trade is real. You get zero infrastructure and instant access to Google's data, and you accept quotas, a six minute execution limit, no real debugger in production, and a versioning story that has bitten every team at least once.",
  },
  'concepts': [
   {
    'name': "A script that runs on Google's servers, not yours",
    'body': "There is no server and no process you own. You paste JavaScript into an editor, press Run, and Google executes it with your account's permissions, in a sandbox, for at most six minutes. A bound script lives inside a Sheet, Doc or Form and can use the active document without being told which one it is; a standalone script has its own file, can be published as a web app or an add-on, and has to be given ids explicitly. The editor gives you autocomplete, logs via Logger.log or console.log, and executions you can inspect afterwards. Three consequences follow from the hosting model. First, your code runs as whoever authorised it, so a script shared with a colleague may run with your access to their files, which is why the consent screen matters. Second, nothing is cached between runs except what you write to PropertiesService, CacheService or a Sheet, so every execution starts cold. Third, because it is a hosted runtime, you cannot install a package: libraries are other Apps Script projects, added by their script id, and they arrive as code you did not review.",
    'code': "// bound script: the container is implied\nfunction addRow() {\n  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName('Orders');\n  sheet.appendRow([new Date(), 'manual entry', 1]);\n}\n\n// standalone script: say which file, every time\nfunction addRowToFile() {\n  const ss = SpreadsheetApp.openById('1y7Xk3Qz9LmNpRsTuVwXaBcDeFgHiJkLmNoPqRsT');\n  ss.getSheetByName('Orders').appendRow([new Date(), 'cron', 1]);\n}\n\n// logs, and the time zone trap behind every date bug\nfunction showContext() {\n  console.log('user: ' + Session.getActiveUser().getEmail());\n  console.log('tz: ' + Session.getScriptTimeZone());   // often not yours\n  console.log('now: ' + Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'yyyy-MM-dd HH:mm'));\n}\n\n// the error that means the run was killed, not that the code is wrong\n// Exception: Exceeded maximum execution time",
    'lang': 'js',
   },
   {
    'name': 'Triggers: simple, installable, and the ones that fire twice',
    'body': 'A trigger is Google calling a function for you. Simple triggers are built in and need no setup: onOpen, onEdit, onInstall, doGet, doPost. They run as the person who triggered them, cannot call most services that need authorisation, cannot send mail, and are limited to 30 seconds. Installable triggers are created in code or in the UI, run as the account that created them, can call anything that account can, and have the six minute limit. That difference is the single most common source of confusion: an onEdit that works when you press Run fails when a colleague edits the sheet, because the simple trigger has no permission to call UrlFetchApp. Triggers also multiply. Creating an installable onEdit inside a function that runs on every edit gives you two, then four, then eight, and the symptom is duplicate emails rather than an error. Every script that creates triggers should first delete its own, by function name, and every script that acts on an edit should be safe to run twice.',
    'code': "// installable trigger: runs as you, can call anything, six minutes\nfunction installTriggers() {\n  const ss = SpreadsheetApp.getActive();\n  ScriptApp.getProjectTriggers()\n    .filter(t => t.getHandlerFunction() === 'onRowEdit')\n    .forEach(t => ScriptApp.deleteTrigger(t));      // idempotent, every time\n\n  ScriptApp.newTrigger('onRowEdit').forSpreadsheet(ss).onEdit().create();\n  ScriptApp.newTrigger('nightly').timeBased().atHour(2).everyDays(1).create();\n}\n\n// the simple trigger: 30 seconds, no UrlFetchApp, no MailApp\nfunction onEdit(e) {\n  if (!e || e.range.getSheet().getName() !== 'Orders') return;\n  if (e.range.getColumn() !== 4) return;             // only column D\n  // MailApp.sendEmail('ops@example.com', 'row changed', 'row 4') fails here: simple triggers cannot send mail\n}\n\n// see what is actually installed before you debug anything else\nfunction listTriggers() {\n  ScriptApp.getProjectTriggers().forEach(t =>\n    console.log(t.getHandlerFunction() + ' ' + t.getEventType() + ' ' + t.getUniqueId()));\n}",
    'lang': 'js',
   },
   {
    'name': 'SpreadsheetApp: getValues, setValues, and the loop that takes four minutes',
    'body': "The Sheets service is a remote API, and every call to it is a network round trip of roughly 50 to 150 milliseconds. Reading one cell in a loop of 5,000 rows is therefore five hundred seconds of waiting, which is why so many scripts die at the six minute limit on data that a server could process in a second. The rule is to move data in blocks: getDataRange().getValues() returns a two dimensional array in one call, you do the work in memory, and setValues writes a block back in one call. A single getRange call inside a loop is the smell to look for. Two more traps are worth knowing. Ranges are one based in the API and zero based in the returned arrays, so range.getRow() is 1 for the first row and values[0] is that same row. And a script's writes are batched internally, so a setValue followed by a read of the same cell can return the old value until you call SpreadsheetApp.flush(), which is why a script can look correct and write nonsense.",
    'code': "// wrong: 5,000 rows, 5,000 round trips, killed at six minutes\nfor (let r = 2; r <= 5000; r++) {\n  const v = sheet.getRange(r, 3).getValue();\n  sheet.getRange(r, 4).setValue(v * 1.18);\n}\n\n// right: two calls, one read and one write\nconst range = sheet.getRange(2, 1, sheet.getLastRow() - 1, 4);\nconst values = range.getValues();              // 2D array, all at once\nfor (const row of values) { row[3] = row[2] * 1.18; }   // work in memory\nrange.setValues(values);                        // one write\n\n// appending a row is fine, once per row, not once per cell\nsheet.appendRow([new Date(), 'form', 2]);\n\n// reads see committed state, not your pending writes, until you flush\nsheet.getRange('A1').setValue('done');\nSpreadsheetApp.flush();\n\n// the errors that name these mistakes\n// Exception: The coordinates or dimensions of the range are invalid.\n// Exception: Exceeded maximum execution time",
    'lang': 'js',
   },
   {
    'name': 'Authorization and scopes: why the consent screen scares people',
    'body': 'A script asks for permissions the first time it touches a service, and the set of permissions is derived from the code unless you declare it in the manifest. That is why adding one line of UrlFetchApp turns a small consent into a screen that says the app can connect to an external service, and why a script that reads your mail asks for the mail scope. The manifest file appsscript.json lets you declare oauthScopes explicitly, which is how you keep a shared script from requesting more than it needs. There are three identities in play and they are easy to mix up: the account that authorises the script, the account the trigger runs as (the one that created the trigger), and the account using a deployed web app (which depends on the execute-as setting). Get them wrong and a working script fails for everyone except its author, with the message that starts Authorization is required. Two practical rules follow. Declare the narrowest scopes you can, because a script shared inside a company domain with broad scopes is a security review waiting to happen. And never hardcode an email or a file id in the code for a script that other people will run, because it will act on your file with your permissions.',
    'code': '// appsscript.json: the manifest is the contract with the consent screen\n{\n  "timeZone": "Asia/Kolkata",\n  "runtimeVersion": "V8",\n  "oauthScopes": [\n    "https://www.googleapis.com/auth/spreadsheets.currentonly",\n    "https://www.googleapis.com/auth/script.scriptapp",\n    "https://www.googleapis.com/auth/script.external_request"\n  ],\n  "webapp": { "executeAs": "USER_DEPLOYING", "access": "DOMAIN" }\n}\n\n// which identity is this run, and why a colleague sees "Authorization required"\nfunction whoAmI() {\n  console.log(\'active user: \' + Session.getActiveUser().getEmail());\n  console.log(\'effective user: \' + Session.getEffectiveUser().getEmail());\n}\n\n// the errors that name the identity problem\n// Exception: Authorization is required to perform that action.\n// Exception: You do not have permission to call UrlFetchApp.fetch',
    'lang': 'js',
   },
   {
    'name': 'UrlFetchApp: the API call that blocks, and the quota behind it',
    'body': "UrlFetchApp.fetch is the only way out of Google's sandbox, and it behaves like a synchronous HTTP client: it blocks, follows redirects by default, and throws on a non 2xx response unless you pass muteHttpExceptions. That default is the reason a failing integration looks like a broken script: a 401 from the API becomes an exception with a stack trace, and without muteHttpExceptions you never see the response body that says which credential is wrong. Pass it, read getResponseCode() and getContentText(), and log both. The quota matters more than the code. A consumer account gets roughly 20,000 UrlFetch calls a day and a Workspace account around 100,000, and a sync that loops one call per row will exhaust that in an afternoon with no error until it hits the wall. Batch where the API allows it, cache responses with CacheService, and treat 429 and 5xx as retryable with backoff rather than as fatal.",
    'code': "function fetchJson(url, options = {}) {\n  const res = UrlFetchApp.fetch(url, {\n    method: options.method || 'get',\n    contentType: 'application/json',\n    headers: { Authorization: 'Bearer ' + ScriptApp.getOAuthToken() },\n    payload: options.payload ? JSON.stringify(options.payload) : undefined,\n    muteHttpExceptions: true,       // see the body instead of an exception\n    followRedirects: false,\n  });\n  const code = res.getResponseCode();\n  if (code === 429 || code >= 500) throw new Error('retryable ' + code + ': ' + res.getContentText());\n  if (code >= 300) throw new Error('failed ' + code + ': ' + res.getContentText());\n  return JSON.parse(res.getContentText());\n}\n\n// the quota error, which is not your code's fault\n// Exception: Service invoked too many times for one day: urlfetch.\n// Exception: Service invoked too many times in a short time: urlfetch.\n\n// cache the expensive read instead of refetching it per row\nconst cache = CacheService.getScriptCache();\nlet data = cache.get('rates');\nif (!data) { data = JSON.stringify(fetchJson(RATES_URL)); cache.put('rates', data, 600); }",
    'lang': 'js',
   },
   {
    'name': 'Time limits, quotas, and finishing the work in chunks',
    'body': 'Six minutes is the wall, and it is not negotiable. A consumer account also gets about 90 minutes of total trigger runtime per day, a Workspace account about 6 hours, and those numbers are shared across every trigger in the account. So a job that needs to process 50,000 rows cannot be one execution, and a job that runs every five minutes with a two minute body is spending quota you may need later. The pattern that works is continuation: keep the work list and a cursor in PropertiesService, process as much as fits in a safe window (four to five minutes, not six), save the cursor, and schedule the next chunk. A time-driven trigger every five minutes then drains the queue across as many executions as it needs, and a run that dies loses at most one chunk. The same shape gives you resumability after a failure, progress you can show a human, and a way to run a big backfill without babysitting it. What it does not give you is parallelism: Apps Script runs your chunks one after another, so the total time is the sum, and that is usually fine for office work.',
    'code': "const PROPS = PropertiesService.getScriptProperties();\nconst BUDGET_MS = 4.5 * 60 * 1000;      // stop before Google stops you\n\nfunction drainQueue() {\n  const start = Date.now();\n  let cursor = Number(PROPS.getProperty('cursor') || 0);\n  const rows = SpreadsheetApp.getActive().getSheetByName('Queue').getDataRange().getValues();\n\n  for (let i = cursor; i < rows.length; i++) {\n    processRow(rows[i]);\n    if (Date.now() - start > BUDGET_MS) {\n      PROPS.setProperty('cursor', String(i + 1));\n      console.log('paused at ' + (i + 1) + ' of ' + rows.length);\n      return;\n    }\n  }\n  PROPS.setProperty('cursor', '0');\n  PROPS.setProperty('lastDone', new Date().toISOString());\n}\n\n// a trigger every five minutes finishes the job in as many runs as it takes\nfunction installDrain() {\n  ScriptApp.newTrigger('drainQueue').timeBased().everyMinutes(5).create();\n}",
    'lang': 'js',
   },
   {
    'name': 'Performance optimisation: spending the six minute budget on the right thing',
    'body': 'The instinct when a script is slow is to look for slow JavaScript, and the cost is almost never there. Every call into a Google service is a network round trip of roughly 50 to 150 milliseconds, so a script that reads 5,000 cells one at a time spends ten minutes waiting and a few milliseconds computing. That single fact orders every optimisation. Read in blocks with getDataRange().getValues(), compute in memory with plain arrays and objects, write back once with setValues on a range of the right shape. Batch HTTP calls with UrlFetchApp.fetchAll instead of a fetch per row. Cache anything that does not change within the run, and across runs with CacheService, which holds up to six hours and about 100 KB per key. Keep small state in PropertiesService rather than re-reading a sheet. Never call getActive or getSheetByName inside a loop, and never write a cell per iteration. Two further levers matter when the work is genuinely large. Write values rather than formulas, because a sheet full of volatile formulas recalculates on every write and the cost lands inside your six minutes. And move the compute out: Apps Script is a scheduler and an integration layer, so a heavy transformation belongs in BigQuery or a Cloud Run job that the script triggers and polls, not in a loop that dies at minute six. The mistake it prevents is the script that was optimised in the wrong place, rewritten three times, and still timed out because it was making 5,000 round trips. The listing is the same job before and after, with fetchAll and a cache in the second version.',
    'code': "// BEFORE: one round trip per row. 5,000 rows is roughly ten minutes of waiting.\nfunction slowReport() {\n  const sheet = SpreadsheetApp.getActive().getSheetByName('Orders');\n  const last = sheet.getLastRow();\n  for (let r = 2; r <= last; r++) {\n    const id = sheet.getRange(r, 1).getValue();          // a round trip\n    const cents = sheet.getRange(r, 3).getValue();        // another\n    sheet.getRange(r, 6).setValue(cents / 100);           // and another\n  }\n}\n\n// AFTER: two round trips for the whole sheet, and one for the API\nfunction fastReport() {\n  console.time('report');\n  const sheet = SpreadsheetApp.getActive().getSheetByName('Orders');\n  const values = sheet.getDataRange().getValues();        // one read\n  const [header, ...rows] = values;\n  const idCol = header.indexOf('order_id');\n  const centsCol = header.indexOf('cents');\n\n  const ids = rows.map(r => r[idCol]);\n  const cache = CacheService.getScriptCache();\n  const cached = cache.getAll(ids);                       // one lookup, many keys\n  const missing = ids.filter(id => !(id in cached));\n\n  const fetched = missing.length\n    ? UrlFetchApp.fetchAll(missing.map(id => ({\n        url: 'https://api.example.com/orders/' + encodeURIComponent(id),\n        muteHttpExceptions: true,\n      })))\n    : [];\n\n  const status = {};\n  missing.forEach((id, i) => {\n    const code = fetched[i].getResponseCode();\n    status[id] = code === 200 ? JSON.parse(fetched[i].getContentText()).status : 'unknown';\n  });\n  cache.putAll(status, 600);\n\n  const out = rows.map((r, i) => [r[centsCol] / 100, status[ids[i]] || cached[ids[i]] || '']);\n  sheet.getRange(2, 7, out.length, 2).setValues(out);      // one write\n  console.timeEnd('report');\n}\n\n// what the numbers look like on 5,000 rows:\n// slowReport: 5,000 reads + 5,000 writes at ~60 ms each  -> exceeds the six minute limit\n// fastReport: 1 read, 1 fetchAll, 1 write                   -> single digit seconds",
    'lang': 'js',
   },
   {
    'name': 'LockService and the two triggers that ran at once',
    'body': 'Apps Script will happily run two executions of the same function at the same time, and they will read the same sheet, compute the same answer, and both write it. That is how a stock counter goes negative, how one form submission produces two emails, and how an append only log ends up with a duplicate row. LockService is the fix: getScriptLock takes a lock shared by every execution of the script, tryLock returns false instead of waiting, and waitLock blocks for up to the number of milliseconds you give it before throwing. The pattern is to take the lock around the read, decide and write section, keep it short, and release it in a finally block so a thrown error does not leave the lock held until the execution ends. A lock is not a queue: the second execution waits or gives up, so if you need every call to be processed, write the request to a sheet or a property first and let a single drainer do the work. Pair the lock with an idempotency key in PropertiesService when the same event can arrive twice, because a lock prevents simultaneous writes and does nothing about repeats.',
    'code': "function onFormSubmitSafe(e) {\n  const lock = LockService.getScriptLock();\n  try {\n    lock.waitLock(30000);                 // wait up to 30 seconds\n  } catch (err) {\n    console.log('busy, dropping this run');   // or enqueue it instead\n    return;\n  }\n  try {\n    const key = 'seen:' + e.range.getRow();\n    if (PropertiesService.getScriptProperties().getProperty(key)) return;  // already done\n    doTheWork(e);\n    PropertiesService.getScriptProperties().setProperty(key, '1');\n  } finally {\n    lock.releaseLock();                   // always, even on error\n  }\n}\n\n// the shape of the bug this prevents\n// 09:00:00 execution A reads stock = 1\n// 09:00:00 execution B reads stock = 1\n// 09:00:01 A writes 0, B writes 0   -> two items sold, one left",
    'lang': 'js',
   },
   {
    'name': 'Deploying: web apps, versions, and the URL that never updated',
    'body': 'A web app has two URLs and they are not the same thing. The /dev URL runs the code you are editing and only works for accounts with edit access. The /exec URL runs a deployed version, which is a frozen snapshot, so editing the code changes nothing for anyone using /exec until you create a new version and point the deployment at it. That is the single most common deployment bug in Apps Script: the script is fixed, the developer tests /dev, and every user still gets the old behaviour because the deployment is pinned to version 3. Deployments also carry two settings that decide who it acts as and who can reach it: execute as me (the deployer) or as the user accessing the app, and access restricted to yourself, your domain, or anyone. For anything with a secret in it, execute as me plus domain access is the usual choice, because the code holds a credential the visitor must not have. Keep the project in git with clasp, so appsscript.json, the code and the deployment version are reviewable like any other code.',
    'code': '# clasp: the same project, in a repo, in your editor\n// npm install -g @google/clasp\n// clasp login\n// clasp clone 1y7Xk3Qz9LmNpRsTuVwXaBcDeFgHiJkLmNoPqRsT --root ./apps-script\n// cd apps-script && git init && git add . && git commit -m "initial"\n// clasp push            local -> Google\n// clasp pull            Google -> local, when someone edited in the browser\n// clasp deploy --description "v1.4 approval flow"\n\n// a web app endpoint: doGet is the entry point for a GET\nfunction doGet(e) {\n  const action = e.parameter.action || \'home\';\n  const out = HtmlService.createTemplateFromFile(\'index\').evaluate();\n  return out.setTitle(\'Approvals\').setXFrameOptionsMode(HtmlService.XFrameOptionsMode.ALLOWALL);\n}\n\n// the mistake, in one line: /exec serves the last deployed version, not your editor\n// https://script.google.com/macros/s/AKfycbzQ4mR8tV2wX9yZ/exec   <- deployed, frozen\n// https://script.google.com/macros/s/AKfycbzQ4mR8tV2wX9yZ/dev    <- your edits, only you',
    'lang': 'js',
   },
  ],
  'worked': [
   {
    'title': 'The report that hit the six minute wall',
    'problem': "A monthly summary reads 22,000 order rows, computes totals per customer, and writes them to a second sheet. It used to take two minutes. Now it dies with Exceeded maximum execution time and the summary sheet keeps last month's numbers, which nobody notices for a week.",
    'steps': [
     {
      'text': 'Confirm where the time goes before changing anything: log the elapsed time around the read, the compute and the write.',
      'code': "const t0 = Date.now();\nconst values = sheet.getDataRange().getValues();\nconsole.log('read ms ' + (Date.now() - t0) + ' rows ' + values.length);",
      'lang': 'js',
     },
     {
      'text': 'Find the per cell calls, which are the usual cause: a getRange or getValue inside a loop is one network round trip per iteration.',
      'code': 'for (let r = 2; r <= last; r++) {\n  const total = sheet.getRange(r, 3).getValue() * sheet.getRange(r, 4).getValue();\n  sheet.getRange(r, 5).setValue(total);      // 2 calls per row, 44,000 calls\n}',
      'lang': 'js',
     },
     {
      'text': 'Move the whole job into memory: one read, compute in a Map, one write.',
      'code': 'const rows = sheet.getDataRange().getValues().slice(1);\nconst totals = new Map();\nfor (const [date, customer, qty, price] of rows) {\n  totals.set(customer, (totals.get(customer) || 0) + qty * price);\n}\nconst out = [...totals].map(([customer, total]) => [customer, total]);\noutSheet.getRange(2, 1, out.length, 2).setValues(out);',
      'lang': 'js',
     },
     {
      'text': 'When the data outgrows one execution, chunk it with a cursor in Script Properties and a trigger that continues.',
      'code': "const PROPS = PropertiesService.getScriptProperties();\nfunction summaryChunk() {\n  const start = Date.now();\n  let cursor = Number(PROPS.getProperty('summaryCursor') || 1);\n  const last = sheet.getLastRow();\n  while (cursor <= last && Date.now() - start < 4.5 * 60 * 1000) {\n    accumulate(sheet.getRange(cursor, 1, 500, 4).getValues());   // 500 at a time\n    cursor += 500;\n    PROPS.setProperty('summaryCursor', String(cursor));\n  }\n  if (cursor > last) { writeTotals(); PROPS.setProperty('summaryCursor', '1'); }\n}",
      'lang': 'js',
     },
     {
      'text': 'Verify with the numbers that failed: wall clock per chunk, and a row count that matches the source.',
      'code': '// before: 11m 40s in one run, killed at 6m, 0 rows written\n// after:  3 chunks of 2m 10s, 4m 50s and 1m 05s, 22,000 rows read, 1,842 totals written\n// assertion worth keeping: total rows read === count of source rows',
      'lang': 'js',
     },
    ],
    'final': 'A timeout diagnosed by measurement, the round trips removed, and the work chunked so no single execution has to finish it.',
   },
   {
    'title': 'The approval email that went out twice',
    'problem': 'A manager approves a row by typing APPROVED in a column. An onEdit trigger emails the requester. Some requests get two emails, a few get three, and the only pattern is that it happens on busy mornings.',
    'steps': [
     {
      'text': 'List the triggers first. Duplicate installable triggers are the usual answer, and they are invisible in the editor.',
      'code': 'ScriptApp.getProjectTriggers().forEach(t =>\n  console.log(t.getHandlerFunction(), t.getEventType(), t.getUniqueId()));\n// onRowEdit ON_EDIT 1234...\n// onRowEdit ON_EDIT 9876...   <- two of them',
      'lang': 'js',
     },
     {
      'text': 'Make the installer idempotent, so running setup twice cannot double the triggers.',
      'code': "function installTriggers() {\n  ScriptApp.getProjectTriggers()\n    .filter(t => t.getHandlerFunction() === 'onRowEdit')\n    .forEach(t => ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('onRowEdit').forSpreadsheet(SpreadsheetApp.getActive()).onEdit().create();\n}",
      'lang': 'js',
     },
     {
      'text': 'Make the handler itself safe to run twice, because two edits in the same second can still overlap.',
      'code': "function onRowEdit(e) {\n  const lock = LockService.getScriptLock();\n  if (!lock.tryLock(20000)) return;\n  try {\n    const row = e.range.getRow();\n    const key = 'notified:' + row + ':' + e.value;\n    const props = PropertiesService.getScriptProperties();\n    if (props.getProperty(key)) return;              // already handled\n    GmailApp.sendEmail(requesterFor(row), 'Approved', bodyFor(row));\n    props.setProperty(key, new Date().toISOString());\n  } finally { lock.releaseLock(); }\n}",
      'lang': 'js',
     },
     {
      'text': 'Clean the properties up, or the store grows forever and the script slows down.',
      'code': "function pruneKeys() {\n  const props = PropertiesService.getScriptProperties();\n  const all = props.getProperties();\n  Object.keys(all).filter(k => k.startsWith('notified:')).slice(0, 500)\n    .forEach(k => props.deleteProperty(k));     // oldest first, by key order\n}",
      'lang': 'js',
     },
     {
      'text': 'Prove it: count sends against approvals over a week, and force a double edit in a test sheet.',
      'code': '// before: 41 approvals, 63 emails\n// after:  41 approvals, 41 emails, including a test that writes APPROVED twice in one second',
      'lang': 'js',
     },
    ],
    'final': 'Duplicate triggers found and made impossible to create twice, the handler made idempotent under a lock, and the count of emails matched to the count of approvals.',
   },
   {
    'title': 'The sync that stopped at 10am every day',
    'problem': 'A script pulls prices from a supplier API for 3,000 SKUs every hour. By mid morning it fails with Service invoked too many times for one day: urlfetch, and it stays broken until midnight. The error in the log says nothing about which call hit the limit.',
    'steps': [
     {
      'text': 'Count the calls the job actually makes, which is almost never the number you assumed.',
      'code': "// one call per SKU, 3,000 SKUs, hourly = 72,000 calls a day\nfor (const sku of skus) { const p = fetchJson(API + '/price/' + sku); row.price = p.price; }\n// consumer quota is about 20,000 a day: this job exhausts it by 10am",
      'lang': 'js',
     },
     {
      'text': 'Use the batch endpoint the API already has, and send the list in one request.',
      'code': "function pricesFor(skus) {\n  const res = UrlFetchApp.fetch(API + '/prices', {\n    method: 'post', contentType: 'application/json',\n    payload: JSON.stringify({ skus: skus.slice(0, 500) }),   // the API's own limit\n    muteHttpExceptions: true,\n  });\n  if (res.getResponseCode() !== 200) throw new Error(res.getContentText());\n  return JSON.parse(res.getContentText());\n}",
      'lang': 'js',
     },
     {
      'text': 'Cut the frequency to what the data needs, and cache between runs.',
      'code': "// hourly was a guess; prices change daily\nScriptApp.newTrigger('syncPrices').timeBased().atHour(6).everyDays(1).create();\n\nconst cache = CacheService.getScriptCache();\nif (!cache.get('prices')) cache.put('prices', JSON.stringify(pricesFor(skus)), 21600);",
      'lang': 'js',
     },
     {
      'text': 'Make failures visible instead of silent: log the response code and body, and alert on the count of failed SKUs.',
      'code': "const failed = [];\nfor (const batch of chunk(skus, 500)) {\n  try { apply(pricesFor(batch)); }\n  catch (err) { failed.push(...batch); console.log('batch failed: ' + err.message); }\n}\nif (failed.length) MailApp.sendEmail(OPS, 'price sync incomplete', failed.length + ' SKUs');",
      'lang': 'js',
     },
     {
      'text': 'Verify with the quota that was the limit: calls per day, and the time the job finishes.',
      'code': '// before: 72,000 calls/day, dead by 10:05\n// after:  6 calls/day (6 batches of 500), done in 40 seconds, 0 quota errors in 30 days',
      'lang': 'js',
     },
    ],
    'final': 'The quota read as a budget rather than an error, the call count cut by two orders of magnitude, and failures that now announce themselves.',
   },
   {
    'title': 'The web app nobody could update',
    'problem': 'A leave request form is a deployed web app. A bug in the date handling is fixed, the developer tests it, and users still see the old behaviour a week later. Reloading the page changes nothing, and the developer starts to doubt the fix.',
    'steps': [
     {
      'text': 'Check which URL the users are on. The /exec URL serves a deployed version, not the editor.',
      'code': '// developer tests this: always current, only works for editors\nhttps://script.google.com/macros/s/AKfy.../dev\n// users open this: frozen at the deployed version\nhttps://script.google.com/macros/s/AKfy.../exec',
      'lang': 'js',
     },
     {
      'text': 'Look at the deployment and its version, which the editor never shows you.',
      'code': '// in the editor: Deploy > Manage deployments\n// Version 7  |  Web app  |  Execute as: Me  |  Access: Anyone in domain\n// the code on screen is version 9: the deployment is two versions behind',
      'lang': 'js',
     },
     {
      'text': 'Deploy a new version and point the existing deployment at it, which keeps the same URL.',
      'code': '# with clasp, this is one command and it is reviewable in git\nclasp push\nclasp deploy --deploymentId AKfy... --description "fix date parsing"\n\n// or in the UI: Deploy > Manage deployments > pencil > Version: new version > Deploy',
      'lang': 'bash',
     },
     {
      'text': 'Make the version visible in the app, so nobody has to guess which code is live.',
      'code': "function doGet() {\n  const t = HtmlService.createTemplateFromFile('index');\n  t.version = PropertiesService.getScriptProperties().getProperty('deployedVersion') || 'dev';\n  return t.evaluate();\n}\n// and set it as the last step of the deploy, from a script or by hand",
      'lang': 'js',
     },
     {
      'text': "Verify from a normal account, not the developer's, on the /exec URL.",
      'code': '// before: users on version 7, fix in version 9\n// after:  users on version 10, page footer shows v10, bug gone for a non-editor account',
      'lang': 'js',
     },
    ],
    'final': 'A deployment read as a pinned version rather than a folder, the URL kept and the version moved, and the live version made visible to the people using it.',
   },
  ],
  'mistakes': [
   {
    'title': 'Calling the Sheets API once per cell',
    'wrong': 'for (let r = 2; r <= sheet.getLastRow(); r++) {\n  sheet.getRange(r, 5).setValue(sheet.getRange(r, 3).getValue() * 2);\n}',
    'right': 'const range = sheet.getRange(2, 1, sheet.getLastRow() - 1, 5);\nconst values = range.getValues();\nfor (const row of values) row[4] = row[2] * 2;\nrange.setValues(values);',
    'why': 'Every getRange or setValue is a network round trip of roughly 100 milliseconds, so a loop over 5,000 rows takes fifteen minutes and dies at the six minute limit. The script looks correct and simply never finishes on real data. You find it as a timeout with no error in your own code, or as a run that gets slower every month as the sheet grows. Read a block into a two dimensional array, work in memory, write a block back, and count the number of Sheets calls in any function that touches more than a hundred rows.',
   },
   {
    'title': 'Using a simple trigger for work that needs permission',
    'wrong': "function onEdit(e) {\n  MailApp.sendEmail('ops@example.com', 'row changed', e.value);   // fails for colleagues\n}",
    'right': "function installTriggers() {\n  ScriptApp.newTrigger('onRowEdit').forSpreadsheet(SpreadsheetApp.getActive()).onEdit().create();\n}\nfunction onRowEdit(e) { MailApp.sendEmail('ops@example.com', 'row changed', e.value); }",
    'why': "Simple triggers run as the person who made the edit, with no authorisation of their own, so any call to Mail, UrlFetch or another user's file throws and the work silently does not happen. It works when you press Run in the editor, which is exactly why it ships broken. You find it as a feature that works for the author and for nobody else. Use an installable trigger created by a setup function, or tell users to authorise, and test the flow from a second account before calling it done.",
   },
   {
    'title': 'Reading, deciding and writing without a lock',
    'wrong': "function onFormSubmit(e) {\n  const left = Number(sheet.getRange('B2').getValue());\n  sheet.getRange('B2').setValue(left - 1);        // two submits, one decrement\n}",
    'right': "function onFormSubmit(e) {\n  const lock = LockService.getScriptLock();\n  if (!lock.tryLock(30000)) return;\n  try { const left = Number(sheet.getRange('B2').getValue()); sheet.getRange('B2').setValue(left - 1); }\n  finally { lock.releaseLock(); }\n}",
    'why': 'Apps Script runs executions concurrently, so two submits in the same second both read the same value and both write the same result: one decrement for two orders. Nothing throws, and the sheet slowly drifts away from reality. You find it as stock that goes negative, counters that do not add up, or duplicate rows on a busy morning. Wrap the read, decide and write in a script lock with a timeout, release it in finally, and add an idempotency key when the same event can arrive twice.',
   },
   {
    'title': 'Hardcoding ids, emails and secrets in a shared script',
    'wrong': "const SHEET_ID = '1AbC...';\nconst OPS_EMAIL = 'priya@example.com';\nconst API_KEY = 'sk_live_...';",
    'right': "const props = PropertiesService.getScriptProperties();\nconst SHEET_ID = props.getProperty('SHEET_ID');\nconst API_KEY = props.getProperty('API_KEY');",
    'why': "A constant in the code is visible to anyone with edit access, survives into every copy of the file, and points at one person's spreadsheet when a colleague runs it. The API key is the worst case: it is a credential in a document that gets shared. You find it in a security review, or when the script stops for everyone the day the owner leaves. Keep ids and recipients in Script Properties, keep credentials in Properties or an OAuth token from ScriptApp, and give each environment its own property values.",
   },
   {
    'title': 'Trusting UrlFetchApp without reading the response',
    'wrong': 'const res = UrlFetchApp.fetch(url);\nconst data = JSON.parse(res.getContentText());   // a 401 body is not JSON',
    'right': "const res = UrlFetchApp.fetch(url, { muteHttpExceptions: true });\nif (res.getResponseCode() !== 200) throw new Error(res.getCode() + ': ' + res.getContentText());\nconst data = JSON.parse(res.getContentText());",
    'why': 'By default a non 2xx response throws, and the message carries the code but not the body, which is where the API explains what is wrong. Worse, a script that catches everything and carries on writes empty values that look like real data. You find it as a sync that stops updating and reports success. Set muteHttpExceptions, check the code explicitly, log the body, and treat 429 and 5xx as retryable with backoff rather than as a permanent failure.',
   },
  ],
  'interview': [
   {
    'q': 'What is the difference between a bound and a standalone Apps Script?',
    'a': 'A bound script lives inside a Sheet, Doc or Form and can use the active container without being told which file it is, and it is deleted with the file. A standalone script lives in Drive, has no container, and must be given ids explicitly. Standalone scripts are the right choice for something that serves several files, runs on a schedule across a workspace, or is published as a web app or add-on.',
   },
   {
    'q': 'Simple trigger or installable trigger?',
    'a': 'Simple triggers are built in, need no setup, run as the user who triggered them, cannot call most authorised services, and stop at 30 seconds. Installable triggers are created in code or the UI, run as the account that created them, can call anything that account can, and get six minutes. So anything that sends mail, calls an API or writes to another file needs an installable trigger, and the giveaway is a feature that works for its author and fails for everyone else.',
   },
   {
    'q': 'A script fails with Exceeded maximum execution time. How do you fix it?',
    'a': 'Find the round trips first: a getRange or setValue inside a loop is the usual cause, and reading the whole range with getValues and writing once with setValues usually removes the problem. If the work genuinely exceeds six minutes, chunk it: keep a cursor in Script Properties, process for four to five minutes, save the cursor, and let a time-driven trigger continue. That also makes the job resumable and gives you progress to report.',
   },
   {
    'q': 'How do you read and write 20,000 rows efficiently?',
    'a': 'In blocks. getDataRange().getValues() returns one two dimensional array, you transform it in memory, and setValues writes it back in a single call. Two calls instead of 40,000. If it is still too big for one execution, read in windows of a few thousand rows with getRange(row, col, numRows, numCols) and continue with a cursor.',
   },
   {
    'q': 'What does LockService protect, and what does it not do?',
    'a': 'It serialises executions so a read, decide and write block cannot interleave with another run of the same script. It does not queue work: a second execution waits or gives up, so anything that must not be lost should be written to a sheet or property and drained later. It also does nothing about the same event arriving twice, which needs an idempotency key.',
   },
   {
    'q': 'How would you run a job that needs an hour of work in a runtime with a six minute limit?',
    'a': 'As a sequence of chunks with state outside the execution: a work list and a cursor in Script Properties, a chunk size that fits a four to five minute budget, and a time-driven trigger every few minutes that picks up where the last run stopped. The job becomes resumable, survives a failure without losing progress, and can report a percentage. The cost is that it is serial, so the total wall clock is the sum of the chunks.',
   },
   {
    'q': 'Why does a colleague see Authorization is required when they run your script?',
    'a': 'Because the authorisation belongs to an account, not to the file. If the code runs under a simple trigger it runs as the colleague, who has not granted the scopes; if it runs under an installable trigger it runs as the account that created the trigger, which may not have access to the file. Check Session.getActiveUser() against getEffectiveUser(), and either create the trigger per user or deploy the app to execute as the deployer.',
   },
   {
    'q': 'Where do you keep configuration and secrets?',
    'a': 'Script Properties for ids, recipients and flags, and for a secret either Properties or an OAuth token from ScriptApp rather than a key in the code. Properties are per script, per user or per document, are capped at 9KB per value and around 500KB in total, and are readable by anyone with edit access, so a secret belongs in a project whose editors are trusted, with the web app executing as the deployer.',
   },
   {
    'q': 'Which quotas actually bite in production?',
    'a': 'Script runtime at six minutes per execution, total trigger runtime per day, UrlFetch calls per day, email recipients per day, and simultaneous executions. The UrlFetch and trigger runtime quotas are the two that fail quietly, because the code is correct and the account is simply out of budget. I check the quotas page for current numbers, budget calls per run, and alert when a run uses more than a fraction of the daily allowance.',
   },
   {
    'q': 'Design a leave approval system on Sheets and Apps Script for 200 employees.',
    'a': "A form writes requests to a Requests sheet with a status column, an installable onFormSubmit trigger takes a lock, checks an idempotency key, and emails the approver with a link to a web app. The web app runs as the deployer, checks the approver's identity against a directory sheet, and updates the status through a function that takes the lock and writes once. A nightly trigger rebuilds the balances sheet in chunks with a cursor. Quotas are budgeted: one email per request, no per row API calls, and a deployment version that is updated with each release.",
   },
  ],
  'practice': [
   {
    'task': 'Build a sheet function that processes 10,000 rows, measure it with per cell calls, then rewrite it with getValues and setValues and report both times.',
    'good': 'Two timings from the execution log, a call count before and after, and a note on when the block version would still time out. A good answer says what it would do at 100,000 rows, which is chunking with a cursor.',
   },
   {
    'task': 'Write an installable onEdit trigger that emails a recipient once per row, and prove it sends one email when the same cell is edited twice in a second.',
    'good': 'An idempotent trigger installer, a lock around the send, a key in Script Properties, and a count of emails equal to the count of approvals. A good answer also prunes the property keys so the store does not grow forever.',
   },
   {
    'task': 'Publish a web app that shows a sheet as a table, then change the code and prove the /exec URL serves the new version without changing its URL.',
    'good': 'A new version deployed to the same deployment id, the /exec URL unchanged, the version visible in the page, and a test from a non-editor account. A good answer explains why the /dev URL hid the problem.',
   },
  ],
  'next': [
   [
    'Apps Script documentation',
    'https://developers.google.com/apps-script',
   ],
   [
    'Quotas and limitations',
    'https://developers.google.com/apps-script/guides/services/quotas',
   ],
   [
    'Triggers and events',
    'https://developers.google.com/apps-script/guides/triggers',
   ],
   [
    'clasp, the command line tool',
    'https://github.com/google/clasp',
   ],
  ],
 }


COMPANY = [
 {
  "title": "An ops team running stock and approvals on a Sheet",
  "context": "A 40 person distributor runs its warehouse on one spreadsheet: a form writes stock movements, an onEdit trigger emails the warehouse when a line is approved, and a nightly trigger rebuilds a summary for the owner. Two people maintain the script, neither is a developer, and the whole system costs nothing per month. This is the most common Apps Script deployment in the world, and its failure modes are all about limits rather than bugs.",
  "flow": [
   {"step": "Form to sheet: the submit event is the only entry point for stock movements",
    "code": r"""function onFormSubmit(e) {
  const row = e.values;                       // [timestamp, sku, qty, note]
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(20000)) { queueForLater(row); return; }
  try { applyMovement(row); } finally { lock.releaseLock(); }
}"""},
   {"step": "Approval: an installable onEdit watches one column and sends one email",
    "code": r"""function onRowEdit(e) {
  if (e.range.getColumn() !== 6) return;      // status column only
  const key = 'sent:' + e.range.getRow();
  const props = PropertiesService.getScriptProperties();
  if (props.getProperty(key)) return;
  MailApp.sendEmail(warehouse(), 'Approved: ' + e.range.getRow(), body(e));
  props.setProperty(key, '1');
}"""},
   {"step": "Nightly rebuild: one read, compute in memory, one write",
    "code": r"""const values = src.getDataRange().getValues().slice(1);
const totals = new Map();
for (const r of values) totals.set(r[1], (totals.get(r[1]) || 0) + Number(r[2]));
out.getRange(2, 1, totals.size, 2).setValues([...totals]);"""},
   {"step": "When the sheet outgrows six minutes, chunk it with a cursor",
    "code": r"""let cursor = Number(PROPS.getProperty('cursor') || 1);
const start = Date.now();
while (cursor < last && Date.now() - start < 4.5 * 60 * 1000) { process(cursor); cursor += 500; }
PROPS.setProperty('cursor', String(cursor));"""},
   {"step": "Keep it in git with clasp so a change can be reviewed and rolled back",
    "code": r"""clasp clone <script-id> --root apps-script
cd apps-script && git add . && git commit -m "chunked nightly rebuild"
clasp push && clasp deploy --description "v12"""},
  ],
  "failures": [
   {"what": "The nightly summary silently stops updating and the team reads last week's numbers",
    "why": "The rebuild grew past six minutes as the sheet grew, so every run was killed before it wrote anything. There was no error surface: the trigger just did not produce a result, and the old values stayed in the cells.",
    "fix": "Chunk the work with a cursor in Script Properties, write a lastRun timestamp that the sheet displays, and alert when it is older than a day. A job that fails silently is worse than one that fails loudly."},
   {"what": "Some approvals send two emails and some send none",
    "why": "The installer had been run twice, so two installable onEdit triggers were attached to the same function, and the handler had no idempotency key. Two triggers meant two sends, and a lock timeout meant a third request was dropped.",
    "fix": "Make the installer delete its own triggers by handler name before creating one, take a script lock in the handler, and record a key per row so a repeat returns early instead of sending again."},
   {"what": "The price sync dies every morning with a quota error and recovers at midnight",
    "why": "The sync made one UrlFetch call per SKU, which is tens of thousands a day against a daily allowance in the low tens of thousands. Nothing in the code counted calls, so the only signal was the failure.",
    "fix": "Use the API's batch endpoint, cut the schedule to what the data needs, cache responses in CacheService, and log the call count per run so the budget is visible before it runs out."},
  ],
  "question": "The team says the sheet is wrong but cannot say when it went wrong. What would you have built on day one so that answer takes one minute, and what do you build now that it has happened?",
 },
 {
  "title": "An agency reporting pipeline across 40 client sheets",
  "context": "A marketing agency keeps one Google Sheet per client, each with a tab of daily spend and one of conversions. A single standalone script runs every morning, walks all 40 files, pulls campaign metrics from two ad APIs, writes yesterday's numbers into each sheet, and posts a summary into a shared document. It is the agency's product, and the client sees the sheet rather than a dashboard.",
  "flow": [
   {"step": "A registry sheet lists the client files, so adding a client is a row, not a code change",
    "code": r"""// Registry tab: client | sheet_id | api_account | active
const registry = SpreadsheetApp.openById(REGISTRY_ID).getSheetByName('Clients').getDataRange().getValues();
const active = registry.slice(1).filter(r => r[3] === true);"""},
   {"step": "One batched API call per account, cached, with the response code checked",
    "code": r"""const res = UrlFetchApp.fetch(endpoint, { muteHttpExceptions: true, headers: authHeader() });
if (res.getResponseCode() === 429) { Utilities.sleep(30000); return retry(endpoint); }
if (res.getResponseCode() !== 200) throw new Error(res.getContentText());"""},
   {"step": "Write per client in one block, and record a run row for each",
    "code": r"""target.getRange(2, 1, rows.length, 4).setValues(rows);
runs.appendRow([new Date(), client, rows.length, 'ok']);"""},
   {"step": "Chunk across clients so a slow morning does not lose the whole run",
    "code": r"""let i = Number(PROPS.getProperty('clientIndex') || 0);
const start = Date.now();
for (; i < active.length; i++) {
  if (Date.now() - start > 4.5 * 60 * 1000) break;
  syncClient(active[i]);
}
PROPS.setProperty('clientIndex', String(i % active.length));"""},
   {"step": "Alert on the run table, not on the absence of an email",
    "code": r"""const stale = runs.getDataRange().getValues().filter(r => r[3] !== 'ok');
if (stale.length) MailApp.sendEmail(OPS, 'reporting run incomplete', JSON.stringify(stale));"""},
  ],
  "failures": [
   {"what": "Half the client sheets have yesterday's numbers and half have today's, and nobody knows which is which",
    "why": "The run hit the six minute limit partway through the client list, so the first clients were updated and the rest were not. Because each client is a separate file, there was no single place showing which had been written.",
    "fix": "Write a run row per client with a status and a timestamp, drive the loop from a cursor in Script Properties, and show the status in the client's own sheet so a stale tab is visible to the person reading it."},
   {"what": "Two ad accounts return 429 for twenty minutes and the script treats it as a permanent failure",
    "why": "The fetch call threw on the first non 200 and the catch marked the client as failed, so a rate limit that would have cleared in a minute turned into a missing day of data.",
    "fix": "Treat 429 and 5xx as retryable with a sleep and a bounded number of attempts, keep the last good values in a cache so the sheet is not blanked, and record the failure with its code so the next run can retry just those clients."},
   {"what": "A change to the summary document goes live for the agency but clients keep seeing the old web app",
    "why": "The web app was deployed once, months ago, and the deployment was pinned to that version. Editing the code changed /dev for the developer and nothing for the clients on /exec.",
    "fix": "Deploy a new version to the same deployment id as part of every release, show the version in the page, and keep clasp and git in the loop so the deployed code is the reviewed code."},
  ],
  "question": "Forty client sheets, one script, a six minute budget per run, and clients who notice a missing day before you do. How do you make a partial run obvious to the person reading the sheet, rather than something you find out from an email?",
 },
]

PROJECTS = [
 {"title": "A shift rota with a web app form",
  "brief": "A team of 12 books shifts through a web app backed by a Sheet. The app refuses double bookings, shows the week, and sends one confirmation email per booking, even when two people tap at the same second.",
  "time": "A weekend",
  "stack": "Apps Script, Google Sheets, HtmlService, an installable trigger",
  "steps": [
   {"text": "Model the sheet first: one row per shift, a slot id that is unique by construction.",
    "code": r"""// Shifts: date | slot | staff_email | booked_at | booking_id
// booking_id = date + '-' + slot, and a booking is refused if it already has a staff_email"""},
   {"text": "Serve the form with doGet and execute as the deployer, so staff do not need edit access to the sheet.",
    "code": r"""function doGet() {
  return HtmlService.createTemplateFromFile('index').evaluate().setTitle('Rota');
}
// appsscript.json: "webapp": {"executeAs": "USER_DEPLOYING", "access": "DOMAIN"}"""},
   {"text": "Book under a lock, with an idempotency key, and return a value the page can show.",
    "code": r"""function book(date, slot, email) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(15000)) return { ok: false, reason: 'busy, try again' };
  try {
    const row = findRow(date, slot);
    if (getCell(row, 'staff_email')) return { ok: false, reason: 'already booked' };
    setCell(row, 'staff_email', email);
    setCell(row, 'booking_id', date + '-' + slot);
    MailApp.sendEmail(email, 'Shift confirmed', date + ' ' + slot);
    return { ok: true };
  } finally { lock.releaseLock(); }
}"""},
   {"text": "Make the page show the real answer rather than a spinner that lies.",
    "code": r"""google.script.run.withSuccessHandler(show).withFailureHandler(show).book(date, slot, email);"""},
   {"text": "Test the double tap: two calls to book in the same second must produce one booking and one email.",
    "code": r"""// in the editor, run twice concurrently from two browser tabs
// expect: one {ok:true}, one {ok:false, reason:'already booked'}, one email"""}],
  "done": ["Two simultaneous bookings for one slot produce one row and one email.",
           "Staff never need edit access to the sheet.",
           "The page shows the server's answer, including a refusal with a reason.",
           "A booking id in the sheet lets you audit every confirmation sent."],
  "learn": "That a spreadsheet can be the database for a real internal tool, as long as the write path takes a lock and the browser is treated as a hint rather than the source of truth."},
 {"title": "A nightly sync that survives the six minute limit",
  "brief": "Pull 30,000 rows from an API into a Sheet every night, in chunks, resumable, with a run log that says exactly how far it got. Kill it halfway and the next run must continue rather than start over.",
  "time": "A weekend",
  "stack": "Apps Script, UrlFetchApp, PropertiesService, a time-driven trigger",
  "steps": [
   {"text": "Write the cursor and the run id to Script Properties before the first row is fetched.",
    "code": r"""const PROPS = PropertiesService.getScriptProperties();
if (!PROPS.getProperty('runId')) PROPS.setProperties({ runId: Utilities.getUuid(), cursor: '0' });"""},
   {"text": "Fetch in pages the API supports, and check the response code every time.",
    "code": r"""function page(cursor) {
  const res = UrlFetchApp.fetch(API + '?after=' + cursor + '&limit=1000',
    { muteHttpExceptions: true, headers: { Authorization: 'Bearer ' + token() } });
  if (res.getResponseCode() !== 200) throw new Error(res.getCode() + ' ' + res.getContentText());
  return JSON.parse(res.getContentText());
}"""},
   {"text": "Write each page with one setValues call, then advance the cursor.",
    "code": r"""const { rows, next } = page(cursor);
sheet.getRange(sheet.getLastRow() + 1, 1, rows.length, rows[0].length).setValues(rows);
PROPS.setProperty('cursor', String(next));"""},
   {"text": "Stop on a time budget rather than at the wall, and let the trigger continue.",
    "code": r"""if (Date.now() - startedAt > 4.5 * 60 * 1000) { logRun('paused'); return; }
// trigger: every 10 minutes while a runId exists, then clear it"""},
   {"text": "Keep a run log so the next morning has an answer instead of a guess.",
    "code": r"""log.appendRow([new Date(), runId, cursor, rowsTotal, status]);
// status: running | paused | done | failed:<code>"""}],
  "done": ["A run killed at any point resumes from its cursor on the next trigger.",
           "The run log shows rows fetched per run and a final status.",
           "No run exceeds five minutes of wall clock.",
           "A 429 from the API is retried, not recorded as a failure."],
  "learn": "That the six minute limit is a design constraint, not an error to work around: state outside the execution, a time budget, and a trigger that continues is the whole pattern."},
 {"title": "An approval flow with email links",
  "brief": "A request is submitted by form, an approver gets an email with Approve and Reject links, and clicking one updates the sheet exactly once. The link must not work for anyone else, and a second click must change nothing.",
  "time": "Two weekends",
  "stack": "Apps Script, a web app deployment, Script Properties, GmailApp",
  "steps": [
   {"text": "Generate a token per request, store it with the row, and put it in the link.",
    "code": r"""const token = Utilities.getUuid();
props.setProperty('token:' + token, String(row));
const url = ScriptApp.getService().getUrl() + '?t=' + token + '&a=approve';"""},
   {"text": "Handle the click in doGet, checking the token and the approver's identity.",
    "code": r"""function doGet(e) {
  const row = props.getProperty('token:' + e.parameter.t);
  if (!row) return HtmlService.createHtmlOutput('This link is no longer valid.');
  const user = Session.getActiveUser().getEmail();
  if (!isApprover(user)) return HtmlService.createHtmlOutput('Not your request to approve.');
  return decide(Number(row), e.parameter.a, user);
}"""},
   {"text": "Make the decision idempotent and locked, so a double click is harmless.",
    "code": r"""function decide(row, action, user) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(15000)) return HtmlService.createHtmlOutput('Busy, try again.');
  try {
    if (getStatus(row) !== 'pending') return HtmlService.createHtmlOutput('Already decided.');
    setStatus(row, action === 'approve' ? 'approved' : 'rejected', user);
    return HtmlService.createHtmlOutput('Recorded: ' + action);
  } finally { lock.releaseLock(); }
}"""},
   {"text": "Deploy with the right identity and access settings, and version it.",
    "code": r"""// appsscript.json
"webapp": { "executeAs": "USER_DEPLOYING", "access": "DOMAIN" }
// deploy a new version to the same deployment id on every release"""},
   {"text": "Test the three failures: wrong user, second click, expired token.",
    "code": r"""// wrong account: "Not your request to approve."
// second click: "Already decided."
// after the token property is deleted: "This link is no longer valid." """}],
  "done": ["A link works for the approver and for nobody else.",
           "A second click on the same link changes nothing and says so.",
           "A token deleted after the decision returns an invalid link page.",
           "The sheet records who decided and when."],
  "learn": "That a link in an email is an unauthenticated request, so identity, idempotency and expiry are three separate checks, and all three belong on the server."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "practical", "practical",
 "system design", "debugging", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  "A script that runs on Google's servers, not yours": {
   "svg": chain([{'t': 'Editor or trigger', 's': 'you press Run, or Google fires a trigger', 'f': 'fails here: a simple trigger runs as the editor, who has no scopes for the call you added'}, {'t': 'Authorisation check', 's': 'the scopes in the manifest are compared with the grants', 'f': 'fails here: Authorization is required, and only for the accounts that never granted it'}, {'t': 'Sandbox start', 's': 'a fresh execution with no memory of the last one', 'f': 'fails here: code that assumed a cached global re-fetches everything on every run'}, {'t': 'Your function', 's': 'reads Sheets, calls services, writes results', 'f': 'fails here: per cell calls turn a 4 second job into a 15 minute one'}, {'t': 'Quota accounting', 's': 'runtime, UrlFetch calls and emails are charged as they happen', 'f': 'fails here: the daily UrlFetch allowance runs out mid morning and every call fails'}, {'t': 'Six minute kill', 's': 'the runtime stops the execution and nothing after that line runs', 'f': 'fails here: the write never happens, and the old values stay in the sheet looking correct'}]),
   "caption": 'One execution from Run to kill, and the failure each stage produces.',
   "steps": steps(('Editor or trigger', 'starts an execution, either by hand or from a schedule, edit or form submit', 'a function name and an event object', 'a simple trigger runs as the person who edited, so any service call it makes fails for everyone but the author'), ('Authorisation check', 'compares the scopes the code needs with the grants the account has given', 'an authorised execution, or a consent prompt', 'the message says Authorization is required and names nothing useful: check Session.getActiveUser against getEffectiveUser'), ('Sandbox start', 'creates a fresh global scope with no state from previous runs', 'an empty runtime holding only your code', 'anything cached in a global variable is gone, so a script that fetched once per session refetches on every trigger fire'), ('Your function', 'does the work against Sheets, Gmail, Drive or an external API', 'return values and writes', 'a getRange inside a loop is one network round trip per row, which is how a correct script exceeds the time limit on real data'), ('Quota accounting', "charges runtime, UrlFetch calls, emails and trigger minutes against the account's daily allowance", 'a count that resets at midnight Pacific', 'the failure is a quota exception with no warning: budget the calls per run and log the count before it runs out'), ('Six minute kill', 'terminates the execution wherever it is', 'nothing: the run is over', "a job that writes only at the end leaves the sheet with yesterday's numbers, which read as correct until someone checks")),
  },
  'Time limits, quotas, and finishing the work in chunks': {
   "svg": chain([{'t': 'Work list', 's': 'the rows, files or clients that still need processing', 'f': 'fails here: the list is rebuilt from a filter each run, so processed rows come back'}, {'t': 'Cursor in properties', 's': 'the last position, written before the next chunk starts', 'f': 'fails here: the cursor is written after the work, so a kill repeats a chunk'}, {'t': 'Chunk of work', 's': 'as much as fits in a four to five minute budget', 'f': 'fails here: a chunk sized by row count instead of by time overruns on slow days'}, {'t': 'Time check', 's': 'stop at the budget, not at the six minute wall', 'f': 'fails here: no check means the kill lands mid write'}, {'t': 'Trigger continues', 's': 'a time-driven trigger starts the next chunk', 'f': 'fails here: the trigger fires every minute and overlaps the previous run'}, {'t': 'Done and reset', 's': 'the cursor clears and a completion time is recorded', 'f': 'fails here: nothing records completion, so a finished job looks identical to a stalled one'}]),
   "caption": 'How a job bigger than six minutes gets finished, and where each step leaks work.',
   "steps": steps(('Work list', 'defines exactly what remains, in a stable order', 'an ordered set of items the cursor indexes into', 'a list rebuilt by filtering a status column re-includes rows that were half processed, so the same row is worked twice'), ('Cursor', 'records the position so the next run starts where this one stopped', 'a property value read at the start of the next execution', 'writing the cursor after the work means a kill loses the whole chunk and the next run redoes it'), ('Chunk', 'processes a slice small enough to finish inside the budget', 'writes, and an updated in memory position', 'a fixed row count that takes 20 seconds on Monday and 7 minutes on the first of the month is how the budget gets missed'), ('Time check', 'compares elapsed time against a budget below the hard limit', 'a decision to stop cleanly', 'without it the kill arrives mid write and leaves a partially applied chunk with no record of where it stopped'), ('Trigger', 'restarts the work on a schedule until the cursor completes', 'a new execution with the stored cursor', 'a five minute trigger with a five minute chunk overlaps itself: use a lock, or a longer interval than the worst case chunk'), ('Done', 'clears the cursor and records a completion timestamp', 'a value a human or an alert can read', 'no completion record means a stalled job and a finished job look the same in the sheet, which is how a week passes unnoticed')),
  },
 },
 "company": {},
}

VIDEOS = {
 "A script that runs on Google's servers, not yours": {
  "id": "KxdCIbeO4Uk", "title": "Google Apps Script Tutorial",
  "channel": "Digital Inspiration", "length": "33:43", "views": "80K",
  "why": "Half an hour from an empty script to a working automation, from the site most Apps Script users learn from. It is seven years old, and the editor and the V8 runtime it shows are still what you get today.",
 },
 "Triggers: simple, installable, and the ones that fire twice": {
  "id": "-1ko7pP0_ww", "title": "Automation with Google Apps Script Triggers Simple Triggers automation and more",
  "channel": "Laurence Svekis", "length": "12:53", "views": "8.2K",
  "why": "The only video in the results that covers both simple and installable triggers and says out loud that they run as different identities. A small channel at 8.2K views, and it answers the question the rest of the videos skip.",
 },
 "SpreadsheetApp: getValues, setValues, and the loop that takes four minutes": {
  "id": "xPw4731hppw", "title": "How To Get Spreadsheet Values Using Google Apps Script",
  "channel": "Amarindaz", "length": "10:24", "views": "14K",
  "why": "Ten minutes on reading a range into an array and writing it back, which is the one skill that decides whether your script finishes. The higher viewed Sheets videos are build-alongs that never slow down to explain the round trip.",
 },
 "Authorization and scopes: why the consent screen scares people": {
  "id": "t0yUc11aFeU", "title": "Explained: Authorizing Google Apps Script",
  "channel": "Sheets Ninja", "length": "10:00", "views": "12K",
  "why": "Walks the consent screen, the unverified app warning and the re-authorisation after a scope change, which is what people actually get stuck on. Small at 12K views, and more current than the 33K video from 2019 on the same topic.",
 },
 "UrlFetchApp: the API call that blocks, and the quota behind it": {
  "id": "k0su6345KDI", "title": "Apps Script UrlFetchApp API, Get JSON data, Build Google Sheets Function, Advanced Tutorial",
  "channel": "Learn Google Sheets and Excel Spreadsheets", "length": "47:18", "views": "155K",
  "why": "The most thorough treatment of UrlFetchApp on YouTube: JSON parsing, headers, and building a sheet function around the response. Old, and still the best long form walkthrough at 155K views.",
 },
 "Time limits, quotas, and finishing the work in chunks": {
  "id": "MiWfaCNRzsA", "title": "Google Apps Script Simple Time Triggers",
  "channel": "Yagisanatode -Scott-", "length": "1:23", "views": "16K",
  "why": "One minute twenty three seconds, and it is the clearest short explanation of a time-driven trigger, which is the mechanism every chunked job depends on. It does not cover continuation itself, so treat this page's cursor pattern as the rest of the answer.",
 },
 "LockService and the two triggers that ran at once": {
  "id": "tnPfLBn9BFs", "title": "Creating a Lock - Apps Script | Lock Service Episode 8.2",
  "channel": "David Weiss", "length": "13:52", "views": "14K",
  "why": "Thirteen minutes on getScriptLock, tryLock and the double write it prevents, with the code typed out. At 14K views it is the only video that treats LockService as the concurrency tool it is rather than a footnote.",
 },
 "Deploying: web apps, versions, and the URL that never updated": {
  "id": "75lTWwOxGSc", "title": "Create a Web App with Google Apps Script in Minutes",
  "channel": "Univium", "length": "4:49", "views": "66K",
  "why": "Five minutes end to end: doGet, the deployment dialog, execute as, and who has access, which is the part people get wrong. It stops before versioning, so pair it with the deployment section on this page.",
 },
}
