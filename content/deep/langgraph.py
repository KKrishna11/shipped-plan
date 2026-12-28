# -*- coding: utf-8 -*-
"""Deep page: LangGraph."""

from diagrams import chain, steps

PAGE = {
 'title': 'LangGraph',
 'standfirst': 'LangGraph is a state machine library with an LLM in some of the nodes. The model call is the easy part; the hard part is the state that flows between steps, the loop that has to stop, the checkpoint that lets a run resume after a crash, and the approval gate that has to be able to say no. This page is about those four things, because they are what separates an agent that works in a notebook from one that survives production.',
 'what': {
  'plain': 'LangGraph models a workflow as a graph: nodes do work, edges say what runs next, and a shared state object flows through them. A node is a function that takes the state and returns an update to it. An edge can be unconditional or chosen by a function that inspects the state, which is how you write a loop that calls a model, runs a tool and decides whether to continue. A checkpointer persists the state after every step against a thread id, which is what makes a run resumable, inspectable and interruptible.',
  'picture': 'A support agent loops between a model and four tools. In staging it always terminates because the questions are easy. In production a ticket arrives where no tool returns what the model wants, the loop runs until the recursion limit, the run dies with an exception, and the customer gets nothing. The state at the moment of failure was never persisted, so nobody can see what the model was doing.',
  'aside': 'The interview version is usually about control: how do you stop a loop, how do you resume a run, and how do you make a step that sends an email safe to retry. The answer that lands is a recursion limit, a checkpointer with a thread id, and idempotency keys on the side effects.',
 },
 'why': {
  'problem': 'An LLM workflow is a distributed system with a non deterministic component in the middle, and the failure modes are unfamiliar to people who have not run one. The model returns malformed tool arguments, the loop does not terminate, the state grows until it exceeds the context window, a retry re-sends an email, and the only record of what happened is a log line. Without explicit state and a checkpoint, every one of those is a mystery, and with them each one is a query.',
  'before': 'Before graph frameworks, an agent was a while loop with a message list and a tool dispatcher. That works until you need a branch, a human approval, a retry with a different model, or a resume after a deploy, at which point the loop grows flags and the flags grow bugs. The graph makes the control flow explicit, which is the same trade as replacing a state machine with nested ifs: more ceremony, far fewer surprises.',
  'aside': 'The engineering surface is state design, termination, persistence and side effects. The framework gives you the plumbing for all four and no opinions about any of them, which is why two teams can use the same library and get one reliable system and one that burns money in a loop.',
 },
 'concepts': [
  {'name': 'Graphs, nodes and edges',
   'body': 'A graph is built from three things. Nodes are named functions that take the state and return a partial update. Edges say which node runs after which, and a special entry and exit edge mark where a run starts and ends. The graph is compiled before use, which validates that every edge points at a node that exists and produces a runnable object with invoke, stream and batch methods. The mental model that keeps this useful is that a node is a pure-ish step: it reads state, it does one thing, it returns what changed. The moment a node does three things, or mutates state in place, or calls another node directly, the graph stops being a description of the workflow and becomes a decoration around a function. Name nodes after the work they do, not after the framework concept, so the graph diagram reads as a process: classify, retrieve, draft, review, send. Keep the number of nodes small enough that a person can hold the diagram in their head, and use a subgraph when a branch of the workflow deserves its own diagram rather than adding twelve nodes to the parent.',
   'code': '''from typing import TypedDict
from langgraph.graph import StateGraph, START, END

DOCS = {"refunds": "Refunds go back to the original payment method within five working days."}

def search(question: str, k: int = 2) -> list[str]:
    """Stand-in for a retriever. A real one would be a vector or keyword search."""
    words = set(question.lower().split())
    return [text for key, text in DOCS.items() if key in words][:k]

def generate(question: str, context: list[str]) -> str:
    """Stand-in for a model call. A real one would send both to the model."""
    if not context:
        return "I do not have a policy that covers that."
    return context[0]

class State(TypedDict):
    question: str
    context: list[str]
    answer: str

def retrieve(state: State) -> dict:
    return {"context": search(state["question"], k=5)}

def draft(state: State) -> dict:
    return {"answer": generate(state["question"], state["context"])}

g = StateGraph(State)
g.add_node("retrieve", retrieve)
g.add_node("draft", draft)
g.add_edge(START, "retrieve")
g.add_edge("retrieve", "draft")
g.add_edge("draft", END)
app = g.compile()

result = app.invoke({"question": "how do refunds work?", "context": [], "answer": ""})
print(result["answer"])''',
   'lang': 'python'},
  {'name': 'State and reducers',
   'body': 'The state is a typed dictionary, and the default behaviour of an update is to replace the key. That default is right for a field like answer and wrong for a field like messages, which is where most first graphs break: the node returns the new message, the field is replaced rather than appended, and the model loses the conversation. The fix is a reducer, declared with Annotated, which tells the graph how to combine the current value with the update. For message lists that is concatenation; for counters it is addition; for sets it can be union. Reducers are also the mechanism that makes parallel branches safe, because two nodes writing to the same key in the same step need a rule for how the writes combine. Two rules follow from that. Keep the state small and typed: identifiers and decisions rather than documents and embeddings, because every checkpoint serialises the whole state. And be explicit about which fields accumulate and which are replaced, because a reducer on the wrong field turns a single answer into a growing list nobody reads.',
   'code': '''import operator
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

class EchoModel:
    """Stand-in for a chat model. The real one would be a ChatOpenAI instance."""
    def invoke(self, messages: list[AnyMessage]) -> AIMessage:
        return AIMessage(content=f"turn {len(messages)}")

from typing import TypedDict
from typing import TypedDict
from typing import TypedDict
from typing import TypedDict
from typing import TypedDict
from typing import TypedDict
class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]   # append, never replace
    attempts: Annotated[int, operator.add]                # add 1 per call
    answer: str                                           # replaced each time

def agent(state: State) -> dict:
    reply = EchoModel().invoke(state["messages"])
    return {"messages": [reply], "attempts": 1, "answer": reply.content}

g = StateGraph(State)
g.add_node("agent", agent)
g.add_edge(START, "agent")
g.add_edge("agent", END)
app = g.compile()

out = app.invoke({"messages": [HumanMessage("hi")], "attempts": 0, "answer": ""})
print(len(out["messages"]), out["attempts"], out["answer"])''',
   'lang': 'python'},
  {'name': 'Conditional edges and routing',
   'body': 'A conditional edge runs a function over the state and returns the name of the next node, which is how a graph branches and how it loops. The function should be small, total and readable: it inspects one or two fields and returns one of a fixed set of node names. The routing decision is the place where most agents go wrong, because the default is to continue. A router that returns the agent node whenever a tool was called will loop until the recursion limit whenever the model keeps calling a tool that keeps failing, and the failure is expensive rather than obvious. Two defences belong in every graph with a loop: a counter in the state that the router checks, and a recursion limit on the compiled graph as a backstop. The counter is the one you can reason about, because it is domain specific: three retrieval attempts, two model retries, one repair of malformed JSON. The recursion limit is the one that stops the runaway, and it should be low enough that hitting it is a bug rather than a normal Tuesday.',
   'code': '''import operator
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

MAX_STEPS = 6

class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    steps: Annotated[int, operator.add]
    answer: str
    needs_review: bool

class ScriptedModel:
    """Two behaviours, so the same graph can be shown ending both ways."""
    def __init__(self, gets_answer: bool) -> None:
        self.gets_answer = gets_answer
        self.turn = 0

    def invoke(self, messages: list[AnyMessage]) -> AIMessage:
        self.turn += 1
        if self.gets_answer and self.turn > 1:
            return AIMessage(content="Refunds take five working days.")
        return AIMessage(content="", tool_calls=[                      # keeps asking a tool
            {"name": "lookup_order", "args": {"order_id": "A-1001"}, "id": f"call_{self.turn}"}])

def make_graph(model: ScriptedModel):
    def agent(state: State) -> dict:
        reply = model.invoke(state["messages"])
        return {"messages": [reply], "steps": 1,
                "answer": reply.content if not reply.tool_calls else ""}

    def tools(state: State) -> dict:
        return {"messages": [AIMessage("ERROR not_found: do not retry")], "steps": 1}

    def send(state: State) -> dict:
        return {"answer": state["messages"][-1].content}

    def give_up(state: State) -> dict:
        return {"answer": "I could not finish that. A person will follow up.",
                "needs_review": True}

    def route(state: State) -> str:
        if state.get("answer") and not state.get("needs_review"):
            return "send"
        if state["steps"] >= MAX_STEPS:
            return "give_up"                 # explicit, and it has a node of its own
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else "agent"

    g = StateGraph(State)
    for name, fn in [("agent", agent), ("tools", tools), ("send", send), ("give_up", give_up)]:
        g.add_node(name, fn)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route,
                            {"tools": "tools", "agent": "agent",
                             "send": "send", "give_up": "give_up"})
    g.add_edge("tools", "agent")
    g.add_edge("send", END)
    g.add_edge("give_up", END)
    return g.compile()

start = {"messages": [HumanMessage("where is my order?")], "steps": 0,
         "answer": "", "needs_review": False}
ok = make_graph(ScriptedModel(gets_answer=True)).invoke(start, {"recursion_limit": 25})
stuck = make_graph(ScriptedModel(gets_answer=False)).invoke(start, {"recursion_limit": 25})
print(ok["steps"], ok["answer"])            # 3 Refunds take five working days.
print(stuck["steps"], stuck["needs_review"])  # 7 True''',
   'lang': 'python'},
  {'name': 'Checkpointing and persistence',
   'body': 'A checkpointer saves the state after every superstep, keyed by a thread id, which turns a run into something you can inspect, resume and replay. Three things become possible and each one is worth the setup on its own. Resume: a run that died on a deploy or a timeout can continue from the last completed step rather than from the beginning. Time travel: you can load the state at any earlier step, change one value and run forward, which is how you debug a bad decision without reproducing it. And a human gate: an interrupt can pause a run and store it, because there is somewhere to store it. The thread id is the identity of a conversation or a job, and it has to be stable across requests, which means it comes from your application rather than from the graph. The cost is serialisation: every checkpoint writes the whole state, so state that contains a large document or an embedding turns every step into a database write. Keep the state to identifiers and decisions, keep the documents in your own store, and set a retention policy on checkpoints, because a thread that lives for a year is a table that grows forever.',
   'code': '''from typing import TypedDict
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    question: str
    answer: str

def answer(state: State) -> dict:
    return {"answer": f"policy answer for: {state['question']}"}

g = StateGraph(State)
g.add_node("answer", answer)
g.add_edge(START, "answer")
g.add_edge("answer", END)

# SqliteSaver here so the sample runs with no server. Production: PostgresSaver.
with SqliteSaver.from_conn_string(":memory:") as cp:
    app = g.compile(checkpointer=cp)
    cfg = {"configurable": {"thread_id": "ticket-42"}}     # the id your app owns

    app.invoke({"question": "how do refunds work?", "answer": ""}, cfg)
    snap = app.get_state(cfg)                    # what is in state right now
    print(snap.values["answer"], snap.next)      # () means the run finished

    for past in list(app.get_state_history(cfg))[:3]:
        print(past.metadata["step"], past.next)  # one row per superstep

    # rewind: run forward again from an earlier checkpoint
    oldest = list(app.get_state_history(cfg))[-1]
    app.invoke(None, {"configurable": {"thread_id": "ticket-42",
                                       "checkpoint_id": oldest.config["configurable"]["checkpoint_id"]}})
    print(app.get_state(cfg).values["answer"])''',
   'lang': 'python'},
  {'name': 'Human in the loop',
   'body': 'An interrupt pauses a run at a named point and hands the state to a person, who can approve, edit or reject before the graph continues. It only works with a checkpointer, because a paused run has to live somewhere, and it only works with a stable thread id, because the resume has to find the same run. The pattern that makes it useful is to place the interrupt before the irreversible step rather than inside it: pause before sending the email, before issuing the refund, before writing to the customer record. Then the resume carries the decision, and the node that performs the side effect stays a plain node that either runs or does not. Two details cause trouble in practice. An interrupt inside a node re-runs the node from the start on resume, so anything before the interrupt in that node must be safe to repeat. And the approval payload has to contain enough context for a person to decide in seconds, which means a summary and the specific action rather than the whole state.',
   'code': '''from typing import TypedDict
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command

class State(TypedDict):
    customer_email: str
    refund_amount: float
    approved: bool
    sent: bool

SENT: list[str] = []

def review(state: State) -> dict:
    decision = interrupt({                      # the graph stops here and saves itself
        "action": "send_refund_email",
        "to": state["customer_email"],
        "amount": state["refund_amount"],
    })
    return {"approved": bool(decision["approve"])}

def execute(state: State) -> dict:
    if not state["approved"]:
        return {"sent": False}
    SENT.append(state["customer_email"])
    return {"sent": True}

g = StateGraph(State)
g.add_node("review", review)
g.add_node("execute", execute)
g.add_edge(START, "review")
g.add_edge("review", "execute")
g.add_edge("execute", END)

with SqliteSaver.from_conn_string(":memory:") as cp:
    app = g.compile(checkpointer=cp)
    cfg = {"configurable": {"thread_id": "refund-77"}}
    app.invoke({"customer_email": "a@example.com", "refund_amount": 40.0,
                "approved": False, "sent": False}, cfg)

    print(SENT, app.get_state(cfg).next)        # [] ('review',): paused, nothing sent
    app.invoke(Command(resume={"approve": True}), cfg)   # the human answer
    print(SENT, app.get_state(cfg).values["sent"])''',
   'lang': 'python'},
  {'name': 'Tool calling and the ReAct loop',
   'body': 'The standard agent shape is a loop: a model node that can call tools, a tool node that runs them, and a router that goes back to the model while there are tool calls and finishes when there are not. LangGraph ships a prebuilt tool node and the prebuilt ReAct agent, and using them is the right default because the edge cases are handled: parallel tool calls, errors returned to the model as observations, and the message shapes each provider expects. What you have to add is the parts the prebuilt version cannot know. A tool allow list per run, so a support agent cannot call a refund tool it was not granted. Argument validation before execution, because a model will produce a plausible argument for a tool that does not accept it, and a validation error returned as an observation is much better than an exception that kills the run. A timeout per tool, because a slow dependency should degrade the answer rather than hang the graph. And a cap on tool calls per run, because the loop has no natural end when a tool keeps failing in a way the model thinks it can fix. Treat the tool layer like any other external integration: validate, time out, log, and make the failure a message the model can read.',
   'code': '''import operator
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

@tool
def lookup_order(order_id: str) -> str:
    """Look up one order by its id."""
    return f"order {order_id}: shipped, arriving in two days"

@tool
def check_refund_policy(days_since_delivery: int) -> str:
    """Return the refund rule for an order age in days."""
    return "refundable" if days_since_delivery <= 30 else "outside the 30 day window"

class ScriptedModel:
    """Stand-in for a model with tools bound: calls a tool once, then answers."""
    def __init__(self) -> None:
        self.turn = 0

    def invoke(self, messages: list[AnyMessage]) -> AIMessage:
        self.turn += 1
        if self.turn == 1:
            return AIMessage(content="", tool_calls=[
                {"name": "lookup_order", "args": {"order_id": "A-1001"}, "id": "call_1"}])
        return AIMessage(content=f"Answer from the tool: {messages[-1].content}")

tools = [lookup_order, check_refund_policy]      # an allow list, per agent
model = ScriptedModel()

class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]

def agent(state: State) -> dict:
    return {"messages": [model.invoke(state["messages"])]}

g = StateGraph(State)
g.add_node("agent", agent)
g.add_node("tools", ToolNode(tools, handle_tool_errors=True))   # errors become observations
g.add_edge(START, "agent")
g.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
g.add_edge("tools", "agent")
app = g.compile()

out = app.invoke({"messages": [HumanMessage("where is order A-1001?")]}, {"recursion_limit": 10})
print(len(out["messages"]), out["messages"][-1].content)''',
   'lang': 'python'},
  {'name': 'Multi-agent patterns',
   'body': 'There are three shapes worth knowing and they solve different problems. A supervisor is a router that decides which specialist runs next and hands control back to itself, which is good when the specialists are tools with a conversation rather than a fixed pipeline. A handoff is a direct edge from one agent to another, which is good when the sequence is known and the only decision is when to move on. A subgraph is a compiled graph used as a node, which is good when a branch of the workflow has its own state and its own loop and you want it to be testable on its own. The thing that decides whether any of them works is the state contract: what is shared, what is private to a subgraph, and who owns the conversation history. Sharing one message list across four agents is how you get a model that cannot tell which instructions are its own, and copying the whole state into every subgraph is how you get a context window that fills with irrelevant history. Give each specialist its own instructions and a scoped view of the state, keep the shared state to the artefacts they exchange, and make the supervisor the only place that decides routing.',
   'code': '''import operator
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

class BillingState(TypedDict):
    question: str
    note: str

billing_graph = StateGraph(BillingState)          # a branch with its own state
billing_graph.add_node("look_up_invoice",
                       lambda s: {"note": "invoice INV-9 was paid on the 3rd"})
billing_graph.add_edge(START, "look_up_invoice")
billing_graph.add_edge("look_up_invoice", END)
billing = billing_graph.compile()

class TechState(TypedDict):
    question: str
    note: str

tech_graph = StateGraph(TechState)
tech_graph.add_node("look_up_release",
                    lambda s: {"note": "the export job needs the 2.4 release"})
tech_graph.add_edge(START, "look_up_release")
tech_graph.add_edge("look_up_release", END)
tech = tech_graph.compile()

class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    next: str
    note: str
    answer: str

def supervisor(state: State) -> dict:
    """Routes on artefacts and on one window of the conversation, not the whole history."""
    if state.get("note"):
        return {"next": "done"}
    recent = " ".join(m.content for m in state["messages"][-6:]).lower()
    return {"next": "billing" if "invoice" in recent else "tech"}

g = StateGraph(State)
g.add_node("supervisor", supervisor)
g.add_node("billing", billing)                    # a compiled graph used as a node
g.add_node("tech", tech)
g.add_node("done", lambda s: {"answer": s["note"]})
g.add_edge(START, "supervisor")
g.add_conditional_edges("supervisor", lambda s: s["next"],
                        {"billing": "billing", "tech": "tech", "done": "done"})
g.add_edge("billing", "supervisor")
g.add_edge("tech", "supervisor")
g.add_edge("done", END)
app = g.compile()

out = app.invoke({"messages": [HumanMessage("was invoice INV-9 paid?")],
                  "next": "", "note": "", "answer": ""}, {"recursion_limit": 25})
print(out["answer"], out["next"])''',
   'lang': 'python'},
  {'name': 'Observability and tracing',
   'body': 'A run is a sequence of node executions and model calls, and the only way to answer what happened is a record with one id that ties them together. The thread id identifies the conversation, the run id identifies one attempt, and each node execution is a span with its own duration, token counts and tool calls. Two levels are worth having. A trace for a single run, from a framework integration or OpenTelemetry, so that a bad ticket can be opened and the model input, the tool arguments and the node that produced the answer are all visible in order. And aggregate metrics per node, so a p99 that moved is visible before a customer reports it. The fields that earn their place are the ones you page on: steps per run, tokens and cost per run, recursion limit hits, interrupts that were never resumed, tool error rate and retries per tool. Record the model id and the prompt version on every trace, because a regression after a deploy is the most common incident and it is invisible without them. Redact before you store: state and prompts carry customer data, so the trace store is a second copy of the most sensitive text you handle and it needs the same access rules and the same retention as the first.',
   'code': '''import operator
import time
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

METRICS: list[dict] = []          # replace with your metrics client

def traced(name: str):
    """Wrap a node so every step emits one record: thread, duration, tokens."""
    def wrap(fn):
        def inner(state, config):
            started = time.perf_counter()
            update = fn(state)
            usage = update.get("usage") or {}
            METRICS.append({
                "node": name,
                "thread_id": config["configurable"]["thread_id"],
                "ms": round((time.perf_counter() - started) * 1000, 1),
                "in": usage.get("input_tokens", 0),
                "out": usage.get("output_tokens", 0),
            })
            return update
        return inner
    return wrap

class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    usage: dict

def call_model(state: State) -> dict:
    reply = AIMessage(content="the answer", usage_metadata={
        "input_tokens": 812, "output_tokens": 64, "total_tokens": 876})
    return {"messages": [reply], "usage": reply.usage_metadata}

g = StateGraph(State)
g.add_node("model", traced("model")(call_model))
g.add_edge(START, "model")
g.add_edge("model", END)
app = g.compile()

cfg = {"configurable": {"thread_id": "ticket-42"}, "run_name": "support-agent"}
app.invoke({"messages": [HumanMessage("how do refunds work?")], "usage": {}}, cfg)

for step in app.stream({"messages": [HumanMessage("and the timing?")], "usage": {}},
                       cfg, stream_mode="updates"):
    print("step:", list(step))                       # one key per node that ran
print(METRICS[-1])
# tracing: export LANGSMITH_TRACING=true, LANGSMITH_API_KEY=<key>, LANGSMITH_PROJECT=support-agent
# and each invoke becomes one trace with a span per node, keyed by thread_id.''',
   'lang': 'python'},
  {'name': 'State growth and token cost',
   'body': 'Every superstep serialises the whole state, so state size is write amplification, and the message list is the part that grows without bound. Ten turns of a conversation are not ten times the first turn: each model call re-sends the history, so prompt tokens grow with the square of the turn count while the answers stay the same size. Two bills follow from that. The checkpoint table grows by the size of the state times the number of steps, and the prompt cost grows per call. The fixes are cheap and boring. Keep documents and tool output out of the state and keep ids, fetching the body in the node that needs it. Trim or summarise the history in a node of its own, so the rule is visible in the graph rather than hidden in a prompt. Take token counts from the usage the provider returns instead of counting characters, and put the count in state so the router can act on it. Set a retention policy on checkpoints per thread, because a thread that lives for a year is a table that grows forever. Measure bytes per checkpoint and tokens per run as first-class metrics, and treat a jump in either as a bug in the graph rather than a fact of life.',
   'code': '''import operator
from typing import Annotated, TypedDict
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, RemoveMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

KEEP = 4          # messages kept in state; the rest are deleted by id

class State(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    tokens: Annotated[int, operator.add]

def call_model(state: State) -> dict:
    reply = AIMessage(content="noted", usage_metadata={
        "input_tokens": 900, "output_tokens": 20, "total_tokens": 920})
    return {"messages": [reply], "tokens": reply.usage_metadata["total_tokens"]}

def prune(state: State) -> dict:
    """Delete everything except the last KEEP messages, by id."""
    old = state["messages"][:-KEEP]
    return {"messages": [RemoveMessage(id=m.id) for m in old]}

g = StateGraph(State)
g.add_node("model", call_model)
g.add_node("prune", prune)
g.add_edge(START, "model")
g.add_edge("model", "prune")
g.add_edge("prune", END)
app = g.compile()

state = {"messages": [HumanMessage(f"question {i}") for i in range(10)], "tokens": 0}
out = app.invoke(state)
print(len(out["messages"]), out["tokens"])     # 4 kept, every call still counted''',
   'lang': 'python'},
  {'name': 'LangGraph versus LangChain agents',
   'body': 'LangChain gives you the pieces: model wrappers, tools, retrievers, prompt templates and a standard agent executor. LangGraph gives you the control flow as a graph you can see, checkpoint and interrupt. The decision rule is about how much control you need. If the workflow is one model with a few tools and a loop, the simpler executor is fine and the graph is ceremony. The moment you need a branch that depends on business state, a human approval before an irreversible action, a resume after a crash, a retry with a different model on a specific step, or a test that asserts a specific path through the workflow, the graph pays for itself. The two are not exclusive: a LangGraph node can contain a LangChain chain, and the prebuilt ReAct agent is a graph you can extend. What the graph does not give you is judgement about the workflow: a badly designed graph is a badly designed workflow with a diagram, and the diagram makes it easier to see, which is the point.',
   'code': '''# the decision, as a rule of thumb
# one model, a few tools, one loop, no approvals      -> prebuilt agent, done
# branches on business state, approvals, resume, audit -> graph with a checkpointer
# a branch that has its own state and loop             -> subgraph, compiled separately''',
   'lang': 'text'},
 ],
 'worked': [
  {'title': 'The agent that looped until the bill arrived',
   'problem': 'A support agent calls a tool that looks up orders. In production one ticket produces 340 model calls in four minutes, the run dies with a recursion limit exception, and the customer sees nothing. The tool was returning an error the model kept trying to fix. Reproduce it, bound it, and make the failure useful.',
   'steps': [
    {'text': 'Reproduce with the real failure mode: a tool that returns an error for every call, and a model that keeps retrying.',
     'code': '''from langchain_core.messages import HumanMessage

state = {"messages": [HumanMessage("where is my order 9182")], "steps": 0}
try:
    app.invoke(state, config={"recursion_limit": 50})
except GraphRecursionError:
    print("hit the limit")     # 50 steps, no answer, no record of why''',
     'lang': 'python'},
    {'text': 'Add a step counter in state, a router that gives up explicitly, and a node that produces a fallback answer.',
     'code': '''def route(state):
    if state["steps"] >= 6: return "give_up"
    last = state["messages"][-1]
    return "tools" if getattr(last, "tool_calls", None) else "agent"

def give_up(state):
    return {"answer": "I could not look that up. A human will follow up.",
            "needs_human": True}''',
     'lang': 'python'},
    {'text': 'Return tool errors as observations with a hint, so the model stops retrying the same call.',
     'code': '''from langchain_core.tools import tool

@tool
def lookup_order(order_id: str) -> str:
    """Look up an order. If this fails, do not retry: escalate."""
    try:
        return orders.get(order_id).summary()
    except NotFound:
        return "ERROR not_found: no order with that id. Do not retry, ask the user to confirm."''',
     'lang': 'python'},
   ],
   'final': 'With a six step counter, an explicit give_up node and tool errors phrased as instructions, the same ticket produced two model calls and a human handoff instead of 340 calls and an exception. The recursion limit stayed as a backstop at 25, and hitting it now pages because it means a router bug.'},
  {'title': 'The state that lost the conversation',
   'problem': 'A two node graph works in a notebook and behaves strangely in the app: the model answers every question as if it were the first. The messages field contains only the latest message, the earlier ones are gone, and the model has no context. Nothing errors.',
   'steps': [
    {'text': 'Print the state after each step and see the field shrink to one message.',
     'code': '''for step in app.stream(state, stream_mode="values"):
    print(len(step["messages"]), step["messages"][-1].content[:40])
# 1, then 1, then 1: replaced, never appended''',
     'lang': 'python'},
    {'text': 'Add the reducer, and keep the state typed so the mistake cannot come back.',
     'code': '''class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]''',
     'lang': 'python'},
    {'text': 'Test the property rather than the output: two invocations must leave three messages, not one.',
     'code': '''def test_messages_accumulate():
    out = app.invoke({"messages": [HumanMessage("hi")]}, cfg)
    assert len(out["messages"]) == 2      # human plus reply
    out = app.invoke({"messages": [HumanMessage("again")]}, cfg)
    assert len(out["messages"]) == 4''',
     'lang': 'python'},
   ],
   'final': 'The reducer restored the conversation and the test now fails if anyone removes it. The same audit found a counter field being replaced instead of added, which is why the retry limit never triggered in production.'},
  {'title': 'The approval that approved itself',
   'problem': 'A refund agent pauses for human approval before issuing a refund. In production refunds are issued with no approval, and the interrupt appears to be skipped. The graph has an interrupt in the node, a thread id generated per request, and no checkpointer configured in the deployed app.',
   'steps': [
    {'text': 'Confirm the pause is not persisted: without a checkpointer the interrupt has nowhere to live and the run either fails or falls through.',
     'code': '''app = g.compile()                      # no checkpointer
cfg = {"configurable": {"thread_id": str(uuid4())}}   # and a new id per request
# an interrupt needs both: somewhere to store the pause and a stable id to resume it''',
     'lang': 'python'},
    {'text': 'Compile with a checkpointer and derive the thread id from the business object, not from the request.',
     'code': '''app = g.compile(checkpointer=PostgresSaver.from_conn_string(DB_URL))
cfg = {"configurable": {"thread_id": f"refund-{refund_id}"}}''',
     'lang': 'python'},
    {'text': 'Test the gate by asserting that the side effect has not happened before the resume, and that the resume carries a decision.',
     'code': '''def test_refund_requires_approval():
    app.invoke({"refund_id": "r1", "amount": 500}, cfg)
    assert not payments.refunded("r1")            # paused, nothing sent
    app.invoke(Command(resume={"approve": True}), cfg)
    assert payments.refunded("r1")''',
     'lang': 'python'},
   ],
   'final': 'With a checkpointer and a business derived thread id, the gate held: no refund was issued before the resume, and the resume record carries who approved it and when. The refund endpoint also refuses a call without an approval id, so a future graph change cannot bypass the gate.'},
  {'title': 'The resume that sent the email twice',
   'problem': 'A workflow sends a summary email, then calls a model to log the outcome. The deploy restarts mid run, the run resumes from the last checkpoint, and the customer receives two identical emails. The state shows the email step completed, but the node ran again.',
   'steps': [
    {'text': 'Reproduce: interrupt the process between the email node and the next checkpoint, then resume.',
     'code': '''# the checkpoint is written after the node returns
# if the process dies inside the node, the last checkpoint is the previous step
# so the node runs again on resume, and the email goes out twice''',
     'lang': 'text'},
    {'text': 'Make the side effect idempotent with a key derived from the state, so a repeat is a no-op.',
     'code': '''def send_email(state: State) -> dict:
    key = f"summary:{state['ticket_id']}"
    if not idempotency.claim(key):                 # first writer wins
        return {"email_sent": True}
    mailer.send(to=state["customer_email"], subject="Your summary", body=state["answer"])
    return {"email_sent": True}''',
     'lang': 'python'},
    {'text': 'Put the irreversible step behind an interrupt, and keep the node that performs it small.',
     'code': '''# order: draft -> interrupt(approve) -> send (idempotent) -> log
# and the send node does nothing else, so a re-run is one guarded call''',
     'lang': 'text'},
   ],
   'final': 'With an idempotency key per ticket and a claim before sending, the resumed run produced one email and a log line saying the send was skipped. The rule written into the repo is that any node with an external side effect takes an idempotency key derived from state, because a checkpoint boundary is not a transaction boundary.'},
 ],
 'mistakes': [
  {'title': 'No recursion limit and no step counter',
   'wrong': 'The router sends control back to the agent whenever there is a tool call, and nothing counts. A tool that keeps failing produces hundreds of model calls, the run dies on an exception, and the customer gets nothing while the bill arrives.',
   'right': 'A domain step counter in the state that the router checks, an explicit give_up node that produces a fallback answer, and a low recursion limit as a backstop that pages when it is hit.',
   'why': 'The default in a loop is to continue, and the model will keep trying. You catch it by counting model calls per run in production and looking at the tail, which is where the runaway lives.'},
  {'title': 'A state field without a reducer',
   'wrong': 'The messages field is a plain list, so each node replaces it with the new message. The model sees one message per call, the conversation has no context, and nothing errors because a shorter list is still a valid list.',
   'right': 'Annotated with a reducer for anything that accumulates, and a test that asserts the list grows across invocations rather than a test that asserts the answer looks plausible.',
   'why': 'The default update is a replace, which is right for answer and wrong for history. You catch it by printing the state after each step and watching the field shrink.'},
  {'title': 'An interrupt without a checkpointer',
   'wrong': 'The node calls interrupt for approval, the graph is compiled without a checkpointer, and the thread id is generated per request. The pause has nowhere to live and nothing can resume it, so the gate either fails or is skipped.',
   'right': 'A checkpointer on the compiled graph, a thread id derived from the business object so the resume finds the same run, and a test that asserts the side effect has not happened before the resume.',
   'why': 'An interrupt is a persisted pause, and persistence is the checkpointer. You catch it by asserting in a test that nothing was sent between the first invoke and the resume.'},
  {'title': 'Side effects in a node that can re-run',
   'wrong': 'A node sends an email and then returns, and the process dies before the next checkpoint. On resume the node runs again and the customer gets the email twice. A checkpoint boundary is not a transaction boundary.',
   'right': 'An idempotency key derived from the state, claimed before the side effect, and the irreversible step placed after an approval interrupt so a re-run is one guarded call.',
   'why': 'Resume re-executes the node that did not complete, so every external call needs to be safe to repeat. You catch it by rehearsing a kill between the side effect and the next checkpoint.'},
  {'title': 'Storing documents in the state',
   'wrong': 'The state carries full documents, embeddings and tool outputs, so every checkpoint serialises megabytes per step. Writes become slow, the database grows by gigabytes a day, and the model context fills with text it does not need.',
   'right': 'Identifiers and decisions in the state, documents in your own store fetched by the node that needs them, and a retention policy on checkpoints per thread.',
   'why': 'A checkpointer writes the whole state after every superstep, so state size is write amplification. You catch it by measuring checkpoint size per step and setting a budget for it.'},
 ],
 'interview': [
  {'q': 'What does LangGraph give you that a while loop does not?',
   'a': 'Explicit control flow as a graph, checkpointed state keyed by a thread id, interrupts for human approval, and streaming per step. The loop can do the same work, but it cannot resume after a crash, pause for approval, or be inspected step by step without you building all of that yourself.'},
  {'q': 'How does state updating work and where does it surprise people?',
   'a': 'A node returns a partial update and the default is to replace that key. That surprises people on message lists, where replacing loses the conversation, so accumulating fields need a reducer declared with Annotated. Reducers also define how parallel writes to the same key combine.'},
  {'q': 'How do you stop an agent loop?',
   'a': 'Two mechanisms. A domain step counter in state that the router checks, with an explicit give_up node that produces a fallback answer, and a recursion limit on the graph as a backstop that should page when hit. The counter is the one you can reason about, the limit is the one that catches the bug.'},
  {'q': 'What does a checkpointer actually enable?',
   'a': 'Resume after a failure or deploy, time travel to an earlier state and forward from there, interrupts that can pause and be resumed, and per step inspection for debugging. It costs serialisation of the whole state per superstep, so state size is a design decision.'},
  {'q': 'Design a human approval gate for an irreversible action.',
   'a': 'An interrupt immediately before the action, with a payload containing the specific action, the target and a short reason so a person can decide in seconds. The performing node stays small and idempotent, the resume carries the decision and the approver identity, and the downstream service refuses a call without an approval id.'},
  {'q': 'How do you make a node safe to retry?',
   'a': 'An idempotency key derived from the state, claimed atomically before the side effect, so a second execution is a no-op. Resume re-runs the node that did not complete, so every external call needs this, and the test is a kill between the side effect and the next checkpoint.'},
  {'q': 'When would you use a subgraph?',
   'a': 'When a branch has its own state and its own loop and you want to test it on its own, or when the parent graph would otherwise grow past what a person can read. A compiled graph can be used as a node, so the boundary is a design choice about state ownership rather than a framework constraint.'},
  {'q': 'Supervisor or handoff for a multi-agent system?',
   'a': 'Supervisor when routing is a decision that needs to be made repeatedly and the specialists are conversational. Handoff when the sequence is known and the only question is when to move on. Either way the state contract decides whether it works: shared artefacts, private instructions, and a scoped view of history per agent.'},
  {'q': 'How do you test a graph?',
   'a': 'Three levels. Unit tests on the node functions with a fixed state. Path tests that invoke the graph with inputs designed to take a specific route and assert the nodes that ran, using the stream to see them. And property tests for the invariants: messages accumulate, the counter never exceeds the cap, no side effect happens before an approval.'},
  {'q': 'LangGraph or a plain agent executor?',
   'a': 'A plain executor for one model with a few tools and a loop. A graph as soon as you need branches on business state, an approval before an irreversible action, resume after a crash, a retry with a different model on one step, or a test that asserts a specific path. The graph is not a quality upgrade by itself; it is a control flow tool.'},
 ],
 'practice': [
  {'task': 'Build a three node graph with typed state and a reducer: retrieve, draft, review, with messages accumulating and an answer field being replaced. Then write the test that fails if the reducer is removed.',
   'good': 'The state is small and typed, the reducer is declared where it is needed and nowhere else, and the test asserts accumulation rather than the quality of the answer. The good version also prints the state per step so the shape is visible.'},
  {'task': 'Add persistence and an approval gate: a Postgres checkpointer, a thread id derived from a business id, an interrupt before an irreversible step, and a test that asserts nothing was sent before the resume.',
   'good': 'A run that resumes after a restart, a pause that survives a deploy, and a resume that carries the approver identity. The good version makes the performing node idempotent with a key from state and tests a double resume.'},
  {'task': 'Build the loop guard: a step counter in state, a router that gives up explicitly, a fallback node that answers the user, and a metric for model calls per run with an alert on the tail.',
   'good': 'A runaway input terminates in a few steps with a usable answer instead of an exception, and the metric makes the tail visible before a customer reports it. The good version asserts the counter in a test with a tool that always fails.'},
 ],
 'next': [
  ['AI agents', '/skill/ai-agents/'],
  ['LLM applications', '/skill/llm-applications/'],
 ],
}

