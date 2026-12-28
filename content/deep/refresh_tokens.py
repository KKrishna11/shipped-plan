# -*- coding: utf-8 -*-
"""Deep page: refresh tokens."""

from diagrams import chain, steps

PAGE = {
 'title': 'Refresh tokens',
 'standfirst': 'A refresh token is the long lived credential that lets a short lived access token stay short. It is also the most valuable thing an attacker can steal from your application, because it survives restarts, works from any network and usually lives for weeks. Everything interesting about refresh tokens is about limiting what a stolen one is worth: rotation, reuse detection, binding, revocation and a client that knows what to do when the answer is no.',
 'what': {
  'plain': 'An access token is presented to an API and expires in minutes. A refresh token is presented to the authorisation server and exchanged for a new access token, and it expires in days or weeks. The split exists so that a leaked access token is worth minutes and a leaked refresh token is worth nothing once it is rotated and detected. The server keeps a record per token family, the client keeps the token somewhere safe, and the whole design is about what happens when the two disagree.',
  'picture': 'A mobile app stores a refresh token that never expires and never rotates. A backup from a stolen laptop contains it. The attacker refreshes once a week for four months, the legitimate user never notices, and there is no event anywhere that says a second device is using the same token. The only thing that ends it is the user changing their password, which nothing about the token design requires.',
  'aside': 'The interview version is usually about the race: what happens when two requests refresh at the same time. The answer that lands is that the second one must not be treated as theft, which is why rotation needs a short grace window or a single flight on the client.',
 },
 'why': {
  'problem': 'Refresh tokens are the highest value credential in a typical application and they are usually the least engineered. They get a long lifetime because short lifetimes annoy users, no rotation because rotation is more code, no reuse detection because nothing tells you when it happens, and no binding because binding breaks the mobile client. Each of those choices is defensible alone, and together they produce a credential that is valid for months and undetectable when copied.',
  'before': 'Before refresh tokens, the choice was a long lived access token or a session cookie. The long lived token could not be revoked and the cookie did not work for a native client, so the refresh token was invented to give native clients something revocable. That history explains the design: it is a server side session for clients that cannot use cookies, and it should be treated with the same care.',
  'aside': 'The engineering surface is small and every part of it is a decision: the family model in the database, the rotation and grace logic, the revocation path, the binding, and the client behaviour on failure. Get those five right and a stolen token is worth minutes rather than months.',
 },
 'concepts': [
  {'name': 'What a refresh token is for',
   'body': 'The purpose is to keep access tokens short without making users log in constantly. A short access token limits the blast radius of a leak, and a refresh token lets the client get a new one without the user present. The consequences are worth stating plainly. The refresh token is a bearer credential with a long life, so it is the thing to protect, not the access token. It is presented only to the authorisation server, never to your API, so an API that accepts one is an API that has misunderstood the design. It must be stored where the client can keep a secret, which for a browser means not in the browser at all, and for a native app means the platform keychain rather than app storage. And it must be paired with a server side record, because a refresh token that exists only as a signed string cannot be revoked. That last point is the one people skip: if your refresh token is a self contained JWT with a thirty day expiry, you have built a long lived access token with extra steps. The way to tell the difference in a code review is to ask what happens when someone loses a laptop. With a record, the answer is one update and the session on that device is gone. With a signed string, the answer is wait thirty days or rotate the signing key and log everyone out, and one of those two answers will be chosen by whoever is on call.',
   'code': '''// two credentials, two audiences, two lifetimes
access  = { ttl: 15 * 60,      audience: "api.example.com",        presented_to: "your API" }
refresh = { ttl: 30 * 86400,   audience: "auth.example.com",       presented_to: "the token endpoint only" }

// and a record on the server, so it can be revoked
INSERT INTO refresh_tokens (token_hash, family_id, user_id, client_id, expires_at, created_at)
VALUES ($1, $2, $3, $4, now() + interval '30 days', now());''',
   'lang': 'js'},
  {'name': 'Rotation and reuse detection',
   'body': 'Rotation means every refresh returns a new refresh token and invalidates the old one. Reuse detection means that presenting an already used token is treated as evidence of theft and the whole family is revoked. Together they turn a stolen token from a permanent key into a single use ticket that also tells you it was copied. The mechanics are one conditional update and one branch. The update marks the presented token used only if it is unused and unexpired, and returns the family; zero rows means either an unknown token or a reused one, and the two need different handling. If it is a known token that was already used, revoke the entire family, because the legitimate client and the attacker both hold a token from it and you cannot tell which is which. Then issue the new pair. The failure mode that stops teams shipping this is the legitimate double refresh: a flaky network or two tabs cause the same token to be presented twice, and a strict implementation logs the user out. That is why a short grace window or a client side single flight is part of the design rather than a hack.',
   'code': '''BEGIN;
UPDATE refresh_tokens SET used_at = now()
WHERE token_hash = $1 AND used_at IS NULL AND expires_at > now()
RETURNING family_id, user_id, client_id;
-- rowcount 1: issue a new pair, set replaced_by
-- rowcount 0: check whether the token exists at all
--   exists and used: REUSE -> revoke the family, alert
--   does not exist: unknown token, reject
COMMIT;''',
   'lang': 'sql'},
  {'name': 'Where refresh tokens live',
   'body': 'Three clients, three answers. A browser should not hold a refresh token at all, because anything the browser can read, a script can read, and a refresh token in web storage is a month of access for one XSS. The pattern that works is a backend for frontend: the browser holds an HttpOnly session cookie, the server holds the refresh token and does the refreshing. A native app should hold it in the platform keychain or keystore, not in app storage and not in a file, because a keychain entry survives a backup that a file does not. A server to server client should hold it in a secret manager and treat it as a deployment secret with rotation. The failure that shows up in audits is a mobile app writing the token to local storage for convenience, which makes it readable by anything on a rooted device and included in device backups. The second is a browser app holding a refresh token with a very long life to avoid re-login, which is the same as holding a password.',
   'code': '''// native: keychain, not app storage
await Keychain.setGenericPassword("refresh", token, { service: "com.example.app" });

// browser: no refresh token, a session cookie pointing at a server side record
res.cookie("__Host-sid", sid, { httpOnly: true, secure: true, sameSite: "lax", path: "/" });
// the server holds the refresh token and refreshes on the user behalf

// server to server: secret manager, rotated on a schedule, never in a repo''',
   'lang': 'js'},
  {'name': 'Lifetime policy',
   'body': 'Two clocks again, and a rule about extension. The idle lifetime is how long a refresh token stays valid without use, which is what users experience as being logged out after a month away. The absolute lifetime is how long a family can live regardless of use, which bounds the damage from a token stolen long ago. A sensible default for a consumer app is thirty days idle and ninety days absolute, and for a business app with sensitive data, seven days idle and thirty absolute. The rule that matters is that rotation must not extend the absolute lifetime: a family that rotates daily must still die at the cap, or you have built a token that lives forever as long as it is used, which is exactly what an attacker does. The other rule is that the access token lifetime should be short enough that a revoked refresh token means access ends quickly, fifteen minutes is a reasonable ceiling. And the client should refresh proactively, a minute or two before expiry, rather than reactively on a 401, because the reactive path is where the race lives.',
   'code': '''# policy, written down where the code can read it
IDLE = timedelta(days=30)
ABSOLUTE = timedelta(days=90)

def new_pair(family):
    if family.created_at + ABSOLUTE <= now():
        raise TokenExpired("family_age")          # rotation never extends the cap
    return issue(family.id, expires_at=min(now() + IDLE, family.created_at + ABSOLUTE))''',
   'lang': 'python'},
  {'name': 'Revocation and the deny list',
   'body': 'A refresh token is easy to revoke because there is a record: delete it, or mark the family revoked, and the next refresh fails. Access tokens are the hard part, because a JWT is valid until it expires and the only ways to end it early are a deny list or a very short lifetime. The honest answer for most systems is a short lifetime, fifteen minutes, and no deny list for access tokens, because a deny list is a lookup on every request and a store that grows without bound unless you expire entries exactly when the token would have expired. When you do need immediate revocation, for a password change or an incident, the mechanism that scales is a per user token version in the cache you already have: bump the version and every access token minted with the old version is refused, with the cost of one comparison per request. The pattern to avoid is a deny list keyed by token id with no expiry, which is a memory leak and a source of mystery failures when the list is eventually cleared by a restart.',
   'code': '''# revoke a family, which is the real unit
UPDATE refresh_tokens SET revoked_at = now() WHERE family_id = $1;

# and if access tokens must die immediately, use a version rather than a deny list
SET authz:ver:{user_id} 42            # bumped on password change or incident
# verification: token.ver == cached version, else 401

# a deny list only if you must, and with an expiry equal to the token lifetime
SET deny:{jti} 1 EX 900''',
   'lang': 'redis'},
  {'name': 'The concurrent refresh race',
   'body': 'Two requests fire at once with an expired access token, both refresh with the same refresh token, and with strict rotation the second one is a reuse. The user is logged out for doing nothing wrong, and the logs say theft. Three defences and you should pick one deliberately. A single flight on the client, where refreshes are deduplicated into one promise and the other requests await it, which is the correct fix and does not weaken the server. A short grace window on the server, where a used token presented again within a few seconds returns the same new pair rather than revoking, which tolerates sloppy clients at the cost of a small window where a copied token works. Or a slightly longer access token and proactive refresh, which reduces the frequency of the race rather than handling it. The mistake is to treat every reuse as theft with no grace, which produces support tickets and eventually a team that turns off reuse detection. The second mistake is a grace window so long that it defeats detection, which is anything measured in minutes. The way to choose the number is to measure: log the time between the first and second presentation of a used token for a week, and the legitimate cases will cluster under a few seconds while the real reuses sit hours apart. A twenty second window covers every concurrent case I have seen and leaves the distribution separated, which is what makes the alert usable.',
   'code': '''// client: one refresh in flight, everyone else awaits it
let inFlight = null;
function refresh() {
  inFlight ??= doRefresh().finally(() => { inFlight = null; });
  return inFlight;
}

// server: 20 second grace, returning the same pair rather than revoking
if (row.usedAt && now() - row.usedAt < 20_000 && row.replacedBy) {
  return res.json(await pairFor(row.replacedBy));    // idempotent, not theft
}
if (row.usedAt) { await revokeFamily(row.familyId); return res.status(400).json({ error: "invalid_grant" }); }''',
   'lang': 'js'},
  {'name': 'Binding tokens to the client',
   'body': 'A refresh token presented by a different client should not work. The cheapest binding is to record the client id on the token and check it on refresh, which stops a token issued to one application being redeemed by another, and it costs nothing. The next level is a device identifier that the client sends and the server records, which lets you revoke one device and detect a token used from two devices at once, and it is only as trustworthy as the client. Sender constrained tokens, where the token is cryptographically bound to a key the client holds, are the strong version and they are the right answer for high value clients, at the cost of client complexity and a harder recovery story. Whatever binding you choose, keep the recovery path in mind: a binding that cannot be reset when a user gets a new phone is a support burden, and a support process that resets it by disabling the check is how the binding stops existing. Record what you bound, log when a binding check fails, and treat a failure as a signal rather than as a user error.',
   'code': '''// client binding on refresh: cheap, and it stops cross client redemption
const row = await tokens.byHash(hash(token));
if (row.clientId !== req.clientId) {
  await revokeFamily(row.familyId);
  return res.status(400).json({ error: "invalid_grant" });
}
// and a device id recorded at issue, checked at refresh, resettable through re-authentication
if (row.deviceId && row.deviceId !== req.deviceId) return res.status(400).json({ error: "invalid_grant" });''',
   'lang': 'js'},
  {'name': 'Failure handling in the client',
   'body': 'The client has to distinguish three failures that look the same from the outside. A network failure is retryable and must not log the user out. An expired or revoked refresh token is terminal and must send the user to login. A transient server error on the token endpoint is retryable with backoff. Treating all three as terminal produces users who are logged out in a tunnel, which is a support cost and a trust cost. Treating all three as retryable produces a client that spins forever against a revoked token, which looks like a hang. The pattern that works is a small state machine: on a 401 from the API, attempt one refresh; if the refresh returns invalid_grant, clear local state and route to login with a return path; if it returns a 5xx or the request fails, keep the token, back off and surface a retry rather than a logout. Then make sure the mobile app handles the same cases, because the mobile app is where a revoked token most often appears as a crash or a blank screen.',
   'code': '''async function withAuth(request) {
  let res = await request(access);
  if (res.status !== 401) return res;

  let refreshed;
  try { refreshed = await refresh(); }
  catch (e) {
    if (e.code === "invalid_grant") { clearSession(); return routeToLogin(); }   // terminal
    return { status: 0, error: "offline_retry" };                                // retryable
  }
  return request(refreshed.access);
}''',
   'lang': 'js'},
 ],
 'worked': [
  {'title': 'The token that worked for four months',
   'problem': 'A mobile app issues refresh tokens with no expiry and no rotation. A device backup leaks, and an attacker refreshes weekly for four months. The legitimate user never notices, the token store has one row per user, and there is no signal anywhere that two clients are using the same token.',
   'steps': [
    {'text': 'Confirm the shape: one refresh token per user, no used marker, no family, no expiry.',
     'code': '''\\d refresh_tokens
 id | user_id | token_hash | created_at
----+---------+------------+------------
  1 |    9182 | \\x9f2c41ab77e0 | 2025-08-01        <- the only row, four months old''',
     'lang': 'sql'},
    {'text': 'Add a family model, rotation, and an absolute cap, so a token has a life and a lineage.',
     'code': '''ALTER TABLE refresh_tokens
  ADD COLUMN family_id UUID NOT NULL DEFAULT gen_random_uuid(),
  ADD COLUMN used_at TIMESTAMPTZ,
  ADD COLUMN replaced_by BYTEA,
  ADD COLUMN revoked_at TIMESTAMPTZ,
  ADD COLUMN expires_at TIMESTAMPTZ NOT NULL DEFAULT now() + interval '30 days';''',
     'lang': 'sql'},
    {'text': 'Rotate on every use with reuse detection, and revoke the family when a used token appears again.',
     'code': '''UPDATE refresh_tokens SET used_at = now() WHERE token_hash = $1 AND used_at IS NULL AND expires_at > now()
RETURNING family_id, user_id;
-- zero rows and the token exists: revoke family_id, write a security event, notify the user''',
     'lang': 'sql'},
   ],
   'final': 'After the change, the leaked token produced a reuse event on its next use, the family was revoked and both the attacker and the user were signed out, and the user got a notification naming the device. The absolute cap of ninety days means the worst case for an undetected token is now bounded by policy rather than by luck.'},
  {'title': 'The user who was logged out for opening two tabs',
   'problem': 'Rotation ships, and within a day support sees users logged out mid session. The logs show reuse detection firing on legitimate tokens. The pattern is two tabs or a flaky network: two requests refresh with the same token, the second is treated as theft, and the family is revoked.',
   'steps': [
    {'text': 'Measure it before changing anything: count reuse events per user per day and look at the time between the two uses.',
     'code': '''SELECT user_id, count(*) AS reuses, min(delta) AS min_gap, max(delta) AS max_gap
FROM reuse_events WHERE ts >= now() - interval '1 day'
GROUP BY 1 ORDER BY reuses DESC LIMIT 20;
-- most gaps under 2 seconds: concurrent refresh, not theft''',
     'lang': 'sql'},
    {'text': 'Add a short grace window that returns the same new pair instead of revoking, and make the client single flight.',
     'code': '''if (row.usedAt && now() - row.usedAt < 20_000 && row.replacedBy) return pairFor(row.replacedBy);
if (row.usedAt) { revokeFamily(row.familyId); alert("token_reuse", row); }

// client
let inFlight = null;
const refresh = () => (inFlight ??= doRefresh().finally(() => { inFlight = null; }));''',
     'lang': 'js'},
    {'text': 'Keep the alert for reuses outside the window, because those are the ones worth investigating.',
     'code': '''SELECT count(*) FROM reuse_events
WHERE ts >= now() - interval '1 hour' AND delta > interval '60 seconds';
-- a steady zero is the healthy state; a spike means a real leak''',
     'lang': 'sql'},
   ],
   'final': 'With a twenty second grace window and a single flight client, the false positives disappeared and real reuse events stayed detectable, because a stolen token is used minutes or hours later rather than within the same second. Support tickets about being logged out fell to zero, and the alert kept its signal.'},
  {'title': 'The refresh token in the browser',
   'problem': 'A single page app stores access and refresh tokens in localStorage so the session survives a refresh. A marketing tag is compromised and reads both for six hours, and the attacker keeps a session alive for a month by refreshing.',
   'steps': [
    {'text': 'Quantify the exposure: how long a stolen refresh token is worth, and how many third party scripts run on the origin.',
     'code': '''# refresh lifetime 30 days, 11 third party scripts, 4 of them with no named owner
# exposure window for a stolen token: 30 days, renewable on every use''',
     'lang': 'text'},
    {'text': 'Move to a backend for frontend: no token in the browser, an HttpOnly cookie for the session, tokens on the server.',
     'code': '''// browser: cookie only
await fetch("/api/orders", { credentials: "same-origin" });
// server: refresh happens here, the browser never sees a token
const { access } = await sessions.accessFor(req.session.sid);''',
     'lang': 'js'},
    {'text': 'Add a content security policy and a tag inventory, because the BFF removes the token but not the reason it was stolen.',
     'code': '''Content-Security-Policy: default-src 'self'; script-src 'self' https://trusted.example;
# and a quarterly tag inventory with an owner per script''',
     'lang': 'text'},
   ],
   'final': 'With tokens off the browser, the compromised script could read nothing worth stealing, and the session it could ride was bounded by the cookie and the server side record. The tag inventory cut eleven scripts to four, each with an owner, and the CSP stopped the next one being added quietly.'},
  {'title': 'The revoked token that kept the user in',
   'problem': 'A user reports their account was accessed after they changed their password. The refresh token was revoked, the sessions were destroyed, and yet the attacker kept making API calls for fifteen minutes. The access token was still valid and nothing checked whether it should be.',
   'steps': [
    {'text': 'Confirm the window: the access token lifetime is the upper bound on how long a revoked refresh token still means access.',
     'code': '''# access token ttl 15 min, refresh revoked at 10:00
# attacker made calls until 10:14:59, which is inside the token lifetime''',
     'lang': 'text'},
    {'text': 'Shorten the access token to five minutes for sensitive endpoints, or add a version check for immediate revocation.',
     'code': '''// version check: one comparison per request, immediate revocation
const v = await cache.get(`authz:ver:${payload.sub}`);
if (String(payload.ver) !== v) return res.status(401).json({ error: "token_revoked" });''',
     'lang': 'js'},
    {'text': 'Decide the guarantee per endpoint and write it down, because the answer differs for a balance check and a password change.',
     'code': '''# guarantee, stated in the runbook
# standard endpoints: revocation effective within the access token lifetime (5 min)
# sensitive endpoints (payments, credential change): version check, immediate
# and a measured test that revokes and polls to confirm both numbers''',
     'lang': 'text'},
   ],
   'final': 'Access tokens dropped to five minutes and sensitive endpoints gained a version check, so the worst case fell from fifteen minutes to immediate on the paths that mattered and five minutes elsewhere. The runbook now states both numbers, and a script measures them after every auth change.'},
 ],
 'mistakes': [
  {'title': 'A refresh token that never rotates',
   'wrong': 'The same refresh token is returned for its whole life, so a copied one works indefinitely and there is no event when two clients use it. The only remedy is a password reset, which the design does not require.',
   'right': 'Rotate on every refresh, invalidate the old token, and revoke the family when a used token appears again outside a short grace window.',
   'why': 'A static long lived credential is a password with extra steps. You catch it by counting refresh tokens per user and per family in the database: one row per user is the signature of no rotation.'},
  {'title': 'Treating every reuse as theft with no grace window',
   'wrong': 'Strict rotation with no tolerance means two tabs or a flaky network produce a reuse event, the family is revoked, and a legitimate user is logged out mid session. The team then disables reuse detection because it breaks users.',
   'right': 'A short grace window that returns the same new pair for a repeated presentation within seconds, plus a single flight refresh on the client, with the alert kept for reuses outside the window.',
   'why': 'A detection mechanism that fires on normal behaviour gets turned off. You catch it by measuring the time between the two uses in your reuse events: milliseconds means concurrency, hours means theft.'},
  {'title': 'Storing a refresh token in the browser',
   'wrong': 'A single page app keeps the refresh token in localStorage so the session survives a reload. One XSS, including a compromised third party script, reads it and keeps access for a month.',
   'right': 'A backend for frontend with an HttpOnly session cookie, the refresh token held server side, and a content security policy plus a tag inventory so the XSS has fewer ways in.',
   'why': 'A long lived credential in a place any script can read is the highest value target in the app. You catch it by grepping the client bundle for localStorage and for the token endpoint, which should not be called from the browser at all.'},
  {'title': 'Rotation that extends the absolute lifetime',
   'wrong': 'Every refresh issues a new token with a fresh thirty day expiry, so an active client renews forever and a stolen token that is used weekly never dies. There is no upper bound on the family.',
   'right': 'Two clocks: idle lifetime on the token, absolute lifetime on the family, and rotation never extends the cap. The new expiry is the minimum of the two.',
   'why': 'A sliding window is what an attacker wants and what an inactive user never notices. You catch it by querying the age of the oldest family in use, which should never exceed the cap.'},
  {'title': 'Revoking the refresh token and calling it logout',
   'wrong': 'The refresh token is revoked on logout and the access token keeps working until it expires, so a shared laptop or a copied token still has minutes of access after the user believes they are signed out.',
   'right': 'State the guarantee per endpoint: the access token lifetime is the bound, shortened for sensitive routes, with a version check where immediate revocation matters, and a measured test for both numbers.',
   'why': 'Users and auditors hear logout and assume immediate, and the gap is the access token lifetime. You catch it by rehearsing: revoke, then time how long an API call keeps succeeding.'},
 ],
 'interview': [
  {'q': 'Why do refresh tokens exist at all?',
   'a': 'Because access tokens have to be short to limit the damage of a leak, and users will not log in every fifteen minutes. The refresh token lets a client get a new access token without the user present, and because it is presented only to the authorisation server it can be a server side record that is revocable.'},
  {'q': 'Explain rotation and reuse detection.',
   'a': 'Every refresh returns a new refresh token and marks the old one used. If a used token is presented again, that means two parties hold it, so the whole family is revoked. It turns a stolen token into a single use ticket that also reports the theft, at the cost of needing a grace window for legitimate concurrent refreshes.'},
  {'q': 'What happens when two requests refresh at the same time?',
   'a': 'With strict rotation the second looks like reuse and logs the user out. The fix is a single flight on the client so only one refresh is in flight, plus a short grace window on the server that returns the same new pair for a repeat within seconds. Both together, because either alone leaves a hole.'},
  {'q': 'Where should a refresh token be stored in a browser app?',
   'a': 'Nowhere. A backend for frontend holds it server side and the browser gets an HttpOnly, Secure, SameSite session cookie. Anything the browser can read, a script can read, and a refresh token is a month of access.'},
  {'q': 'How do you revoke access immediately?',
   'a': 'Revoke the refresh family, which stops the next refresh, and for the access token either keep lifetimes short enough that the window is acceptable or add a per user token version checked on every request. A deny list keyed by token id works too and has to expire entries exactly when the token would have.'},
  {'q': 'Design the refresh token table.',
   'a': 'Token hash as the key, family id, user id, client id, device id, issued at, used at, replaced by, expires at, revoked at, and an absolute family cap stored on the family. Hash the token, never store it, and index the family so a revoke is one update.'},
  {'q': 'A refresh token leaked from a device backup. How do you find out?',
   'a': 'Reuse detection, if it is implemented: the attacker refresh produces a reuse event and the family is revoked. Without it, you find out from the user. That is the argument for rotation, not the theory of it: it converts an undetectable compromise into an alert.'},
  {'q': 'How do you bind a refresh token to a client?',
   'a': 'At minimum record the client id and check it on refresh, which stops cross client redemption. Then a device id that the client sends and the server records, which lets you revoke one device and spot two devices using one token. Sender constrained tokens for high value clients, with a recovery path that does not involve disabling the check.'},
  {'q': 'What should the client do when a refresh fails?',
   'a': 'Distinguish three cases. invalid_grant is terminal: clear state and route to login with a return path. A 5xx or network failure is retryable: keep the token and back off rather than logging out. A revoked family is terminal but should also tell the user why, because being signed out on every device is alarming.'},
  {'q': 'How would you test a refresh token implementation?',
   'a': 'Five tests: a second use of a rotated token revokes the family, a concurrent double refresh inside the grace window returns the same pair, a family past its absolute cap cannot refresh, a token from another client is rejected, and a revocation is refused on the next refresh with a measured window for access tokens.'},
 ],
 'practice': [
  {'task': 'Build refresh tokens with rotation and reuse detection: a family model, hashed tokens, a conditional update that marks a token used, family revocation on reuse, a grace window, and an absolute family cap.',
   'good': 'A second use of a rotated token revokes the family and writes a security event, a concurrent double refresh inside the window returns the same pair, and a family past its cap cannot refresh. The good version logs the reuse with the time delta, so real theft and concurrency are distinguishable.'},
  {'task': 'Build the client side: single flight refresh, proactive refresh before expiry, and a state machine that tells invalid_grant apart from a network failure.',
   'good': 'No logout when the network drops, an immediate route to login on invalid_grant with a return path, and exactly one refresh in flight no matter how many requests hit a 401. The good version has a test that fires ten parallel requests with an expired token and asserts one refresh call.'},
  {'task': 'Build a revocation rehearsal: revoke a family and measure how long the refresh fails and how long the access token keeps working, then record both numbers in a runbook.',
   'good': 'Two measured numbers, one for the refresh path and one for the access token window, and a version check on sensitive endpoints that makes the second number zero where it matters. The good version runs the rehearsal in CI against a staging environment.'},
 ],
 'next': [
  ['Session management', '/skill/session-management/'],
  ['OAuth', '/skill/oauth/'],
 ],
}

