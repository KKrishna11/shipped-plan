# -*- coding: utf-8 -*-
"""Deep page: Dataiku."""

from diagrams import chain, steps

PAGE = {
 "title": "Dataiku",
 "standfirst": "Dataiku is a platform where a data project is a graph of datasets and recipes, and every step of that graph is a thing you can click, inspect, schedule and hand to someone else. The interesting questions are not which button to press. They are what the graph actually computes, what a build recomputes, and where the visual layer stops being an advantage.",
 "what": {
  "plain": "A Dataiku project is a flow: datasets on the left, recipes in the middle, datasets again on the right, connected by arrows that mean this feeds that. A recipe is one transformation, either visual (join, group, stack, pivot, filter, prepare) or code (SQL, Python, R, Spark). Datasets point at storage through a connection: a warehouse table, a file in object storage, an uploaded extract. Builds walk the graph in dependency order and materialise the outputs. On top of the same flow sit a visual machine learning lab for training and comparing models, scenarios for scheduling builds and checks, and bundles that ship a project from a design environment to a production one.",
  "picture": "A pricing team needs a weekly margin report. In Dataiku the flow is six datasets and nine recipes: a Snowflake table of orders, a CSV from finance, a join recipe that adds cost, a prepare recipe that fixes a currency column, a group recipe that aggregates to week and product, a Python recipe that flags outliers, and a dashboard on the last dataset. The analyst who built it can point at any number and say where it came from, which is the whole value. Two years later a new analyst opens the same flow and can read it in ten minutes without asking anyone, which is the second half of the value.",
  "aside": "The mental model: a visual recipe is a config file with a user interface, and a flow is a DAG with a nice renderer. Everything that is true of a DAG is true here, including the parts the interface hides: what a rebuild recomputes, what a schema change breaks, and what happens when the same recipe runs twice.",
 },
 "why": {
  "problem": "Most data work in a company is done by people who are not software engineers, in notebooks and spreadsheets that nobody can rerun. Dataiku exists to put that work into a shared, inspectable structure: the transformation is a recipe with a definition in version control, the input is a dataset with a schema, and the output is a table another person can depend on. The problem it solves is not compute. It is that the analysis has to survive the analyst.",
  "before": "Before a platform like this, the same work lived in a folder of SQL scripts, a spreadsheet with a macro, and one person's memory of which order to run them in. Onboarding took weeks because the order and the assumptions were nowhere written down. The platform version makes the order visible as arrows and the assumptions visible as recipe settings, which is why it gets adopted by teams that would never maintain a Makefile.",
  "aside": "In an interview, do not describe the interface. Describe what the flow computes and where it is fragile: a build that recomputes the whole history, a recipe whose join silently drops rows, a code recipe that nobody reviewed because it is Python inside a visual tool.",
 },
 "concepts": [
  {"name": "The flow: datasets, recipes and a graph you can read",
   "body": "The unit of work in Dataiku is the flow, not the notebook. A dataset is a named table with a schema and a storage location. A recipe is a transformation that reads one or more datasets and writes one. Arrows between them are dependencies, and the whole thing is a DAG, which means three things follow automatically: a build order, a set of things that must be rebuilt when an input changes, and a map from any number on a dashboard back to the source it came from. The reason this matters more than it sounds is that a flow can be read by someone who did not build it. That property, readability by the next person, is the actual product.",
   "code": r'''# the same flow, as code: three datasets and two recipes
import dataiku
from dataiku import pandasutils as pdu

raw = dataiku.Dataset("orders_raw").get_dataframe()          # dataset in
costs = dataiku.Dataset("finance_costs").get_dataframe()

joined = raw.merge(costs, on=["sku", "week"], how="left")     # the join recipe
dataiku.Dataset("orders_with_cost").write_with_schema(joined)

weekly = (joined.groupby(["week", "product"], as_index=False)
                .agg(revenue=("amount", "sum"), cost=("cost", "sum")))
weekly["margin"] = weekly.revenue - weekly.cost
dataiku.Dataset("weekly_margin").write_with_schema(weekly)     # dataset out''',
   "lang": "python"},
  {"name": "Datasets and connections: what is stored, what is only pointed at",
   "body": "A dataset in the flow is a handle, and the connection behind it decides whether it is a table in the warehouse, a file in object storage, or a managed copy inside the platform. That distinction decides almost everything operationally: who pays for the storage, whether a build reads or copies, whether the data can be queried by someone outside Dataiku, and what happens to it when the project is deleted. A managed dataset is convenient and becomes a second copy of the truth that drifts. A warehouse dataset is shared and means every build is a warehouse query with a warehouse bill. Deciding per dataset, and writing the decision down, is the difference between a project that scales and one that quietly doubles the company's storage.",
   "code": r'''# a managed dataset: Dataiku stores the bytes
dataiku.Dataset("scratch_orders").write_with_schema(df)

# a warehouse dataset: the bytes live in Snowflake, the flow points at them
ds = dataiku.Dataset("SALES.PUBLIC.WEEKLY_MARGIN")
ds.write_with_schema(df)          # writes the table, not a second copy

# the question to ask of every dataset in the flow:
# is this a source of truth, a derived table, or a scratch pad?''',
   "lang": "python"},
  {"name": "Visual recipes: the transformation vocabulary",
   "body": "The visual recipes are a small, closed set of operations: join, group, stack, pivot, distinct, split, sort, filter, sample, prepare, sync. That is deliberate, and it is also the main constraint. Each one writes a JSON definition into the project, so it is versionable and reviewable in a way a notebook is not. The failures are the same failures SQL has, only easier to make because the interface makes them look safe: an inner join that drops unmatched rows without saying so, a group recipe whose output grain nobody wrote down, a prepare recipe with fifteen steps in a list where the order matters and nothing enforces it. Read the recipe's definition, not just its output.",
   "code": r'''-- what a join recipe means, written the way you would check it
-- 1. the join type is a setting, and it decides whether unmatched rows survive
select count(*) from orders;                        -- 1204413
select count(*) from orders o left join costs c
  on o.sku = c.sku and o.week = c.week;             -- 1204413 if LEFT, 1108060 if INNER

-- 2. the keys are the second setting that bites: a nullable key matches nothing
select count(*) from orders o left anti join costs c
  on o.sku = c.sku and o.week = c.week;             -- the rows the join dropped

-- 3. the output grain is not in the recipe's name. write it beside the recipe:
--    one row per (sku, week). nothing else reads this dataset with another grain.''',
   "lang": "sql"},
  {"name": "Code recipes: SQL, Python and R inside the same flow",
   "body": "Every visual recipe has a code equivalent, and the code recipe is where the platform either earns its place or hides a problem. The good version: a Python recipe that reads a dataset, does the thing the visual recipe cannot, and writes a dataset, with the same dependency arrows and the same build semantics. The bad version: a Python recipe that reads a file by absolute path, writes with a client to somewhere outside the flow, and becomes the one step nobody can reproduce. The rule that keeps it healthy is that a code recipe's inputs and outputs are declared in the flow, so the graph stays true. Anything it touches outside those declarations is invisible to the build order and to everyone reading the arrows.",
   "code": r'''# a code recipe: inputs and outputs come from the flow, never from a path
import dataiku

def main():
    inp = dataiku.Dataset("orders_with_cost")
    df = inp.get_dataframe()
    df["margin_pct"] = (df.margin / df.revenue.replace(0, None)).round(4)
    out = dataiku.Dataset("weekly_margin")
    out.write_with_schema(df[df.margin_pct.notna()])

# and the SQL recipe version, with the same two datasets declared
-- select week, product, sum(amount) as revenue
-- from ${orders_with_cost} group by 1, 2''',
   "lang": "python"},
  {"name": "Builds: what recomputes, and what that costs",
   "body": "A build walks the flow and recomputes the recipes it needs. What counts as needs is the setting that decides your warehouse bill and your morning: a full build recomputes everything downstream, an incremental build recomputes only what changed, and a build of one dataset recomputes that recipe and nothing else. The failure mode is a flow where one upstream dataset is rebuilt from scratch every night, so the whole graph rebuilds and the 06:00 job finishes at 09:00. The other failure mode is the opposite: an incremental build on a recipe whose logic is not incremental, which silently keeps old rows. Read the build setting on every recipe, not just the entry point, and check the run history for how long each recipe actually takes.",
   "code": r'''# a build from code: the same graph, run by name
import dataiku
client = dataiku.api_client()
project = client.get_project("PRICING")
job = project.build_job(["weekly_margin"],                       # target datasets
                        project_key="PRICING")
job_id = job.id
# the job's log says, per recipe: rows read, rows written, duration
# that log is the only honest answer to "why did the 06:00 build finish at 09:00"

# the setting that matters, per recipe:
#   full rebuild    -> recomputes every partition, correct and expensive
#   incremental     -> appends or upserts new partitions, cheap and only correct
#                      if the recipe's logic is genuinely incremental''',
   "lang": "python"},
  {"name": "The visual ML lab: training a model without leaving the flow",
   "body": "The lab takes a dataset from the flow, lets you pick a target, splits train and test, runs a set of algorithms with default settings, and shows the scores side by side. That is a fast way to find out whether a problem is learnable at all, which is genuinely useful. It is also a way to ship a model nobody can explain, because the defaults are not visible on the results page. The things to check before believing a number: what the split was and whether it respected time, whether the metric is the one the business cares about, whether any column is a leak (an id, a post-outcome field), and whether the model was trained on the same rows it is scored on. Everything the lab does is a library call underneath, so it can be reproduced in a code recipe, which is what makes it reviewable.",
   "code": r'''# what the lab is doing, written out: the same split, the same defaults
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestClassifier
import dataiku

df = dataiku.Dataset("churn_features").get_dataframe()
X = df.drop(columns=["customer_id", "churned", "cancelled_at"])   # no leaks
y = df["churned"]

# time aware split, which the visual split may not be by default
cut = df.signup_week.quantile(0.8)
tr, te = df[df.signup_week <= cut], df[df.signup_week > cut]
model = RandomForestClassifier(n_estimators=200, random_state=0).fit(
    tr[X.columns], tr.churned)
print(cross_val_score(model, tr[X.columns], tr.churned, cv=5, scoring="roc_auc").mean())
print(model.score(te[X.columns], te.churned))''',
   "lang": "python"},
  {"name": "Scenarios: scheduled builds, checks and bundles to another environment",
   "body": "A scenario is a list of steps with a trigger: build these datasets, run these checks, then do something if they pass. That is the automation layer, and it is where a project stops being an analyst's tool and becomes a system. The steps that matter in practice are the build, the metric checks that fail the scenario rather than warn, and the bundle export that ships the project to a production environment. The two failures worth designing against are a scenario that runs every night and reports success while its checks are set to warn, and a promotion path where the production project is a copy someone made by hand, so the thing that runs is not the thing that was reviewed.",
   "code": r'''# run a scenario from outside the platform: the public API
curl -s -X POST "https://dss.example.com/public/api/v1/projects/PRICING/scenarios/nightly/run" \
  -H "Authorization: Bearer $DSS_API_KEY"

# the steps a nightly scenario should contain, in order
# 1. build weekly_margin (and its upstream)
# 2. a check step: rows > 0, freshness < 26h, duplicates == 0
#    a check that only warns is a check nobody reads
# 3. on failure: stop, and notify a person, not a channel
# 4. on success: export a bundle, and deploy it to the production project

# the bundle is the promotion path: the reviewed version ships, not a copy''',
   "lang": "bash"},
  {"name": "Governance, cost, and when Dataiku is the wrong tool",
   "body": "Governance in this kind of platform is mostly about who can see and change what: project permissions, dataset-level access, the ability to publish a dashboard to people outside the team, and an audit trail of who changed a recipe. That is real value in a regulated company, and it is also the part that gets configured once and forgotten. Cost has three parts: the platform licence per user, the compute it drives in the warehouse, and the storage of every managed copy. The honest limit is that a visual flow is a poor fit for work that is mostly code, for pipelines with hundreds of interdependent jobs, or for a team that already has a code review culture and a scheduler. In those places the interface is a layer between you and the thing you actually need to change.",
   "code": r'''# the cost question, in the form that gets an answer
-- 1. which datasets are managed copies rather than warehouse tables?
--    every managed copy is storage you pay for twice
-- 2. which recipes run full rebuilds nightly?
--    select recipe, avg(duration_s) from job_history
--    where build_type = 'full' group by 1 order by 2 desc;
-- 3. which dashboards are queried every morning at 09:00 by 40 people?
--    that is the warehouse load the platform is generating

# the fit question, asked of the team, not the tool
# - is most of the work SQL and Python, reviewed in git? then the flow adds a layer
# - does a non engineer need to run and read it? then the flow is the point''',
   "lang": "sql"},
 ],
 "worked": [
  {"title": "The margin report that disagreed with finance by 8 percent",
   "problem": "A weekly margin dashboard built in a flow shows 8 percent more revenue than the finance ledger. Both read the same orders table. The flow is green, the recipe has not changed in months, and the gap appeared the week a new market went live.",
   "steps": [
    {"text": "Compare the row counts on each side of the join, which is the first thing to check and the thing nobody checks.",
     "code": r'''-- orders in the flow's source
select count(*) from sales.orders where week = '2026-12-14';        -- 289,431
-- rows after the join recipe that adds cost
select count(*) from pricing.orders_with_cost where week = '2026-12-14';  -- 289,431
-- counts match, so the join is not dropping rows. the gap is elsewhere.''',
     "lang": "sql"},
    {"text": "Compare the sums, not the counts, because a fan out adds rows in proportion and a filter removes them evenly.",
     "code": r'''select sum(amount) from sales.orders where week='2026-12-14';        -- 4,118,204
select sum(revenue) from pricing.weekly_margin where week='2026-12-14'; -- 4,447,660
-- revenue is higher, and higher by a factor of about 1.08''',
     "lang": "sql"},
    {"text": "Check whether the cost table has more than one row per key, which turns a join into a multiplication.",
     "code": r'''select sku, week, count(*) from finance.costs
where week='2026-12-14' group by 1,2 having count(*) > 1 limit 5;
-- SKU-4471  2026-12-14  2      <- two cost rows after the new market's price list loaded''',
     "lang": "sql"},
    {"text": "Fix the grain of the dimension before the join, and assert it, rather than deduplicating after the damage.",
     "code": r'''-- one row per (sku, week): latest price list wins
create or replace table finance.costs_weekly as
select * from (select *, row_number() over (partition by sku, week
                order by loaded_at desc) rn from finance.costs)
where rn = 1;

-- and a check in the flow that fails the build if the grain breaks again
select count(*) from (select sku, week from finance.costs_weekly
  group by 1,2 having count(*) > 1);''',
     "lang": "sql"},
    {"text": "Reconcile against the ledger as a step in the scenario, so the next disagreement is caught by the pipeline.",
     "code": r'''-- fails the scenario when the gap exceeds 0.5 percent
select abs(a.rev - b.rev) / b.rev as gap
from (select sum(revenue) rev from pricing.weekly_margin where week=current_week) a,
     (select sum(amount) rev from finance.ledger where week=current_week) b;''',
     "lang": "sql"}],
   "final": "A duplicated cost row found in a group by, a dimension deduplicated to its real grain, and a reconciliation step that fails the nightly scenario instead of a meeting."},
  {"title": "The nightly build that finished at 09:40 instead of 05:30",
   "problem": "A flow of 22 recipes used to finish in two hours. Order volume doubled, and the nightly build now finishes at 09:40, so the morning dashboard is stale for the people who need it at 07:00. Nobody changed the flow.",
   "steps": [
    {"text": "Read the build log per recipe, because the total time tells you nothing about which recipe to fix.",
     "code": r'''# from the job's log: duration and rows per recipe
# orders_raw -> prepare_orders      04:10   41M rows
# prepare_orders -> orders_typed    01:52   41M rows
# orders_typed -> weekly_margin     01:05   41M rows
# total 07:07, and 04:10 of it is one full rebuild of the raw extract''',
     "lang": "bash"},
    {"text": "Find the recipes set to full rebuild, which is the default and the reason the whole graph re-reads history.",
     "code": r'''# every recipe's build mode, from the project's definitions
# prepare_orders: full rebuild      <- the culprit
# orders_typed:    incremental
# weekly_margin:   incremental''',
     "lang": "bash"},
    {"text": "Make the expensive recipe incremental on a partition key, and keep a full rebuild available for the day the logic changes.",
     "code": r'''# prepare_orders: partition by week, incremental on new partitions only
# inputs partitioned by week, output partitioned by week
# a normal night processes 1 partition; a logic change needs one full rebuild,
# which is a deliberate click, not the default''',
     "lang": "bash"},
    {"text": "Check that the logic is actually incremental before trusting the setting, because an incremental build over non incremental logic keeps stale rows.",
     "code": r'''-- after the change: the partition for last week must match a full rebuild
select count(*), sum(amount) from pricing.weekly_margin where week='2026-12-21';
-- compare against the same query run with a forced full rebuild for that week''',
     "lang": "sql"},
    {"text": "Put the duration in front of someone, so the next doubling is a decision rather than a surprise.",
     "code": r'''# nightly build duration, last 30 days: 02:05 -> 03:40 after the change
# rows processed per night: 1.2M instead of 41M
# recorded in the project's README beside the freshness promise''',
     "lang": "bash"}],
   "final": "A 4 hour full rebuild found in the log, a partition-incremental recipe in its place, and a verified partition that matches a full rebuild."},
  {"title": "The churn model that scored 0.94 in the lab and 0.61 in production",
   "problem": "A churn model trained in the visual lab reports AUC 0.94 on its test set. Deployed, it scores 0.61 on the next month's customers. The model is not broken. The evaluation was.",
   "steps": [
    {"text": "Look for a leak first: any column that would not exist at scoring time.",
     "code": r'''# columns in the training dataset
# customer_id, tenure_days, plan, support_tickets, cancelled_at, churned
# 'cancelled_at' is the answer written down. 'churned' is derived from it.
df = df.drop(columns=["customer_id", "cancelled_at"])''',
     "lang": "python"},
    {"text": "Check the split, because a random split on time series data trains on the future.",
     "code": r'''# the lab's default: random split
# train_test_split(df, test_size=0.2, random_state=0)
# with signup dates, that puts December customers in train and June in test
cut = df.signup_week.quantile(0.8)
train, test = df[df.signup_week <= cut], df[df.signup_week > cut]''',
     "lang": "python"},
    {"text": "Re-evaluate on the honest split and accept the lower number.",
     "code": r'''print(auc(train, "random"))   # 0.94
print(auc(test, "time"))      # 0.71
# 0.71 is the number the business should have been told, and it is still useful''',
     "lang": "python"},
    {"text": "Compare against the baseline the business already has, which is usually a rule and often better than a bad model.",
     "code": r'''# baseline: "customer with 3+ tickets in 30 days churns"
print(precision_recall(rule_based(test)))   # precision 0.31, recall 0.44
print(precision_recall(model(test)))        # precision 0.38, recall 0.51''',
     "lang": "python"},
    {"text": "Make the evaluation part of the flow, so a model that only looks good cannot be deployed by accident.",
     "code": r'''# a check step in the scenario: the deployed model's AUC on the last
# completed month must be above 0.65, measured on data it never saw
select model_version, auc from model_eval
where eval_month = date_trunc('month', current_date - 30)
order by eval_month desc limit 1;''',
     "lang": "sql"}],
   "final": "A leak and a random split found in the evaluation, an honest 0.71 against a 0.61 baseline, and a monthly check that would have caught the gap before a customer did."},
  {"title": "The production project that was a copy someone made by hand",
   "problem": "A pricing flow is promoted from a design project to a production project by duplicating it in the interface. Three months later production runs a version with a fix that design does not have, and a change reviewed in design is deployed twice, differently.",
   "steps": [
    {"text": "Compare the two projects' recipe definitions, which is a diff, not an opinion.",
     "code": r'''# the definitions live in the project: recipe.json per recipe, plus the flow
# export both projects and diff them
# 14 files differ, including the currency conversion in prepare_orders''',
     "lang": "bash"},
    {"text": "Stop copying by hand and make the bundle the only path to production.",
     "code": r'''# design: export a bundle for the project version that was reviewed
curl -s -X POST "https://dss.example.com/public/api/v1/projects/PRICING/bundles/" \
  -H "Authorization: Bearer $DSS_API_KEY" -d '{"bundleId": "pricing-2026-12-28"}'
# production: import the bundle, then activate it as a new version''',
     "lang": "bash"},
    {"text": "Decide what lives in the project and what lives in the environment, because connection names and credentials differ and that is the usual reason people copy.",
     "code": r'''# the same recipe, two environments: the connection is resolved at build time
# design:      connection SNOWFLAKE_DEV
# production:  connection SNOWFLAKE_PROD
# a bundle carries the project, not the credentials''',
     "lang": "bash"},
    {"text": "Put a check in the scenario that records which bundle version is active, so the question has an answer.",
     "code": r'''-- the active bundle version per project, checked nightly
select project_key, bundle_id, activated_at
from dss_project_versions where active order by activated_at desc;''',
     "lang": "sql"},
    {"text": "Write the promotion path down where the team will read it, because the next person will copy a project if nobody says not to.",
     "code": r'''# README: design -> review -> bundle -> import to production -> activate
# never duplicate a project to promote it; the copy is how the two drift''',
     "lang": "bash"}],
   "final": "Two projects diffed into 14 real differences, a bundle as the only promotion path, and a nightly record of which version production is running."},
 ],
 "mistakes": [
  {"title": "Trusting the join recipe's default type",
   "wrong": r'''# a join recipe added to bring in cost, default settings, and shipped''',
   "right": r'''# set the join type explicitly, then assert the row count on both sides
select count(*) from orders o left join costs c on o.sku = c.sku;''',
   "why": "A join recipe that is an inner join drops every row without a match, and it does so without an error, without a warning, and with a plausible output. The count on the dashboard falls a few percent and everyone assumes the drop is real. You find it as a total that disagrees with a system of record, or as an anti join count that is not zero. Set the join type on purpose, and put the row count check on both sides of every join in the flow."},
  {"title": "Using a managed dataset as the source of truth",
   "wrong": r'''# the team edits the managed dataset in the flow, then other teams read it''',
   "right": r'''# the source of truth is a warehouse table; the flow reads it, and derived
# tables are rebuilt from it, so nothing has to be kept in sync by hand''',
   "why": "A managed dataset is bytes inside the platform, so it is a second copy of something that also exists somewhere else. The copy drifts the first time someone fixes a number in the source system, and then two teams have two answers and no way to tell which is current. You find it as a dataset whose row count nobody can trace. Keep sources of truth in the system that owns them, and treat anything managed inside the flow as derived and rebuildable."},
  {"title": "A code recipe that reads a file by absolute path",
   "wrong": r'''df = pd.read_csv("/home/analyst/data/orders_2026.csv")''',
   "right": r'''df = dataiku.Dataset("orders_raw").get_dataframe()''',
   "why": "A path outside the flow is invisible to the dependency graph, so the build order is wrong, the input is not versioned with the project, and the recipe fails the day the project is promoted to another environment. Worse, it often does not fail: it reads a stale file and produces a number that looks fine. You find it as a recipe whose inputs list does not include something it clearly uses. Declare every input and output as a dataset, and treat any other read as a bug."},
  {"title": "Scenario checks that warn instead of failing",
   "wrong": r'''# a check step in the scenario: "rows > 0", severity: warning''',
   "right": r'''# severity: stop the scenario, and notify a named person''',
   "why": "A warning in a scenario produces a line in a log that nobody reads, and the build continues, so the dashboard updates with a wrong number while the pipeline reports success. This is the most common way a platform like this produces a confident wrong answer. You find it as a check with a warning severity, or as an incident where the checks ran and the number was still wrong. Make the check stop the scenario, and make the notification reach a person rather than a channel."},
  {"title": "Believing the lab's score without reading the split",
   "wrong": r'''# the lab reports AUC 0.94 on a random 80/20 split, model deployed''',
   "right": r'''# a time aware split, no leak columns, and the score compared to a baseline rule''',
   "why": "The visual lab makes a split look like a setting and a score look like a result. On data with a time order, a random split trains on the future and reports a number the model cannot reproduce in production, and a column that is derived from the target does the same. You find it as a model whose production score is far below its test score. Check the split, drop anything that would not exist at scoring time, and always compare against the rule the business already uses."},
 ],
 "interview": [
  {"q": "What is a Dataiku project, in terms of the thing it actually computes?",
   "a": "A project is a directed acyclic graph of datasets and recipes. A dataset is a named table with a schema and a storage location behind a connection. A recipe reads one or more datasets and writes one, either through a visual definition or through code. The graph gives you three things for free: a build order, a definition of what must be recomputed when an input changes, and a trace from any dashboard number back to its source. The important consequence is that the flow is readable by someone who did not build it, which is the property that makes it different from a folder of notebooks."},
  {"q": "A dataset in the flow and a table in the warehouse: what is the difference and why does it matter?",
   "a": "A dataset is a handle. The connection behind it decides whether the bytes live in the warehouse, in object storage, or inside the platform as a managed copy. That decides who pays for storage, whether a build is a warehouse query or a copy, and whether anyone outside the tool can query the data. A managed copy is a second version of the truth and it drifts. So I keep sources of truth in the system that owns them, treat managed datasets as derived and rebuildable, and write the decision down per dataset."},
  {"q": "How do you review a visual recipe?",
   "a": "The same way I review SQL, because a visual recipe is a config file with a user interface. I read the join type, the keys, and the output grain. I check whether an inner join can drop rows and whether anything asserts the count on both sides. I check that the recipe's settings are in version control with the project, so a change is reviewable rather than clicked. And I look for the things the interface hides: a prepare recipe with fifteen steps where the order matters, a filter that encodes a business rule nobody wrote down, a group whose output grain is not stated anywhere."},
  {"q": "When is a code recipe the right choice, and what does it cost you?",
   "a": "A code recipe is right when the transformation is not expressible in the visual set, or when the logic already exists and rewriting it as a visual recipe would be worse. The cost is that the code escapes the guarantees: it can read a path outside the flow, write through a client somewhere invisible, and depend on a library version that differs between environments. So the rule is that its inputs and outputs are declared datasets, so the graph stays true, and that it is reviewed like code because it is code. A code recipe whose dependency list does not match what it actually touches is a bug in the flow."},
  {"q": "A nightly build has started finishing three hours late. How do you find the cause?",
   "a": "Read the job log per recipe rather than the total, because the total tells you nothing about where to look. That gives duration and rows per recipe, and usually one recipe is most of the growth. Then check its build mode: a full rebuild on the largest input is the common answer, and making it incremental on a partition key is the fix. Then verify the incremental logic actually is incremental, by comparing one partition against a forced full rebuild for the same period. And put the duration on a chart, so the next doubling is a decision rather than a surprise at 09:40."},
  {"q": "How do you stop a visual flow from producing a wrong number that nobody notices?",
   "a": "Checks that stop the scenario rather than warn, placed at the boundaries that matter: row count within a band of the same weekday last week, no duplicates on the declared grain, no nulls in the columns the dashboard groups by, and a reconciliation against the system of record. Plus the two structural checks that catch the failures a recipe makes silently: a row count comparison on both sides of every join, and an anti join count for the keys that do not match. A check that only writes a warning is the same as no check, and worse, because it looks like diligence."},
  {"q": "Someone trains a model in the visual lab and gets 0.94 AUC. What do you ask?",
   "a": "What was the split, and did it respect time. What columns were in the training data, and is any of them derived from the target or unavailable at scoring time. What metric is that, and is it the one the business cares about. What does the rule the business already uses score. And what does the model score on the month after the training window. The lab makes the score look like a result rather than a setting, so the job is to make the evaluation explicit enough that it can be reviewed, and then to reproduce it in a code recipe."},
  {"q": "How does a change get from a design project to production?",
   "a": "As a bundle, never as a copy. The reviewed version is exported as a bundle from the design project, imported into the production project, and activated as a new version. Connection names and credentials are resolved per environment, so the same recipe points at the dev warehouse in design and the production warehouse in production without being edited. Then the scenario records which bundle version is active, so the question of what is running has an answer. Hand copying a project is how two environments drift, and it always starts because someone needed a connection name changed."},
  {"q": "Where does this kind of platform cost more than it saves?",
   "a": "Three places. When the work is mostly code and the team already reviews code in git, the visual layer sits between the engineer and the thing they need to change. When the pipelines grow to hundreds of interdependent jobs, a scheduler built for jobs is a better fit than a graph built for datasets. And in storage, because every managed dataset is a copy, and copies multiply quietly. The honest test is whether a non engineer needs to run and read the flow. If yes, the interface is the product. If no, it is overhead you are paying for by the seat."},
  {"q": "Design the flow for a weekly margin report that four teams will read.",
   "a": "Sources as warehouse datasets, read not copied: orders, costs, and the finance ledger. A conform step that fixes currency and types, with the grain stated as one row per order line. A join to the cost dimension deduplicated to one row per sku and week, with the join type explicit and the unmatched count checked. An aggregate to one row per week and product, which is the grain the meeting uses. A reconciliation against the ledger as a scenario check that fails rather than warns. A dashboard on the final dataset only, so nobody reads an intermediate. And a freshness promise on the last dataset, with the check that enforces it, because the report is only useful on Monday morning."},
 ],
 "practice": [
  {"task": "Rebuild a spreadsheet report as a flow: three sources, a join, an aggregate, and a reconciliation check that fails the build.",
   "good": "Sources read from the systems that own them rather than copied into the project. A stated grain at each step, written beside the recipe. An explicit join type with the unmatched row count checked. A reconciliation against the ledger, wired as a check step that stops the scenario. And a one page README that says which dataset is the source of truth and what freshness the report promises."},
  {"task": "Take a flow whose nightly build has grown past its window and make it fit again, with evidence that the numbers did not change.",
   "good": "A per recipe duration table from the job log, naming the one recipe that dominates. Its build mode changed from full to incremental on a partition key, with the partition key stated. A comparison of one partition against a forced full rebuild, showing the same row count and sum. And the before and after duration recorded, so the next person knows what the current cost is."},
  {"task": "Evaluate a model properly in the lab: find a leak, replace the random split with a time aware one, and compare against the business's existing rule.",
   "good": "The leak named and dropped, with why it would not exist at scoring time. A time aware split with the cut date stated. The honest score beside the lab's score, and the gap explained. The baseline rule scored on the same test rows. And the evaluation reproduced in a code recipe, so it can be reviewed and re-run rather than remembered."},
 ],
 "next": [
  ["Dataiku documentation: the flow, datasets and recipes", "https://doc.dataiku.com/dss/latest/flow/index.html"],
  ["Dataiku documentation: scenarios, triggers and steps", "https://doc.dataiku.com/dss/latest/scenarios/index.html"],
  ["Dataiku developer guide: the Python API", "https://developer.dataiku.com/latest/api-reference/python/index.html"],
  ["Dataiku documentation: bundles and project deployment", "https://doc.dataiku.com/dss/latest/deployment/index.html"],
 ],
}
COMPANY = [{
 "title": "A pricing team's margin flow, from spreadsheet to scheduled build",
 "context": "A subscription business with about 40,000 orders a month prices by product and region. The margin report was a spreadsheet fed by three exports, maintained by one analyst, and it took two days a month. The team moved it to a flow so the report could run every Monday without her, and so a second person could read how the numbers were built.",
 "flow": [
  {"step": "Sources stay in the warehouse and are read, not copied, so there is one version of each number",
   "code": r'''# orders and costs are warehouse datasets; the flow points at them
orders = dataiku.Dataset("SALES.PUBLIC.ORDERS").get_dataframe()
costs = dataiku.Dataset("FINANCE.PUBLIC.COST_WEEKLY").get_dataframe()''',
   "lang": "python"},
  {"step": "The cost dimension is deduplicated to one row per sku and week before the join, and the grain is written beside the recipe",
   "code": r'''costs = (costs.sort_values("loaded_at")
              .drop_duplicates(["sku", "week"], keep="last"))
# grain: one row per (sku, week). the join below depends on it.''',
   "lang": "python"},
  {"step": "The join is explicit, and the unmatched rows are counted and checked rather than assumed away",
   "code": r'''joined = orders.merge(costs, on=["sku", "week"], how="left", indicator=True)
unmatched = (joined._merge == "left_only").sum()
assert unmatched < 0.01 * len(orders), f"{unmatched} orders without a cost row"''',
   "lang": "python"},
  {"step": "The aggregate produces the grain the meeting uses, one row per week and product, and nothing else reads the intermediate",
   "code": r'''weekly = (joined.groupby(["week", "product"], as_index=False)
                .agg(revenue=("amount", "sum"), cost=("cost", "sum")))
weekly["margin"] = weekly.revenue - weekly.cost
dataiku.Dataset("pricing_weekly_margin").write_with_schema(weekly)''',
   "lang": "python"},
  {"step": "A reconciliation against the ledger runs as a check in the weekly scenario and stops it when the gap is over half a percent",
   "code": r'''-- check step: fails the scenario, does not warn
select abs(m.rev - l.rev) / l.rev as gap
from (select sum(revenue) rev from pricing_weekly_margin where week = '{{week}}') m,
     (select sum(amount)  rev from finance.ledger       where week = '{{week}}') l;''',
   "lang": "sql"},
 ],
 "failures": [
  {"what": "The first automated run showed revenue 8 percent above the spreadsheet, and the team assumed the flow was wrong",
   "why": "The spreadsheet had been deduplicating cost rows with a lookup that kept the first match, and the new join multiplied orders by the two cost rows that a new market's price list had introduced. Both versions were internally consistent, so the disagreement looked like a bug in the new one.",
   "fix": "The cost dimension was deduplicated to one row per sku and week before the join, with the grain written in the recipe's description, and a check that fails the build when the grain breaks. The numbers then matched the ledger to within 0.2 percent, and the spreadsheet's 8 percent gap turned out to be the error."},
  {"what": "The Monday report was stale for two weeks after a warehouse change, and the scenario reported success",
   "why": "A column type changed upstream, the join recipe kept running because the implicit cast still matched some rows, and the output was a partial table. The scenario's only check was that the build completed, which it did.",
   "fix": "A row count check against the same weekday last week, a null check on the columns the report groups by, and a freshness check on the final dataset, all set to stop the scenario and notify a named person rather than a channel."},
 ],
 "question": "Which of these checks would you drop first if the team complained about noise, and what would you do instead of dropping it?",
}, {
 "title": "A churn model built in the lab, and the evaluation that had to be rebuilt",
 "context": "A subscription company wants to prioritise retention offers. A marketing analyst builds a churn model in the visual lab, gets an AUC of 0.94, and the team plans a campaign around the top decile. The model is rebuilt properly before it reaches a customer.",
 "flow": [
  {"step": "Start from the dataset the business will actually have at scoring time, which excludes anything written after a cancellation",
   "code": r'''# columns: customer_id, tenure_days, plan, tickets_30d, mrr, cancelled_at, churned
df = df.drop(columns=["customer_id", "cancelled_at"])   # cancelled_at is the answer''',
   "lang": "python"},
  {"step": "Replace the random split with a time aware one, because the campaign scores future customers, not random ones",
   "code": r'''cut = df.signup_week.quantile(0.8)
train, test = df[df.signup_week <= cut], df[df.signup_week > cut]
# the lab's random split put December customers in train and June in test''',
   "lang": "python"},
  {"step": "Score the honest split, and compare against the rule marketing already uses",
   "code": r'''print(auc(train))    # 0.94  (random split, leaky)
print(auc(test))     # 0.71  (time split, no leak)
# baseline rule: 3+ tickets in 30 days -> precision 0.31, recall 0.44''',
   "lang": "python"},
  {"step": "Turn the score into the thing the campaign uses: how many of the top decile actually churn",
   "code": r'''top = test.nlargest(int(0.1 * len(test)), "churn_score")
print(top.churned.mean())     # 0.38, against a base rate of 0.09''',
   "lang": "python"},
  {"step": "Put the evaluation in the scenario, on data the model has never seen, so a regression is caught before a campaign runs",
   "code": r'''-- monthly check: the deployed model's AUC on last month's outcomes
select model_version, auc, scored_rows from model_eval
where eval_month = date_trunc('month', current_date - 30);''',
   "lang": "sql"},
 ],
 "failures": [
  {"what": "The first model scored 0.94 in the lab and 0.61 in production, and the campaign would have targeted the wrong customers",
   "why": "Two problems compounded. The training set included cancelled_at, which is the target written down as a date, and the lab's default random split trained on customers from later months than the test set, so the model had seen the future.",
   "fix": "The leak column was dropped, the split became time aware, and the score fell to 0.71, which was still better than the existing rule and honest. The evaluation was moved into a code recipe so it could be reviewed, and a monthly check compares the deployed model's AUC on realised outcomes."},
  {"what": "The top decile of scores was 38 percent churners, and marketing had planned for 90 percent",
   "why": "The plan was built from the lab's AUC, which measures ranking across the whole population, not the precision of the top decile that the campaign actually acts on. Nobody had translated the metric into the number the offer budget depended on.",
   "fix": "The evaluation now reports precision and recall at the decision threshold, plus the lift over the base rate, so the campaign plan is built from the number it will experience."},
 ],
 "question": "If the model beats the rule but only in the top decile, how would you decide whether to replace the rule or run both?",
}]
PROJECTS = [
 {"title": "A spreadsheet report rebuilt as a flow",
  "brief": "Take a report you maintain in a spreadsheet and rebuild it in a flow: sources read from where they live, an explicit join, an aggregate at the grain the meeting uses, and a reconciliation that fails the build.",
  "time": "A weekend, about eight hours.",
  "stack": "Dataiku or any flow based tool, a warehouse or a local database, a sample dataset.",
  "steps": [
   {"text": "Write down the grain at every step before building anything, because the grain is what the report actually is.",
    "code": r'''# orders:        one row per order line
# cost_weekly:   one row per (sku, week)   <- the dimension must be at this grain
# margin_weekly: one row per (week, product)''',
    "lang": "bash"},
   {"text": "Read the sources where they live, and make the flow's inputs the only way data enters.",
    "code": r'''orders = dataiku.Dataset("SALES.PUBLIC.ORDERS").get_dataframe()
costs  = dataiku.Dataset("FINANCE.PUBLIC.COST_WEEKLY").get_dataframe()''',
    "lang": "python"},
   {"text": "Deduplicate the dimension to its declared grain before the join, and assert the join did not lose rows.",
    "code": r'''costs = costs.sort_values("loaded_at").drop_duplicates(["sku","week"], keep="last")
j = orders.merge(costs, on=["sku","week"], how="left", indicator=True)
assert (j._merge == "left_only").mean() < 0.01''',
    "lang": "python"},
   {"text": "Aggregate to the meeting's grain, and publish only that dataset to the dashboard.",
    "code": r'''weekly = j.groupby(["week","product"], as_index=False).agg(
    revenue=("amount","sum"), cost=("cost","sum"))
weekly["margin"] = weekly.revenue - weekly.cost
dataiku.Dataset("pricing_weekly_margin").write_with_schema(weekly)''',
    "lang": "python"},
   {"text": "Add the reconciliation as a check that stops the run, and prove it by breaking the input on purpose.",
    "code": r'''-- gap against the ledger, per week; the scenario stops above 0.5 percent
select week, abs(m.rev - l.rev) / l.rev as gap
from margin_by_week m join ledger_by_week l using (week)
where gap > 0.005;''',
    "lang": "sql"},
  ],
  "done": ["A flow with sources read, not copied", "A stated grain at every step", "An explicit join with a row count check",
           "One published dataset for the dashboard", "A reconciliation that fails the scenario", "A README with the freshness promise"],
  "learn": "That the hard part of replacing a spreadsheet is not the transformation, it is finding the grain and the reconciliation that made the spreadsheet's numbers believable."},
 {"title": "Make a slow nightly build fit its window",
  "brief": "Take a flow whose build has grown past its window, find the recipe that dominates, make it incremental without changing a number, and record the before and after.",
  "time": "An evening.",
  "stack": "Dataiku or a comparable flow tool, a job history, a warehouse with partitioned tables.",
  "steps": [
   {"text": "Get the per recipe duration from the job history, which is the only place the answer is.",
    "code": r'''# recipe -> duration, rows: from the build job's log
# prepare_orders 04:10 41M, orders_typed 01:52 41M, weekly_margin 01:05 41M''',
    "lang": "bash"},
   {"text": "Find the build mode of the dominant recipe, because a full rebuild on the biggest input is the usual cause.",
    "code": r'''# prepare_orders: full rebuild  <- change this to partition incremental
# partition key: week; output partitioned by week as well''',
    "lang": "bash"},
   {"text": "Verify the incremental logic by comparing one partition against a forced full rebuild.",
    "code": r'''select count(*), sum(amount) from pricing_weekly_margin where week = '2026-12-21';
-- then force a full rebuild for that week and run the same query
-- identical numbers, or the incremental logic is wrong''',
    "lang": "sql"},
   {"text": "Record the new duration and the rows processed per night, so the next growth is visible.",
    "code": r'''# before: 07:07 total, 41M rows per night
# after:  03:40 total, 1.2M rows per night''',
    "lang": "bash"},
  ],
  "done": ["A per recipe duration table", "The dominant recipe identified", "An incremental build mode with the partition key stated",
           "A partition verified against a full rebuild", "Before and after timings recorded"],
  "learn": "That build modes are a correctness decision as much as a performance one: an incremental build over logic that is not incremental keeps stale rows and looks faster."},
 {"title": "Evaluate a model the way production will",
  "brief": "Take a model built with default settings, find its leak, replace the split, and report the number the business will actually experience.",
  "time": "A weekend.",
  "stack": "Dataiku's lab or plain scikit-learn, a dataset with a time order, a baseline rule.",
  "steps": [
   {"text": "List every column and mark the ones that would not exist at scoring time.",
    "code": r'''# drop: ids, and anything written after the outcome (cancelled_at, refund_date)
X = df.drop(columns=["customer_id", "cancelled_at", "churned"])''',
    "lang": "python"},
   {"text": "Replace the random split with a time aware one, and state the cut date.",
    "code": r'''cut = df.signup_week.quantile(0.8)
train, test = df[df.signup_week <= cut], df[df.signup_week > cut]''',
    "lang": "python"},
   {"text": "Report precision and recall at the threshold the business acts on, not just the ranking metric.",
    "code": r'''top = test.nlargest(int(0.1 * len(test)), "score")
print(top.churned.mean(), test.churned.mean())    # 0.38 vs 0.09 base rate''',
    "lang": "python"},
   {"text": "Score the rule the business already uses on the same rows, and put the two numbers side by side.",
    "code": r'''print(eval_rule(test, tickets_30d_ge_3))   # precision 0.31, recall 0.44
print(eval_model(test))                    # precision 0.38, recall 0.51''',
    "lang": "python"},
   {"text": "Put the evaluation into the flow as a monthly check on realised outcomes.",
    "code": r'''select model_version, auc, precision_top_decile from model_eval
where eval_month = date_trunc('month', current_date - 30);''',
    "lang": "sql"},
  ],
  "done": ["A leak list with a reason per column", "A time aware split with the cut date", "Precision and recall at the decision threshold",
           "The baseline rule scored on the same rows", "A monthly evaluation check in the flow"],
  "learn": "That a score is a property of an evaluation, not of a model, and that the number to report is the one the decision will experience."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "practical", "debugging",
 "debugging", "practical", "practical", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "The flow: datasets, recipes and a graph you can read": {
  "svg": chain([
   {"t": "Source systems", "s": "the warehouse, an API, a file that finance sends", "f": "fails here: the source is copied into a managed dataset and the copy drifts"},
   {"t": "Source datasets", "s": "handles that point at storage through a connection", "f": "fails here: a connection name is hard coded, so the flow only runs in design"},
   {"t": "Conform recipe", "s": "types, currency, keys, at a stated grain", "f": "fails here: the grain is implicit and the next join multiplies rows"},
   {"t": "Join and aggregate", "s": "the business keys and the grain the decision uses", "f": "fails here: an inner join drops unmatched rows with no error"},
   {"t": "Published dataset", "s": "the one table a dashboard or a model reads", "f": "fails here: consumers read an intermediate dataset nobody promised"},
   {"t": "Build and checks", "s": "a scenario that builds, checks and stops on failure", "f": "fails here: checks set to warn, so the build reports success on a wrong number"},
  ]),
  "caption": "Six stages of a flow, and the failure each arrow is supposed to prevent.",
  "steps": steps(
   ("Source systems", "own the data, which is why the flow should read them rather than keep a copy", "a warehouse table, an API, or a file with an owner", "copying a source into a managed dataset makes a second version of the truth, and the first time someone corrects the source, two teams have two answers"),
   ("Source datasets", "make the input a named, versioned part of the project instead of a path in someone's home directory", "a dataset with a schema and a connection", "a connection name typed into a recipe means the project runs in one environment only, and the promotion to production becomes a hand edit"),
   ("Conform recipe", "fixes types, currency and keys, and states the grain everything downstream depends on", "one clean dataset per entity, with the grain written beside it", "an unstated grain is the single most expensive omission: the next join silently multiplies rows and every number above it is wrong and plausible"),
   ("Join and aggregate", "adds the dimensions and reduces to the grain the decision uses", "a table with an explicit join type and a checked unmatched count", "an inner join that drops a new market's orders produces a total that is 8 percent low with no error, no warning, and a green build"),
   ("Published dataset", "is the one table consumers are allowed to read, with a freshness promise attached", "a dataset named for the decision it serves", "when several datasets are readable, someone builds a dashboard on an intermediate, and that intermediate changes shape without notice"),
   ("Build and checks", "turn the promise into an automated build that stops when the data is wrong", "a scenario with checks that fail, and a notification to a person", "a check with warning severity logs a line and lets the build finish, so the dashboard updates with a wrong number and the pipeline reports success"),
  ),
 },
 "Code recipes: SQL, Python and R inside the same flow": {
  "svg": chain([
   {"t": "Declared inputs", "s": "the datasets the recipe reads, named in the flow", "f": "fails here: the code reads a path or a client instead, so the arrow is a lie"},
   {"t": "Transform", "s": "the logic the visual recipes cannot express", "f": "fails here: fifteen undocumented steps that only work in one order"},
   {"t": "Write output", "s": "a declared dataset, with a schema", "f": "fails here: the output schema drifts and consumers break silently"},
   {"t": "Review", "s": "a diff of the code, like any other change", "f": "fails here: nobody reviews it because it lives inside a visual tool"},
   {"t": "Run in both environments", "s": "the same recipe against dev and production connections", "f": "fails here: a hard coded path works in design and fails in production, or reads stale data"},
  ]),
  "caption": "A code recipe keeps the flow honest only if all five of these hold.",
  "steps": steps(
   ("Declared inputs", "make the dependency visible to the graph, so build order and rebuilds are correct", "the dataset names in the recipe's input list", "a pandas read of an absolute path is invisible to the graph, so the build order is wrong and the project cannot be promoted"),
   ("Transform", "does the work the visual set cannot express, which is the reason the recipe exists", "the transformation itself, in SQL, Python or R", "a long sequence of steps whose order matters and is documented nowhere becomes the step nobody dares change"),
   ("Write output", "produces a declared dataset so downstream recipes and consumers have a stable contract", "a dataset with a schema and a grain", "a write through a client to a table outside the flow means the output is not in the graph, and its freshness is unmanaged"),
   ("Review", "catches the errors that a visual tool would not let you make, which is the point of code review", "a reviewed change with a named reviewer", "code inside a visual tool often skips review entirely, so a code recipe becomes the least reviewed part of the project"),
   ("Run in both environments", "proves the recipe works where it will actually run", "the same recipe against dev and production connections", "a hard coded path or a dev connection works in design and reads stale or wrong data in production, and nothing fails"),
  ),
 },
}}

