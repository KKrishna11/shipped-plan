# -*- coding: utf-8 -*-
"""Deep page: React.js."""

PAGE = {
 'title': 'React.js',
 'standfirst': 'React is a way of writing an interface as a function of state. Components return what the screen should look like, and React works out what changed. Almost every bug you will write is state that was mutated, an effect that ran at the wrong time, or a list keyed by index.',
 'what': {
  'plain': 'React keeps a tree of components, each a function that takes props and returns elements. When state changes, React re-runs the affected components and compares the returned trees to decide the smallest set of DOM updates. You never touch the DOM directly; you describe what it should be.',
  'picture': 'An orders screen has a filter input, a list of 400 rows and a total. Typing in the filter updates one state value, React re-runs the component, and only the rows that changed are touched in the DOM. The total recomputes from the filtered array, not from a second copy of the data.',
  'aside': 'The mental model that prevents most bugs: state is a snapshot for one render. Everything inside a render sees the state from that render, which is why a stale closure reads yesterday\'s value.',
 },
 'why': {
  'problem': 'The alternative is manual DOM updates: select an element, change its text, remember to update the total, remember to remove the listener. Every new feature multiplies the number of places that must agree. React moves that bookkeeping into a diff, so the code says what the UI is rather than how to patch it.',
  'before': 'Before component trees, jQuery code changed the DOM in place and kept state in the DOM itself. That worked until two features touched the same element. Declarative rendering made state explicit, which is what made large front ends maintainable by teams rather than by one person who remembered everything.',
  'aside': 'React is a library, not a framework: routing, data fetching and forms are your choice, which is why the ecosystem is confusing and why knowing the primitives matters more than knowing any one add-on.',
 },
 'concepts': [
  {'name': 'A component is a function that returns UI',
   'body': 'A component is a function that takes props and returns elements. Props are read-only: a component must never change what it was given, because the parent owns it. Composition, not inheritance, is how you reuse: a component takes children or slots, and the parent decides what goes in them. Keeping components small and passing data down explicitly is what makes a tree readable a year later.',
   'code': 'function OrderRow({ order, onOpen }) {\n  return (\n    <li className="row" onClick={() => onOpen(order.id)}>\n      <span>{order.id}</span>\n      <span>{formatMoney(order.total)}</span>\n    </li>\n  );\n}\n\nfunction OrderList({ orders, children }) {\n  return (\n    <section>\n      <h2>Orders</h2>\n      {children}\n      <ul>{orders.map(o => <OrderRow key={o.id} order={o} onOpen={open} />)}</ul>\n    </section>\n  );\n}'},
  {'name': 'State and re-render: a snapshot, not a variable',
   'body': 'State is a value React holds between renders. Setting it schedules a re-render with a new value; it does not change the variable in the render that is already running. That is why reading state straight after setting it gives the old value, and why an updater function exists: it receives the latest state. Updates inside one event are batched into a single re-render.',
   'code': 'const [count, setCount] = useState(0);\n\nsetCount(count + 1);\nsetCount(count + 1);      // still 1: both read the same snapshot\n\nsetCount(c => c + 1);\nsetCount(c => c + 1);     // 2: updaters receive the latest value\n\n// state is replaced, not merged, so copy what you keep\nsetUser(u => ({ ...u, city: "Pune" }));\nsetItems(items => [...items, item]);          // never items.push(item)'},
  {'name': 'Effects: synchronising with the outside world',
   'body': 'An effect runs after render and is for things outside React: a subscription, a timer, a network call, a manual DOM measurement. The dependency array decides when it re-runs, and the cleanup function runs before the next run and on unmount. If an effect has no cleanup and creates something that lives on, you have a leak; if the array is wrong, you have a stale closure.',
   'code': 'useEffect(() => {\n  const id = setInterval(() => setNow(Date.now()), 1000);\n  return () => clearInterval(id);      // cleanup is not optional\n}, []);                                  // runs once\n\nuseEffect(() => {\n  const ctl = new AbortController();\n  fetch(`/api/orders?q=${q}`, { signal: ctl.signal })\n    .then(r => r.json()).then(setRows)\n    .catch(e => { if (e.name !== "AbortError") setError(e); });\n  return () => ctl.abort();              // cancels the previous request\n}, [q]);                                 // re-runs when q changes\n\n// and the rule people miss: if it is caused by an event, it is not an effect'},
  {'name': 'Lists, keys and reconciliation',
   'body': 'React matches elements between renders by position and by key. A stable key (an id from your data) lets React move a row rather than rebuild it, so input focus, animation state and component state survive a reorder. An index key breaks exactly when the list changes order or has items inserted, which is the case that matters.',
   'code': '// stable key from data\n{orders.map(o => <OrderRow key={o.id} order={o} />)}\n\n// index key: an inserted row makes every row below it look like a different row\n{orders.map((o, i) => <OrderRow key={i} order={o} />)}\n\n// symptom: typing in row 3, then a row is added above it, and the text\n// jumps to the wrong row because React reused the DOM node by position'},
  {'name': 'Forms: controlled or uncontrolled',
   'body': 'A controlled input takes its value from state and reports changes, so the component is the single source of truth and validation is trivial. An uncontrolled input keeps its own value and you read it on submit, which is less code for a big form and the right choice for file inputs. Do not mix the two in one field, and always disable the submit button while a request is in flight.',
   'code': '// controlled\nconst [email, setEmail] = useState("");\n<input value={email} onChange={e => setEmail(e.target.value)} />\n\n// uncontrolled, read on submit\nconst ref = useRef(null);\n<form onSubmit={e => { e.preventDefault(); save(ref.current.value); }}>\n  <input ref={ref} name="email" />\n</form>\n\n// the double-submit bug\n<button disabled={saving}>{saving ? "Saving…" : "Save"}</button>'},
  {'name': 'Sharing state: lift it, or pass it through context',
   'body': 'When two components need the same value, move the state to their closest common parent and pass it down. When the value is needed by many components at different depths, use context. Context is not a state manager: it re-renders every consumer when its value changes, so the value must be stable or memoised, or a new object each render will re-render the whole tree.',
   'code': 'const CartContext = createContext(null);\n\nfunction CartProvider({ children }) {\n  const [items, setItems] = useState([]);\n  // a new object every render would re-render every consumer\n  const value = useMemo(() => ({ items, add: (i) => setItems(x => [...x, i]) }), [items]);\n  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;\n}\n\n// and split contexts by how often they change:\n// a "user" context that changes on login, a "theme" context that changes rarely'},
  {'name': 'Performance: memo, useMemo, useCallback',
   'body': 'A re-render is cheap until it is not: hundreds of rows, expensive derived data, or a chart. `React.memo` skips a child whose props are unchanged, which only works if those props are stable, so `useMemo` and `useCallback` exist to keep object and function identities steady. Reach for them after measuring, because the wrappers cost code and can make things slower when applied everywhere.',
   'code': 'const Row = React.memo(function Row({ order }) { /* ... */ });\n\n// without useCallback this function is new every render, so memo never helps\nconst onOpen = useCallback((id) => navigate(`/orders/${id}`), [navigate]);\n\n// derived data that is expensive to compute\nconst totals = useMemo(() => rows.reduce((a, r) => a + r.total, 0), [rows]);\n\n// and the measurement that decides whether any of this is worth it:\n// React DevTools Profiler, "why did this render", on a real interaction'},
  {'name': 'Data fetching: loading, error and the race',
   'body': 'Fetching in an effect is fine for a prototype and wrong for a product: you need a loading state, an error state, a cancellation path and a way to avoid the stale response overwriting a newer one. In a real app that is a data library or a framework loader, which also gives you caching and revalidation. Whatever you use, the UI must have three states, not two.',
   'code': 'const [state, setState] = useState({ status: "loading", rows: [], error: null });\n\nuseEffect(() => {\n  const ctl = new AbortController();\n  setState(s => ({ ...s, status: "loading" }));\n  fetch(url, { signal: ctl.signal })\n    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })\n    .then(rows => setState({ status: "ready", rows, error: null }))\n    .catch(error => { if (error.name !== "AbortError") setState({ status: "error", rows: [], error }); });\n  return () => ctl.abort();\n}, [url]);\n\n// render all three: loading skeleton, error with a retry, ready with data'}],
 'worked': [
  {'title': 'Search as you type, without the race',
   'problem': 'A filter box queries an API on every keystroke. Results arrive out of order, the loading spinner flickers, and an error leaves the old rows on screen with no message.',
   'steps': [
    {'text': 'Keep the query, the rows, the status and the error in one state object, so a render can never show an impossible combination.',
     'code': 'const [q, setQ] = useState("");\nconst [state, setState] = useState({ status: "idle", rows: [], error: null });'},
    {'text': 'Debounce the query before it reaches the effect, so typing does not fire a request per character.',
     'code': 'const dq = useDebounced(q, 300);      // a small custom hook\nuseEffect(() => { /* fetch dq */ }, [dq]);'},
    {'text': 'Abort the previous request in the effect cleanup, and ignore AbortError so the console stays clean.',
     'code': 'return () => ctl.abort();'},
    {'text': 'Render three states explicitly: skeleton while loading, a retry button on error, rows when ready.',
     'code': '{state.status === "loading" && <Skeleton />}\n{state.status === "error" && <Error onRetry={refetch} error={state.error} />}\n{state.status === "ready" && <Rows rows={state.rows} />}'},
    {'text': 'Prove it in the network panel: one request per pause, cancelled requests visible, and no stale rows after a slow response.',
     'code': '// type "react" fast: 1 request. Slow typing: 1 per pause, previous cancelled.'}],
   'final': 'A filter that cannot show stale data, cannot flicker, and tells the user when it failed, in about thirty lines without a data library.'},
  {'title': 'A form that cannot double-submit',
   'problem': 'A checkout form submits, the request takes four seconds, the user taps again, and the order is placed twice. Validation errors also appear only after a full round trip.',
   'steps': [
    {'text': 'Make the submit button a function of the request state, so it is impossible to fire twice.',
     'code': 'const [saving, setSaving] = useState(false);\n<button type="submit" disabled={saving}>{saving ? "Placing order…" : "Place order"}</button>'},
    {'text': 'Validate on the client for speed, on the server for truth, and render the server\'s field errors in the same place.',
     'code': 'if (!form.checkValidity()) return;   // browser constraints\n// then map {field: message} from a 422 onto the inputs'},
    {'text': 'Use an idempotency key per submit attempt, so a retried request cannot create a second order.',
     'code': 'const key = useRef(crypto.randomUUID());\nfetch("/api/orders", { method: "POST", headers: { "Idempotency-Key": key.current }, body });'},
    {'text': 'On failure, keep the entered data and show what to fix; on success, navigate and clear the draft.',
     'code': 'catch (e) { setError(e.message); }        // do not reset the form\nfinally { setSaving(false); }'}],
   'final': 'One order per intent, errors where the user is looking, and no lost input after a failed request.'},
  {'title': 'Finding and fixing a re-render storm',
   'problem': 'A dashboard with 400 rows re-renders every row on each keystroke in an unrelated filter, and typing feels slow on a mid-range Android.',
   'steps': [
    {'text': 'Measure before changing anything: the Profiler shows which components rendered and why.',
     'code': '// React DevTools -> Profiler -> record typing -> "why did this render?"\n// 400 Row renders per keystroke, reason: "parent rendered"'},
    {'text': 'Find the unstable value: a context provider passing a new object on every render, so every consumer re-renders.',
     'code': '// before\n<Ctx.Provider value={{ rows, filter }}>\n// after\nconst value = useMemo(() => ({ rows, filter }), [rows, filter]);'},
    {'text': 'Stabilise the callback props with useCallback, then wrap the row in React.memo so unchanged rows can skip.',
     'code': 'const onOpen = useCallback((id) => ..., [navigate]);\nconst Row = React.memo(RowBase);'},
    {'text': 'Re-measure and report the number, not the feeling.',
     'code': '// after: 1 Row render per keystroke for the row that changed;\n// typing latency 180ms -> 40ms on a Moto G.'}],
   'final': 'A measured fix with a before and after, and no `useMemo` sprinkled on things that were never the problem.'},
  {'title': 'The interval that always read zero',
   'problem': 'A timer component counts seconds and calls a callback with the elapsed time, but the callback always receives zero. The code looks correct.',
   'steps': [
    {'text': 'Reproduce it: log the value the interval sees, and notice it is the value from the first render.',
     'code': 'useEffect(() => {\n  const id = setInterval(() => console.log(count), 1000);   // always 0\n  return () => clearInterval(id);\n}, []);'},
    {'text': 'Name the cause: the effect closed over the `count` from the render that created it, and an empty dependency array means it never re-created.',
     'code': '// the closure captured count = 0 and the effect never re-ran'},
    {'text': 'Fix it with an updater, so the interval reads the latest state rather than a captured one.',
     'code': 'setCount(c => c + 1);      // no need to read count at all'},
    {'text': 'Or, when you genuinely need the latest value inside a long-lived callback, keep it in a ref.',
     'code': 'const countRef = useRef(count);\ncountRef.current = count;   // updated every render\nsetInterval(() => cb(countRef.current), 1000);'}],
   'final': 'A stale closure named, two correct fixes with the trade-off, and the reflex to ask "which render is this closure from" before adding a dependency.'}],
 'mistakes': [
  {'title': 'Mutating state instead of replacing it',
   'wrong': 'items.push(newItem);\nsetItems(items);              // same array, no re-render',
   'right': 'setItems(items => [...items, newItem]);',
   'why': 'React compares the new state with the old by reference. Mutating the array keeps the same reference, so React concludes nothing changed and skips the render; worse, other components holding that array see the change without a render, so the UI shows data it never rendered. You find it as a list that updates only after an unrelated state change. Replace rather than mutate, at the level you change, and copy nested objects along the path.'},
  {'title': 'An effect with the wrong dependencies',
   'wrong': 'useEffect(() => { fetchOrders(userId); }, []);        // userId changes, nothing happens',
   'right': 'useEffect(() => { fetchOrders(userId); }, [userId]);',
   'why': 'The effect captured the values from the render that created it, so an empty array means it keeps the first values forever: a stale closure. You find it as a page that shows the previous user\'s data after switching accounts, or a filter that only works after a reload. Include every value the effect reads, and if that causes loops, the effect is doing something an event handler should do.'},
  {'title': 'Keying a list by index',
   'wrong': 'rows.map((r, i) => <Row key={i} row={r} />)',
   'right': 'rows.map(r => <Row key={r.id} row={r} />)',
   'why': 'With an index key, inserting or reordering makes React reuse DOM nodes by position, so component state attaches to the wrong row: text typed in one row jumps to another, animations fire on the wrong item, checkboxes tick the wrong box. You find it the first time a list is sorted or filtered. Use an id from the data, and if there is genuinely no id, generate one when the item is created rather than at render.'},
  {'title': 'Fetching in an effect with no cancellation',
   'wrong': 'useEffect(() => { fetch(url).then(r => r.json()).then(setRows); }, [url]);',
   'right': 'an AbortController in the effect, aborted in cleanup',
   'why': 'Every url change starts a request and none are cancelled, so a slow earlier response can land after a fast later one and overwrite it. You find it as a search box that shows results for the previous query, or a page that flickers between two datasets. Abort in cleanup, and ignore AbortError so the console does not fill with noise. For anything bigger than a prototype, a data library handles this and the caching you will want next.'},
  {'title': 'Wrapping everything in useMemo',
   'wrong': 'const total = useMemo(() => a + b, [a, b]);      // adding two numbers',
   'right': 'useMemo only for measured expensive work, or for identity that memo depends on',
   'why': 'useMemo and useCallback are not free: they add a dependency array that can be wrong, they add code to read, and they can cost more than the work they avoid. You find it as a codebase where every value is memoised and the app is still slow, because the real cost was a context value or a list of 400 rows. Measure with the Profiler, fix the identity problems, and leave simple derivations alone.'}],
 'interview': [
  {'q': 'What is the difference between props and state?',
   'a': 'Props are given by the parent and are read-only; state is owned by the component and changing it schedules a re-render. If two components need the same value, it belongs in their common parent as state and travels down as props.'},
  {'q': 'Why does setState not update the variable immediately?',
   'a': 'State is a snapshot for a render. Calling the setter schedules a new render with the new value; the variable in the current render keeps the old one. That is why reading it straight after gives the previous value, and why updater functions exist: they receive the latest state.'},
  {'q': 'When does a component re-render?',
   'a': 'When its own state changes, when its parent re-renders, or when a context it consumes changes. Props that are equal by reference do not prevent a re-render unless the component is wrapped in React.memo.'},
  {'q': 'What is a stale closure and how do you fix it?',
   'a': 'A function captured values from the render that created it and is still being called later, so it reads old state. It shows up in intervals, subscriptions and effects with missing dependencies. The fixes are to add the dependency, use an updater function, or keep the latest value in a ref when the callback must stay stable.'},
  {'q': 'When should you use useEffect?',
   'a': 'Only to synchronise with something outside React: a subscription, a timer, a manual DOM measurement, a network request that is not handled by a data library. If the code is caused by a user event, it belongs in the handler, not in an effect.'},
  {'q': 'Why do keys matter?',
   'a': 'React uses keys to match elements between renders. A stable key lets it move a node instead of rebuilding it, so focus and component state follow the item. An index key breaks on insert or reorder, which is exactly when lists change.'},
  {'q': 'Context versus a state library?',
   'a': 'Context is a way to pass a value down without prop drilling, not a state manager: every consumer re-renders when the value changes. For low-frequency values like a theme or the signed-in user it is perfect. For frequent updates across a large tree I would use a store with selectors, or split the context so consumers only subscribe to what they need.'},
  {'q': 'How do you make a slow list fast?',
   'a': 'Measure first with the Profiler. Then stabilise identities so memo can work: memoise context values and callbacks, wrap rows in React.memo, and virtualise the list so only visible rows render. In that order, because memoising everything without fixing identity changes nothing.'},
  {'q': 'Controlled versus uncontrolled inputs?',
   'a': 'Controlled means the value lives in state and the component re-renders on each keystroke, which makes validation and dependent fields easy. Uncontrolled means the DOM holds the value and you read it on submit, which is less code for large forms and required for file inputs. I do not mix them in one field.'},
  {'q': 'How do you handle data fetching in React today?',
   'a': 'Not with a bare effect in a product. I use a data library or a framework loader so caching, revalidation, cancellation and error states are handled once, and I keep the UI explicit about loading, error and empty. A hand-written effect is fine for a prototype as long as it aborts on cleanup.'}],
 'practice': [
  {'task': 'Build a search-as-you-type list with debounce, cancellation, and explicit loading, error and empty states.',
   'good': 'One request per pause, cancelled requests visible in the network panel, no stale rows after a slow response, and a retry that works. A good answer says what would break without the abort.'},
  {'task': 'Take a list of 400 rows and make typing in a filter feel instant on a mid-range phone, with the Profiler numbers before and after.',
   'good': 'A measured before and after, the unstable identity named, and the fix applied only where it mattered. A good answer shows what it tried that did not help.'},
  {'task': 'Write the stale-closure interval bug, explain why it reads zero, and fix it two ways.',
   'good': 'The captured render identified, an updater fix and a ref fix, and the trade-off between them. A good answer says when it would reach for each.'}],
 'next': [
  ('React documentation, learn', 'https://react.dev/learn'),
  ('React, you might not need an effect', 'https://react.dev/learn/you-might-not-need-an-effect'),
  ('React, keeping components pure', 'https://react.dev/learn/keeping-components-pure'),
  ('React, escape hatches: refs and effects', 'https://react.dev/learn/escape-hatches'),
 ],
}

