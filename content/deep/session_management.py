# -*- coding: utf-8 -*-
"""Deep page: session management."""

from diagrams import chain, steps

PAGE = {
 'title': 'Session management',
 'standfirst': 'A session is the smallest piece of state that makes a stateless protocol feel like a conversation, and it is the piece most applications get wrong. The identifier has to be unguessable, the cookie has to be locked down, the session has to rotate when privilege changes, and it has to die when it should. Every one of those is a line of code, and every one of them has a failure mode that looks like a working login.',
 'what': {
  'plain': 'When a user logs in, the server creates a session record and sends the browser a cookie containing an opaque identifier. On every subsequent request the browser sends that cookie, the server looks up the record, and the request is treated as that user. The record holds the user, the tenant, the time it started, when it was last seen, and sometimes a privilege version. Security comes from four properties: the identifier is random and long, the cookie cannot be read by scripts and is only sent over HTTPS, the identifier changes when the user logs in or gains privilege, and the record can be destroyed by the server at any moment.',
  'picture': 'A support tool adds an impersonation feature. An agent clicks impersonate, the server swaps the user in the existing session, and the agent becomes the customer. The session identifier never changes, so a session that was already hijacked before the click becomes a hijacked customer session, and the audit log shows the agent acting as a customer with no record of how the privilege arrived.',
  'aside': 'The interview version is usually about invalidation: how do you log someone out everywhere, right now, when you only have a cookie. The answer that lands is that the cookie is a pointer, not the authority, and that the pointer has to be revocable on the server.',
 },
 'why': {
  'problem': 'Sessions fail quietly in the direction of staying valid too long. A cookie without HttpOnly is readable by one XSS. A cookie without SameSite is sent on a cross site request. A session that does not rotate on login keeps an attacker chosen identifier alive, which is session fixation. A session store that never expires leaves records forever, and a logout that only deletes the cookie leaves the record valid for anyone who has a copy. None of these produce an error, and all of them are found by an auditor rather than by a test.',
  'before': 'Before frameworks did it for you, session management was a table, a random id and a cookie, and everyone wrote it themselves, which meant everyone wrote it slightly differently and some of them wrote it badly. Frameworks standardised the mechanics and left the decisions: rotation, expiry, revocation and what to do across devices are still yours, and they are where the incidents are.',
  'aside': 'The engineering surface is the session store and the policy around it. Redis with an expiry, a version counter for revocation, and a cookie with the right attributes will cover more ground than any amount of login hardening, because the session is what an attacker wants after the password stage is over.',
 },
 'concepts': [
  {'name': 'What a session actually is',
   'body': 'HTTP has no memory, so a session is a server side record plus a cookie that points at it. The record is the authority: it holds the user id, the tenant, the authentication time, the last seen time, the privilege version and whatever else the application needs to answer who is asking. The cookie is a pointer, and the important consequence is that deleting the cookie does not end the session, because the record still exists and anyone holding a copy of the identifier can still use it. That is why logout has to destroy the record, and why a stolen cookie keeps working after the victim closes their browser. The other consequence is that the record is where policy lives: idle timeout, absolute lifetime, device label, IP or user agent binding if you want it, and the version number that lets you revoke every session a user has by incrementing one column. Applications that store user data in a signed cookie instead of a record lose all of that, because a signed cookie cannot be revoked, only outlived.',
   'code': '''CREATE TABLE sessions (
  id_hash     BYTEA PRIMARY KEY,          -- hash of the random id, never the id itself
  user_id     BIGINT NOT NULL,
  tenant_id   TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL,
  last_seen   TIMESTAMPTZ NOT NULL,
  expires_at  TIMESTAMPTZ NOT NULL,       -- absolute lifetime
  privilege_version INT NOT NULL,         -- bump to revoke everything for this user
  device      TEXT, ip INET
);''',
   'lang': 'sql'},
  {'name': 'Session identifiers and weak IDs',
   'body': 'A session identifier is a bearer credential: whoever has it is the user. That makes it the thing to get right first. It must come from a cryptographically secure random source, be at least 128 bits, and be encoded so it survives a cookie without ambiguity. It must not be predictable, which rules out timestamps, counters, user ids, and anything derived from them. It must not be sequential, because an attacker with one identifier can guess the next. And it must not be guessable from a pattern, which is what the classic weak identifiers were: a hash of the username, a base64 of the login time, an incrementing number with a checksum. The practical check is to generate a few million identifiers from your implementation and look at the entropy and the structure, because a bug in this code is invisible in normal use. Store a hash of the identifier rather than the identifier itself, so a database read does not hand an attacker live sessions, and compare with a constant time comparison.',
   'code': '''// 256 bits from the platform CSPRNG, base64url, hashed at rest
const crypto = require("crypto");
const base64url = (buf) => buf.toString("base64url");
const id = base64url(crypto.randomBytes(32));
const idHash = crypto.createHash("sha256").update(id).digest();

await db.query(
  "INSERT INTO sessions (id_hash, user_id, tenant_id, created_at, last_seen, expires_at, privilege_version) " +
  "VALUES ($1, $2, $3, now(), now(), now() + interval '12 hours', $4)",
  [idHash, user.id, tenant.id, user.privilegeVersion],
);
res.cookie("sid", id, cookieOptions);''',
   'lang': 'js'},
  {'name': 'Session fixation',
   'body': 'Session fixation is the attack where an attacker gets a session identifier into a victim browser before login, so that when the victim logs in the attacker session becomes an authenticated one. Three ways it happens: the application accepts an identifier from the URL or a form parameter, the application does not issue a new identifier on login, or a subdomain can set cookies for the parent domain. The defence is one rule and it is easy: always issue a brand new identifier at the moment authentication succeeds, and destroy the old record. The same rule applies at every privilege change, including impersonation, a role change, and switching tenant, because the risk is identical. The subtle failure is a framework that regenerates the id on login but keeps the old record alive for a grace period, which leaves the attacker session valid; regenerate means destroy and replace, not copy. And a login form that accepts a session id in the query string is a fixation vulnerability by design, so never accept identifiers from anywhere except the cookie. The test that proves the rule is two requests: capture the cookie before login, log in, and assert the cookie value afterwards is different and that the old value no longer resolves to a session. Run it for every path that changes privilege, not only for login, because impersonation and tenant switching are the paths people forget and they are the ones where the consequence is worst.',
   'code': '''// regenerate on every privilege change, destroying the old record
const crypto = require("crypto");
const base64url = (buf) => buf.toString("base64url");

async function regenerateOnPrivilegeChange(req, res, user) {
  await db.query("DELETE FROM sessions WHERE id_hash = $1", [hash(req.cookies.sid)]);
  const id = base64url(crypto.randomBytes(32));
  await db.query(
    "INSERT INTO sessions (id_hash, user_id, tenant_id, created_at, last_seen, expires_at, privilege_version) " +
    "VALUES ($1, $2, $3, now(), now(), now() + interval '12 hours', $4)",
    [hash(id), user.id, user.tenantId, user.privilegeVersion],
  );
  res.cookie("__Host-sid", id, cookieOptions);   // new value, same cookie name
}''',
   'lang': 'js'},
  {'name': 'Server side sessions versus stateless tokens',
   'body': 'A server side session gives you instant revocation at the cost of a lookup on every request. A stateless token gives you no lookup at the cost of revocation, because there is nothing to delete: the token is valid until it expires, and the only way to end it early is to keep a list of the ones you killed, which is the lookup you were avoiding. That trade is the whole argument, and most of the noise around it is people arguing about performance while ignoring the revocation requirement their product actually has. The practical resolution for most applications is a hybrid: a short lived access token for service to service calls, and a server side session for the browser, because the browser is where logout, device lists and sign out everywhere are user visible features. If you do choose stateless for the browser, keep lifetimes to minutes rather than hours, and be explicit in the documentation about what revoking does and does not do.',
   'code': '''# the trade, stated as a table you can defend in a design review
# server side session: 1 lookup per request, revoke = delete row, no token in JS
# stateless token:     0 lookups, revoke = deny list (a lookup) or wait for expiry
# hybrid:              short access token for APIs, session for the browser''',
   'lang': 'text'},
  {'name': 'Cookie attributes that matter',
   'body': 'Five attributes decide what a session cookie can do. HttpOnly stops scripts from reading it, which turns an XSS from a session theft into a nuisance. Secure stops the browser sending it over plain HTTP, which is the difference between a session and a session on an open network. SameSite controls whether the cookie rides along on cross site requests: Lax sends it on top level navigation, Strict never sends it cross site, None requires Secure and is what you use when an embedded context needs it. Path and Domain narrow where the cookie is sent, and Domain is the one to leave unset, because setting it to your parent domain shares the session with every subdomain, including the one that hosts the marketing site. Then add __Host- as a prefix, which forces Secure, no Domain and Path equals slash, and stops a subdomain from overwriting the cookie. The reason the prefix matters more than it sounds is that a subdomain is often a marketing landing page, a documentation site or a vendor integration, and any of those being able to set a cookie for the parent domain means any of them can fixate a session. The combination that works for a normal web application is __Host-sid with HttpOnly, Secure, SameSite=Lax, Path equals slash and no Domain, plus a CSRF token for state changing requests, because Lax still allows top level GET navigation.',
   'code': '''res.cookie("__Host-sid", id, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",       // "strict" if you can accept the UX cost on inbound links
  path: "/",
  maxAge: 12 * 3600_000,
  // domain: unset on purpose; setting it shares the session with every subdomain
});

// and a CSRF token for state changing requests, because Lax is not a CSRF defence
app.use((req, res, next) => { res.locals.csrf = req.session.csrf; next(); });''',
   'lang': 'js'},
  {'name': 'Expiry, idle timeout and absolute lifetime',
   'body': 'Two clocks and one rule. The idle timeout ends a session that has not been used for a while, which is the one users experience as being logged out overnight. The absolute lifetime ends a session that has been alive too long regardless of activity, which bounds the damage from a session stolen months ago. A reasonable default for a business application is thirty minutes idle and twelve hours absolute, with the absolute window shorter for administrative roles. The subtlety is where the clocks are checked: on the server, against the stored record, not in the cookie, because a cookie expiry is a hint to the browser and the browser is not a security boundary. The other subtlety is sliding versus fixed: a sliding idle window that refreshes on every request keeps an active session alive forever, which is exactly what an attacker with a stolen cookie wants, so the absolute cap has to be enforced separately. And the cookie maxAge should be set to the absolute lifetime, so the browser and the server agree about when to stop.',
   'code': '''// both clocks, checked on the server, against the record
async function loadSession(id) {
  const s = await db.one("SELECT * FROM sessions WHERE id_hash = $1", [hash(id)]);
  if (!s) return null;
  if (s.expires_at <= now()) return null;                          // absolute lifetime
  if (s.last_seen < now() - IDLE) return null;                     // idle timeout
  await db.query("UPDATE sessions SET last_seen = now() WHERE id_hash = $1", [hash(id)]);
  return s;
}
const IDLE = 30 * 60_000;''',
   'lang': 'js'},
  {'name': 'Revocation and sign out everywhere',
   'body': 'Revocation is the property that separates a session from a token, and it comes in three shapes. Destroy one session, which is logout and it must delete the record, not only the cookie. Destroy all sessions for a user, which is what sign out everywhere means and what an incident response needs, implemented as a delete by user or as a privilege version bump that invalidates every record carrying the old version. And destroy everything for a tenant, which is what an enterprise customer asks for when someone leaves and the SCIM integration is not enough. The version bump is the pattern worth knowing, because it works without scanning the store: every session record carries the user privilege version at creation, and validation compares it against the current value, so one update invalidates every session immediately. Whichever mechanism you use, the audit matters: record who revoked what and when, and show the user their active devices so they can end a session they do not recognise.',
   'code': '''// sign out everywhere without scanning the session store
UPDATE users SET privilege_version = privilege_version + 1 WHERE id = $1;
// and validation rejects any session carrying an older version
SELECT s.* FROM sessions s JOIN users u ON u.id = s.user_id
WHERE s.id_hash = $2 AND s.privilege_version = u.privilege_version;

// plus a device list the user can act on
SELECT device, ip, last_seen FROM sessions WHERE user_id = $1 ORDER BY last_seen DESC;''',
   'lang': 'sql'},
  {'name': 'Invalidation failures in the wild',
   'body': 'The recurring finding in assessments is a logout that clears the cookie and leaves the record, so a copied cookie keeps working. The second is a password change that does not touch sessions, so a compromised account stays compromised after the password is reset, which is the exact moment the attacker expects to be locked out. The third is a role change that takes effect only at the next login, so a demoted user keeps their old privileges until they sign out. All three are the same bug: the session record holds a copy of something that changed elsewhere and nothing reconciles them. The fix is a version column on the user, bumped whenever anything security relevant changes, password, role, MFA enrolment, and a check on every request that the session version matches. That one column closes all three, and it costs a join you are probably already doing to load the user. The way to find these in an audit is to list every endpoint that changes something security relevant and ask, for each one, what it does to the sessions table. Password reset, email change, MFA enrolment, role change, tenant change, account suspension and SCIM deactivation are the seven that matter, and a system that handles five of them is a system that will be reported for the other two.',
   'code': '''// bump on every security relevant change, in the same transaction
await db.tx(async (t) => {
  await t.query("UPDATE users SET password_hash = $1, privilege_version = privilege_version + 1 WHERE id = $2",
                [newHash, userId]);
  await t.query("UPDATE sessions SET expires_at = now() WHERE user_id = $1 AND id_hash <> $2",
                [userId, currentHash]);     // keep the current device, kill the rest
});''',
   'lang': 'js'},
 ],
 'worked': [
  {'title': 'The logout that did not log anyone out',
   'problem': 'A security assessment finds that after logout, a copied session cookie still works for the full twelve hours. The logout endpoint clears the cookie in the browser, the user sees the login page, and the session record sits in Redis until it expires. Nothing in the product looks broken.',
   'steps': [
    {'text': 'Reproduce it with two clients: log in, copy the cookie, log out in the first client, then use the copy.',
     'code': '''curl -c jar -X POST /login -d 'user=priya@example.com' -d 'pass=correct-horse-battery'
SID=$(grep sid jar | awk '{print $7}')
curl -X POST -b "sid=$SID" /logout            # 204
curl -b "sid=$SID" /api/me                     # 200  <- still authenticated''',
     'lang': 'bash'},
    {'text': 'Make logout destroy the record before clearing the cookie, and make the record the only thing that matters.',
     'code': '''app.post("/logout", async (req, res) => {
  const id = req.cookies["__Host-sid"];
  if (id) await db.query("DELETE FROM sessions WHERE id_hash = $1", [hash(id)]);
  res.clearCookie("__Host-sid", { path: "/" });
  res.status(204).end();
});''',
     'lang': 'js'},
    {'text': 'Add the test that would have caught it, using a copied cookie rather than the browser flow.',
     'code': '''it("rejects a copied cookie after logout", async () => {
  const { cookie } = await login();
  await request(app).post("/logout").set("Cookie", cookie).expect(204);
  await request(app).get("/api/me").set("Cookie", cookie).expect(401);
});''',
     'lang': 'js'},
   ],
   'final': 'With the record deleted on logout, the copied cookie returned 401 immediately. The same audit found two other endpoints that cleared cookies without touching the store, and a shared helper now owns logout so no endpoint can implement half of it again.'},
  {'title': 'The impersonation that kept the agent session',
   'problem': 'A support tool lets agents impersonate a customer. The implementation swaps the user id inside the existing session and sets a flag. During a review, someone asks whether an agent session that was hijacked before impersonation becomes a hijacked customer session, and the answer is yes, because the identifier never changed.',
   'steps': [
    {'text': 'Confirm the identifier is unchanged across the privilege change, which is the defect in one observation.',
     'code': '''# before impersonation: sid=abc123, user=agent:42
# after impersonation:  sid=abc123, user=customer:9182   <- same identifier, more privilege''',
     'lang': 'text'},
    {'text': 'Issue a new identifier on every privilege change and keep the original session for the return path, referenced from the new one.',
     'code': '''async function impersonate(req, res, customerId) {
  const agentSession = req.session;
  const id = base64url(crypto.randomBytes(32));
  const version = agentSession.privilegeVersion;
  await db.query(`INSERT INTO sessions (id_hash, user_id, tenant_id, created_at, last_seen,
                    expires_at, privilege_version, impersonator_session)
                  VALUES ($1, $2, $3, now(), now(), now() + interval '1 hour', $4, $5)`,
                 [hash(id), customerId, agentSession.tenantId, version, agentSession.id]);
  res.cookie("__Host-sid", id, cookieOptions);      // new identifier, bounded lifetime
}''',
     'lang': 'js'},
    {'text': 'Make impersonation visible and bounded: a banner, a one hour cap, an audit row, and no ability to change the customer account security settings.',
     'code': '''// audit row written in the same transaction as the session
INSERT INTO audit (actor_user_id, subject_user_id, action, at)
VALUES ($agent, $customer, 'impersonation_start', now());
// and the impersonated session cannot call /account/security/*''',
     'lang': 'sql'},
   ],
   'final': 'With a fresh identifier, a one hour lifetime and an audit row, a hijacked agent session no longer escalates into a customer session, and the audit log answers who acted as whom and when. The return path uses the stored impersonator session id, so the agent gets their own session back without re-authenticating.'},
  {'title': 'The password reset that left the attacker inside',
   'problem': 'A user reports a suspicious login, resets their password, and the activity continues from another country for two days. The reset invalidated the password and nothing else: sessions and refresh tokens kept working, which is exactly what an attacker who already has a session needs.',
   'steps': [
    {'text': 'Check what the reset actually changed: the password hash, and nothing about sessions.',
     'code': '''SELECT count(*) AS live_sessions FROM sessions
WHERE user_id = $1 AND expires_at > now();       -- 6, including two from unknown devices''',
     'lang': 'sql'},
    {'text': 'Bump a privilege version in the same transaction as the password change, so every session and token becomes invalid immediately.',
     'code': '''const h = await hashPassword(newPassword);
const uid = user.id;
await db.tx(async (t) => {
  await t.query("UPDATE users SET password_hash = $1, privilege_version = privilege_version + 1 WHERE id = $2", [h, uid]);
  await t.query("UPDATE refresh_tokens SET revoked_at = now() WHERE user_id = $1", [uid]);
});
// validation compares session.privilege_version to users.privilege_version on every request''',
     'lang': 'js'},
    {'text': 'Tell the user what happened and give them the device list, because the next question is always which sessions are still open.',
     'code': '''// email: "your password was changed, all other sessions were signed out"
// and a page listing devices with a revoke button per row''',
     'lang': 'text'},
   ],
   'final': 'The version bump ended every session within one request, the refresh tokens were revoked, and the account was clean within a minute of the reset. The rule now applies to every security relevant change, including MFA enrolment and email change, because the same reasoning holds.'},
  {'title': 'The session that lived for eleven months',
   'problem': 'An analytics query on the sessions table shows a session created eleven months ago and last seen yesterday. The application has a thirty minute idle timeout in the config, so nobody can explain it. The session belongs to an internal admin tool.',
   'steps': [
    {'text': 'Look at the distribution of session age and last seen, which is the query that turns a mystery into a pattern.',
     'code': '''SELECT date_trunc('month', created_at) AS cohort, count(*),
       max(now() - created_at) AS oldest_age, max(now() - last_seen) AS longest_idle
FROM sessions WHERE expires_at > now() GROUP BY 1 ORDER BY 1;''',
     'lang': 'sql'},
    {'text': 'Find the code path that never checks expiry: a background job and a websocket handler that both authenticate once at connection time.',
     'code': '''// websocket: authenticated at connect, then trusted forever
const IDLE = 30 * 60_000;
const verifyAtConnect = (req) => loadSession(req.cookies["__Host-sid"]);
const isExpired = (s) =>
  !s || s.expires_at <= new Date() || s.last_seen < new Date(Date.now() - IDLE);

wss.on("connection", (socket, req) => {
  const s = verifyAtConnect(req);                 // never rechecked after this line
  setInterval(() => { if (isExpired(s)) socket.close(); }, 60_000);   // the missing line
});''',
     'lang': 'js'},
    {'text': 'Enforce expiry centrally, including on long lived connections, and cap absolute lifetime at twelve hours regardless of activity.',
     'code': '''// one place that decides, called by HTTP middleware and by the socket keepalive
function sessionValid(s, now) {
  return s.expires_at > now && s.last_seen > now - IDLE;
}
// and expires_at is set from created_at + 12h, never extended''',
     'lang': 'js'},
   ],
   'final': 'With expiry enforced on the websocket keepalive and an absolute lifetime that is never extended, the oldest live session fell to under twelve hours and the eleven month record expired. The lesson was that a policy in config is not a policy until every entry point consults it.'},
 ],
 'mistakes': [
  {'title': 'Logout that only clears the cookie',
   'wrong': 'The logout endpoint calls clearCookie and redirects. The record stays in the store until it expires, so a copied cookie keeps working and the user believes they are signed out.',
   'right': 'Delete the session record first, then clear the cookie, and treat the record as the only authority. Test it with a copied cookie rather than through the browser.',
   'why': 'The cookie is a pointer and the record is the session, so removing the pointer ends nothing. You catch it with a test that reuses the cookie after logout and expects a 401.'},
  {'title': 'A session identifier that survives login',
   'wrong': 'The framework creates a session on the first request and login just sets the user inside it, so the identifier an attacker planted before login becomes authenticated. This is session fixation, and it looks like a normal login.',
   'right': 'Issue a brand new identifier on every privilege change, including login, impersonation, a role change and tenant switch, and destroy the old record rather than copying it.',
   'why': 'An identifier that existed before authentication may have been chosen by someone else. You catch it by asserting that the cookie value before login differs from the value after.'},
  {'title': 'A session cookie without HttpOnly or SameSite',
   'wrong': 'The cookie is set with only a name and a value, so any script can read it and the browser sends it on cross site requests. One XSS or one cross site form is a full account takeover.',
   'right': '__Host- prefix, HttpOnly, Secure, SameSite=Lax, Path equals slash, no Domain, plus a CSRF token for state changing requests.',
   'why': 'Cookie attributes are the only thing standing between a session and a script tag. You catch it by reading the Set-Cookie header in production, not by reading the code that sets it.'},
  {'title': 'An idle timeout with no absolute lifetime',
   'wrong': 'The session refreshes its expiry on every request, so an active session lives forever and a stolen cookie used once a day never dies. There is no upper bound on how long a session can exist.',
   'right': 'Two clocks: a sliding idle timeout and a fixed absolute lifetime that is never extended, both enforced on the server against the record.',
   'why': 'Sliding expiry is exactly what an attacker with a stolen cookie needs. You catch it by querying the age distribution of live sessions, which shows the long tail immediately.'},
  {'title': 'A password change that leaves sessions alive',
   'wrong': 'The reset updates the password hash and nothing else, so an attacker with a session or a refresh token keeps access after the user has done exactly what they were told to do.',
   'right': 'A privilege version bumped in the same transaction as any security relevant change, checked on every request, with refresh tokens revoked and the current device kept if you want it.',
   'why': 'A password reset is an incident response action and it has to end access, not just change a secret. You catch it by rehearsing the reset and checking the sessions table afterwards.'},
 ],
 'interview': [
  {'q': 'What is a session, mechanically?',
   'a': 'A server side record plus a cookie that points at it. The record holds the user, tenant, creation time, last seen, absolute expiry and a privilege version. The cookie holds an opaque random identifier. The record is the authority, so deleting the cookie ends nothing and destroying the record ends everything.'},
  {'q': 'How do you generate a session identifier?',
   'a': 'At least 128 bits, ideally 256, from the platform CSPRNG, encoded base64url, and stored hashed with SHA-256 so a database read does not hand out live sessions. No timestamps, no counters, no derivation from the user id, and comparison in constant time.'},
  {'q': 'What is session fixation and how do you prevent it?',
   'a': 'An attacker plants an identifier in the victim browser before login so the post-login session is one the attacker knows. Prevention is to issue a new identifier and destroy the old record at every privilege change: login, impersonation, a role change, tenant switch. Never accept an identifier from a URL or form parameter.'},
  {'q': 'Which cookie attributes do you set and why?',
   'a': '__Host- prefix with HttpOnly, Secure, SameSite=Lax, Path slash and no Domain. HttpOnly stops script reads, Secure stops plaintext transit, SameSite stops cross site sends, the prefix stops a subdomain overwriting it, and no Domain stops the session leaking to every subdomain. Plus a CSRF token, because Lax is not a CSRF defence on its own.'},
  {'q': 'How do you implement sign out everywhere?',
   'a': 'Either delete every session row for the user, or bump a privilege version on the user and have validation compare the session version against it, which invalidates everything with one update. Then show the user their device list so they can act on it, and record who revoked what.'},
  {'q': 'Server side sessions or stateless tokens for a browser application?',
   'a': 'Server side sessions, because the browser is where logout, device lists and sign out everywhere are user visible, and all three need revocation. Use short lived tokens for service to service calls where a lookup per request is the cost you are avoiding. If you choose stateless for the browser, keep lifetimes to minutes and document what revocation does not do.'},
  {'q': 'A password reset happens during an incident. What has to happen to sessions?',
   'a': 'Everything ends: bump the privilege version in the same transaction as the password change, revoke refresh tokens, and optionally keep the current device if the user is resetting from it. Then tell the user what happened and show the device list, because the next question is which sessions are still open.'},
  {'q': 'How do you enforce expiry on a websocket or a long lived connection?',
   'a': 'The same check as HTTP, on a timer. Authenticate at connect, then re-evaluate the record every minute and close the connection when the session is expired or the privilege version has changed. A connection that authenticates once and is trusted forever is how a session lives for eleven months.'},
  {'q': 'Design the session store for a million concurrent users.',
   'a': 'A key value store with native expiry, keyed by the hash of the identifier, holding the user, tenant, timestamps and privilege version. Reads on every request, so it has to be local to the application region. Writes on last seen can be sampled rather than every request to avoid write amplification, as long as the idle timeout tolerates the granularity.'},
  {'q': 'How would you audit an application session implementation in an hour?',
   'a': 'Five checks. Generate a few thousand identifiers and look at entropy and structure. Read the Set-Cookie header in production. Compare the cookie before and after login. Log out with a copied cookie and expect 401. Query the age distribution of live sessions. Each one takes minutes and together they find most of what an assessment would.'},
 ],
 'practice': [
  {'task': 'Implement server side sessions properly: random 256 bit identifiers stored hashed, rotation on login and on privilege change, two clocks enforced server side, logout that destroys the record, and a device list.',
   'good': 'A copied cookie fails after logout, the cookie value changes across login, and the oldest live session is bounded by the absolute lifetime. The good version has a test for each of those three rather than a manual check.'},
  {'task': 'Build sign out everywhere and an incident response path: privilege version bump, refresh token revocation, device list with per device revoke, and an audit row for every revocation.',
   'good': 'One update invalidates every session within one request, the current device can be kept, and the audit answers who ended what and when. The good version measures the time from revocation to a 401 and records it.'},
  {'task': 'Write the session audit as a script: identifier entropy, Set-Cookie attributes, cookie value across login, copied cookie after logout, and the age distribution of live sessions.',
   'good': 'Five checks that run against a running application and print a finding per check, so the same script can be run before every release. The good version fails the build on a missing HttpOnly or a session older than the absolute lifetime.'},
 ],
 'next': [
  ['SSO', '/skill/sso/'],
  ['OAuth', '/skill/oauth/'],
 ],
}