VIDEOS = {
 'Graphs, nodes and edges': {
  'id': 'cUfLrn3TM3M', 'title': 'LangGraph Explained for Beginners',
  'channel': 'KodeKloud', 'length': '13:21', 'views': '286,894',
  'why': 'The graph model explained with a small example built in front of you, which is the fastest way to see what a node and an edge actually are. It stops before persistence, so the checkpointing half is on this page.'},
 'State and reducers': {
  'id': 'UrVno_5wB08', 'title': 'LangGraph Tutorial : Understanding Reducers in LangGraph: How State Updates Work (With Examples!)',
  'channel': 'Mohamed Naji Aboo', 'length': '6:09', 'views': '1,071',
  'why': 'The only video I found that treats reducers as the subject rather than a footnote, including what happens without one. Small channel, and it is exactly the mistake this concept spends its words on.'},
 'Conditional edges and routing': {
  'id': 'uWLJAtMOVT0', 'title': 'LangGraph Crash Course - Agent Workflows in Python',
  'channel': 'NeuralNine', 'length': '53:13', 'views': '64,349',
  'why': 'Builds several workflows including branching and loops, so you see conditional edges used for real rather than in a diagram. Long, and the routing patterns are worth the watch.'},
 'Checkpointing and persistence': {
  'id': '_IPP7_Bi8uA', 'title': 'Persistence in LangGraph | Time Travel in LangGraph',
  'channel': 'CampusX', 'length': '58:14', 'views': '121,144',
  'why': 'Covers the checkpointer, thread ids and time travel together, which is the combination that makes persistence useful. Nearly an hour, and it is the most complete treatment of this concept I found.'},
 'Human in the loop': {
  'id': '9ZYxMs2pAIA', 'title': '21. Implement Human-in-the-Loop (HITL) in Agentic Chatbot using LangGraph',
  'channel': 'DSwithBappy', 'length': '58:35', 'views': '3,714',
  'why': 'Builds an approval flow with interrupts and resumes, including the state that has to be persisted for it to work. Long and a small channel, and it is one of very few videos on this specific mechanism.'},
 'Tool calling and the ReAct loop': {
  'id': 'CnXdddeZ4tQ', 'title': 'Agentic AI Tutorial for Beginners | Langgraph Tutorial',
  'channel': 'codebasics', 'length': '78:38', 'views': '407,954',
  'why': 'Builds a tool calling agent end to end, which is the loop this concept describes. Very long, so use the chapters for the tool node and the routing condition rather than watching it all.'},
 'Multi-agent patterns': {
  'id': 'hvAPnpSfSGo', 'title': 'LangGraph: Multi-Agent Workflows',
  'channel': 'LangChain', 'length': '24:01', 'views': '171,090',
  'why': 'The framework authors walking through supervisor and handoff patterns, which is the clearest statement of what each shape is for. Vendor material, and it is the reference for the patterns on this page.'},
 'LangGraph versus LangChain agents': {
  'id': 'qAF1NjEVHhY', 'title': 'LangChain vs LangGraph: A Tale of Two Frameworks',
  'channel': 'IBM Technology', 'length': '9:54', 'views': '734,808',
  'why': 'A fair comparison of what each is for, from a party that sells neither, which is the decision this concept asks you to make. Ten minutes and it does not oversell the graph.'},
}