VIDEOS = {
 'What a refresh token is for': {
  'id': '-Z57Ss_uiuc', 'title': 'What is a Refresh Token and why your REST API needs it?',
  'channel': 'Nick Chapsas', 'length': '4:53', 'views': '158,482',
  'why': 'States the purpose and the split between access and refresh lifetimes in five minutes, which is the framing this page uses. It stops before rotation, so the security half is here rather than in the video.'},
 'Rotation and reuse detection': {
  'id': 's-4k5TcGKHg', 'title': 'Refresh Token Rotation and Reuse Detection in Node.js JWT Authentication',
  'channel': 'Dave Gray', 'length': '35:07', 'views': '79,941',
  'why': 'Builds rotation and reuse detection end to end, including the family concept, which is the part most tutorials skip. Long, and it is the closest thing to the implementation on this page.'},
 'Where refresh tokens live': {
  'id': 'AcYF18oGn6Y', 'title': 'Authentication in React with JWTs, Access & Refresh Tokens (Complete Tutorial)',
  'channel': 'Cosden Solutions', 'length': '23:45', 'views': '347,005',
  'why': 'Shows the browser pattern in full, which is useful precisely because it stores tokens in the browser and you can see what that costs. The backend for frontend argument on this page is the alternative to what it does.'},
 'Lifetime policy': {
  'id': 'r5549mXCmjk', 'title': 'Session Lifetime and Logout: Fixation, Timeouts and Tokens That Never Expire',
  'channel': 'Ostorlab Academy', 'length': '7:30', 'views': '15',
  'why': 'Fifteen views, and it is the only video that separates idle lifetime from absolute lifetime for tokens rather than sessions. Short, and the policy table on this page is the part you can act on.'},
 'Revocation and the deny list': {
  'id': 'jzB4TfmOZyw', 'title': 'How to revoke a JWT token | The JWT lifetime, blacklist and not-before policy',
  'channel': 'Hacker University', 'length': '5:16', 'views': '14,917',
  'why': 'Covers the deny list and the not-before alternative in five minutes, which is the trade this concept is about. It is the clearest explanation of why a deny list needs an expiry.'},
 'The concurrent refresh race': {
  'id': 'YZpbTW4LiBA', 'title': 'Golang Microservices Full Course #19 - Refresh Token Rotation & Token Reuse Detection',
  'channel': 'Ikhda Muhammad Wildani', 'length': '36:00', 'views': '73',
  'why': 'A long build that reaches the concurrent case, which almost no short video does. Very small channel and a different language, so use the chapter list rather than watching it end to end.'},
 'Binding tokens to the client': {
  'id': 'FPTq_Qkc6Es', 'title': 'JWT best practices for max security',
  'channel': 'Hacker University', 'length': '4:49', 'views': '14,990',
  'why': 'Covers binding and audience checks as a checklist, which is the right shape for this concept. It does not go as far as sender constrained tokens, and the trade is on this page.'},
 'Failure handling in the client': {
  'id': 'msZmNdmRs0o', 'title': 'Why Your Access Token Dies After an Hour | Refresh Tokens & ID Tokens, OAuth 2.0 Part 4',
  'channel': 'NexaSecure AI', 'length': '3:40', 'views': '25',
  'why': 'Explains expiry from the client point of view, which is where the retry versus logout decision lives. Very small channel, and the state machine on this page is the practical version.'},
}