# the standard interview concept set, filled in beyond the eight above
MORE = [
 {"name": "Render is pure: what React calls, and when",
  "body": "React calls your function to get elements, compares the result with the previous tree, and then commits the difference to the DOM. The call itself must be pure: no writes to props, no mutation of values created outside the function, no side effects, because React may call it more than once for the same state. StrictMode runs every component body twice in development to surface exactly that, and concurrent rendering can start a render and throw it away. Side effects belong in event handlers, where they happen once per user action, or in effects, where React controls the timing. The tell in an interview is the follow-up question: why did my fetch fire twice.",
  "code": r'''// a render may run twice for one state in development, so this is a bug
function Counter() {
  const [n, setN] = useState(0);
  fetch("/api/page-view");            // wrong: one visit, two requests
  return <button onClick={() => setN(n + 1)}>{n}</button>;
}

// pure: same props in, same elements out, nothing written outside
function Total({ lines }) {
  const total = lines.reduce((sum, l) => sum + l.price * l.qty, 0);
  return <p>{formatMoney(total)}</p>;
}

// the side effect lives where it happens exactly once
function SaveButton({ draft, onSave }) {
  const [busy, setBusy] = useState(false);
  async function handleClick() {
    setBusy(true);
    try {
      await onSave(draft);
    } finally {
      setBusy(false);
    }
  }
  return (
    <button onClick={handleClick} disabled={busy}>
      {busy ? "Saving" : "Save"}
    </button>
  );
}'''},
 {"name": "useRef: a box that survives renders and does not cause one",
  "body": "useRef returns the same mutable object on every render, with the value under current. Writing to it does not schedule a render, which makes it the right place for things the UI does not display: a DOM node, a timer id, an AbortController, the previous value of a prop. It is the wrong place for anything the screen must reflect, because nothing will re-render when it changes. Refs are also how you reach an element to focus it, scroll it or measure it, and forwardRef is how a component passes a ref down to the DOM node it renders. Do not read or write a ref during render except to initialise it.",
  "code": r'''function SearchBox({ onSearch }) {
  const inputRef = useRef(null);
  const timer = useRef(null);

  function handleChange(e) {
    const q = e.target.value;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => onSearch(q), 300);   // debounce
  }

  useEffect(() => () => clearTimeout(timer.current), []);

  return (
    <>
      <input ref={inputRef} onChange={handleChange} aria-label="Search" />
      <button onClick={() => inputRef.current.focus()}>Focus search</button>
    </>
  );
}

// a child that lets its parent hold the input node
const Field = forwardRef(function Field(props, ref) {
  return <input ref={ref} {...props} />;
});'''},
 {"name": "useReducer: state that changes in named steps",
  "body": "When one action changes several fields at once, or the next state depends on the previous one in more than one way, a reducer puts every transition in one function: (state, action) becomes state. The component dispatches an intent and the reducer decides what it means, so the rules live in one testable place instead of being spread across handlers. Dispatch is stable across renders, so it can travel down as a prop or through context without memo. useState is the same idea with a single transition; reach for useReducer when the state is a small machine, for a wizard, a multi-field form, or anything with undo.",
  "code": r'''const initial = { step: 1, email: "", plan: "pro", error: null };

function reducer(state, action) {
  switch (action.type) {
    case "field":
      return { ...state, [action.name]: action.value, error: null };
    case "next":
      return state.email.includes("@")
        ? { ...state, step: state.step + 1 }
        : { ...state, error: "Enter a valid email" };
    case "back":
      return { ...state, step: Math.max(1, state.step - 1) };
    default:
      throw new Error("Unknown action: " + action.type);
  }
}

function Checkout() {
  const [state, dispatch] = useReducer(reducer, initial);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        dispatch({ type: "next" });
      }}
    >
      <input
        value={state.email}
        onChange={(e) =>
          dispatch({ type: "field", name: "email", value: e.target.value })
        }
      />
      {state.error && <p role="alert">{state.error}</p>}
      <button type="submit">Continue</button>
    </form>
  );
}'''},
 {"name": "Custom hooks: logic shared, state not",
  "body": "A custom hook is a function whose name starts with use and which calls other hooks. Two components calling useLocalStorage get two independent pieces of state from one implementation: the logic is shared, the data is not. That is the difference from a context or a module-level variable, and the reason a custom hook cannot share state between callers. Extract one when two components duplicate an effect or a pair of state variables, and return a tuple for two values or an object once there are more. The rules of hooks apply inside it: call hooks at the top level, never inside a condition or a loop, because React matches them by call order.",
  "code": r'''function useLocalStorage(key, initial) {
  const [value, setValue] = useState(() => {
    const raw = localStorage.getItem(key);
    return raw === null ? initial : JSON.parse(raw);
  });

  useEffect(() => {
    localStorage.setItem(key, JSON.stringify(value));
  }, [key, value]);

  return [value, setValue];
}

function useDebounced(value, ms) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return debounced;
}

function Settings() {
  const [theme, setTheme] = useLocalStorage("theme", "light");
  const [q, setQ] = useState("");
  const query = useDebounced(q, 300);

  return (
    <>
      <select value={theme} onChange={(e) => setTheme(e.target.value)}>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
      <input value={q} onChange={(e) => setQ(e.target.value)} />
      <p>Searching for {query}</p>
    </>
  );
}'''},
 {"name": "Error boundaries: the render that throws",
  "body": "An error thrown during render unmounts the whole tree unless a boundary above it catches the error. A boundary is a class component with static getDerivedStateFromError, which returns the state that renders the fallback, and componentDidCatch, where you report the error. There is no hook version, which is why every app has one class in it. Place boundaries at the route level and around any widget that can fail on its own, so one broken panel does not blank the page. They catch errors in render, in lifecycle methods and in constructors. They do not catch errors in event handlers, in async code, or in the boundary itself, so those still need try/catch and a report.",
  "code": r'''class ErrorBoundary extends React.Component {
  state = { error: null };

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    reportError(error, { componentStack: info.componentStack });
  }

  render() {
    if (this.state.error) {
      return (
        <div role="alert">
          <p>This panel could not load.</p>
          <button onClick={() => this.setState({ error: null })}>Try again</button>
        </div>
      );
    }
    return this.props.children;
  }
}

function Dashboard() {
  return (
    <>
      <h1>Revenue</h1>
      <ErrorBoundary>
        <RevenueChart />
      </ErrorBoundary>
    </>
  );
}'''},
 {"name": "useLayoutEffect: measure before the browser paints",
  "body": "useEffect runs after the browser has painted, which is fine for a subscription or a request and wrong when you must measure an element and correct its position first. useLayoutEffect runs after React has changed the DOM but before the paint, so a measurement and the state update that follows land in the same frame and the user never sees the jump. It blocks paint while it runs, so it is for measurement and layout only, and it does not run on the server, which is why it warns during server rendering. If you are not reading layout, you want useEffect.",
  "code": r'''function Tooltip({ anchorRef, children }) {
  const ref = useRef(null);
  const [left, setLeft] = useState(0);

  useLayoutEffect(() => {
    const anchor = anchorRef.current.getBoundingClientRect();
    const width = ref.current.offsetWidth;
    const max = window.innerWidth - width - 8;
    setLeft(Math.max(8, Math.min(anchor.left, max)));
  }, [anchorRef, children]);

  return (
    <div ref={ref} style={{ position: "fixed", top: 48, left }}>
      {children}
    </div>
  );
}'''},
 {"name": "Code splitting: lazy, Suspense and the fallback",
  "body": "A bundle that ships the whole app delays the first screen. React.lazy takes a dynamic import and gives you a component that fetches its chunk the first time it renders, and Suspense shows a fallback while that chunk is in flight. Split at route boundaries and around heavy widgets, an editor, a chart, an admin panel, not around every small component, because each chunk is another request and another chance to be slow. A named export needs a mapping to default. Frameworks that own routing, Next.js among them, already split per route.",
  "code": r'''const Reports = React.lazy(() => import("./Reports"));

// a module with a named export needs the mapping
const Editor = React.lazy(() =>
  import("./Editor").then((m) => ({ default: m.Editor }))
);

function App() {
  const [showEditor, setShowEditor] = useState(false);
  return (
    <>
      <button onClick={() => setShowEditor(true)}>Edit</button>
      <Suspense fallback={<p>Loading</p>}>
        <Reports />
        {showEditor && <Editor />}
      </Suspense>
    </>
  );
}'''},
 {"name": "Keeping typing smooth: deferred values and transitions",
  "body": "Typing into a filter that re-renders five thousand rows feels laggy because the input and the list render in the same pass. useDeferredValue gives you a lagging copy of a value, so the input updates immediately and the expensive list renders from the older value, then catches up. useTransition marks a state update as non-urgent and gives you a pending flag while React works on it. Both let React interrupt the expensive render to keep the urgent one responsive; neither makes the slow component fast, so measure before you reach for them. React 18 also batches updates in promises and timeouts, so three setters in one async function cause one render.",
  "code": r'''function Filter({ rows }) {
  const [q, setQ] = useState("");
  const deferred = useDeferredValue(q);
  const stale = q !== deferred;

  const shown = rows.filter((r) =>
    r.name.toLowerCase().includes(deferred.toLowerCase())
  );

  return (
    <>
      <input value={q} onChange={(e) => setQ(e.target.value)} />
      <p style={{ opacity: stale ? 0.6 : 1 }}>{shown.length} matches</p>
      <List rows={shown} />
    </>
  );
}

function Tabs({ tabs }) {
  const [active, setActive] = useState(tabs[0].id);
  const [isPending, startTransition] = useTransition();

  return (
    <>
      {tabs.map((t) => (
        <button
          key={t.id}
          onClick={() => startTransition(() => setActive(t.id))}
          aria-pressed={t.id === active}
        >
          {t.label}
        </button>
      ))}
      {isPending && <p>Loading tab</p>}
      <Panel id={active} />
    </>
  );
}'''},
 {"name": "Derived state: compute it, do not store it",
  "body": "If a value can be worked out from props or state, computing it during render is always correct and never stale. Copying it into state creates a second source of truth that drifts, and the usual repair, an effect that sets it when the source changes, renders one frame behind and can loop. Store what the user did, a selection, a draft, a toggle. Derive the rest: a total from lines, a filtered list from rows and a query, a count from items. When the derivation is expensive, wrap it in useMemo so it recomputes only when its inputs change, which is a cache, not a copy.",
  "code": r'''// two sources of truth, and a render that is always one frame behind
function Cart({ items }) {
  const [count, setCount] = useState(0);
  useEffect(() => setCount(items.length), [items]);
  return <p>{count} items</p>;
}

// one source of truth, derived during render
function Cart({ items }) {
  const count = items.length;
  const total = items.reduce((sum, i) => sum + i.price * i.qty, 0);
  return (
    <p>
      {count} items, {formatMoney(total)}
    </p>
  );
}'''},
 {"name": "Testing a component the way a user uses it",
  "body": "Render the component with the props a real parent would pass, find things by the role, label or text a user sees, act with user-event, and assert on what appears on screen. That keeps the test honest when the internals change. Do not shallow render, do not reach into state, and do not snapshot a whole page, because every snapshot is a test that fails on a CSS class. Mock the network at its boundary, a fetch stub or a request handler, not the hooks you wrote. Cover the three states that actually break: loading, error, empty.",
  "code": r'''import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { SearchBox } from "./SearchBox";

test("sends what the user typed", async () => {
  const onSearch = vi.fn();
  render(<SearchBox onSearch={onSearch} />);

  await userEvent.type(screen.getByLabelText("Search orders"), "1001");
  await userEvent.click(screen.getByRole("button", { name: "Search" }));

  expect(onSearch).toHaveBeenCalledWith("1001");
});

test("shows the error the server returned", async () => {
  vi.stubGlobal("fetch", () =>
    Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) })
  );
  render(<OrderList />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Could not load");
}'''},
]

