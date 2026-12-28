from diagrams import chain, steps

PAGE = {
  'title': 'Agile Methodologies',
  'standfirst': 'Agile is about short feedback loops and useful outcomes, not adding ceremonies to a task list. Learn the values, Scrum, Kanban, and the decisions that help a team adapt without losing quality.',
  'what': {
    'plain': 'Agile describes values and principles for developing software through collaboration, working increments, and response to feedback. Scrum and Kanban are distinct ways to organize and improve work. Scrum uses accountabilities, events, artifacts, and commitments; Kanban makes workflow visible, controls work in progress, and manages flow. A team can use tools and plans while still being agile, and a board or daily meeting alone does not make it so.',
    'picture': 'A product team has a customer problem, a small goal, a few backlog choices, and limited capacity. In Scrum, the team plans around a Sprint Goal and adapts its plan each day. In Kanban, the team pulls work when capacity is available and reviews flow evidence. Both approaches create feedback that can change the next decision.',
    'aside': 'The useful question is not which ceremony to copy. Ask what outcome the team is trying to learn about, and what evidence would change its plan.',
  },
  'why': {
    'problem': 'Teams can follow a process by habit while the customer waits for useful software. Agile practices help make work visible and create earlier chances to discover wrong assumptions.',
    'before': 'Large plans and handoffs can delay feedback until a feature is nearly complete. Incremental delivery reduces the distance between a decision and evidence, but it still needs design, testing, and clear accountability.',
    'aside': 'Agile is not an excuse to skip definition, estimates, documentation, or quality. It is a way to keep them useful as the work changes.',
  },
  'concepts': [
    {
      'name': 'Values, principles, and empirical work',
      'body': 'Agile is a family of ways to learn and deliver in small steps, not a single process checklist. The Manifesto values working software, collaboration, and response to change while still recognizing the value of plans, tools, documentation, and contracts. Its principles emphasize frequent valuable delivery, close collaboration, sustainable pace, technical excellence, and regular reflection. Scrum and Kanban are different ways to organize work within that larger idea. A team becomes agile when it shortens the distance between a real need, a usable change, feedback, and the next decision. A board with columns or a daily meeting does not prove that loop exists. Start by naming who receives value, how the team will see whether it arrived, and what decision can change when evidence disagrees with the plan. Keep learning artifacts small enough that the team actually uses them. Failure mode and diagnosis: the team delivers small increments but never checks whether they help a user. Add a specific outcome and one observable feedback source to the work before planning. After release or review, compare the evidence with the expectation and update the backlog. If the team cannot name what would change its decision, it may be measuring activity rather than learning. Feedback is useful only when it comes from the people or evidence relevant to the outcome. A demo can reveal whether behavior works, while a user conversation can reveal whether it solves the right problem. Name the uncertainty before choosing a feedback method.',
      'code': r"""# Turn a vague outcome into a testable slice
Outcome: a returning shopper can find a saved order
Evidence: a user test completes the task without support
Slice: show the latest order on the account page
Check: acceptance example, event tracking, support feedback
Decision: keep, revise, or remove the change after evidence
""",
      'lang': 'text',
    },
    {
      'name': 'Scrum accountabilities, events, and artifacts',
      'body': "Scrum is a lightweight framework with a Scrum Team, three accountabilities, five events, and three artifacts. The Product Owner is accountable for product value and the Product Backlog. Developers create the Sprint plan, produce a usable Increment, and adapt their work. The Scrum Master helps the team and organization use Scrum effectively. The Sprint contains Sprint Planning, Daily Scrums, the Sprint Review, and the Sprint Retrospective. The Product Backlog, Sprint Backlog, and Increment each have a commitment: Product Goal, Sprint Goal, and Definition of Done. These pieces work as a connected system. Events are not status reports for management, and accountabilities are not job titles. A company can distribute the work differently, but the accountability remains clear. Read the current Scrum Guide rather than relying on a team's custom ceremony names when you need the framework's formal language. Failure mode and diagnosis: people use Scrum words for different things, so a backlog item is mistaken for a commitment or the Daily Scrum becomes a manager report. Trace each decision to the corresponding accountability, artifact, and event in the Scrum Guide. Ask who owns ordering, who adapts the Sprint plan, and where the quality commitment lives. Shared terms make disagreements visible before a ceremony becomes theater. A Scrum Team can distribute everyday tasks, but each accountability still needs an owner for the decision it represents. When a conflict appears, ask who is accountable for value, who adapts the Sprint plan, and who helps the organization use Scrum effectively.",
      'code': r"""# A small planning note can show the framework's connections
Product Goal: customers can self-serve order status
Sprint Goal: explain the latest order and next action
Product Backlog: ranked outcomes, not a task dump
Sprint Backlog: goal, selected items, delivery plan
Definition of Done: tested, reviewed, observable, releasable
""",
      'lang': 'text',
    },
    {
      'name': 'Product Goal, Product Backlog, and refinement',
      'body': 'The Product Backlog is an ordered, evolving list of work needed to improve a product. It is not a promise that every item will be built. The Product Owner is accountable for effective backlog management, and the whole Scrum Team can help make items understandable. Refinement is ongoing work to add detail, order, and size as needed. A useful item describes a user or business outcome, a clear boundary, and examples that can be checked. Do not turn refinement into a design sign-off meeting for every future possibility. The team needs enough shared understanding to make a reasonable selection and plan; discovery continues as new evidence arrives. A Definition of Ready can be a local working agreement, but it is not a formal Scrum artifact or a substitute for a clear Sprint Goal. Keep old, low-value items pruned so the backlog remains a decision tool. Failure mode and diagnosis: the team spends hours refining distant items that later change or disappear. Check how much refined work is actually selected and whether new information invalidates the rest. Keep detail proportional to how soon a decision is needed. A readiness checklist may help local coordination, but inspect whether it enables a plan or adds another approval queue. A backlog item is not a tiny contract. Keep the outcome, boundaries, and examples clear enough to make the next decision, then let design detail emerge as the team learns. Remove or reorder items when evidence changes instead of carrying stale certainty forward.',
      'code': r"""# Example backlog item with concrete acceptance examples
As a signed-in shopper, I can see the order's current status.

Examples:
- Given an order in transit, show the latest known state and timestamp.
- Given no recent carrier event, explain that the update is delayed.
- Given a different account, return no order details.

Question for refinement: which source owns the status?
""",
      'lang': 'text',
    },
    {
      'name': 'Sprint Planning and a usable Sprint Goal',
      'body': "Sprint Planning explains why the Sprint is valuable, what can be done, and how the chosen work can be completed. The team creates a Sprint Goal together and selects Product Backlog items that support it. The selected items and the Developers' plan form the Sprint Backlog. A good goal gives the team a reason to adapt its exact tasks without losing the intended outcome. Capacity, dependencies, and uncertainty are inputs to the discussion, not a license to treat a forecast as a contract. Do not fill the Sprint to 100 percent of theoretical capacity. A smaller plan with room for learning is often more honest than a precise-looking list built on unknowns. If the work cannot fit the goal, split it vertically by usable behavior, not by layer such as frontend first and backend later. The goal remains the anchor when scope changes. Failure mode and diagnosis: the Sprint plan repeatedly exceeds capacity and work carries over. Compare the selected items with the Sprint Goal, dependencies, recent interruption, and actual completion history. Do not increase estimates to make the next forecast look accurate. Split work into smaller end-to-end slices and reserve explicit room for uncertainty instead of hiding it in a buffer no one can see. The Sprint Goal should survive reasonable changes to the task plan. If every planned item is a separate goal, inspect whether the team has selected a useful outcome or only grouped tickets by date. Compare the delivered Increment and goal at Review before changing the team's forecasting practice.",
      'code': r"""Why: shoppers need a useful status before contacting support
Sprint Goal: show a trustworthy latest order state and its age
Selected work: status API, account view, stale-data message
Plan: thin end-to-end slice, demo against a test order
Risks: source ownership and missing timestamp, test early
""",
      'lang': 'text',
    },
    {
      'name': 'Daily Scrum, blockers, and changing the plan',
      'body': "The Daily Scrum is a short event for Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. It is not a round-robin report to a manager, and it is not a promise that every task will finish on its original estimate. The Scrum Team can address a blocker immediately or arrange a focused follow-up with the right people. A useful conversation asks what changed, which assumption failed, and what smallest next step protects the goal. In a flow-based team, a daily board review can do similar work if it exposes age, blocked work, and a limit on work in progress. Avoid judging output from a single day. If the same item remains blocked, make the owner and next check explicit. The goal is a better plan for the next day, not a performance score for individuals. Failure mode and diagnosis: a Daily Scrum repeats yesterday's task list while blockers remain for several days. Ask which item threatens the Sprint Goal, how old the blocker is, and who can help after the event. The conversation should change the Developers' plan or start a focused follow-up. If nothing changes, inspect whether the event is being used as a report rather than a plan adaptation. An impediment is not solved merely because it was named. Track how long work waits, make the next action visible, and bring in the smallest group that can resolve it. Keep personal performance judgments out of the event so people can surface risks honestly.",
      'code': r"""Yesterday: carrier test data stopped updating
Today: verify the event timestamp contract with the source team
Blocker: sample has no event time, owner is named in the ticket
Adaptation: pause the UI polish item, finish the stale-state behavior
Follow-up: check the response at the next team sync
""",
      'lang': 'text',
    },
    {
      'name': 'Increment, Definition of Done, and quality',
      'body': "An Increment is a concrete step toward the Product Goal that meets the Definition of Done. Work can be released before the end of a Sprint, and the Sprint Review is not a release gate. The Definition of Done describes the quality state required for an Increment to be considered complete. It should be shared, visible, and appropriate to the product, not a vague phrase such as 'works on my machine.' Examples include automated tests, code review, accessible interaction, production telemetry, and a reversible release path, depending on the team's environment. If an item does not meet the Definition of Done, it is not part of the Increment and returns to the Product Backlog for future consideration. Keep quality built into the work. A separate test phase at the end hides defects until they are more expensive to fix. Failure mode and diagnosis: a board says Done while the feature still needs manual repair before it can be released. Compare the actual work with the Definition of Done and inspect one supposedly complete item end to end. Add a specific quality check where the gap was found. Do not redefine done to match unfinished output; the Increment must meet the team's shared quality state. A Definition of Done should make the product's quality state inspectable. If different people disagree about whether a test, accessibility check, or operational signal is required, update the shared description and apply it consistently to the Increment.",
      'code': r"""Example Definition of Done for a small web change:
- Acceptance examples pass in CI.
- Keyboard and screen reader behavior is checked.
- Errors and stale data have a visible state.
- A reviewer approves the change.
- The release can be disabled without data loss.
""",
      'lang': 'text',
    },
    {
      'name': 'Kanban: visualize, limit, pull, and manage flow',
      'body': "Kanban is a strategy for optimizing the flow of value through a workflow. Make the workflow visible, define how work enters and leaves each state, control work in progress, and manage the flow using evidence. A WIP limit is not a quota for people; it is a signal that the team should finish, unblock, or rebalance before starting more work. Pull means a new item starts when capacity is available under the team's policies. Track the flow metrics defined by the Kanban Guide: work in progress, throughput, work item age, and cycle time. A service level expectation is a forecast based on historical cycle time, not a guarantee. Start with the work the team already does, write the actual transition policies, and make blocked work visible. Changing column names without changing the workflow does not improve flow. Failure mode and diagnosis: a WIP limit is visible but the board continues to accumulate work. Compare counted WIP with the defined started point and ask what the team does when the limit is reached. Look for invisible queues such as review, external approval, or hidden expedite work. Adjust the policy with the team and check work item age and cycle time rather than raising the limit automatically. The Kanban Guide defines four flow measures with different meanings. WIP counts started unfinished work, throughput counts finished work per time, work item age measures ongoing work, and cycle time measures completed work duration. Avoid comparing them as if they were interchangeable.",
      'code': r"""Backlog | Ready (limit 3) | Doing (limit 2) | Review (limit 2) | Done

Pull rule: start a Ready item only when Doing has capacity.
Blocked rule: mark the reason and next action on the card.
Review rule: whoever is free swarms to clear the oldest item.
Measure: WIP, throughput, work item age, cycle time.
""",
      'lang': 'text',
    },
    {
      'name': 'Review, Retrospective, and continuous improvement',
      'body': 'The Sprint Review inspects the outcome of the Sprint with stakeholders and considers changes in the environment and Product Backlog. It is a working conversation, not a slide presentation or a pass/fail ceremony. The Sprint Retrospective is for the Scrum Team to inspect how the last Sprint went in people, interactions, processes, tools, and the Definition of Done, then choose useful improvements. Keep the distinction clear: the Review focuses on the product and what to do next; the Retrospective focuses on how the team works. A retrospective without a small action and a later check becomes a ritual. Pick one improvement the team can observe, name an owner, and inspect whether it helped. In Kanban, use regular replenishment and service-delivery reviews to adjust policies based on flow data. Do not treat a metric as a target that people can game. Failure mode and diagnosis: review and retrospective notes repeat but no decision or behavior changes. At the end of each event, record what the team learned and which backlog or process choice changed. Give a retrospective experiment an owner and a next check. At the following event, keep, revise, or stop it based on what happened, so action follows evidence instead of becoming a growing list of promises. Review asks what the product outcome and environment imply for future work; Retrospective asks how the team can improve its way of working. End each with the decision that belongs there. If the same action returns repeatedly, inspect whether the team has authority and time to try it.',
      'code': r"""Review question: can a shopper understand the latest order status?
Evidence: tested screen, stale-data case, support questions
Retrospective question: what slowed the work or hid risk?
Action: add a source-timestamp contract test
Next check: inspect the failed-test trend during the next review
""",
      'lang': 'text',
    },
  {"name": "Estimation: points, capacity and a forecast with a range",
   "body": "Story points are a relative size, useful because humans compare two things more reliably than they estimate hours. Velocity is the number of points a team finishes per Sprint, and it is a forecasting input for that team only: comparing velocity between teams measures how each team sizes, not how much they deliver. The honest forecast is arithmetic plus a range. Take the last few Sprints, take the average and the spread, add the team's known absences, and say what fits in the Sprint and what does not, with a range rather than a number. A forecast with no range is a promise somebody else will hold you to.",
   "code": r'''VELOCITY = [21, 18, 24, 20]          # points finished, last four Sprints
CAPACITY_DAYS = [40, 40, 38, 36]     # person-days available in those Sprints
NEXT_SPRINT_DAYS = 32                # two people on leave

avg_points = sum(VELOCITY) / len(VELOCITY)
points_per_day = sum(VELOCITY) / sum(CAPACITY_DAYS)
forecast = avg_points * (NEXT_SPRINT_DAYS / (sum(CAPACITY_DAYS) / len(CAPACITY_DAYS)))

spread = max(VELOCITY) - min(VELOCITY)
print("velocity %.1f points per Sprint" % avg_points)
print("capacity %.2f points per person-day" % points_per_day)
print("forecast %.1f points, range %.0f to %.0f" % (forecast, forecast - spread / 2, forecast + spread / 2))
# velocity 20.8 points per Sprint
# capacity 0.54 points per person-day
# forecast 17.2 points, range 14 to 20''',
   "lang": "python"},
  {"name": "A user story, its examples and its slice",
   "body": "A story is a placeholder for a conversation, and it earns its place when it names a user, an outcome and the evidence that the outcome happened. Write the acceptance examples first: concrete situations with inputs and expected results, in the user's language, including the awkward ones (empty, stale, unauthorised). Then slice vertically so each slice delivers something a user can do, rather than a layer of the system nobody can see. A story that cannot be demonstrated at the end of the Sprint is not a slice, it is a task list with a user's name on it.",
   "code": r'''# Story: a returning shopper can see the current state of their latest order.
# Acceptance examples, written before the design conversation:
EXAMPLES = [
    {"given": "an order in transit with a scan 3 hours ago",
     "when": "the shopper opens the order page",
     "then": "status is 'in transit' and the age of the last scan is shown"},
    {"given": "an order with no scans for 5 days",
     "when": "the shopper opens the order page",
     "then": "status is 'in transit' and a 'no update for 5 days' note is shown"},
    {"given": "an order belonging to another account",
     "when": "the shopper opens its url",
     "then": "a 404 page, and nothing about the order is revealed"},
]

for i, ex in enumerate(EXAMPLES, start=1):
    print("E%d given %s" % (i, ex["given"]))
    print("   when %s" % ex["when"])
    print("   then %s" % ex["then"])
# E1 given an order in transit with a scan 3 hours ago
#    when the shopper opens the order page
#    then status is 'in transit' and the age of the last scan is shown''',
   "lang": "text"},
  {"name": "Prioritisation you can defend: cost of delay and WSJF",
   "body": "Ordering by who shouted loudest is not prioritisation. The cheapest defensible method is cost of delay divided by duration: write down what a month of delay costs (revenue, risk, a blocked team) and how long the item takes, and rank by the ratio. Weighted shortest job first is the same idea with the inputs made explicit (business value, time criticality, risk reduction, job size). The numbers are judgements, and that is fine, because the argument moves from opinion to the inputs. Re-score when the inputs change, and keep the scores visible so a reordering is explained rather than imposed.",
   "code": r'''ITEMS = [
    {"name": "order status page", "value": 8, "time_criticality": 5, "risk_reduction": 3, "size": 5},
    {"name": "carrier retry queue", "value": 5, "time_criticality": 8, "risk_reduction": 8, "size": 3},
    {"name": "reporting export", "value": 3, "time_criticality": 2, "risk_reduction": 1, "size": 8},
]

def wsjf(item):
    return round((item["value"] + item["time_criticality"] + item["risk_reduction"]) / item["size"], 2)

for item in sorted(ITEMS, key=wsjf, reverse=True):
    print("%-20s wsjf %5.2f  (value %d, criticality %d, risk %d, size %d)"
          % (item["name"], wsjf(item), item["value"], item["time_criticality"],
             item["risk_reduction"], item["size"]))
# carrier retry queue   wsjf  7.00  (value 5, criticality 8, risk 8, size 3)
# order status page     wsjf  3.20  (value 8, criticality 5, risk 3, size 5)
# reporting export      wsjf  0.75  (value 3, criticality 2, risk 1, size 8)''',
   "lang": "python"},
  {"name": "Flow metrics: lead time, cycle time, throughput",
   "body": "Scrum teams forecast with velocity; flow teams forecast with Little's law, which is worth knowing because it turns three easy measurements into a prediction. Throughput is items finished per period, work in progress is items started and not finished, and cycle time is the average time an item spends from start to done. Little's law says average cycle time equals work in progress divided by throughput, so halving WIP halves the wait without anyone working faster. Lead time is the customer's version: from the request to the delivery, including the queue nobody counts. Report both, and report the age of the oldest item, because an average hides the one that is stuck.",
   "code": r'''WIP = 12                  # items started and not finished right now
THROUGHPUT_PER_WEEK = 6   # items finished per week, averaged over four weeks
OLDEST_ITEM_DAYS = 21     # age of the oldest item in progress

cycle_time_weeks = WIP / THROUGHPUT_PER_WEEK
print("average cycle time %.1f weeks (%.0f working days)" % (cycle_time_weeks, cycle_time_weeks * 5))
# average cycle time 2.0 weeks (10 working days)

for new_wip in (12, 8, 6):
    print("wip %2d -> %.1f weeks" % (new_wip, new_wip / THROUGHPUT_PER_WEEK))
# wip 12 -> 2.0 weeks
# wip  8 -> 1.3 weeks
# wip  6 -> 1.0 weeks

print("oldest item is %.1f times the average cycle time" % (OLDEST_ITEM_DAYS / (cycle_time_weeks * 5)))
# oldest item is 2.1 times the average cycle time''',
   "lang": "python"},
  {"name": "Burn charts and what they hide",
   "body": "A burndown plots work remaining against time, and a burnup plots work completed against a scope line. Both are honest only if the scope line moves when scope changes: a burndown that stays straight while the team absorbs three new items is a chart that rewards silence. Plot the actual remaining work each day, mark the days scope changed, and read the shape rather than the endpoint: a flat middle means blocked work, a cliff at the end means testing was compressed. A burnup with a rising scope line tells a stakeholder the truth without anyone having to say it in a meeting.",
   "code": r'''DAYS = [0, 2, 4, 6, 8, 10]
REMAINING = [40, 40, 34, 34, 20, 4]      # points left at the end of each day
SCOPE = [40, 40, 46, 46, 46, 46]         # scope grew on day 4

for day, left, scope in zip(DAYS, REMAINING, SCOPE):
    done = scope - left
    print("day %2d  scope %2d  remaining %2d  done %2d %s"
          % (day, scope, left, done, "<- scope grew" if scope > 40 and day == 4 else ""))
# day  0  scope 40  remaining 40  done  0
# day  2  scope 40  remaining 40  done  0
# day  4  scope 46  remaining 34  done 12 <- scope grew
# day  6  scope 46  remaining 34  done 12
# day  8  scope 46  remaining 20  done 26
# day 10  scope 46  remaining  4  done 42

flat_days = [DAYS[i] for i in range(1, len(DAYS)) if REMAINING[i] == REMAINING[i - 1]]
print("no progress on days", flat_days, "- ask what is blocked")
# no progress on days [2, 6] - ask what is blocked''',
   "lang": "python"},
  {"name": "Fixed date, fixed scope: the conversation to have",
   "body": "When a stakeholder asks for a fixed date and a fixed scope, the only remaining variable is quality or hours, and the team pays both. Make the tradeoff explicit instead of absorbing it: hold the date and cut scope, or hold the scope and move the date, or add people and accept the ramp-up cost. Come with the numbers, which is what an estimate with a range gives you, and with the smallest slice that delivers the outcome on the date. A team that silently absorbs a fixed date and scope teaches the organisation that estimates are decorative.",
   "code": r'''SCOPE = [("order status page", 8), ("carrier retry queue", 5), ("tracking events", 5),
         ("reporting export", 8), ("address edit", 3)]
SPRINT_CAPACITY = 18

committed, deferred, total = [], [], 0
for name, size in SCOPE:                  # already ordered by value
    if total + size <= SPRINT_CAPACITY:
        committed.append(name)
        total += size
    else:
        deferred.append(name)

print("committed %d of %d points: %s" % (total, sum(s for _, s in SCOPE), ", ".join(committed)))
print("deferred: %s" % ", ".join(deferred))
print("the date holds, the scope shrinks, and the stakeholder chooses what is deferred")
# committed 18 of 29 points: order status page, carrier retry queue, tracking events
# deferred: reporting export, address edit
# the date holds, the scope shrinks, and the stakeholder chooses what is deferred''',
   "lang": "python"},
  {"name": "Definition of Ready is not a second Definition of Done",
   "body": "The Definition of Done says what finished means. A Definition of Ready says what a story needs before a team can start it: an outcome, acceptance examples, a known dependency, a way to test it, and someone who can answer questions. Keep it short and treat it as a conversation aid rather than a gate, because a strict Ready column just moves the queue upstream and calls it refinement. The useful test is whether the team can name the first failing example: if nobody can, the item is not ready and starting it guarantees rework.",
   "code": r'''READY_CHECKS = [
    ("outcome", lambda s: bool(s.get("user")) and bool(s.get("outcome"))),
    ("examples", lambda s: len(s.get("examples", [])) >= 2),
    ("testable", lambda s: bool(s.get("how_we_check"))),
    ("dependency named", lambda s: "dependency" in s),
]

def ready(story):
    missing = [name for name, check in READY_CHECKS if not check(story)]
    return {"ready": not missing, "missing": missing}

draft = {"user": "returning shopper", "outcome": "see the latest order state", "examples": []}
print(ready(draft))
# {'ready': False, 'missing': ['examples', 'testable', 'dependency named']}

finished = {"user": "returning shopper", "outcome": "see the latest order state",
            "examples": ["in transit", "no scan for 5 days"],
            "how_we_check": "acceptance examples in CI and one user test",
            "dependency": "carrier event timestamps from the integration team"}
print(ready(finished))
# {'ready': True, 'missing': []}''',
   "lang": "python"},
  {"name": "Technical practices are part of agility",
   "body": "Short Sprints do not produce quality on their own; they expose the lack of it faster. The practices that make small increments safe are unglamorous and non-negotiable: automated tests that run on every change, continuous integration so the main line stays releasable, refactoring as ordinary work rather than a quarterly project, small reviews, and a deploy you can reverse. A team that adopts the ceremonies and skips these ends up with a demo every two weeks and a release every quarter, which is waterfall with more meetings. Say that in an interview and you sound like someone who has shipped.",
   "code": r'''CHECKS = [
    ("tests run on every change", True),
    ("main line is releasable now", False),
    ("deploy is reversible in one step", True),
    ("refactoring has a place in the backlog", False),
]

def health(checks):
    passing = [name for name, ok in checks if ok]
    failing = [name for name, ok in checks if not ok]
    return {"passing": len(passing), "of": len(checks), "failing": failing}

print(health(CHECKS))
# {'passing': 2, 'of': 4, 'failing': ['main line is releasable now', 'refactoring has a place in the backlog']}

# the two failures are the ones that make a two week Sprint undeliverable:
# a main line that is not releasable turns every Sprint into a release project,
# and refactoring with no backlog place becomes a rewrite nobody scheduled.''',
   "lang": "python"},
  {"name": "Scaling: dependencies, and why more process rarely fixes them",
   "body": "Most scaling problems are dependency problems wearing a process costume. Before adopting a scaled framework, count the dependencies that cross team boundaries and make the interfaces explicit: who owns the contract, when it changes, and how a team can work without waiting. Where a dependency is unavoidable, agree the contract early, stub the other side, and test against the stub. Scrum of Scrums and similar forums help when they resolve a dependency in the meeting; they hurt when they become a second status report that no one acts on.",
   "code": r'''DEPENDENCIES = [
    {"from": "orders", "to": "carrier-integration", "contract": "event timestamp", "blocking": True},
    {"from": "orders", "to": "billing", "contract": "order total event", "blocking": False},
    {"from": "reporting", "to": "orders", "contract": "read model schema", "blocking": True},
]

def plan(deps):
    blocking = [d for d in deps if d["blocking"]]
    return {
        "blocking": ["%s -> %s (%s)" % (d["from"], d["to"], d["contract"]) for d in blocking],
        "agree_first": sorted({d["contract"] for d in blocking}),
        "stub_available": ["%s stub" % d["to"] for d in blocking],
    }

for key, value in plan(DEPENDENCIES).items():
    print(key, ":", value)
# blocking : ['orders -> carrier-integration (event timestamp)', 'reporting -> orders (read model schema)']
# agree_first : ['event timestamp', 'read model schema']
# stub_available : ['carrier-integration stub', 'orders stub']''',
   "lang": "python"},
  {"name": "Retrospective actions that change something",
   "body": "A retrospective that ends with a list of intentions changes nothing, because intentions have no owner and no check. End with one or two changes, each with a name against it, a date, and the evidence that would show it worked, and review those at the start of the next retrospective before generating new ones. Rotate the format when the team stops saying anything true. If the same item appears three retros in a row, it is not a team problem, it is an organisational one: escalate it with the evidence rather than writing it down a fourth time.",
   "code": r'''ACTIONS = [
    {"action": "cap WIP at 3 per person", "owner": "priya", "due": "2026-01-09",
     "evidence": "cycle time under 10 working days for two Sprints", "status": "open"},
    {"action": "add the carrier stub to CI", "owner": "sam", "due": "2026-01-06",
     "evidence": "orders build no longer needs the integration environment", "status": "done"},
]

def review(actions):
    done = [a for a in actions if a["status"] == "done"]
    return {"open": len(actions) - len(done), "done": len(done),
            "without_owner": [a["action"] for a in actions if not a["owner"]],
            "without_evidence": [a["action"] for a in actions if not a["evidence"]]}

print(review(ACTIONS))
# {'open': 1, 'done': 1, 'without_owner': [], 'without_evidence': []}
print(review(ACTIONS + [{"action": "communicate better", "owner": "", "due": "",
                         "evidence": "", "status": "open"}]))
# {'open': 2, 'done': 1, 'without_owner': ['communicate better'],
#  'without_evidence': ['communicate better']}''',
   "lang": "python"},
  ],
  'worked': [
    {
      'title': 'A team has a sprint goal but the selected work does not support it',
      'problem': 'The board is full of tasks, but the team cannot describe what a user will be able to do at the end of the Sprint.',
      'steps': [
        {
          'text': 'State the user or business outcome in one sentence before estimating tasks. Make the intended evidence explicit.',
          'code': r"""Outcome: signed-in shoppers can understand the latest order state
Evidence: they can name status, age, and next action
""",
          'lang': 'text',
        },
        {
          'text': 'Review the selected items and ask which ones directly change that outcome. Move unrelated maintenance into the Product Backlog unless it is a risk that must be addressed now.',
          'code': r"""Selected: status endpoint, account view, delayed-update message
Not selected: unrelated styling cleanup
""",
          'lang': 'text',
        },
        {
          'text': 'Create a thin end-to-end plan and surface unknowns early. The team owns the plan and can adapt tasks as evidence changes.',
          'code': r"""Day 1: prove status source and timestamp
Day 2: connect view to endpoint
Check: stale and missing-data cases
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A Kanban board has more started work than the team can finish',
      'problem': 'Several items sit in review while new work starts. Cycle time grows, and no one knows which item to help finish first.',
      'steps': [
        {
          'text': 'Draw the actual workflow states and identify where an item becomes started and finished. Do not start with generic labels that hide handoffs.',
          'code': r"""Started: In progress
Finished: accepted and usable
Workflow: Ready -> Doing -> Review -> Done
""",
          'lang': 'text',
        },
        {
          'text': 'Set a WIP policy for the bottleneck and make blocked reasons visible. The limit is a team conversation trigger, not an individual target.',
          'code': r"""Review limit: 2
When full: swarm on oldest review item before pulling new work
""",
          'lang': 'text',
        },
        {
          'text': 'Review flow metrics over a useful period and check whether the policy changed work item age and cycle time without reducing quality.',
          'code': r"""Track weekly: WIP, throughput, work item age, cycle time
Do not use one metric as a performance score
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'The retrospective repeats the same complaint',
      'problem': 'People agree that handoffs are slow, but the next Sprint looks the same and the same topic returns.',
      'steps': [
        {
          'text': 'Turn the complaint into a recent example. Ask where a handoff waited and what information was missing, without blaming a person.',
          'code': r"""Example: review waited for a sample payload
Missing: source owner and response-time expectation
""",
          'lang': 'text',
        },
        {
          'text': 'Choose one change that is small enough to test. Name the person who will arrange it and the observable sign that it helped.',
          'code': r"""Action: add a contract fixture before UI work starts
Evidence: test passes before integration begins
""",
          'lang': 'text',
        },
        {
          'text': 'Check the action in the next review. If it did not help, keep the learning and change the experiment instead of adding another permanent rule.',
          'code': r"""At next review: compare blocked time and rework notes
Decision: keep, adapt, or stop the experiment
""",
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Urgent work arrives during a Sprint',
      'problem': 'A production issue needs attention while the team has selected work toward a Sprint Goal. Adding it silently would make the forecast misleading and may prevent the goal from being met.',
      'steps': [
        {
          'text': 'Describe the impact and evidence so the Product Owner and Developers can assess urgency together.',
          'code': r"""Impact: which user behavior is failing?
Evidence: incident, affected scope, current mitigation
""",
          'lang': 'text',
        },
        {
          'text': 'Check whether the Sprint Goal remains useful and whether the issue can be addressed without changing that goal.',
          'code': r"""Goal still valid?
What work moves if the issue is selected?
Which risk must be reduced first?
""",
          'lang': 'text',
        },
        {
          'text': 'Adapt scope transparently with the Product Owner and Developers. If the Sprint Goal has become obsolete, the Product Owner can cancel the Sprint.',
          'code': 'Record: decision, changed scope, remaining goal, owner',
          'lang': 'text',
        },
        {
          'text': 'Revisit the outcome and plan at the next event instead of hiding the interruption in story points.',
          'code': 'Review: user impact, recovery, and next backlog choice',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Calling a status meeting a Daily Scrum',
      'wrong': 'Each person reports completed tasks and blockers to the manager.',
      'right': "Developers inspect progress toward the Sprint Goal and adapt the next day's plan.",
      'why': 'A report can sound like a meeting without helping the team decide. The event exists to inspect progress and adjust the Sprint Backlog. Ask what changed and what the team will do next, then take detailed problem solving to the smallest useful group. Catch it by asking after the event what decision changed and what the Developers will do next. If the answer is only a status list, observe one week and redesign the conversation around the Sprint Goal.',
    },
    {
      'title': 'Treating a Sprint forecast as a fixed contract',
      'wrong': 'The team must finish every selected item even when new evidence changes the plan.',
      'right': 'Protect the Sprint Goal, renegotiate scope with the Product Owner as needed, and keep quality intact.',
      'why': 'The Product Goal, Sprint Goal, and Sprint Backlog have different jobs. A Sprint is not a guarantee that every item will ship. A goal gives the team room to adapt its plan while staying focused on value. Catch it by comparing the Sprint Goal and delivered Increment at the Review, not by counting completed tasks. Inspect whether new evidence changed scope and whether quality stayed intact.',
    },
    {
      'title': 'Using velocity as an individual productivity score',
      'wrong': 'Compare points per developer and pressure the lowest number to rise.',
      'right': "Use a team's own forecast history as one planning input, then inspect outcomes and flow.",
      'why': 'Estimates are not a universal unit of output and can be gamed when tied to performance. People split work differently. Look at customer outcome, blocked work, quality, and delivery reliability instead of ranking individuals. Catch it by checking how many refined items are selected and how often distant details are discarded. If refinement consumes time without improving the next decision, reduce the horizon and revisit the policy.',
    },
    {
      'title': 'Setting a WIP limit without a pull policy',
      'wrong': 'The board says WIP 3, but new items still start whenever someone asks.',
      'right': 'Write the transition rule and make capacity visible. When a limit is reached, finish, unblock, or rebalance.',
      'why': 'A number without an agreed workflow does not control flow. The Kanban Guide asks teams to define their workflow, control WIP, and manage flow. Check that everyone understands where work starts and what to do when a limit is met. Catch it by looking at age and waiting time in each state, then asking what starts work when a limit is reached. If a limit does not change behavior, the team needs a policy, not a larger number.',
    },
    {
      'title': 'Running a retrospective with no follow-up',
      'wrong': 'Collect a long list of complaints, then end the event without owners or checks.',
      'right': 'Choose one improvement, name an owner, and inspect whether it helped at the next review.',
      'why': 'The event should lead to useful adaptation. Too many actions diffuse ownership. A small experiment gives the team evidence and makes it safe to change course if the intervention did not work. Catch it by returning to the previous action at the next Retrospective and reviewing evidence. If there is no owner or observable check, rewrite the action before adding another one.',
    },
  ],
  'interview': [
    {
      'q': 'What does Agile mean, and what does it not mean?',
      'a': 'It is a set of values and principles for delivering useful work through collaboration, feedback, and adaptation. It is not a synonym for Scrum, a promise of no planning, or a license to skip documentation and quality. Explain how the team learns from a real outcome.',
    },
    {
      'q': 'How do Scrum and Kanban differ?',
      'a': 'Scrum is a framework with a defined Scrum Team, events, artifacts, and commitments organized around Sprints. Kanban is a strategy for improving flow through a defined workflow, controlling WIP, and using flow metrics. Teams should choose practices based on their context rather than force a false either-or comparison.',
    },
    {
      'q': 'Who is accountable for ordering the Product Backlog?',
      'a': 'The Product Owner is accountable for effective Product Backlog management, including ordering. The team and stakeholders can contribute information, but one accountability keeps the value decision clear.',
    },
    {
      'q': 'What makes a Sprint Goal useful?',
      'a': 'It expresses why the Sprint is valuable and gives the team a shared outcome. It lets the team adapt its exact plan without losing the objective. A list of unrelated items is not a goal.',
    },
    {
      'q': 'What is the purpose of the Daily Scrum?',
      'a': 'Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog. It is not a status report. The format can vary if it produces an actionable plan for the next day.',
    },
    {
      'q': 'What is the Definition of Done?',
      'a': "It is the formal description of the state of an Increment when it meets the quality measures required for the product. If an item does not meet it, it is not part of the Increment. Give examples tied to the product's test, review, accessibility, and observability needs.",
    },
    {
      'q': 'When is a backlog item refined enough for planning?',
      'a': 'When the team has enough shared understanding to decide whether it supports a goal, choose it, and make a reasonable plan. A Ready checklist can help locally, but the Scrum Guide does not define a formal Definition of Ready. Discovery can continue during implementation.',
    },
    {
      'q': 'How do you set a Kanban WIP limit?',
      'a': 'Define where work starts and finishes, inspect actual bottlenecks, agree a limit as a team policy, and state what happens when it is reached. Use work item age and cycle time to learn whether it helps instead of treating the limit as a people target.',
    },
    {
      'q': 'How does a Sprint Review differ from a Retrospective?',
      'a': 'The Review inspects the product outcome with stakeholders and adapts what to do next. The Retrospective inspects how the Scrum Team worked and chooses improvements. One focuses on the product and future work, the other on the team and its process.',
    },
    {
      'q': 'What do you do when urgent work arrives mid-Sprint?',
      'a': 'First clarify urgency and impact with the Product Owner. Protect the Sprint Goal, make the tradeoff visible, and adapt the Sprint Backlog with the Developers. If the goal becomes obsolete, the Product Owner can cancel the Sprint. Do not quietly add scope and hide the changed forecast.',
    },
  {"q": "Why are story points relative, and why can you not compare velocity between two teams?",
   "a": "Points compare size within one team's own scale, and velocity is the count that team finishes per Sprint. Two teams size differently, so their velocities measure their sizing habits, not their output. Forecast with the team's own history plus a range that reflects its spread."},
  {"q": "How do you forecast a Sprint honestly?",
   "a": "Take the last few Sprints' finished points, adjust for capacity (leave, support duty, holidays), and give a range rather than a single number. Say what does not fit. A forecast with no range becomes a promise the team did not make."},
  {"q": "What do lead time and cycle time measure, and how does Little's law help?",
   "a": "Lead time runs from the request to delivery and includes the queue; cycle time runs from start to done. Little's law says average cycle time equals work in progress divided by throughput, so limiting WIP shortens the wait without anyone working faster. Also report the age of the oldest item, because averages hide the stuck one."},
  {"q": "A stakeholder wants a fixed date and a fixed scope. What do you say?",
   "a": "That only quality and hours are left to move, and the team pays both. Offer the choice explicitly: hold the date and cut scope, or hold scope and move the date, or add people and accept ramp-up. Bring the range from the estimate and the smallest slice that delivers the outcome on the date."},
  {"q": "What is the difference between Definition of Ready and Definition of Done?",
   "a": "Done describes the quality state an increment must reach. Ready describes what a story needs before the team can start: an outcome, acceptance examples, a way to test it, and dependencies named. Keep Ready short and conversational, because a strict gate just moves the queue upstream."},
  {"q": "How do you keep retrospective actions from evaporating?",
   "a": "One or two changes with an owner, a date and the evidence that would show it worked, reviewed at the start of the next retrospective before new items are generated. An item that appears three times is organisational, so escalate it with the evidence instead of writing it down again."},
  ],
  'practice': [
    {
      'task': 'Run a one-week feature simulation: write a Product Goal, choose one user outcome, create a Sprint Goal, and make a thin slice that can be reviewed.',
      'good': 'The goal describes an outcome, selected items support it, the slice crosses the necessary layers, acceptance examples cover an error case, and a review shows a working increment rather than a slide.',
    },
    {
      'task': 'Map an existing workflow and add a WIP policy. Track WIP, throughput, work item age, and cycle time for a small sample without ranking individuals.',
      'good': 'Started and finished points are explicit; blocked work is visible; the team knows what to do when the limit is reached; flow data is described as evidence, not as a target or guarantee.',
    },
    {
      'task': 'Facilitate a retrospective on one real delay and run one improvement experiment through the next review.',
      'good': 'The discussion uses a specific event, separates system causes from blame, chooses one owner and observable test, and records a decision to keep, adjust, or stop the experiment. When new work interrupts a Sprint, do not quietly add it and keep the old forecast. Ask the Product Owner and Developers to inspect the urgency, the Sprint Goal, and what would need to move. Clarify whether the goal still makes sense; if it is obsolete, Scrum allows the Product Owner to cancel the Sprint. Otherwise adapt scope transparently and preserve the Definition of Done. For a second Kanban exercise, take a small sample of completed work and calculate cycle time from the defined start and finish points. Separate time in active work from time waiting in review, and check the age of current work. Use this to forecast a service-level expectation only after you have historical observations; label a first estimate as a provisional guess and revisit it. A useful review can include an outcome that did not move. Ask what evidence changed, what assumption was false, and whether the backlog should stop funding the idea. This is not a failure of Agile. It is a reason the team benefits from short feedback loops. Record the decision so the next Sprint does not repeat work that the evidence already ruled out.',
    },
  ],
  'next': [
    ('Agile Manifesto', 'https://agilemanifesto.org/'),
    ('Agile principles', 'https://agilemanifesto.org/principles.html'),
    ('Scrum Guide, 2020', 'https://scrumguides.org/scrum-guide.html'),
    ('Kanban Guide, May 2025', 'https://kanbanguides.org/the-kanban-guide/'),
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a commerce feature team',
    'context': 'This is a teaching scenario, not a named-company case. A team is changing how shoppers see delayed order updates. The work crosses product decisions, a status source, a web screen, support language, and monitoring. The point is to show how Agile practices coordinate a small slice without inventing a universal ceremony recipe.',
    'flow': [
      {
        'step': 'Write the customer problem, expected outcome, and one way to inspect whether the change helped.',
        'code': r"""Problem: shoppers cannot tell whether a status is stale
Outcome: show status age and the next useful action
Evidence: test task and support feedback
""",
      },
      {
        'step': 'Order the Product Backlog around the outcome and refine only the next useful slice.',
        'code': r"""Slice: show latest status and timestamp
Acceptance: no timestamp shows an honest delayed state
Risk: confirm the source owner before UI polish
""",
      },
      {
        'step': 'Plan a Sprint Goal, select a small scope, and keep a visible path from API response to screen.',
        'code': r"""Sprint Goal: explain the latest order state
Plan: contract test -> response mapping -> accessible UI
Daily check: adapt toward the goal, not individual report
""",
      },
      {
        'step': 'Review the working result, then choose one process improvement and check it later.',
        'code': r"""Review: test current and stale status
Retro: inspect where source information waited
Action: add a contract fixture before integration
""",
      },
    ],
    'failures': [
      {
        'what': 'The Sprint contains separate frontend and backend goals that never meet.',
        'why': 'Work is divided by component rather than by user outcome, so integration risk is postponed.',
        'fix': 'Plan a thin vertical slice and test the source contract early.',
      },
      {
        'what': 'Stakeholders use the Review as a sign-off gate.',
        'why': 'A demonstration is mistaken for a release approval step, so feedback arrives late.',
        'fix': 'Agree release authority separately and use the Review to inspect the Increment and adapt the Product Backlog.',
      },
      {
        'what': 'Teams argue about velocity instead of delivery problems.',
        'why': 'A planning signal is treated as an outcome metric and can be gamed.',
        'fix': "Review user evidence, quality, blocked work, and flow. Keep estimates local to the team's own forecast.",
      },
    ],
    'question': "What evidence would show this change improved a shopper's experience, and which part of the workflow can the team adapt if it did not?",
  },
  {
    'title': 'Sector deployment pattern: support work using Kanban',
    'context': 'This illustrative pattern is for an internal support workflow with a mix of planned improvements and incoming questions. It is not a claim about a real service desk. Work is visible, request classes have explicit policies, and the team uses flow evidence to find a bottleneck without turning a board into a people ranking.',
    'flow': [
      {
        'step': 'Define the service and where an item enters and leaves the workflow.',
        'code': r"""Started: an accepted request begins active work
Finished: the answer or change is delivered and recorded
Class: urgent incident, standard request, improvement
""",
      },
      {
        'step': 'Write policies for replenishment, expedite requests, review, and blocked items.',
        'code': r"""Pull: take the oldest Ready item when Doing has space
Expedite: one owner states why and what will pause
Blocked: record reason, owner, and next check
""",
      },
      {
        'step': 'Set a WIP limit at the bottleneck and swarm before pulling more work.',
        'code': r"""Review limit: team-agreed value based on current capacity
If full: review oldest item, help clear it, or renegotiate scope
""",
      },
      {
        'step': 'Inspect the four flow metrics and adjust a policy in a timeboxed experiment.',
        'code': r"""Observe WIP, throughput, work item age, and cycle time
Check whether the policy changed customer waiting and quality
""",
      },
    ],
    'failures': [
      {
        'what': 'The board has a Doing column with no shared start rule.',
        'why': 'Different people count started work differently, so WIP and cycle time do not describe the same system.',
        'fix': 'Define started and finished points and make the policy visible.',
      },
      {
        'what': 'Every new request is labeled urgent.',
        'why': 'There is no clear expedite policy, so the class loses meaning and planned work is continually interrupted.',
        'fix': 'Define a narrow expedite condition, record the tradeoff, and inspect the effect on other work.',
      },
      {
        'what': 'Cycle time is used to rank individuals.',
        'why': 'The metric describes work-item flow through a system, not personal worth or effort.',
        'fix': 'Use flow measures for team learning and ask what system change would reduce waiting.',
      },
    ],
    'question': 'How will the team make a genuine urgent request visible without making every request an exception?',
  },
]

PROJECTS = [
  {
    'title': 'Ship one thin vertical slice',
    'brief': 'Use a sample product idea and deliver one end-to-end behavior with an acceptance example, a working increment, and a short review. Keep the scope small enough to finish rather than simulate a full product launch.',
    'time': 'One week',
    'stack': 'Any issue tracker, a small web app or clickable prototype, test notes, a simple event log',
    'steps': [
      {
        'text': 'Write the outcome and user evidence before listing tasks.',
        'code': r"""Goal: explain the latest order state
Evidence: a user can tell status and age without help
""",
        'lang': 'text',
      },
      {
        'text': 'Split work into a thin slice and add one acceptance example for normal and stale data.',
        'code': r"""Scenario: status has timestamp
Scenario: status source is delayed
Scenario: another account cannot see the order
""",
        'lang': 'text',
      },
      {
        'text': 'Run a short planning discussion, adapt daily, and keep the Sprint Goal visible.',
        'code': 'Daily prompt: what changed, what threatens the goal, what will we adapt?',
        'lang': 'text',
      },
      {
        'text': 'Show the working result and capture one stakeholder question that changes the next backlog decision.',
        'code': 'Review note: question, evidence, backlog decision, owner',
        'lang': 'text',
      },
    ],
    'done': [
      'A clear Product Goal and Sprint Goal are written.',
      'One vertical slice works in a test environment.',
      'Normal and stale cases have checkable acceptance examples.',
      'Review notes change or confirm the next backlog decision.',
    ],
    'learn': 'Planning around an outcome makes it easier to adapt tasks while keeping the team aligned. A demo that produces evidence is stronger than a completed task list.',
  },
  {
    'title': 'Improve a Kanban workflow with flow data',
    'brief': 'Pick a small workflow, define start and finish, write explicit transition policies, and run one WIP experiment. Use generated or anonymized tasks so no sensitive operational data is needed.',
    'time': 'A weekend',
    'stack': 'A spreadsheet or board, timestamps, a short team agreement',
    'steps': [
      {
        'text': 'Map the actual workflow and mark started and finished points.',
        'code': r"""Ready -> Doing -> Review -> Done
Started: first active work
Finished: accepted output delivered
""",
        'lang': 'text',
      },
      {
        'text': 'Track WIP, throughput, work item age, and cycle time with a small sample.',
        'code': r"""Use start and finish timestamps for each test item
Separate blocked time and note the reason
""",
        'lang': 'text',
      },
      {
        'text': 'Set a limit and a pull policy at one bottleneck.',
        'code': 'When Review is full, pause pulling and swarm on the oldest review item',
        'lang': 'text',
      },
      {
        'text': 'Compare the next sample and decide whether to keep, adjust, or stop the policy.',
        'code': 'Write evidence and decision, do not rank people',
        'lang': 'text',
      },
    ],
    'done': [
      'Started and finished points are defined.',
      'All four Kanban flow metrics are calculated from the sample.',
      'A WIP policy states what happens when the limit is reached.',
      'A comparison note says what changed and what to try next.',
    ],
    'learn': 'Kanban is about flow through a defined system. Measures become useful when the team uses them to adapt policies rather than to score individuals.',
  },
  {
    'title': 'Run a retrospective as an experiment',
    'brief': 'Facilitate a short review of one recent handoff or delay. Find a system cause, choose one small improvement, and check evidence at a later review.',
    'time': '2 to 3 hours over two weeks',
    'stack': 'A board, a shared note, sample test data',
    'steps': [
      {
        'text': 'Gather a specific example and separate observations from interpretations.',
        'code': r"""Observation: review waited for sample data
Interpretation: source contract arrived late
""",
        'lang': 'text',
      },
      {
        'text': 'Ask what in the workflow allowed the wait to remain invisible.',
        'code': 'Prompt: when did we know, who could act, and what information was missing?',
        'lang': 'text',
      },
      {
        'text': 'Choose one low-risk experiment and name its owner and evidence.',
        'code': r"""Experiment: add a source fixture before UI integration
Evidence: contract test passes before merge
""",
        'lang': 'text',
      },
      {
        'text': 'Check the experiment at the next Review or Retrospective and decide what to do.',
        'code': 'Decision: keep, adjust, or stop with a reason',
        'lang': 'text',
      },
    ],
    'done': [
      'The discussion names one concrete event without blaming a person.',
      'The action has an owner and an observable check.',
      'The follow-up records a decision, not only an intention.',
    ],
    'learn': 'Continuous improvement needs feedback after the action. Small experiments produce usable evidence and can be changed without making the team defend a permanent process rule.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'system design',
  'debugging',
  'practical',
  'fundamentals',
  'debugging',
]

DIAGRAMS = {
  "concept": {
    'Scrum accountabilities, events, and artifacts': {
      "svg": chain([
          {
            't': 'Product Goal',
            's': 'the longer-term product objective',
            'f': 'fails when it is unknown or disconnected from user value',
          },
          {
            't': 'Product Backlog',
            's': 'ordered work that can change with evidence',
            'f': 'fails when it becomes a frozen task contract',
          },
          {
            't': 'Sprint Planning',
            's': 'why, what, and how for a Sprint',
            'f': 'fails when the goal is only a list of unrelated tasks',
          },
          {
            't': 'Sprint Backlog',
            's': "goal, selected items, and Developers' plan",
            'f': 'fails when the plan is treated as an individual assignment',
          },
          {
            't': 'Increment',
            's': 'usable work meeting the Definition of Done',
            'f': 'fails when quality is deferred until a later phase',
          },
          {
            't': 'Review and Retro',
            's': 'inspect product and team, then adapt',
            'f': 'fails when neither creates a decision',
          },
        ]),
      "caption": 'Scrum connects accountabilities, events, and artifacts through a shared product goal and inspect-adapt loop.',
      "steps": steps(*(('Product Goal', 'The Product Owner is accountable for product value and keeps the objective visible.', 'It gives the backlog an outcome to support.', 'A goal nobody can explain cannot guide a tradeoff.'), ('Product Backlog', 'The team orders and refines work as it learns.', 'New evidence can change what is most valuable.', 'A stale, oversized backlog hides the real choice.'), ('Sprint Planning', 'The team chooses why the Sprint matters and how to start.', 'A useful goal allows the exact tasks to adapt.', 'A task list without a shared reason loses focus.'), ('Sprint Backlog', 'Developers own the plan to make progress toward the goal.', 'Daily adaptation changes work while keeping the goal clear.', 'A fixed plan can hide new risk.'), ('Increment', 'The output meets the Definition of Done.', 'Quality remains part of delivery, not an end-stage phase.', 'Unfinished work is not silently counted as an Increment.'), ('Review and Retro', 'Review product outcome and adapt the backlog; retrospective improves how the team works.', 'Each creates a different kind of feedback.', 'Mixing them can turn both into status meetings.'))),
    },
    'Kanban: visualize, limit, pull, and manage flow': {
      "svg": chain([
          {
            't': 'Define workflow',
            's': 'show started and finished points and policies',
            'f': 'fails when column names hide real handoffs',
          },
          {
            't': 'Visualize work',
            's': 'show state, age, and blocked reason',
            'f': 'fails when blocked work is invisible',
          },
          {
            't': 'Control WIP',
            's': 'limit started but unfinished work',
            'f': 'fails when the limit is ignored',
          },
          {
            't': 'Pull work',
            's': 'start when capacity and policy permit',
            'f': 'fails when new work starts by interruption',
          },
          {
            't': 'Measure flow',
            's': 'WIP, throughput, age, and cycle time',
            'f': 'fails when a metric becomes a people target',
          },
          {
            't': 'Improve policy',
            's': 'use evidence and inspect the change',
            'f': 'fails when a retrospective action is never checked',
          },
        ]),
      "caption": 'Kanban makes the workflow visible, controls work in progress, and uses flow evidence to improve service.',
      "steps": steps(*(('Define workflow', 'Write how an item moves from started to finished.', 'The same boundaries make flow measures comparable.', 'If start and finish are fuzzy, measurements mislead.'), ('Visualize work', "Make each item's state and blockage visible.", 'A board can show where work waits.', 'Hidden queues create late surprises.'), ('Control WIP', 'Agree how much started work the system can handle.', 'When full, finish or unblock before pulling more.', 'A limit with no action rule is decoration.'), ('Pull work', 'Take the next item when capacity and policies allow.', 'Team members can help complete work already started.', 'Interruptions can create more work in progress.'), ('Measure flow', 'Track WIP, throughput, work item age, and cycle time.', 'These measures help the team forecast and learn.', 'Ranking individuals invites gaming.'), ('Improve policy', 'Change one policy and check what happens.', 'A small experiment creates evidence for the next decision.', 'An unchecked action becomes another process ritual.'))),
    },
  },
}

VIDEOS = {
  'Values, principles, and empirical work': {
    'id': 'vxpKA9UuM1w',
    'title': 'Complete Agile Course in 15 Minutes',
    'channel': 'David McLachlan',
    'length': '15:11',
    'views': '219k',
    'why': 'A compact overview that helps orient a beginner to Agile terms. Use the Manifesto and current framework guides for precise definitions.',
  },
  'Scrum accountabilities, events, and artifacts': {
    'id': 'wxbjCSEyq2I',
    'title': 'The Scrum Framework (Scrum Academy explains Agile) | 2021 Edition | Scrum in less than 15 Minutes',
    'channel': 'Agile Academy',
    'length': '12:52',
    'views': '119k',
    'why': 'A short Scrum framework explanation covering major roles, events, and artifacts. Compare its terminology with the official Scrum Guide.',
  },
  'Product Goal, Product Backlog, and refinement': {
    'id': 'SEI5UM7m2Os',
    'title': 'Backlog Refinement: When Is a Story Ready for a Sprint?',
    'channel': 'Mountain Goat Software: Agile & Scrum Mastery',
    'length': '6:09',
    'views': '2.3k',
    'why': 'A focused backlog refinement discussion. It is useful for deciding what the team needs to understand before planning, not for inventing a mandatory Definition of Ready.',
  },
  'Sprint Planning and a usable Sprint Goal': {
    'id': 'GR9-8lOUhwA',
    'title': 'Introduction to Scrum',
    'channel': 'Scrum.org',
    'length': '58:15',
    'views': '158k',
    'why': 'A Scrum.org overview of Scrum. It is a longer watch than its title suggests, so use it after reading the guide and focus on the parts that answer a current question.',
  },
  'Daily Scrum, blockers, and changing the plan': {
    'id': 'PnRVKBhDisA',
    'title': 'Limit work in progress and reduce context switching in Scrum',
    'channel': 'Unlisted',
    'length': '7:56',
    'views': '3.5k',
    'why': 'This WIP and context-switching lesson is unlisted, so the direct link is needed. It supports the flow discussion but is not a formal Kanban specification.',
  },
  'Increment, Definition of Done, and quality': {
    'id': 'dmrHDQvZ_W0',
    'title': 'Scrum and or Kanban, a pragmatic comparison – Agile with Jimmy',
    'channel': 'Agile with Jimmy',
    'length': '33:59',
    'views': '4.3k',
    'why': 'A comparison of Scrum and Kanban that helps separate timeboxed planning from flow policies. Choose practices based on context rather than treating either as a universal answer.',
  },
  'Kanban: visualize, limit, pull, and manage flow': {
    'id': 'CD0y-aU1sXo',
    'title': 'Agile Project Management with Kanban | Eric Brechner | Talks at Google',
    'channel': 'Talks at Google',
    'length': '1:04:30',
    'views': '442k',
    'why': 'A longer practical Kanban talk with examples of organizing work. It is useful for seeing the method applied, not as a replacement for the current Kanban Guide.',
  },
  'Review, Retrospective, and continuous improvement': {
    'id': 'mu6GIribNhM',
    'title': 'Sprint Retrospective Explained: Facilitation Tools & Techniques',
    'channel': 'ProjectManagement101',
    'length': '19:57',
    'views': '156',
    'why': 'A retrospective facilitation example. Use the official Scrum Guide to anchor the event purpose and follow the video with one checked improvement action.',
  },
}