DIAGRAMS = {"concept": {
 'Graphs, nodes and edges': {
  'svg': chain([
   {"t": "Input", "s": "initial state, typed", "f": "fails here: a field the nodes need is missing and defaults silently"},
   {"t": "Node", "s": "reads state, does one thing, returns an update", "f": "fails here: the node mutates state in place and the update is lost"},
   {"t": "Edge", "s": "fixed next step", "f": "fails here: an edge points at a node that does not exist and compile fails"},
   {"t": "Reducer", "s": "combines update with current value", "f": "fails here: no reducer, so a list is replaced instead of appended"},
   {"t": "Output", "s": "final state returned", "f": "fails here: the caller reads a field that was never set"},
  ]),
  'caption': "One run through a graph, and the five places the state stops meaning what you think.",
  'steps': steps(
   ("Input", "is the initial state, typed so a missing field is a static error rather than a runtime default", "a state the first node can read", "a field is optional in the type, the node reads it as empty, and the graph runs to completion producing a wrong answer with no error"),
   ("Node", "reads the state, performs one step and returns a partial update", "an update the graph can merge", "the node mutates the state object in place and returns nothing, so the change is discarded and the next node sees the old value"),
   ("Edge", "declares which node runs next, and the graph is compiled with that structure validated", "a deterministic next step", "an edge names a node that was renamed, which fails at compile time in development and at import time in production"),
   ("Reducer", "combines the update with the current value for fields that accumulate", "a state that grows the way you intended", "there is no reducer on the messages field, so each node replaces the history with one message and the model loses the conversation"),
   ("Output", "is the final state, which the caller reads", "an answer and the artefacts around it", "the caller reads a field that no node ever set, gets a default, and the failure looks like a model problem rather than a graph problem"),
  ),
 },
 'Checkpointing and persistence': {
  'svg': chain([
   {"t": "Superstep", "s": "a node runs and returns an update", "f": "fails here: the process dies inside the node before the write"},
   {"t": "Checkpoint", "s": "state serialised against a thread id", "f": "fails here: no checkpointer, so nothing is stored"},
   {"t": "Resume", "s": "invoke with the same thread id", "f": "fails here: a new thread id per request starts from scratch"},
   {"t": "Replay", "s": "the incomplete node runs again", "f": "fails here: the side effect runs twice"},
   {"t": "Audit", "s": "state history per step", "f": "fails here: no history, so nobody can say what the model saw"},
  ]),
  'caption': "A checkpointed run from a superstep to a resume, and the four places persistence surprises you.",
  'steps': steps(
   ("Superstep", "runs a node and produces an update to the state", "a state transition", "the process is restarted inside the node, after an external call has already happened, so the work is done and unrecorded"),
   ("Checkpoint", "serialises the whole state against a thread id after the step completes", "a stored state you can return to", "there is no checkpointer, so nothing is stored and there is nothing to resume, which is also why an interrupt cannot work"),
   ("Resume", "invokes the graph again with the same thread id and continues from the last checkpoint", "a run that carries on", "the thread id is generated per request, so the resume starts a new run and the work done so far is orphaned"),
   ("Replay", "re-executes the node that did not complete", "the step finished", "the node sends an email or charges a card again, because a checkpoint boundary is not a transaction boundary"),
   ("Audit", "keeps the state history so each step can be inspected", "an answer to what the model saw", "history is not retained, so a bad decision cannot be explained and time travel is not available to debug it"),
  ),
 },
}, "company": {
 'A support platform and its ticket agent': {
  'svg': chain([
   {"t": "Intake", "s": "ticket classified, state created", "f": "fails here: classification sets a field the router never reads"},
   {"t": "Agent loop", "s": "model plus tools, bounded steps", "f": "fails here: no step cap, so a failing tool loops"},
   {"t": "Retrieval", "s": "policy and order context", "f": "fails here: whole documents land in state and every checkpoint grows"},
   {"t": "Approval", "s": "interrupt before refund or email", "f": "fails here: no checkpointer, so the gate is skipped"},
   {"t": "Resume", "s": "decision applied, side effect idempotent", "f": "fails here: the email node re-runs on resume"},
  ]),
  'caption': "A ticket agent end to end, and the five places an agent becomes unreliable.",
  'steps': steps(
   ("Intake", "classifies the ticket and builds the initial state with the identifiers the later nodes need", "a state the graph can route on", "the classifier writes a category the router does not read, so every ticket takes the generic path and nobody notices because the answers are plausible"),
   ("Agent loop", "runs the model and tools with a step counter and a recursion limit", "either an answer or an explicit give up", "there is no cap, so a tool that keeps returning an error produces hundreds of model calls and the run dies on an exception with nothing sent to the customer"),
   ("Retrieval", "fetches the policies and order context the model needs and keeps identifiers in state", "small state, relevant context", "whole documents are written into the state, so every checkpoint is megabytes and the model context fills with text it never uses"),
   ("Approval", "pauses before an irreversible action and waits for a person", "a decision that can be recorded", "the graph is compiled without a checkpointer, so the interrupt has nowhere to live and the gate is silently skipped"),
   ("Resume", "applies the decision and performs the side effect exactly once", "one refund, one email", "the node that sends the email re-runs after a restart and the customer receives it twice, because nothing made the send idempotent"),
  ),
 },
}}

