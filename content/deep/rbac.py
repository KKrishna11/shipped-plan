# -*- coding: utf-8 -*-
"""Deep page: RBAC."""

from diagrams import chain, steps

PAGE = {
 'title': 'RBAC',
 'standfirst': 'Role based access control is the easiest authorisation model to explain and the hardest to keep small. It starts as three roles and becomes forty, each one a slightly different shape of the same permission, and the person who understands it leaves. This page is about the model, where the check has to live, how roles survive a second tenant, and how to keep the table readable a year after launch.',
 'what': {
  'plain': 'RBAC assigns permissions to roles and roles to users. A permission is an action on a resource, such as invoice:read or member:invite. A role is a named bundle of permissions, such as admin or viewer. A user gets one or more roles, and the application checks the permission before doing the thing. The value is that you grant access by job function rather than by person, so adding someone is one assignment and removing them is one deletion. The cost is that roles multiply as soon as two customers want different shapes of the same job.',
  'picture': 'A product starts with three roles. A customer asks for a role that can invite users but not delete them, so billing_manager_with_invite appears. Six months later there are 38 roles, four of them differ by a single permission, nobody can say which one a new hire should get, and one of them grants delete on invoices because it was copied from admin and the checkbox was missed.',
  'aside': 'The interview version is usually about where the check goes: middleware, service, or query. The answer that lands is that the check has to be in the layer that owns the data, because a route level check is a check on the shape of the request rather than on the thing being touched.',
 },
 'why': {
  'problem': 'Authorisation fails in two directions and both are common. It fails open, where a new endpoint is added without a check and the default is allow, so a viewer can delete. It fails shut in a way nobody notices, where a role loses a permission during a refactor and a customer cannot do their job for a week before anyone reports it. Neither produces an exception, and both are found by a customer rather than by a test, unless the permission matrix is itself tested.',
  'before': 'Before roles, access was a boolean: admin or not. That works until the first customer needs a read only finance person, at which point every application grows an is_admin check in twenty places and a second boolean next to it, and the two disagree. Roles replaced the booleans with a table, and the discipline of naming permissions is what makes the table survive.',
  'aside': 'The engineering surface is the permission catalogue, the check function, and the cache. Get the catalogue right and roles stay small, because a permission that names an action and a resource can be combined without inventing a new role for every combination. Get the cache wrong and revocation takes fifteen minutes, which is the same as having no revocation at all.',
 },
 'concepts': [
  {'name': 'The model: users, roles, permissions',
   'body': 'Three tables and two joins, and the naming is what makes it work. A permission is a string of the form resource:action, where the resource is a noun the business uses and the action is a verb it uses: invoice:read, invoice:approve, member:invite, report:export. A role is a row with a name and a set of permissions. A user has roles, and in a multi-tenant system a user has roles within a tenant, which is a third dimension people forget until the second customer arrives. The check is a function that answers whether this subject may perform this action on this resource, and everything else in the system calls it. The discipline that keeps this maintainable is that permissions are code, reviewed like an API, and roles are data, editable by an administrator. If roles are code you ship a release to change a customer access. If permissions are data, an administrator can grant a permission that no code path checks, and the grant is a lie. Keep the catalogue in the repository and validate that every permission in the database exists in the catalogue at deploy time.',
   'code': '''CREATE TABLE permissions (name TEXT PRIMARY KEY);        -- invoice:read, invoice:approve
CREATE TABLE roles (id BIGSERIAL PRIMARY KEY, tenant_id TEXT, name TEXT NOT NULL);
CREATE TABLE role_permissions (
  role_id BIGINT REFERENCES roles(id) ON DELETE CASCADE,
  permission TEXT REFERENCES permissions(name),
  PRIMARY KEY (role_id, permission)
);
CREATE TABLE user_roles (
  user_id BIGINT, role_id BIGINT REFERENCES roles(id) ON DELETE CASCADE,
  PRIMARY KEY (user_id, role_id)
);''',
   'lang': 'sql'},
  {'name': 'RBAC versus ABAC',
   'body': 'RBAC answers who may do what. ABAC answers under which conditions, using attributes of the subject, the resource and the environment: an approver may approve an invoice only if it is under their limit, only during their shift, only if they are not the submitter. The two are not alternatives, they are layers, and the practical rule is to use roles for the shape of the job and attributes for the edges. A pure RBAC system ends up with a role per limit, which is role explosion. A pure ABAC system is a policy language nobody can read and a support burden where every access question is a debugging session. The combination that works is roles for the coarse decision and a small number of explicit attribute checks in the service that owns the data, such as separation of duties and amount thresholds. Keep the attribute checks few, named, and tested, and put them next to the code that enforces them rather than in a policy engine that nobody on the team can operate at 2am.',
   'code': '''// role for the shape of the job, attribute for the edge
function canApprove(user, invoice) {
  if (!user.permissions.has("invoice:approve")) return deny("missing_permission");
  if (invoice.submittedBy === user.id) return deny("separation_of_duties");
  if (invoice.amount > user.approvalLimit) return deny("over_limit");
  return allow();
}''',
   'lang': 'js'},
  {'name': 'ReBAC and when roles are not enough',
   'body': 'Relationship based access control answers a different question: may this person see this document because they are a member of the project the document belongs to. It is the model behind folder permissions and document sharing, and it exists because roles cannot express per object membership without a role per object. The shape is a graph: subjects, objects and relations, with a rule that a viewer of a folder is a viewer of everything in it. In practice you implement a small version of this with an ownership or membership table and a resolution function, and you only reach for a full engine when the graph has depth and inheritance that you cannot hand code. The warning sign that you need it is a roles table with a resource id in it, which is a membership relation pretending to be a role. The cost is that every check becomes a traversal, so you need caching and a way to answer the inverse question: who can see this document, which is the query that makes support and compliance work.',
   'code': '''-- membership as data, resolved at check time
CREATE TABLE memberships (
  subject_id BIGINT, object_type TEXT, object_id BIGINT, relation TEXT,
  PRIMARY KEY (subject_id, object_type, object_id, relation)
);
-- may user 42 view project 9?
SELECT 1 FROM memberships
WHERE subject_id = 42 AND object_type = 'project' AND object_id = 9
  AND relation IN ('owner','editor','viewer');''',
   'lang': 'sql'},
  {'name': 'Role explosion and how to avoid it',
   'body': 'Role explosion is what happens when every customer request becomes a new role. It is measurable: count roles and count the pairs of roles that differ by exactly one permission. If that number is large, the role set is a permission set wearing costumes. The causes are three. Roles that encode a person rather than a job, so you get priya_admin. Roles that encode a combination of two jobs, so you get finance_and_support. And roles that exist to grant one extra permission on top of a base role, which is what a role hierarchy or a composable permission set solves. The fixes are equally three. Give users multiple roles rather than combination roles, so a person who does two jobs has two. Separate the resource scope from the role, so manager is a role and which team they manage is a scope. And keep a permission level UI for the few customers who need it, which is a custom role, clearly labelled, with an owner and a review date. A custom role that nobody reviews becomes the role with delete on invoices.',
   'code': '''-- the query that tells you whether your roles are really permissions
WITH rp AS (SELECT role_id, array_agg(permission ORDER BY permission) AS perms FROM role_permissions GROUP BY 1)
SELECT a.role_id, b.role_id, a.perms
FROM rp a JOIN rp b ON a.role_id < b.role_id
WHERE cardinality(a.perms) = cardinality(b.perms) - 1
  AND a.perms <@ b.perms
ORDER BY 1, 2 LIMIT 50;''',
   'lang': 'sql'},
  {'name': 'Multi-tenant roles',
   'body': 'The moment there is a second customer, every role assignment needs a tenant, and the checks need to be incapable of crossing tenants. There are three shapes and they are not equivalent. A role per tenant, where roles belong to a tenant and a user is assigned within it, which is flexible and means a hundred tenants means a hundred role sets to audit. A global role catalogue with per tenant assignment, which is easier to reason about and does not let a customer invent their own roles. And a hybrid, where the catalogue is global and a tenant may create custom roles from a fixed permission list, which is what most B2B products end up shipping. Whichever you choose, the enforcement has to include the tenant in every query rather than checking it once at the edge, because the second query in a handler is where a cross tenant read happens. The pattern that prevents it is to make the tenant part of the data access layer signature, so a query without a tenant cannot be written, and to test it with two tenants and a request that tries to reach across.',
   'code': '''// the tenant is part of the accessor, not a filter someone remembers to add
function invoices(db, tenantId) {
  return {
    byId: (id) => db.one("SELECT * FROM invoices WHERE id = $1 AND tenant_id = $2", [id, tenantId]),
    list: () => db.any("SELECT * FROM invoices WHERE tenant_id = $1", [tenantId]),
  };
}
// and the check includes the tenant, so a global admin role cannot be a cross tenant read
assert(await can(user, "invoice:read", { tenantId: invoice.tenant_id }));''',
   'lang': 'js'},
  {'name': 'Multi-tenancy pitfalls',
   'body': 'Three failures account for most cross tenant incidents. The first is a check at the route level that verifies the user belongs to a tenant, and a handler that then queries by id only, so a valid user of tenant A reads tenant B by guessing an id. The second is a shared cache keyed without the tenant, so a permission lookup for one user returns a cached answer for another. The third is a background job or an export that runs without a tenant context and therefore without any check, because the check lives in the request path. All three are the same root cause: authorisation treated as a request concern rather than a data concern. The structural fix is to make the tenant an argument to every data accessor and to make the authorisation check a function that takes the resource, not the request, so a job that has a resource can call it and a job that does not cannot query. Then test with two tenants as a fixture in the suite, because the test that never runs with two tenants is the test that never finds this.',
   'code': '''# the fixture that finds cross tenant bugs
@pytest.fixture
def two_tenants(client):
    a = signup(client, "tenant-a")
    b = signup(client, "tenant-b")
    invoice_b = create_invoice(b, amount=100)
    return a, b, invoice_b

def test_cannot_read_other_tenant(two_tenants, client):
    a, b, invoice_b = two_tenants
    assert client.get(f"/invoices/{invoice_b.id}", auth=a.token).status_code == 404   # not 403''',
   'lang': 'python'},
  {'name': 'Caching authorization decisions',
   'body': 'A permission check on every request is a join on every request, and the temptation is to cache the answer. Cache it and you have to answer two questions: what is the key, and when does it become wrong. The key must include the subject, the permission, the resource scope and the tenant, because a cache keyed on the user alone will answer a question about a different resource. Invalidation is the hard part: a role change, a role deletion, a permission added to a role, and a user removed from a role all invalidate cached decisions, and so does a tenant level change. The pattern that works is a version per subject, bumped on any change to that subject assignments, included in the cache key, so invalidation is one write and every stale entry becomes unreachable. Set a short TTL as a backstop, keep the cache local to the process so a failed invalidation cannot outlive a deploy, and never cache a deny for a resource that is created later. Then measure the hit rate and the p99, because an authorisation cache that is slow is worse than the join it replaced.',
   'code': '''// key includes subject, permission, scope and a version that changes on any assignment edit
const key = `perm:${tenant}:${userId}:${perm}:${scope}:${await permVersion(userId)}`;
const cached = await cache.get(key);
if (cached !== undefined) return cached === "1";

const ok = await db.one("SELECT 1 FROM effective_permissions WHERE user_id=$1 AND permission=$2", [userId, perm]);
await cache.set(key, ok ? "1" : "0", { ttl: 300 });

// invalidation is one write, and every old key becomes unreachable
await db.query("UPDATE users SET perm_version = perm_version + 1 WHERE id = ANY($1)", [affectedUsers]);''',
   'lang': 'js'},
  {'name': 'The authorisation landscape and where to put the check',
   'body': 'Four models, one decision: RBAC for the shape of the job, ABAC for the conditions, ReBAC for per object membership, and ACLs for a small number of explicitly shared things. Most systems need RBAC plus a little ABAC, and the reason to reach for anything else is a specific failure of the simpler model rather than a preference. The placement question matters more than the model. A check in middleware sees the request and not the resource, so it can answer is this user an admin and not may this user edit this invoice. A check in the service that owns the data can load the resource and answer both. A check in the database, as row level security, is the strongest and the least portable, and it is right when a missed check in application code would be catastrophic. The practical arrangement for most products is a route level check for the coarse gate, a resource level check in the service for the decision that matters, and tests that assert a viewer receives a 403 and a member of another tenant receives a 404.',
   'code': '''// coarse gate at the route, real decision in the service that owns the row
router.patch("/invoices/:id",
  requirePermission("invoice:write"),              // shape of the job
  async (req, res) => {
    const invoice = await invoices(db, req.tenantId).byId(req.params.id);   // tenant scoped
    if (!invoice) return res.sendStatus(404);                               // no existence leak
    if (!(await can(req.user, "invoice:approve", invoice))) return res.sendStatus(403);
    return updateInvoice(invoice, req.body);
  });''',
   'lang': 'js'},
 ],
 'worked': [
  {'title': 'The viewer who could delete',
   'problem': 'A customer reports that a user with the viewer role deleted an invoice. The role has only read permissions in the database, the UI hides the delete button, and the API returned 204. The deletion is real and nobody can explain it from the role table.',
   'steps': [
    {'text': 'Find the endpoint and read its check, which is the only place the answer lives.',
     'code': '''// the handler as shipped
router.delete("/invoices/:id", requireAuth, async (req, res) => {
  await db.query("DELETE FROM invoices WHERE id = $1", [req.params.id]);   // no permission check
  res.sendStatus(204);
});''',
     'lang': 'js'},
    {'text': 'Add the permission check and make the default deny, so a route with no declared permission cannot be reached.',
     'code': '''router.delete("/invoices/:id", requirePermission("invoice:delete"), handler);

// and the default: any route without a declared permission is refused
router.use((req, res, next) => {
  if (!req.route?.permission) return res.sendStatus(403);
  next();
});''',
     'lang': 'js'},
    {'text': 'Add the test that enumerates routes and asserts each one declares a permission, so the next endpoint cannot ship without one.',
     'code': '''for (const route of app.router.stack) {
  if (route.methods.length && route.path.startsWith("/api"))
    assert(route.permission, `route ${route.path} has no permission`);
}''',
     'lang': 'js'},
   ],
   'final': 'The delete endpoint had been added in a hurry and inherited the router level authentication without any authorisation. With an explicit permission on every route and a test that fails the build when one is missing, the class of bug closed. The invoice was restored from a backup and the audit showed the user had acted within the UI they were given.'},
  {'title': 'The role that could not be explained',
   'problem': 'A security review asks what billing_ops_v2 does. It exists, it is assigned to 34 users, and nobody can say how it differs from billing_ops. Three people have left since it was created. The reviewer asks whether it grants anything it should not.',
   'steps': [
    {'text': 'Diff the two roles, which is a query rather than a meeting.',
     'code': '''SELECT permission,
       bool_or(role_id = (SELECT id FROM roles WHERE name='billing_ops'))    AS in_v1,
       bool_or(role_id = (SELECT id FROM roles WHERE name='billing_ops_v2')) AS in_v2
FROM role_permissions
WHERE role_id IN (SELECT id FROM roles WHERE name IN ('billing_ops', 'billing_ops_v2'))
GROUP BY permission HAVING count(DISTINCT role_id) = 1;''',
     'lang': 'sql'},
    {'text': 'Find that v2 adds invoice:delete and was created by a support script that cloned a role and added one permission.',
     'code': '''SELECT r.name, r.created_at, a.actor, a.action
FROM roles r LEFT JOIN audit a ON a.object_id = r.id
WHERE r.name LIKE 'billing_ops%';''',
     'lang': 'sql'},
    {'text': 'Merge v2 back into v1, grant the permission to the 3 users who need it through a separate role, and add the rule that a role needs an owner and a review date.',
     'code': '''ALTER TABLE roles ADD COLUMN owner TEXT NOT NULL, ADD COLUMN review_by DATE NOT NULL;
-- and a monthly query for roles past their review date
SELECT name, owner, review_by FROM roles WHERE review_by < CURRENT_DATE;''',
     'lang': 'sql'},
   ],
   'final': 'The extra permission was invoice:delete, granted to 34 users who needed it for a bulk cleanup in March and never removed. Merging the roles and granting the permission through a narrow, owned role cut the assignment from 34 to 3, and the review date column turned role hygiene into a monthly query rather than an annual argument.'},
  {'title': 'The cache that outlived the revocation',
   'problem': 'A user is removed from the finance role after a dispute. They keep seeing financial reports for forty minutes. The role assignment is deleted, the audit shows the deletion, and the API still returns 200.',
   'steps': [
    {'text': 'Confirm the check is cached and find the key, because a key without the user or the version is the usual defect.',
     'code': '''# the key as shipped
key = f"perm:{tenant}:{perm}"           # no user, no version
# so the first user to be checked decides the answer for everyone in the tenant''',
     'lang': 'python'},
    {'text': 'Put the subject and a version in the key, and bump the version whenever the assignments change.',
     'code': '''key = f"perm:{tenant}:{user_id}:{perm}:{scope}:{perm_version(user_id)}"
# on any role or assignment change
UPDATE users SET perm_version = perm_version + 1 WHERE id = ANY($1);''',
     'lang': 'sql'},
    {'text': 'Measure the revocation window as a number, and put it in the runbook next to the cache TTL.',
     'code': '''# revoke role -> poll the API -> record seconds until 403
# target: under 5 seconds; TTL 300s is only a backstop, not the mechanism''',
     'lang': 'text'},
   ],
   'final': 'With the user and version in the key, revocation took effect on the next request and the measured window was under a second. The TTL stayed at five minutes as a backstop for a missed invalidation, and the runbook now states the window rather than assuming the cache is instant.'},
  {'title': 'The tenant that read another tenant report',
   'problem': 'A customer reports that a shared report link opened a report belonging to a different company. The link contains a report id, the handler loads the report by id, and the check confirms the user is authenticated and belongs to some tenant.',
   'steps': [
    {'text': 'Reproduce it: authenticated as tenant A, request a report id that belongs to tenant B.',
     'code': '''curl -H "Authorization: Bearer $TOKEN_A" $BASE/api/reports/$REPORT_ID_OF_B
# 200 with tenant B data''',
     'lang': 'bash'},
    {'text': 'Scope the query by tenant in the accessor, and return 404 rather than 403 so existence is not leaked.',
     'code': '''const report = await reports(db, req.tenantId).byId(req.params.id);
if (!report) return res.sendStatus(404);        // not found in this tenant
if (!(await can(req.user, "report:read", report))) return res.sendStatus(403);''',
     'lang': 'js'},
    {'text': 'Add the two tenant fixture to the suite, so every resource test runs against a second tenant by default.',
     'code': '''def test_report_from_other_tenant_is_404(two_tenants, client):
    a, b, report_b = two_tenants
    assert client.get(f"/api/reports/{report_b.id}", auth=a.token).status_code == 404''',
     'lang': 'python'},
   ],
   'final': 'Tenant scoping in the accessor closed the read, and the two tenant fixture was added to the shared test setup so every new resource test inherits it. Two more endpoints were found with the same defect in the same afternoon, which is why the fixture matters more than the individual fix.'},
 ],
 'mistakes': [
  {'title': 'Checking the role at the route and not the resource',
   'wrong': 'The middleware confirms the user is an admin or a member, and the handler then loads any record by id. A member of tenant A reads tenant B data with a guessed id, and the check passed because it never saw the resource.',
   'right': 'A coarse gate at the route for the shape of the job, and the decision in the service that owns the row, with the tenant in the query and a 404 when it is not found.',
   'why': 'Route level checks answer questions about the request, not about the thing being touched. You catch it with a two tenant fixture that requests another tenant resource and expects a 404.'},
  {'title': 'Defaulting to allow when a route has no check',
   'wrong': 'Authorisation is added per route, and a new endpoint ships without one because the developer copied a handler that had it in a decorator they dropped. The endpoint is reachable by anyone authenticated.',
   'right': 'Default deny: a route that does not declare a permission is refused, and a test enumerates the routes and fails the build when one is missing.',
   'why': 'A per route allow list is only as good as the memory of the person adding the route. You catch it by asserting every API route declares a permission, which is a loop over the router stack.'},
  {'title': 'A new role for every customer request',
   'wrong': 'Each request for a slightly different access shape becomes a new role, so the table grows to forty entries and four of them differ by one permission. Nobody can say which role a new hire needs, and one role has delete because it was cloned.',
   'right': 'Users get multiple roles rather than combination roles, resource scope is separate from the role, and custom roles come from a fixed permission list with an owner and a review date.',
   'why': 'A role that encodes a person or a combination is a permission set with a name. You catch it with the query that counts role pairs differing by one permission.'},
  {'title': 'A permission cache keyed without the subject',
   'wrong': 'The cache key is tenant plus permission, so the first user checked decides the answer for everyone in that tenant. Removing someone from a role has no effect until the entry expires, which is exactly the window an incident needs closed.',
   'right': 'The key includes subject, permission, scope, tenant and a version bumped on any assignment change, with a short TTL as a backstop rather than as the mechanism.',
   'why': 'An authorisation cache that cannot be invalidated is a cache that grants access after it should have ended. You catch it by measuring the revocation window: revoke, poll, record the seconds.'},
  {'title': 'Returning 403 where the answer should be 404',
   'wrong': 'The handler checks membership and returns 403 for a record the user cannot see, which confirms the record exists. An attacker enumerates ids and learns which invoices exist in other tenants.',
   'right': 'Return 404 when the resource is not visible to this subject in this tenant, and reserve 403 for the case where the resource is visible but the action is not permitted.',
   'why': 'The difference between forbidden and absent leaks existence, which is enough to enumerate. You catch it by reviewing every 403 in the codebase and asking whether the caller should know the resource exists at all.'},
 ],
 'interview': [
  {'q': 'What is RBAC and what does it not solve?',
   'a': 'Permissions are assigned to roles and roles to users, so access is granted by job function. It does not solve per object membership, conditions like amount limits or separation of duties, and it does not stop role explosion if every customer request becomes a role. Those need relationships, attribute checks, and a permission catalogue that keeps roles small.'},
  {'q': 'Where should the authorisation check live?',
   'a': 'Two places with different jobs. A coarse gate at the route for the shape of the job, so an unauthenticated or obviously wrong caller never reaches the handler. And the real decision in the service that owns the data, because only there can you load the resource, check the tenant, and answer whether this subject may do this thing to this row.'},
  {'q': 'How do you prevent cross tenant reads?',
   'a': 'Make the tenant an argument to every data accessor so a query without a tenant cannot be written, return 404 rather than 403 when a resource is not in the tenant, and run every resource test with a two tenant fixture. The fixture is the part that catches the next endpoint, because the bug is always in a handler nobody wrote a cross tenant test for.'},
  {'q': 'When would you use ABAC on top of RBAC?',
   'a': 'When the condition is about the specific resource or environment rather than the job: approval limits, separation of duties, time windows, data classification. Keep those checks few, named and next to the code that enforces them, because a policy engine nobody can read becomes an access question nobody can answer at 2am.'},
  {'q': 'How would you detect role explosion in an existing system?',
   'a': 'Count roles and count pairs of roles that differ by exactly one permission, which is a self join on the permission arrays. A large number means the roles are permission sets. Then look for roles named after people or combinations, and for roles with no owner and no review date.'},
  {'q': 'Design the permission catalogue for a B2B product.',
   'a': 'resource:action strings where the resource is a business noun, kept in the repository and reviewed like an API, with every permission validated against the code at deploy time. Roles are data an administrator can edit. That split is what stops a customer being granted a permission nothing checks.'},
  {'q': 'How do you cache authorisation without breaking revocation?',
   'a': 'Key on subject, permission, scope, tenant and a version bumped on any assignment change, so invalidation is one write and every stale key becomes unreachable. Short TTL as a backstop, cache local to the process, and a measured revocation window in the runbook rather than an assumption.'},
  {'q': 'A user reports they can see a report from another company. What do you do first?',
   'a': 'Reproduce it with two tenants and confirm whether the handler queries by id alone. Then fix the accessor so the tenant is part of the query, return 404 rather than 403, and add the two tenant fixture to the shared test setup so every resource test inherits it. Then grep for other handlers with the same shape, because there is never only one.'},
  {'q': 'How do you keep a custom role from becoming a security problem?',
   'a': 'Custom roles come from a fixed permission list, never from free text, with an owner, a review date and an audit trail of who changed what. The permission list is the catalogue, so a custom role cannot grant something the code does not check. Then a monthly query for roles past their review date.'},
  {'q': 'How would you test an authorisation model?',
   'a': 'A permission matrix test that, for each role and each permission, asserts allow or deny against the expected value, so a refactor that drops a permission fails the build. Plus a route enumeration test that every endpoint declares a permission, and a two tenant fixture for cross tenant reads. Those three catch most of what an assessment would.'},
 ],
 'practice': [
  {'task': 'Build a permission catalogue and roles as data: resource:action permissions in the repository, roles with permissions in the database, assignments per tenant, and a can() function that takes the resource rather than the request.',
   'good': 'Every route declares a permission and a route without one is refused. The good version validates at deploy that every permission in the database exists in the catalogue, so a grant cannot be a lie.'},
  {'task': 'Build the permission matrix test: for each role and each permission, assert the expected allow or deny, and run it in CI so a refactor that drops a permission fails the build.',
   'good': 'A table driven test generated from the catalogue, so adding a permission forces a decision in every role. The good version also asserts that an unknown permission is denied rather than ignored.'},
  {'task': 'Add cross tenant protection: tenant as an accessor argument, 404 for out of tenant resources, and a two tenant fixture in the shared test setup.',
   'good': 'A new resource test inherits the fixture without anyone remembering to add it, and a request for another tenant resource returns 404 rather than 403. The good version has a lint rule or a code review checklist that flags a query without a tenant.'},
 ],
 'next': [
  ['Session management', '/skill/session-management/'],
  ['SSO', '/skill/sso/'],
 ],
}

