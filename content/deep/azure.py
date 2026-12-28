# -*- coding: utf-8 -*-
"""Deep page: Azure."""
PAGE = {
 "title": "Azure",
 "standfirst": "Azure is the cloud that assumes you already have a directory. A tenant is your identity boundary, subscriptions are the billing and quota containers inside it, and almost every confusing permission error comes from mixing up the two. Learn tenant, subscription and resource group, and the portal stops being a maze.",
 "what": {
 "plain": """Microsoft Azure is a set of regional data centres driven through one control plane, organised around four nested things: a tenant (your Entra ID directory, the identity boundary), management groups (optional, for organising many subscriptions), subscriptions (the billing and quota boundary, and the thing most limits are enforced against), and resource groups (a folder for resources that share a lifecycle). Every resource lives in a resource group in a subscription in a tenant, in a region. Authentication is Entra ID, authorisation is Azure RBAC on a scope, and the same identity can be a user, a group, a service principal or a managed identity.""",
 "picture": """A developer is added to the Contributors role on a subscription so they can deploy a web app. Six months later an audit finds the staging storage account open to all networks, a VM with a public IP and an RDP port open, and a service principal whose secret expires in 2099. Nothing was malicious: Contributors can create all of those, and there was no policy stopping them. The fix is a resource group per environment, a role scoped to it, a managed identity instead of a secret, and an Azure Policy that denies public storage.""",
 "aside": """The mental model that pays: in Azure, the scope you assign a role at is the blast radius. A role at the subscription applies to every resource group in it, including the ones created tomorrow. If you cannot name the scope, you have granted more than you meant.""",
 },
 "why": {
 "problem": """A company already runs Microsoft 365 or Active Directory, so its people, groups and laptops are already in Entra ID. Azure lets those identities and their group memberships be the access model for infrastructure, which removes a whole parallel user directory. For a Windows-heavy estate, the licensing bundles and the hybrid benefit make it cheaper than the sticker price too.""",
 "before": """Before cloud subscriptions, an on-premise estate had a domain controller, a Hyper-V cluster, and a procurement process measured in weeks. Access was group membership in AD, and a new environment meant a ticket and a server. Azure kept the identity model and replaced the hardware with a subscription, which is why the mental model transfers for admins and the surprises come from the parts that did not transfer: quotas, regions and the resource manager.""",
 "aside": """The trade is a naming and scope discipline that has to be set up early. Subscriptions multiply, resource groups drift, and a role assigned at the wrong scope is invisible until an audit. The teams that do well decide the subscription and resource group layout before the second environment exists.""",
 },
 "concepts": [
 {"name": "Tenants, subscriptions and resource groups",
 "body": """A tenant is a directory: the identities, groups and app registrations. A subscription is a contract: billing, quotas and the boundary most limits are enforced at. A resource group is a folder whose main purpose is lifecycle: resources in one group are deployed, tagged and deleted together. Resources can be in different regions inside one resource group, and a resource group belongs to exactly one subscription and cannot be nested. The layout that survives contact with reality is one subscription per environment per workload (or per team), resource groups per application component, and a consistent naming and tagging convention, because every cost report and every policy assignment is filtered by those two things. Deleting a resource group deletes everything in it, which is a feature when it is a test environment and a catastrophe when it is not.""",
 "code": r"""az account show --query "{tenant:tenantId, subscription:name, id:id}" -o table
az account list --query "[].{name:name, id:id, state:state}" -o table
az group create --name rg-orders-prod --location centralindia \
 --tags env=prod owner=platform costcenter=4412
az group list --query "[].{name:name, location:location, tags:tags}" -o table

# what is in this group, and does anything in it have a public IP?
az resource list --resource-group rg-orders-prod \
 --query "[].{name:name, type:type, location:location}" -o table
az network public-ip list --query "[].{name:name, ip:ipAddress, rg:resourceGroup}" -o table""",
 "lang": "bash"},
 {"name": "Entra ID: the identity you actually authenticate",
 "body": """Entra ID (formerly Azure AD) is the directory that issues tokens. A user authenticates and gets a token; a service principal is the identity of an application; a managed identity is a service principal whose credentials Azure manages for you. Role assignments are (principal, role definition, scope) triples, and they inherit down: subscription to resource group to resource. That inheritance is why the same person can be an Owner in dev and a Reader in prod without any per-resource assignment. Conditional Access, MFA and PIM (just-in-time role activation) are the controls that make this usable in an audit. The credential rule is simple: a client secret or certificate is a password with an expiry date, and a managed identity has no secret at all, so prefer it wherever the workload runs in Azure.""",
 "code": r"""# who am I, and what can I do here?
az ad signed-in-user show --query "{upn:userPrincipalName, id:id}" -o table
az role assignment list --assignee you@example.com --all \
 --query "[].{role:roleDefinitionName, scope:scope}" -o table

# a managed identity instead of a secret, scoped to one storage account
az webapp identity assign --name app-orders-prod --resource-group rg-orders-prod
principal=$(az webapp identity show --name app-orders-prod --resource-group rg-orders-prod --query principalId -o tsv)
az role assignment create --assignee-object-id "$principal" --assignee-principal-type ServicePrincipal \
 --role "Storage Blob Data Contributor" \
 --scope $(az storage account show -n stordersprod -g rg-orders-prod --query id -o tsv)

# find the secrets that will expire and take something down
az ad app credential list --id "$APP_ID" --query "[].{end:endDateTime, hint:hint}" -o table""",
 "lang": "bash"},
 {"name": "VMs, scale sets and availability zones",
 "body": """A virtual machine is a VM, but the three words around it decide whether it survives anything. An availability set spreads VMs across up to three fault domains (separate racks and power) and up to twenty update domains inside one data centre: it protects against a rack failing and against Microsoft patching a host, and it does nothing about the building. An availability zone is a physically separate data centre in the same region, and a zone-redundant deployment puts instances in at least two of them, which is what actually survives a data centre loss. A scale set is a group of identical VMs managed as one, and its orchestration mode matters: uniform sets are built from a model and are the right choice for stateless workers, while flexible sets behave like a group of independent VMs you can mix. The settings that decide whether it behaves are the upgrade policy (automatic reboots your instances on a model change, rolling does it in batches, manual does nothing until you say so), the scale-in policy (which instance is removed when it shrinks, and whether a long-running job can be protected), and spot eviction policy, because a spot instance can disappear with thirty seconds' notice.""",
 "code": r"""# zone redundant, with a rolling upgrade and a scale-in rule that spares the oldest
az vmss create --name vmss-workers --resource-group rg-orders-prod \
 --image Ubuntu2204 --vm-sku Standard_D2s_v5 --instance-count 3 \
 --zones 1 2 3 --upgrade-policy-mode rolling --load-balancer lb-orders \
 --orchestration-mode Uniform

az monitor autoscale create --resource-group rg-orders-prod --resource vmss-workers \
 --resource-type Microsoft.Compute/virtualMachineScaleSets \
 --name autoscale-workers --min-count 3 --max-count 12 --count 3
az monitor autoscale rule create --resource-group rg-orders-prod --autoscale-name autoscale-workers \
 --condition "Percentage CPU > 70 avg 10m" --scale out 2 --cooldown 10
az monitor autoscale rule create --resource-group rg-orders-prod --autoscale-name autoscale-workers \
 --condition "Percentage CPU < 30 avg 20m" --scale in 1 --cooldown 20

# protect the instance running the long job, so scale-in cannot remove it
az vmss update --name vmss-workers --resource-group rg-orders-prod \
 --instance-id 4 --protect-from-scale-in true --protect-from-scale-set-actions true

# and what actually happened to the instances
az vmss list-instances --name vmss-workers --resource-group rg-orders-prod \
 --query "[].{id:instanceId, zone:zones[0], state:provisioningState}" -o table""",
 "lang": "bash"},
 {"name": "App Service, Container Apps and AKS",
 "body": """Three ways to run an application, in increasing order of control and cost. App Service is a managed web host: you push code or a container, it gives you a URL, slots for staging and swap, and autoscale. Container Apps runs containers with scale to zero, revisions and traffic splitting, on top of Kubernetes without exposing it; it is the closest Azure equivalent of Cloud Run. AKS is Kubernetes with the control plane managed and the nodes yours, which you choose when you need operators, daemons, custom networking or a specific ingress stack. The decision is the same as anywhere: request-driven and stateless goes to App Service or Container Apps, anything that needs a cluster API goes to AKS. Deployment slots are the feature people miss: a staging slot that swaps into production is the cheapest zero-downtime deploy in Azure.""",
 "code": r"""# App Service with a staging slot and a swap
az webapp create --name app-orders-prod --resource-group rg-orders-prod \
 --plan plan-orders-prod --runtime "NODE:20-lts"
az webapp deployment slot create --name app-orders-prod --resource-group rg-orders-prod --slot staging
az webapp deploy --name app-orders-prod --resource-group rg-orders-prod --slot staging --src-path app.zip
az webapp deployment slot swap --name app-orders-prod --resource-group rg-orders-prod \
 --slot staging --target-slot production

# Container Apps: scale to zero, revisions, traffic split
az containerapp create --name orders-api --resource-group rg-orders-prod \
 --environment env-orders --image acrorders.azurecr.io/orders-api:v42 \
 --target-port 8080 --min-replicas 0 --max-replicas 20 --ingress external
az containerapp ingress traffic set --name orders-api --resource-group rg-orders-prod \
 --revision-weight orders-api--v42=90 orders-api--v43=10

# AKS only when you need the cluster
az aks create --name aks-orders --resource-group rg-orders-prod --node-count 2 \
 --enable-managed-identity --network-plugin azure --zones 1 2 3""",
 "lang": "bash"},
 {"name": "Virtual Network: subnets, NSGs and private endpoints",
 "body": """A virtual network is a private address space divided into subnets, and Azure reserves the first four addresses of every subnet. Traffic is filtered by network security groups, which are allow/deny rules with priorities evaluated in order, attached to a subnet or a network interface, and stateful. Azure Firewall or an NVA handles what an NSG cannot. The modern way to reach a PaaS service is a private endpoint: a private IP inside your subnet for a specific storage account, SQL server or key vault, so the service is reachable without a public endpoint at all. Private DNS zones make that endpoint resolve to the private IP for everything in the network. Getting this wrong is the most common cause of "it works from my laptop and not from the app". Allowing your client IP on the firewall is a debugging step, not a design.""",
 "code": r"""az network vnet create --name vnet-orders --resource-group rg-orders-prod \
 --address-prefix 10.20.0.0/16 --subnet-name snet-app --subnet-prefix 10.20.1.0/24
az network vnet subnet create --name snet-pe --resource-group rg-orders-prod \
 --vnet-name vnet-orders --address-prefix 10.20.2.0/24

# deny everything inbound except the load balancer, allow outbound
az network nsg create --name nsg-app --resource-group rg-orders-prod
az network nsg rule create --name allow-lb --nsg-name nsg-app --resource-group rg-orders-prod \
 --priority 100 --direction Inbound --access Allow --protocol Tcp \
 --destination-port-ranges 8080 --source-address-prefixes AzureLoadBalancer

# a storage account reachable only through a private IP
az storage account create --name stordersprod --resource-group rg-orders-prod \
 --sku Standard_LRS --public-network-access Disabled
az network private-endpoint create --name pe-storders --resource-group rg-orders-prod \
 --vnet-name vnet-orders --subnet snet-pe --private-connection-resource-id "$(az storage account show -n stordersprod -g rg-orders-prod --query id -o tsv)" \
 --group-id blob --connection-name conn-storders
az network private-dns zone create --resource-group rg-orders-prod --name privatelink.blob.core.windows.net""",
 "lang": "bash"},
 {"name": "Storage accounts and the four services inside",
 "body": """A storage account is a namespace that contains four services: Blob (objects), Files (SMB shares), Queue (messages) and Table (a key-value store). The account itself sets the redundancy (LRS, ZRS, GRS, GZRS) and the performance tier, and that choice is per account, which is why a chatty queue and a cold archive should not share one. Blob has access tiers (hot, cool, cold, archive) with different storage and retrieval prices, and lifecycle rules that move objects between them. Access is by shared key, SAS token, Entra ID or a managed identity, and the shared key is the one to disable in production, because a leaked account key is full control of everything in the account. Soft delete and versioning are the two settings that turn a mistaken delete into a recoverable one.""",
 "code": r"""az storage account create --name stordersprod --resource-group rg-orders-prod \
 --sku Standard_ZRS --kind StorageV2 --min-tls-version TLS1_2 \
 --allow-blob-public-access false --allow-shared-key-access false

az storage container create --name media --account-name stordersprod --auth-mode login
az storage blob upload --account-name stordersprod --container-name media \
 --name hero.jpg --file ./hero.jpg --auth-mode login

# lifecycle: cool after 30 days, archive after 180, delete after 730
az storage account management-policy create --account-name stordersprod \
 --resource-group rg-orders-prod --policy @lifecycle.json
cat lifecycle.json
# {"rules":[{"name":"tiering","type":"Lifecycle","definition":{"filters":{"blobTypes":["blockBlob"]},
#  "actions":{"baseBlob":{"tierToCool":{"daysAfterModificationGreaterThan":30},
#  "tierToArchive":{"daysAfterModificationGreaterThan":180},
#  "delete":{"daysAfterModificationGreaterThan":730}}}}}]}""",
 "lang": "bash"},
 {"name": "ARM, Bicep and what a deployment actually does",
 "body": """Every resource in Azure is described by Azure Resource Manager, and a deployment is a declarative statement of desired state applied to a scope (a resource group, a subscription or a management group). Bicep is the readable language that compiles to ARM JSON. Two properties of deployments surprise people. First, the default mode is incremental: resources not in the template are left alone, which is different from what most people expect. Second, what gets deleted on update is a property of the resource type, and a resource replaced rather than updated can mean downtime. `what-if` is the command that shows the diff before it happens, and it is the single most useful habit in Azure: run it in CI and read it. Deployment stacks add a deny-assignment so that unmanaged resources cannot drift in.""",
 "code": r"""az deployment group what-if --resource-group rg-orders-prod --template-file main.bicep \
 --parameters env=prod
az deployment group create --resource-group rg-orders-prod --template-file main.bicep \
 --parameters env=prod --name deploy-20261228

# main.bicep: an app service plan and a web app, in twenty lines
cat main.bicep
# param env string
# resource plan 'Microsoft.Web/serverfarms@2022-09-01' = {
#   name: 'plan-orders-${env}'
#   location: resourceGroup().location
#   sku: { name: env == 'prod' ? 'P1v3' : 'B1' }
# }
# resource app 'Microsoft.Web/sites@2022-09-01' = {
#   name: 'app-orders-${env}'
#   location: resourceGroup().location
#   properties: { serverFarmId: plan.id, httpsOnly: true }
# }

# and the deployments that failed, with the error that matters
az deployment group list --resource-group rg-orders-prod --query "[?properties.provisioningState=='Failed'].{name:name, at:properties.timestamp}" -o table""",
 "lang": "bash"},
 {"name": "Azure SQL, Cosmos DB and choosing by access pattern",
 "body": """Azure SQL Database is SQL Server as a managed service: a relational engine, T-SQL, a serverless or provisioned compute tier, and elastic pools for many small databases that share capacity. Cosmos DB is a globally distributed multi-model database with five consistency levels and partition keys you choose, priced in request units. The decision is not relational versus NoSQL in the abstract: it is whether your access pattern needs joins and transactions across entities (Azure SQL) or a single-partition key lookup at a known latency at global scale (Cosmos DB). The Cosmos mistake that costs the most money is a bad partition key, because a hot partition throttles and the fix is a data migration. The Azure SQL mistake is a serverless database that pauses and pays a resume latency on the first connection of the morning.""",
 "code": r"""az sql server create --name sql-orders-prod --resource-group rg-orders-prod \
 --admin-user sqladmin --admin-password "$(openssl rand -base64 24)"
az sql db create --resource-group rg-orders-prod --server sql-orders-prod \
 --name orders --service-objective S2 --backup-storage-redundancy Zone
az sql db show --resource-group rg-orders-prod --server sql-orders-prod --name orders \
 --query "{status:status, maxSize:maxSizeBytes, zoneRedundant:zoneRedundant}" -o table

# Cosmos: the partition key decides everything
az cosmosdb create --name cosmos-orders-prod --resource-group rg-orders-prod \
 --kind GlobalDocumentDB --default-consistency-level Session
az cosmosdb sql container create --account-name cosmos-orders-prod \
 --resource-group rg-orders-prod --database-name app --name orders \
 --partition-key-path "/customerId" --throughput 400

# which requests are throttled, and on which partition
az monitor metrics list --resource "$(az cosmosdb show -n cosmos-orders-prod -g rg-orders-prod --query id -o tsv)" \
 --metric TotalRequests --filter "StatusCode eq 429" -o table""",
 "lang": "bash"},
 {"name": "Azure Monitor, Log Analytics and KQL",
 "body": """Azure Monitor is the umbrella: metrics for numeric time series, Log Analytics for queryable logs, Application Insights for request traces and dependencies, and alerts that sit on top of all of them. Metrics are cheap and fast and give you 93 days; logs are richer and cost money to ingest, which is why the first cost lever is what you send. KQL is the query language, and it is worth learning properly: a query starts with a table, filters with where, aggregates with summarize, and joins when you need to correlate. Diagnostic settings are the switch that sends a resource's logs somewhere; without them a resource is silent. Alerts belong on symptoms (error rate, latency, availability) with an action group that pages someone, not on every CPU spike.""",
 "code": r"""# what is being logged, and where it goes
az monitor diagnostic-settings list --resource "$(az webapp show -n app-orders-prod -g rg-orders-prod --query id -o tsv)" -o table
az monitor diagnostic-settings create --name to-law \
 --resource "$(az webapp show -n app-orders-prod -g rg-orders-prod --query id -o tsv)" \
 --workspace "$(az monitor log-analytics workspace show -n law-orders -g rg-orders-prod --query id -o tsv)" \
 --logs '[{"category":"AppServiceHTTPLogs","enabled":true}]'

# the query you will actually use: 5xx by path, last hour
az monitor log-analytics query --workspace "$(az monitor log-analytics workspace show -n law-orders -g rg-orders-prod --query customerId -o tsv)" \
 --analytics-query "AppServiceHTTPLogs | where TimeGenerated > ago(1h) | where ScStatus >= 500 | summarize n=count() by CsUriStem | order by n desc" -o table

# an alert on the symptom, with somewhere for it to go
az monitor action-group create --name ag-oncall --resource-group rg-orders-prod --short-name oncall \
 --email oncall example.com
az monitor metrics alert create --name app-5xx --resource-group rg-orders-prod \
 --scopes "$(az webapp show -n app-orders-prod -g rg-orders-prod --query id -o tsv)" \
 --condition "total Http5xx > 20" --window-size 5m --action ag-oncall""",
 "lang": "bash"},
 {"name": "Cost: reservations, hybrid benefit and the bill",
 "body": """Azure bills per resource, and the three levers that change the number most are commitment, licensing and sizing. Reservations and savings plans commit to one or three years for 30 to 60 percent off compute you know you will run. Azure Hybrid Benefit reuses existing Windows Server and SQL Server licences, which can halve the cost of a VM or a database. Right-sizing is the same discipline as anywhere: look at the 95th percentile of CPU and memory over four weeks, not the average. Two Azure-specific traps: a stopped (deallocated) VM does not bill compute, but a merely stopped VM does, and managed disks bill whether or not anything is attached. Cost Management has budgets, and a budget alert on the subscription is the cheapest guardrail you will ever add.""",
 "code": r"""# what this subscription spends, by resource group
az consumption usage list --start-date 2026-12-01 --end-date 2026-12-28 \
 --query "[].{rg:resourceGroup, cost:pretaxCost, meter:meterId}" -o table

# the VMs that are "stopped" but still billing
az vm list -d --query "[?powerState=='VM stopped'].{name:name, rg:resourceGroup}" -o table
az vm deallocate --name vm-old --resource-group rg-orders-prod   # this is the one that stops billing

# unattached disks are pure cost
az disk list --query "[?managedBy==null].{name:name, size:diskSizeGb, sku:sku.name, rg:resourceGroup}" -o table

az consumption budget create --budget-name orders-monthly --amount 3000 \
 --category cost --time-grain Monthly --resource-group rg-orders-prod""",
 "lang": "bash"},
 ],
 "worked": [
 {"title": "A web app that works locally and cannot reach storage in Azure",
 "problem": """A Node service deployed to App Service reads images from a storage account. Locally it works with a connection string. In Azure every request fails with an authorisation error, and the team's first move is to enable public access on the storage account, which fixes it and creates a security finding.""",
 "steps": [
 {"text": "Read the error for what it is: an authorisation failure from the storage data plane, not a network failure. Those have different fixes.",
  "code": r"""az webapp log tail --name app-orders-prod --resource-group rg-orders-prod
# 403 This request is not authorized to perform this operation. AuthorizationFailure""",
  "lang": "bash"},
 {"text": "Give the app an identity and a role on the specific account, rather than a key in an app setting.",
  "code": r"""az webapp identity assign --name app-orders-prod --resource-group rg-orders-prod
pid=$(az webapp identity show --name app-orders-prod --resource-group rg-orders-prod --query principalId -o tsv)
az role assignment create --assignee-object-id "$pid" --assignee-principal-type ServicePrincipal \
 --role "Storage Blob Data Reader" \
 --scope $(az storage account show -n stordersprod -g rg-orders-prod --query id -o tsv)""",
  "lang": "bash"},
 {"text": "Change the client to use the identity, so there is no secret to rotate and no key to leak.",
  "code": r"""const { BlobServiceClient } = require("@azure/storage-blob");
const { DefaultAzureCredential } = require("@azure/identity");
const blob = new BlobServiceClient(
  "https://stordersprod.blob.core.windows.net", new DefaultAzureCredential());
// locally: az login, and the same code path works""",
  "lang": "js"},
 {"text": "Prove the path works with public access still disabled, which is the actual proof that the identity is doing the work.",
  "code": r"""az storage account show -n stordersprod -g rg-orders-prod \
 --query "{public:publicNetworkAccess, sharedKey:allowSharedKeyAccess}" -o table
curl -s -o /dev/null -w "%{http_code}\n" https://app-orders-prod.azurewebsites.net/healthz""",
  "lang": "bash"},
 ],
 "final": """A managed identity with one narrow role, no key in configuration, and public access still disabled. The next service that needs the same storage gets a role assignment, not a copied secret."""},
 {"title": "A Container Apps revision that took traffic before it was ready",
 "problem": """A new revision of an API is deployed and the error rate spikes for ninety seconds. The container starts fast but the first request triggers a JIT warm-up that takes twenty seconds, and Container Apps sent traffic as soon as the process was listening.""",
 "steps": [
 {"text": "Separate readiness from liveness: the process listening is not the same as the app being able to serve.",
  "code": r"""app.get("/healthz", (req, res) => res.send("ok"));          // liveness: process is up
app.get("/readyz", async (req, res) => {
  const ok = await db.query("select 1").then(() => true).catch(() => false);
  res.status(ok ? 200 : 503).send(ok ? "ready" : "warming");
});""",
  "lang": "js"},
 {"text": "Point the ingress probes at readiness, and give the revision time before it counts as healthy.",
  "code": r"""az containerapp update --name orders-api --resource-group rg-orders-prod \
 --revision-suffix v43 --set-env-vars ENV=prod
# probes are set in the template:
# probes: [{type: Readiness, httpGet: {path: /readyz, port: 8080}, initialDelaySeconds: 5, periodSeconds: 5}]""",
  "lang": "bash"},
 {"text": "Warm the expensive part at startup rather than on the first request, so the readiness probe fails until the work is done.",
  "code": r"""async function warm() {
  await db.query("select 1");                 // open the pool
  await loadFeatureFlags();                   // cache the config
  await compileTemplates();                   // the expensive JIT path
}
warm().then(() => { ready = true; app.listen(8080); });""",
  "lang": "js"},
 {"text": "Deploy as a canary and watch the new revision's own error rate before shifting all the traffic.",
  "code": r"""az containerapp ingress traffic set --name orders-api --resource-group rg-orders-prod \
 --revision-weight orders-api--v42=90 orders-api--v43=10
az monitor metrics list --resource "$(az containerapp show -n orders-api -g rg-orders-prod --query id -o tsv)" \
 --metric Requests --filter "StatusCode eq 500" -o table""",
  "lang": "bash"},
 ],
 "final": """A readiness probe that means something, warm-up before listening, and a canary that gets ten percent before it gets everything. The deploy that caused ninety seconds of errors now causes none."""},
 {"title": "A storage bill that doubled because of one setting",
 "problem": """The monthly storage bill goes from 400 to 900 dollars with no growth in users. Blob storage looks flat. Nobody knows which of the four services inside the account is responsible.""",
 "steps": [
 {"text": "Break the cost down by meter, not by resource, because one storage account bills for several meters.",
  "code": r"""az consumption usage list --start-date 2026-11-01 --end-date 2026-12-01 \
 --query "[?contains(meterId, 'Storage')].{meter:meterName, cost:pretaxCost, qty:quantity}" -o table""",
  "lang": "bash"},
 {"text": "Find the transactions, not the bytes: a small object read a million times is a transaction bill, not a storage bill.",
  "code": r"""az monitor metrics list --resource "$(az storage account show -n stordersprod -g rg-orders-prod --query id -o tsv)" \
 --metric Transactions --interval PT1H -o table
# 1.2M transactions a day from one container: a polling loop reading a status file every second""",
  "lang": "bash"},
 {"text": "Fix the access pattern rather than the tier: the poller becomes a queue message, and the status file stops being read a million times a day.",
  "code": r"""az storage queue create --name status-updates --account-name stordersprod --auth-mode login
# the writer enqueues; the reader long-polls instead of spinning on a blob""",
  "lang": "bash"},
 {"text": "Put a lifecycle rule and a budget alert in place so the next surprise is bounded.",
  "code": r"""az storage account management-policy create --account-name stordersprod \
 --resource-group rg-orders-prod --policy @lifecycle.json
az consumption budget create --budget-name storage-monthly --amount 500 \
 --category cost --time-grain Monthly --resource-group rg-orders-prod""",
  "lang": "bash"},
 ],
 "final": """A bill that is explained by a meter, an access pattern that stopped generating a million transactions a day, and a budget alert that fires at 500 dollars rather than after the invoice."""},
 ],
 "mistakes": [
 {"title": "Assigning Contributor at the subscription",
 "wrong": r"""az role assignment create --assignee dev@example.com \
 --role Contributor --scope /subscriptions/00000000-0000-0000-0000-000000000000""",
 "right": r"""az role assignment create --assignee dev@example.com \
 --role "Website Contributor" \
 --scope /subscriptions/00000000-0000-0000-0000-000000000000/resourceGroups/rg-orders-dev""",
 "why": """Contributor at the subscription can create any resource in any resource group, including public storage, open network security groups and new identities, and it applies to resource groups that do not exist yet. Scoping the role to the resource group the person actually deploys into keeps the blast radius to one environment."""},
 {"title": "Putting a client secret in app settings",
 "wrong": r"""az webapp config appsettings set --name app-orders-prod --resource-group rg-orders-prod \
 --settings STORAGE_KEY="DefaultEndpointsProtocol=https;AccountName=...;AccountKey=abc123...\"""",
 "right": r"""az webapp identity assign --name app-orders-prod --resource-group rg-orders-prod
az role assignment create --assignee-object-id "$(az webapp identity show -n app-orders-prod -g rg-orders-prod --query principalId -o tsv)" \
 --assignee-principal-type ServicePrincipal --role "Storage Blob Data Contributor" \
 --scope "$(az storage account show -n stordersprod -g rg-orders-prod --query id -o tsv)\"""",
 "why": """An account key is full control of the storage account, it never expires, and it appears in deployment logs, support bundles and anyone's portal session. A managed identity has no secret to leak and its permissions are a role assignment you can see and revoke."""},
 {"title": "Opening the firewall to your own IP to debug",
 "wrong": r"""az storage account update -n stordersprod -g rg-orders-prod \
 --public-network-access Enabled --bypass AzureServices
# and then "0.0.0.0/0" because the client IP kept changing""",
 "right": r"""az network private-endpoint create --name pe-storders --resource-group rg-orders-prod \
 --vnet-name vnet-orders --subnet snet-pe \
 --private-connection-resource-id "$(az storage account show -n stordersprod -g rg-orders-prod --query id -o tsv)" \
 --group-id blob --connection-name conn-storders
# and for a developer, a tunnel through the bastion, not a hole in the firewall""",
 "why": """Allowing your client IP is a one-way door: it stays enabled, it changes when the office IP changes, and the next person widens it to 0.0.0.0/0. A private endpoint plus private DNS gives the application a working path and leaves the public endpoint off, which is the state an auditor wants to see."""},
 {"title": "Treating a stopped VM as a stopped bill",
 "wrong": r"""az vm stop --name vm-old --resource-group rg-orders-prod
# "we stopped it" -- the compute meter keeps running""",
 "right": r"""az vm deallocate --name vm-old --resource-group rg-orders-prod
az vm list -d --query "[?powerState=='VM stopped'].{name:name, rg:resourceGroup}" -o table
az disk list --query "[?managedBy==null].{name:name, size:diskSizeGb}" -o table""",
 "why": """A stopped VM keeps its allocation and its billing; only deallocate releases the compute. Disks bill whether or not they are attached, so the tidy-up is two lists: VMs that are stopped rather than deallocated, and disks attached to nothing."""},
 {"title": "Deploying with no what-if",
 "wrong": r"""az deployment group create --resource-group rg-orders-prod --template-file main.bicep
# and reading the output afterwards to see what changed""",
 "right": r"""az deployment group what-if --resource-group rg-orders-prod \
 --template-file main.bicep --parameters env=prod
az deployment group create --resource-group rg-orders-prod \
 --template-file main.bicep --parameters env=prod --name deploy-20261228""",
 "why": """A template that replaces rather than updates a resource can take a service down, and the deployment output says "succeeded" either way. what-if shows the creates, modifies and deletes before they happen, and in CI it is the review that catches the accidental deletion."""},
 ],
 "interview": [
 {"q": "Explain the difference between a tenant, a subscription and a resource group, and which one a role assignment should target.",
 "a": """A tenant is the identity directory. A subscription is the billing and quota container inside the tenant. A resource group is a lifecycle folder inside a subscription. Role assignments target a scope: management group, subscription, resource group or resource, and they inherit downward. The right target is the narrowest scope that lets the person do their job, which for a developer deploying one application is the resource group for that environment, not the subscription."""},
 {"q": "What is the difference between a service principal, a managed identity and an app registration?",
 "a": """An app registration is the definition of an application in Entra ID: its permissions, redirect URIs and credentials. A service principal is the instance of that application in a tenant, and it is what role assignments point at. A managed identity is a service principal whose credentials Azure creates, rotates and hides, available only to the resource it is attached to. Use a managed identity for anything running in Azure, and an app registration with a certificate for anything outside it."""},
 {"q": "How do availability zones differ from availability sets, and when do you use each?",
 "a": """An availability set spreads VMs across fault domains and update domains inside one data centre, protecting against a rack failure and a planned host update. Zones are separate data centres in a region, protecting against the loss of a building. Use zones for anything that must survive a data centre failure, which is most production workloads, and an availability set only where the region has no zones or the workload is legacy. A zone-redundant service is stronger than either, and cheaper to operate than doing it yourself."""},
 {"q": "A deployment to App Service needs to be zero-downtime. What do you do?",
 "a": """Deploy to a staging slot, warm it up, then swap. The swap is a load balancer switch, so there is no period where the app is down, and swapping back is the rollback. The details that matter: app settings marked as slot settings so they do not swap, a warm-up path so the staging slot is serving before the swap, and a health check configured so a bad slot fails fast."""},
 {"q": "Why would you choose Container Apps over AKS, and what do you lose?",
 "a": """Container Apps when you want containers with scale to zero, revisions and traffic splitting without owning a cluster. You lose the Kubernetes API: no custom controllers, no daemonsets, no privileged networking, and less control over ingress and scheduling. AKS is the answer when you need those, or when the team already runs Kubernetes and wants one platform. The cost comparison usually favours Container Apps at low traffic and AKS at high steady traffic."""},
 {"q": "How do private endpoints change the way you design access to PaaS services?",
 "a": """The service gets a private IP in your subnet and you disable public network access, so reachability is a network question rather than a firewall allow-list question. That means private DNS zones must resolve the service name to that private IP for every client, including on-premise through a VPN or ExpressRoute. The failure mode is DNS: the endpoint exists, the app resolves the public name, and the connection is refused, which looks like a network outage until you check the zone."""},
 {"q": "Design a database layer for an application that must be fast in Mumbai and Frankfurt.",
 "a": """If the access pattern is a key lookup by customer and the data can be partitioned by customer, Cosmos DB with a partition key of customer id, session consistency and multi-region writes gives low latency in both regions, with the cost of conflict handling. If the application needs joins and transactions across entities, Azure SQL with a geo-replica and read routing to the nearest replica, accepting that writes go to the primary region. The decision is the access pattern, not the brand, and the partition key is the design."""},
 {"q": "The bill doubled. Walk me through how you would find out why.",
 "a": """Start with cost by resource group and by meter over the two months, which separates growth from a change. Then by resource for the top three lines. Then the specific metric: transactions for storage, DTUs or vCores for SQL, egress for bandwidth. In Azure the common causes are a stopped-but-not-deallocated VM, unattached disks, a log analytics workspace ingesting everything, and a premium tier introduced by a deployment. Then a budget alert and a tag convention so the next one is attributable."""},
 {"q": "What does a Bicep deployment actually do, and what is the default mode?",
 "a": """It resolves the template into a set of resource declarations and applies them at the target scope through Azure Resource Manager, which handles the ordering through dependencies. The default mode is incremental: resources in the group that are not in the template are left alone, which is different from complete mode, where they are deleted. Updates are per resource type, so some changes are in-place and some replace the resource, and what-if is how you see which before you apply."""},
 {"q": "How do you page someone about a problem without paging them about every CPU spike?",
 "a": """Alert on symptoms users feel: error rate, latency at p99, availability. Put CPU, memory and disk on a dashboard for diagnosis. Use action groups with severity levels so a warning goes to a channel and only a service-down condition pages. Add a maintenance window for known work and a suppression for deployments, or the on-call rotation learns to ignore the pager, which is worse than having no alerts."""},
 ],
 "practice": [
 {"task": "Create a subscription-level layout: two resource groups (dev and prod), a role assignment scoped to each, and a policy that denies public blob access in prod only.",
 "good": """You can show the two scopes, the effective permissions for one identity in each, and a denied create in prod with the policy name in the error. You can explain why the assignment was not made at the subscription."""},
 {"task": "Deploy an app to Container Apps with a readiness probe, a canary revision and a scale-to-zero configuration, then measure the cold start.",
 "good": """A revision that receives ten percent of traffic, a readiness probe that actually gates traffic, and a measured cold-start number with the minimum replica count you chose as a result."""},
 {"task": "Move one service from a connection string to a managed identity with a private endpoint, and prove the public endpoint is off.",
 "good": """The app reads the storage account with DefaultAzureCredential, public network access is Disabled, private DNS resolves the blob endpoint to a 10.x address, and you can show the exact 403 you get when you try the public name from outside."""},
 {"task": "Explain a real Azure bill: pick a subscription, break it down by meter, and name the three resources responsible for 80 percent of it.",
 "good": """A table with resource, meter, cost and a one-line explanation of what drives it, plus the one change you would make and the estimated saving. You can say which line item you could not explain, because that is the one to investigate next."""},
 ],
 "next": [
 ["Azure architecture center", "https://learn.microsoft.com/en-us/azure/architecture/"],
 ["Azure subscription and resource group best practices", "https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/azure-best-practices/"],
 ["Managed identities for Azure resources", "https://learn.microsoft.com/en-us/entra/identity/managed-identities-azure-resources/overview"],
 ["Azure Container Apps overview", "https://learn.microsoft.com/en-us/azure/container-apps/overview"],
 ["Kusto Query Language (KQL) reference", "https://learn.microsoft.com/en-us/kusto/query/"],
 ["Azure Well-Architected Framework: cost optimization", "https://learn.microsoft.com/en-us/azure/well-architected/cost-optimization/"],
 ],
}


