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
  {
   'name': 'A component is a function that returns UI',
   'body': 'Every component is a function that takes one argument, props, and returns elements. Props are read-only: the parent owns the data, so a component that writes to what it was given changes the parent\'s state without a render, which is the same bug as mutating state. Reuse comes from composition, not inheritance: a component takes children or a slot and the parent decides what goes in it, so a Card does not need to know whether it wraps an order or a user. Keep the function small enough that its whole output is visible in one screen, and pass data down explicitly rather than importing it inside, because an explicit prop is the only thing a reader can trace. The mistake it prevents is the tree where a value appears from nowhere and nobody can say which component changed it. In the listing below the page passes a callback down and a slot in through children, and the row formats money with a function defined in the same file, so nothing in it is imported from a name the reader has to go and find. The tell in review is a prop called data, or a component that imports the store directly.',
   'code': 'import { useState } from "react";\n\nfunction formatMoney(cents) {\n  return `$${(cents / 100).toFixed(2)}`;\n}\n\nfunction OrderRow({ order, onOpen }) {\n  return (\n    <li className="row">\n      <button type="button" onClick={() => onOpen(order.id)}>\n        {order.id} · {formatMoney(order.totalCents)}\n      </button>\n    </li>\n  );\n}\n\nfunction OrderList({ orders, onOpen, children }) {\n  return (\n    <section>\n      <h2>Orders</h2>\n      {children}\n      <ul>\n        {orders.map((order) => (\n          <OrderRow key={order.id} order={order} onOpen={onOpen} />\n        ))}\n      </ul>\n    </section>\n  );\n}\n\nexport default function OrdersPage() {\n  const [opened, setOpened] = useState(null);\n  const orders = [\n    { id: "o_4471", totalCents: 4990 },\n    { id: "o_4472", totalCents: 12900 },\n  ];\n  return (\n    <OrderList orders={orders} onOpen={setOpened}>\n      <p>{opened ? `Open: ${opened}` : "No order open"}</p>\n    </OrderList>\n  );\n}',
  },
  {
   'name': 'State and re-render: a snapshot, not a variable',
   'body': 'State is a value React holds between renders. The setter schedules a re-render with a new value; it does not change the variable in the render that is already running, so reading state straight after setting it gives the old value. That is not a quirk to work around, it is the model: the component body is a snapshot of one state, and everything inside it, closures included, sees that snapshot. Two consequences follow. Several setters in one event are batched into a single re-render, so the value they each read is the value at the start of the event. And when the next value depends on the previous one, use the updater form, which receives the latest state rather than the snapshot. The mistake it prevents is the counter that adds one per click because both setters computed from zero, or the list that loses an item because two handlers each spread the same stale array. The listing below runs both versions and prints what each produced: the wrong one ends at one, the right one at two.',
   'code': 'import { useState } from "react";\n\nexport default function Counter() {\n  const [count, setCount] = useState(0);\n  const [log, setLog] = useState([]);\n\n  function record(text) {\n    setLog((rows) => [...rows, { id: rows.length, text }]);\n  }\n\n  function addTwiceWrong() {\n    setCount(count + 1);        // both read the snapshot: 0 + 1\n    setCount(count + 1);        // so the result is 1, not 2\n    record(`wrong: two setters from count ${count}`);\n  }\n\n  function addTwiceRight() {\n    setCount((c) => c + 1);     // the updater receives the latest value\n    setCount((c) => c + 1);     // so this one sees the first update\n    record("right: two updaters");\n  }\n\n  return (\n    <div>\n      <p>count {count}</p>\n      <button onClick={addTwiceWrong}>add twice (wrong)</button>\n      <button onClick={addTwiceRight}>add twice (right)</button>\n      <ol>\n        {log.map((row) => (\n          <li key={row.id}>{row.text}</li>\n        ))}\n      </ol>\n    </div>\n  );\n}',
  },
  {
   'name': 'Effects: synchronising with the outside world',
   'body': 'An effect runs after the browser has painted, and it exists for things outside React: a subscription, a timer, a socket, a network call, a manual measurement. The dependency array decides when it re-runs, and the function it returns is the cleanup, which runs before the next run and on unmount. Three rules cover almost every bug. Every effect that creates something must clean it up, or the timer keeps firing after the component is gone. Every value the effect reads belongs in the array, or the effect closes over an old render and reads yesterday\'s props. And if the code was caused by a click, it belongs in the handler, not in an effect: an effect that fires on a state change the user just made is usually a handler in disguise. The mistake it prevents is the search box whose slow response lands after a fast one and replaces the newer results, and the timer that keeps calling setState on an unmounted component. The listing has both: an interval with its cleanup, and a fetch that aborts when the query changes.',
   'code': 'import { useEffect, useState } from "react";\n\nfunction useClock() {\n  const [now, setNow] = useState(() => new Date());\n  useEffect(() => {\n    const id = setInterval(() => setNow(new Date()), 1000);\n    return () => clearInterval(id);   // without this the timer outlives the component\n  }, []);\n  return now;\n}\n\nfunction SearchBox() {\n  const [q, setQ] = useState("");\n  const [rows, setRows] = useState([]);\n  const [status, setStatus] = useState("idle");\n\n  useEffect(() => {\n    if (q.trim() === "") {\n      setRows([]);\n      setStatus("idle");\n      return;\n    }\n    const controller = new AbortController();\n    setStatus("loading");\n    fetch(`/api/orders?q=${encodeURIComponent(q)}`, { signal: controller.signal })\n      .then((res) => {\n        if (!res.ok) throw new Error(`status ${res.status}`);\n        return res.json();\n      })\n      .then((data) => {\n        setRows(data);\n        setStatus("ready");\n      })\n      .catch((err) => {\n        if (err.name === "AbortError") return;   // a cancelled request is not an error\n        setRows([]);\n        setStatus("error");\n      });\n    return () => controller.abort();   // a slow earlier response cannot overwrite a newer one\n  }, [q]);\n\n  return (\n    <div>\n      <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search orders" />\n      <p>{status}</p>\n      <ul>{rows.map((row) => <li key={row.id}>{row.id}</li>)}</ul>\n    </div>\n  );\n}\n\nexport default function Header() {\n  const now = useClock();\n  return (\n    <header>\n      <time dateTime={now.toISOString()}>{now.toLocaleTimeString()}</time>\n      <SearchBox />\n    </header>\n  );\n}',
  },
  {
   'name': 'Lists, keys and reconciliation',
   'body': 'React compares the previous tree with the new one to decide what to change, and for a list it uses the key to decide which element is which. A key from your data lets React move a row instead of rebuilding it, so the DOM node, its focus, its scroll position and any component state inside it follow the item through a reorder. An index key says the row at position 3 is always the same row, which is true until something is inserted, removed or sorted, and then every row below the change is handed the wrong state. The failure is specific and easy to miss in review: type into the third row\'s input, insert a row at the top, and the text appears in a different row because React reused the nodes by position. Keys must be stable, unique among siblings and not derived from the render, so a random value or an index is not a key. The listing inserts at the front of a list whose inputs hold their own state, which is the smallest case that shows the difference; swap the key to the index and the typed text jumps.',
   'code': 'import { useState } from "react";\n\nfunction Row({ item, onRename }) {\n  return (\n    <li>\n      <label>\n        {item.id}\n        <input value={item.name} onChange={(e) => onRename(item.id, e.target.value)} />\n      </label>\n    </li>\n  );\n}\n\nexport default function ItemList() {\n  const [items, setItems] = useState([\n    { id: "a", name: "first" },\n    { id: "b", name: "second" },\n  ]);\n\n  function rename(id, name) {\n    setItems((rows) => rows.map((row) => (row.id === id ? { ...row, name } : row)));\n  }\n\n  function insertAtTop() {\n    const id = `n${items.length}`;\n    setItems((rows) => [{ id, name: "" }, ...rows]);\n  }\n\n  return (\n    <div>\n      <button onClick={insertAtTop}>insert at top</button>\n      <ul>\n        {/* key={item.id}: the input follows its item. key={index}: it stays at its position\n            and the text you typed appears in whichever row is now third. */}\n        {items.map((item) => (\n          <Row key={item.id} item={item} onRename={rename} />\n        ))}\n      </ul>\n    </div>\n  );\n}',
  },
  {
   'name': 'Forms: controlled or uncontrolled',
   'body': 'A controlled input takes its value from state and reports every change, so the component is the only source of truth: validation, dependent fields and a reset are all ordinary state work. An uncontrolled input keeps its value in the DOM and you read it on submit with a ref or a FormData, which is less code for a large form and the only option for a file input. Pick one per field and do not mix them, because a field that is sometimes controlled and sometimes not throws React\'s warning and behaves unpredictably. Two details turn a form that works into one that holds up. Disable the submit button while the request is in flight, so a second tap cannot create a second order, and derive the disabled state from the request state rather than a flag set in three places. And validate on the client for speed, on the server for truth, then render the server\'s field errors in the same place the client\'s appear. The mistake it prevents is the double-submitted checkout and the form that silently loses everything the user typed after a failed request.',
   'code': 'import { useState } from "react";\n\nexport default function CheckoutForm({ onPlaceOrder }) {\n  const [email, setEmail] = useState("");\n  const [note, setNote] = useState("");\n  const [errors, setErrors] = useState({});\n  const [status, setStatus] = useState("idle");\n\n  async function handleSubmit(event) {\n    event.preventDefault();\n    const next = {};\n    if (!email.includes("@")) next.email = "Enter an email address";\n    setErrors(next);\n    if (Object.keys(next).length > 0) return;\n\n    setStatus("saving");\n    try {\n      await onPlaceOrder({ email, note });\n      setStatus("done");\n    } catch (err) {\n      setStatus("error");\n      setErrors(err.fieldErrors ?? { form: "Could not place the order" });\n      // the typed values stay: do not reset the form on failure\n    }\n  }\n\n  return (\n    <form onSubmit={handleSubmit} noValidate>\n      <label>\n        Email\n        <input value={email} onChange={(e) => setEmail(e.target.value)} />\n      </label>\n      {errors.email && <p role="alert">{errors.email}</p>}\n\n      {/* uncontrolled on purpose: a long text field nobody validates while typing */}\n      <label>\n        Delivery note\n        <textarea defaultValue={note} onChange={(e) => setNote(e.target.value)} />\n      </label>\n\n      {errors.form && <p role="alert">{errors.form}</p>}\n      <button type="submit" disabled={status === "saving"}>\n        {status === "saving" ? "Placing order" : "Place order"}\n      </button>\n      {status === "done" && <p>Order placed.</p>}\n    </form>\n  );\n}',
  },
  {
   'name': 'Sharing state: lift it, or pass it through context',
   'body': 'When two components need the same value, move the state up to their closest common parent and pass it down as props. That is lifting state, and it keeps the data flow readable: one owner, explicit props. When the value is needed at many depths by components that are not related, context passes it down without threading it through every layer. Context is a transport, not a state manager: every consumer re-renders when the provider\'s value changes, so an object literal created in the provider\'s render is a new value on every render and re-renders the whole tree below it. Memoise the value, and split the context by how often each part changes, so a consumer that only reads the cart count does not re-render when a line item\'s quantity changes. The mistake it prevents is an app where typing in a search box re-renders the sidebar because they share one provider, and the fix everyone reaches for, memoising components everywhere, does not help while the value is still new each render. The listing splits state and actions into two providers and memoises both.',
   'code': 'import { createContext, useContext, useMemo, useState } from "react";\n\nconst CartState = createContext(null);\nconst CartActions = createContext(null);\n\nexport function CartProvider({ children }) {\n  const [lines, setLines] = useState([]);\n\n  // actions never change identity, so consumers of CartActions do not re-render\n  const actions = useMemo(\n    () => ({\n      add: (sku, priceCents) =>\n        setLines((rows) => [...rows, { id: `${sku}-${rows.length}`, sku, priceCents, qty: 1 }]),\n      remove: (id) => setLines((rows) => rows.filter((row) => row.id !== id)),\n    }),\n    [],\n  );\n\n  // state changes on every add, so only the components that read lines subscribe to it\n  const state = useMemo(() => ({ lines, count: lines.length }), [lines]);\n\n  return (\n    <CartActions.Provider value={actions}>\n      <CartState.Provider value={state}>{children}</CartState.Provider>\n    </CartActions.Provider>\n  );\n}\n\nexport function useCartState() {\n  const value = useContext(CartState);\n  if (value === null) throw new Error("useCartState must be used inside CartProvider");\n  return value;\n}\n\nexport function useCartActions() {\n  const value = useContext(CartActions);\n  if (value === null) throw new Error("useCartActions must be used inside CartProvider");\n  return value;\n}\n\nexport function CartBadge() {\n  const { count } = useCartState();      // re-renders when lines change\n  return <span>{count}</span>;\n}\n\nexport function AddButton({ sku, priceCents }) {\n  const { add } = useCartActions();      // never re-renders because of a cart change\n  return <button onClick={() => add(sku, priceCents)}>Add {sku}</button>;\n}',
  },
  {
   'name': 'Performance: memo, useMemo, useCallback',
   'body': 'A re-render is cheap until the tree is large: four hundred rows, an expensive derivation, a chart that redraws. React.memo tells React to skip a component whose props are equal, and it compares props by reference, so it only helps when those props are stable between renders. That is what useCallback and useMemo are for: they keep a function or an object the same identity while their inputs do not change. The order matters. Measure first with the Profiler, find the component that renders and the reason it rendered, fix the unstable identity, then wrap. Doing it the other way is how a codebase ends up with useMemo around every addition and still feels slow, because the real cost was a context value created fresh on every render or a list that renders a thousand rows nobody can see. The mistake it prevents is memoisation applied everywhere as a habit, which adds dependency arrays that can be wrong and makes the code slower to read without making it faster to run. The listing has the shape that works: a memoised row, a stable callback, one memoised total, and virtualisation left to a library.',
   'code': 'import { memo, useCallback, useMemo, useState } from "react";\n\nconst ORDER_ROWS = Array.from({ length: 400 }, (_, i) => ({\n  id: `o_${1000 + i}`,\n  totalCents: 1200 + i * 37,\n  status: i % 3 === 0 ? "paid" : "pending",\n}));\n\nconst Row = memo(function Row({ order, onOpen }) {\n  return (\n    <li>\n      <button type="button" onClick={() => onOpen(order.id)}>\n        {order.id} · {(order.totalCents / 100).toFixed(2)} · {order.status}\n      </button>\n    </li>\n  );\n});\n\nexport default function OrdersTable() {\n  const [filter, setFilter] = useState("");\n  const [opened, setOpened] = useState(null);\n\n  // stable identity, so memo on Row can actually skip\n  const onOpen = useCallback((id) => setOpened(id), []);\n\n  const visible = useMemo(\n    () => ORDER_ROWS.filter((row) => row.id.includes(filter) || row.status === filter),\n    [filter],\n  );\n\n  // expensive enough to be worth caching: four hundred reductions per keystroke otherwise\n  const totalCents = useMemo(\n    () => visible.reduce((sum, row) => sum + row.totalCents, 0),\n    [visible],\n  );\n\n  return (\n    <section>\n      <input value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter" />\n      <p>\n        {visible.length} rows · {(totalCents / 100).toFixed(2)}\n        {opened ? ` · open ${opened}` : ""}\n      </p>\n      <ul>\n        {visible.map((order) => (\n          <Row key={order.id} order={order} onOpen={onOpen} />\n        ))}\n      </ul>\n    </section>\n  );\n}',
  },
  {
   'name': 'Data fetching: loading, error and the race',
   'body': 'Fetching in an effect is fine for a prototype and wrong for a product. A product needs four things an effect does not give you: a loading state, an error state with a retry, a cancellation path, and protection against a slow earlier response overwriting a newer one. The last one is the one people miss, because it only shows up on a bad network: the user types three characters, the first request is slow, the third is fast, the first lands last and the screen shows results for a query the input no longer contains. A hook that owns the request keeps those four in one place, and the component renders three states instead of two, with the empty state as a fourth because a successful response with no rows is not the same as loading. Past a prototype, a data library or a framework loader does this and adds caching and revalidation, which you will otherwise rebuild badly. The mistake it prevents is the flickering list that shows the previous search\'s rows under the new query, and the error that leaves stale data on screen with no message.',
   'code': 'import { useEffect, useState } from "react";\n\nexport function useOrders(query) {\n  const [state, setState] = useState({ status: "idle", rows: [], error: null });\n\n  useEffect(() => {\n    if (query.trim() === "") {\n      setState({ status: "idle", rows: [], error: null });\n      return;\n    }\n    const controller = new AbortController();\n    setState((prev) => ({ ...prev, status: "loading" }));\n\n    fetch(`/api/orders?q=${encodeURIComponent(query)}`, { signal: controller.signal })\n      .then((res) => {\n        if (!res.ok) throw new Error(`status ${res.status}`);\n        return res.json();\n      })\n      .then((rows) => setState({ status: "ready", rows, error: null }))\n      .catch((error) => {\n        if (error.name === "AbortError") return;\n        setState({ status: "error", rows: [], error });\n      });\n\n    return () => controller.abort();\n  }, [query]);\n\n  return state;\n}\n\nexport default function OrderSearch() {\n  const [query, setQuery] = useState("");\n  const { status, rows, error } = useOrders(query);\n\n  return (\n    <section>\n      <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search" />\n\n      {status === "loading" && <p aria-busy="true">Loading orders</p>}\n\n      {status === "error" && (\n        <div role="alert">\n          <p>Could not load orders: {error.message}</p>\n          <button onClick={() => setQuery((q) => `${q} `)}>Retry</button>\n        </div>\n      )}\n\n      {status === "ready" && rows.length === 0 && <p>No orders match.</p>}\n\n      {status === "ready" && rows.length > 0 && (\n        <ul>{rows.map((row) => <li key={row.id}>{row.id}</li>)}</ul>\n      )}\n    </section>\n  );\n}',
  },
  {
   'name': 'Render is pure: what React calls, and when',
   'body': 'React calls your function to get elements, compares the result with the previous tree, and commits the difference to the DOM. The call itself has to be pure: no writes to props, no mutation of values created outside the function, no side effects, because React may call it more than once for the same state and may throw the result away. StrictMode runs every component body twice in development to surface exactly that, and concurrent rendering can start a render, be interrupted and restart it. So a fetch in the body fires twice, a counter incremented in the body counts twice, and a value mutated in the body is mutated twice. Side effects belong in event handlers, where they happen once per user action, or in effects, where React controls the timing. The mistake it prevents is the page-view request that doubles and the analytics event that counts every render, both of which look like a backend problem until someone reads the component. The listing keeps the render pure, does the request in a handler, and computes the total from props on every render instead of storing it.',
   'code': 'import { useState } from "react";\n\n// pure: same props in, same elements out, nothing written outside the function\nexport function OrderTotal({ lines }) {\n  const totalCents = lines.reduce((sum, line) => sum + line.priceCents * line.qty, 0);\n  return <p>{(totalCents / 100).toFixed(2)}</p>;\n}\n\nexport function SaveButton({ draft, onSave }) {\n  const [busy, setBusy] = useState(false);\n\n  async function handleClick() {\n    setBusy(true);\n    try {\n      await onSave(draft);          // an event handler runs once per click\n    } finally {\n      setBusy(false);\n    }\n  }\n\n  return (\n    <button type="button" onClick={handleClick} disabled={busy}>\n      {busy ? "Saving" : "Save"}\n    </button>\n  );\n}\n\n// the bug StrictMode is there to show: a request in the component body runs twice\nexport function PageViewTracker({ path }) {\n  // fetch(`/api/page-view?path=${path}`);        <- never do this in a render\n  return <span>{path}</span>;\n}\n\nexport default function Editor({ draft, onSave, lines }) {\n  return (\n    <section>\n      <OrderTotal lines={lines} />\n      <SaveButton draft={draft} onSave={onSave} />\n      <PageViewTracker path="/orders/new" />\n    </section>\n  );\n}',
  },
  {
   'name': 'useRef: a box that survives renders and does not cause one',
   'body': 'useRef returns the same mutable object on every render, with the value under current. Writing to it does not schedule a render, which makes it the right home for things the screen does not display: a DOM node, a timer id, an AbortController, a socket, the previous value of a prop. It is the wrong home for anything the UI must reflect, because nothing re-renders when it changes and the screen quietly disagrees with the value. Refs are also how you reach an element to focus it, scroll it or measure it; forwardRef is how a component hands a ref down to the DOM node it renders, and useImperativeHandle narrows what the parent can do with it. One rule keeps refs predictable: do not read or write current during render, because a render may run twice or be discarded. Read and write it in handlers and effects. The mistake it prevents is state used for a value the UI never shows, which re-renders the component on every keystroke for nothing, and a ref used for a value the UI does show, which leaves the screen one update behind.',
   'code': 'import { forwardRef, useEffect, useRef, useState } from "react";\n\nconst SearchInput = forwardRef(function SearchInput({ onSubmit }, ref) {\n  return <input ref={ref} onSubmit={onSubmit} aria-label="Search" />;\n});\n\nexport default function SearchBar() {\n  const inputRef = useRef(null);\n  const timerRef = useRef(null);\n  const [query, setQuery] = useState("");\n  const previous = useRef(query);\n\n  // focus on mount: a DOM node, not something the screen displays\n  useEffect(() => {\n    inputRef.current?.focus();\n    return () => clearTimeout(timerRef.current);\n  }, []);\n\n  useEffect(() => {\n    previous.current = query;      // written in an effect, read in the next render\n  }, [query]);\n\n  function handleChange(event) {\n    const next = event.target.value;\n    setQuery(next);\n    clearTimeout(timerRef.current);\n    timerRef.current = setTimeout(() => {\n      if (next.trim() !== "") console.log("search", next);\n    }, 300);\n  }\n\n  return (\n    <div>\n      <SearchInput ref={inputRef} onChange={handleChange} />\n      <p>\n        {query === "" ? "Type to search" : `now: ${query}`} · before: {previous.current}\n      </p>\n    </div>\n  );\n}',
  },
  {
   'name': 'useReducer: state that changes in named steps',
   'body': 'When one action changes several fields at once, or the next state depends on the previous one in more than one way, a reducer puts every transition in one function: state and an action in, the next state out. The component dispatches an intent and the reducer decides what it means, so the rules live in one place that can be tested without rendering anything, instead of being spread across five handlers. Dispatch has a stable identity across renders, so it travels down as a prop or through context without memoisation. useState is the same idea with a single unnamed transition; reach for useReducer when the state is a small machine, for a checkout, a wizard, a multi-field form, or anything that needs undo, because undo is a reducer with a history. The mistake it prevents is a form whose fields are updated by five handlers that each forget one invariant, so the state can reach combinations the UI cannot render, such as a step that is complete but has no data. The listing keeps a checkout in a reducer with a history stack and an undo.',
   'code': 'import { useReducer } from "react";\n\nconst initial = { step: "address", address: null, payment: null, history: [] };\n\nfunction reducer(state, action) {\n  switch (action.type) {\n    case "address":\n      return { ...state, step: "payment", address: action.address, history: [state, ...state.history] };\n    case "payment":\n      return { ...state, step: "review", payment: action.payment, history: [state, ...state.history] };\n    case "back":\n      return state.history[0] ?? state;\n    case "reset":\n      return initial;\n    default:\n      throw new Error(`unknown action: ${action.type}`);\n  }\n}\n\nexport default function Checkout() {\n  const [state, dispatch] = useReducer(reducer, initial);\n\n  return (\n    <section>\n      <p>step: {state.step}</p>\n      {state.step === "address" && (\n        <button onClick={() => dispatch({ type: "address", address: { city: "Pune" } })}>\n          Use saved address\n        </button>\n      )}\n      {state.step === "payment" && (\n        <button onClick={() => dispatch({ type: "payment", payment: { last4: "4242" } })}>\n          Use saved card\n        </button>\n      )}\n      {state.step === "review" && (\n        <p>\n          Ship to {state.address.city}, pay with card {state.payment.last4}\n        </p>\n      )}\n      <button onClick={() => dispatch({ type: "back" })} disabled={state.history.length === 0}>\n        Back\n      </button>\n      <button onClick={() => dispatch({ type: "reset" })}>Start again</button>\n    </section>\n  );\n}',
  },
  {
   'name': 'Custom hooks: logic shared, state not',
   'body': 'A custom hook is a function whose name starts with use and which calls other hooks. Two components calling useLocalStorage get two independent pieces of state from one implementation: the logic is shared and the data is not. That is the difference from a context or a module-level variable, and the reason a custom hook cannot share state between callers, however much it looks like it should. Extract one when two components duplicate an effect or a pair of state variables, and give it a narrow interface: a tuple for two values, an object once there are more than three. The rules of hooks apply inside it as they do anywhere: call hooks at the top level, never inside a condition, a loop or a callback, because React matches them by call order and a branch changes the order. The mistake it prevents is a hook that returns a new object every render, so the component using it re-renders everything below, and the copy-pasted effect in five components that each clean up slightly differently. The listing shares a storage hook and a debounce hook, and neither leaks state between the components that use it.',
   'code': 'import { useEffect, useState } from "react";\n\nexport function useLocalStorage(key, initialValue) {\n  const [value, setValue] = useState(() => {\n    const stored = window.localStorage.getItem(key);\n    return stored === null ? initialValue : JSON.parse(stored);\n  });\n\n  useEffect(() => {\n    window.localStorage.setItem(key, JSON.stringify(value));\n  }, [key, value]);\n\n  return [value, setValue];      // a tuple: two values, named by the caller\n}\n\nexport function useDebounced(value, delayMs) {\n  const [debounced, setDebounced] = useState(value);\n  useEffect(() => {\n    const id = setTimeout(() => setDebounced(value), delayMs);\n    return () => clearTimeout(id);\n  }, [value, delayMs]);\n  return debounced;\n}\n\nexport function FilterBox({ onSearch }) {\n  const [text, setText] = useLocalStorage("orders.filter", "");\n  const debounced = useDebounced(text, 300);\n\n  useEffect(() => {\n    onSearch(debounced);\n  }, [debounced, onSearch]);\n\n  return <input value={text} onChange={(e) => setText(e.target.value)} aria-label="Filter" />;\n}\n\nexport function NotesBox() {\n  const [note, setNote] = useLocalStorage("orders.note", "");\n  // a different key and a different piece of state: the hook shares the code, not the data\n  return <textarea value={note} onChange={(e) => setNote(e.target.value)} />;\n}',
  },
  {
   'name': 'Error boundaries: the render that throws',
   'body': 'An error thrown during render unmounts the whole tree unless a boundary above it catches it, which is why one broken widget can blank an entire page. A boundary is a class component with static getDerivedStateFromError, which returns the state that renders the fallback, and componentDidCatch, where you report the error with its component stack. There is no hook equivalent, so every app has at least one class in it. Place them at the route level and around any panel that can fail on its own, and give the fallback a retry that resets the boundary\'s state, or the user is stuck on an error screen until a reload. Boundaries catch errors in render, in lifecycle methods and in constructors. They do not catch errors in event handlers, in async code such as a rejected promise, or in the boundary itself, so those still need a try/catch and a report, and a boundary cannot save you from a failed fetch that was never awaited. The mistake it prevents is the dashboard that goes white because one chart received a null, and the error that is swallowed by an empty catch so nobody ever sees it.',
   'code': 'import { Component } from "react";\n\nexport class ErrorBoundary extends Component {\n  constructor(props) {\n    super(props);\n    this.state = { error: null };\n    this.reset = this.reset.bind(this);\n  }\n\n  static getDerivedStateFromError(error) {\n    return { error };                 // render the fallback on the next pass\n  }\n\n  componentDidCatch(error, info) {\n    // report to the error service with the component stack, not just the message\n    console.error("render failed", error.message, info.componentStack);\n  }\n\n  reset() {\n    this.setState({ error: null });\n  }\n\n  render() {\n    if (this.state.error) {\n      return (\n        <div role="alert">\n          <p>This panel could not load.</p>\n          <button onClick={this.reset}>Try again</button>\n        </div>\n      );\n    }\n    return this.props.children;\n  }\n}\n\nfunction RevenueChart({ series }) {\n  if (!series) throw new Error("series is required");\n  const peak = Math.max(...series);\n  return <p>peak {peak}</p>;\n}\n\nexport default function Dashboard({ series }) {\n  return (\n    <main>\n      <ErrorBoundary>\n        <RevenueChart series={series} />\n      </ErrorBoundary>\n      <p>The rest of the page keeps working.</p>\n    </main>\n  );\n}',
  },
  {
   'name': 'useLayoutEffect: measure before the browser paints',
   'body': 'useEffect runs after the browser has painted, which is right for a subscription or a request and wrong when you must measure an element and correct its position first. useLayoutEffect runs after React has changed the DOM but before the paint, so a measurement and the state update it causes land in the same frame and the user never sees the element in its wrong place. That is the whole use case: reading layout, then setting state that depends on it. It blocks paint while it runs, so it belongs to measurement and positioning, not to data, and a slow one makes the page feel heavy. It does not run during server rendering, which is why React warns about it there, and why a component that uses it needs a client boundary or a guard. The mistake it prevents is the tooltip that appears at the top left for one frame and then jumps to the cursor, and the textarea that resizes visibly in two steps every time it opens. The listing measures a button and places a panel under it before the frame is shown.',
   'code': 'import { useLayoutEffect, useRef, useState } from "react";\n\nexport default function Tooltip({ label, children }) {\n  const anchorRef = useRef(null);\n  const [position, setPosition] = useState(null);\n\n  useLayoutEffect(() => {\n    const rect = anchorRef.current.getBoundingClientRect();\n    // measured before paint, so the panel never appears at the wrong place first\n    setPosition({ left: rect.left, top: rect.bottom + 6 });\n  }, [label]);\n\n  return (\n    <div>\n      <button ref={anchorRef} type="button">\n        {children}\n      </button>\n      {position && (\n        <div\n          role="tooltip"\n          style={{ position: "fixed", left: position.left, top: position.top }}\n        >\n          {label}\n        </div>\n      )}\n    </div>\n  );\n}\n\nexport function AutoSizeTextarea({ value, onChange }) {\n  const ref = useRef(null);\n\n  useLayoutEffect(() => {\n    const el = ref.current;\n    el.style.height = "auto";           // reset, measure, then set: one frame, no flicker\n    el.style.height = `${el.scrollHeight}px`;\n  }, [value]);\n\n  return <textarea ref={ref} value={value} onChange={onChange} rows={1} />;\n}',
  },
  {
   'name': 'Code splitting: lazy, Suspense and the fallback',
   'body': 'A bundle that ships the whole app delays the first screen, and most of it is code the user has not asked for yet: an editor, a chart library, an admin panel. React.lazy takes a dynamic import and gives you a component that fetches its chunk the first time it renders, and Suspense shows a fallback while that chunk is in flight. Split at route boundaries and around heavy widgets, not around every small component, because each chunk is another request and another chance to be slow on a phone. Two details bite. A named export needs a mapping to a default, because lazy expects a module whose default is the component. And a failed chunk load throws, so the Suspense boundary needs an error boundary above it or a flaky network leaves the user on a spinner that never ends. Frameworks that own routing, Next.js among them, already split per route, so there the work is choosing what else is heavy. The mistake it prevents is the four-megabyte first load that makes the login screen take six seconds, and the split that nobody notices because the fallback is an empty div and the page shifts when the chunk lands.',
   'code': 'import { Suspense, lazy, useState } from "react";\n\n// a named export needs a mapping: lazy wants module.default to be the component\nconst Editor = lazy(() =>\n  import("./Editor.js").then((mod) => ({ default: mod.Editor })),\n);\n\nconst Chart = lazy(() => import("./Chart.js"));   // default export\n\nfunction Loading({ label }) {\n  return <p aria-busy="true">{label}</p>;\n}\n\nexport default function ReportPage() {\n  const [showEditor, setShowEditor] = useState(false);\n\n  return (\n    <section>\n      <h1>Report</h1>\n\n      <Suspense fallback={<Loading label="Loading chart" />}>\n        <Chart series={[3, 9, 4]} />\n      </Suspense>\n\n      <button onClick={() => setShowEditor((open) => !open)}>\n        {showEditor ? "Hide editor" : "Edit report"}\n      </button>\n\n      {showEditor && (\n        <Suspense fallback={<Loading label="Loading editor" />}>\n          <Editor initialText="Q4 summary" />\n        </Suspense>\n      )}\n    </section>\n  );\n}',
  },
  {
   'name': 'Keeping typing smooth: deferred values and transitions',
   'body': 'Typing into a filter that re-renders five thousand rows feels laggy because the input and the list render in the same pass, so every keystroke waits for the list. useDeferredValue gives you a lagging copy of a value: the input updates immediately from the real value and the expensive list renders from the older one, then catches up when React has time. useTransition marks a state update as non-urgent and gives you a pending flag while React works on it, which is the same idea when the slow value is the state itself rather than a prop. Both let React interrupt the expensive render to keep the urgent one responsive, and neither makes the slow component fast: the list still takes the same time to render, it just stops blocking the keystroke. So measure first, and if the list is the problem, virtualise it. The mistake it prevents is the search box that drops characters on a mid-range phone, which people blame on React and fix by debouncing the input, making the box feel broken rather than slow. The listing defers the list and shows the pending state.',
   'code': 'import { useDeferredValue, useMemo, useState, useTransition } from "react";\n\nconst ROWS = Array.from({ length: 5000 }, (_, i) => ({ id: `o_${1000 + i}`, note: `order ${i}` }));\n\nfunction HeavyList({ rows, query }) {\n  const visible = useMemo(\n    () => rows.filter((row) => row.id.includes(query) || row.note.includes(query)),\n    [rows, query],\n  );\n  return <ul>{visible.map((row) => <li key={row.id}>{row.note}</li>)}</ul>;\n}\n\nexport default function Filter() {\n  const [query, setQuery] = useState("");\n  const [pending, startTransition] = useTransition();\n  const deferredQuery = useDeferredValue(query);\n  const stale = query !== deferredQuery;\n\n  return (\n    <section>\n      <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Filter" />\n      <button onClick={() => startTransition(() => setQuery(""))}>Clear</button>\n      <p>{pending || stale ? "Filtering" : `${deferredQuery.length} characters`}</p>\n      <div style={{ opacity: stale ? 0.6 : 1 }}>\n        <HeavyList rows={ROWS} query={deferredQuery} />\n      </div>\n    </section>\n  );\n}',
  },
  {
   'name': 'Derived state: compute it, do not store it',
   'body': 'If a value can be worked out from props or state, computing it during render is always correct and never stale. Copying it into state creates a second source of truth, and the usual repair, an effect that sets it when the source changes, renders one frame behind and can loop when the effect writes state that the effect depends on. Store what the user did: a selection, a draft, a toggle, a filter. Derive the rest: a total from lines, a filtered list from rows and a query, a count from items, a validity flag from fields. When the derivation is expensive, wrap it in useMemo, which is a cache keyed on its inputs, not a copy: it recomputes when the inputs change and cannot drift. The one legitimate case for state from props is a value the user can edit that starts from the prop, and even then the prop becomes the initial value, not a value to sync. The mistake it prevents is the total that shows the previous cart for a frame, the badge that stays at three after an item is removed, and the effect that fights the user\'s edits by resetting them whenever the prop changes.',
   'code': 'import { useMemo, useState } from "react";\n\nconst LINES = [\n  { sku: "tea", priceCents: 450, qty: 2 },\n  { sku: "mug", priceCents: 1200, qty: 1 },\n];\n\nexport default function Cart() {\n  const [lines, setLines] = useState(LINES);\n  const [query, setQuery] = useState("");\n\n  // derived on every render: no state, no effect, nothing to keep in sync\n  const visible = lines.filter((line) => line.sku.includes(query));\n  const totalCents = visible.reduce((sum, line) => sum + line.priceCents * line.qty, 0);\n  const isEmpty = lines.length === 0;\n\n  // the same derivation, cached because the reduce is over a large array in the real app\n  const taxCents = useMemo(\n    () => Math.round(visible.reduce((sum, line) => sum + line.priceCents * line.qty, 0) * 0.18),\n    [visible],\n  );\n\n  function setQty(sku, qty) {\n    setLines((rows) => rows.map((row) => (row.sku === sku ? { ...row, qty } : row)));\n  }\n\n  return (\n    <section>\n      <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Filter lines" />\n      <ul>\n        {visible.map((line) => (\n          <li key={line.sku}>\n            {line.sku} × {line.qty}\n            <button onClick={() => setQty(line.sku, line.qty + 1)}>+</button>\n          </li>\n        ))}\n      </ul>\n      <p>\n        {(totalCents / 100).toFixed(2)} plus {(taxCents / 100).toFixed(2)} tax\n      </p>\n      {isEmpty && <p>Your cart is empty.</p>}\n    </section>\n  );\n}',
  },
  {
   'name': 'Testing a component the way a user uses it',
   'body': 'Render the component with the props a real parent would pass, find elements by the role, label or text a user sees, act with user-event, and assert on what appears on screen. That keeps the test honest when the internals change, because a refactor that keeps the behaviour keeps the test passing. Do not shallow render, do not reach into component state, and do not snapshot a whole page, since every snapshot becomes a test that fails on a CSS class and gets updated without being read. Mock the network at its boundary, a fetch stub or a request handler, never the hooks you wrote, because mocking your own hook tests the mock. Cover the four states that actually break: loading, error, empty and success, and cover the interaction that is easiest to get wrong, which is a second submit while the first is in flight. The mistake it prevents is a green suite over a broken page, where every test asserts that a component rendered and none asserts what the user can do. The listing tests a form\'s error state and its double-submit guard.',
   'code': 'import { render, screen } from "@testing-library/react";\nimport userEvent from "@testing-library/user-event";\nimport { expect, test, vi } from "vitest";\nimport CheckoutForm from "./CheckoutForm.js";\n\ntest("shows the server error and does not submit twice", async () => {\n  const user = userEvent.setup();\n  let calls = 0;\n  const onPlaceOrder = vi.fn(async () => {\n    calls += 1;\n    await new Promise((resolve) => setTimeout(resolve, 20));\n    throw Object.assign(new Error("declined"), { fieldErrors: { form: "Card declined" } });\n  });\n\n  render(<CheckoutForm onPlaceOrder={onPlaceOrder} />);\n\n  await user.type(screen.getByLabelText("Email"), "asha@example.com");\n  const submit = screen.getByRole("button", { name: "Place order" });\n\n  await user.click(submit);\n  await user.click(submit);                      // the second click must do nothing\n\n  expect(await screen.findByRole("alert")).toHaveTextContent("Card declined");\n  expect(calls).toBe(1);\n  expect(screen.getByLabelText("Email")).toHaveValue("asha@example.com");\n});\n\ntest("rejects an address with no at sign before calling the server", async () => {\n  const user = userEvent.setup();\n  const onPlaceOrder = vi.fn();\n  render(<CheckoutForm onPlaceOrder={onPlaceOrder} />);\n\n  await user.type(screen.getByLabelText("Email"), "asha");\n  await user.click(screen.getByRole("button", { name: "Place order" }));\n\n  expect(screen.getByRole("alert")).toHaveTextContent("Enter an email address");\n  expect(onPlaceOrder).not.toHaveBeenCalled();\n});',
  },
 ],
 'worked': [
  {
   'title': 'Search as you type, without the race',
   'problem': 'A filter box queries an API on every keystroke. Results arrive out of order, the loading spinner flickers, and an error leaves the old rows on screen with no message.',
   'steps': [
    {
     'text': 'Keep the query, the rows, the status and the error in one state object, so a render can never show an impossible combination.',
     'code': 'const [q, setQ] = useState("");\nconst [state, setState] = useState({ status: "idle", rows: [], error: null });',
    },
    {
     'text': 'Debounce the query before it reaches the effect, so typing does not fire a request per character.',
     'code': 'const dq = useDebounced(q, 300);      // a small custom hook\nuseEffect(() => { /* fetch dq */ }, [dq]);',
    },
    {
     'text': 'Abort the previous request in the effect cleanup, and ignore AbortError so the console stays clean.',
     'code': 'return () => ctl.abort();',
    },
    {
     'text': 'Render three states explicitly: skeleton while loading, a retry button on error, rows when ready.',
     'code': '{state.status === "loading" && <Skeleton />}\n{state.status === "error" && <Error onRetry={refetch} error={state.error} />}\n{state.status === "ready" && <Rows rows={state.rows} />}',
    },
    {
     'text': 'Prove it in the network panel: one request per pause, cancelled requests visible, and no stale rows after a slow response.',
     'code': '// type "react" fast: 1 request. Slow typing: 1 per pause, previous cancelled.',
    },
   ],
   'final': 'A filter that cannot show stale data, cannot flicker, and tells the user when it failed, in about thirty lines without a data library.',
  },
  {
   'title': 'A form that cannot double-submit',
   'problem': 'A checkout form submits, the request takes four seconds, the user taps again, and the order is placed twice. Validation errors also appear only after a full round trip.',
   'steps': [
    {
     'text': 'Make the submit button a function of the request state, so it is impossible to fire twice.',
     'code': 'const [saving, setSaving] = useState(false);\n<button type="submit" disabled={saving}>{saving ? "Placing order…" : "Place order"}</button>',
    },
    {
     'text': 'Validate on the client for speed, on the server for truth, and render the server\'s field errors in the same place.',
     'code': 'if (!form.checkValidity()) return;   // browser constraints\n// then map {field: message} from a 422 onto the inputs',
    },
    {
     'text': 'Use an idempotency key per submit attempt, so a retried request cannot create a second order.',
     'code': 'const key = useRef(crypto.randomUUID());\nfetch("/api/orders", { method: "POST", headers: { "Idempotency-Key": key.current }, body });',
    },
    {
     'text': 'On failure, keep the entered data and show what to fix; on success, navigate and clear the draft.',
     'code': 'catch (e) { setError(e.message); }        // do not reset the form\nfinally { setSaving(false); }',
    },
   ],
   'final': 'One order per intent, errors where the user is looking, and no lost input after a failed request.',
  },
  {
   'title': 'Finding and fixing a re-render storm',
   'problem': 'A dashboard with 400 rows re-renders every row on each keystroke in an unrelated filter, and typing feels slow on a mid-range Android.',
   'steps': [
    {
     'text': 'Measure before changing anything: the Profiler shows which components rendered and why.',
     'code': '// React DevTools -> Profiler -> record typing -> "why did this render?"\n// 400 Row renders per keystroke, reason: "parent rendered"',
    },
    {
     'text': 'Find the unstable value: a context provider passing a new object on every render, so every consumer re-renders.',
     'code': '// before\n<Ctx.Provider value={{ rows, filter }}>\n// after\nconst value = useMemo(() => ({ rows, filter }), [rows, filter]);',
    },
    {
     'text': 'Stabilise the callback props with useCallback, then wrap the row in React.memo so unchanged rows can skip.',
     'code': 'const onOpen = useCallback((id) => ..., [navigate]);\nconst Row = React.memo(RowBase);',
    },
    {
     'text': 'Re-measure and report the number, not the feeling.',
     'code': '// after: 1 Row render per keystroke for the row that changed;\n// typing latency 180ms -> 40ms on a Moto G.',
    },
   ],
   'final': 'A measured fix with a before and after, and no `useMemo` sprinkled on things that were never the problem.',
  },
  {
   'title': 'The interval that always read zero',
   'problem': 'A timer component counts seconds and calls a callback with the elapsed time, but the callback always receives zero. The code looks correct.',
   'steps': [
    {
     'text': 'Reproduce it: log the value the interval sees, and notice it is the value from the first render.',
     'code': 'useEffect(() => {\n  const id = setInterval(() => console.log(count), 1000);   // always 0\n  return () => clearInterval(id);\n}, []);',
    },
    {
     'text': 'Name the cause: the effect closed over the `count` from the render that created it, and an empty dependency array means it never re-created.',
     'code': '// the closure captured count = 0 and the effect never re-ran',
    },
    {
     'text': 'Fix it with an updater, so the interval reads the latest state rather than a captured one.',
     'code': 'setCount(c => c + 1);      // no need to read count at all',
    },
    {
     'text': 'Or, when you genuinely need the latest value inside a long-lived callback, keep it in a ref.',
     'code': 'const countRef = useRef(count);\ncountRef.current = count;   // updated every render\nsetInterval(() => cb(countRef.current), 1000);',
    },
   ],
   'final': 'A stale closure named, two correct fixes with the trade-off, and the reflex to ask "which render is this closure from" before adding a dependency.',
  },
 ],
 'mistakes': [
  {
   'title': 'Mutating state instead of replacing it',
   'wrong': 'items.push(newItem);\nsetItems(items);              // same array, no re-render',
   'right': 'setItems(items => [...items, newItem]);',
   'why': 'React compares the new state with the old by reference. Mutating the array keeps the same reference, so React concludes nothing changed and skips the render; worse, other components holding that array see the change without a render, so the UI shows data it never rendered. You find it as a list that updates only after an unrelated state change. Replace rather than mutate, at the level you change, and copy nested objects along the path.',
  },
  {
   'title': 'An effect with the wrong dependencies',
   'wrong': 'useEffect(() => { fetchOrders(userId); }, []);        // userId changes, nothing happens',
   'right': 'useEffect(() => { fetchOrders(userId); }, [userId]);',
   'why': 'The effect captured the values from the render that created it, so an empty array means it keeps the first values forever: a stale closure. You find it as a page that shows the previous user\'s data after switching accounts, or a filter that only works after a reload. Include every value the effect reads, and if that causes loops, the effect is doing something an event handler should do.',
  },
  {
   'title': 'Keying a list by index',
   'wrong': 'rows.map((r, i) => <Row key={i} row={r} />)',
   'right': 'rows.map(r => <Row key={r.id} row={r} />)',
   'why': 'With an index key, inserting or reordering makes React reuse DOM nodes by position, so component state attaches to the wrong row: text typed in one row jumps to another, animations fire on the wrong item, checkboxes tick the wrong box. You find it the first time a list is sorted or filtered. Use an id from the data, and if there is genuinely no id, generate one when the item is created rather than at render.',
  },
  {
   'title': 'Fetching in an effect with no cancellation',
   'wrong': 'useEffect(() => { fetch(url).then(r => r.json()).then(setRows); }, [url]);',
   'right': 'an AbortController in the effect, aborted in cleanup',
   'why': 'Every url change starts a request and none are cancelled, so a slow earlier response can land after a fast later one and overwrite it. You find it as a search box that shows results for the previous query, or a page that flickers between two datasets. Abort in cleanup, and ignore AbortError so the console does not fill with noise. For anything bigger than a prototype, a data library handles this and the caching you will want next.',
  },
  {
   'title': 'Wrapping everything in useMemo',
   'wrong': 'const total = useMemo(() => a + b, [a, b]);      // adding two numbers',
   'right': 'useMemo only for measured expensive work, or for identity that memo depends on',
   'why': 'useMemo and useCallback are not free: they add a dependency array that can be wrong, they add code to read, and they can cost more than the work they avoid. You find it as a codebase where every value is memoised and the app is still slow, because the real cost was a context value or a list of 400 rows. Measure with the Profiler, fix the identity problems, and leave simple derivations alone.',
  },
  {
   'title': 'Deriving state in an effect',
   'wrong': 'const [total, setTotal] = useState(0);\nuseEffect(() => setTotal(items.reduce((s, i) => s + i.price, 0)), [items]);',
   'right': 'const total = items.reduce((s, i) => s + i.price, 0);',
   'why': 'The effect version renders once with the old total, then again with the new one, so the screen shows a stale number for a frame and any test that reads it right after a change is flaky. It also adds a second source of truth that can be set to something the items do not support. If the computation is expensive, wrap it in useMemo. State is for what the user did, not for what you can calculate.',
  },
  {
   'title': 'A new object in a context value on every render',
   'wrong': '<CartContext.Provider value={{ items, add }}>{children}</CartContext.Provider>',
   'right': 'const value = useMemo(() => ({ items, add }), [items, add]);\nreturn <CartContext.Provider value={value}>{children}</CartContext.Provider>;',
   'why': 'Context compares the value by reference. A fresh object literal is a new reference every render, so every consumer re-renders whenever the provider does, even when nothing they use changed, and React.memo below them cannot help. Memoise the value, or split one context per concern so a change to the cart does not wake the theme consumers.',
  },
  {
   'title': 'Calling a hook after an early return',
   'wrong': 'function Panel({ user }) {\n  if (!user) return <p>Sign in</p>;\n  const [open, setOpen] = useState(false);\n  return <section>{open ? user.name : null}</section>;\n}',
   'right': 'function Panel({ user }) {\n  const [open, setOpen] = useState(false);\n  if (!user) return <p>Sign in</p>;\n  return <section>{open ? user.name : null}</section>;\n}',
   'why': 'React tracks hooks by the order they are called. A render that returns before a hook changes the order for every hook after it, and React throws a hooks-order error as soon as the branch flips. Call every hook unconditionally at the top of the component, then branch in the returned elements.',
  },
 ],
 'interview': [
  {
   'q': 'What is the difference between props and state?',
   'a': 'Props are given by the parent and are read-only; state is owned by the component and changing it schedules a re-render. If two components need the same value, it belongs in their common parent as state and travels down as props.',
  },
  {
   'q': 'Why does setState not update the variable immediately?',
   'a': 'State is a snapshot for a render. Calling the setter schedules a new render with the new value; the variable in the current render keeps the old one. That is why reading it straight after gives the previous value, and why updater functions exist: they receive the latest state.',
  },
  {
   'q': 'When does a component re-render?',
   'a': 'When its own state changes, when its parent re-renders, or when a context it consumes changes. Props that are equal by reference do not prevent a re-render unless the component is wrapped in React.memo.',
  },
  {
   'q': 'What is a stale closure and how do you fix it?',
   'a': 'A function captured values from the render that created it and is still being called later, so it reads old state. It shows up in intervals, subscriptions and effects with missing dependencies. The fixes are to add the dependency, use an updater function, or keep the latest value in a ref when the callback must stay stable.',
  },
  {
   'q': 'When should you use useEffect?',
   'a': 'Only to synchronise with something outside React: a subscription, a timer, a manual DOM measurement, a network request that is not handled by a data library. If the code is caused by a user event, it belongs in the handler, not in an effect.',
  },
  {
   'q': 'Why do keys matter?',
   'a': 'React uses keys to match elements between renders. A stable key lets it move a node instead of rebuilding it, so focus and component state follow the item. An index key breaks on insert or reorder, which is exactly when lists change.',
  },
  {
   'q': 'Context versus a state library?',
   'a': 'Context is a way to pass a value down without prop drilling, not a state manager: every consumer re-renders when the value changes. For low-frequency values like a theme or the signed-in user it is perfect. For frequent updates across a large tree I would use a store with selectors, or split the context so consumers only subscribe to what they need.',
  },
  {
   'q': 'How do you make a slow list fast?',
   'a': 'Measure first with the Profiler. Then stabilise identities so memo can work: memoise context values and callbacks, wrap rows in React.memo, and virtualise the list so only visible rows render. In that order, because memoising everything without fixing identity changes nothing.',
  },
  {
   'q': 'Controlled versus uncontrolled inputs?',
   'a': 'Controlled means the value lives in state and the component re-renders on each keystroke, which makes validation and dependent fields easy. Uncontrolled means the DOM holds the value and you read it on submit, which is less code for large forms and required for file inputs. I do not mix them in one field.',
  },
  {
   'q': 'How do you handle data fetching in React today?',
   'a': 'Not with a bare effect in a product. I use a data library or a framework loader so caching, revalidation, cancellation and error states are handled once, and I keep the UI explicit about loading, error and empty. A hand-written effect is fine for a prototype as long as it aborts on cleanup.',
  },
  {
   'q': 'What is the difference between useEffect and useLayoutEffect?',
   'a': 'useEffect runs after the browser paints; useLayoutEffect runs after the DOM is updated and before the paint, synchronously. Use the layout version only when you must measure an element and correct something in the same frame, such as position or scroll. It blocks paint, so anything that does not read layout belongs in useEffect, and it does not run during server rendering.',
  },
  {
   'q': 'When would you use useReducer instead of useState?',
   'a': 'When several fields change together, when the next state depends on the previous in more than one way, or when the transitions deserve names. A reducer keeps those rules in one pure function you can test on its own, and dispatch is stable, which makes it easy to pass down. For a single independent value, useState is less code.',
  },
  {
   'q': 'How do you share logic between components without sharing state?',
   'a': 'A custom hook: a function starting with use that calls other hooks. Each caller gets its own state from the same implementation. If the components must see the same value, the state has to be lifted to a common parent and passed as props, or put in context, because a hook call is per component.',
  },
  {
   'q': 'What does an error boundary catch, and what does it miss?',
   'a': 'It catches errors thrown during render, in lifecycle methods and in constructors, and renders a fallback instead of unmounting the tree. It does not catch errors in event handlers, in async callbacks, in the boundary itself, or in server-side rendering. Those need try/catch and a reporting call, and the boundary is still the place that keeps one broken widget from blanking the page.',
  },
  {
   'q': 'Why does React call my component twice in development?',
   'a': 'StrictMode runs each component body, and each effect setup and cleanup, twice to surface impure renders and effects that do not clean up after themselves. It is a development check only. If the second call causes a visible problem, a duplicate request, a doubled counter, the render has a side effect and the fix is to move it into an event handler or an effect with cleanup.',
  },
  {
   'q': 'A filter over 5,000 rows feels laggy while typing. What do you do?',
   'a': 'Keep the input state urgent and let the list lag: useDeferredValue on the query, or useTransition around the update that renders the list, so React can interrupt the expensive render. Then reduce the work itself: memoise the rows, virtualise the list so only visible rows render, and make sure the filter is not recreating every row on each keystroke.',
  },
  {
   'q': 'Why should derived values not live in state?',
   'a': 'Because state is a second source of truth. It drifts from the data it was computed from, and the usual repair, an effect that recomputes it, renders one frame late and can loop. Compute it during render, which is always consistent, and reach for useMemo when the computation is expensive.',
  },
  {
   'q': 'How do you test a React component?',
   'a': 'Render it, query by role, label or text, interact with user-event, and assert on the rendered output, with the network mocked at the fetch boundary. That tests behaviour rather than implementation, so refactors do not break the test. Cover loading, error and empty states, since those are the paths that break in production.',
  },
 ],
 'practice': [
  {
   'task': 'Build a search-as-you-type list with debounce, cancellation, and explicit loading, error and empty states.',
   'good': 'One request per pause, cancelled requests visible in the network panel, no stale rows after a slow response, and a retry that works. A good answer says what would break without the abort.',
  },
  {
   'task': 'Take a list of 400 rows and make typing in a filter feel instant on a mid-range phone, with the Profiler numbers before and after.',
   'good': 'A measured before and after, the unstable identity named, and the fix applied only where it mattered. A good answer shows what it tried that did not help.',
  },
  {
   'task': 'Write the stale-closure interval bug, explain why it reads zero, and fix it two ways.',
   'good': 'The captured render identified, an updater fix and a ref fix, and the trade-off between them. A good answer says when it would reach for each.',
  },
 ],
 'next': [
  ('React documentation, learn', 'https://react.dev/learn'),
  ('React, you might not need an effect', 'https://react.dev/learn/you-might-not-need-an-effect'),
  ('React, keeping components pure', 'https://react.dev/learn/keeping-components-pure'),
  ('React, escape hatches: refs and effects', 'https://react.dev/learn/escape-hatches'),
 ],
}