DIAGRAMS = {"concept": {
 'Rotation and reuse detection': {
  'svg': chain([
   {"t": "Refresh", "s": "token presented to the token endpoint", "f": "fails here: the token is accepted by the API as well"},
   {"t": "Claim", "s": "conditional update marks it used", "f": "fails here: read then write lets two requests both succeed"},
   {"t": "Issue", "s": "new pair, old token linked to new", "f": "fails here: the new expiry extends the family past its cap"},
   {"t": "Reuse", "s": "a used token appears again", "f": "fails here: a legitimate double refresh is read as theft"},
   {"t": "Family revoke", "s": "every token in the lineage dies", "f": "fails here: only the presented token is revoked"},
  ]),
  'caption': "One refresh from presentation to family revocation, and the five places a stolen token survives.",
  'steps': steps(
   ("Refresh", "presents the token to the token endpoint, which is the only place it should ever be accepted", "a request to exchange a token", "the API accepts a refresh token as a bearer credential, so a stolen token can be used against every endpoint without ever being rotated"),
   ("Claim", "marks the token used in one conditional update that only succeeds if it was unused and unexpired", "a claimed token and its family", "the code reads the row and then updates it, so two concurrent requests both see it unused and both issue a new pair"),
   ("Issue", "returns a new access and refresh pair and links the old token to the new one", "a rotated pair", "the new expiry is computed from now rather than from the family cap, so an actively used token never dies"),
   ("Reuse", "sees the same token presented again, which means two parties hold it", "a signal", "a legitimate double refresh from two tabs is treated identically to theft, the family is revoked and the user is logged out for opening a second tab"),
   ("Family revoke", "invalidates every token in the lineage, so the attacker next refresh fails", "access that ends", "only the presented token is revoked and the attacker continues with the token they already rotated to"),
  ),
 },
 'Revocation and the deny list': {
  'svg': chain([
   {"t": "Trigger", "s": "logout, password change, incident", "f": "fails here: only the client state is cleared"},
   {"t": "Refresh family", "s": "revoked by id or by family", "f": "fails here: the family is not recorded so only one token dies"},
   {"t": "Access token", "s": "still valid until it expires", "f": "fails here: nobody accounts for the remaining minutes"},
   {"t": "Version check", "s": "per user version compared per request", "f": "fails here: the version is bumped and never compared"},
   {"t": "Evidence", "s": "measured window per endpoint", "f": "fails here: the guarantee is assumed, not measured"},
  ]),
  'caption': "What revocation actually does, and the gap between revoking a token and ending access.",
  'steps': steps(
   ("Trigger", "is the event that should end access: logout, a password change, a device being lost, or an incident response", "a reason to revoke", "the client clears its local state and nothing on the server changes, so a copied token keeps working and the user believes they are signed out"),
   ("Refresh family", "revokes the whole lineage rather than one token", "a refresh that will fail next time", "the schema has no family, so revoking one row leaves the attacker holding the token they rotated to a minute earlier"),
   ("Access token", "remains valid until it expires, which is the real upper bound on revocation", "a window of continued access", "the lifetime is fifteen minutes and nobody has stated that, so users and auditors assume revocation is immediate"),
   ("Version check", "compares a per user version on every request so a bump ends access at once", "immediate revocation where it matters", "the version exists and is bumped, but no verifier reads it, so the change looks applied and does nothing"),
   ("Evidence", "measures the time from revoke to the first 401, per endpoint class", "a number in the runbook", "the guarantee is documented as immediate while the measured window is minutes, and the difference is discovered in an incident"),
  ),
 },
}, "company": {
 'A mobile bank and its token lifetimes': {
  'svg': chain([
   {"t": "Login", "s": "MFA, family created, tokens issued", "f": "fails here: the refresh token has no expiry"},
   {"t": "Refresh", "s": "rotation with reuse detection", "f": "fails here: concurrent refreshes revoke the family"},
   {"t": "Storage", "s": "platform keychain, device id recorded", "f": "fails here: written to app storage and backed up"},
   {"t": "Revoke", "s": "family plus a version bump", "f": "fails here: the access token keeps working"},
   {"t": "Client", "s": "retry versus re-login decided", "f": "fails here: every failure is treated as terminal"},
  ]),
  'caption': "A banking session from login to revocation, and the five places a stolen token keeps its value.",
  'steps': steps(
   ("Login", "runs MFA, creates a token family and issues a short access token with a long but bounded refresh token", "a family with an absolute cap", "the refresh token is issued with no expiry because users complained about monthly logins, so a copied token has no end date"),
   ("Refresh", "rotates and detects reuse, with a grace window for the double refresh that mobile networks cause", "a new pair on each use", "strict rotation with no grace turns a flaky network into a family revocation, and the user is signed out in a tunnel"),
   ("Storage", "keeps the token in the platform keychain with a device identifier recorded on the family", "a token that survives app restarts but not backups", "the token is written to app storage so it appears in device backups, and a restored backup on another device is a working session"),
   ("Revoke", "revokes the family and bumps a per user version that sensitive endpoints check", "access that ends", "only the family is revoked, and the attacker access token keeps working for the full lifetime on every endpoint"),
   ("Client", "distinguishes invalid_grant from a network failure and routes to login or retries", "a user who is not logged out by a tunnel", "every refresh failure is treated as terminal, so users in poor coverage are logged out and re-authenticate several times a day"),
  ),
 },
}}