COMPANY = [
 {'title': 'A support platform and its ticket agent',
  'context': 'A support platform with 40,000 tickets a day runs a LangGraph agent that classifies, retrieves policy, drafts a reply and, for refunds under a threshold, proposes an action for an agent to approve. State is checkpointed in Postgres, tools are an allow list per intent, and the graph runs behind a queue. Their incidents are all one of three: a loop that burns model calls, a gate that was skipped, or a side effect that ran twice.',
  'flow': [
   {'step': 'The state carries identifiers and decisions, not documents.',
    'code': '''import operator
from typing import Annotated
from typing import TypedDict
from langchain_core.messages import AnyMessage

class State(TypedDict):
    ticket_id: str
    messages: Annotated[list[AnyMessage], operator.add]
    steps: Annotated[int, operator.add]
    policy_ids: list[str]          # ids, not text
    refund: dict | None
    approved: bool | None''',
    'lang': 'python'},
   {'step': 'The router has a step cap and an explicit give up, and the graph has a recursion limit as a backstop.',
    'code': '''def route(state: State) -> str:
    if state["steps"] >= 6: return "escalate"
    if state.get("approved") is False: return "escalate"
    last = state["messages"][-1]
    return "tools" if getattr(last, "tool_calls", None) else "review"

app = g.compile(checkpointer=cp)
app.invoke(state, config={"configurable": {"thread_id": f"ticket-{tid}"}, "recursion_limit": 25})''',
    'lang': 'python'},
   {'step': 'Approval is an interrupt before the irreversible node, with a payload a human can act on in seconds.',
    'code': '''def review(state: State) -> dict:
    if not state.get("refund"): return {"approved": True}
    decision = interrupt({"action": "refund", "amount": state["refund"]["amount"],
                          "reason": state["refund"]["reason"], "ticket": state["ticket_id"]})
    return {"approved": decision["approve"]}''',
    'lang': 'python'},
   {'step': 'The side effect is idempotent and the performing node does nothing else.',
    'code': '''def execute(state: State) -> dict:
    if not state["approved"]: return {"result": "rejected"}
    key = f"refund:{state['ticket_id']}"
    if idempotency.claim(key):
        payments.refund(state["refund"]["payment_id"], state["refund"]["amount"])
    return {"result": "refunded"}''',
    'lang': 'python'},
  ],
  'failures': [
   {'what': 'One ticket produced 340 model calls in four minutes and the run died with a recursion limit exception, so the customer got no reply at all.',
    'why': 'The order lookup tool returned a not found error and the router sent control back to the model on any tool call, so the model retried the same call with the same argument. There was no step counter and the only bound was the recursion limit.',
    'fix': 'A six step counter in state, an escalate node that produces a handoff message, and tool errors phrased as instructions not to retry. The same ticket now takes two model calls and escalates, and the recursion limit stayed as a paging backstop.'},
   {'what': 'Refunds were issued without approval for three days after a release, and the interrupt appeared in the code the whole time.',
    'why': 'The graph was compiled without a checkpointer in the worker that handled refunds, and the thread id was generated per request, so the interrupt had no persisted run to pause. The path fell through to the execute node.',
    'fix': 'The checkpointer is now part of the compiled app in every worker, the thread id is derived from the ticket, and a test asserts that no refund is issued between the first invoke and the resume. The refund service also refuses a call without an approval id.'},
   {'what': 'A workflow sent the customer summary email twice after a worker restart, and the second email arrived four minutes after the first.',
    'why': 'The email node ran after the last checkpoint and the process died before the next one, so resume re-executed it. Nothing made the send idempotent because the checkpoint was assumed to be a transaction boundary.',
    'fix': 'Every node with an external side effect takes an idempotency key derived from state and claims it before acting, and the send node does nothing else. A kill-and-resume rehearsal is part of the release checklist for the agent.'},
  ],
  'question': 'Your agent issues a refund without the approval gate firing. What are the three things you would check, in order, and what would each one tell you about the graph or the deployment?'},
 {'title': 'A research tool and its multi-agent workflow',
  'context': 'A research assistant used by analysts at a consulting firm: a supervisor routes to a search agent, a document agent and a summariser, each with its own tools, and the whole run is expected to take two to ten minutes. The output is a cited brief. Their incidents are all one of three: a run that costs far more than expected, a brief with citations that do not exist, and a supervisor that ping pongs between two agents until the limit.',
  'flow': [
   {'step': 'Each specialist is a subgraph with its own state, and the parent shares only the artefacts.',
    'code': '''import operator
from typing import Annotated
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class SharedState(TypedDict):
    question: str
    findings: Annotated[list[dict], operator.add]   # {claim, source_id, quote}
    brief: str

search_graph = StateGraph(SearchState)     # its own state, compiled separately
g.add_node("search", search_graph.compile())''',
     'lang': 'python'},
   {'step': 'The supervisor routes on the artefacts, not on the conversation, and has an explicit stop.',
    'code': '''def supervisor(state: SharedState) -> dict:
    if len(state["findings"]) >= 12 or state.get("brief"):
        return {"next": "done"}
    if not state["findings"]:
        return {"next": "search"}
    return {"next": "summarise"}''',
     'lang': 'python'},
   {'step': 'Citations are validated against retrieved sources before the brief is returned.',
    'code': '''def validate_citations(state: SharedState) -> dict:
    known = {f["source_id"] for f in state["findings"]}
    bad = [c for c in extract_citations(state["brief"]) if c not in known]
    if bad: return {"brief": "", "needs_rework": True, "bad_citations": bad}
    return {"needs_rework": False}''',
     'lang': 'python'},
   {'step': 'Cost is bounded per run with a token budget in state that the supervisor checks.',
    'code': '''import operator
from typing import Annotated
from typing import TypedDict

class SharedState(TypedDict):
    tokens_used: Annotated[int, operator.add]
    budget: int

def supervisor(state: SharedState) -> dict:
    if state["tokens_used"] > state["budget"] * 0.9:
        return {"next": "partial_brief"}      # stop and say what is missing
    if len(state["findings"]) >= 12:
        return {"next": "summarise"}
    return {"next": "search"}''',
     'lang': 'python'},
  ],
  'failures': [
   {'what': 'A single run cost 14 dollars against an expected 60 cents, and the transcript showed the supervisor alternating between the search and document agents forty times.',
    'why': 'The supervisor routed on the last message rather than on the artefacts, and both agents kept saying they needed more information, so the loop had no state based stopping condition. The recursion limit was the only bound.',
    'fix': 'The supervisor now routes on artefacts with an explicit done condition, findings are capped at twelve, and a token budget in state produces a partial brief rather than an endless loop. Cost per run settled under a dollar at p95.'},
   {'what': 'A brief cited two sources that did not exist, and the analyst sent it to a client before checking.',
    'why': 'The summariser was allowed to write citations from memory rather than from the findings list, and nothing validated the identifiers it produced against the sources that were actually retrieved.',
    'fix': 'A validation node compares every citation id in the brief against the findings, and a brief with an unknown citation is sent back for rework rather than returned. The prompt also receives only the findings, with ids, so inventing one is visible.'},
   {'what': 'Every subgraph received the full parent state including the whole conversation, so the context window filled and the summariser started ignoring the newest findings.',
    'why': 'Sharing one state object was convenient and nobody had defined the contract for what each specialist needs. The subgraphs also carried their own copies forward, so history was duplicated at each hop.',
    'fix': 'Each subgraph now receives a scoped input: the question, the findings so far and its own instructions. The shared state holds only the artefacts and the budget, and the summariser sees findings in order with a stable format.'},
  ],
  'question': 'A supervisor loop can alternate between two agents forever without ever erroring. What in your state design would make that impossible rather than merely unlikely?'},
]