# EXTRA-BLOCK: page-owned extras, read by scripts/build_pages.py
VIDEOS = {
 "Tenants, subscriptions and resource groups": {
  "id": "4KMzh3AEjck",
  "title": "Azure Hierarchy | Tenant vs Management Group vs Subscription vs Resource Group (Beginner Guide)",
  "channel": "Cloud With Aarya",
  "length": "12:02",
  "views": "5.5K",
  "why": "Twelve minutes on the four-level hierarchy with a diagram you can redraw afterwards, and the examples are subscriptions that exist for a reason rather than a list of definitions. The clearest explanation of where a role assignment lands."
 },
 "Entra ID: the identity you actually authenticate": {
  "id": "0qZzcK1mHwA",
  "title": "Microsoft Entra ID Beginner's Tutorial (Azure Active Directory)",
  "channel": "Microsoft Mechanics",
  "length": "12:55",
  "views": "511K",
  "why": "Microsoft's own beginner's tutorial, and the only one worth watching on this topic: users, groups, app registrations and conditional access, in the product. It is long because the product is, and it is the vocabulary every Azure doc assumes."
 },
 "VMs, scale sets and availability zones": {
  "id": "OykMc6wKMJY",
  "title": "Azure Master Class v2 - Module 7 - VM and VMSS",
  "channel": "John Savill's Technical Training",
  "length": "2:09:33",
  "views": "68K",
  "why": "John Savill's VM and VMSS module: the section from about forty minutes in covers scale sets, zones and orchestration modes properly, from the person who explains Azure's trade-offs most accurately. It is long, and it is the right reference for this concept."
 },
 "App Service, Container Apps and AKS": {
  "id": "0HwQfsa03K8",
  "title": "The ONLY Azure Container Apps video you need in 2024",
  "channel": "Microsoft DevRadio",
  "length": "5:29",
  "views": "30K",
  "why": "Five minutes from Microsoft on the container hosting options, with the trade-off stated plainly. Short enough to watch before the design meeting rather than after it."
 },
 "Virtual Network: subnets, NSGs and private endpoints": {
  "id": "ZJYE4kDt7e0",
  "title": "Azure VNET and Subnets | Azure for beginners (AZ-900) | EP19",
  "channel": "The Tech BlackBoard",
  "length": "12:15",
  "views": "18K",
  "why": "Builds a VNet with subnets and an NSG in the portal, which is the fastest way to see how the rule order actually behaves. The AZ-900 framing keeps it at the level this page needs."
 },
 "Storage accounts and the four services inside": {
  "id": "_Qlkvd4ZQuo",
  "title": "AZ-900 Episode 11 | Azure Storage Services | Blob, Queue, Table, Files, Disk and Storage Tiers",
  "channel": "Adam Marczak - Azure for Everyone",
  "length": "19:25",
  "views": "596K",
  "why": "Twenty minutes that cover blob, file, queue and table properly, including redundancy and tiers. The most-watched explanation for a reason: it is the one that makes the account-level choices make sense."
 },
 "ARM, Bicep and what a deployment actually does": {
  "id": "mKG5d9rnaYg",
  "title": "Azure Bicep Crash Course | Step by Step | All in One",
  "channel": "Kamal Rathnayake - MVP",
  "length": "14:35",
  "views": "49K",
  "why": "A full crash course that writes real Bicep, from a resource group to a linked deployment. Watch the first half before your first template and the second half before your first module."
 },
 "Azure Monitor, Log Analytics and KQL": {
  "id": "92oJ20XeQso",
  "title": "Querying Azure Log Analytics (with KQL)",
  "channel": "Dustin Vannoy",
  "length": "17:57",
  "views": "24K",
  "why": "A practical KQL session: tables, where, summarize, and reading a result. The query patterns are the same ones you will use at 2am."
 }
}
COMPANY = [
 {
  "title": "A hospital group's appointment platform",
  "context": "A hospital group runs outpatient scheduling for eleven hospitals. Patients book through a web app, staff use a desktop client, and the platform integrates with each hospital's HIS over a VPN. Peak is Monday morning at 9am, when 400 staff log in at once and the booking queue fills with 20,000 requests in ten minutes.",
  "flow": [
   {
    "step": "One subscription for production, one per non-production environment, and resource groups per component, so a policy on prod cannot be defeated by a resource created in a sandbox.",
    "code": "az group create --name rg-appt-prod --location centralindia --tags env=prod owner=clinical-it\naz group create --name rg-appt-dev --location centralindia --tags env=dev owner=clinical-it\naz policy assignment create --name deny-public-blob --scope /subscriptions/$PROD_SUB \\\n --policy $(az policy definition show -n \"deny-public-blob\" --query id -o tsv)",
    "lang": "bash"
   },
   {
    "step": "Put the booking API on App Service with a staging slot, and the queue workers on a scale set that scales on queue depth rather than CPU, because the work is I/O bound.",
    "code": "az webapp deployment slot create --name app-appt-prod --resource-group rg-appt-prod --slot staging\naz monitor autoscale rule create --resource-group rg-appt-prod --autoscale-name autoscale-workers \\\n --condition \"ApproximateMessageCount > 500 total 5m\" --scale out 2",
    "lang": "bash"
   },
   {
    "step": "Keep the HIS integration behind a private endpoint and a firewall, never a public IP with an allow-list, because the hospital networks change addresses without notice.",
    "code": "az network private-endpoint create --name pe-his-gw --resource-group rg-appt-prod \\\n --vnet-name vnet-appt --subnet snet-integration \\\n --private-connection-resource-id \"$(az network vnet-gateway show -n gw-his -g rg-net --query id -o tsv)\" \\\n --group-id something --connection-name conn-his",
    "lang": "bash"
   },
   {
    "step": "Send application logs and metrics to one Log Analytics workspace, and alert on booking failure rate and queue age, not on CPU.",
    "code": "az monitor diagnostic-settings create --name to-law \\\n --resource \"$(az webapp show -n app-appt-prod -g rg-appt-prod --query id -o tsv)\" \\\n --workspace \"$(az monitor log-analytics workspace show -n law-appt -g rg-appt-prod --query id -o tsv)\" \\\n --logs '[{\"category\":\"AppServiceHTTPLogs\",\"enabled\":true}]'",
    "lang": "bash"
   },
   {
    "step": "Reserve capacity for the Monday peak and let the rest float: a reservation on the baseline, autoscale above it, and a budget alert that fires before the month ends.",
    "code": "az consumption budget create --budget-name appt-monthly --amount 4000 \\\n --category cost --time-grain Monthly --resource-group rg-appt-prod",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "Monday at 9:05 the booking API returns 503s for four minutes and staff start phoning the helpdesk.",
    "why": "The App Service plan was scaled on CPU, and the bottleneck was the database connection pool. CPU stayed under 40 percent while every request waited for a connection, so autoscale never fired and the threads queued until the platform returned 503.",
    "fix": "Scale on the signal that saturates: request queue length or connection wait time, plus a minimum instance count sized for the Monday peak. Move long-running report queries to a read replica, and add a slot-swap deploy so the peak never coincides with a cold start."
   },
   {
    "what": "A patient sees another patient's appointment details in the confirmation page.",
    "why": "The confirmation endpoint took an appointment id from the URL and returned the row without checking that it belonged to the signed-in patient. The id was sequential, so a refresh with a changed number walked the table.",
    "fix": "Authorization on the resource, not on the route: the query filters by the authenticated patient id, and an unowned id returns 404 rather than 403 so it does not confirm existence. Unguessable ids as a second layer, and an audit query over the logs for every access to another patient's record."
   },
   {
    "what": "The monthly bill jumps by 40 percent and nobody deployed anything.",
    "why": "A diagnostic setting added to every resource group sent verbose logs to Log Analytics, which bills by ingestion. The workspace went from 40 GB a month to 400 GB, and the cost landed in a different line item than the change.",
    "fix": "Send only the categories you query to Log Analytics, route the rest to a storage account for retention, set a daily cap on the workspace, and alert on ingestion volume as a metric. Then a budget alert at 80 percent of the expected monthly spend."
   }
  ],
  "question": "Monday 9am is your peak and it is also when every hospital's IT team does maintenance. What in the design decides whether that coincidence is an incident?"
 },
 {
  "title": "A fintech's payment reconciliation service",
  "context": "A lending platform reconciles 200,000 transactions a night against three payment partners. The service runs on AKS because the team already runs Kubernetes, the ledger is Azure SQL with zone redundancy, and the reconciliation output must be reproducible for seven years because the regulator asks.",
  "flow": [
   {
    "step": "Run the batch as a Kubernetes job on AKS, with the ledger in Azure SQL Business Critical and zone redundancy on, because a zone failure during the batch is a missed regulatory deadline.",
    "code": "az sql db create --resource-group rg-ledger-prod --server sql-ledger-prod \\\n --name ledger --service-objective BC_Gen5_4 --zone-redundant --backup-storage-redundancy Geo",
    "lang": "bash"
   },
   {
    "step": "Pull partner files into Blob storage with immutable storage enabled, so the input of every run is provably the input that was used.",
    "code": "az storage container immutability-policy create --account-name stledgerprod \\\n --container-name partner-files --period 2555 --allow-protected-append-writes false",
    "lang": "bash"
   },
   {
    "step": "Make the job idempotent and resumable with a run id and a high-water mark, because a node eviction mid-batch is normal on a shared cluster.",
    "code": "create table recon_runs (\n  run_id uniqueidentifier primary key,\n  started_at datetime2 not null default sysutcdatetime(),\n  through_txn_id bigint null\n);\n-- each page of 5000 updates the mark in the same transaction as its inserts",
    "lang": "sql"
   },
   {
    "step": "Keep credentials off the pods: a workload identity federated to Entra ID, so the SQL connection uses a token and there is no secret in the cluster.",
    "code": "az identity create --name id-recon --resource-group rg-ledger-prod\naz aks update --name aks-ledger --resource-group rg-ledger-prod \\\n --enable-workload-identity --enable-oidc-issuer",
    "lang": "bash"
   },
   {
    "step": "Alert on the outcome of the batch, not on its infrastructure: a run that has not finished by 4am is the only alert that matters.",
    "code": "az monitor scheduled-query create --name recon-not-finished --resource-group rg-ledger-prod \\\n --scopes \"$(az monitor log-analytics workspace show -n law-ledger -g rg-ledger-prod --query id -o tsv)\" \\\n --condition-query \"AppTraces | where Message has 'recon_complete' | where TimeGenerated > ago(8h) | summarize n=count() | where n == 0\" \\\n --evaluation-frequency 30m --severity 1",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "The reconciliation misses a partner's file and the batch completes with 8,000 unmatched transactions.",
    "why": "The job treated a missing file as an empty file: the download step swallowed the 404 and the batch ran on nothing, producing a clean-looking run with no matches.",
    "fix": "A run cannot start until every partner file for the date is present, verified by size and checksum, and a missing file fails the job loudly before any work happens. The completion metric is \"files verified and rows matched\", not \"job exited zero\"."
   },
   {
    "what": "A node is evicted at 3am and 12,000 transactions are reconciled twice.",
    "why": "The job's write was not idempotent and it restarted from the beginning, inserting a second reconciliation row for every transaction it had already handled.",
    "fix": "A unique constraint on (run_id, transaction_id), a high-water mark committed with each page, and a restart that resumes from the mark. The duplicate insert then fails on the constraint rather than doubling the ledger."
   },
   {
    "what": "The auditor asks for the exact input and output of a run from fourteen months ago.",
    "why": "Partner files were deleted after 90 days by a lifecycle rule, and the reconciliation output lived in a table that is truncated monthly.",
    "fix": "Immutable blob retention for seven years on the input container, an append-only output table partitioned by run date, and a monthly export to cold storage with a documented restore path. The retention policy is a compliance requirement, not a cost decision."
   }
  ],
  "question": "The regulator wants to know that a run produced the number it produced. What has to be true about the input, the code and the output for that answer to exist two years later?"
 }
]
PROJECTS = [
 {
  "title": "A subscription layout with guardrails you have tested",
  "brief": "Build the layout you would actually run: two resource groups, a policy that denies public blob access in production only, a role assignment scoped to the right level, and a budget alert. Then try to break each guardrail and record the error.",
  "time": "An afternoon",
  "stack": "Azure CLI, a free-tier subscription, Azure Policy, Cost Management",
  "steps": [
   {
    "text": "Create the groups with a naming and tagging convention, and a policy assignment at the production scope only.",
    "code": "az group create --name rg-demo-prod --location centralindia --tags env=prod owner=you\naz group create --name rg-demo-dev --location centralindia --tags env=dev owner=you\naz policy assignment create --name deny-public-blob --resource-group rg-demo-prod \\\n --policy \"deny-public-blob\" --enforcement-mode Default",
    "lang": "bash"
   },
   {
    "text": "Assign a narrow role at the resource group, not the subscription, and check the effective permissions.",
    "code": "az role assignment create --assignee you@example.com --role \"Website Contributor\" \\\n --resource-group rg-demo-prod\naz role assignment list --assignee you@example.com --all \\\n --query \"[].{role:roleDefinitionName, scope:scope}\" -o table",
    "lang": "bash"
   },
   {
    "text": "Try to create a public bucket in prod and a normal one in dev, and capture both results.",
    "code": "az storage account create --name stdemopublic --resource-group rg-demo-prod \\\n --sku Standard_LRS --allow-blob-public-access true\n# RequestDisallowedByPolicy: public blob access is denied in this scope\n\naz storage account create --name stdemodevpublic --resource-group rg-demo-dev \\\n --sku Standard_LRS --allow-blob-public-access true   # allowed in dev, on purpose",
    "lang": "bash"
   },
   {
    "text": "Add a budget that fires at 50 and 90 percent, so the guardrail has a cost side too.",
    "code": "az consumption budget create --budget-name demo-monthly --amount 50 \\\n --category cost --time-grain Monthly --resource-group rg-demo-prod",
    "lang": "bash"
   }
  ],
  "done": [
   "A denied create in prod with the policy name in the error, and the same create succeeding in dev",
   "An effective permission list that shows the narrow role at the narrow scope",
   "A budget alert you triggered by lowering the amount to something you had already spent"
  ],
  "learn": "That a guardrail is a policy at a scope, not a review process, and that the error message is the documentation the next person will search for. You also learn where a role assignment inherits from, which is the source of most Azure permission surprises."
 },
 {
  "title": "A Container Apps service with a canary and a measured cold start",
  "brief": "Deploy an API to Container Apps, add a readiness probe that actually gates traffic, split traffic between two revisions, and measure what scale-to-zero costs you in latency. Then set the minimum replicas from that number.",
  "time": "An evening",
  "stack": "Azure Container Registry, Container Apps, a small Node or Python API, Azure Monitor",
  "steps": [
   {
    "text": "Build and push, then deploy with scale-to-zero and an explicit readiness probe.",
    "code": "az acr build --registry acrdemo --image orders-api:v1 .\naz containerapp create --name orders-api --resource-group rg-demo-prod \\\n --environment env-demo --image acrdemo.azurecr.io/orders-api:v1 \\\n --target-port 8080 --ingress external --min-replicas 0 --max-replicas 10",
    "lang": "bash"
   },
   {
    "text": "Measure the cold start honestly: hit the service after ten quiet minutes and record the time to first byte.",
    "code": "sleep 600\nfor i in 1 2 3; do curl -s -o /dev/null -w \"%{time_total}\\n\" https://orders-api.example.azurecontainerapps.io/healthz; done\n# 6.42  0.31  0.29   -- the first request pays the container start",
    "lang": "bash"
   },
   {
    "text": "Set a minimum replica from the traffic pattern, and deploy the next version as a ten percent canary.",
    "code": "az containerapp update --name orders-api --resource-group rg-demo-prod --min-replicas 1\naz containerapp update --name orders-api --resource-group rg-demo-prod --image acrdemo.azurecr.io/orders-api:v2 --revision-suffix v2\naz containerapp ingress traffic set --name orders-api --resource-group rg-demo-prod \\\n --revision-weight orders-api--v1=90 orders-api--v2=10",
    "lang": "bash"
   },
   {
    "text": "Watch the new revision's errors before shifting the rest of the traffic.",
    "code": "az monitor metrics list --resource \"$(az containerapp show -n orders-api -g rg-demo-prod --query id -o tsv)\" \\\n --metric Requests --filter \"StatusCode eq 500\" -o table",
    "lang": "bash"
   }
  ],
  "done": [
   "A measured cold-start number and a minimum replica count chosen from it",
   "A canary at ten percent with its own error rate visible before the full shift",
   "A readiness probe that fails while the app warms up, proven by deploying a deliberately slow build"
  ],
  "learn": "What scale-to-zero really costs, and why readiness is a property of your app rather than of the platform. You also learn that a revision is the unit of traffic, which makes canary deploys cheap."
 },
 {
  "title": "A managed identity and private endpoint migration",
  "brief": "Take a service that uses a storage connection string with a public endpoint, and move it to a managed identity with a private endpoint and private DNS. Prove the public path is closed and the private path works.",
  "time": "A weekend",
  "stack": "App Service or Container Apps, Storage, Private Link, Private DNS, Azure CLI",
  "steps": [
   {
    "text": "Create the identity and grant it a data-plane role on the account, before changing any code.",
    "code": "az webapp identity assign --name app-demo --resource-group rg-demo-prod\npid=$(az webapp identity show --name app-demo --resource-group rg-demo-prod --query principalId -o tsv)\naz role assignment create --assignee-object-id \"$pid\" --assignee-principal-type ServicePrincipal \\\n --role \"Storage Blob Data Contributor\" \\\n --scope \"$(az storage account show -n stdemoprod -g rg-demo-prod --query id -o tsv)\\\"",
    "lang": "bash"
   },
   {
    "text": "Create the private endpoint and the private DNS zone, and link it to the virtual network.",
    "code": "az network private-endpoint create --name pe-stdemo --resource-group rg-demo-prod \\\n --vnet-name vnet-demo --subnet snet-pe \\\n --private-connection-resource-id \"$(az storage account show -n stdemoprod -g rg-demo-prod --query id -o tsv)\" \\\n --group-id blob --connection-name conn-stdemo\naz network private-dns link vnet create --resource-group rg-demo-prod --zone-name privatelink.blob.core.windows.net \\\n --name link-demo --virtual-network vnet-demo --registration-enabled false",
    "lang": "bash"
   },
   {
    "text": "Switch the application to DefaultAzureCredential and remove the connection string from configuration.",
    "code": "const { DefaultAzureCredential } = require(\"@azure/identity\");\nconst { BlobServiceClient } = require(\"@azure/storage-blob\");\nconst client = new BlobServiceClient(\"https://stdemoprod.blob.core.windows.net\", new DefaultAzureCredential());",
    "lang": "js"
   },
   {
    "text": "Close the public endpoint and prove both directions: private works, public is refused.",
    "code": "az storage account update -n stdemoprod -g rg-demo-prod --public-network-access Disabled\nnslookup stdemoprod.blob.core.windows.net   # from inside the VNet: 10.20.2.4\ncurl -s -o /dev/null -w \"%{http_code}\\n\" https://stdemoprod.blob.core.windows.net/media/hero.jpg   # from the internet: 403",
    "lang": "bash"
   }
  ],
  "done": [
   "No connection string or account key anywhere in the app configuration",
   "Public network access disabled, and a 403 from outside proving it",
   "Private DNS resolving the storage name to a private IP from inside the network"
  ],
  "learn": "How private endpoints move a security boundary from a firewall rule to a network, and why DNS is the part that breaks. You also learn that a managed identity makes the credential problem disappear instead of moving it."
 }
]
INTERVIEW_KINDS = [
 "fundamentals",
 "fundamentals",
 "practical",
 "system design",
 "practical",
 "debugging",
 "debugging",
 "system design",
 "practical",
 "practical"
]
DIAGRAMS = {
 "concept": {
  "Virtual Network: subnets, NSGs and private endpoints": {
   "svg": "<svg viewBox=\"0 0 360 356\" role=\"img\" aria-label=\"Internet or VNet client\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Internet or VNet client</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">resolves the service name to an address</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: public DNS resolves the public IP and the</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">connection is refused once public access is off</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Private DNS zone</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">privatelink.blob.core.windows.net to a 10.x address</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the zone is not linked to the VNet, so the</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">name resolves to the internet and nothing connects</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Private endpoint</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">a private IP in a dedicated subnet for one service</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the subnet has an NSG that blocks the</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">client, or the endpoint is in a different VNet</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Storage account</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">public network access disabled, accepts the private</text><text x=\"16\" y=\"345\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">path only</text></svg>",
   "caption": "The private path to a PaaS service, and the three places it silently stops working.",
   "steps": [
    {
     "box": "Client",
     "does": "resolves the storage hostname and connects to whatever address DNS returns",
     "sends": "a TLS connection to the resolved IP",
     "breaks": "a developer's laptop resolves the public name and concludes the service is broken, when the laptop is simply outside the private path"
    },
    {
     "box": "Private DNS zone",
     "does": "maps the service's public name to the private endpoint's IP for everyone linked to it",
     "sends": "a 10.x address instead of a public one",
     "breaks": "an unlinked zone is the classic failure: the endpoint exists, costs money, and nothing resolves to it"
    },
    {
     "box": "Private endpoint",
     "does": "puts a network interface with a private IP into a subnet, for one sub-resource of one service",
     "sends": "packets from the VNet to the service",
     "breaks": "an NSG on the endpoint subnet, or an endpoint in the wrong VNet, refuses traffic that looks correctly configured in the portal"
    },
    {
     "box": "Storage account",
     "does": "authorises the request by identity or key, independently of the network path",
     "sends": "a 200, or a 403 that says AuthorizationFailure",
     "breaks": "the network is fixed and the request still fails, because a managed identity needs a data-plane role, not a control-plane one"
    }
   ]
  }
 },
 "company": {
  "A hospital group's appointment platform": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Staff and patients\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Staff and patients</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">400 concurrent logins at 9am Monday</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the plan is scaled on CPU, which stays at 40</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">percent while requests queue</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">App Service, two slots</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">serves the booking API, swaps staging to prod</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a swap during the peak moves a cold instance</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">into production</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Azure SQL</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">appointments, availability, audit</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: report queries on the primary hold locks and</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">booking waits behind them</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Service Bus queue</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">booking confirmations and HIS sync, processed by</text><text x=\"16\" y=\"345\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">workers</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a poison message retries forever and blocks</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">the queue</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">HIS over private endpoint</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">the hospital system, reachable only inside the</text><text x=\"16\" y=\"443\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">network</text></svg>",
   "caption": "A booking platform on Azure, and the four places Monday morning becomes an incident.",
   "steps": [
    {
     "box": "Staff and patients",
     "does": "open sessions within a ten-minute window every Monday",
     "sends": "HTTPS requests to the booking API",
     "breaks": "the peak is predictable and still breaks systems sized on averages: the instance count must be sized for Monday 9am, not for Tuesday 3pm"
    },
    {
     "box": "App Service",
     "does": "runs the API, with a staging slot used for every deploy",
     "sends": "responses, and a warm instance after a swap",
     "breaks": "autoscale on CPU misses a connection-bound bottleneck, and a swap at 8:55 moves a cold app into the peak"
    },
    {
     "box": "Azure SQL",
     "does": "holds appointments and availability, zone redundant",
     "sends": "committed rows, and DTU or vCore consumption",
     "breaks": "a reporting query on the primary takes the booking pool with it: reports belong on a readable secondary or a replica"
    },
    {
     "box": "Service Bus",
     "does": "buffers confirmations and HIS sync so the API does not wait",
     "sends": "messages, with a delivery count and a dead-letter path",
     "breaks": "a poison message without a dead-letter queue blocks the subscription and every confirmation behind it stops"
    },
    {
     "box": "HIS integration",
     "does": "reaches the hospital system through a private endpoint",
     "sends": "HL7 or API calls inside the private network",
     "breaks": "the integration works from one VNet and not another because the private DNS zone is linked to only one of them, which looks like the hospital's fault"
    }
   ]
  }
 }
}