VIDEOS = {
 'What a session actually is': {
  'id': 'uRmdTJva7vI', 'title': 'Back to Basics: Managing Your Web Application Session',
  'channel': 'Amazon Web Services', 'length': '4:26', 'views': '7,195',
  'why': 'Four minutes on the record plus pointer model and why the server side record is the authority, which is the idea everything else here builds on. Short and it does not wander.'},
 'Session identifiers and weak IDs': {
  'id': '2dYXOQAwcHw', 'title': 'What are Weak Session IDs?',
  'channel': 'Hacksplaining', 'length': '1:44', 'views': '4,304',
  'why': 'Shows predictable identifiers being guessed in under two minutes, which is the fastest way to make the point that entropy is not optional. Small channel, and the demonstration is the value.'},
 'Session fixation': {
  'id': 'C8VNUgggEzE', 'title': 'What Is Session Fixation? | Session Hijacking Explained',
  'channel': 'The Cyber Basics Channel', 'length': '3:02', 'views': '246',
  'why': 'The attack explained with the identifier swap shown, which is exactly the failure this concept describes. Very small channel, and it is the clearest three minutes on fixation I found.'},
 'Server side sessions versus stateless tokens': {
  'id': 'fyTxwIa-1U0', 'title': 'Session Vs JWT: The Differences You May Not Know!',
  'channel': 'ByteByteGo', 'length': '6:59', 'views': '716,264',
  'why': 'The most balanced comparison of the two models, including the revocation problem that most JWT advocacy skips. It is the video to watch before arguing about this in a design review.'},
 'Cookie attributes that matter': {
  'id': 'aUF2QCEudPo', 'title': 'SameSite Cookie Attribute Explained by Example (Strict, Lax, None & No SameSite)',
  'channel': 'Hussein Nasser', 'length': '13:56', 'views': '83,154',
  'why': 'SameSite explained by watching the requests, which is the only way it sticks, and it covers the Lax versus Strict trade honestly. HttpOnly and Secure are covered briefly; the prefix trick is on this page.'},
 'Expiry, idle timeout and absolute lifetime': {
  'id': 'r5549mXCmjk', 'title': 'Session Lifetime and Logout: Fixation, Timeouts and Tokens That Never Expire',
  'channel': 'Ostorlab Academy', 'length': '7:30', 'views': '15',
  'why': 'Fifteen views and it is the only video that treats the two clocks as separate controls, which is the distinction this concept is built on. Treat it as a starting point and rely on the code above.'},
 'Revocation and sign out everywhere': {
  'id': 'VyyKOFSv7-E', 'title': 'How "Logout From All Devices" Actually Works | JWT, Sessions, Refresh Tokens Explained',
  'channel': 'Learn With Manoj', 'length': '16:23', 'views': '165',
  'why': 'Walks the three mechanisms side by side, which is useful because the right answer depends on whether you have a session store. Very small channel, and the comparison is accurate.'},
 'Invalidation failures in the wild': {
  'id': '2VY5Qbl4_7s', 'title': 'Improper Session Invalidation Allows Full Account Takeover via Reused Session Cookie After Logout',
  'channel': 'JustAPerson', 'length': '1:24', 'views': '117',
  'why': 'A minute and a half showing a reused cookie after logout taking over an account, which is the exact bug this concept opens with. Very small channel, and seeing it done is worth more than reading it.'},
}