VIDEOS = {
 'The model: users, roles, permissions': {
  'id': 'fUWkVxCv4IQ', 'title': 'How to Authorize User Roles and Permissions | Node.js & Express Authorization Tutorial',
  'channel': 'Dave Gray', 'length': '29:04', 'views': '124,835',
  'why': 'Builds the tables and the middleware in front of you, including the assignment model, which is the fastest way to see how the pieces fit. Long, so treat it as a workshop and skip the styling sections.'},
 'RBAC versus ABAC': {
  'id': 'rvZ35YW4t5k', 'title': 'Role-based access control (RBAC) vs. Attribute-based access control (ABAC)',
  'channel': 'IBM Technology', 'length': '7:39', 'views': '191,809',
  'why': 'A clear statement of the trade from the people who sell both, including when attributes are the right answer. It does not cover the hybrid this page argues for, and the reasoning is sound.'},
 'ReBAC and when roles are not enough': {
  'id': 'enztHVaMiMc', 'title': 'RBAC vs. ABAC vs. ReBAC in under 5 minutes',
  'channel': 'Permit', 'length': '4:24', 'views': '13,028',
  'why': 'The only short video I found that puts relationship based access next to the other two and says what each is for, which is the decision this concept is about. Vendor material, and the comparison is fair.'},
 'Role explosion and how to avoid it': {
  'id': '7CG5VQafaTI', 'title': 'Authorization EXPLAINED! RBAC vs ABAC vs ACL (with Examples)',
  'channel': 'SoftsWeb', 'length': '10:49', 'views': '6,600',
  'why': 'Covers the four classic models with examples, which is useful context for why role sets grow. It does not name role explosion directly, and the detection query on this page is the practical half.'},
 'Multi-tenant roles': {
  'id': 'ZYuu8sWUQww', 'title': 'The Ultimate Guide to Multi-Tenancy in 5 minutes',
  'channel': 'ByteMonk', 'length': '5:48', 'views': '37,508',
  'why': 'The three tenancy models and where the isolation boundary sits, which is the decision that shapes the role tables. It stays architectural, so the assignment model is on this page.'},
 'Multi-tenancy pitfalls': {
  'id': 'wrVKnQvDJy0', 'title': 'Think Multi-Tenancy Is Easy? Think Again...',
  'channel': 'Software Developer Diaries', 'length': '14:58', 'views': '57,337',
  'why': 'The failures rather than the design, which is the right order for this concept: noisy neighbours, cross tenant leaks and the tests that miss them. It is the closest thing to a war story in this list.'},
 'Caching authorization decisions': {
  'id': 'tHS8uNc7m3Q', 'title': 'Amazon Verified Permissions - Caching authorization decisions to reduce latency and cost',
  'channel': 'Amazon Web Services', 'length': '19:49', 'views': '1,893',
  'why': 'A vendor walkthrough of caching decisions, which is useful for the invalidation problem even if you build your own. Small audience, and the invalidation discussion is the reason to watch it.'},
 'The authorisation landscape and where to put the check': {
  'id': 'iX8g4LqF8p8', 'title': '7 Authentication Concepts Every Developer Should Know',
  'channel': 'Hayk Simonyan', 'length': '21:08', 'views': '978,866',
  'why': 'Places authorisation in the wider identity picture, which is useful when the argument is about where the check belongs. It is broad rather than deep, and the placement rules are on this page.'},
}

