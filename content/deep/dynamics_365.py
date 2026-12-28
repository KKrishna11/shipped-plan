# -*- coding: utf-8 -*-
"""Deep page: Dynamics 365."""

PAGE = {
    'title': 'Dynamics 365',
    'standfirst': "Dynamics 365 is Microsoft's set of business applications that share one data platform. Sales, Customer Service, Field Service and the finance apps are separate products, but they store their data in Dataverse and extend through the same Power Platform tools. Understanding that shared platform is what makes the products predictable, because almost every hard question about a Dynamics implementation is a platform question.",
    'what': {
     'plain': 'Each Dynamics 365 app is a model-driven application built on Dataverse, which is a database with a metadata layer: tables, columns, relationships and forms are all defined as metadata, and the app renders from that metadata rather than from hand-written screens. Configuration and customisation are packaged into solutions, which move between environments. Automation runs through Power Automate flows, business rules and plug-ins. Security is role-based over a hierarchy of business units. Because everything is metadata, changes are made by configuration rather than by code, and that is both the appeal and the source of most of its problems.',
     'picture': 'A sales team wants a custom field on the opportunity and an approval when a discount passes a threshold. In Dynamics the field is a column added to a table in a solution, the approval is a Power Automate flow triggered on the record update, and the security is a field-level profile so only managers see the margin column. Nothing is deployed as a code change to the product itself, which is why the same request that would take a sprint in a bespoke app takes an afternoon here, and why an unmanaged mess of customisations can accumulate just as fast.',
     'aside': 'The mental model: the product is a set of opinions about a business process, and Dataverse is the database underneath with a metadata layer on top. Everything you can change, you change as metadata, in a solution, in an environment.',
    },
    'why': {
     'problem': "Buying a CRM or an ERP means adopting someone else's data model. The value is that the model is already built, tested and integrated with the rest of the suite; the risk is that your process does not fit it, and the gap gets filled with customisations that are hard to move between environments and hard to upgrade. Dynamics is worth understanding as a platform because the difference between a healthy implementation and a swamp is mostly discipline about solutions, environments and what belongs in code.",
     'before': 'The predecessor products were separate server installations with their own databases and their own extension models, and integrations between them were bespoke projects. The move to a shared Dataverse and a common Power Platform toolchain changed the question from how do we integrate these systems to what belongs in the shared data model, which is a smaller and more tractable question.',
     'aside': 'In an interview, the questions are about the platform: solutions, environments, security roles, and when to write a plug-in instead of a flow. The product features you can look up; the platform rules are what people get wrong.',
    },
    'concepts': [
     {
      'name': 'The app model: Sales, Customer Service, Finance',
      'body': 'Dynamics 365 is one platform with several first-party apps on top of it, and the apps are process models over the same data rather than separate products. Sales is the pipeline: lead, opportunity, quote, order, invoice. Customer Service is the case: an incident, an entitlement, a queue, a knowledge article, a resolution. Finance and Supply Chain is the ledger and the warehouse, with its own data model and its own posting rules. The thing to understand as a developer is that the platform underneath, Dataverse, the security model, the plugin pipeline and the ALM story, is the same for all of them, so a skill learned in one app transfers. The thing to understand as an architect is that the apps encode opinions about process, and bending one to a process it was not built for is more expensive than it looks: the sales pipeline assumes an opportunity is won before an order exists, and a business that quotes and bills in one step will fight that assumption in every screen.',
      'code': '''# the same platform, different process models
# Sales:            lead -> opportunity -> quote -> order -> invoice
# Customer Service: case -> entitlement -> queue -> knowledge -> resolution
# Field Service:    work order -> booking -> resource -> invoice
#
# what is shared underneath all three:
#   Dataverse tables, the security model (business units, roles, teams),
#   the plugin pipeline, Power Automate, and the solution/ALM model.
#
# what differs: the entities and the state machine each app imposes.
# bending an app's state machine is the expensive kind of customisation:
#   a sales process that skips the opportunity fights the product in every screen.

# the query that shows whether the process is being followed or worked around
# (Web API, OData):
#   GET /api/data/v9.2/opportunities?$select=statecode,statuscode&$filter=createdon gt 2026-01-01
#   a large share of opportunities at statecode 1 (won) with no quote is a workaround.''',
      'lang': 'text',
     },
     {
      'name': 'Dataverse: tables, columns and relationships',
      'body': 'Dataverse is the data platform under every Dynamics app: tables (formerly entities), columns (attributes), and relationships with a defined behaviour. Three column types decide most of the design. A choice column is an option set, which is cheap to filter and report on and expensive to change once data exists. A lookup is a relationship to another table, and its behaviour, parental, referential or custom, decides what happens on delete and whether the child can be reassigned. And a calculated or rollup column computes at read time or on a schedule, which is convenient and is also a source of surprises when a rollup has not refreshed. Two platform habits matter more than the schema. Every table has an alternate key option, and a natural key such as an order number is worth declaring, because it makes an integration idempotent instead of matching on a GUID. And the audit and change-tracking settings are per table and per column, so turning them on later does not recover the history you wanted.',
      'code': '''# a table and its key columns, as the metadata a solution carries
# (the same definitions appear in the maker portal, in the Web API, and in a solution export)
#
# table: contoso_order
#   contoso_ordernumber    text, required, alternate key  -> makes integrations idempotent
#   contoso_customerid     lookup -> account, required, parental (cascade delete)
#   contoso_status         choice: draft | confirmed | shipped | cancelled
#   contoso_total          currency, rollup over contoso_orderline
#   contoso_confirmedon    datetime, behaviour: user local
#
# the alternate key is the part people skip, and then match on a GUID:
#   POST /api/data/v9.2/contoso_orders
#   { "contoso_ordernumber": "SO-4471", "contoso_customerid@odata.bind": "/accounts(<guid>)" }
#   a retry with the same alternate key returns 412/duplicate instead of a second order.
#
# change tracking, which an incremental integration needs:
#   table setting: change tracking enabled
#   then: GET /api/data/v9.2/contoso_orders with the delta token header from the last run
#   enabling it later does not recreate history: it starts tracking from that moment.''',
      'lang': 'text',
     },
     {
      'name': 'Solutions and managed vs unmanaged',
      'body': "A solution is the unit of deployment in Dynamics: a container of tables, forms, views, workflows, plugins, security roles and app definitions that moves between environments as one thing. The distinction that matters is managed against unmanaged. An unmanaged solution is editable in the target environment and is what a development environment holds; a managed solution is locked, cannot be edited, and is what a test or production environment should receive, because it makes the deployed state the truth rather than something a maker can change by hand. Three practical rules. Every customisation belongs to a solution, because an unsolutioned change is invisible to the pipeline and lost on the next import. Solutions should be small and layered, a base solution plus one per feature, rather than one monolith that every team has to merge into. And a managed solution's deletion is a real uninstall, which removes the components, so the data model has to be designed with the knowledge that a rollback is not a file restore.",
      'code': r'''#!/bin/sh
# build a managed solution and import it into a test environment
set -eu

# export from dev as managed, with the version bumped
pac solution export \
  --path ./out/ContosoOrders_1_4_0_0_managed.zip \
  --name ContosoOrders \
  --managed \
  --environment https://dev.crm4.dynamics.com

# import into test; the import is the deploy
pac solution import \
  --path ./out/ContosoOrders_1_4_0_0_managed.zip \
  --environment https://test.crm4.dynamics.com \
  --publish-changes \
  --force-overwrite

# the rules that make this repeatable:
#   - every component lives in a solution, or the pipeline cannot see it
#   - dev holds unmanaged, test and prod receive managed
#   - the version is bumped per release, because the import compares versions
#   - deleting a managed solution uninstalls its components: a rollback is a
#     previous managed version, not a file restore''',
      'lang': 'bash',
     },
     {
      'name': 'Power Platform: Power Apps and Power Automate',
      'body': "Power Apps and Power Automate are how most Dynamics work is actually delivered, and the important thing for a developer is the boundary: they are declarative, they are owned by makers, and they run outside your plugin pipeline, so the same business rule can end up implemented three times. A canvas app is a custom UI over connectors, a model-driven app is a form and view composition over Dataverse that inherits the security model, and a flow is a trigger plus actions that can run on a record change, a schedule or an HTTP call. Three rules keep this from becoming unmaintainable. Business logic that must hold regardless of the client belongs in a plugin or a business rule on the table, not in a flow that only one app triggers. Flows that change data must be idempotent, because a retry is a second run and the trigger can fire twice. And every flow belongs to a solution, with its connections in an environment variable, or a deployment will point production at a developer's mailbox.",
      'code': '''# a flow as a solution component: trigger, guard, action, with connections parameterised
# (the JSON below is the shape the Power Automate definition takes inside a solution)
{
  "definition": {
    "triggers": {
      "When_a_row_is_added_modified_or_deleted": {
        "type": "OpenApiConnectionWebhook",
        "inputs": {
          "parameters": {
            "subscriptionRequest/message": 3,                 // 3 = update
            "subscriptionRequest/entityname": "contoso_order",
            "subscriptionRequest/scope": 4,                   // 4 = business unit
            "subscriptionRequest/filteringattributes": "contoso_status"
          }
        }
      }
    },
    "actions": {
      "Guard_on_status": {
        "type": "If",
        "expression": {
          "and": [{ "equals": ["@triggerOutputs()?['body/contoso_status']", 2] }]
        },
        "actions": {
          "Send_confirmation": {
            "type": "OpenApiConnection",
            "inputs": {
              "host": {
                "connectionName": "shared_office365",
                "operationId": "SendEmailV2"
              },
              "parameters": { "emailMessage/To": "@triggerOutputs()?['body/contoso_email']" }
            }
          }
        }
      }
    }
  }
}

# the boundary that keeps this maintainable: a rule that must hold for every client
# belongs in a plugin or a table business rule, not in a flow one app happens to trigger.''',
      'lang': 'json',
     },
     {
      'name': 'Security roles, business units and the org model',
      'body': "Dynamics security is a matrix, and interviews probe whether you know which axis does what. A business unit is a container of users and records, and the hierarchy of business units decides visibility across the organisation. A security role is a set of privileges with an access level per privilege: user, business unit, parent-child business unit, or organisation. A team is a group of users that can own records, which is how a case queue or a shared territory works. The two things that go wrong most often. Access is the union of roles, so adding a second role can only add permissions, never remove them, which is why a user with an unexpected ability usually has a role nobody remembered to remove. And record ownership is the other half: a role grants the level, and the record's owner decides whether it is in scope, so a process that reassigns records between business units silently changes who can see them. Field-level security is separate again and applies per column, with a profile and a team.",
      'code': '''# the matrix, read as: privilege x access level, unioned across roles
#
#   access level:  1 = user (own)   2 = business unit   3 = parent:child BU   4 = organisation
#
# role: Contoso Order Clerk
#   contoso_order     Read 2, Write 2, Append 2, AppendTo 2      (records in their BU)
#   contoso_orderline Read 4                                     (all lines, needed for rollups)
#   account           Read 2, Write 2
#   contoso_order     Delete 0                                   (no delete, ever)
#
# the two failure modes to check first:
#   1. access is the UNION of all roles: a second role can only add permissions
#      -> a user who can delete usually has a role nobody remembered to remove
#   2. the role grants the level; the record's owner decides scope
#      -> reassigning records between business units changes who can see them
#
# field-level security is separate: a column profile plus a team, per column.
#   contoso_creditlimit: secured column, profile "Credit Reviewer" can update''',
      'lang': 'text',
     },
     {
      'name': 'Plugins, custom APIs and the event pipeline',
      'body': 'The plugin pipeline is how server-side logic runs on a Dataverse operation, and its stages are the part worth knowing: pre-validation before the transaction, pre-operation inside it before the write, post-operation inside it after the write, and post-operation outside the transaction asynchronously. Choosing the stage is choosing the guarantees. A pre-operation plugin can change the record before it is saved and shares the transaction, so a throw rolls the whole operation back. A post-operation synchronous plugin still shares the transaction, which means its failure undoes the save, and that is the classic production incident: a plugin that calls an external API inside the transaction holds the lock for the duration of the call. The rule that follows: external calls go in an asynchronous post-operation step or a queue, and anything synchronous stays fast and local. Plugins are registered on a step with a filtering attribute, so they fire only when the field they care about changed, which is the difference between a fast system and a slow one.',
      'code': '''// a pre-operation plugin: validate and change the record inside the transaction
using System;
using Microsoft.Xrm.Sdk;

public class ValidateOrder : IPlugin
{
    public void Execute(IServiceProvider provider)
    {
        var context = (IPluginExecutionContext)provider.GetService(typeof(IPluginExecutionContext));
        var serviceFactory = (IOrganizationServiceFactory)provider.GetService(typeof(IOrganizationServiceFactory));
        var service = serviceFactory.CreateOrganizationService(context.UserId);

        if (!context.InputParameters.Contains("Target")) return;
        var order = (Entity)context.InputParameters["Target"];

        // pre-operation: the record has not been written yet, and we are in the transaction
        if (order.GetAttributeValue<Money>("contoso_total")?.Value <= 0)
        {
            throw new InvalidPluginExecutionException("The order total must be greater than zero.");
        }

        order["contoso_confirmedon"] = DateTime.UtcNow;
    }
}

// registration, which decides when it runs at all:
//   message: Update   entity: contoso_order
//   stage:   PreOperation (20)      mode: Synchronous
//   filtering attributes: contoso_total
//
// and the rule that prevents the classic incident: never call an external API in a
// synchronous post-operation step, because it holds the transaction open for the
// duration of the call. use an asynchronous step or a queue.''',
      'lang': 'csharp',
     },
     {
      'name': 'Integrations: virtual tables, dual-write and the API',
      'body': 'Three integration styles and they solve different problems. The Web API is OData over HTTPS, which is what an external service uses: batched requests, change tracking for deltas, and throttling that has to be respected. A virtual table projects an external data source as if it were a Dataverse table, so a model-driven app can show it and a lookup can point at it, which is right for a system of record you must not copy. Dual-write keeps Dataverse and a finance and operations app in sync in near real time, with a mapping per table and a defined conflict behaviour, which is right when both sides must be writable and both must agree. The decision is about ownership: if one system owns the data, integrate with the API or a virtual table; if both must write, dual-write, and accept that you now own a conflict policy. The failure mode in every style is the same: an integration that retries a create without an alternate key, and a duplicate that nobody notices until a customer is billed twice.',
      'code': '''# the Web API, batched, with change tracking for a delta and a retry that is safe
POST https://contoso.crm4.dynamics.com/api/data/v9.2/$batch
Content-Type: application/json

{
  "requests": [
    {
      "id": "1",
      "method": "POST",
      "url": "/api/data/v9.2/contoso_orders",
      "headers": { "Content-Type": "application/json", "Prefer": "return=representation" },
      "body": {
        "contoso_ordernumber": "SO-4471",
        "contoso_customerid@odata.bind": "/accounts(00000000-0000-0000-0000-000000000001)",
        "contoso_total": 1299.00
      }
    },
    {
      "id": "2",
      "method": "GET",
      "url": "/api/data/v9.2/contoso_orderlines?$filter=_contoso_orderid_value eq <id>"
    }
  ]
}

# and the delta, which is what an incremental integration should use:
#   GET /api/data/v9.2/contoso_orders
#   Prefer: odata.track-changes
#   -> a @odata.deltaLink to call next time
#
# the alternate key makes the retry safe: a second POST with the same
# contoso_ordernumber is a duplicate error, not a second order.
# and 429 means slow down: read Retry-After, do not retry immediately.''',
      'lang': 'http',
     },
     {
      'name': 'ALM: environments, pipelines and releases',
      'body': 'Dynamics ALM is solution-centric and environment-based, and the shape is the same as any deployment pipeline with two platform-specific twists. The environments are a development environment per developer or team, a test environment that receives managed solutions, a UAT environment for the business, and production; each has its own data and its own connection references. The twists are that configuration lives in environment variables and connection references inside the solution, so the same managed solution points at different endpoints per environment, and that a solution import is the deploy, which means the pipeline is a sequence of exports, version bumps and imports rather than a build artifact. The practices that make it survivable: an automated export and import on every merge rather than a manual publish from a laptop, a version number that increments so the platform can compare, and a rollback plan that is the previous managed solution rather than a database restore.',
      'code': r'''# the pipeline, as a script rather than a sequence of clicks
set -eu

VERSION="1.4.0.0"

# 1. export from the dev environment, managed, with the version set
pac solution export --path "./out/ContosoOrders_${VERSION}.zip" \
  --name ContosoOrders --managed --environment "$DEV_URL"

# 2. import into test with the environment variables for that stage
pac solution import --path "./out/ContosoOrders_${VERSION}.zip" \
  --environment "$TEST_URL" --publish-changes

# 3. the settings that differ per environment live in the solution, not in code
pac solution online-version --solution-name ContosoOrders --environment "$TEST_URL"

# 4. promote the same artifact to production after sign-off
pac solution import --path "./out/ContosoOrders_${VERSION}.zip" \
  --environment "$PROD_URL" --publish-changes --force-overwrite

# what makes this a pipeline rather than a ritual:
#   - one artifact, promoted, never rebuilt per environment
#   - connection references and environment variables per stage
#   - a version that increments, because the import compares versions
#   - a rollback that is the previous managed version, tested at least once''',
      'lang': 'bash',
     },
     {
      'name': 'Sandbox isolation and plugin limits',
      'body': "Plugins run in an isolation mode and the choice has consequences that only appear in production. Sandbox isolation runs the plugin in a separate process with restricted access to the file system, the registry and the network, which is what the platform expects and what makes a plugin safe to deploy; a plugin registered outside the sandbox can do more and is a risk to the whole organisation, and most tenants will not allow it. The limits that bite are the execution timeout and the API call budget: a synchronous plugin has a small window before the platform kills it, and a plugin that queries in a loop will hit the two-minute limit or the per-user API entitlement, which is the same budget the integrations consume. Two habits follow. Query in bulk and cache within the execution, rather than one retrieve per record. And anything that could take longer than a second belongs in an asynchronous step, because a slow synchronous plugin makes every user's save slow, not just the one that triggered it.",
      'code': '''// bulk retrieve inside a plugin: one query, not one per record
using System.Collections.Generic;
using System.Linq;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

public class PriceLines : IPlugin
{
    public void Execute(IServiceProvider provider)
    {
        var context = (IPluginExecutionContext)provider.GetService(typeof(IPluginExecutionContext));
        var factory = (IOrganizationServiceFactory)provider.GetService(typeof(IOrganizationServiceFactory));
        var service = factory.CreateOrganizationService(context.UserId);

        if (!(context.InputParameters["Target"] is Entity order)) return;
        var orderId = order.Id;

        // one query for all the lines, not one per line
        var query = new QueryExpression("contoso_orderline")
        {
            ColumnSet = new ColumnSet("contoso_qty", "contoso_unitprice"),
            Criteria = { Conditions = { new ConditionExpression("contoso_orderid", ConditionOperator.Equal, orderId) } },
            PageInfo = new PagingInfo { Count = 500, PageNumber = 1 },
        };

        var total = 0m;
        EntityCollection page;
        do
        {
            page = service.RetrieveMultiple(query);
            total += page.Entities.Sum(e =>
                e.GetAttributeValue<Money>("contoso_unitprice").Value *
                e.GetAttributeValue<int>("contoso_qty"));
            query.PageInfo.PageNumber += 1;
        } while (page.MoreRecords);

        order["contoso_total"] = new Money(total);
    }
}

// the limits that decide the design:
//   sandbox isolation: no file system, no registry, restricted network
//   synchronous step: a short execution window, then the platform kills it
//   service protection: a per-user API budget, shared with your integrations
//   so: bulk query, cache in the execution, and move slow work to an async step''',
      'lang': 'csharp',
     },
     {
      'name': 'API limits and throttling',
      'body': "Every Dynamics tenant has a service protection budget, and it is per user and per organisation over a rolling window, so an integration that runs as one service account shares that account's budget with everything else that runs as it. The signals are 429 with a Retry-After header, and the correct response is to wait the number of seconds it names and retry with backoff, not to retry immediately or to add a second service account to spread the load. Two design consequences. Bulk work should use the batch endpoint or the asynchronous bulk APIs rather than a loop of single requests, because the per-request overhead is what exhausts the budget. And a nightly job that pulls everything should use change tracking or a delta link rather than a full scan, because the budget is a function of requests, not of rows. The thing to measure before an incident is the number of requests per hour per integration, against the limit, because the failure is a throttled integration that looks like a slow one until it starts throwing 429s.",
      'code': '''# the throttling contract, handled rather than retried blindly
import time
import requests

def call_with_budget(url: str, headers: dict, attempts: int = 5) -> requests.Response:
    for attempt in range(attempts):
        resp = requests.get(url, headers=headers, timeout=30)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", "5"))
            time.sleep(wait)                    # honour the header, do not add a second account
            continue
        if resp.status_code >= 500:
            time.sleep(min(60, 2 ** attempt))   # transient: exponential, capped
            continue
        return resp
    raise RuntimeError("budget exhausted after %d attempts" % attempts)

# and the two things that keep the request count down:
#   batch:      POST /api/data/v9.2/$batch with up to 1000 requests in one call
#   delta:      Prefer: odata.track-changes, then follow @odata.deltaLink
#
# the budget is per user, so an integration running as one service account shares it
# with every other job using that account. measure requests per hour, not rows.''',
      'lang': 'python',
     },
     {
      'name': 'Audit history and compliance',
      'body': 'Auditing in Dataverse is three settings in a row, and turning on only the first is the mistake: audit at the organisation level, audit on the table, and audit on the columns that matter. With all three, the platform records creates, updates and deletes with the old and new values, the user, and the timestamp, and the history is readable per record and queryable through the audit tables. Two limits decide the design. The retention is a setting on the organisation, and a long retention is storage you pay for, so the questions "who changed this and when" and "keep it for seven years" are different decisions. And auditing does not cover everything: a plugin that changes a record does so as the user who triggered it unless it is registered to run as a system user, which is exactly the detail an auditor asks about. For anything a regulator cares about, the audit trail is exported to a store you control rather than read from a portal.',
      'code': '''-- the audit trail, queried rather than clicked through
-- (the audit tables are exposed as entities: audit, and the attribute change records)
SELECT a.createdon,
       a.operation,                       -- 1 create, 2 update, 3 delete
       a.objectid,
       a.userid,
       ac.changetype,                     -- old value, new value
       ac.attributelogicalname,
       ac.oldvalue,
       ac.newvalue
  FROM audit a
  JOIN attributechange ac ON ac.objectid = a.auditid
 WHERE a.objecttypecode = 'contoso_order'
   AND a.createdon >= '2026-01-01'
 ORDER BY a.createdon DESC;

-- the three settings, all of which are needed:
--   1. organisation: audit enabled, retention in days
--   2. table:        auditing enabled on contoso_order
--   3. columns:      auditing enabled on contoso_status, contoso_total, contoso_ownerid
--
-- and the detail an auditor asks about: a plugin runs as the user who triggered it
-- unless it is registered to run as a system user, which changes who the audit says
-- made the change. decide that deliberately, per step.''',
      'lang': 'sql',
     },
     {
      'name': 'Reporting and Power BI',
      'body': 'There are three reporting paths out of Dynamics and they differ in freshness and cost. A view is a saved query in the app, which is the cheapest and the least flexible. A Power BI report over the Dataverse connector reads the tables directly, with the option of DirectQuery for freshness or an import for speed, and it respects the security model only if row-level security is configured to match, which is the part people miss. And the analytics tables, or an export to a data lake, are for the volume that a transactional database should not be answering: a report that scans a million rows on every refresh is a report that should be reading a copy. The design rule is the same as anywhere: the transactional store serves the application, and reporting reads a copy that is shaped for questions, so a slow report cannot slow a save and a schema change for a report cannot break a form.',
      'code': '''// Power BI: import for speed, DirectQuery for freshness, and RLS that matches Dataverse
// (the M query for a Dataverse table, as a report would define it)
let
    Source = CommonDataService.Database("contoso.crm4.dynamics.com"),
    orders = Source{[Schema="", Item="contoso_order"]}[Data],
    lines  = Source{[Schema="", Item="contoso_orderline"]}[Data],
    joined = Table.NestedJoin(orders, {"contoso_orderid"}, lines, {"contoso_orderid"}, "lines", JoinKind.LeftOuter),
    expanded = Table.ExpandTableColumn(joined, "lines", {"contoso_qty", "contoso_unitprice"})
in
    expanded

// the choices that matter:
//   import mode: fast, refreshed on a schedule, stale in between
//   DirectQuery: current, every visual is a query against the transactional store
//   RLS: a Power BI role that filters by business unit, and it must MATCH the
//        Dataverse model, or a report shows rows the app would have hidden
//
// and the volume rule: a report that scans a million rows per refresh reads a copy
// (analytics tables or a lake export), not the transactional tables.''',
      'lang': 'text',
     },
     {
      'name': 'PCF controls and custom UI',
      'body': 'When a form field needs behaviour the platform does not offer, the supported answer is a Power Apps Component Framework control: a web component packaged as a solution component, with a manifest that declares its properties and a lifecycle the platform calls. It is the right tool for a field that needs a real editor, a grid that needs a custom cell, or a visualisation inside a form. The constraints are the point: it runs in an iframe with a declared set of framework APIs, it must handle its own accessibility and theming, and it is code that ships through the solution pipeline, so it needs tests and a version like any other component. The wrong tool is a control that reimplements the form: a PCF control is a field or a grid, and an HTML web resource that replaces a whole form is the thing that breaks on the next platform update.',
      'code': '''// a PCF control: a field-level editor, with the lifecycle the platform calls
import { IInputs, IOutputs } from "./generated/ManifestTypes";

export class CreditSlider implements ComponentFramework.StandardControl<IInputs, IOutputs> {
  private container: HTMLDivElement;
  private input: HTMLInputElement;
  private notifyChange: () => void;

  public init(
    context: ComponentFramework.Context<IInputs>,
    notifyChange: () => void,
    _state: ComponentFramework.Dictionary,
    container: HTMLDivElement,
  ): void {
    this.notifyChange = notifyChange;
    this.container = container;

    this.input = document.createElement("input");
    this.input.type = "range";
    this.input.min = "0";
    this.input.max = String(context.parameters.maxValue.raw ?? 100000);
    this.input.setAttribute("aria-label", "Credit limit");
    this.input.addEventListener("input", () => this.notifyChange());
    container.appendChild(this.input);
  }

  public updateView(context: ComponentFramework.Context<IInputs>): void {
    this.input.value = String(context.parameters.value.raw ?? 0);
    this.input.disabled = context.mode.isControlDisabled;
  }

  public getOutputs(): IOutputs {
    return { value: Number(this.input.value) };
  }

  public destroy(): void {
    this.input.remove();
  }
}

// the constraints are the design: an iframe, declared APIs, its own accessibility
// and theming, shipped as a solution component with a version.
// a field or a grid, not a whole form: an HTML web resource that replaces a form
// is the thing that breaks on the next platform update.''',
      'lang': 'typescript',
     },
     {
      'name': 'Offline and mobile',
      'body': "The mobile app and offline use are where a Dynamics design meets the real world: a field engineer in a basement with no signal, and a case that must be updated now. The platform's answer is the mobile offline profile: a defined set of tables, filters and relationships that are downloaded to the device, so the app works from a local store and syncs when it reconnects. Three constraints decide whether it is workable. Only what is in the profile is available offline, so the profile is a design decision, not a checkbox, and a lookup to a table that is not in it will simply be empty. Conflicts are resolved by the platform's rules on sync, which means last-write-wins on the row in most cases, so a field that two people edit offline needs a business rule that makes the conflict harmless. And the sync is a background job with its own failure modes, so the app needs a visible sync status and a retry, because a user who believes their update was saved when it was not is worse than an app that refuses to open.",
      'code': '''# the offline profile, as the configuration that decides what works without signal
# mobile offline profile: Contoso Field Engineer
#   tables:
#     work order        filter: owner = current user, statecode = open
#     work order line   filter: parent in the work orders above
#     account           filter: account in the work orders above (lookup target)
#     product           filter: none, small reference table (read-only)
#   relationships: work order -> lines, work order -> account
#   sync: every 15 minutes, and on demand
#
# the three constraints that decide whether it is workable:
#   1. only what is in the profile exists offline: a lookup to a table that is not
#      listed is empty, not an error, which looks like missing data to the user
#   2. conflicts resolve on sync, usually last write wins on the row: a field two
#      engineers edit offline needs a rule that makes the conflict harmless
#   3. the sync is a background job: show its status in the app, and retry, because
#      a user who thinks an update saved when it did not is worse than a closed app''',
      'lang': 'text',
     },
    ],
    'worked': [
     {
      'title': 'Add a custom approval without breaking upgrades',
      'problem': 'Sales wants an approval when a discount passes twenty percent. The first attempt added a column directly in production, a canvas app with a button, and a flow that emails a manager. It works until the next release, when nobody can tell which parts are custom.',
      'steps': [
       {
        'text': 'Put the column, the flow and the business rule in one unmanaged solution in the development environment, with the publisher prefix set before anything is created.',
        'code': 'pac solution init --publisher-name Contoso --publisher-prefix cts --output-dir ./ContractApproval',
       },
       {
        'text': 'Add the validation as a business rule so it holds in every client, rather than as a flow that only runs if the record was saved a certain way.',
        'code': '''IF cts_discount > 20 AND cts_approver IS EMPTY
THEN show error "Discount over 20% needs an approver"''',
       },
       {
        'text': 'Make the approval a flow triggered on the row change, with the condition inside the flow, and write the outcome back to the record so the state lives in data rather than in an email thread.',
        'code': '''Trigger: row modified (opportunity, filtering attribute cts_discount)
Condition: cts_discount > 20 and cts_approvalstatus is empty
Action: approval -> update row cts_approvalstatus''',
       },
       {
        'text': "Export as managed, import into test, and check the solution's components list matches what you intended. A solution that carries an unintended component is how two teams end up overwriting each other.",
        'code': '''pac solution export --path ./ContractApproval.zip --name ContractApproval --managed
pac solution list   # in the target environment: confirm the version and managed flag''',
       },
      ],
      'final': 'The approval is a solution component, the validation holds in every client, and the state is a column rather than an inbox. The next release can be installed and uninstalled as a unit.',
     },
     {
      'title': 'Split a business unit tree that was designed as an org chart',
      'problem': 'Security was set up with a business unit per department and a manager hierarchy that mirrors the reporting line. Two years later, a reorganisation means every record has to move, and users see records from teams they no longer work with.',
      'steps': [
       {
        'text': 'Separate the two concerns: business units decide record visibility, teams and owner teams decide collaboration. Most org charts belong in teams, not business units.',
        'code': '''# business units: as few as the data visibility rules require
# teams: one per working group, with the members who need shared access
# owner teams: hold records a group owns, rather than a person''',
       },
       {
        'text': 'Audit who actually sees what before changing anything, by listing roles, their scopes and the users in each business unit.',
        'code': '''# for each role: privileges x scope; for each user: business unit + roles + teams
# look for the user who can see the whole organisation because of one inherited role''',
       },
       {
        'text': 'Move records in a controlled way: reassign ownership by a filtered view, in batches, with a check that counts records before and after.',
        'code': '''# advanced find: owner equals <old BU>, then assign in batches of 500
# verify: count of records owned by the old BU after the run is zero''',
       },
       {
        'text': 'Add a test user per business unit and assert what they can and cannot open, so the new model is verified by behaviour rather than by reading the role editor.',
        'code': '''# as a test user in BU-A: open a record in BU-B -> expect no access
# the check that matters is the one that fails when the model is wrong''',
       },
      ],
      'final': 'Visibility follows the data rules rather than the reporting line, reorganisation is a team change instead of a record migration, and access is verified with test users per unit.',
     },
     {
      'title': 'Replace a slow synchronous plug-in with an event',
      'problem': 'A plug-in registered on the update of every opportunity calls a pricing service over HTTP to refresh a field. Saves take four seconds, and when the service is down, so is the sales team.',
      'steps': [
       {
        'text': "Measure first: the plug-in's own duration in the trace log, split by step, so the claim about the HTTP call is evidence rather than suspicion.",
        'code': '''# plugin trace log: message, primary entity, stage, duration
# the step on Update of opportunity: 3,900 ms average''',
       },
       {
        'text': 'Keep only the invariant synchronous: if the field must be correct before the save commits, it stays, but nothing that talks to the network does.',
        'code': 'if (ctx.Stage != 20) return;   // pre-operation only, no external calls',
       },
       {
        'text': "Move the refresh to an asynchronous step or a flow triggered on the change, so a slow or failing service delays a background update instead of a user's save.",
        'code': '''// register as post-operation, asynchronous
// or: flow on row modified -> call the pricing service -> update the field''',
       },
       {
        'text': 'Make the write idempotent and bounded, with a retry policy and a visible status column, so a failure is a state a human can see rather than a silent gap.',
        'code': '''cts_pricingstatus = pending | ok | failed(retries)
# flow retry policy: 3 attempts, exponential, then set failed and notify''',
       },
      ],
      'final': 'Saves return in under a second, an outage in the pricing service becomes a status on a record rather than a blocked sales team, and the synchronous step holds only the invariant.',
     },
     {
      'title': 'Make a solution portable across environments',
      'problem': 'A solution built in development imports into test but its flows point at the development API and its connections belong to the developer who built it, so nothing works until someone edits each flow by hand.',
      'steps': [
       {
        'text': 'Replace every hard-coded URL and connection with an environment variable and a connection reference, both of which travel inside the solution.',
        'code': '''new_ApiBaseUrl      = https://api.contoso.com    (per environment value)
connection reference: cts_shared_office365 -> bound at import time''',
       },
       {
        'text': 'Add the current values to each environment before the import, so the solution arrives with everything it needs to run.',
        'code': 'pac env var set --name new_ApiBaseUrl --value https://api-test.contoso.com',
       },
       {
        'text': 'Bind connections as a post-import step in the release pipeline, and fail the pipeline if a flow is left turned off.',
        'code': '# post-import: bind connection references, enable cloud flows, run a smoke test',
       },
       {
        'text': 'Prove portability by importing into a fresh environment with no manual steps, which is the only test that proves it.',
        'code': '''pac solution import --path ./ContractApproval.zip --environment <fresh-env>
# then: open the app, run one approval, confirm the record updated''',
       },
      ],
      'final': 'The same zip installs into any environment and runs, because the environment supplies the differences. Deployments stop being a person clicking through flows after an import.',
     },
    ],
    'mistakes': [
     {
      'title': 'Customising directly in production',
      'wrong': 'Adding columns, editing forms and building flows in the production environment because it is faster and the change is small.',
      'right': 'Development in an unmanaged solution in a development environment, then a managed solution promoted through test to production.',
      'why': "Changes made in production are not in a solution, so they are invisible to the next deployment and get overwritten or duplicated. The cost appears months later as a release that silently removes a column someone depends on. Catch it by diffing the default solution's customisations against your solutions: anything in default is drift.",
     },
     {
      'title': 'Designing business units like an org chart',
      'wrong': 'A business unit per department and a hierarchy that mirrors management reporting, on the assumption that this makes security easier to reason about.',
      'right': 'As few business units as the record visibility rules require, with teams and owner teams for collaboration, and hierarchy security only where manager visibility is genuinely needed.',
      'why': 'Business units are a data boundary: moving one means reassigning records, and a reorganisation becomes a migration project. Catch it by asking what happens to a record when the team that owns it is merged: if the answer involves a data move, the boundary is drawn in the wrong place.',
     },
     {
      'title': 'Doing integration work in a synchronous plug-in',
      'wrong': 'A plug-in on update that calls an external API and writes the result back, registered synchronously so the user sees the value immediately.',
      'right': 'Synchronous steps for invariants only, asynchronous steps or flows for anything that leaves the platform, and a status column so failures are visible.',
      'why': 'The plug-in runs inside the transaction, so an external outage becomes a failed save for every user, and a slow API becomes a slow product. Catch it by timing the save with the external service unreachable: if the save fails or hangs, the integration is in the wrong stage.',
     },
     {
      'title': 'Hard-coding environment details in the solution',
      'wrong': 'A flow with the test API URL typed into it, a connection owned by one developer, and a hard-coded list of recipients in an email action.',
      'right': 'Environment variables for values that differ, connection references for connections, and configuration tables for lists that change.',
      'why': 'The solution then only works in the environment it was built in, so every deployment ends with manual edits that nobody records and that the next deployment undoes. Catch it by importing into a fresh environment with no manual steps and seeing whether it runs.',
     },
     {
      'title': 'Treating metadata changes as free',
      'wrong': 'Dozens of custom columns, forms and views added per sprint, each individually cheap, until the app takes ten seconds to open a form and nobody knows which of the two hundred columns matter.',
      'right': 'A reviewed set of customisations per release, with unused components removed, and the form designed around the process rather than around every request.',
      'why': 'Metadata drives rendering and the API payload, so accumulated customisations slow every client and make the data model unreadable. Catch it by counting custom columns per table and form load time per release: both should be reviewed, not just accepted.',
     },
    ],
    'interview': [
     {
      'q': 'What do the Dynamics apps share, and what is different between them?',
      'a': 'They share Dataverse, the security model, the plugin pipeline, Power Platform and the solution ALM story, so a skill transfers between apps. What differs is the process model each app imposes, such as opportunity-before-order in Sales. Bending that state machine is the expensive kind of customisation, because every screen assumes it.',
     },
     {
      'q': 'Why does an alternate key matter for an integration?',
      'a': 'Because it makes a create idempotent on a natural key such as an order number. A retry with the same key is a duplicate error instead of a second record, and the integration does not have to match on a GUID it does not have. Without it, every retry is a potential double order.',
     },
     {
      'q': 'Managed or unmanaged, and where does each belong?',
      'a': 'Development environments hold unmanaged solutions, because they are editable. Test and production receive managed, because managed is locked, so the deployed state is the truth and nobody can change it by hand. And every component must live in a solution, or the pipeline cannot see it and the next import loses it.',
     },
     {
      'q': 'Where does business logic belong: a plugin, a business rule or a flow?',
      'a': 'If it must hold for every client, a plugin or a table business rule, because a flow only runs for the trigger it was built on and a canvas app bypasses it entirely. Flows are for orchestration and integration. And a flow that changes data must be idempotent, because a retry is a second run.',
     },
     {
      'q': 'Why can adding a security role never remove access?',
      'a': "Because access is the union of all the user's roles, so a second role can only add privileges. That is why a user with an unexpected ability usually has a role nobody removed. The other half is record ownership: the role grants a level and the owner decides scope, so reassigning records between business units changes who can see them.",
     },
     {
      'q': 'Which plugin stage would you choose, and why?',
      'a': 'Pre-operation when the record can be changed before the write and the failure should roll back, because it shares the transaction. Post-operation synchronous when the change must be atomic with the save, but never with an external call inside it, because that holds the transaction open. Anything slow or external goes to an asynchronous step.',
     },
     {
      'q': 'How do you integrate an external system without copying its data?',
      'a': 'A virtual table, which projects the external source as a Dataverse table so a model-driven app can use it and a lookup can point at it. Use the Web API when you are copying or syncing data, and dual-write when both systems must be writable and must agree, accepting that you now own a conflict policy.',
     },
     {
      'q': 'What does a Dynamics ALM pipeline actually consist of?',
      'a': 'An export from development as a managed solution with a bumped version, an import into test, then the same artifact promoted to production. Configuration differs per environment through connection references and environment variables inside the solution. A rollback is the previous managed version, not a database restore.',
     },
     {
      'q': 'What are the plugin limits that change a design?',
      'a': 'Sandbox isolation means no file system, no registry and restricted network. A synchronous step has a short execution window before the platform kills it. And the service protection budget is per user, shared with integrations. So: query in bulk, cache inside the execution, and move anything slow or external to an asynchronous step.',
     },
     {
      'q': 'An integration starts returning 429. What do you do?',
      'a': 'Read Retry-After and wait that long, then retry with backoff. Not a second service account, which just moves the budget. And fix the request count: batch the calls, use change tracking or a delta link instead of a full scan, because the budget is a function of requests, not rows.',
     },
     {
      'q': 'What has to be true for auditing to answer "who changed this field"?',
      'a': 'Auditing enabled at the organisation, on the table, and on that column, in that order. Retention is a separate decision because it is storage you pay for. And the detail an auditor asks about is the identity: a plugin runs as the user who triggered it unless it is registered to run as a system user.',
     },
     {
      'q': 'How do you report on Dynamics data without slowing the app?',
      'a': 'Read a copy shaped for questions, not the transactional tables: an import into Power BI for speed, DirectQuery only where freshness is required, and the analytics tables or a lake export for volume. And if row-level security is on, the Power BI roles have to match the Dataverse model, or the report shows rows the app would have hidden.',
     },
     {
      'q': 'When is a PCF control the right answer, and when is it not?',
      'a': 'Right for a field or a grid that needs behaviour the platform does not offer: a real editor, a custom cell, a visualisation inside a form. Not right for replacing a whole form with an HTML web resource, which is the thing that breaks on the next platform update. A PCF control is code that ships through the solution pipeline, so it needs tests and a version.',
     },
     {
      'q': 'What decides whether an offline mobile deployment is workable?',
      'a': 'The offline profile: only the tables and filtered rows in it exist on the device, so a lookup to a table that is not listed is simply empty. Conflicts resolve on sync, usually last write wins on the row, so a field two engineers edit needs a rule that makes the conflict harmless. And the sync is a background job with failures, so the app has to show its status.',
     },
    ],
    'practice': [
     {
      'task': 'Take one customisation currently living in the default solution and move it into a named solution with your publisher prefix, then export it as managed and import it into a test environment.',
      'good': 'The components list in the exported solution is exactly what you intended, the import into a clean environment succeeds without manual steps, and the default solution no longer contains your customisations.',
     },
     {
      'task': 'Write down the security model for one app: business units, roles with scopes, teams and any field security profiles, then test it with a user in each business unit.',
      'good': 'Each test user can open what their role and unit allow and cannot open the rest, and the document explains why each business unit exists in terms of data visibility rather than departments.',
     },
     {
      'task': 'Instrument a slow save: enable the plug-in trace log, list every synchronous step on that message and entity, and record the duration of each.',
      'good': 'The slow step is named with a number attached, and the fix is a specific change: an asynchronous registration, a filtered step, or an external call moved out of the transaction.',
     },
    ],
    'next': [
     [
      'Power Platform',
      '#/skill/power-platform',
     ],
     [
      'Automation Workflows',
      '#/skill/automation-workflows',
     ],
     [
      'CRM Systems',
      '#/skill/crm-systems',
     ],
     [
      'Oss Bss',
      '#/skill/oss-bss',
     ],
    ],
}