DIAGRAMS = {"concept": {
 'What a session actually is': {
  'svg': chain([
   {"t": "Login", "s": "credentials verified, record created", "f": "fails here: the identifier is reused from before login"},
   {"t": "Cookie", "s": "opaque id, HttpOnly, Secure, SameSite", "f": "fails here: no HttpOnly, so a script reads it"},
   {"t": "Lookup", "s": "hash the id, read the record", "f": "fails here: the id is stored raw and a dump hands out sessions"},
   {"t": "Policy", "s": "idle, absolute, privilege version", "f": "fails here: expiry is only in the cookie"},
   {"t": "Destroy", "s": "logout deletes the record", "f": "fails here: logout clears the cookie only"},
  ]),
  'caption': "A session from login to logout, and the five places it stops being a security control.",
  'steps': steps(
   ("Login", "verifies credentials and creates a new session record with a fresh random identifier", "a record plus a cookie", "the application keeps the identifier the browser already had, so a planted one becomes authenticated and fixation succeeds"),
   ("Cookie", "carries the identifier with HttpOnly, Secure, SameSite and the __Host- prefix", "a pointer the browser sends on every request", "the cookie lacks HttpOnly and SameSite, so one script tag or one cross site form is enough to steal or ride the session"),
   ("Lookup", "hashes the incoming identifier and reads the record from the store", "the user, tenant and timestamps", "the identifier is stored raw, so a database read or a backup hands an attacker live sessions for every user"),
   ("Policy", "applies an idle timeout and an absolute lifetime, and compares the privilege version", "a valid session or a rejection", "expiry exists only as a cookie attribute, so the browser decides when the session ends and a copied cookie outlives it"),
   ("Destroy", "deletes the record and clears the cookie on logout, and on any security relevant change", "access that actually ends", "logout clears the cookie and leaves the record, so a copied cookie keeps working for the full lifetime"),
  ),
 },
 'Revocation and sign out everywhere': {
  'svg': chain([
   {"t": "Trigger", "s": "logout, password change, admin action", "f": "fails here: only the current cookie is cleared"},
   {"t": "Scope", "s": "one session, all sessions, or one tenant", "f": "fails here: the code only knows about the current device"},
   {"t": "Mechanism", "s": "delete rows or bump a version", "f": "fails here: nothing compares the version on read"},
   {"t": "Propagation", "s": "every request sees the change", "f": "fails here: cached sessions and long lived sockets keep going"},
   {"t": "Evidence", "s": "audit row and device list", "f": "fails here: nobody can say who ended what"},
  ]),
  'caption': "What has to happen for a revocation to be real, and where it leaks.",
  'steps': steps(
   ("Trigger", "is the event that should end access: a logout, a password change, a role change, or an administrator action", "a reason to revoke", "the trigger only clears the cookie in the current browser, so other devices and any copied cookie are unaffected"),
   ("Scope", "decides what to end: one session, every session for a user, or every session in a tenant", "a set of records", "the implementation only knows about the current device, so sign out everywhere quietly signs out one device"),
   ("Mechanism", "deletes the rows or bumps a privilege version that every session carries", "an invalidation that is cheap and atomic", "the version is bumped but validation never compares it, so nothing is invalidated and the change looks applied"),
   ("Propagation", "makes every request see the change, including cached sessions and long lived connections", "an immediate effect", "sessions are cached in process for five minutes and websockets authenticated once at connect, so access survives the revocation"),
   ("Evidence", "records who revoked what and shows the user their devices", "an audit trail and a user facing control", "no audit row exists, so after an incident nobody can say which sessions were ended or by whom"),
  ),
 },
}, "company": {
 'A healthcare portal and its session policy': {
  'svg': chain([
   {"t": "Login", "s": "MFA, new identifier, record created", "f": "fails here: the identifier is not rotated"},
   {"t": "Every request", "s": "hash lookup, policy check", "f": "fails here: cached sessions skip the version check"},
   {"t": "Privilege change", "s": "role or tenant switch rotates", "f": "fails here: the id survives the change"},
   {"t": "Idle and absolute", "s": "two clocks, server side", "f": "fails here: only the cookie expires"},
   {"t": "Revoke", "s": "record deleted, version bumped, audited", "f": "fails here: logout clears the cookie only"},
  ]),
  'caption': "A clinical session from login to revocation, with the five controls that have to hold.",
  'steps': steps(
   ("Login", "verifies credentials and MFA, creates a new record and issues a new identifier", "an authenticated session", "the identifier is not rotated at login, so a pre-login session planted by an attacker becomes a clinician session"),
   ("Every request", "hashes the identifier, loads the record, and checks idle, absolute and privilege version", "an authorised request", "sessions are cached in process for five minutes to save a lookup, so a revoked session keeps working for the length of the cache"),
   ("Privilege change", "rotates the identifier and issues a new record when a role changes or a tenant is switched", "a session that matches the current privilege", "the role changes inside the existing session, so a demoted user keeps the higher access until they sign out"),
   ("Idle and absolute", "enforces both clocks on the server against the stored record", "a bounded session lifetime", "only the cookie carries an expiry, so a copied cookie outlives the browser and the record never expires on the server"),
   ("Revoke", "deletes or versions out every session, writes an audit row, and updates the device list", "access that ends and can be evidenced", "logout clears the cookie and nothing else, so an offboarded clinician keeps access until the record ages out"),
  ),
 },
}}