PROJECTS = [
 {'title': 'A graph with state you can reason about',
  'brief': 'Build a four node workflow with typed state, one reducer, one conditional edge and an explicit give up path. Then write the three tests that make it safe: the reducer accumulates, the router terminates on a bad input, and no side effect happens before an approval.',
  'time': '5 hours',
  'stack': 'Python 3.12, langgraph, a fake LLM for tests, pytest',
  'steps': [
   {'text': 'Design the state first, with identifiers and decisions rather than documents.',
    'code': '''import operator
from typing import Annotated
from typing import TypedDict
from langchain_core.messages import AnyMessage

class State(TypedDict):
    question: str
    messages: Annotated[list[AnyMessage], operator.add]
    steps: Annotated[int, operator.add]
    answer: str''',
    'lang': 'python'},
   {'text': 'Make the router total: every path returns a node that exists, including the failure one.',
    'code': '''def route(state: State) -> str:
    if state["steps"] >= 6: return "escalate"
    if state.get("answer"): return "done"
    return "agent"''',
    'lang': 'python'},
   {'text': 'Test the invariants, not the prose in the answer.',
    'code': '''from langchain_core.messages import HumanMessage
from agent_graph import app, cfg, mailer        # the module built in step 2

def test_messages_accumulate():
    out = app.invoke({"messages": [HumanMessage("hi")]}, cfg)
    assert len(out["messages"]) == 2            # human plus reply

def test_bad_input_escalates_within_six_steps():
    out = app.invoke({"messages": [HumanMessage("!!!")]}, cfg)
    assert out["steps"] <= 6 and out["answer"]  # a path out, not an exception

def test_no_email_before_approval():
    app.invoke({"messages": [HumanMessage("refund ticket 42")]}, cfg)
    assert mailer.sent == []                    # the gate held''',
    'lang': 'python'},
  ],
  'done': [
   'A graph where every path ends in a node, including the one that gives up',
   'A reducer on the field that accumulates and a test that fails if it is removed',
   'Three invariant tests that run in CI without calling a real model',
  ],
  'learn': 'The graph is a description of control flow. If the description does not include a failure path, the failure path is an exception, and an exception in an agent is a customer who gets nothing.'},
 {'title': 'Checkpointed, resumable, interruptible',
  'brief': 'Add a Postgres checkpointer, a thread id derived from a business id, an interrupt before an irreversible step and idempotent side effects. Then rehearse a crash: kill the worker between the side effect and the next checkpoint and prove the resume does not duplicate it.',
  'time': '6 hours',
  'stack': 'Postgres, langgraph checkpointer, a fake mailer, a script that kills the process',
  'steps': [
   {'text': 'Compile with the checkpointer and derive the thread id from the object, not the request.',
    'code': '''app = g.compile(checkpointer=PostgresSaver.from_conn_string(DB_URL))
cfg = {"configurable": {"thread_id": f"ticket-{ticket_id}"}}''',
    'lang': 'python'},
   {'text': 'Put the interrupt before the side effect and keep the performing node tiny and idempotent.',
    'code': '''def send(state):
    if not idempotency.claim(f"send:{state['ticket_id']}"): return {"sent": True}
    mailer.send(state["email"]); return {"sent": True}''',
    'lang': 'python'},
   {'text': 'Rehearse the crash and assert one email, one refund, one side effect.',
    'code': '''# kill -9 between the send and the next checkpoint, then invoke(None, cfg)
assert mailer.count("ticket-42") == 1''',
    'lang': 'python'},
  ],
  'done': [
   'A run that resumes after a restart without repeating a side effect',
   'An approval gate that cannot be skipped by a deployment mistake',
   'A rehearsal script in the repo that proves both, run before a release',
  ],
  'learn': 'Persistence gives you resume, and resume gives you the obligation to be idempotent. The checkpoint is a recovery point, not a transaction.'},
 {'title': 'A bounded agent loop with a cost budget',
  'brief': 'Build an agent with tools, a step cap, a token budget in state, and a fallback node that produces a useful answer when either is hit. Instrument model calls, tokens and cost per run, and alert on the tail rather than the mean.',
  'time': '5 hours',
  'stack': 'Python, langgraph, a tool allow list, a metrics endpoint',
  'steps': [
   {'text': 'Count steps and tokens in state with reducers, and check both in the router.',
    'code': '''import operator
from typing import Annotated
from typing import TypedDict
from langchain_core.messages import AnyMessage

class State(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    steps: Annotated[int, operator.add]
    tokens: Annotated[int, operator.add]
    budget: int

def route(state: State) -> str:
    if state["steps"] >= 6 or state["tokens"] > state["budget"]:
        return "fallback"
    last = state["messages"][-1]
    return "tools" if getattr(last, "tool_calls", None) else "agent"''',
    'lang': 'python'},
   {'text': 'Return tool failures as observations with an instruction not to retry, so the model stops repeating the call.',
    'code': '''from langchain_core.tools import tool

@tool
def lookup(order_id: str) -> str:
    """Look up an order. If this returns an error, escalate rather than retrying."""
    try:
        return orders.summary(order_id)
    except NotFound:
        return "ERROR not_found: do not retry, ask the user to confirm the id."''',
    'lang': 'python'},
   {'text': 'Emit cost per run as a metric and alert on the p99, which is where the runaway lives.',
    'code': '''metrics.histogram("agent.cost_usd", cost, tags={"intent": intent})
# alert: p99 over 3x median for 15 minutes''',
    'lang': 'python'},
  ],
  'done': [
   'A runaway input that ends in a fallback answer instead of an exception, in under ten seconds',
   'Cost and token metrics per run with an alert on the tail',
   'A test with a tool that always fails, asserting the fallback path is taken',
  ],
  'learn': 'An agent loop is a spend loop. The cap has to be in the state, checked by the router, and visible in a metric, or the first time you learn about it is the invoice.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "system design", "practical",
 "system design", "system design", "practical", "practical", "debugging"]