COMPANY = [
 {'title': 'A mobile bank and its token lifetimes',
  'context': 'A mobile bank with 2.4 million users, two apps, an API gateway and a security team that reviews the token design every quarter. Access tokens live five minutes, refresh tokens are recorded per family, and sensitive endpoints check a per user version. Their incidents are all one of three: a token that survived a device backup, a user logged out by a flaky network, or a revocation that left an access token working.',
  'flow': [
   {'step': 'Login creates a family with an absolute cap, and every refresh rotates within it.',
    'code': '''INSERT INTO token_families (id, user_id, client_id, device_id, created_at, absolute_expires_at)
VALUES (gen_random_uuid(), $1, $2, $3, now(), now() + interval '90 days');

INSERT INTO refresh_tokens (token_hash, family_id, expires_at, created_at)
VALUES ($4, $family, LEAST(now() + interval '30 days', $absolute), now());''',
    'lang': 'sql'},
   {'step': 'Refresh claims the token atomically, with a grace window for the concurrent case.',
    'code': '''UPDATE refresh_tokens SET used_at = now() WHERE token_hash = $1 AND used_at IS NULL AND expires_at > now()
RETURNING family_id;
-- zero rows and the row exists: if used within 20s return the same pair, else revoke the family''',
    'lang': 'sql'},
   {'step': 'Revocation is a family update plus a version bump for the endpoints that need immediacy.',
    'code': '''UPDATE refresh_tokens SET revoked_at = now() WHERE family_id = $1;
UPDATE users SET token_version = token_version + 1 WHERE id = $2;
-- sensitive routes compare token.ver to the cached version on every request''',
    'lang': 'sql'},
   {'step': 'The client single flights, refreshes proactively, and separates terminal from retryable failures.',
    'code': '''let inFlight = null;
const refresh = () => (inFlight ??= doRefresh().finally(() => { inFlight = null; }));

async function withAuth(req) {
  const res = await req(access);
  if (res.status !== 401) return res;
  try { return req((await refresh()).access); }
  catch (e) { return e.code === "invalid_grant" ? routeToLogin() : retryLater(); }
}''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'A refresh token was written to app storage, appeared in an iCloud backup, and a restored backup on a second device produced a working session that the user never authorised.',
    'why': 'The token was stored for convenience during development and never moved, and the token was bound to nothing, so a restore looked exactly like the original device. Nobody had tested what a backup contains.',
    'fix': 'Tokens moved to the platform keychain, a device identifier is recorded on the family and checked at refresh, and a new device requires re-authentication. The backup exposure was measured before and after, and the app no longer carries a usable token in a restore.'},
   {'what': 'Users were logged out several times a day in poor coverage, and support saw reuse detection firing on tokens that were seconds old.',
    'why': 'Strict rotation with no grace window, plus a client that fired several parallel requests on resume, meant the same token was presented twice within a second and the family was revoked as theft.',
    'fix': 'A twenty second grace window on the server returning the same pair, and a single flight refresh on the client. False positives went to zero while reuses outside the window stayed detectable, which is the signal worth alerting on.'},
   {'what': 'After a device was reported lost, the family was revoked and the attacker still made calls for four minutes and fifty seconds, because the access token was valid for five minutes and nothing checked it.',
    'why': 'Revocation was designed around the refresh token, and the access token lifetime was treated as an acceptable window rather than a stated guarantee. Sensitive endpoints had no version check.',
    'fix': 'A per user token version is checked on sensitive routes so revocation is immediate where it matters, the five minute window is stated explicitly for the rest, and a rehearsal measures both numbers after every auth change.'},
  ],
  'question': 'A device is reported lost. What exactly stops working, in what order, and what is the longest an attacker could still do something after your revoke call returns?'},
 {'title': 'A developer platform and its CLI tokens',
  'context': 'A developer platform with 400,000 users issues refresh tokens to a CLI, three editor extensions and a web dashboard. The CLI is used in CI, so tokens live for months, and the editor extensions are long running processes that refresh in the background. Their incidents are all one of three: a CI token that outlived its owner employment, a refresh storm from many editor windows, or a token copied from a CI log.',
  'flow': [
   {'step': 'Two client classes with different lifetimes, because a CI runner and a laptop are not the same risk.',
    'code': '''# interactive (laptop, editor): 30 day idle, 90 day absolute, rotate on use
# machine (CI): 7 day absolute, no rotation on use, one token per runner, labelled
ALTER TABLE refresh_tokens
  ADD COLUMN class TEXT NOT NULL DEFAULT 'interactive'
    CHECK (class IN ('interactive', 'machine'));''',
    'lang': 'sql'},
   {'step': 'Machine tokens are labelled with the repository and workflow that created them, so a leaked one is traceable and revocable in bulk.',
    'code': '''INSERT INTO refresh_tokens (token_hash, family_id, user_id, class, label)
VALUES ($1, $2, $3, 'machine', 'repo:acme/web workflow:deploy');''',
     'lang': 'sql'},
   {'step': 'A refresh storm from many editor windows is handled by single flight per process and a shared file lock per user on disk.',
     'code': '''// one refresh per user per machine, not per window
const lock = await acquireLock(`refresh:${userId}`);
try { return await refreshUnderLock(); } finally { await lock.release(); }''',
     'lang': 'js'},
   {'step': 'Tokens are scanned for in CI logs and revoked automatically when found.',
     'code': '''# on every job, scan the log for the token prefix and revoke the family if it appears
if grep -qE "dpl_[A-Za-z0-9]{32}" "$LOG"; then
  platform tokens revoke --label "repo:$REPO workflow:$WORKFLOW"
fi''',
     'lang': 'bash'},
  ],
  'failures': [
   {'what': 'A CI token created by a contractor kept working for four months after the contractor left, and it had write access to three repositories.',
    'why': 'Machine tokens had no absolute cap and no owner beyond the user who created them. Offboarding removed the user account and left the tokens alive, because nothing linked a token to employment state.',
    'fix': 'Machine tokens carry a seven day absolute cap, a label naming the repository and workflow, and a nightly job that revokes any token whose creator is deactivated. Long lived automation now uses a dedicated service account rather than a person personal token.'},
   {'what': 'Users with several editor windows open generated hundreds of refresh calls an hour, tripped reuse detection repeatedly, and were signed out in the editor while the CLI kept working.',
    'why': 'Each window refreshed independently with its own copy of the token, and the server treated the second presentation as theft. The client had no shared state between windows.',
    'fix': 'A per user per machine lock around refresh, with the refreshed token written to a shared credential file that every window reads. Refresh calls fell by an order of magnitude and the false reuse events stopped.'},
   {'what': 'A token was printed into a CI log by a debug flag, stayed in the log for ninety days, and was used from an unknown IP a week later.',
    'why': 'Nothing scanned job output for token shaped strings, and the token had a long lifetime because it was a machine token with no cap. The log was retained by default.',
    'fix': 'A scanner runs on every job and revokes the family when a token pattern appears, log retention for job output dropped to seven days, and the token prefix was changed so it is greppable. The next leak was revoked within a minute of the job ending.'},
  ],
  'question': 'A developer pastes their token into a public issue. What happens next, in what order, and how would you know it happened without them telling you?'},
]

PROJECTS = [
 {'title': 'Refresh tokens with rotation and reuse detection',
  'brief': 'Build the token service: families with an absolute cap, hashed tokens, atomic claim on refresh, rotation, reuse detection with a grace window, and family revocation with a security event. Then prove it with the five tests that matter.',
  'time': '6 hours',
  'stack': 'Node 22 or Python, Postgres, Vitest or pytest, a small admin view of families',
  'steps': [
   {'text': 'Model the family and the token separately, because the family is the revocation unit.',
    'code': '''CREATE TABLE token_families (id UUID PRIMARY KEY, user_id BIGINT, client_id TEXT,
  created_at TIMESTAMPTZ, absolute_expires_at TIMESTAMPTZ);
CREATE TABLE refresh_tokens (token_hash BYTEA PRIMARY KEY, family_id UUID REFERENCES token_families(id),
  used_at TIMESTAMPTZ, replaced_by BYTEA, revoked_at TIMESTAMPTZ, expires_at TIMESTAMPTZ);''',
    'lang': 'sql'},
   {'text': 'Claim atomically, then branch on the three outcomes: fresh, grace, reuse.',
    'code': '''const row = await claim(hash);   // one atomic UPDATE: SET used_at = now() WHERE token_hash = $1
                                 // AND used_at IS NULL RETURNING family_id
if (row) return issuePair(row.family_id);
const seen = await byHash(hash);
if (seen?.usedAt && now() - seen.usedAt < 20_000) return pairFor(seen.replacedBy);
if (seen?.usedAt) { await revokeFamily(seen.familyId); return invalidGrant(); }
return invalidGrant();''',
    'lang': 'js'},
   {'text': 'Write the five tests, because they are the specification.',
    'code': '''it("second use revokes the family"); it("grace window returns the same pair");
it("family past cap cannot refresh"); it("other client is rejected");
it("revocation fails the next refresh");''',
    'lang': 'js'},
  ],
  'done': [
   'A rotation that cannot be raced, with a grace window that does not defeat detection',
   'A family revoke that ends the lineage and writes a security event with the time delta',
   'Five tests that fail if any of the properties regress',
  ],
  'learn': 'A refresh token is a session for clients that cannot hold cookies. Everything you would demand of a session, you have to build here, and the family is the unit that makes revocation real.'},
 {'title': 'A client that survives bad networks',
  'brief': 'Build the client side: single flight refresh, proactive refresh before expiry, a state machine that separates terminal from retryable failures, and secure storage per platform. Then test it by simulating a tunnel, a revoked token and a 500.',
  'time': '5 hours',
  'stack': 'TypeScript, a mock auth server, a proxy that can drop connections, Playwright or a small harness',
  'steps': [
   {'text': 'Single flight so ten parallel 401s produce one refresh.',
    'code': '''let inFlight: Promise<Tokens> | null = null;
export const refresh = () => (inFlight ??= doRefresh().finally(() => { inFlight = null; }));''',
    'lang': 'ts'},
   {'text': 'A state machine with three outcomes, not two.',
    'code': '''async function withAuth(req) {
  const res = await req(access);
  if (res.status !== 401) return res;
  try { return req((await refresh()).access); }
  catch (e) { return e.code === "invalid_grant" ? routeToLogin() : retryLater(); }
}''',
    'lang': 'ts'},
   {'text': 'Test the three failures with a proxy that can drop and with a server that can revoke on demand.',
    'code': '''# tunnel: drop the connection mid refresh -> expect no logout, expect a retry
# revoked: revoke the family -> expect routeToLogin
# 500: return 500 from the token endpoint -> expect retryLater''',
    'lang': 'bash'},
  ],
  'done': [
   'One refresh call for any number of parallel requests, proven by a counter in the mock server',
   'No logout when the network drops, and an immediate login route on invalid_grant',
   'Tokens stored in the keychain on native and never in the browser',
  ],
  'learn': 'Most refresh token bugs are client bugs. The server can be perfect and the user still gets logged out in a lift, which is why the failure taxonomy has to be explicit.'},
 {'title': 'A revocation rehearsal with numbers',
  'brief': 'Build the rehearsal: revoke a family and measure how long the refresh fails and how long the access token keeps working, per endpoint class, then write both numbers into a runbook and run the rehearsal in CI.',
  'time': '4 hours',
  'stack': 'A script, a staging environment, a version check on sensitive endpoints, a runbook page',
  'steps': [
   {'text': 'Measure both paths separately, because they have different answers.',
    'code': '''t0=$(date +%s); revoke_family "$FAMILY"
until [ "$(refresh_status)" = "400" ]; do sleep 0.2; done
echo "refresh refused after $(( $(date +%s) - t0 ))s"
until [ "$(api_status)" = "401" ]; do sleep 0.2; done
echo "access refused after $(( $(date +%s) - t0 ))s"''',
    'lang': 'bash'},
   {'text': 'Add a version check to the sensitive routes so their number is zero.',
    'code': '''if (String(payload.ver) !== await cache.get(`authz:ver:${payload.sub}`))
  return res.status(401).json({ error: "token_revoked" });''',
    'lang': 'js'},
   {'text': 'Write the two numbers in the runbook, and fail CI when either exceeds its target.',
    'code': '''# standard endpoints: <= access token ttl (5 min)
# sensitive endpoints: <= 1s
# rehearsal runs nightly and fails the build on regression''',
    'lang': 'text'},
  ],
  'done': [
   'Two measured numbers per endpoint class, recorded rather than assumed',
   'A version check that makes the sensitive number effectively zero',
   'A nightly rehearsal that fails when a change makes revocation slower',
  ],
  'learn': 'Revocation is a guarantee, and a guarantee without a measurement is a hope. The rehearsal is what turns it into a number the incident response can rely on.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "system design", "practical",
 "system design", "debugging", "practical", "system design", "practical"]
C = []

C.append({
 "name": "Scopes and downscoping on refresh",
 "lang": "python",
 "body": "A refresh token carries the authority it was issued with, and the refresh grant lets the client ask for less, never more. That asymmetry is the point: a long lived credential should be able to shrink as the client needs less, and a client that asks for a wider scope on refresh must be refused or sent back through the interactive flow where the user can actually consent. Downscoping is how you give a background job a read only token from a session that also has write access, and how you reduce the blast radius of a token that lives in a device you no longer fully trust. Implement it as an intersection, not a replacement: the issued token gets the requested scopes if they are a subset of what the refresh token holds, and a request for anything outside that subset is an invalid scope error, not a silent widening. Then enforce the scope at the resource server per endpoint, because a scope the client holds but the API never checks is decoration. The mistake people make is treating scopes as labels that describe the client rather than as limits the token enforces, so a refresh quietly returns the original full scope and every downscope is theatre.",
 "code": """# refresh can narrow the grant, never widen it
class InvalidScope(Exception):
    pass

ISSUED = {"openid", "orders:read", "orders:write", "profile"}

def refresh(requested, held=ISSUED):
    asked = set(requested) if requested else set(held)
    if not asked:
        raise InvalidScope("no scopes requested")
    if not asked.issubset(held):
        raise InvalidScope("requested scope exceeds the refresh token: %s"
                           % ", ".join(sorted(asked - held)))
    return {"scope": " ".join(sorted(asked)), "downscoped": asked != set(held)}

print(refresh(None))                                  # same authority back
print(refresh(["orders:read"]))                       # a read only token for a job
try:
    print(refresh(["orders:read", "admin:all"]))      # wider than the grant
except InvalidScope as exc:
    print("refused:", exc)

# the resource server still has to check the scope it received
def require_scope(token, needed):
    return needed in token["scope"].split()

read_only = refresh(["orders:read"])
print("can read:", require_scope(read_only, "orders:read"),
      "can write:", require_scope(read_only, "orders:write"))""",
})

C.append({
 "name": "Refresh endpoint security: CSRF, CORS and the cookie",
 "lang": "js",
 "body": "The refresh endpoint is the most valuable unauthenticated looking endpoint you have, because a successful call mints a fresh access token. If the refresh token lives in a cookie, the browser will attach it to a cross site request, which is a CSRF problem even though the attacker cannot read the response: they can still force a refresh, and in some designs force a new session. The defences are the usual cookie ones plus one more. Set the cookie HttpOnly so script cannot read it, Secure so it never travels in clear, SameSite=Strict or Lax so a cross site form post does not carry it, and scope the path to the refresh endpoint so it is not sent with every request. Require a CSRF token that the page holds in memory and the server can verify, and require POST, never GET, so the endpoint cannot be triggered by an image tag. CORS is not a defence here, it only controls whether script can read a response, so treat an absent CORS header as no protection at all and never add a wildcard origin with credentials. Rate limit by session and by IP, and log every refresh with the session id so a burst is visible. The mistake people make is putting the refresh token in local storage to avoid the CSRF work, which trades a cross site request forgery risk for a full token theft on any script injection.",
 "code": """// the refresh endpoint, with the cookie and CSRF rules that matter
const express = require("express");
const crypto = require("crypto");
const app = express();
app.use(express.json());

const csrf = new Map();   // session id -> token, in a real service this is the session store

app.post("/auth/csrf", (req, res) => {
  const sid = req.cookies ? req.cookies.sid : undefined;
  if (!sid) return res.status(401).json({ error: "no_session" });
  const token = crypto.randomBytes(32).toString("base64url");
  csrf.set(sid, token);
  res.json({ csrfToken: token });
});

app.post("/auth/refresh", (req, res) => {
  const sid = req.cookies && req.cookies.sid;
  const presented = req.get("x-csrf-token");
  if (!sid || !presented || csrf.get(sid) !== presented) {
    return res.status(403).json({ error: "csrf_failed" });
  }
  res.cookie("sid", sid, {
    httpOnly: true,
    secure: true,
    sameSite: "strict",
    path: "/auth/refresh",
    maxAge: 30 * 24 * 60 * 60 * 1000,
  });
  return res.json({ accessToken: "minted-on-the-server", expiresIn: 900 });
});

// a GET refresh is a CSRF hole: an image tag can trigger it, so refuse it outright
app.get("/auth/refresh", (req, res) => res.status(405).json({ error: "use_post" }));

app.listen(8080, () => console.log("refresh endpoint on 8080"));""",
})

C.append({
 "name": "Signing key rotation",
 "lang": "python",
 "body": "Access tokens are verified with a key, and that key cannot live forever: it is in configuration, in a vault, in more than one service, and eventually someone leaves or something leaks. Rotation is the process of changing it without a single failed request, and it depends on two things being true. First, every token names the key that signed it, in the kid header, and the verifier selects the key by that id rather than assuming there is one. Second, verifiers fetch a key set from a published endpoint and cache it with a bounded lifetime, so a new key appears without a redeploy. The safe sequence is: publish the new key alongside the old one, start signing with the new kid, keep verifying the old one until every token signed with it has expired, then remove the old key. If you are the verifier, a token with an unknown kid should trigger one refresh of the key set and then fail, not fail immediately and not retry on every request. Publish the rotation as a scheduled job with an overlap window longer than the longest token lifetime. The mistake people make is rotating the signing key and the verification configuration in one deploy, which invalidates every token in flight and signs every user out at once.",
 "code": """# rotation with an overlap: publish both keys, sign with the new one, retire the old
import base64, hashlib, json, time
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")

def kid_of(pub):
    nums = pub.public_numbers()
    jwk = {"crv": "P-256", "kty": "EC",
           "x": b64(nums.x.to_bytes(32, "big")), "y": b64(nums.y.to_bytes(32, "big"))}
    canon = json.dumps(jwk, separators=(",", ":"), sort_keys=True)
    return b64(hashlib.sha256(canon.encode()).digest())[:16]

old_key = ec.generate_private_key(ec.SECP256R1())
new_key = ec.generate_private_key(ec.SECP256R1())
keys = {kid_of(old_key.public_key()): old_key, kid_of(new_key.public_key()): new_key}

def sign(key, claims):
    header = {"alg": "ES256", "kid": kid_of(key.public_key()), "typ": "JWT"}
    body = dict(claims, iat=int(time.time()), exp=int(time.time()) + 900)
    signing = b64(json.dumps(header, separators=(",", ":")).encode()) + "." + \
              b64(json.dumps(body, separators=(",", ":")).encode())
    return signing + "." + b64(key.sign(signing.encode(), ec.ECDSA(hashes.SHA256())))

def verify(token, known):
    header = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
    kid = header.get("kid")
    if kid not in known:
        return "unknown kid, refresh the key set once and fail"
    return "verified with " + kid

old_token = sign(old_key, {"sub": "user-41"})
new_token = sign(new_key, {"sub": "user-41"})

print("step 1, both keys published:", len(keys), "keys")
print("old token still valid:", verify(old_token, keys))
print("new token valid:", verify(new_token, keys))

del keys[kid_of(old_key.public_key())]        # after the overlap window, retire the old key
print("old token after retirement:", verify(old_token, keys))
print("new token after retirement:", verify(new_token, keys))""",
})

C.append({
 "name": "Observability of refresh failures",
 "lang": "python",
 "body": "Refresh is where session problems surface first, so the metrics you keep decide how fast you find them. Count refresh attempts by outcome: success, invalid grant, reuse detected, expired, scope refused, and rate limited. Those five failures mean completely different things. A rising invalid grant rate with a normal user count usually means clients are retrying with a token they already rotated, which is a concurrency bug rather than an attack. A spike in reuse detection means either a stolen token being replayed or a client that stores the old refresh token after a successful rotation, and both need a human quickly. Expired rising is a lifetime policy problem. Rate limited rising is either an attack or a client in a retry loop. Alongside the counts, track the age of the refresh token at use, the time between access token expiry and the next refresh, and the fraction of sessions that never refresh at all, which is the silent churn nobody notices. Emit all of it with the client id and the session id, never the token. The mistake people make is logging only that a refresh failed, without the reason, which turns a rotation bug and a credential stuffing attempt into the same line in the log.",
 "code": """# refresh outcomes, counted by reason, so a bug and an attack look different
import re
from collections import Counter

LOG = [
    "refresh client=web session=s1 outcome=success age_h=2",
    "refresh client=web session=s2 outcome=invalid_grant reason=already_rotated age_h=2",
    "refresh client=web session=s3 outcome=reuse_detected family=f9 age_h=30",
    "refresh client=mobile session=s4 outcome=success age_h=1",
    "refresh client=mobile session=s5 outcome=expired age_h=744",
    "refresh client=web session=s6 outcome=rate_limited age_h=2",
    "refresh client=web session=s7 outcome=reuse_detected family=f9 age_h=30",
]

outcome = Counter()
by_client = Counter()
reuse_families = Counter()
field = re.compile(r"(\\w+)=(\\S+)")

for line in LOG:
    fields = dict(field.findall(line))
    key = fields.get("outcome", "unknown")
    if "reason" in fields:
        key += ":" + fields["reason"]
    outcome[key] += 1
    by_client[fields.get("client", "?")] += 1
    if fields.get("outcome") == "reuse_detected":
        reuse_families[fields.get("family", "?")] += 1

total = sum(outcome.values())
print("refresh attempts:", total)
for reason, count in outcome.most_common():
    print("  %-28s %3d  %5.1f%%" % (reason, count, 100.0 * count / total))
print("by client:", dict(by_client))
print("families with reuse:", dict(reuse_families), "-> page someone")

# the alert that matters: reuse above a small absolute count in a five minute window
ALERT_REUSE = 2
if reuse_families and sum(reuse_families.values()) >= ALERT_REUSE:
    print("ALERT: reuse detection above threshold, revoke the families and investigate")""",
})

C.append({
 "name": "SSO and single logout",
 "lang": "http",
 "body": "With SSO, the identity provider holds the session and your application holds a refresh token, and those two lifetimes drift apart unless you connect them. The user signs out at the provider, the provider session ends, and your refresh token still works, so the next refresh mints a token for a user who believes they are signed out. Closing that gap needs three things. RP initiated logout: your sign out calls the provider's end session endpoint with an id_token_hint and a post_logout_redirect_uri, so the provider session ends too. Back channel logout: the provider calls a logout endpoint on your application with a logout token carrying the subject and the session id, and you revoke every refresh token for that session, which covers the case where the user signed out from a different application. And a short access token lifetime, so the window between a provider logout and your application noticing is minutes rather than hours. Key your local session on the provider's session id where it is available, so a back channel logout can find exactly the right sessions instead of guessing by subject. The mistake people make is treating local sign out as complete, which leaves the provider session alive and signs the user straight back in on the next visit.",
 "code": """POST /connect/logout HTTP/1.1
Host: idp.example.com
Content-Type: application/x-www-form-urlencoded

id_token_hint=eyJhbGciOiJFUzI1NiIsImtpZCI6ImsxIn0.eyJzdWIiOiJ1c2VyLTQxIn0.c2ln&
post_logout_redirect_uri=https%3A%2F%2Fapp.example.com%2Fsigned-out&
state=6f1a2b3c

---

POST /auth/backchannel-logout HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

logout_token=eyJhbGciOiJFUzI1NiIsImtpZCI6ImsxIn0.eyJzdWIiOiJ1c2VyLTQxIiwic2lkIjoiUzEyMyJ9.c2ln

---

-- on receipt: verify the logout token, then revoke by session, not by user guess
UPDATE refresh_tokens
SET revoked_at = now(), revoked_reason = 'backchannel_logout'
WHERE sso_session_id = 'S123' AND revoked_at IS NULL;

-- and end the local session that pointed at it
DELETE FROM sessions WHERE sso_session_id = 'S123';""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Rotating the signing key and the verifier in one deploy",
  "wrong": "The new signing key replaces the old one in the same release that removes the old key from every verifier, so every access token issued before the deploy is invalid the moment it lands.",
  "right": "Publish the new key alongside the old, sign with the new kid, keep verifying the old one until its tokens expire, then retire it, with an overlap longer than the longest token lifetime.",
  "why": "Rotation is a two phase rollout, not a swap. The kid header and a cacheable key set are what make the overlap possible without a redeploy.",
 },
 {
  "title": "Logging that a refresh failed and nothing else",
  "wrong": "The log says refresh failed, once per failure, so a rotation bug that makes every client retry with a stale token looks identical to a credential stuffing attempt.",
  "right": "Count by outcome and reason: success, invalid grant with already rotated, reuse detected, expired, scope refused, rate limited, with client id and session id attached.",
  "why": "Each reason has a different owner and a different fix. Without the reason the metric is only useful for knowing that something is wrong.",
 },
 {
  "title": "Signing out locally and calling the session closed",
  "wrong": "The application clears its cookie and revokes its own session, while the identity provider session stays alive and the refresh token keeps minting access tokens.",
  "right": "RP initiated logout to end the provider session, back channel logout to revoke sessions created by other applications, and short access token lifetimes to bound the gap.",
  "why": "With SSO there are two sessions, and ending one leaves the other. The next visit signs the user straight back in, which is exactly what they thought they had prevented.",
 },
])

PAGE["interview"].extend([
 {"q": "Can a client ask for a wider scope on refresh?",
  "a": "No. The refresh grant can only narrow: the issued token gets the requested scopes if they are a subset of what the refresh token holds, and anything outside that subset is an invalid scope error. Widening requires a new interactive flow so the user can consent. Otherwise a long lived credential would be able to grow its own authority."},
 {"q": "What are the defences on a refresh endpoint that uses a cookie?",
  "a": "HttpOnly, Secure and SameSite on the cookie, path scoped to the refresh endpoint, a CSRF token verified server side, POST only so an image tag cannot trigger it, rate limiting by session and IP, and logging with the session id. CORS does not help, since it only controls whether script can read a response, not whether the request is sent."},
 {"q": "Walk me through rotating a token signing key with no downtime.",
  "a": "Publish the new public key in the key set next to the old one, switch signing to the new kid, keep the old key available for verification until every token it signed has expired, then remove it. Verifiers select by kid and refresh the cached key set once when they see an unknown kid. The overlap window has to exceed the longest token lifetime."},
 {"q": "Which refresh metrics would you alert on, and why those?",
  "a": "Reuse detection count, because it means a stolen or mis-stored token, and invalid grant with an already rotated reason, because it usually means clients are racing or keeping the old token. Then expired and rate limited, which catch lifetime policy mistakes and retry loops. Counts by client id separate one bad client from a fleet wide bug."},
 {"q": "A user signs out at the identity provider. What still works in your application?",
  "a": "Without extra work, the refresh token still works, so access tokens keep being minted for a user who thinks they are signed out. RP initiated logout ends the provider session, back channel logout revokes the sessions the provider tells you about, and short access token lifetimes bound the window where a token is still valid."},
])

INTERVIEW_KINDS.extend(["fundamentals", "practical", "system design", "debugging", "debugging"])

PAGE["concepts"][0]["code"] = '''// two credentials, two audiences, two lifetimes
const access = { ttlSeconds: 15 * 60, audience: "api.example.com", presentedTo: "your API" };
const refresh = { ttlSeconds: 30 * 86400, audience: "auth.example.com", presentedTo: "the token endpoint only" };

// the server keeps a record, so the refresh token can be revoked
const INSERT_REFRESH = `
INSERT INTO refresh_tokens (token_hash, family_id, user_id, client_id, expires_at, created_at)
VALUES ($1, $2, $3, $4, now() + interval '30 days', now())
RETURNING id`;

console.log("access token:", access.ttlSeconds / 60, "minutes, for", access.audience);
console.log("refresh token:", refresh.ttlSeconds / 86400, "days, for", refresh.audience);
console.log(INSERT_REFRESH.trim().split("\\n")[0]);'''

PAGE["concepts"][3]["code"] = '''# policy, written down where the code can read it
from datetime import datetime, timedelta

IDLE = timedelta(days=30)
ABSOLUTE = timedelta(days=90)

class TokenExpired(Exception):
    pass

class Family:
    def __init__(self, family_id, created_at):
        self.id = family_id
        self.created_at = created_at

def now():
    return datetime(2026, 3, 1, 12, 0, 0)

def issue(family_id, expires_at):
    return {"family": family_id, "expires_at": expires_at}

def new_pair(family, clock=now):
    t = clock()
    if family.created_at + ABSOLUTE <= t:
        raise TokenExpired("family_age")          # rotation never extends the cap
    return issue(family.id, expires_at=min(t + IDLE, family.created_at + ABSOLUTE))

young = Family("f1", now() - timedelta(days=10))
print("young family expires:", new_pair(young)["expires_at"])

late = Family("f3", now() - timedelta(days=75))
print("capped by the absolute deadline:", new_pair(late)["expires_at"],
      "cap is", late.created_at + ABSOLUTE)

old = Family("f2", now() - timedelta(days=95))
try:
    new_pair(old)
except TokenExpired as exc:
    print("refused:", exc)'''

PAGE["concepts"][5]["code"] = '''// client: one refresh in flight, everyone else awaits the same promise
let inFlight = null;
function refresh() {
  inFlight ??= doRefresh().finally(() => { inFlight = null; });
  return inFlight;
}

// server: a 20 second grace window returns the same pair instead of revoking the family
async function handleRefresh(row, res, deps) {
  if (row.usedAt && Date.now() - row.usedAt < 20_000 && row.replacedBy) {
    return res.json(await deps.pairFor(row.replacedBy));      // idempotent, not theft
  }
  if (row.usedAt) {
    await deps.revokeFamily(row.familyId);
    return res.status(400).json({ error: "invalid_grant" });
  }
  return res.json(await deps.issuePair(row.familyId));
}

module.exports = { refresh, handleRefresh };'''

PAGE["concepts"][6]["code"] = '''// client binding on refresh: cheap, and it stops cross client redemption
async function checkBinding(row, req, res, deps) {
  if (row.clientId !== req.clientId) {
    await deps.revokeFamily(row.familyId);
    return res.status(400).json({ error: "invalid_grant" });
  }
  // a device id recorded at issue, checked at refresh, resettable through re-authentication
  if (row.deviceId && row.deviceId !== req.deviceId) {
    return res.status(400).json({ error: "invalid_grant" });
  }
  return null;
}

module.exports = { checkBinding };'''