COMPANY = [
 {'title': 'A healthcare portal and its session policy',
  'context': 'A clinical portal used by 40 hospitals, 90,000 clinicians, with patient records behind it. Sessions live in Redis, the browser holds a __Host- cookie, and every access is audited. Clinicians work across shared workstations, so idle timeout matters, and they complain loudly when they are logged out mid note. Their incidents are all one of three: a session that outlives an offboarding, a privilege change that does not take effect, or a shared workstation that hands the next person a live session.',
  'flow': [
   {'step': 'A new identifier on every login and every privilege change, with the old record destroyed.',
    'code': '''async function startSession(user, res) {
  const id = base64url(crypto.randomBytes(32));
  await db.query(`INSERT INTO sessions (id_hash, user_id, tenant_id, created_at, last_seen,
                    expires_at, privilege_version) VALUES ($1,$2,$3,now(),now(),$4,$5)`,
                 [hash(id), user.id, user.tenantId, absoluteExpiry(), user.privilegeVersion]);
  res.cookie("__Host-sid", id, { httpOnly: true, secure: true, sameSite: "lax", path: "/" });
}''',
    'lang': 'js'},
   {'step': 'One validation function used by HTTP and by the socket keepalive, so a policy cannot be bypassed by an entry point.',
    'code': '''async function validate(id) {
  const s = await store.get(hash(id));
  if (!s) return null;
  if (s.expires_at <= now()) return null;
  if (s.last_seen < now() - IDLE) return null;
  const v = await users.privilegeVersion(s.user_id);
  if (s.privilege_version !== v) return null;
  await store.touch(s, { sample: 10 });       // write last_seen on one in ten requests
  return s;
}''',
    'lang': 'js'},
   {'step': 'Revocation with a version bump and an audit row, in one transaction.',
    'code': '''BEGIN;
UPDATE users SET privilege_version = privilege_version + 1 WHERE id = $user;
INSERT INTO audit (actor, subject, action, at) VALUES ($actor, $user, 'revoke_all_sessions', now());
COMMIT;
-- every session carrying the old version fails validation on the next request''',
    'lang': 'sql'},
   {'step': 'A device list the clinician can act on, and a workstation guard that ends the session on inactivity in the UI as well as on the server.',
    'code': '''SELECT device, ip, created_at, last_seen FROM sessions
WHERE user_id = $1 AND expires_at > now() ORDER BY last_seen DESC;
-- plus a client side idle warning at 25 minutes and a hard sign out at 30''',
    'lang': 'sql'},
  ],
  'failures': [
   {'what': 'A clinician who left a hospital kept portal access for four days, and the audit could not show which records they had opened after their last shift.',
    'why': 'Logout cleared the cookie only, the session record lived for twelve hours, and there was no revalidation against the identity provider or SCIM. The audit keyed on email rather than a stable subject.',
    'fix': 'Logout deletes the record, every session carries a privilege version that SCIM deactivation bumps, and the audit carries tenant, subject and session id. Access now ends within one request of deactivation.'},
   {'what': 'A demoted user kept administrative access for six hours after their role changed, and an incident review found they had used it twice.',
    'why': 'The role was read from the session at login and cached there, so a change in the user record had no effect until the session ended. Nothing compared the session copy against the current value.',
    'fix': 'The privilege version is bumped on any role change, validation compares it on every request, and the UI re-reads permissions from the API rather than from the login response. A role change now takes effect within one request.'},
   {'what': 'On shared workstations, the next clinician sometimes found themselves logged in as the previous one, because a closed tab does not end a session and the idle timer only existed in the browser.',
    'why': 'Idle timeout was a client side timer that closed the tab, and the server session had no idle check at all. A second person opening the browser resumed the record.',
    'fix': 'Idle timeout enforced server side against last_seen, a hard sign out at the client with a warning first, and the workstation flow now ends the session on window close through a beacon. Shared workstation incidents stopped entirely.'},
  ],
  'question': 'A clinician works on a shared workstation and the next person opens the browser. What has to be true on the server for that not to be a login, and how would you test it?'},
 {'title': 'A fintech app and its device sessions',
  'context': 'A consumer payments app with 3 million monthly users, sessions on web and two mobile apps, and a security team that asks for sign out everywhere after every account takeover report. Web sessions are server side, mobile uses rotating refresh tokens with a server side session record, and there is a device list in settings. Their incidents are all one of three: a refresh token that survives a password change, a session that lives past the absolute lifetime, or a device list that does not match reality.',
  'flow': [
   {'step': 'One session record per device, with a label the user recognises and a privilege version.',
    'code': '''CREATE TABLE sessions (
  id_hash BYTEA PRIMARY KEY, user_id BIGINT NOT NULL, device TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL, last_seen TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL, privilege_version INT NOT NULL, revoked_at TIMESTAMPTZ
);''',
    'lang': 'sql'},
   {'step': 'Any security relevant change bumps the version and revokes refresh tokens in the same transaction.',
    'code': '''await db.tx(async (t) => {
  await t.query("UPDATE users SET password_hash=$1, privilege_version=privilege_version+1 WHERE id=$2", [h, uid]);
  await t.query("UPDATE refresh_tokens SET revoked_at=now() WHERE user_id=$1 AND session_id<>$2", [uid, keep]);
  await t.query("INSERT INTO audit (actor, subject, action) VALUES ($1,$2,'credential_change')", [uid, uid]);
});''',
    'lang': 'js'},
   {'step': 'Absolute lifetime is never extended, and the device list is built from live records rather than from a cache.',
    'code': '''// expires_at is set once at creation and never updated
SELECT device, last_seen, created_at FROM sessions
WHERE user_id = $1 AND revoked_at IS NULL AND expires_at > now()
ORDER BY last_seen DESC;''',
    'lang': 'sql'},
   {'step': 'The mobile app refreshes on foreground and handles invalid_grant by sending the user to login rather than retrying.',
    'code': '''try { await refresh(); } catch (e) {
  if (e.code === "invalid_grant") return logoutToLogin();   // revoked, not a network error
  if (e.retryable) return scheduleRetry();
}''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'After an account takeover report, the user changed their password and the attacker kept access through a mobile refresh token for eleven days.',
    'why': 'The password change updated the hash and nothing else. Refresh tokens were not revoked and sessions were not versioned, so the only thing the change affected was the next login.',
    'fix': 'One transaction now changes the credential, bumps the privilege version and revokes every refresh token except the current device. The measured window from reset to a 401 is under one second, and it is recorded in the runbook.'},
   {'what': 'The oldest live session in the database was four months old, because the idle window was sliding and nothing enforced an absolute cap.',
    'why': 'A single expiry column was extended on every request, which is the definition of a session that never dies as long as someone uses it once a day.',
    'fix': 'Two clocks: last_seen drives the idle timeout and expires_at is fixed at creation. A query on the age distribution of live sessions runs weekly and alerts on anything older than the cap.'},
   {'what': 'The device list showed four devices for a user who owned two, because records were created for every app launch and never cleaned up.',
    'why': 'Each launch created a new session record instead of reusing the existing one for that device, and nothing expired the abandoned ones because their expiry was extended by background sync.',
    'fix': 'One session per device, keyed on a device identifier the app stores in the keychain, with the old record replaced on login. The device list now shows two entries and the user can revoke either.'},
  ],
  'question': 'A user reports their account was accessed from a device they do not recognise. What does your system let you do in the next five minutes, and what does it let you prove afterwards?'},
]

PROJECTS = [
 {'title': 'Sessions you can revoke',
  'brief': 'Build a server side session implementation: 256 bit identifiers stored hashed, rotation on login and privilege change, two clocks enforced server side, logout that destroys the record, a privilege version for sign out everywhere, and a device list.',
  'time': '6 hours',
  'stack': 'Node 22, Redis or Postgres, Express, Vitest, a small HTML device list',
  'steps': [
   {'text': 'Start with the record and the identifier, and store only the hash.',
    'code': '''const id = base64url(crypto.randomBytes(32));
await store.set(hash(id), { userId, tenantId, createdAt: now(), lastSeen: now(),
  expiresAt: now() + 12 * 3600_000, privilegeVersion }, { ttl: 12 * 3600 });
res.cookie("__Host-sid", id, { httpOnly: true, secure: true, sameSite: "lax", path: "/" });''',
    'lang': 'js'},
   {'text': 'One validation function, used everywhere, that checks both clocks and the version.',
    'code': '''async function validate(id) {
  const s = await store.get(hash(id)); if (!s) return null;
  if (s.expiresAt <= now() || s.lastSeen < now() - IDLE) return null;
  if (s.privilegeVersion !== await users.version(s.userId)) return null;
  await store.touch(hash(id)); return s;
}''',
    'lang': 'js'},
   {'text': 'Tests for the four failures: copied cookie after logout, identifier across login, expired idle session, and revoked version.',
    'code': '''it("copied cookie fails after logout"); it("id changes across login");
it("idle session rejected"); it("version bump rejects all sessions");''',
    'lang': 'js'},
  ],
  'done': [
   'A session that rotates on login and privilege change, with the old record destroyed',
   'Logout and sign out everywhere that both end access, proven by reusing a copied cookie',
   'A device list built from live records, with a revoke button per row',
  ],
  'learn': 'A session is a record, not a cookie. Every security property you want comes from something the server can destroy, and the cookie is only how the client asks about it.'},
 {'title': 'A session audit you can run in CI',
  'brief': 'Write a script that audits a running application session implementation: identifier entropy and structure, Set-Cookie attributes in production, cookie value across login, copied cookie after logout, and the age distribution of live sessions.',
  'time': '4 hours',
  'stack': 'Python with requests, a target application, a small report',
  'steps': [
   {'text': 'Sample identifiers and look at length, alphabet and repetition, because structure is where weakness hides.',
    'code': '''ids = [login()["cookie"] for _ in range(2000)]
print(len(set(ids)), "unique of", len(ids), "min length", min(map(len, ids)))''',
    'lang': 'python'},
   {'text': 'Read the actual Set-Cookie header and assert the attributes rather than trusting the code.',
    'code': '''sc = login_response.headers["set-cookie"]
for attr in ("HttpOnly", "Secure", "SameSite=Lax", "__Host-"):
    assert attr in sc, attr''',
    'lang': 'python'},
   {'text': 'Reuse the cookie after logout, and compare the value across login, then fail the build on any of it.',
    'code': '''assert before != after, "identifier did not rotate at login"
assert requests.get(f"{BASE}/api/me", cookies={"__Host-sid": copied}).status_code == 401''',
    'lang': 'python'},
  ],
  'done': [
   'Five checks that run against a live application and print a finding per check',
   'A non zero exit when any check fails, so the pipeline stops the release',
   'A saved baseline of the age distribution of live sessions, reviewed monthly',
  ],
  'learn': 'Session bugs are invisible in normal use and obvious under a scripted check. The audit is worth more than any amount of review, because it tests the running system.'},
 {'title': 'Sign out everywhere with an audit trail',
  'brief': 'Build revocation as a feature: privilege version bump, refresh token revocation, per device revoke, a device list, and an audit row for every revocation. Then measure how long it takes for a revoked session to be refused, and put that number in a runbook.',
  'time': '5 hours',
  'stack': 'Node or Python, Postgres, a scheduler, a small admin page',
  'steps': [
   {'text': 'Bump the version in the same transaction as the change that requires revocation.',
    'code': '''BEGIN;
UPDATE users SET privilege_version = privilege_version + 1 WHERE id = $1;
UPDATE refresh_tokens SET revoked_at = now() WHERE user_id = $1 AND session_id <> $2;
INSERT INTO audit (actor, subject, action, at) VALUES ($actor, $1, 'revoke_all', now());
COMMIT;''',
    'lang': 'sql'},
   {'text': 'Make validation compare the version, and make sure caches do not outlive the change.',
    'code': '''if (s.privilegeVersion !== await users.version(s.userId)) return null;
// and the cache TTL for a session must be shorter than the revocation target''',
    'lang': 'js'},
   {'text': 'Measure the window: revoke, then poll until the API returns 401, and record the number.',
    'code': '''t0=$(date +%s); revoke_all "$USER"
until [ "$(curl -s -o /dev/null -w '%{http_code}' -b "$COOKIE" "$BASE/api/me")" = "401" ]; do sleep 0.5; done
echo "revocation window: $(( $(date +%s) - t0 ))s"''',
    'lang': 'bash'},
  ],
  'done': [
   'A revocation that ends access across devices within a measured number of seconds',
   'An audit table that answers who revoked what, for whom, and when',
   'A runbook line with the measured window, so incident response knows what it is promising',
  ],
  'learn': 'Revocation is a product feature and an incident response tool, not a boolean. The only useful statement about it is a measured time.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "system design", "practical",
 "system design", "debugging", "system design", "system design", "practical"]

PAGE["concepts"].extend([
 {"name": "Concurrent session limits and what they protect",
  "body": "A cap on sessions per user is a security control and a support tool at once. Security: a stolen password used to log in shows up as an extra device, and a cap of five means the attacker either cannot get in or evicts something the user notices. Support: the device list gives the user a way to end a session they do not recognise, which is the only remedy a user has without a password reset. The mechanics are a count, an eviction policy and a lock. On login, count the live sessions for the user, evict the oldest by last_seen if the count is at the limit, then insert, and do all three in one transaction or under a per-user advisory lock, because two simultaneous logins otherwise both read count four and both insert. Decide whether a new login refuses with a message or evicts silently; eviction is friendlier and refusal is safer for admin roles, and either way the eviction has to be recorded or the device list starts lying. Watch the case where a mobile app registers a new session on every launch, which burns through the cap and logs the user out of their laptop: identify a device by a stable install id, not by each launch.",
  "code": r"""-- the count and the eviction, in one transaction with a per-user lock
BEGIN;
SELECT pg_advisory_xact_lock(hashtext('sessions:' || $1));

WITH live AS (
  SELECT id_hash FROM sessions
  WHERE user_id = $1 AND expires_at > now()
  ORDER BY last_seen ASC
)
DELETE FROM sessions
WHERE id_hash IN (SELECT id_hash FROM live OFFSET 4);   -- keep the four newest

INSERT INTO sessions (id_hash, user_id, tenant_id, created_at, last_seen, expires_at, privilege_version, device)
VALUES ($2, $1, $3, now(), now(), now() + interval '12 hours', $4, $5);
COMMIT;

-- the device list the user acts on, which is the point of the limit
SELECT device, ip, last_seen FROM sessions
WHERE user_id = $1 AND expires_at > now() ORDER BY last_seen DESC;""",
  "lang": "sql"},
 {"name": "Refresh tokens and how they link to the session",
  "body": "A refresh token exists so the access token can stay short. The access token lives minutes and is checked without a lookup; the refresh token lives days or weeks and is the thing you can revoke, which means it has to be a row, not a signed blob you cannot delete. Link it to the session: the refresh row carries the session id, so signing out one device deletes one session and its refresh token, and sign out everywhere deletes the family. Rotate on every use and detect reuse: issue a new token with each refresh, mark the old one used, and if a used token is presented again treat it as theft, revoke the whole family and force a login. Store a hash of the token, never the token. Bind it loosely: a refresh from a different device or country than the one it was issued to is a signal, so raise a risk score or require a second factor rather than hard failing, or you will sign out everyone whose phone changed network. Two failure modes to avoid: a refresh token that outlives the session it belongs to, which makes sign out everywhere a lie, and a rotation that issues the new token before the old one is marked, which leaves a window where both work.",
  "code": r"""import hashlib, secrets

SESSIONS = {}   # session_id -> {"current": hash, "used": set of hashes}
TOKENS = {}     # token hash -> session_id

def issue(session_id):
    token = secrets.token_urlsafe(32)
    h = hashlib.sha256(token.encode()).hexdigest()
    SESSIONS.setdefault(session_id, {"current": None, "used": set()})
    SESSIONS[session_id]["current"] = h
    TOKENS[h] = session_id
    return token

def refresh(presented):
    h = hashlib.sha256(presented.encode()).hexdigest()
    sid = TOKENS.get(h)
    if sid is None or sid not in SESSIONS:
        raise PermissionError("unknown or revoked")       # sign out everywhere lands here
    if h in SESSIONS[sid]["used"]:
        del SESSIONS[sid]                                 # reuse: revoke the whole family
        raise PermissionError("reuse detected, family revoked")
    SESSIONS[sid]["used"].add(h)                          # mark before issuing the next
    return issue(sid)

t1 = issue("s1")
t2 = refresh(t1)
print(t1 != t2)                                           # True: rotated on use
try:
    refresh(t1)                                           # the old token presented again
except PermissionError as e:
    print(e)                                              # reuse detected, family revoked
try:
    refresh(t2)                                           # the family is now gone
except PermissionError as e:
    print(e)                                              # unknown or revoked""",
  "lang": "python"},
 {"name": "Sticky sessions versus a shared store",
  "body": "Sticky sessions keep a user on one instance so an in-memory session stays valid. They work, and they fail in specific ways: a deploy or a crash loses every session on that instance, the balancer's hashing makes load uneven when a few users are heavy, and autoscaling cannot move existing sessions onto the new instances. Sticky is defensible only when the session is small, losing it costs a re-login, and no shared store is available; even then a signed cookie that any instance can validate is better, because it has the same property without the affinity. A shared store costs one lookup per request, usually well under a millisecond inside the same network, and buys three things: any instance can serve any request, deploys stop being a logout event, and revocation is a delete. The migration is mechanical: move the payload into the store, keep the cookie as an opaque id, and for one deploy window accept both the old in-memory session and the new store record so nobody is signed out mid-rollout. The trap in the other direction is a store that is not highly available, because then the session store becomes the single point of failure that the stateless application was supposed to remove.",
  "code": r"""# sticky: the balancer hashes the cookie, one instance owns the session
upstream app {
    hash $cookie___Host_sid consistent;      # consistent hashing, so a lost node moves few users
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

# shared: the cookie is an id, any instance can serve, revocation is a delete
# session read on every request: 1 GET, about 0.2ms in the same network
# session write on last_seen: 1 SET with a TTL, or once a minute instead of per request

# what a deploy does to each
# sticky: every session on a restarted instance is gone (a re-login wave)
# shared: nothing, because the record was never in the process""",
  "lang": "bash"},
 {"name": "Scaling the session store",
  "body": "Sessions are a small-value, high-read, high-write workload: one read per request, one write per request if you update last_seen every time, and a TTL on every key. Size it before choosing a topology. A 500-byte record for a million concurrent users is 500MB, which fits in one instance, so the first answer is usually a bigger box rather than a cluster. Then cut the writes, because updating last_seen on every request doubles the load for no user-visible benefit: update it at most once a minute per session, and treat the idle timeout as coarse. Shard by a hash of the session id when one instance is genuinely not enough, and note that read replicas do not help a session read that follows its own write, so reads go to the primary or you accept that a session written a millisecond ago might not be visible. Set maxmemory-policy to noeviction, because evicting a session signs a user out silently and a store that fills up should page you instead. Decide persistence explicitly: losing the store on restart means a re-login wave, which is acceptable for a shop and not for a bank, and the answer belongs in the design rather than in an incident review.",
  "code": r"""# size it first: bytes per session, times concurrent users
per_session = 500
users = 1_000_000
print(per_session * users / 1e6, "MB")          # 500 MB: one instance, not a cluster

# then cut the write amplification: last_seen once a minute, not once a request
reads_per_s = 200_000
writes_if_per_request = reads_per_s
writes_if_per_minute = reads_per_s / 60
print(writes_if_per_request, writes_if_per_minute)   # 200000 vs 3333

# the redis settings that matter for a session store
# maxmemory-policy noeviction        <- never evict a session to make room
# maxmemory 2gb                     <- and alert at 70% of it
# save ""                           <- no snapshot, if a re-login wave is acceptable
# appendonly no""",
  "lang": "python"},
 {"name": "Cookie size limits and what belongs in the cookie",
  "body": "A cookie has to fit in an HTTP header, and browsers allow about 4KB per cookie with a cap on how many a domain may hold. That limit is not the real constraint. The real constraint is that every request carries every cookie, so a 3KB session cookie adds 3KB to every image, script and API call unless the path scopes it away, and on a mobile network that is latency and data the user pays for. Signed cookies that carry the name, roles and permissions of the user grow until they hit the limit, and then the failure is not an error: the browser drops the cookie or truncates it, and the user is signed out or, worse, the application reads a partial set of claims. Keep the cookie to an opaque identifier, which is 43 characters in base64url for 256 bits, and put everything else in the record. If you must carry claims, keep the whole cookie under a few hundred bytes and measure it, because frameworks that chunk large cookies into several cookies multiply both the header cost and the number of things that can go wrong. The check is one line in a test: assert the Set-Cookie header is under your budget.",
  "code": r"""import base64, os

# an opaque identifier: 32 bytes, base64url, no padding
sid = base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("=")
print(len(sid), "chars")                  # 43

# a signed cookie carrying claims grows with the claims, not with the user
claims = {"sub": "u-9182", "roles": ["admin", "billing", "support"], "tenant": "acme"}
import json
payload = json.dumps(claims, separators=(",", ":"))
print(len(payload), "bytes of JSON before signing")     # 70, and the signature adds about 44

# the test that keeps it honest
LIMIT = 1024                              # your budget, well under the 4KB browser limit
def assert_cookie_budget(set_cookie_header):
    assert len(set_cookie_header) < LIMIT, f"cookie is {len(set_cookie_header)} bytes"

assert_cookie_budget(f"__Host-sid={sid}; Path=/; HttpOnly; Secure; SameSite=Lax")""",
  "lang": "python"},
 {"name": "Cross-domain and SSO sessions",
  "body": "A session cookie belongs to one site, and site is narrower than most teams expect: app.example.com and api.example.com are the same site for SameSite, different origins for CORS, and a cookie set with Domain=example.com is shared with every subdomain, including the marketing site a vendor controls. Third-party cookie blocking ended the old silent-renew pattern, where an invisible iframe on the identity provider's domain refreshed the token: browsers now block storage in that context, which is why current designs use a top-level redirect or a backend for frontend that holds the tokens server side and gives the browser only its own session cookie. With SSO there are two sessions, and both have to be reasoned about: the identity provider session, which decides whether the user is asked to authenticate again, and the application session, which decides what they may do. Logout has to reach both, which means the provider must send a back-channel logout POST to each application (or a front-channel redirect chain), signed, carrying the session id that application issued. An application that ignores that POST leaves its session alive, and the next visit silently signs the user back in through the still-valid provider session, which is the most common SSO logout bug.",
  "code": r"""# the back-channel logout the identity provider POSTs to every application
# Content-Type: application/x-www-form-urlencoded
# logout_token=eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJodHRwczovL2lkcC5leGFtcGxlLmNvbSJ9

# decoded payload (abridged)
{
  "iss": "https://idp.example.com",
  "aud": "shop",
  "iat": 1798000000,
  "exp": 1798000300,
  "jti": "b7c1",
  "events": { "http://schemas.openid.net/event/backchannel-logout": {} },
  "sid": "08a5019c-17e7-40f0-8e2b-1a1f2c9d",
  "sub": "u-9182"
}

# the application has to do exactly two things with it
# 1. verify the signature against the provider's JWKS, and that aud is this application
# 2. delete the session whose sid matches, or every session for sub if sid is absent
DELETE FROM sessions WHERE idp_sid = $1;""",
  "lang": "text"},
 {"name": "Privacy: what a session record may hold",
  "body": "A session record is personal data. It says who was using a device, from which address, and when, and that makes it subject to the same rules as any other personal data even though it lives in a cache-like store. Keep the minimum the feature needs: user id, timestamps, a device label, and an approximate location only if the device list shows one. An IP address is personal data in most regimes, so give it a retention period and truncate or hash it when the session ends if the address is only there for a support question. Never log the raw session identifier: logs get copied to systems with weaker access control, and an identifier in a log file is a live credential. Cookies split into strictly necessary, which includes the session cookie, and everything else, which under the ePrivacy rules most EU-facing products follow needs consent, so an analytics cookie set on the login page is a compliance bug rather than a marketing choice. Retention has to be enforced by a job, not by good intentions, and a subject access request has to be answerable, which means the record should be able to say which devices and when, and be deletable by user id.",
  "code": r"""-- retention: expired sessions go, and addresses are truncated on the way out
DELETE FROM sessions WHERE expires_at < now() - interval '7 days';

UPDATE sessions
SET ip = set_masklen(ip, 24)                 -- keep the network, drop the host
WHERE expires_at < now();

-- what a subject access request needs, and nothing more
SELECT device, host(ip) AS network, created_at, last_seen
FROM sessions WHERE user_id = $1 ORDER BY last_seen DESC;

-- deletion on request, which also ends the sessions
DELETE FROM sessions WHERE user_id = $1;

-- and the logging rule: log the hash, never the identifier
-- good: session=9f2c1a4e (first 8 hex of the hash)
-- bad:  session=<the whole cookie value>""",
  "lang": "sql"},
 {"name": "Mobile app sessions",
  "body": "A mobile app has no cookie jar, so its session is a token the app stores, and where it stores that token decides how bad a lost phone is. On iOS the Keychain, on Android the Keystore with hardware backing, and nowhere else: shared preferences in plain text are a credential sitting on the file system, readable on a rooted device and included in some backups. Keep the access token short and refresh it, keep the refresh token in the secure store, and bind the refresh token to the device with a stable install id so a copy used elsewhere can be refused. Use the platform biometric gate for the refresh step on sensitive actions rather than for every request, because a fingerprint prompt on every API call is a feature nobody uses twice. Handle the lifecycle honestly: an app can be backgrounded for days, so last seen is not still active, and the session should be re-checked when it returns to the foreground. And give the server a way to end it remotely: revocation that makes the next refresh fail, plus a push that tells the app to clear its tokens, because a push alone can be ignored by a device that is offline.",
  "code": r"""// Android: the refresh token goes in the Keystore-backed store, not in preferences
val store = EncryptedSharedPreferences.create(
    context, "session", MasterKey.Builder(context).setKeyScheme(AES256_GCM).build(),
    AES256_SIV, AES256_GCM)

store.edit().putString("refresh_token", token).apply()   // encrypted at rest, hardware backed

// the refresh call carries the install id, so a copied token from another device is refused
val body = JSONObject()
    .put("refresh_token", store.getString("refresh_token", null))
    .put("install_id", installId())          // stable for the install, reset on reinstall

// on foreground: do not trust the token, refresh it
override fun onStart() {
    super.onStart()
    lifecycleScope.launch { session.refreshIfOlderThan(minutes = 5) }
}

// on revocation: the next refresh returns 401, and the app clears the store and shows login""",
  "lang": "text"}
])