VIDEOS = {
 "The flow: datasets, recipes and a graph you can read": {
  "id": "Gqt72RkqMU4", "title": "Dataiku Complete Tutorial 2024: Master Data Science from Beginner to Advanced with All Recipes",
  "channel": "Analytics Hub", "length": "2:07:17", "views": "8,560",
  "why": "The longest walkthrough here of the platform itself: building datasets, adding recipes and following the flow from source to output. Two hours, so treat it as a reference you dip into for the part you are building, not something to watch end to end.",
 },
 "Datasets and connections: what is stored, what is only pointed at": {
  "id": "gp8QeJJ4KuE", "title": "Get started with Dataiku | From data to machine learning predictions in 10 minutes",
  "channel": "Jose RazGuzman", "length": "10:24", "views": "76,953",
  "why": "A ten minute start from connecting a data source to a first prediction, which is the fastest way to see what a dataset handle and a connection mean in practice. The most watched video on this list, and the right first watch if the platform is new to you.",
 },
 "Visual recipes: the transformation vocabulary": {
  "id": "3QksBYfiGM0", "title": "Master Data Preparation with Dataiku | Comprehensive Recipe Guide",
  "channel": "Analytics Hub", "length": "17:48", "views": "3,388",
  "why": "Goes through the preparation recipes one at a time with the settings on screen, which is exactly the vocabulary this concept is about. A small channel, and the clearest single pass over the recipe set that I found.",
 },
 "Code recipes: SQL, Python and R inside the same flow": {
  "id": "GJA_PAnqGY8", "title": "Solving Real-World Data Analysis Tasks with Python Pandas & Dataiku DSS (Movie Analysis)",
  "channel": "Recall by Dataiku", "length": "58:15", "views": "18,506",
  "why": "Pandas code working inside a flow on a real analysis, which is the case this concept is about: code that has to stay part of the graph rather than escape it. Long, and the pacing is a live analysis rather than a lesson.",
 },
 "Builds: what recomputes, and what that costs": {
  "id": "5_--My-B7Uw", "title": "Dataiku 3-Minute Demo",
  "channel": "Dataiku", "length": "3:28", "views": "36,611",
  "why": "The vendor's own three minute demo, which shows a flow being built and run in the interface. Short enough to watch before reading the build settings in the documentation, and useful for seeing what a build looks like rather than what it costs.",
 },
 "The visual ML lab: training a model without leaving the flow": {
  "id": "HkQhG9HUD94", "title": "Building My First Model: Jumping into Predictive Analytics With Visual Auto ML",
  "channel": "Dataiku", "length": "23:15", "views": "1,820",
  "why": "The lab walked through from an empty analysis to a trained model, which is the part of the platform most likely to produce a number nobody can explain. Watch it with the split and the metric in mind, since the defaults are the whole story.",
 },
 "Scenarios: scheduled builds, checks and bundles to another environment": {
  "id": "N7_C-n2E1Qo", "title": "Deploying & Monitoring & Replicating AI With Dataiku",
  "channel": "Dataiku", "length": "35:41", "views": "301",
  "why": "The only video I found that covers deployment and monitoring as an operational story rather than a feature tour, which is what this concept is about. Three hundred views, so it is effectively unpublished; the automation and promotion content is why it is here.",
 },
 "Governance, cost, and when Dataiku is the wrong tool": {
  "id": "W7JJ39oSI_4", "title": "Introduction to Dataiku Solutions",
  "channel": "Dataiku", "length": "25:09", "views": "3,541",
  "why": "The vendor's own framing of what the platform is for, which is the thing to read critically when deciding whether it fits a team. Useful as the claim to test against your own constraints on code review, cost and scale.",
 },
}