DIAGRAMS = {"concept": {
 'The model: users, roles, permissions': {
  'svg': chain([
   {"t": "Permission", "s": "resource:action in the catalogue", "f": "fails here: a permission exists that no code checks"},
   {"t": "Role", "s": "a named bundle, owned and reviewed", "f": "fails here: a role is cloned and one permission is missed"},
   {"t": "Assignment", "s": "user to role, inside a tenant", "f": "fails here: the assignment has no tenant and crosses customers"},
   {"t": "Check", "s": "can(subject, action, resource)", "f": "fails here: the check sees the request and not the row"},
   {"t": "Query", "s": "tenant scoped accessor", "f": "fails here: the handler queries by id alone"},
  ]),
  'caption': "A permission from the catalogue to the row, and the five places it stops meaning anything.",
  'steps': steps(
   ("Permission", "is declared in the catalogue as resource:action and validated against the code at deploy time", "a name that a check can reference", "an administrator grants a permission that no code path enforces, so the grant is a promise nobody keeps"),
   ("Role", "bundles permissions under a name with an owner and a review date", "a job shaped set of permissions", "a role is cloned from another and one checkbox is missed, so a viewer ends up with delete and nobody notices until it is used"),
   ("Assignment", "attaches a user to a role within a tenant", "an effective permission set per tenant", "the assignment has no tenant, so a role granted for one customer applies in another and the role table becomes a cross tenant hole"),
   ("Check", "answers whether this subject may perform this action on this resource", "an allow or a deny", "the check runs in middleware and sees only the request, so it can confirm the user is an admin and cannot say whether they may edit this invoice"),
   ("Query", "reads the row through a tenant scoped accessor", "the data the decision was about", "the handler queries by id alone, so a valid user of one tenant reads another tenant row and the check that passed was never about that row"),
  ),
 },
 'Caching authorization decisions': {
  'svg': chain([
   {"t": "Request", "s": "needs a decision on every call", "f": "fails here: the decision is recomputed on a join every time"},
   {"t": "Key", "s": "subject, permission, scope, tenant, version", "f": "fails here: the key omits the subject or the resource"},
   {"t": "Store", "s": "local cache with a short TTL", "f": "fails here: a shared cache returns another tenant answer"},
   {"t": "Invalidation", "s": "version bump on any assignment edit", "f": "fails here: nothing bumps, so the entry outlives the revocation"},
   {"t": "Evidence", "s": "measured revocation window", "f": "fails here: nobody measures it, so it is assumed to be instant"},
  ]),
  'caption': "A cached decision from key to invalidation, and the four ways it grants access after it should have ended.",
  'steps': steps(
   ("Request", "arrives and needs an allow or deny before the handler runs", "a decision", "the check is a join across three tables on every request, which is why someone caches it in the first place"),
   ("Key", "identifies the exact question being answered", "a unique cache key", "the key omits the subject or the resource, so one user answer is returned for another user or another invoice"),
   ("Store", "holds the answer with a short TTL, local to the process", "a fast answer", "the cache is shared across tenants or across processes with no tenant in the key, so a permission from one customer is served to another"),
   ("Invalidation", "bumps a version on any role or assignment change so stale keys become unreachable", "an answer that is never stale for long", "nothing bumps the version, so a removed role keeps working until the TTL expires, which is the window an incident needs closed"),
   ("Evidence", "measures how long a revocation takes to take effect", "a number in the runbook", "nobody measures it, so the team believes revocation is instant while the cache says otherwise"),
  ),
 },
}, "company": {
 'A B2B platform and its 38 roles': {
  'svg': chain([
   {"t": "Catalogue", "s": "resource:action permissions in the repo", "f": "fails here: permissions exist that nothing checks"},
   {"t": "Roles", "s": "named bundles, owned, reviewed", "f": "fails here: a clone misses a checkbox"},
   {"t": "Assignment", "s": "user to role inside a tenant", "f": "fails here: no tenant on the row"},
   {"t": "Check", "s": "can(subject, action, resource)", "f": "fails here: middleware only sees the request"},
   {"t": "Cache", "s": "versioned keys, short TTL", "f": "fails here: key without subject or version"},
  ]),
  'caption': "A role system end to end, and the five places access leaks or lingers.",
  'steps': steps(
   ("Catalogue", "keeps resource:action permissions in the repository, reviewed like an API and validated at deploy", "a list of things the code actually checks", "a permission is added to the database by an administrator and no code path reads it, so the grant looks like access and is not"),
   ("Roles", "bundle permissions with an owner and a review date, so the table stays readable", "roles a support person can explain", "a role is cloned from admin and one permission is missed, producing a role that can delete invoices and is assigned to thirty four people"),
   ("Assignment", "attaches users to roles within a tenant, with the tenant on every row", "an effective permission set per customer", "the assignment row has no tenant, so a role granted in one customer applies in another and the boundary is gone"),
   ("Check", "decides on the resource rather than the request, in the service that owns the row", "an allow or a deny that is about the right thing", "the check is a middleware boolean about the user role, so the handler then loads any row by id and the decision was never about that row"),
   ("Cache", "keys on subject, permission, scope, tenant and a version bumped on assignment changes", "fast decisions that expire when the assignments change", "the key is tenant plus permission with no subject and no version, so one user answer serves the tenant and a revocation waits for the TTL"),
  ),
 },
}}