# the three standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Messaging: Service Bus and Event Hubs",
  "body": "Azure has two messaging products and they answer different questions. Service Bus is a broker for commands and work: queues for point-to-point, topics and subscriptions for publish-subscribe, with sessions for ordered processing per key, peek-lock so a consumer holds a message while working, dead-lettering after a delivery count, scheduled messages and transactions. Event Hubs is a stream for telemetry: partitions, consumer groups, a retention window measured in days, and throughput units or processing units that buy ingress and egress. The choice is about intent. If a message must be processed once by one worker and retried on failure, that is Service Bus. If events are a stream several consumers read at their own pace and may replay, that is Event Hubs. Both are at least once, so consumers deduplicate on a message id either way. The mistake that shows up in production is using Event Hubs as a work queue, which loses the per-message retry and dead-letter semantics, and using Service Bus as a high-volume telemetry pipe, which is expensive and throttles.",
  "code": r'''from azure.servicebus import ServiceBusClient, ServiceBusMessage
from azure.eventhub import EventHubProducerClient, EventData

# Service Bus: a command that one worker must complete, with retry and dead-lettering
with ServiceBusClient.from_connection_string(CONN) as client:
    with client.get_queue_sender("orders") as sender:
        sender.send_messages(ServiceBusMessage(
            body='{"order_id": "ord_01J8X4"}',
            message_id="ord_01J8X4",                     # the consumer dedupes on this
            session_id="customer-88",                    # ordered per customer
            time_to_live=3600))

    with client.get_queue_receiver("orders", max_wait_time=5) as receiver:
        for msg in receiver:
            try:
                handle(msg)
                receiver.complete_message(msg)            # only now is it gone
            except Exception:
                receiver.abandon_message(msg)             # redelivered, then dead-lettered

# Event Hubs: a telemetry stream, partitioned, read by several consumer groups
producer = EventHubProducerClient.from_connection_string(CONN, eventhub_name="clicks")
with producer:
    batch = producer.create_batch(partition_key="session-42")   # order within the partition
    batch.add(EventData('{"type": "view", "sku": "A1"}'))
    producer.send_batch(batch)''',
  "lang": "python"},
 {"name": "CI/CD with Azure DevOps",
  "body": "An Azure Pipeline is YAML in the repository: triggers, stages, jobs and steps, with artifacts passed between stages. The properties that matter are the same as anywhere, with Azure's own vocabulary. Service connections authenticate the pipeline to a subscription, and the version to insist on is workload identity federation, which removes the stored secret entirely. Variable groups hold configuration, with the secret values pulled from Key Vault through a variable group rather than typed into the UI. Environments are the deployment target with their own approvals and checks, so production promotion is gated by a person and by a branch policy rather than by a comment in a chat. Stages should build once and promote the same artifact, because rebuilding per environment is how the thing that was tested differs from the thing that shipped. And the agent matters: a Microsoft-hosted agent is clean and slow to start, a self-hosted agent is fast and needs patching, and anything that needs a private network needs the self-hosted one.",
  "code": r'''trigger:
  branches: { include: [ main ] }

variables:
  - group: orders-prod            # secrets come from Key Vault via this group
  - name: imageTag
    value: $(Build.BuildId)

stages:
  - stage: build
    jobs:
      - job: build
        steps:
          - task: Docker@2
            inputs: { command: buildAndPush, repository: orders, tags: $(imageTag) }
          - publish: $(Build.ArtifactStagingDirectory)
            artifact: drop

  - stage: deploy_prod
    dependsOn: build
    jobs:
      - deployment: deploy
        environment: production            # approvals and checks are configured here
        strategy:
          canary:
            increments: [10, 50]
            preDeploy:
              steps:
                - download: current
                  artifact: drop
            on:
              failure:
                steps:
                  - script: echo "rolling back to $(PreviousImageTag)"
''',
  "lang": "yaml"},
 {"name": "Hybrid connectivity (ExpressRoute and VPN)",
  "body": "Two ways to connect a datacentre or office to Azure, and the difference is who carries the traffic. A site-to-site VPN runs IPsec over the public internet: minutes to set up, cheap, encrypted, and subject to whatever the internet does that day. ExpressRoute is a private circuit through a connectivity provider: predictable latency, higher bandwidth, no internet exposure, weeks to provision, and priced by circuit and by egress. Most enterprises run both, with ExpressRoute as the primary path and a VPN as the failover, which is the configuration that survives a circuit cut. In Azure the pieces are a virtual network gateway in a dedicated gateway subnet, a local network gateway describing the on-premises address space, and connections between them. Two details decide whether it works. The address spaces must not overlap, because a gateway cannot route to a range it also owns. And DNS has to resolve the private zones on both sides, which is a private DNS zone linked to the virtual network, not a record in public DNS.",
  "code": r'''# a gateway subnet, a VPN gateway, and the on-premises range as a local gateway
az network vnet subnet create -g net -n GatewaySubnet --vnet-name core \
  --address-prefixes 10.0.255.0/27                    # the name must be exactly GatewaySubnet

az network public-ip create -g net -n vpn-ip --sku Standard --allocation-method Static
az network vnet-gateway create -g net -n core-vpn --vnet core --public-ip-addresses vpn-ip \
  --gateway-type Vpn --vpn-type RouteBased --sku VpnGw2 --asn 65515

az network local-gateway create -g net -n onprem --gateway-ip-address 203.0.113.9 \
  --local-address-prefixes 192.168.0.0/16 172.16.0.0/12

az network vpn-connection create -g net -n onprem-to-core \
  --vnet-gateway1 core-vpn --local-gateway2 onprem --shared-key "$PSK"

# ExpressRoute as the primary path, the VPN as failover, and private DNS linked to the VNet
az network vnet-gateway update -g net -n core-er --set "enableBgp=true"
az network private-dns link vnet create -g net -z internal.acme.com -n core-link \
  --virtual-network core --registration-enabled true''',
  "lang": "bash"},
]
