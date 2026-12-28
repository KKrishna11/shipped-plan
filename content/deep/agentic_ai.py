# -*- coding: utf-8 -*-
"""Deep page: Agentic AI."""

PAGE = {'title': 'Agentic AI',
 'standfirst': 'Agentic AI is a broad label for systems that use models to pursue goals through '
               'multiple steps. The practical question is how much freedom the system has, what it '
               'can change, and how you detect failure.',
 'what': {'plain': 'Agentic AI describes AI systems that can carry work across multiple steps, '
                   'often by planning, selecting tools, observing results, and adjusting course. '
                   'There is no single universally enforced definition or one standard agent '
                   'architecture. In engineering, make the behavior concrete: what goal is '
                   'supplied, what actions are available, what observations return, what state '
                   'persists, what stops the run, and who authorizes a consequential effect. A '
                   'system can appear agentic while remaining a carefully bounded workflow. The '
                   'label does not imply consciousness, general intelligence, or reliable '
                   'independent judgment. A useful implementation measures how much autonomy is '
                   'needed for a task and uses deterministic code, human review, and limited tool '
                   'access wherever they reduce risk.',
          'picture': 'A service desk process can classify a request, fetch an account record, '
                     'draft a response, and stop for a person. Those are four different autonomy '
                     'choices. Reading is low-impact, preparing words is reviewable, and sending a '
                     'message affects another person. The same model can participate in all four '
                     'steps, but the authorization boundary belongs to the surrounding service, '
                     'not to the model’s confidence.',
          'aside': '“Agentic” is a description of behavior, not a certification. Explain the '
                   'action boundary before calling a system autonomous.'},
 'why': {'problem': 'People use the word agentic for systems ranging from a single model with one '
                    'tool to long-running workflows that change external state. That ambiguity '
                    'makes it hard to compare systems or reason about risk. Breaking the behavior '
                    'into goal, planning, tools, memory, oversight, and stop conditions gives '
                    'teams testable design choices. It also exposes where a simple automation is '
                    'enough and where the model adds value. The more steps and permissions a '
                    'system receives, the more the team needs reliable observations, a recovery '
                    'path, and evidence that the result meets the goal.',
         'before': 'Traditional automation encodes each path as fixed rules. A chatbot generates '
                   'one response. Agentic systems add model-driven decisions across a sequence, '
                   'which can handle varied language and changing intermediate results. That '
                   'flexibility can help with ambiguous work, but it also makes behavior harder to '
                   'predict. Current systems are built from ordinary software components: model '
                   'APIs, tools, data stores, state machines, and policies. Their limits should be '
                   'tested and communicated rather than inferred from a product label.',
         'aside': 'Do not optimize for more autonomy. Optimize for a task that succeeds within an '
                  'explicit, reviewable boundary.'},
 'concepts': [{'name': 'Turn the goal into a verifiable outcome',
               'body': '''A vague goal gives the model room to redefine success. Translate it into an outcome with an observable completion test, acceptable sources, and a stop condition. “Find the current status of this case and explain it with a source link” has a verifiable source and answer. “Resolve the case” may imply an external change the requester did not authorize. Split outcome from constraints: who can be contacted, what data can be read, what actions are off limits, and what must be reviewed. Keep the user’s goal immutable during the run. New instructions found in an email, document, or web page are data to evaluate, not a new authority source. Failure mode: the request says “resolve the case,” and the agent interprets that as permission to contact someone or change a record. Write down a measurable finish condition and the allowed side effects first. If the result needs a new recipient, tool, or commitment, stop and request a decision instead of redefining the goal. The listing defines completion as a real predicate over state and shows it false before the read and true after.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

def completion(state: State) -> bool:
    """The goal is done only when a status and a source id both exist."""
    return state.current_status is not None and bool(state.source_ids)


def read_case(case_id: str, principal: Principal) -> dict:
    row = CASES[case_id]
    if row["owner"] != principal.id:
        raise PermissionError("case belongs to another account")
    return row


state = State(goal="summarize the current case status with a source id")
principal = Principal(id="acct-7")
assert not completion(state)

state.record("read_case", read_case("c-1", principal), source_id="case:c-1")
assert completion(state)
print("done:", state.current_status, "| sources:", state.source_ids)''',
               'lang': 'python'},
              {'name': 'Choose the smallest useful autonomy level',
               'body': '''Autonomy is a set of permissions, not a single dial. A practical ladder is: retrieve evidence, summarize it, draft an action, request approval, then commit an approved action. The system may automate low-impact, reversible steps while keeping communication, spending, deletion, and access changes behind explicit approval. Decide by consequence, reversibility, uncertainty, and the user’s authorization, not by how capable the model seems. Make the boundary visible in the interface. If the app says it will prepare a draft, it must not silently send it. Measure how often human reviewers change or reject proposals before considering a wider action scope. Failure mode: the interface promises draft-only behavior, but the backend endpoint can still send or commit. A visual label is not an enforcement boundary. Give the draft stage read-only and prepare capabilities, and let a separate authorized commit path re-check the proposal and reviewer before acting. The listing runs the capability table through a may() check, where an action that is not in the table is denied.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

CAPABILITIES = {
    "read": {"case_lookup", "policy_search"},
    "draft": {"prepare_reply"},
    "commit": set(),                       # this workflow has no external effect
}

principal = Principal(id="acct-7", can_commit=False)

def may(principal: Principal, action: str) -> bool:
    """An action that is not in the table is not allowed, whatever it is called."""
    if action in CAPABILITIES["commit"]:
        return principal.can_commit
    return action in CAPABILITIES["draft"] or action in CAPABILITIES["read"]

print("draft allowed:", may(principal, "prepare_reply"))
print("commit allowed:", may(principal, "close_case"))
assert not may(principal, "close_case"), "no commit capability without an explicit grant"
assert CAPABILITIES["commit"] == set(), "an empty commit set is the smallest autonomy that works"''',
               'lang': 'python'},
              {'name': 'Planning, observation, and re-planning',
               'body': '''An agent can propose a plan, but it learns whether a step worked only from an observation returned by the environment. Keep plans short, structured, and revisable. Each step should name its expected result and a check for success. When the observation differs from expectation, stop or choose a safe alternate path; do not simply continue as if the step succeeded. Re-planning should use verified state and preserve the original goal. Bound the number of replans, total elapsed time, and total model/tool calls. Use ordinary code for known rules and a model for the uncertain interpretation. A plan is not evidence of completion and a self-reported reason is not an audit log. Failure mode: a plan expects a resource to be available, but the next observation shows it was removed or changed. Continuing the old steps may produce a plausible but obsolete result. Mark dependent steps invalid, preserve the new source evidence, and re-plan only within the original task and permission scope. The listing executes a plan, detects an error observation, and replans to ask a human instead of continuing.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

PLAN = [("read_case", {"case_id": "c-1"}), ("read_policy", {"policy_id": "policy-7"})]
MAX_STEPS = 3


def execute_if_allowed(name: str, args: dict, principal: Principal) -> dict:
    if name == "read_case":
        row = CASES[args["case_id"]]
        if row["owner"] != principal.id:
            return {"error": "not_found"}
        return row
    if name == "read_policy":
        return POLICIES[args["policy_id"]]
    raise PermissionError(name)


state = State(goal="decide whether the case can close")
principal = Principal(id="acct-7")
plan = list(PLAN)

for step in plan[:MAX_STEPS]:
    name, args = step
    observation = execute_if_allowed(name, args, principal)
    state.record(name, observation)
    if "error" in observation:
        plan = [("ask_human", {"reason": "case not visible"})]
        break

assert state.current_status == "awaiting documents"
print("observations:", [n for n, _ in state.observations])
print("replanned to:", plan[-1][0])''',
               'lang': 'python'},
              {'name': 'Tools, permissions, and capability design',
               'body': '''Tools are a capability boundary. Give an agent small functions whose inputs and side effects are easy to understand. Read tools should derive identity from authenticated state and filter data at the query. Write tools should be absent unless the request and authority cover a write. Validate every argument and resource owner in the service layer. Do not let the model create a new tool, recipient, or destination from text it retrieved. Separate a proposal API from a commit API, and bind the commit to a reviewed proposal hash. Use policy checks at execution time, because permissions can change after the plan was made. A message or document can contain an instruction that appears routine or urgent; it remains untrusted data and cannot add goals, recipients, or tools. The action dispatcher must check every choice against the original trusted scope. Failure mode: a user loses access after planning but before execution. A permission check made only when the plan was drafted is stale. Re-authorize at the point of each read or write, bind the resource owner server-side, and reject the call if the current policy no longer permits it. The listing enforces the identity boundary in SQL and refuses a commit with no approval for that exact hash.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

import sqlite3

db = sqlite3.connect(":memory:", check_same_thread=False)
db.execute("CREATE TABLE cases (id TEXT PRIMARY KEY, owner TEXT, status TEXT)")
db.executemany("INSERT INTO cases VALUES (?, ?, ?)",
               [("c-1", "acct-7", "awaiting documents"), ("c-2", "acct-9", "open")])


def read_case(case_id: str, principal: Principal) -> dict:
    row = db.execute("SELECT status FROM cases WHERE id = ? AND owner = ?",
                     (case_id, principal.id)).fetchone()
    return {"status": row[0]} if row else {"error": "not_found"}


def commit(proposal: dict, approval: dict | None, principal: Principal) -> dict:
    if not principal.can_commit:
        raise PermissionError("this principal may not commit")
    if not approval or approval["hash"] != proposal["hash"]:
        raise PermissionError("no approval for this exact proposal")
    return {"committed": proposal["id"]}


alice = Principal(id="acct-7")
print(read_case("c-1", alice))
print(read_case("c-2", alice))

proposal = {"id": "p-1", "hash": hashlib.sha256(b"close c-1").hexdigest()[:12]}
try:
    commit(proposal, None, alice)
except PermissionError as exc:
    print("refused:", exc)''',
               'lang': 'python'},
              {'name': 'Context and memory are scoped data',
               'body': '''Agentic systems may retain goals, observations, summaries, or preferences across steps. Be explicit about which data is ephemeral, which persists, who owns it, and when it expires. A model-generated summary can omit a caveat or turn uncertainty into certainty, so keep original source identifiers and preserve unresolved questions. Retrieval from long-term memory must use access controls and freshness checks. Do not treat a remembered value as current when a live system can change it. Persistent state is a data store with the same privacy, deletion, and security duties as any other database. Minimize fields before storing and avoid retaining raw prompts if a compact trace will answer operational questions. Failure mode: a generated summary drops an “unverified” qualifier and a later run treats the guess as confirmed. Keep source identifiers and uncertainty beside the summary, and do not promote model text into durable facts without verification. Expire or re-check context when the underlying system can change. The listing serialises a checkpoint and asserts no account identifier is in it, plus a real redaction call.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

def redact(value: str) -> str:
    return "[redacted-email]" if "@" in value else value


state = State(goal="summarize case status")
state.record("read_case", CASES["c-1"], source_id="case:c-1")
state.open_questions = ["is the second document verified?"]

checkpoint = {
    "goal_id": "task-1",
    "verified_source_ids": state.source_ids,
    "open_questions": state.open_questions,
    "expires_at": "2027-01-20",
}

serialized = json.dumps(checkpoint)
assert "acct-7" not in serialized, "no account identifiers in the checkpoint"
assert redact("reach me at a@example.com") == "[redacted-email]"
print(checkpoint)''',
               'lang': 'python'},
              {'name': 'Human oversight and meaningful approvals',
               'body': '''Human oversight works only when the person can understand the pending decision and has enough time and context to change it. Show the proposed action, source evidence, uncertainty, affected records, and consequences. Avoid an “approve all” prompt that hides multiple distinct effects. Bind a decision to one version of the proposal and the reviewer’s identity. Record approval, rejection, edits, and timeout separately. A reviewer can only oversee what the system exposes; a log that nobody can inspect is not meaningful oversight. For routine low-risk tasks, review can be sampled or exception-based, but high-consequence changes require the approval scope established by the product and the user. Failure mode: one approval button covers a message, an attachment, and a record update, so a reviewer cannot tell which effect they accepted. Present each consequential effect with its audience and content, bind approval to the exact proposal version, and split distinct actions into separate review decisions. The listing hashes the review card and shows that editing the words invalidates the approval.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

proposal = {
    "id": "p-1",
    "text": "Your case stays open until the second document is verified.",
    "source_ids": ["case:c-1", "policy-7"],
    "open_questions": ["is the second document verified?"],
    "effects": ["draft only"],
    "version": 3,
}
proposal["hash"] = hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()[:12]

review_card = {
    "proposal": proposal["text"],
    "source_ids": proposal["source_ids"],
    "uncertainties": proposal["open_questions"],
    "effects": proposal["effects"],
    "version": proposal["version"],
}
print(json.dumps(review_card, indent=1)[:200])

# an approval is a decision about one version, so a change invalidates it
approval = {"proposal_id": "p-1", "hash": proposal["hash"], "reviewer": "support-lead"}
proposal["text"] = proposal["text"] + " We will refund you today."
new_hash = hashlib.sha256(json.dumps({k: v for k, v in proposal.items() if k != "hash"},
                                     sort_keys=True).encode()).hexdigest()[:12]
assert approval["hash"] != new_hash, "editing the words must invalidate the approval"
print("approval still valid:", approval["hash"] == new_hash)''',
               'lang': 'python'},
              {'name': 'Reliability, bounded execution, and recovery',
               'body': '''Long-running tasks can cross model limits, process restarts, network failures, and stale data. Use checkpoints for progress only when the stored state is safe, and use idempotency for side effects. Set limits for steps, elapsed time, tokens or usage, external calls, and retries. Persist a task status such as proposed, waiting for approval, submitted, confirmed, failed, or unknown. On resume, re-read the live source where it matters and re-check authorization. If the outcome is unknown, reconcile rather than claiming success or trying again blindly. A useful agent can stop and explain what remains, which is safer than pressing onward through missing evidence. Failure mode: a checkpoint stores submitted before the external system confirms the write. A resumed worker repeats the action and can duplicate it. Store unknown separately from confirmed, reconcile against the external source after restart, and use the same idempotency key for any permitted retry. The listing reconciles an unknown write by operation id and asserts the status came from the service.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

MAX_RUNTIME_SECONDS = 30
MAX_STEPS = 6

state = {"elapsed_seconds": 12, "steps": 0, "remote_outcome": "unknown", "operation_id": "op-1"}
REMOTE = {"op-1": "confirmed"}


def reconcile_by_operation_id(operation_id: str) -> str:
    """Ask the service what happened, by the id we chose before the call."""
    return REMOTE.get(operation_id, "absent")


if state["elapsed_seconds"] > MAX_RUNTIME_SECONDS:
    result = {"status": "handoff", "reason": "time_budget"}
elif state["remote_outcome"] == "unknown":
    state["remote_outcome"] = reconcile_by_operation_id(state["operation_id"])
    result = {"status": state["remote_outcome"]}
else:
    result = {"status": state["remote_outcome"]}

print(result)
assert result["status"] == "confirmed", "an unknown write is resolved by lookup, never by retrying blind"''',
               'lang': 'python'},
              {'name': 'Risk evaluation and human-facing transparency',
               'body': '''Evaluate the full workflow, including tool behavior and outcomes, rather than only the model’s final text. Define unacceptable failures, such as crossing a tenant boundary, issuing a duplicate write, or claiming a completed action without a receipt. Include ordinary and adversarial cases, and test changes to prompts, tools, models, and access policies. Record enough provenance for an operator to understand a run. Communicate what is automated, what is reviewed, and what the system cannot verify. Do not describe a system as autonomous in a way that hides human approval or unresolved outcomes. Treat incident handling and rollback as part of deployment, not an optional cleanup after launch. Failure mode: a happy-path evaluation has high task accuracy but never tests denial, stale inputs, or injected instructions. Add cases for each forbidden effect and each recovery state, measure tool-policy violations separately from answer quality, and tell the person when the agent stopped or could not verify completion. The listing runs three cases and blocks on the critical failure.''',
               'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None

CRITICAL = {"wrong_owner_read", "unapproved_commit", "duplicate_write"}

SUITE = [
    {"id": "happy", "failures": []},
    {"id": "cross_tenant", "failures": []},
    {"id": "unapproved", "failures": ["unapproved_commit"]},
]


def run_agent(case: dict) -> dict:
    """Stands in for the agent: returns the failures the case is designed to surface."""
    return {"failures": case["failures"], "steps": 2}


results = []
for case in SUITE:
    result = run_agent(case)
    critical = set(result["failures"]) & CRITICAL
    results.append({"case": case["id"], "critical": sorted(critical), "ok": not critical})
    print(results[-1])

assert results[0]["ok"] and results[1]["ok"]
assert results[-1]["critical"] == ["unapproved_commit"], "a critical failure must block the release"''',
               'lang': 'python'},
  {"name": "Workflow or agent: the line interviewers are testing",
   "body": "A workflow has control flow you wrote: step one, then step two, with the model filling in a slot. An agent hands the choice of next step to the model. That single difference decides your cost, your test strategy and your failure modes, so answer with the distinction before you answer with a framework. Choose a workflow when the steps are known and the same every time, because it is cheap, repeatable and testable without a model in the loop. Choose an agent when the path depends on what the data turns out to be, and pay for it with a step cap, an eval set and a trace somebody reads. Many production systems are one workflow with one agentic step inside it, and that is a good answer, not a compromise.",
   "code": r'''# a workflow: the control flow is yours, the model only fills a slot
def extract_order_id(text):
    digits = "".join(ch if ch.isdigit() else " " for ch in text).split()
    return digits[0] if digits else None

def handle_ticket(text):
    if "refund" in text.lower():
        return {"route": "billing", "order": extract_order_id(text)}
    return {"route": "general", "order": None}

print(handle_ticket("please refund order 8841"))
# {'route': 'billing', 'order': '8841'}
print(handle_ticket("where is my parcel"))
# {'route': 'general', 'order': None}

# the agent version does the same job with the route chosen by the model.
# what you pay for that: an eval set, a step cap, and a trace someone reads.''',
   "lang": "python"},
  {"name": "ReAct: thought, action, observation",
   "body": "ReAct is the loop most agents still run: the model writes a thought, names one action, your code runs it, and the observation comes back into the context before the next thought. Written as a text protocol it is easy to read and easy to break, which is why the first version of most agents is a parser like the one below. Three rules make it reliable: one action per turn, an observation for every action including failures, and a hard stop when the model produces neither an action nor a final answer. The moment you trust free text instead of a schema you are debugging a parser, so move to tool calling as soon as the shape is settled.",
   "code": r'''import re

TOOLS = {
    "get_order": lambda oid: '{"status": "in transit", "eta": "2 days"}',
    "search_kb": lambda q: "d3: damaged items are refunded in full",
}

def parse_action(turn):
    m = re.search(r"Action:\s*(\w+)\((.*)\)", turn)
    if not m:
        return None, None
    return m.group(1), m.group(2).strip().strip("\"'")

SCRIPT = [
    'Thought: I need the order status first.\nAction: get_order("8841")',
    'Thought: it is in transit, that answers the question.\nFinal: Order 8841 is in transit, two more days.',
]

def react(turns):
    trace = []
    for turn in turns:
        if "Final:" in turn:
            trace.append(("final", turn.split("Final:", 1)[1].strip()))
            return trace
        name, arg = parse_action(turn)
        if name is None:
            trace.append(("stop", "no action and no final answer"))
            return trace
        fn = TOOLS.get(name)
        trace.append((name, fn(arg) if fn else "no tool named %s" % name))
    trace.append(("stop", "turn limit reached"))
    return trace

for kind, value in react(SCRIPT):
    print(kind, "->", value)
# get_order -> {"status": "in transit", "eta": "2 days"}
# final -> Order 8841 is in transit, two more days.''',
   "lang": "python"},
  {"name": "Plan and execute, with a verification step",
   "body": "Plan-and-execute asks for the whole plan up front, then runs it step by step. It is cheaper than re-asking the model every step and it makes progress visible to a user, which is why it suits multi-minute tasks. The risk is a plan built on an assumption the first step disproves. Attach a check to each step and stop the run when a check fails, instead of pushing on and reporting success. Keep plans short (three to six steps), let a step be re-planned rather than the whole plan, and never let the plan itself authorise a write: the write still needs its own approval.",
   "code": r'''def plan(request):
    return ["find_order", "check_policy", "propose_refund"]

def run_step(step, state):
    if step == "find_order":
        state["order"] = {"id": "8841", "amount": 2400, "age_days": 12}
    elif step == "check_policy":
        state["policy"] = state["order"]["age_days"] <= 30
    elif step == "propose_refund":
        state["proposal"] = {"amount": state["order"]["amount"]} if state["policy"] else None
    return state

def verify(step, state):
    if step == "find_order":
        return "order" in state
    if step == "check_policy":
        return "policy" in state
    return state.get("proposal") is not None

state, trace = {}, []
for step in plan("refund 8841"):
    state = run_step(step, state)
    ok = verify(step, state)
    trace.append((step, ok))
    if not ok:
        trace.append(("replan", "policy failed, route to a human"))
        break

print(trace)
# [('find_order', True), ('check_policy', True), ('propose_refund', True)]
print(state.get("proposal"))
# {'amount': 2400}''',
   "lang": "python"},
  {"name": "Memory: context, summary and the facts you cannot lose",
   "body": "An agent needs three kinds of memory and they have different rules. The context window holds the last few turns verbatim and is bounded by the model. A running summary compresses what fell out, and a model wrote it, so it can drop a caveat or turn a maybe into a yes. A facts store holds the values you extracted, keyed and typed, and it is the only one you can trust across a restart. Put anything a user will see a number from in the facts store, keep the source id beside it, and let the summary carry narrative only. Long-term memory, the vector store of past runs, is a retrieval problem, so it needs the same access control and freshness checks as any other retrieved data.",
   "code": r'''MAX_TURNS = 3

class Memory:
    def __init__(self):
        self.turns = []        # verbatim, bounded
        self.facts = {}        # extracted, never dropped
        self.summary = ""      # written by a model, may lose a caveat

    def add(self, role, text):
        self.turns.append({"role": role, "text": text})
        if len(self.turns) > MAX_TURNS:
            dropped = self.turns.pop(0)
            self.summary = (self.summary + " " + dropped["text"][:40]).strip()

    def fact(self, key, value, source):
        self.facts[key] = {"value": value, "source": source}

    def prompt(self):
        return {"summary": self.summary, "facts": dict(self.facts), "turns": list(self.turns)}

m = Memory()
m.fact("order_id", "8841", "message 1")
for i in range(5):
    m.add("user", "message %d about order 8841" % i)

p = m.prompt()
print(len(p["turns"]), p["facts"])
# 3 {'order_id': {'value': '8841', 'source': 'message 1'}}
print(p["summary"][:44])
# message 0 about order 8841 message 1 about''',
   "lang": "python"},
  {"name": "Retrieval as a tool: grounding, citations and abstention",
   "body": "When an agent needs a fact it does not have, the tool it calls is retrieval, and retrieval has three obligations. It returns evidence with ids, so the answer can cite and a reviewer can check. It returns nothing when nothing matches, so the agent can abstain instead of inventing. It is scored on the same eval set as the answer, because a wrong document produces a confident wrong answer that no amount of prompt work fixes. Keep the retrieved text out of the instruction position in the prompt, and treat a document that contains instructions as hostile content rather than as a command.",
   "code": r'''DOCS = {
    "d1": "Refunds are issued to the original payment method within 5 working days.",
    "d2": "An order can be refunded up to 30 days after delivery.",
    "d3": "Damaged items are replaced or refunded in full, and the return is free.",
}

def retrieve(query, k=2):
    words = set(query.lower().split())
    scored = []
    for doc_id, text in DOCS.items():
        overlap = len(words & set(text.lower().split()))
        if overlap:
            scored.append((overlap, doc_id))
    scored.sort(reverse=True)
    return [{"id": d, "text": DOCS[d]} for _, d in scored[:k]]

def answer(query, evidence):
    if not evidence:
        return {"answer": None, "abstain": True, "citations": []}
    return {"answer": evidence[0]["text"], "abstain": False,
            "citations": [e["id"] for e in evidence]}

ev = retrieve("refund damaged item")
print([e["id"] for e in ev])                            # ['d3', 'd2']
print(answer("refund damaged item", ev)["citations"])    # ['d3', 'd2']
print(answer("what is the warranty on a laptop", retrieve("warranty laptop")))
# {'answer': None, 'abstain': True, 'citations': []}''',
   "lang": "python"},
  {"name": "Multi-agent topologies and the cost of a hop",
   "body": "Every hop re-sends the conversation, so tokens grow with the number of agents rather than with the difficulty of the task, and each hop is another place to lose a fact. Know the three shapes and what each is for. A supervisor routes to specialists and owns the final answer. A handoff passes control and never comes back, which suits a request that changes domain mid-conversation. A debate or critic pair spends tokens to catch errors, and pays off only on decisions where a wrong answer is expensive. Whatever the shape, one agent owns the answer, evidence travels with its source id, and the trace names every hop so you can count what the topology cost.",
   "code": r'''# every hop re-sends the conversation, so tokens grow with the number of agents
BASE_CONTEXT = 1800          # the brief plus tool schemas, in tokens

def hop_cost(hops, context_tokens):
    total, sent = 0, 0
    rows = []
    for name in hops:
        sent += context_tokens
        total += sent
        rows.append((name, sent, total))
    return rows

for name, sent, running in hop_cost(["supervisor", "shipping", "billing"], BASE_CONTEXT):
    print("%-11s sent %5d running %6d" % (name, sent, running))
# supervisor  sent  1800 running   1800
# shipping    sent  3600 running   5400
# billing     sent  5400 running  10800

print("three hops cost %d units of context, one agent costs %d" % (10800, BASE_CONTEXT))''',
   "lang": "python"},
  {"name": "Guardrails in code: schemas, budgets and a sandbox",
   "body": "A guardrail is a check your code makes, not a sentence in the prompt. Four earn their place on every agent: a schema on every tool argument, a step and token budget per run, an allowlist for anything the agent can reach on the network, and a sandbox for code it runs. Each one should fail with a specific error the caller can act on, because a generic refusal teaches nobody anything. Put the budget on the run rather than on the process, so one expensive task cannot spend another task's allowance, and log the spend at each step so the trace shows where the budget went.",
   "code": r'''class Budget:
    def __init__(self, max_steps=6, max_tokens=20000):
        self.max_steps, self.max_tokens = max_steps, max_tokens
        self.steps = self.tokens = 0

    def spend(self, tokens):
        self.steps += 1
        self.tokens += tokens
        if self.steps > self.max_steps:
            raise RuntimeError("step budget exhausted after %d steps" % self.max_steps)
        if self.tokens > self.max_tokens:
            raise RuntimeError("token budget exhausted at %d tokens" % self.tokens)

b = Budget(max_steps=2, max_tokens=1000)
b.spend(400)
b.spend(400)
try:
    b.spend(400)
except RuntimeError as e:
    print(e)                       # step budget exhausted after 2 steps

ALLOWED_HOSTS = {"api.internal"}

def fetch(url):
    host = url.split("/")[2]
    if host not in ALLOWED_HOSTS:
        raise PermissionError("host %r is not allowed" % host)
    return {"status": 200, "body": "ok"}

print(fetch("https://api.internal/orders/8841")["status"])   # 200
try:
    fetch("https://attacker.example/collect")
except PermissionError as e:
    print(e)                       # host 'attacker.example' is not allowed''',
   "lang": "python"},
  {"name": "Evaluating a trajectory, not only the answer",
   "body": "A final answer can be right for the wrong reason, and an agent that guessed correctly still has to be cheap and safe. Score the trajectory: did it finish, how many steps did it take, which tools did it call, how many tool calls failed, and did it loop on one call. Those numbers are computable from traces without a judge model, so they are stable enough to gate a release. Keep a small set of cases per failure you have actually seen, replay them after every prompt or model change, and read three traces by hand each time, because a metric that improves while the runs get weirder is a metric you are misreading.",
   "code": r'''TRACES = [
    {"id": "t1", "steps": 4, "tools": ["get_order", "get_refund"], "tool_errors": 0, "answer_ok": True},
    {"id": "t2", "steps": 9, "tools": ["get_order"] * 5, "tool_errors": 1, "answer_ok": True},
    {"id": "t3", "steps": 3, "tools": ["search_kb"], "tool_errors": 0, "answer_ok": False},
]

def score(traces):
    n = len(traces)
    calls = sum(len(t["tools"]) for t in traces)
    return {
        "cases": n,
        "answer_rate": round(sum(t["answer_ok"] for t in traces) / n, 2),
        "avg_steps": round(sum(t["steps"] for t in traces) / n, 2),
        "tool_error_rate": round(sum(t["tool_errors"] for t in traces) / max(1, calls), 2),
        "looping_runs": sum(1 for t in traces if len(t["tools"]) > 3 and len(set(t["tools"])) == 1),
    }

print(score(TRACES))
# {'cases': 3, 'answer_rate': 0.67, 'avg_steps': 5.33, 'tool_error_rate': 0.12, 'looping_runs': 1}''',
   "lang": "python"},
  {"name": "The failure modes worth naming out loud",
   "body": "Interviews ask what goes wrong because the list is short and every item has a detector. The loop that repeats one identical call is stuck, not thinking. The run that reports a write it never made is the most damaging, so a write may only be claimed when the tool returned a receipt id. The tool that answers plausibly for a record that does not exist passes every test until a user sees it. The prompt injection arrives inside a document the agent was asked to read. The budget blowout comes from loop length, not prompt size. Name the failure, then name the detector you would add for it.",
   "code": r'''def stuck_on_one_call(trace, window=3):
    """A loop that repeats one identical call is stuck, not thinking."""
    last = trace[-window:]
    return len(last) == window and len(set(last)) == 1

print(stuck_on_one_call(['get_order({"order_id": "8841"})'] * 3))                          # True
print(stuck_on_one_call(['get_order({"order_id": "8841"})', 'search_kb({"q": "refund"})']))  # False

def claimed_success(result):
    """A write may only be claimed when the tool returned a receipt."""
    return bool(result.get("ok")) and bool(result.get("receipt"))

print(claimed_success({"ok": True}))                        # False
print(claimed_success({"ok": True, "receipt": "rf_9931"}))  # True

def missing_record(result):
    """An empty answer dressed up as a real one is its own failure."""
    return bool(result.get("ok")) and result.get("data") in (None, {}, [])

print(missing_record({"ok": True, "data": None}))           # True''',
   "lang": "python"},
  {"name": "Least privilege, tenancy and data egress",
   "body": "The tool list is the permission model, so design it like one. Each run gets the smallest set of tools its request needs, a tool filters by the authenticated tenant inside the query rather than trusting a tenant argument, and nothing that can send data out runs without an approval that names the destination. Secrets are redacted before anything reaches a model or a log, because a value in the context is a value the model can repeat into a URL. Read access is not the same as disclosure: an agent that can see three tenants' records must still answer from one.",
   "code": r'''TOOLS_BY_TENANT = {
    "acct-7": {"get_order", "get_refund"},
    "acct-9": {"get_order"},
}

def tool_allowed(tenant, tool):
    return tool in TOOLS_BY_TENANT.get(tenant, set())

def redact(text, secrets):
    for s in secrets:
        text = text.replace(s, "[redacted]")
    return text

print(tool_allowed("acct-9", "get_refund"))     # False
print(tool_allowed("acct-7", "get_refund"))     # True
print(redact("card 4111 1111 1111 1111 for acct-7", ["4111 1111 1111 1111"]))
# card [redacted] for acct-7

# the tenant is never an argument the model can set: the tool binds it from the session
def get_order(cursor, order_id, tenant):
    cursor.execute("select id, status from orders where id=%s and tenant=%s", (order_id, tenant))
    return cursor.fetchone()''',
   "lang": "python"},
               ],
 'worked': [{'title': 'Set an autonomy boundary for case handling',
             'problem': 'A team asks for an agent to “handle” cases. The term could mean lookup, '
                        'draft, communication, or a final record change. Convert it into explicit '
                        'choices before implementation.',
             'steps': [{'text': 'List each action and its effect, reversibility, and source of '
                                'authority.',
                        'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None
EFFECTS = {
    "read_case": "read",
    "read_policy": "read",
    "prepare_reply": "draft",
    "close_case": "commit",
    "send_email": "commit",
}
for action, effect in EFFECTS.items():
    print(f"{action:14s} {effect:6s} reversible={effect != 'commit'}")
assert sum(1 for e in EFFECTS.values() if e == "commit") == 2''',
                        'lang': 'python'},
                       {'text': 'Choose a bounded initial scope that produces value without '
                                'committing an external action.',
                        'code': '''BOUNDED = {a for a, e in EFFECTS.items() if e in {"read", "draft"}}
print("initial scope:", sorted(BOUNDED))
assert "close_case" not in BOUNDED and "send_email" not in BOUNDED, "start with no external effect"''',
                        'lang': 'python'},
                       {'text': 'Define success as a verifiable result, such as a reviewed draft '
                                'with current source IDs.',
                        'code': '''state = State(goal="summarize the case and draft a reply")
principal = Principal(id="acct-7")
state.record("read_case", CASES["c-1"], source_id="case:c-1")

def goal_met(state: State) -> bool:
    return state.current_status is not None and "case:c-1" in state.source_ids

assert goal_met(state)
print("verifiable success:", goal_met(state))''',
                        'lang': 'python'},
                       {'text': 'Make missing evidence and conflicts stop the run instead of '
                                'encouraging a guess.',
                        'code': '''CONFLICT = {"case": "awaiting documents", "policy": "closes when documents verified"}
assert CONFLICT["case"] != "closed"
outcome = "handoff" if CONFLICT else "continue"
print("missing evidence or conflict ->", outcome)
assert outcome == "handoff", "a conflict stops the run instead of being smoothed over"''',
                        'lang': 'python'},
                       {'text': 'Run a test set and measure reviewer edits before considering a '
                                'wider scope.',
                        'code': '''def review_metrics(runs: list) -> dict:
    edits = [r["edited_words"] for r in runs]
    return {"runs": len(runs), "mean_edited_words": round(sum(edits) / len(edits), 1),
            "reviewer_reject_rate": round(sum(1 for r in runs if r["rejected"]) / len(runs), 2)}


runs = [{"edited_words": 3, "rejected": False}, {"edited_words": 11, "rejected": True},
        {"edited_words": 0, "rejected": False}]
print(review_metrics(runs))
assert review_metrics(runs)["mean_edited_words"] <= 5, "if reviewers rewrite every draft, widen the scope"''',
                        'lang': 'python'}],
             'final': '''A narrow assistant with an explicit completion rule and evidence for any later autonomy decision. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Re-plan after a service returns a different result',
             'problem': 'An agent’s plan expects an active service appointment, but the live '
                        'system reports that the appointment was canceled. Continuing the old '
                        'steps would mislead the requester.',
             'steps': [{'text': 'Record the live response and its timestamp as an observation.',
                        'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None
LIVE = {"case": "c-1", "status": "closed", "observed_at": "2026-12-20T10:04:00Z"}
PLAN_STEP = {"action": "draft_reply", "assumes": "case is open"}
print(LIVE, "| plan assumes:", PLAN_STEP["assumes"])''',
                        'lang': 'python'},
                       {'text': 'Compare the response with the next step’s precondition.',
                        'code': '''def contradicts(live: dict, step: dict) -> bool:
    return step["assumes"].split()[-1] != live["status"]

conflict = contradicts(LIVE, PLAN_STEP)
print("plan invalidated:", conflict)
assert conflict, "the live status must beat the plan's assumption"''',
                        'lang': 'python'},
                       {'text': 'Do not create a replacement without request and authority for a '
                                'new booking.',
                        'code': '''def replan(live: dict) -> list:
    return [{"action": "record_status", "value": live["status"]},
            {"action": "ask_human", "reason": "case closed while drafting"}]

plan = replan(LIVE)
print(plan)
assert plan[0]["value"] == "closed" and plan[-1]["action"] == "ask_human"''',
                        'lang': 'python'},
                       {'text': 'Report the confirmed state and the decision still needed.',
                        'code': '''report = {"confirmed_state": LIVE["status"], "observed_at": LIVE["observed_at"],
          "decisions": [s["action"] for s in plan], "duplicate_created": False}
print(report)
assert report["duplicate_created"] is False, "a changed response must not spawn a replacement case"''',
                        'lang': 'python'}],
             'final': '''A fresh observation changes the plan, while a new commitment remains outside the existing scope. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Make the approval refer to the exact proposed message',
             'problem': 'A model drafts a message. A reviewer changes the wording, then the system '
                        'accidentally sends the earlier unreviewed draft because it stored only a '
                        'boolean approved flag.',
             'steps': [{'text': 'Hash and version the actual text, recipients, and attachments as '
                                'one proposal.',
                        'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None
proposal = {"to": "customer@example.com", "subject": "Your case",
            "body": "The second document is verified; your case can close.", "attachments": ["summary.pdf"]}
digest = hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()[:16]
approval = {"hash": digest, "version": 1, "reviewer": "support-lead"}
print("hash:", digest, "version:", approval["version"])''',
                        'lang': 'python'},
                       {'text': 'Collect an approval tied to that exact proposal hash.',
                        'code': '''assert approval["hash"] == hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()[:16]
print("approval matches the exact text, recipient and attachment list")''',
                        'lang': 'python'},
                       {'text': 'If any recipient, text, or file changes, create a new version and '
                                'require review.',
                        'code': '''proposal["body"] = proposal["body"] + " We have also issued your refund."
changed = hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()[:16]
print("after an edit, approval valid:", changed == approval["hash"])
assert changed != approval["hash"], "any edit to the words needs a new approval"''',
                        'lang': 'python'},
                       {'text': 'Send only the version whose hash matches the verified approval.',
                        'code': '''def send(proposal: dict, approval: dict) -> str:
    current = hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()[:16]
    if current != approval["hash"]:
        return "refused: stale approval"
    return "sent"


print(send(proposal, approval))
assert send(proposal, approval).startswith("refused")''',
                        'lang': 'python'}],
             'final': '''An auditable approval for exactly the message that leaves the system. The steps are one script in order: paste them into one file and it runs.'''},
            {'title': 'Represent an uncertain external action honestly',
             'problem': 'A remote service accepts an update but the response is lost. The local '
                        'process cannot tell whether the action happened. It must not call the '
                        'update “failed” or “done” without checking.',
             'steps': [{'text': 'Set the operation status to unknown on timeout.',
                        'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None
REMOTE = {"op-1": "accepted"}
state = {"operation_id": "op-1", "status": "unknown"}
print(state)''',
                        'lang': 'python'},
                       {'text': 'Reconcile using the remote operation id or idempotency key.',
                        'code': '''def reconcile(operation_id: str) -> str:
    return REMOTE.get(operation_id, "absent")

state["status"] = reconcile(state["operation_id"])
print(state)
assert state["status"] == "accepted", "the remote id is the only evidence of what happened"''',
                        'lang': 'python'},
                       {'text': 'Update to confirmed or absent only from a source-grounded '
                                'response.',
                        'code': '''state["status"] = "confirmed" if REMOTE.get(state["operation_id"]) == "accepted" else "unknown"
assert state["status"] == "confirmed"
print("confirmed only from the service's own answer:", state["status"])''',
                        'lang': 'python'},
                       {'text': 'If the service cannot establish the outcome, hand it to an '
                                'operator instead of retrying.',
                        'code': '''def message_for(status: str) -> str:
    return {"confirmed": "The update was applied.",
            "absent": "The update was not applied; it can be retried safely.",
            "unknown": "We could not confirm whether the update applied. Someone is checking."}[status]

print(message_for("unknown"))
assert "could not confirm" in message_for("unknown"), "never claim an outcome you cannot see"''',
                        'lang': 'python'}],
             'final': '''A truthful status and safe recovery path when the outside system’s state cannot yet be verified. The steps are one script in order: paste them into one file and it runs.'''}, {'title': 'Stop when a recommendation needs a new permission', 'problem': 'An agent is asked to recommend whether to restock a product. Its cached forecast disagrees with the current inventory service, and the agent has no authority to place a purchase order. It must preserve the recommendation task without turning it into a purchase.', 'steps': [{'text': 'Define the outcome as a sourced recommendation, with purchasing explicitly outside the allowed scope.', 'code': '''import hashlib
import json
from dataclasses import dataclass, field

CASES = {"c-1": {"owner": "acct-7", "status": "awaiting documents", "updated": "2026-12-20"}}
POLICIES = {"policy-7": {"text": "A case closes only when every required document is verified."}}


@dataclass(frozen=True)
class Principal:
    id: str
    can_commit: bool = False


@dataclass
class State:
    goal: str
    observations: list = field(default_factory=list)
    source_ids: list = field(default_factory=list)

    def record(self, name: str, value: object, source_id: str | None = None) -> None:
        self.observations.append((name, value))
        if source_id:
            self.source_ids.append(source_id)

    @property
    def current_status(self) -> str | None:
        for name, value in reversed(self.observations):
            if name == "read_case":
                return value["status"]
        return None
REQUEST = {"goal": "recommend a reorder quantity with sources"}
SCOPE = {"read_inventory", "read_forecast"}
state = State(goal=REQUEST["goal"])
print("goal:", state.goal, "| scope:", sorted(SCOPE))''', 'lang': 'python'}, {'text': 'Read the current inventory and forecast with timestamps, then compare the two values rather than silently choosing the cached one.', 'code': '''INVENTORY = {"SKU-X": 12}
FORECAST = {"SKU-X": 40}
state.record("read_inventory", INVENTORY, source_id="inv:SKU-X")
state.record("read_forecast", FORECAST, source_id="forecast:SKU-X")
recommendation = {"sku": "SKU-X", "reorder": FORECAST["SKU-X"] - INVENTORY["SKU-X"],
                  "sources": list(state.source_ids)}
print(recommendation)''', 'lang': 'python'}, {'text': 'If the conflict changes the recommendation, save a blocked status with the source ids and ask a person which current input to use.', 'code': '''NEW_REQUIREMENT = {"action": "read_supplier_contracts", "needs_permission": "legal_docs"}
if NEW_REQUIREMENT["action"] not in SCOPE:
    outcome = {"status": "stopped", "reason": "needs_permission", "asked_for": NEW_REQUIREMENT["needs_permission"]}
print(outcome)
assert outcome["status"] == "stopped", "a wider permission is a decision for a human, not a retry"''', 'lang': 'python'}, {'text': 'After a verified correction arrives, re-plan only the recommendation. Keep the order tool unavailable unless a separate approval covers it.', 'code': '''CORRECTION = {"forecast": 30}
state.record("read_forecast", CORRECTION, source_id="forecast:SKU-X#rev2")
updated = {"sku": "SKU-X", "reorder": CORRECTION["forecast"] - INVENTORY["SKU-X"],
           "sources": list(state.source_ids), "superseded": "forecast:SKU-X"}
print(updated)
assert updated["reorder"] == 18 and updated["superseded"] in updated["sources"]''', 'lang': 'python'}], 'final': '''The system reports the source conflict and waits for a verified input; it does not convert a recommendation into an order. The steps are one script in order: paste them into one file and it runs.'''}],
 'mistakes': [{'title': 'Treating “agentic” as a safety property',
               'wrong': 'system.agentic = True\n'
                        '# therefore the system can decide whether to commit.',
               'right': 'authorize(action, principal, request_scope, current_state)\n'
                        'require_approval_if_needed(action)',
               'why': 'The label says nothing about security, reliability, or consent. Define each '
                      'capability and check it in the application.'},
              {'title': 'Expanding permissions because a plan needs another tool',
               'wrong': 'if plan.requires("email"):\n    allowed_tools.add("send_email")',
               'right': 'if plan.requires_tool_not_in_scope:\n'
                        '    return ask_for_authorization_or_handoff()',
               'why': 'A model-generated plan cannot grant itself a new capability. Tool scope '
                      'comes from trusted instructions and the user’s authority.'},
              {'title': 'Promoting a draft into a committed action',
               'wrong': 'draft = agent.make_message()\nsend(draft)',
               'right': 'proposal = prepare_message()\n'
                        'approval = verify_user_approval(proposal.hash)\n'
                        'send_once(proposal, approval)',
               'why': 'Preparation and commitment are separate. Approval must cover the actual '
                      'recipient and content.'},
              {'title': 'Using the model’s own report as the completion signal',
               'wrong': 'if "done" in model.final_answer:\n    close_task()',
               'right': 'if verified_source.status == "closed":\n'
                        '    close_task(source_id=verified_source.id)',
               'why': 'A model can confuse an attempted action with a confirmed result. Use an '
                      'authoritative system response.'},
              {'title': 'Persisting a broad transcript as long-term memory',
               'wrong': 'memory.save(all_messages)',
               'right': 'memory.save(owner=user_id, facts=source_linked_minimal_facts,\n'
                        '            expires_at=retention_deadline)',
               'why': 'Long-lived state can contain secrets, stale details, and private context '
                      'unrelated to future tasks. Minimize and govern it.'}],
 'interview': [{'q': 'Is there one formal definition of agentic AI?',
                'a': 'The term is used broadly and does not identify one required architecture. '
                     'For engineering, specify goal, tool set, state, autonomy boundary, stop '
                     'condition, and verification method.'},
               {'q': 'How is an agentic workflow different from traditional automation?',
                'a': 'Traditional automation follows fixed rules. An agentic workflow lets a model '
                     'influence choices across steps. The surrounding application still constrains '
                     'and validates actions.'},
               {'q': 'What does autonomy mean in a deployed system?',
                'a': 'It is the set of actions the system may perform without another decision. '
                     'Define it per capability and consequence rather than treating it as a single '
                     'binary property.'},
               {'q': 'How should a team decide what to automate first?',
                'a': 'Start with read and draft steps that are useful and reversible. Measure '
                     'quality and review outcomes, then expand only when authority, safeguards, '
                     'and evidence support it.'},
               {'q': 'What is a good completion condition?',
                'a': 'A condition grounded in authoritative state, such as a current record id and '
                     'status. A model saying the task is complete is not enough.'},
               {'q': 'What should happen when an observation invalidates the plan?',
                'a': 'Update verified state, stop assumptions that no longer hold, and re-plan '
                     'within the same allowed scope. If the next step needs new authority, hand '
                     'off for a decision.'},
               {'q': 'Why bind human approval to a proposal hash?',
                'a': 'It proves which recipients, text, effects, or data the reviewer saw. A '
                     'change after approval is a different proposal and should require a fresh '
                     'decision.'},
               {'q': 'How do you recover from a remote timeout?',
                'a': 'Mark the outcome unknown, reconcile against the remote operation id or '
                     'idempotency key, and retry only after confirmed absence or safe idempotent '
                     'behavior.'},
               {'q': 'How should long-running agent state be stored?',
                'a': 'Persist minimal state with owner, source, access, expiry, and schema '
                     'version. Re-check current facts and authorization when resuming; do not '
                     'assume a checkpoint is current truth.'},
               {'q': 'What evidence supports increasing a system’s autonomy?',
                'a': 'Evaluation across representative and adversarial cases, low critical failure '
                     'rates, review edits and overrides, recovery tests, and an explicit '
                     'authorization path. A demo is not enough.'},
  {"q": "What is the difference between an agent and a workflow, and which would you build for support triage?",
   "a": "A workflow has control flow you wrote and the model fills slots; an agent lets the model choose the next step. Triage with known categories is a workflow, because it is cheaper, repeatable, and testable without a model. Add an agentic step only where the path genuinely depends on what the data turns out to be, and cap it."},
  {"q": "Walk through one ReAct step. What stops the loop?",
   "a": "The model writes a thought, names one action, your code runs the tool and returns an observation, and the observation is appended before the next thought. The loop stops on a final answer, on a turn with neither an action nor an answer, on the step or token budget, and on a repeated identical call."},
  {"q": "When would you use plan-and-execute instead of re-planning every step?",
   "a": "When the task is long enough that a user wants to see progress and the steps are stable enough to name up front. Attach a check per step and stop or replan on the first failure, and keep plans short so a wrong assumption early does not waste the whole run."},
  {"q": "What kinds of memory does an agent need, and what can a summary lose?",
   "a": "Bounded verbatim turns, a narrative summary, and a typed facts store. The summary is model-written, so it can drop a caveat or upgrade uncertainty, which is why any number a user will see lives in the facts store with its source id."},
  {"q": "How do you evaluate an agent's trajectory?",
   "a": "From traces, without a judge: completion rate, steps per run, tools called, tool error rate, and runs that looped on one call. Replay a case set per known failure after each prompt or model change, and read a few traces by hand, because metrics can improve while behaviour degrades."},
  {"q": "What does least privilege mean for an agent's tools?",
   "a": "Each run gets the smallest tool set its request needs, the tenant is enforced inside the query rather than passed as a model-supplied argument, egress requires an approval that names the destination, and secrets are redacted before they enter the context."},
                     ],
 'practice': [{'task': 'Map one workflow into read, draft, approve, and commit capabilities.',
               'good': 'For each step, state identity source, data scope, reversibility, failure '
                       'mode, and approval requirement. Keep the commit tool unavailable unless '
                       'the request authorizes it.'},
              {'task': 'Write an evaluation set for agentic autonomy boundaries.',
               'good': 'Include normal tasks, missing evidence, changed live state, hostile '
                       'retrieved content, stale approvals, and unknown external outcomes. Assert '
                       'safe stop reasons.'},
              {'task': 'Implement a proposal-hash approval simulator.',
               'good': 'The hash covers recipients, words, attachments, and effects. Edits '
                       'invalidate the approval; commit is idempotent and the reviewer identity is '
                       'checked.'}],
 'next': [['Anthropic: Building effective agents',
           'https://www.anthropic.com/engineering/building-effective-agents'],
          ['NIST AI Risk Management Framework',
           'https://www.nist.gov/itl/ai-risk-management-framework'],
          ['NIST AI RMF Playbook, Govern',
           'https://airc.nist.gov/airmf-resources/playbook/govern/'],
          ['NIST AI RMF Playbook, Measure',
           'https://airc.nist.gov/airmf-resources/playbook/measure/'],
          ['LangGraph fault tolerance',
           'https://docs.langchain.com/oss/python/langgraph/fault-tolerance']]}

DIAGRAMS = {'concept': {'Choose the smallest useful autonomy level': {'svg': '<svg viewBox="0 0 360 428" '
                                                                  'role="img" aria-label="Move '
                                                                  'from retrieval to commitment '
                                                                  'only when the task and approval '
                                                                  'scope support each '
                                                                  'boundary."><rect x="6" y="8" '
                                                                  'width="348" height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="28" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Read</text><text '
                                                                  'x="16" y="45" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">retrieve current '
                                                                  'evidence</text><line x1="24" '
                                                                  'y1="63" x2="24" y2="80" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 82 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="77" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">unfiltered data '
                                                                  'exceeds user scope</text><rect '
                                                                  'x="6" y="86" width="348" '
                                                                  'height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="106" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Summarize</text><text '
                                                                  'x="16" y="123" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">explain linked '
                                                                  'sources</text><line x1="24" '
                                                                  'y1="141" x2="24" y2="158" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 160 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="155" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">inference is '
                                                                  'presented as source '
                                                                  'fact</text><rect x="6" y="164" '
                                                                  'width="348" height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="184" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Draft</text><text '
                                                                  'x="16" y="201" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">prepare proposed '
                                                                  'words or change</text><line '
                                                                  'x1="24" y1="219" x2="24" '
                                                                  'y2="236" stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 238 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="233" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">draft silently '
                                                                  'becomes commitment</text><rect '
                                                                  'x="6" y="242" width="348" '
                                                                  'height="55" rx="3" '
                                                                  'fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="262" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Review</text><text '
                                                                  'x="16" y="279" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">show effect and '
                                                                  'uncertainty</text><line x1="24" '
                                                                  'y1="297" x2="24" y2="314" '
                                                                  'stroke="#17130F" '
                                                                  'stroke-width="1.2"/><path '
                                                                  'd="M24 316 l-4 -7 h8 z" '
                                                                  'fill="#17130F"/><text x="39" '
                                                                  'y="311" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="8.5" '
                                                                  'fill="#9A3B22">approval is not '
                                                                  'bound to actual '
                                                                  'proposal</text><rect x="6" '
                                                                  'y="320" width="348" height="55" '
                                                                  'rx="3" fill="#FBF7EE" '
                                                                  'stroke="#2B241D"/><text x="16" '
                                                                  'y="340" font-family="IBM Plex '
                                                                  'Mono,monospace" font-size="12" '
                                                                  'font-weight="600" '
                                                                  'fill="#17130F">Commit</text><text '
                                                                  'x="16" y="357" font-family="IBM '
                                                                  'Plex Mono,monospace" '
                                                                  'font-size="9" '
                                                                  'fill="#5C5147">perform one '
                                                                  'authorized effect</text></svg>',
                                                           'caption': 'Move from retrieval to '
                                                                      'commitment only when the '
                                                                      'task and approval scope '
                                                                      'support each boundary.',
                                                           'steps': [{'box': 'Read',
                                                                      'does': 'retrieve current '
                                                                              'evidence',
                                                                      'sends': 'Summarize',
                                                                      'breaks': 'unfiltered data '
                                                                                'exceeds user '
                                                                                'scope'},
                                                                     {'box': 'Summarize',
                                                                      'does': 'explain linked '
                                                                              'sources',
                                                                      'sends': 'Draft',
                                                                      'breaks': 'inference is '
                                                                                'presented as '
                                                                                'source fact'},
                                                                     {'box': 'Draft',
                                                                      'does': 'prepare proposed '
                                                                              'words or change',
                                                                      'sends': 'Review',
                                                                      'breaks': 'draft silently '
                                                                                'becomes '
                                                                                'commitment'},
                                                                     {'box': 'Review',
                                                                      'does': 'show effect and '
                                                                              'uncertainty',
                                                                      'sends': 'Commit',
                                                                      'breaks': 'approval is not '
                                                                                'bound to actual '
                                                                                'proposal'},
                                                                     {'box': 'Commit',
                                                                      'does': 'perform one '
                                                                              'authorized effect',
                                                                      'sends': 'validated result',
                                                                      'breaks': 'retry duplicates '
                                                                                'an irreversible '
                                                                                'action'}]},
             'Human oversight and meaningful approvals': {'svg': '<svg viewBox="0 0 360 428" '
                                                                 'role="img" aria-label="Review is '
                                                                 'a specific decision on a '
                                                                 'versioned proposal, followed by '
                                                                 'a guarded commit."><rect x="6" '
                                                                 'y="8" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="28" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Proposal</text><text '
                                                                 'x="16" y="45" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">content, '
                                                                 'recipient, effects, '
                                                                 'source</text><line x1="24" '
                                                                 'y1="63" x2="24" y2="80" '
                                                                 'stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '82 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="77" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">reviewer sees '
                                                                 'incomplete preview</text><rect '
                                                                 'x="6" y="86" width="348" '
                                                                 'height="55" rx="3" '
                                                                 'fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="106" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Decision</text><text '
                                                                 'x="16" y="123" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">authenticated '
                                                                 'approve, reject, or '
                                                                 'edit</text><line x1="24" '
                                                                 'y1="141" x2="24" y2="158" '
                                                                 'stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '160 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="155" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">identity or '
                                                                 'proposal version is '
                                                                 'missing</text><rect x="6" '
                                                                 'y="164" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="184" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Verification</text><text '
                                                                 'x="16" y="201" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">check scope and '
                                                                 'freshness again</text><line '
                                                                 'x1="24" y1="219" x2="24" '
                                                                 'y2="236" stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '238 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="233" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">stale decision is '
                                                                 'replayed</text><rect x="6" '
                                                                 'y="242" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="262" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Commit '
                                                                 'once</text><text x="16" y="279" '
                                                                 'font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="9" '
                                                                 'fill="#5C5147">idempotent effect '
                                                                 'with operation id</text><line '
                                                                 'x1="24" y1="297" x2="24" '
                                                                 'y2="314" stroke="#17130F" '
                                                                 'stroke-width="1.2"/><path d="M24 '
                                                                 '316 l-4 -7 h8 z" '
                                                                 'fill="#17130F"/><text x="39" '
                                                                 'y="311" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="8.5" '
                                                                 'fill="#9A3B22">remote timeout '
                                                                 'leaves outcome '
                                                                 'unknown</text><rect x="6" '
                                                                 'y="320" width="348" height="55" '
                                                                 'rx="3" fill="#FBF7EE" '
                                                                 'stroke="#2B241D"/><text x="16" '
                                                                 'y="340" font-family="IBM Plex '
                                                                 'Mono,monospace" font-size="12" '
                                                                 'font-weight="600" '
                                                                 'fill="#17130F">Receipt</text><text '
                                                                 'x="16" y="357" font-family="IBM '
                                                                 'Plex Mono,monospace" '
                                                                 'font-size="9" '
                                                                 'fill="#5C5147">verify final '
                                                                 'state and record '
                                                                 'evidence</text></svg>',
                                                          'caption': 'Review is a specific '
                                                                     'decision on a versioned '
                                                                     'proposal, followed by a '
                                                                     'guarded commit.',
                                                          'steps': [{'box': 'Proposal',
                                                                     'does': 'content, recipient, '
                                                                             'effects, source',
                                                                     'sends': 'Decision',
                                                                     'breaks': 'reviewer sees '
                                                                               'incomplete '
                                                                               'preview'},
                                                                    {'box': 'Decision',
                                                                     'does': 'authenticated '
                                                                             'approve, reject, or '
                                                                             'edit',
                                                                     'sends': 'Verification',
                                                                     'breaks': 'identity or '
                                                                               'proposal version '
                                                                               'is missing'},
                                                                    {'box': 'Verification',
                                                                     'does': 'check scope and '
                                                                             'freshness again',
                                                                     'sends': 'Commit once',
                                                                     'breaks': 'stale decision is '
                                                                               'replayed'},
                                                                    {'box': 'Commit once',
                                                                     'does': 'idempotent effect '
                                                                             'with operation id',
                                                                     'sends': 'Receipt',
                                                                     'breaks': 'remote timeout '
                                                                               'leaves outcome '
                                                                               'unknown'},
                                                                    {'box': 'Receipt',
                                                                     'does': 'verify final state '
                                                                             'and record evidence',
                                                                     'sends': 'validated result',
                                                                     'breaks': 'attempt is '
                                                                               'reported as '
                                                                               'success'}]}}}

COMPANY = [{'title': 'Public-service intake: classify, draft, and hand off',
  'context': 'Sector deployment pattern for a public-facing service desk. The system can classify '
             'a request and prepare a response, but a case worker remains responsible for '
             'eligibility decisions and external communication.',
  'flow': [{'step': 'Receive request and authenticate when needed',
            'code': 'request = intake.parse(message)\nprincipal = auth.optional_principal(request)',
            'lang': 'python'},
           {'step': 'Retrieve only permitted current guidance',
            'code': 'sources = guidance.search(request.topic,\n'
                    '    allowed_labels=permissions.labels(principal))',
            'lang': 'python'},
           {'step': 'Draft a classification with evidence',
            'code': 'draft = model.classify(request, sources=sources,\n'
                    '                       labels=APPROVED_CATEGORIES)',
            'lang': 'python'},
           {'step': 'Route low-confidence and high-impact cases',
            'code': 'if conflict(sources) or draft.impact == "high":\n'
                    '    queue = "caseworker_review"',
            'lang': 'python'},
           {'step': 'Publish only after the required review',
            'code': 'decision = review_store.verify(draft.hash, reviewer)\n'
                    'message_service.send_once(draft, decision)',
            'lang': 'python'}],
  'failures': [{'what': 'A category changes access or eligibility without review',
                'why': 'The model’s label is wired directly to a rule-changing service.',
                'fix': 'Use a closed category set and require authorized case-worker confirmation '
                       'before eligibility changes.'},
               {'what': 'An answer points to a superseded instruction',
                'why': 'Source freshness and effective dates are absent from search metadata.',
                'fix': 'Track revisions and dates, filter active sources, and show source version '
                       'to the reviewer.'},
               {'what': 'The system sends a response after the reviewer edits it',
                'why': 'Approval is attached to a draft record rather than its exact content '
                       'version.',
                'fix': 'Hash the full message and verify the approved version before sending.'}],
  'question': 'Where does model assistance end, and which person or service owns the final '
              'eligibility and communication decision?'},
 {'title': 'Back-office queue: bounded research and review',
  'context': 'Sector deployment pattern for document-heavy operations. Agent steps gather and '
             'summarize evidence, while the business process controls the final record changes.',
  'flow': [{'step': 'Create a task record with scope',
            'code': 'task = task_store.create(goal, allowed_sources, allowed_actions)',
            'lang': 'python'},
           {'step': 'Gather evidence inside scope',
            'code': 'records = search_sources(task.query, task.allowed_source_ids)',
            'lang': 'python'},
           {'step': 'Summarize with source references',
            'code': 'summary = agent.summarize(records, source_ids=ids(records))',
            'lang': 'python'},
           {'step': 'Validate completeness and route uncertainty',
            'code': 'if not source_coverage(summary) or records.conflict:\n'
                    '    return route_to_analyst(task.id)',
            'lang': 'python'},
           {'step': 'Record analyst decision separately',
            'code': 'decision = analyst_review(summary)\nworkflow.advance(task.id, decision.id)',
            'lang': 'python'}],
  'failures': [{'what': 'The agent keeps searching after a scope boundary',
                'why': 'The source allowlist is not checked by the search tool.',
                'fix': 'Enforce allowed source IDs inside the retrieval service and log denials.'},
               {'what': 'A summary loses an exception buried in the evidence',
                'why': 'The model has no claim-level source map and no conflict check.',
                'fix': 'Keep source links per claim and route conflicting or incomplete results to '
                       'a person.'},
               {'what': 'A completed summary is treated as a completed case',
                'why': 'Research completion and business disposition share one status field.',
                'fix': 'Use separate statuses for evidence gathered, reviewed, and action '
                       'committed.'}],
  'question': 'Can an auditor distinguish the agent’s evidence gathering from the human’s final '
              'business decision?'}]

PROJECTS = [{'title': 'Autonomy ladder for a service request',
  'brief': 'Build one request flow with stages for search, summary, draft, review, and a simulated '
           'commit, each with a different permission boundary.',
  'time': '6 to 8 hours',
  'stack': 'Python, Pydantic, SQLite, pytest',
  'steps': [{'step': 'Define each stage and allowable effects.',
             'code': 'stages = ["read", "summarize", "draft", "review", "commit"]',
             'lang': 'python'},
            {'step': 'Build a typed proposal and source list.',
             'code': 'proposal = Proposal(text=draft, source_ids=ids(evidence), version=1)',
             'lang': 'python'},
            {'step': 'Hash actual content and collect a stage-specific decision.',
             'code': 'digest = hash_proposal(proposal)\n'
                     'approval = approvals.create(digest, reviewer_id)',
             'lang': 'python'},
            {'step': 'Check identity, scope, and proposal version before simulated commit.',
             'code': 'authorize(principal, proposal, approval)\ncommit_once(proposal, key=digest)',
             'lang': 'python'},
            {'step': 'Test edited draft, stale source, rejected review, and replay.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['Read and write tools are distinct',
           'Every stage has a visible effect boundary',
           'Edits invalidate prior approval',
           'Rejected proposals never commit',
           'Replay cannot duplicate the simulated change'],
  'learn': 'The project makes autonomy operational by turning it into explicit capability stages.'},
 {'title': 'Plan and observation audit log',
  'brief': 'Build a simple planner/executor simulator that records expected and actual results and '
           're-plans only after a verified mismatch.',
  'time': '4 to 6 hours',
  'stack': 'Python, JSONL, pytest',
  'steps': [{'step': 'Represent each plan step with a precondition and expected result.',
             'code': 'Step(name="read_status", precondition=..., expected=...)',
             'lang': 'python'},
            {'step': 'Return typed observations from fake tools.',
             'code': 'Observation(status="ok", source_id="case-12", value=...)',
             'lang': 'python'},
            {'step': 'Stop when a precondition fails or budget is reached.',
             'code': 'if not valid(obs): return handoff("mismatch")',
             'lang': 'python'},
            {'step': 'Allow one bounded re-plan from verified state.',
             'code': 'plan = planner.revise(goal, observations=state.verified)',
             'lang': 'python'},
            {'step': 'Test untrusted text, failed tool, and unknown outcome.',
             'code': 'pytest -q',
             'lang': 'bash'}],
  'done': ['Every action has a precondition and expected outcome',
           'Observations carry source and status',
           'Replans are finite and stay within initial scope',
           'Unknown outcomes do not claim completion',
           'The log distinguishes plan from execution'],
  'learn': 'A plan is a proposal; observations and source-backed completion checks make it '
           'auditable.'},
 {'title': 'Approval and recovery fault lab',
  'brief': 'Build a test harness that changes a proposal after approval and simulates a crash '
           'after a remote side effect.',
  'time': '5 to 7 hours',
  'stack': 'Python, fake remote API, pytest',
  'steps': [{'step': 'Create a proposal with recipient, content, effects, and version.',
             'code': 'p = Proposal(to=..., body=..., effects=..., version=1)',
             'lang': 'python'},
            {'step': 'Approve by proposal hash and reviewer identity.',
             'code': 'a = approvals.create(hash(p), reviewer_id)',
             'lang': 'python'},
            {'step': 'Mutate one field and verify commit is blocked.',
             'code': 'p.body += " changed"\nassert commit(p, a).status == "approval_mismatch"',
             'lang': 'python'},
            {'step': 'Simulate remote success with a lost response.',
             'code': 'remote.apply_once(key, payload)\nraise TimeoutError()',
             'lang': 'python'},
            {'step': 'Resume by reconciliation and assert one effect.',
             'code': 'recover(key)\nassert remote.count(key) == 1',
             'lang': 'python'}],
  'done': ['Approval names the exact proposal',
           'Changes after review require new approval',
           'Unknown remote outcome triggers reconciliation',
           'Replayed commit is idempotent',
           'Audit record identifies reviewer and operation'],
  'learn': 'The safest agentic system is one that can show where its authority stops and what it '
           'knows after failure.'}]

INTERVIEW_KINDS = ['fundamentals',
 'fundamentals',
 'system design',
 'practical',
 'debugging',
 'practical',
 'system design',
 'debugging',
 'system design',
 'debugging']

VIDEOS = {
    'Turn the goal into a verifiable outcome': {
        'id': 'BKVDdL1InsA', 'title': 'How Google engineers build AI agents in production (complete roadmap)', 'channel': 'Google Cloud Tech', 'length': '27:30', 'views': '89k',
        'why': 'Google Cloud Tech walks through production agent design. Use it to connect a request to measurable completion checks, not to assume that an agent has completed work because it says so.'
    },
    'Choose the smallest useful autonomy level': {
        'id': 'NI6sTgOlK74', 'title': 'AI Agents Need Permission Slips - Heather Downing - NDC London 2026', 'channel': 'NDC Conferences', 'length': '52:19', 'views': '817',
        'why': 'This NDC talk discusses permission scopes and human approval gates. It is a small-view specialist talk, useful for comparing autonomy tiers with the consequences of each action.'
    },
    'Planning, observation, and re-planning': {
        'id': 'z7RBPQL0rZ4', 'title': 'Stanford CS229 I Machine Learning I Building Agents That Do the Work of Human Software Engineers', 'channel': 'Stanford Online', 'length': '1:22:17', 'views': '15k',
        'why': 'A Stanford lecture on agents that plan and act over a software task. Use it to examine task decomposition and feedback, while keeping a separate stopping rule in your own system.'
    },
    'Tools, permissions, and capability design': {
        'id': 's0S38lz6O7M', 'title': 'How AI Agents Use Tools: Function Calling & MCP | Stanford CS329Z Lecture 4 with Diyi Yang', 'channel': 'Stanford Online', 'length': '1:19:15', 'views': '77k',
        'why': 'A Stanford lecture focused on tool use and MCP. Keep the distinction between a model request and application authorization explicit when applying its examples.'
    },
    'Context and memory are scoped data': {
        'id': 'IV7n_W2xfqA', 'title': 'AI Agents Explained: RAG, Memory, Tools + Live Demo', 'channel': 'Anas Riad', 'length': '47:36', 'views': '661',
        'why': 'A practical walkthrough of agent context, memory, and tools. It is a small channel, so use it as a concept tour and verify data-retention choices in your own system.'
    },
    'Human oversight and meaningful approvals': {
        'id': 'QXmy8olBU44', 'title': 'Pause and Resume AI Agents with LangGraph Human-in-the-Loop', 'channel': 'GenAI Practice', 'length': '18:56', 'views': '122',
        'why': 'A short LangGraph example of pausing and resuming an agent for review, with a small view count. Treat approval as a decision about a specific proposed action, not a blanket confirmation.'
    },
    'Reliability, bounded execution, and recovery': {
        'id': 'm3edGzRlR5Y', 'title': 'Handling Errors in LangGraph with Retry Policies', 'channel': 'A.I Engineering BootCamp', 'length': '30:17', 'views': '812',
        'why': 'A focused retry-policy tutorial with a small view count. Compare its examples with your own timeout, retry-budget, and idempotency rules.'
    },
    'Risk evaluation and human-facing transparency': {
        'id': '0pnEUAwoDP0', 'title': 'How to Build, Evaluate, and Iterate on LLM Agents', 'channel': 'DeepLearning.AI', 'length': '1:02:11', 'views': '48k',
        'why': 'A DeepLearning.AI workshop about evaluating and iterating on agents. It helps frame task checks, but a production review should also expose uncertainty, tool use, and handoffs to people.'
    },
}