COMPANY = [
 {'title': 'A B2B platform and its 38 roles',
  'context': 'A project management platform with 6,200 customer workspaces, 38 roles and 210 permissions, serving teams of three to four thousand people. Authorisation runs through a can() function in the API, roles are stored per workspace, and decisions are cached in Redis for five minutes. Their incidents are all one of three: a role that grants more than its name suggests, an endpoint with no permission check, or a revocation that takes effect late.',
  'flow': [
   {'step': 'Permissions live in the repository and are validated against the database at deploy.',
    'code': '''# permissions.py, reviewed like an API
PERMISSIONS = {
  "project:read", "project:write", "project:archive",
  "invoice:read", "invoice:write", "invoice:delete", "invoice:approve",
  "member:invite", "member:remove", "report:export",
}
# deploy check: every permission in the database exists in this set
SELECT name FROM permissions WHERE name NOT IN (SELECT unnest(:catalogue));''',
    'lang': 'python'},
   {'step': 'The check takes the resource, and the resource is loaded through a tenant scoped accessor.',
    'code': '''router.patch("/invoices/:id", requirePermission("invoice:write"), async (req, res) => {
  const inv = await invoices(db, req.tenantId).byId(req.params.id);
  if (!inv) return res.sendStatus(404);
  if (!(await can(req.user, "invoice:approve", inv))) return res.sendStatus(403);
  return updateInvoice(inv, req.body);
});''',
    'lang': 'js'},
   {'step': 'Every route declares a permission and a route without one is refused, with a test that enforces it.',
    'code': '''router.use((req, res, next) => (req.route?.permission ? next() : res.sendStatus(403)));
// and in CI
for (const r of apiRoutes(app)) assert(r.permission, `no permission on ${r.path}`);''',
    'lang': 'js'},
   {'step': 'Decisions are cached with a versioned key, so revocation is one write.',
    'code': '''const key = `perm:${tenant}:${userId}:${perm}:${scope}:${version}`;
// bump on any role or assignment change for the affected users
UPDATE users SET perm_version = perm_version + 1 WHERE id = ANY($1);''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'A user with the viewer role deleted an invoice, because the delete endpoint had been added with authentication and no authorisation. The UI hid the button, which is why nobody found it earlier.',
   'why': 'Authorisation was added per route rather than as a default deny, and the new endpoint copied a handler whose permission decorator sat on the line above the one that was copied. Nothing enumerated routes against the permission catalogue.',
   'fix': 'Default deny for any route without a declared permission, and a CI test that walks the router and fails the build when a route declares none. Three other endpoints were found in the same sweep.'},
   {'what': 'A role called billing_ops_v2 was assigned to 34 users and granted invoice:delete, which nobody could explain when a security review asked.',
   'why': 'A support script cloned billing_ops and added one permission for a one off cleanup in March. The role had no owner, no review date, and nothing compared it against its parent, so the extra permission survived the cleanup.',
   'fix': 'Roles now carry an owner and a review date, a monthly query lists roles past review, and the permission difference query runs in the same report. The extra permission moved to a narrow role with three assignments.'},
   {'what': 'A user removed from the finance role kept reading financial reports for forty minutes, because the permission cache key was tenant plus permission with no subject and no version.',
    'why': 'The cache was added to remove a join from a hot path, and the key was chosen to maximise the hit rate rather than to answer a specific question. Invalidation was left to the TTL.',
    'fix': 'Keys include subject, permission, scope, tenant and a version bumped on assignment changes, with a five minute TTL as a backstop. The measured revocation window is under a second and is printed in the runbook.'},
  ],
  'question': 'You have 38 roles and 210 permissions and a security review asks which roles can delete an invoice. How would you answer that in one query, and what would you do about the answer?'},
 {'title': 'A healthcare SaaS and its per object sharing',
  'context': 'A care coordination product where clinicians share patient plans with colleagues outside their team. Roles cover the job, but sharing is per object, so a plan shared with one external clinician must be visible to them and nobody else. The product has 40 hospital customers, plans are sensitive, and every access is audited. Their incidents are all one of three: a share that leaked to a whole team, a role that granted access to plans it should not, or an audit that could not answer who had seen a plan.',
  'flow': [
   {'step': 'Roles for the job, and a membership table for per object sharing.',
    'code': '''CREATE TABLE plan_shares (
  plan_id BIGINT NOT NULL, subject_id BIGINT NOT NULL, relation TEXT NOT NULL,
  granted_by BIGINT NOT NULL, granted_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ, PRIMARY KEY (plan_id, subject_id, relation)
);''',
    'lang': 'sql'},
   {'step': 'One resolution function that combines role based access and object membership, so every caller asks the same question.',
    'code': '''async function canViewPlan(user, plan) {
  if (user.tenantId !== plan.tenantId && !(await isShared(user, plan))) return deny("not_shared");
  if (user.permissions.has("plan:read") && user.teamId === plan.teamId) return allow("team");
  if (await isShared(user, plan)) return allow("share");
  return deny("no_access");
}''',
     'lang': 'js'},
   {'step': 'Sharing is bounded: an expiry, an explicit grantor, and no transitive sharing.',
    'code': '''// a share is one hop, with an expiry, and cannot be re-shared
INSERT INTO plan_shares (plan_id, subject_id, relation, granted_by, granted_at, expires_at)
VALUES ($plan, $subject, 'viewer', $actor, now(), now() + interval '30 days');''',
     'lang': 'sql'},
   {'step': 'Every access writes an audit row with the reason, so the answer to who saw this plan includes why they could.',
    'code': '''INSERT INTO access_log (ts, actor, plan_id, reason, tenant_id)
VALUES (now(), $user, $plan, $reason, $tenant);   -- reason: team | share | admin
-- who saw this plan, and why
SELECT actor, reason, count(*) FROM access_log WHERE plan_id = $1 GROUP BY 1, 2;''',
     'lang': 'sql'},
  ],
  'failures': [
   {'what': 'A plan shared with one external clinician became visible to that clinician entire team, because the share was recorded against the team rather than the person and the team membership changed weekly.',
    'why': 'The sharing UI let a user pick a team, and the implementation stored the team id as the subject. When the team was restructured, the share applied to the new membership without anyone granting it.',
    'fix': 'Shares are recorded per person, one hop, with an expiry and an explicit grantor. Sharing with a group is now a list of individual shares created at the moment of the action, and the audit names who granted each one.'},
   {'what': 'A role called care_coordinator could read every plan in the hospital, including plans for teams the coordinator had never worked with, and nobody noticed until a patient complaint.',
    'why': 'The role granted plan:read with no scope, and the check only asked whether the user had the permission. Team scope existed in the data model but was not part of the decision.',
    'fix': 'The decision function requires team membership or an explicit share, so the permission alone is not sufficient. The role was split into team scoped and hospital wide variants, with the wide one restricted to two named roles.'},
   {'what': 'An audit asked who had viewed a specific plan over ninety days and the answer took two days to produce, because the log recorded the endpoint rather than the plan and the reason.',
    'why': 'The access log was written by generic middleware that knew the route and the user but not the resource or why access was granted. Reconstructing the answer meant joining three systems.',
    'fix': 'Every access writes the plan id and the reason for access in the same row as the decision, so the query is one group by. The audit now answers in minutes, and the reason field is what made the answer defensible.'},
  ],
  'question': 'A clinician shares a plan with a colleague at another hospital, and that colleague forwards the link. What does your model allow, and how would you find out after the fact that it happened?'},
]

PROJECTS = [
 {'title': 'A permission catalogue with a matrix test',
  'brief': 'Build the catalogue and the check: resource:action permissions in the repository, roles as data, a can(subject, action, resource) function, and a generated matrix test that asserts allow or deny for every role and permission so a refactor cannot silently drop access.',
  'time': '6 hours',
  'stack': 'Node 22 or Python, Postgres, a test generator, a small admin page',
  'steps': [
   {'text': 'Write the catalogue and make the deploy fail if the database has a permission the code does not know.',
    'code': '''PERMISSIONS = {"invoice:read", "invoice:write", "invoice:delete", "member:invite"}
unknown = db.rows("SELECT name FROM permissions WHERE name NOT IN (SELECT unnest(%s))", [list(PERMISSIONS)])
assert not unknown, f"permissions not in catalogue: {unknown}"''',
    'lang': 'python'},
   {'text': 'Generate the matrix test from the catalogue and the role definitions, so adding a permission forces a decision in every role.',
    'code': '''for role in ROLES:
    for perm in PERMISSIONS:
        expected = perm in role["permissions"]
        assert can_for(role, perm) == expected, (role["name"], perm)''',
    'lang': 'python'},
   {'text': 'Make the check take the resource, and refuse any route without a declared permission.',
    'code': '''if (!(await can(user, "invoice:approve", invoice))) return res.sendStatus(403);
router.use((req, res, next) => (req.route?.permission ? next() : res.sendStatus(403)));''',
    'lang': 'js'},
  ],
  'done': [
   'A catalogue that the deploy validates, so a granted permission always corresponds to a check',
   'A matrix test that fails when a role loses or gains a permission unexpectedly',
   'Every API route declaring a permission, with the build failing when one does not',
  ],
  'learn': 'Authorisation is a table of decisions, and a table can be tested exhaustively. The matrix test is what turns access control from a review into a build step.'},
 {'title': 'Cross tenant protection with a two tenant fixture',
  'brief': 'Make cross tenant reads impossible to write and impossible to miss: tenant as an argument to every accessor, 404 for out of tenant resources, and a shared fixture that runs every resource test against a second tenant.',
  'time': '5 hours',
  'stack': 'Postgres with row level security optional, Node or Python, a test fixture',
  'steps': [
   {'text': 'Put the tenant in the accessor signature so a query without it cannot be expressed.',
    'code': '''const invoices = (db, tenantId) => ({
  byId: (id) => db.one("SELECT * FROM invoices WHERE id=$1 AND tenant_id=$2", [id, tenantId]),
});''',
    'lang': 'js'},
   {'text': 'Return 404 rather than 403 for resources outside the tenant, and test both codes.',
    'code': '''def test_other_tenant_is_404(two_tenants, client):
    a, b, inv_b = two_tenants
    assert client.get(f"/invoices/{inv_b.id}", auth=a.token).status_code == 404
def test_same_tenant_no_permission_is_403(two_tenants, client):
    a, b, inv_b = two_tenants
    assert client.get(f"/invoices/{inv_b.id}", auth=a.viewer_token).status_code == 403''',
    'lang': 'python'},
   {'text': 'Optionally enforce it in the database too, so a missing check in code cannot cross the boundary.',
    'code': '''ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON invoices
  USING (tenant_id = current_setting('app.tenant_id')::text);''',
    'lang': 'sql'},
  ],
  'done': [
   'A second tenant in the shared fixture, inherited by every resource test',
   '404 for out of tenant resources and 403 only where the resource is visible but the action is not',
   'A query or a policy that makes a cross tenant read fail at the database as well as in code',
  ],
  'learn': 'Cross tenant bugs are never one endpoint, they are a pattern. The fixture is what finds the other four on the same afternoon.'},
 {'title': 'A versioned permission cache with a measured revocation window',
  'brief': 'Cache authorisation decisions without breaking revocation: a key that includes subject, permission, scope, tenant and a version, a bump on any assignment change, a short TTL as a backstop, and a script that measures the time from revocation to a 403.',
  'time': '5 hours',
  'stack': 'Redis, Postgres, Node or Python, a small measurement script',
  'steps': [
   {'text': 'Build the key and the version bump together, because one without the other is worse than no cache.',
    'code': '''key = f"perm:{tenant}:{user}:{perm}:{scope}:{version}"
# on change
UPDATE users SET perm_version = perm_version + 1 WHERE id = ANY($1);''',
    'lang': 'python'},
   {'text': 'Measure the window rather than assuming it: revoke, poll, record.',
    'code': '''t0=$(date +%s); revoke "$USER" "$ROLE"
until [ "$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOK" $BASE/api/reports)" = "403" ]; do sleep 0.2; done
echo "revocation window: $(( $(date +%s) - t0 ))s"''',
    'lang': 'bash'},
   {'text': 'Report hit rate and p99 next to the window, so the cache is justified by numbers rather than by instinct.',
    'code': '''SELECT date_trunc('hour', ts) AS hour, count(*) FILTER (WHERE hit)::numeric / count(*) AS hit_rate,
       percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms) AS p99
FROM authz_cache_stats GROUP BY 1 ORDER BY 1 DESC LIMIT 24;''',
    'lang': 'sql'},
  ],
  'done': [
   'A cache whose keys cannot answer a question about a different subject or resource',
   'A measured revocation window recorded in the runbook, with a target it must meet',
   'Hit rate and p99 on a dashboard, so the cache can be defended or removed on evidence',
  ],
  'learn': 'An authorisation cache is a cache of decisions, and a decision that cannot be invalidated is a grant that outlives its reason.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "system design", "practical", "system design",
 "debugging", "practical", "debugging", "practical", "practical"]
C = []

C.append({
 "name": "Least privilege, in practice",
 "lang": "python",
 "body": "Least privilege is not a principle you agree with, it is a set of decisions you can audit. Start from nothing and add: a new role begins with no permissions, and every permission it gets has a reason recorded next to it. Give a role per job, not per person, and let people hold several roles rather than building a role that is the union of everything a senior person happens to do. Separate human roles from service roles, because a service account with an admin role is how a compromised worker becomes a compromised tenant. Make elevation explicit and temporary: an approval flow that grants an admin role for an hour with an audit entry is better than a permanent admin role granted because the tool was awkward. Then close the loop with the audit nobody runs by hand: take the permissions each role actually used over ninety days from the audit log, diff that against what the role grants, and revoke the difference. That diff is the only evidence that the policy is real. The mistake people make is granting a broad role to unblock one task and never revisiting it, so the role set only ever grows and every role converges on admin.",
 "code": """# the audit that makes least privilege real: granted minus used, over ninety days
from collections import defaultdict

granted = {
    "support": {"order:read", "order:refund", "customer:read", "customer:update", "report:export"},
    "billing": {"invoice:read", "invoice:write", "customer:read"},
    "analyst": {"report:export", "order:read", "customer:read"},
}

# from the audit log: role -> permissions actually exercised in the window
used = {
    "support": {"order:read", "customer:read", "order:refund"},
    "billing": {"invoice:read", "invoice:write"},
    "analyst": {"report:export", "order:read", "customer:read"},
}

for role in sorted(granted):
    unused = granted[role] - used.get(role, set())
    if unused:
        print(role, "can be reduced by:", ", ".join(sorted(unused)))
    else:
        print(role, "is tight")

# the second audit: permissions no role uses at all, candidates for deletion
all_used = set().union(*used.values())
all_granted = set().union(*granted.values())
print("granted nowhere used:", sorted(all_granted - all_used))""",
})

C.append({
 "name": "Default deny",
 "lang": "python",
 "body": "Default deny means the system says no when it cannot find a reason to say yes. It sounds obvious and it is the single most common way authorisation breaks, because the natural way to write code is to check for the thing you thought of and let everything else through. A route that is added next quarter and forgets its check is only safe if the framework denies by default and the route has to opt in. Implement it at three layers. The router denies anything without an explicit policy declaration, so a missing policy is a 403 in development rather than an open endpoint in production. The service layer denies an action that is not in the caller's permission set, rather than allowing anything that is not on a blocklist. The data layer scopes every query by the caller's scope, so a missing filter returns nothing instead of everything. Exceptions are explicit and narrow: a health check and a login endpoint are marked public, in one place, visible in a review. The mistake people make is treating a feature flag or a UI-hidden button as authorisation, then discovering the API behind it was never checked at all.",
 "code": """# deny by default: an action with no matching grant is refused, not allowed
class Denied(Exception):
    pass

GRANTS = {
    "viewer": {"order:read"},
    "support": {"order:read", "order:refund"},
}

def can(roles, action, resource_tenant, caller_tenant):
    if resource_tenant != caller_tenant:          # tenancy first, before any role check
        return False
    for role in roles:
        if action in GRANTS.get(role, set()):
            return True
    return False                                   # no grant found means no

def require(roles, action, resource_tenant, caller_tenant):
    if not can(roles, action, resource_tenant, caller_tenant):
        raise Denied("%s denied for %s" % (action, ",".join(roles) or "no roles"))

checks = [
    (["viewer"], "order:read", 7, 7),
    (["viewer"], "order:refund", 7, 7),
    ([], "order:read", 7, 7),
    (["support"], "order:refund", 7, 9),           # right role, wrong tenant
    (["support"], "order:refund", 7, 7),
]
for roles, action, res, caller in checks:
    try:
        require(roles, action, res, caller)
        print("allow", action, roles, "tenant", res)
    except Denied as exc:
        print("deny ", action, roles, "tenant", res, "->", exc)""",
})

C.append({
 "name": "Tenant isolation at the data layer",
 "lang": "sql",
 "body": "A role check in the request handler does not isolate tenants if the query behind it can still read another tenant's rows. Isolation has to be enforced where the data is, and there are three shapes to choose from. Shared tables with a tenant_id column are the cheapest to operate and the easiest to leak from, because every query has to remember the filter. Row level security moves that filter into the database, so a query that forgets it returns nothing, and it is the strongest version of the shared table model, provided you enable it on every table, use FORCE ROW LEVEL SECURITY so the table owner is not exempt, and set the tenant on the connection from a trusted value rather than a client header. A schema or database per tenant gives hard isolation and makes noisy neighbours and per tenant restores easy, at the cost of migrations across thousands of schemas. Whichever you choose, the leak surfaces are the same and they are not the request path: background jobs that run without a tenant, caches keyed without the tenant, search indexes that merge documents, file storage paths, analytics extracts, and log lines that carry another tenant's data into a shared dashboard. The mistake people make is testing isolation with two tenants who each have one row, which passes even when the filter is missing.",
 "code": """-- shared tables, with the filter enforced by the database rather than the developer
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;      -- the table owner is not exempt

CREATE POLICY orders_tenant_isolation ON orders
  USING (tenant_id = current_setting('app.tenant_id', true)::int)
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true)::int);

-- the application sets the tenant on the connection, from the authenticated session,
-- never from a header the client can choose
SET LOCAL app.tenant_id = '7';

-- with the policy in place this returns only tenant 7 rows, even with no WHERE clause
SELECT id, total_cents FROM orders;

-- a forgotten SET means no tenant, which should fail closed rather than return everything
RESET app.tenant_id;
SELECT count(*) FROM orders;      -- zero rows, not every row

-- prove it: a test that inserts two tenants and asserts the cross read is empty
SELECT count(*) FROM orders WHERE tenant_id = 9;""",
})

C.append({
 "name": "Authorization at scale: the cost of every check",
 "lang": "python",
 "body": "An authorisation check runs on every request, and often on every object in a list, so its cost is a throughput problem before it is a latency problem. The expensive shape is a database round trip per object: load fifty orders, then ask the policy engine fifty times, each of which reads roles and memberships. The cheap shape is to resolve the caller's permissions once per request into a set, then check membership in memory, and to push the decision into the query for lists so the database returns only what is allowed. Cache the resolved set with a key that includes the subject, the tenant and a policy version, and bump the version on any role change so a revoked role takes effect on the next request rather than after a TTL. Keep the check O(1): a set lookup, a bitmask, or a precomputed materialised permission table refreshed on write. Then measure it: the p99 of the check itself, the number of policy calls per request, and the cache hit rate, because an authorisation layer that adds a hundred milliseconds to every call will be bypassed by the first team that needs speed. The mistake people make is caching the decision without the tenant or the policy version in the key, which serves one tenant's allow to another after a role change.",
 "code": """# resolve once per request, check in memory, and make revocation immediate
import time

class PermissionCache:
    def __init__(self, policy_version):
        self.version = policy_version
        self.store = {}

    def key(self, subject, tenant):
        return (subject, tenant, self.version)

    def get(self, subject, tenant):
        return self.store.get(self.key(subject, tenant))

    def put(self, subject, tenant, permissions):
        self.store[self.key(subject, tenant)] = frozenset(permissions)

    def bump_version(self):
        # any role change invalidates every cached set on the next read
        self.version += 1

cache = PermissionCache(policy_version=1)
cache.put("user-41", 7, {"order:read", "order:refund", "customer:read"})

def resolve(subject, tenant, loader):
    cached = cache.get(subject, tenant)
    if cached is not None:
        return cached, "cache"
    permissions = loader(subject, tenant)
    cache.put(subject, tenant, permissions)
    return frozenset(permissions), "loaded"

def loader(subject, tenant):
    return {"order:read", "order:refund", "customer:read"}

perms, source = resolve("user-41", 7, loader)
print("first call:", source, sorted(perms))

start = time.perf_counter()
allowed = 0
for _ in range(100000):
    if "order:read" in perms:                    # the per object check is a set lookup
        allowed += 1
elapsed = time.perf_counter() - start
print("100000 checks in %.1f ms" % (elapsed * 1000))

# revoke a role: bump the version, and the next request reloads
cache.bump_version()
perms, source = resolve("user-41", 7, loader)
print("after revocation:", source)
print("cache entries for the old version are unreachable, not reused")""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Trusting the handler instead of the query",
  "wrong": "Every controller calls a permission check, so the team assumes tenant isolation is handled, and one background job queries the orders table with no tenant filter at all.",
  "right": "Enforce the tenant in the data layer with row level security or a scoped repository, and make the unscoped query impossible to write rather than something to remember.",
  "why": "Checks live in the paths people remember to write. Jobs, scripts, admin tools and new endpoints are exactly the paths that forget, and a single unscoped query leaks every tenant at once.",
 },
 {
  "title": "A blocklist dressed up as authorisation",
  "wrong": "The code allows the action unless the user is suspended or the resource is flagged, so a new action added next quarter is permitted by default.",
  "right": "Deny unless an explicit grant for that action, tenant and scope exists, and mark the few public endpoints explicitly in one place.",
  "why": "Every authorisation bug of this shape is a missing entry in a list of things to block. A default deny turns the same mistake into a 403 in development.",
 },
 {
  "title": "Caching a decision without the tenant or the version",
  "wrong": "The permission set is cached under the user id for fifteen minutes, so a role removed at ten past still works until twenty five past, and a tenant switch can read the previous tenant's set.",
  "right": "Key the cache on subject, tenant and a policy version that increments on every role change, so revocation is immediate and tenancy cannot bleed.",
  "why": "A cached allow outlives the grant that produced it. The version in the key is what turns a TTL into correctness.",
 },
])

PAGE["interview"].extend([
 {"q": "How do you make least privilege real rather than a slide?",
  "a": "Start new roles at zero permissions, one role per job rather than per person, separate human and service roles, and time bound elevation with an approval and an audit entry. Then run the diff that matters: permissions each role actually used over ninety days from the audit log, against what the role grants, and revoke the rest on a schedule."},
 {"q": "What does default deny look like in code?",
  "a": "Three layers that each fail closed. The router refuses any route without an explicit policy declaration, the service refuses any action not present in the caller's permission set, and the data layer scopes every query so a missing filter returns nothing. Public endpoints are declared explicitly in one place so they show up in review."},
 {"q": "A role check passes but a tenant still sees another tenant's data. Where do you look?",
  "a": "Off the request path first: background jobs, scheduled exports, caches keyed without the tenant, search indexes that merge documents, file storage paths and analytics extracts. Then at the data layer, where the fix is row level security with FORCE, the tenant set from the authenticated session, and a test that inserts two tenants and asserts the cross read returns zero rows."},
 {"q": "How do you keep authorisation from becoming the slowest part of a request?",
  "a": "Resolve permissions once per request into a set, check membership in memory, and push list filtering into the query so the database returns only allowed rows. Cache the set keyed by subject, tenant and policy version, bump the version on role changes so revocation is immediate, and measure policy calls per request and the p99 of the check."},
 {"q": "Why is a per object check in a loop a design smell?",
  "a": "Because it turns one list request into fifty policy evaluations, each of which may read roles and memberships, so latency grows with page size and the database sees a burst of identical reads. The fix is to filter in the query by the caller's scope and use the in memory check only for the decision the query cannot express."},
])

INTERVIEW_KINDS.extend(["practical", "fundamentals", "debugging", "practical", "system design"])

PAGE["concepts"][5]["code"] = '''# the test that finds cross tenant bugs: two tenants, one shared table
class Response:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self.body = body or {}

class FakeClient:
    def __init__(self, store):
        self.store = store

    def get(self, path, auth):
        invoice_id = int(path.rsplit("/", 1)[1])
        inv = self.store.get(invoice_id)
        if inv is None or inv["tenant"] != auth["tenant"]:
            return Response(404)                      # not 403: do not confirm it exists
        if "invoice:read" not in auth["permissions"]:
            return Response(403)
        return Response(200, inv)

store = {1: {"id": 1, "tenant": "tenant-a", "amount": 100},
         2: {"id": 2, "tenant": "tenant-b", "amount": 100}}
client = FakeClient(store)
tenant_a = {"tenant": "tenant-a", "permissions": {"invoice:read"}}
tenant_a_no_perm = {"tenant": "tenant-a", "permissions": set()}

assert client.get("/invoices/2", auth=tenant_a).status_code == 404        # other tenant
assert client.get("/invoices/1", auth=tenant_a_no_perm).status_code == 403  # right tenant, no grant
assert client.get("/invoices/1", auth=tenant_a).status_code == 200        # own invoice
print("404 across tenants, 403 without the permission, 200 for your own invoice")'''