PAGE["concepts"].extend(MORE)

PAGE["mistakes"].extend([
 {"title": "Deriving state in an effect",
  "wrong": "const [total, setTotal] = useState(0);\nuseEffect(() => setTotal(items.reduce((s, i) => s + i.price, 0)), [items]);",
  "right": "const total = items.reduce((s, i) => s + i.price, 0);",
  "why": "The effect version renders once with the old total, then again with the new one, so the screen shows a stale number for a frame and any test that reads it right after a change is flaky. It also adds a second source of truth that can be set to something the items do not support. If the computation is expensive, wrap it in useMemo. State is for what the user did, not for what you can calculate."},
 {"title": "A new object in a context value on every render",
  "wrong": "<CartContext.Provider value={{ items, add }}>{children}</CartContext.Provider>",
  "right": "const value = useMemo(() => ({ items, add }), [items, add]);\nreturn <CartContext.Provider value={value}>{children}</CartContext.Provider>;",
  "why": "Context compares the value by reference. A fresh object literal is a new reference every render, so every consumer re-renders whenever the provider does, even when nothing they use changed, and React.memo below them cannot help. Memoise the value, or split one context per concern so a change to the cart does not wake the theme consumers."},
 {"title": "Calling a hook after an early return",
  "wrong": "function Panel({ user }) {\n  if (!user) return <p>Sign in</p>;\n  const [open, setOpen] = useState(false);\n  return <section>{open ? user.name : null}</section>;\n}",
  "right": "function Panel({ user }) {\n  const [open, setOpen] = useState(false);\n  if (!user) return <p>Sign in</p>;\n  return <section>{open ? user.name : null}</section>;\n}",
  "why": "React tracks hooks by the order they are called. A render that returns before a hook changes the order for every hook after it, and React throws a hooks-order error as soon as the branch flips. Call every hook unconditionally at the top of the component, then branch in the returned elements."},
])

PAGE["interview"].extend([
 {"q": "What is the difference between useEffect and useLayoutEffect?",
  "a": "useEffect runs after the browser paints; useLayoutEffect runs after the DOM is updated and before the paint, synchronously. Use the layout version only when you must measure an element and correct something in the same frame, such as position or scroll. It blocks paint, so anything that does not read layout belongs in useEffect, and it does not run during server rendering."},
 {"q": "When would you use useReducer instead of useState?",
  "a": "When several fields change together, when the next state depends on the previous in more than one way, or when the transitions deserve names. A reducer keeps those rules in one pure function you can test on its own, and dispatch is stable, which makes it easy to pass down. For a single independent value, useState is less code."},
 {"q": "How do you share logic between components without sharing state?",
  "a": "A custom hook: a function starting with use that calls other hooks. Each caller gets its own state from the same implementation. If the components must see the same value, the state has to be lifted to a common parent and passed as props, or put in context, because a hook call is per component."},
 {"q": "What does an error boundary catch, and what does it miss?",
  "a": "It catches errors thrown during render, in lifecycle methods and in constructors, and renders a fallback instead of unmounting the tree. It does not catch errors in event handlers, in async callbacks, in the boundary itself, or in server-side rendering. Those need try/catch and a reporting call, and the boundary is still the place that keeps one broken widget from blanking the page."},
 {"q": "Why does React call my component twice in development?",
  "a": "StrictMode runs each component body, and each effect setup and cleanup, twice to surface impure renders and effects that do not clean up after themselves. It is a development check only. If the second call causes a visible problem, a duplicate request, a doubled counter, the render has a side effect and the fix is to move it into an event handler or an effect with cleanup."},
 {"q": "A filter over 5,000 rows feels laggy while typing. What do you do?",
  "a": "Keep the input state urgent and let the list lag: useDeferredValue on the query, or useTransition around the update that renders the list, so React can interrupt the expensive render. Then reduce the work itself: memoise the rows, virtualise the list so only visible rows render, and make sure the filter is not recreating every row on each keystroke."},
 {"q": "Why should derived values not live in state?",
  "a": "Because state is a second source of truth. It drifts from the data it was computed from, and the usual repair, an effect that recomputes it, renders one frame late and can loop. Compute it during render, which is always consistent, and reach for useMemo when the computation is expensive."},
 {"q": "How do you test a React component?",
  "a": "Render it, query by role, label or text, interact with user-event, and assert on the rendered output, with the network mocked at the fetch boundary. That tests behaviour rather than implementation, so refactors do not break the test. Cover loading, error and empty states, since those are the paths that break in production."},
])
