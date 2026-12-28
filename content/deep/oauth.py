# -*- coding: utf-8 -*-
"""Deep page: OAuth."""

from diagrams import chain, steps

PAGE = {
 'title': 'OAuth',
 'standfirst': 'OAuth is a delegation protocol, and almost every security incident in an OAuth integration comes from one of four places: a redirect URI that is too permissive, a token that is read but not verified, a state parameter that is missing, or a token stored where a script can reach it. The flows are easy to memorise and the failure modes are easy to ship. This page is about the four places, with the code that closes each one.',
 'what': {
  'plain': 'OAuth lets a user grant an application limited access to their account on another service, without giving the application their password. The application registers with the service and gets a client id, the user is sent to the service to approve specific scopes, and the service returns a short lived access token that the application presents when it calls the API. The authorization code flow does the exchange through a code that only the application can redeem, and PKCE extends that to clients that cannot keep a secret, which is every mobile and browser app.',
  'picture': 'A team adds social login. The redirect URI is registered as https://app.example.com/* so staging works without a second registration. An attacker registers their own client, sends a victim through an authorize URL with their redirect, and receives a code for the victim account, because the provider only checks that the redirect starts with the registered prefix. The fix is one line of configuration and the incident is a week of forensics.',
  'aside': 'The interview version is usually about a token: what it is, how you validate it, and what you do when it expires. The answer that lands names the signature, the issuer, the audience and the clock, in that order, because skipping any one of them is a vulnerability rather than a bug.',
 },
 'why': {
  'problem': 'OAuth is a specification with a lot of optional behaviour, and the defaults in libraries are chosen for compatibility rather than for safety. A library will happily decode a token without verifying it if you call the wrong function. A provider will accept any redirect URI that matches loosely if you registered it loosely. The protocol has been patched repeatedly, with PKCE, with exact redirect matching, with sender constrained tokens, and each patch exists because integrations shipped the loose version at scale.',
  'before': 'Before OAuth, third party access meant handing over a password, which meant the application had full access forever and revocation meant changing the password everywhere. OAuth replaced that with a scoped, revocable token, and moved the risk from the password to the token: now the question is who can read it, where it is stored, and how long it lives.',
  'aside': 'The engineering surface is larger than people expect. An OAuth integration touches redirect handling, session binding, token storage, key rotation, clock skew and revocation, and each of those is a system rather than a call. That is why the security review of an integration is mostly a review of those five things.',
 },
 'concepts': [
  {'name': 'The authorization code flow',
   'body': 'Four parties and six steps. The user, the application, the authorization server and the resource server. The application sends the user to the authorization server with its client id, the scopes it wants and a redirect URI. The user authenticates there and approves. The server redirects back with a short lived code. The application exchanges that code, over a back channel with its client secret, for an access token and usually a refresh token. Then it calls the resource server with the access token. The design property that matters is that the token never travels through the browser address bar: the code does, and the code is single use, short lived, and bound to the client that requested it. That is why the implicit flow, which returned the token directly in the fragment, was deprecated. The exchange is where most implementations get things subtly wrong: they forget to send the redirect URI again and match it exactly, they accept a code for a different client, or they reuse a code because they cached the response. Each of those turns the flow back into something weaker than the implicit flow it replaced.',
   'code': '''# the back channel exchange: code in, tokens out, secret never in the browser
POST /oauth/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=SplxlOBeZQQYbYS6WxSbIA
&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
&client_id=app_8f21
&client_secret=...                       # or PKCE, never both required for public clients
&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk   # when PKCE is used''',
   'lang': 'http'},
  {'name': 'PKCE and the public client',
   'body': 'A public client cannot keep a secret: a mobile app can be decompiled, a single page app ships its code to the browser. PKCE solves the problem without a secret. The client generates a random verifier, hashes it, and sends the hash as a code challenge with the authorization request. When it exchanges the code it sends the verifier, and the server checks that the hash matches. An attacker who intercepts the code cannot redeem it, because they do not have the verifier, which never left the client. Use S256 rather than plain, because plain sends the verifier in the first request and defeats the purpose. Generate the verifier with a cryptographically secure random source, at least 43 characters, and keep it in memory for the duration of the flow rather than in storage. PKCE is now recommended for confidential clients too, because it protects against code injection even when a secret exists. The failure mode in practice is a client that generates the verifier per request and loses it on a redirect, so the exchange fails intermittently, and the fix someone reaches for is disabling PKCE rather than storing the verifier correctly for the length of the flow.',
   'code': '''// verifier and challenge, S256, per authorization attempt
const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)));   // 43+ chars
const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
const challenge = base64url(new Uint8Array(digest));

sessionStorage.setItem("pkce_verifier", verifier);      // survives the redirect, dies with the tab
const url = `${AUTH}/authorize?response_type=code&client_id=${CLIENT_ID}` +
  `&redirect_uri=${encodeURIComponent(REDIRECT_URI)}&scope=${encodeURIComponent("read:orders")}` +
  `&state=${state}&code_challenge=${challenge}&code_challenge_method=S256`;''',
   'lang': 'js'},
  {'name': 'Scopes and consent',
   'body': 'A scope is a promise about what the token can do, and the consent screen is the only place the user sees that promise. Two rules keep it honest. Ask for the narrowest scope that does the job, because a token that can write everything is a token that turns a small bug into a large incident, and because users refuse broad requests. And enforce the scope on the resource server rather than trusting the client to behave: the token carries its scopes, and every endpoint checks that the scope it needs is present, not that the user is authenticated. Incremental authorization is the pattern that makes narrow scopes practical: start with read access, and ask for write only when the user does the action that needs it, so the first consent is small and the second is in context. The failure modes are scope creep over time, where each feature adds one more permission until the token can do anything, and scope inflation on the client side, where the application requests everything at login because it is easier than asking later. Both are visible in the token itself, which makes them auditable in a way that most access control is not.',
   'code': '''// the resource server checks the scope, not just the authentication
function requireScope(scope) {
  return (req, res, next) => {
    const scopes = (req.token.scope || "").split(" ");
    if (!scopes.includes(scope)) return res.status(403).json({ error: "insufficient_scope", scope });
    next();
  };
}
app.get("/orders", requireScope("read:orders"), listOrders);
app.post("/orders", requireScope("write:orders"), createOrder);''',
   'lang': 'js'},
  {'name': 'Redirect URIs and client registration',
   'body': 'The redirect URI is where the code is delivered, and it is the single most attacked part of an OAuth integration. The rule is exact match: the URI in the request must equal one registered for that client, character for character, including the path and the query if there is one. Prefix matching, wildcards and substring checks are all exploitable, because an attacker who controls any domain that satisfies the pattern receives the code. Registration also has to distinguish client types: a public client gets no secret and must use PKCE, a confidential client gets a secret and must keep it server side. Native apps should use a loopback redirect or a claimed https scheme rather than a custom scheme that another app can register. For development, register a second client for localhost rather than loosening the production one, because the loosened one is the one that ships. The audit that catches most of this is a list of every registered client with its redirect URIs, its type and its owner, reviewed quarterly, with anything that has a wildcard flagged as an incident rather than a style issue.',
   'code': '''# registration rules, enforced at the token and authorize endpoints
def check_redirect(client, requested):
    if requested not in client.redirect_uris:          # exact match, no prefix, no glob
        raise OAuthError("invalid_request", "redirect_uri mismatch")
    if client.type == "public" and not requested.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise OAuthError("invalid_request", "public clients need https or loopback")

# the audit that finds the loose ones
-- SELECT client_id, unnest(redirect_uris) AS uri FROM oauth_clients
-- WHERE uri LIKE '%*%' OR uri LIKE '%/callback%' AND uri NOT LIKE 'https://%';''',
   'lang': 'python'},
  {'name': 'The state parameter',
   'body': 'The state parameter is a CSRF defence for the callback. Without it, an attacker can start a flow with their own account, take the authorization code from the redirect, and deliver that code to a victim application, which exchanges it and silently logs the victim in as the attacker. Every subsequent action the victim takes happens in the attacker account, which is how an attacker harvests data a victim enters. The fix is a random, unguessable state value generated per attempt, stored in the session that started the flow, and compared on the callback before the code is exchanged. Three details make it real: the comparison has to be constant time or at least not leak, the state has to be single use so a replayed callback fails, and it has to be bound to the browser session that started the flow, not just to the application, because a state value stored in a global cache is shared by everyone. PKCE reduces the impact because the attacker cannot redeem the code, but state is still required for the login CSRF case and it is one line of code.',
   'code': '''// per attempt, bound to the session, single use
app.get("/auth/start", (req, res) => {
  const state = base64url(crypto.randomBytes(32));
  req.session.oauth = { state, verifier, createdAt: Date.now() };
  res.redirect(authorizeUrl({ state, challenge }));
});

app.get("/auth/callback", (req, res) => {
  const saved = req.session.oauth;
  delete req.session.oauth;                                  // single use, even on failure
  if (!saved || saved.state !== req.query.state) return res.status(400).send("bad state");
  if (Date.now() - saved.createdAt > 10 * 60_000) return res.status(400).send("expired");
  return exchangeCode(req.query.code, saved.verifier);
});''',
   'lang': 'js'},
  {'name': 'Validating tokens at the resource server',
   'body': 'An access token arrives at your API and you have to decide two things: is it genuine, and what does it allow. For a JWT, genuine means the signature verifies against the issuer public key, the issuer matches who you expect, the audience includes you, and the current time is inside the validity window with a little clock skew allowed. Decoding a JWT is not verifying it: base64 decoding is what every library does before the check, and calling the wrong function is the most common serious bug in this area. Fetch keys from the issuer JWKS endpoint, cache them, and refresh on an unknown key id so rotation does not take the API down. For an opaque token, validation is an introspection call to the issuer, which is a network hop and should be cached briefly. Either way, check the audience explicitly, because a token minted for another service that happens to share your issuer is a valid token that was never meant for you, and accepting it is the confused deputy problem in its simplest form.',
   'code': '''// verify, do not decode: signature, issuer, audience, time
import { createRemoteJWKSet, jwtVerify } from "jose";

const JWKS = createRemoteJWKSet(new URL(`${ISSUER}/.well-known/jwks.json`));

export async function authenticate(req, res, next) {
  const token = (req.headers.authorization || "").replace(/^Bearer /, "");
  try {
    const { payload } = await jwtVerify(token, JWKS, {
      issuer: ISSUER,
      audience: "api.example.com",        // never omit this
      clockTolerance: 5,                  // seconds, for skew
    });
    req.token = payload;
    next();
  } catch (err) {
    res.status(401).json({ error: "invalid_token", reason: err.code });
  }
}''',
   'lang': 'js'},
  {'name': 'Token storage in the browser',
   'body': 'Where the token lives decides which attack you are exposed to. In memory, a token survives only while the tab is open and no script can read it from storage, but every refresh loses the session and a cross tab flow is awkward. In localStorage or sessionStorage, any script on the page can read it, so one XSS, including one from a third party tag in your tag manager, exfiltrates the token and the attacker keeps access until it expires. In a cookie, scripts cannot read it if it is HttpOnly, but the browser attaches it automatically, which reintroduces CSRF unless you use SameSite and a CSRF token. The pattern that resolves the trade is a backend for frontend: the browser holds an HttpOnly, Secure, SameSite cookie that identifies a server side session, and the server holds the access and refresh tokens and makes the API calls. The browser never sees a token, XSS cannot steal one, and the cookie is protected against CSRF by SameSite plus an origin check on state changing requests. The cost is a server component, which is a real cost and worth it for anything that holds money or personal data.',
   'code': '''// BFF: tokens stay on the server, the browser gets an opaque session cookie
app.post("/session", async (req, res) => {
  const tokens = await exchangeCode(req.body.code, req.body.verifier);
  const sid = await sessions.create({ tokens, expiresAt: Date.now() + 3600_000 });
  res.cookie("sid", sid, {
    httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 3600_000,
  });
  res.status(204).end();
});

app.get("/api/orders", requireSession, async (req, res) => {
  const { accessToken } = await sessions.tokens(req.session.sid);   // never sent to the browser
  res.json(await fetchOrders(accessToken));
});''',
   'lang': 'js'},
  {'name': 'Common attacks and the defence for each',
   'body': 'Four attacks cover most real incidents. Redirect URI manipulation, where a loose registration lets the attacker receive the code, is closed by exact matching and a quarterly audit of registrations. Code injection and mix-up, where the attacker gets a code from one issuer and presents it to a client that redeems it at another, is closed by PKCE and by checking the issuer of the authorization response against the issuer the client started with. Token leakage, through a referrer header, a log line or a URL, is closed by never putting a token in a URL, setting a referrer policy, and scrubbing tokens from logs at the pipeline rather than by convention. Confused deputy, where a token minted for one audience is accepted by another, is closed by checking the audience and by keeping a separate audience per service. The fifth, less discussed and more common in practice, is over-broad scopes: the token is genuine, the audience is right, and it can do far more than the integration needs. The defence is the same as for the others, which is that the check lives on the server and the audit is a query rather than an opinion.',
   'code': '''# a log scrubber, because tokens end up in logs by accident
import re
TOKEN_PATTERNS = [r"Bearer\\s+[A-Za-z0-9._-]+", r"access_token=[^&\\s]+", r"code=[^&\\s]+"]

def scrub(line: str) -> str:
    for p in TOKEN_PATTERNS:
        line = re.sub(p, lambda m: m.group(0).split("=")[0] + "=[redacted]", line)
    return line

# and the header that stops the referrer leaking a callback URL
# Referrer-Policy: strict-origin-when-cross-origin''',
   'lang': 'python'},
 ],
 'worked': [
  {'title': 'The code that was replayed',
   'problem': 'A fintech adds an OAuth provider for third party budgeting apps. A researcher reports that an authorization code can be exchanged twice, and that the second exchange returns a fresh token even after the user has revoked the app. Nothing in the dashboard shows anything unusual. Fix it and prove the fix.',
   'steps': [
    {'text': 'Reproduce it: exchange one code twice within its lifetime and record both responses.',
     'code': '''curl -s -X POST https://auth.example.com/oauth/token \\
  -d grant_type=authorization_code -d code=CODE -d redirect_uri=... -d client_id=... -d client_secret=...
# first call: 200 with access_token
# second call: 200 with a different access_token   <- the bug''',
     'lang': 'bash'},
    {'text': 'Make the code single use with one atomic update, so concurrency cannot win the race either.',
     'code': '''UPDATE auth_codes
SET consumed_at = now()
WHERE code_hash = $1 AND consumed_at IS NULL AND expires_at > now()
RETURNING client_id, user_id, scope, code_challenge, redirect_uri;
-- 0 rows means already used, expired, or unknown: all rejected the same way''',
     'lang': 'sql'},
    {'text': 'On a second use, revoke the tokens issued from that code, because a replay is a signal that the code leaked.',
     'code': '''if (!row) {
  await tokens.revokeByCodeHash(codeHash);      // the standard requires this
  return res.status(400).json({ error: "invalid_grant" });
}''',
     'lang': 'js'},
   ],
   'final': 'With the code consumed in a single conditional update and a replay revoking the tokens issued from it, the second exchange returned invalid_grant and the tokens from the first were revoked. A test now exchanges a code twice in the suite and asserts the second call fails and the first token is dead.'},
  {'title': 'The token that was decoded but not verified',
   'problem': 'An internal API validates JWTs by base64 decoding the payload and reading the claims. A penetration test forges a token with an arbitrary subject and a future expiry, signed with a key the API never checks, and receives a 200 with another user data. The code looks like it validates because it reads exp and sub.',
   'steps': [
    {'text': 'Find every place a token is parsed, and check whether the signature is verified rather than merely decoded.',
     'code': '''# the vulnerable shape
const payload = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString());
if (payload.exp < Date.now() / 1000) return reject();
req.user = payload.sub;               // attacker chooses this

# the shape that verifies
const { payload } = await jwtVerify(token, JWKS, { issuer: ISSUER, audience: API_AUD });''',
     'lang': 'js'},
    {'text': 'Pin the algorithms, check issuer and audience, and allow a small clock tolerance rather than none.',
     'code': '''await jwtVerify(token, JWKS, {
  issuer: "https://auth.example.com",
  audience: "api.internal.example.com",
  algorithms: ["RS256"],        // never allow "none" or an algorithm the issuer does not use
  clockTolerance: 5,
});''',
     'lang': 'js'},
    {'text': 'Add the test that would have caught it: a token signed with a different key must be rejected.',
     'code': '''it("rejects a token signed with the wrong key", async () => {
  const forged = await new SignJWT({ sub: "victim" }).setProtectedHeader({ alg: "RS256" })
    .setIssuer(ISSUER).setAudience(API_AUD).setExpirationTime("1h")
    .sign(ATTACKER_KEY);
  expect((await request(app).get("/orders").set("Authorization", `Bearer ${forged}`)).status).toBe(401);
});''',
     'lang': 'js'},
   ],
   'final': 'The API moved to a verify call with pinned algorithms, issuer and audience, and the forged token was rejected. The same audit found two more services doing the decode only pattern, both of which were fixed the same week, and the forged token test is now in the shared library rather than in one service.'},
  {'title': 'The redirect URI that accepted a prefix',
   'problem': 'A SaaS registers https://app.example.com/callback and validates the incoming redirect with a startsWith check, so https://app.example.com/callback.attacker.com is accepted. An attacker sends a victim an authorize link with their own redirect, receives the code, and takes over the account. The report says the app leaks accounts and nobody can see how.',
   'steps': [
    {'text': 'Confirm the shape: a prefix check passes for a domain the attacker controls.',
     'code': '''"https://app.example.com/callback.attacker.com".startsWith("https://app.example.com/callback")  // true
# the request goes to attacker.com, and the code arrives there''',
     'lang': 'js'},
    {'text': 'Replace the check with exact matching against a registered set, parsed as URLs rather than compared as strings.',
     'code': '''function assertRedirect(client, requested) {
  const url = new URL(requested);                       // rejects malformed input early
  const allowed = client.redirectUris.some(u => new URL(u).href === url.href);
  if (!allowed) throw new OAuthError("invalid_request", "redirect_uri not registered");
  if (url.protocol !== "https:" && !["127.0.0.1", "localhost"].includes(url.hostname))
    throw new OAuthError("invalid_request", "insecure redirect");
}''',
     'lang': 'js'},
    {'text': 'Rotate everything the attacker could have touched, and audit every client registration for prefix-shaped URIs.',
     'code': '''-- registrations that look like they were meant to match loosely
SELECT client_id, uri FROM oauth_clients, unnest(redirect_uris) AS uri
WHERE uri LIKE '%*%' OR uri LIKE '%/callback%' OR uri NOT LIKE 'https://%';''',
     'lang': 'sql'},
   ],
   'final': 'Exact URL comparison closed the hole, the affected accounts had their sessions and refresh tokens revoked, and the audit found two other clients with wildcard registrations. Registration now requires a URL that parses, uses https unless it is loopback, and matches exactly on every request.'},
  {'title': 'The refresh token that never rotated',
   'problem': 'A mobile app stores refresh tokens for a year and never rotates them. A token leaks from a device backup, the attacker uses it, and there is no way to detect it because the legitimate device keeps using the same token. The security team asks for rotation and the mobile team says it will break offline usage.',
   'steps': [
    {'text': 'Model rotation with reuse detection: each refresh returns a new token and invalidates the old one, and presenting an invalidated token invalidates the whole family.',
     'code': '''BEGIN;
UPDATE refresh_tokens SET used_at = now(), replaced_by = $new
WHERE token_hash = $hash AND used_at IS NULL AND expires_at > now()
RETURNING family_id, user_id, scope;
-- 0 rows: either unknown or a reuse. Check which, because reuse means revoke the family.
COMMIT;''',
     'lang': 'sql'},
    {'text': 'Handle the legitimate race, where a flaky network causes two refreshes from the same device, with a short grace window rather than by disabling rotation.',
     'code': '''// if the same token is presented twice within 30 seconds, return the same new token
if (row.usedAt && now() - row.usedAt < 30_000 && row.replacedBy) {
  return res.json(tokensFor(row.replacedBy));       // idempotent, not a reuse attack
}
if (row.usedAt) { await revokeFamily(row.familyId); return res.status(400).json({ error: "invalid_grant" }); }''',
     'lang': 'js'},
    {'text': 'Keep the offline experience by lengthening the refresh token lifetime and rotating on use, rather than by never rotating.',
     'code': '''# policy
# access token: 15 minutes
# refresh token: 90 days idle, rotated on every use, absolute cap 180 days
# reuse of a used token: revoke the whole family and notify the user''',
     'lang': 'text'},
   ],
   'final': 'Rotation with a 30 second grace window shipped without breaking offline use: the app refreshes on foreground, and a duplicated refresh returns the same new token. A leaked token now produces a reuse event, the family is revoked, and the user is notified, which turns an undetectable compromise into a visible one.'},
 ],
 'mistakes': [
  {'title': 'Using the implicit flow because it is fewer requests',
   'wrong': 'The token comes back in the URL fragment, so it lands in browser history, in a referrer header and in any script on the page. There is no code exchange and no client authentication, and the flow is deprecated for good reasons.',
   'right': 'Authorization code with PKCE for every client type, with the exchange on the back channel so the token never touches the browser address bar.',
   'why': 'The token is the credential, and a credential in a URL is a credential in a log. You catch it by grepping the client for response_type=token and by checking whether any access token has ever appeared in an access log.'},
  {'title': 'Storing tokens in localStorage',
   'wrong': 'The token is written to localStorage so it survives a refresh, and one XSS, including one from a tag manager script, reads it and keeps the session until the token expires.',
   'right': 'A backend for frontend with an HttpOnly, Secure, SameSite cookie and the tokens held server side, or at minimum memory storage with a silent refresh.',
   'why': 'Any script on the origin can read web storage, and you do not control every script on your origin. You catch it by searching the client bundle for localStorage and asking, for each hit, what an XSS would gain.'},
  {'title': 'Decoding a token and calling it validation',
   'wrong': 'The middleware base64 decodes the payload, reads sub and exp, and trusts both. An attacker mints their own token with any subject and the API returns another user data.',
   'right': 'Verify the signature against the issuer keys, pin the algorithm, check issuer and audience, and allow a small clock tolerance. Then check scopes per endpoint.',
   'why': 'Decoding is not a security check, and the vulnerable code looks like it checks expiry. You catch it with a test that signs a token with a different key and asserts a 401.'},
  {'title': 'Registering a wildcard redirect URI for convenience',
   'wrong': 'The redirect is registered as a prefix or a wildcard so staging works, and an attacker registers a domain that satisfies the pattern, receives the code and takes the account.',
   'right': 'Exact match on a registered URL, a separate client for staging and localhost, and a quarterly audit that flags any registration containing a wildcard.',
   'why': 'The redirect decides where the credential is delivered, so a loose match is a credential leak by configuration. You catch it by listing every registration and looking for anything that is not an exact https URL.'},
  {'title': 'Long lived access tokens with no revocation path',
   'wrong': 'Access tokens live for a day, refresh tokens never expire, and there is no endpoint to revoke either, so a leaked token is valid until it ages out and a compromised account cannot be locked down quickly.',
   'right': 'Short access tokens, rotating refresh tokens with reuse detection, a revocation endpoint that invalidates a family, and a key rotation process for tokens you sign yourself.',
   'why': 'Incident response needs a way to end access in seconds, and expiry is not a revocation strategy. You catch it by asking, during a tabletop, how you would kill a specific session, and timing the answer.'},
 ],
 'interview': [
  {'q': 'Walk me through the authorization code flow.',
   'a': 'The client sends the user to the authorization server with client id, scopes, redirect URI and state. The user authenticates and consents. The server redirects back with a short lived single use code. The client exchanges the code on the back channel, with its secret or a PKCE verifier, for an access token and often a refresh token, and calls the resource server with the access token. The token never travels through the browser, which is the whole point.'},
  {'q': 'Why does PKCE exist and when do you need it?',
   'a': 'Because public clients cannot keep a secret, and even confidential clients are exposed to code injection. PKCE binds the code to the client that requested it with a hashed verifier, so an intercepted code cannot be redeemed. Use S256, generate the verifier with a secure random source, and keep it in memory or session storage for the length of the flow. It is now recommended for every client type.'},
  {'q': 'How do you validate an access token at your API?',
   'a': 'For a JWT: verify the signature against the issuer keys from JWKS, pin the algorithm, check issuer and audience, check exp and nbf with a few seconds of clock tolerance, then check the scopes the endpoint needs. For an opaque token: introspect with the issuer and cache briefly. Decoding without verifying is the vulnerability to look for in a review.'},
  {'q': 'What is the state parameter for?',
   'a': 'Login CSRF. Without it, an attacker can complete a flow with their own account and deliver the code to a victim application, which logs the victim in as the attacker. State is a random per attempt value stored in the session that started the flow, compared on callback, single use, and bound to that session rather than to a global cache.'},
  {'q': 'Where should tokens live in a browser application?',
   'a': 'Ideally nowhere: a backend for frontend holds them server side and the browser gets an HttpOnly, Secure, SameSite session cookie. If there must be a token in the browser, memory is better than web storage, because any script on the origin can read web storage and you do not control every script. Cookies bring CSRF back, so they need SameSite plus an origin check.'},
  {'q': 'Design a redirect URI validation that cannot be bypassed.',
   'a': 'Parse both the registered URI and the requested one as URLs and compare the normalised href exactly, character for character. No prefixes, no wildcards, no substring checks. Require https except for loopback. Register a separate client for local development rather than loosening production, and audit registrations quarterly for anything that is not an exact URL.'},
  {'q': 'A refresh token leaked. How do you detect and contain it?',
   'a': 'Rotation with reuse detection: every refresh issues a new token and invalidates the old one, and presenting an invalidated token revokes the whole family and notifies the user. A short grace window handles the legitimate double refresh from a flaky network. Containment is the revocation endpoint plus the family revoke, not waiting for expiry.'},
  {'q': 'What is the confused deputy problem in OAuth?',
   'a': 'A token minted for one service being accepted by another that shares an issuer. It is genuine and unexpired, so a check that only verifies the signature passes. The defence is a distinct audience per service and an audience check on every request, plus keeping scopes narrow so a stolen token for one service does not unlock another.'},
  {'q': 'How would you audit an existing OAuth integration in a day?',
   'a': 'Four checks. Every registered client with its redirect URIs, type and owner, looking for wildcards and prefixes. Every place a token is parsed, checking whether the signature is verified and whether audience is checked. Where tokens are stored on the client, looking for web storage. And whether a revocation path exists that an on call engineer can use at 3am.'},
  {'q': 'What changes when your client is a mobile app?',
   'a': 'No client secret, so PKCE is mandatory. Redirect is a claimed https scheme or a loopback, not a custom scheme another app can register. Tokens live in the platform keychain rather than app storage. Refresh tokens rotate, and the app refreshes on foreground. And the app must handle the case where the user revokes access in the provider settings, which surfaces as invalid_grant rather than a network error.'},
 ],
 'practice': [
  {'task': 'Implement an authorization code flow with PKCE end to end against a real provider: state generation and verification, verifier and challenge, code exchange, and a token store server side behind an HttpOnly cookie.',
   'good': 'A flow where the token never appears in the browser, state is single use and session bound, and a replayed callback fails. The good version has tests for a replayed code, a mismatched state and an expired state, because those three are the ones that get skipped.'},
  {'task': 'Build a resource server middleware that verifies JWTs properly: JWKS fetch and cache with key rotation, pinned algorithms, issuer and audience checks, clock tolerance, and a scope check per route.',
   'good': 'A forged token signed with another key returns 401, a token for another audience returns 401, and an expired token returns 401 with a distinct reason. The good version has all three as tests in the shared library rather than in one service.'},
  {'task': 'Audit an OAuth integration: list every registered client with redirect URIs, type and owner, find every place a token is parsed, find where tokens are stored on clients, and test whether revocation works end to end.',
   'good': 'A four part report with a finding per item and a severity, plus the exact configuration diff that fixes each. The good version ends with a revocation rehearsal: kill a session and time how long until the API refuses it.'},
 ],
 'next': [
  ['SSO', '/skill/sso/'],
  ['Session management', '/skill/session-management/'],
 ],
}

VIDEOS = {
 'The authorization code flow': {
  'id': 'ZDuRmhLSLOY', 'title': 'OAuth 2.0 explained with examples',
  'channel': 'ByteMonk', 'length': '10:02', 'views': '432,860',
  'why': 'Walks the four parties and the code exchange with diagrams that match this concept, including why the token does not travel through the browser. The clearest ten minutes on the flow that I found.'},
 'PKCE and the public client': {
  'id': 'h_1JAh3JPkI', 'title': 'OAuth PKCE | OAuth Proof Key for Code Exchange explained',
  'channel': 'Jan Goebel', 'length': '9:39', 'views': '78,977',
  'why': 'Shows the verifier and challenge being generated and why an intercepted code is useless without the verifier, which is the point most PKCE explanations state without showing.'},
 'Scopes and consent': {
  'id': '2RCMNrTMa44', 'title': 'Requesting Sensitive Scopes for a Google OAuth Project',
  'channel': 'Graeme Rouse', 'length': '2:11', 'views': '22,502',
  'why': 'Two minutes on the consent screen and why a sensitive scope needs a justification, which is the practical face of least privilege. Google specific, and the reasoning transfers to any provider.'},
 'Redirect URIs and client registration': {
  'id': 'WtbOhplI-XQ', 'title': 'Oauth - Account Hijacking via redirect_uri',
  'channel': 'z3nsh3ll', 'length': '16:47', 'views': '2,350',
  'why': 'An attack demonstrated end to end against a real implementation, which is more persuasive than a rule. Small channel, and the exploitation is the reason to watch it.'},
 'The state parameter': {
  'id': 'chNslCb8xi4', 'title': 'Using CSRF token as state parameter for OAuth request',
  'channel': 'Peter Schneider', 'length': '2:33', 'views': '882',
  'why': 'Short and precise about what state defends and how to bind it to the session. Very small channel, and it is the clearest explanation of login CSRF in this list.'},
 'Validating tokens at the resource server': {
  'id': 'Y2H3DXDeS3Q', 'title': 'JWT Explained In Under 10 Minutes (JSON Web Tokens)',
  'channel': 'Ariel Weinberger', 'length': '9:18', 'views': '167,253',
  'why': 'The structure and the signature explained, which is the foundation for the verify rather than decode rule. It does not cover audience checks or key rotation, and those are on this page.'},
 'Token storage in the browser': {
  'id': 'UBUNrFtufWo', 'title': 'Session vs Token Authentication in 100 Seconds',
  'channel': 'Fireship', 'length': '2:18', 'views': '1,477,607',
  'why': 'A hundred seconds that frames the trade between cookie sessions and bearer tokens, which is the decision behind token storage. It does not mention the BFF pattern, which is the answer this page argues for.'},
 'Common attacks and the defence for each': {
  'id': 'C87kqb0NXZg', 'title': 'OAuth 2.0 Security Risks & Vulnerabilities Explained | OAuth Security Testing',
  'channel': 'CyberSecurityTV', 'length': '17:12', 'views': '16,073',
  'why': 'Covers redirect manipulation, code interception and scope abuse from a tester point of view, which is the right lens for a review. Long, and it earns it with concrete test cases.'},
}

DIAGRAMS = {"concept": {
 'The authorization code flow': {
  'svg': chain([
   {"t": "Client", "s": "sends the user to authorize with state and PKCE challenge", "f": "fails here: state is missing, so the callback cannot be trusted"},
   {"t": "Authorization server", "s": "authenticates and asks for consent", "f": "fails here: the consent screen asks for scopes nobody needs"},
   {"t": "Redirect", "s": "short lived single use code back to the registered URI", "f": "fails here: the URI matches loosely and the code goes to an attacker"},
   {"t": "Exchange", "s": "back channel, code plus verifier, tokens out", "f": "fails here: the code is reused because nothing marks it consumed"},
   {"t": "Resource server", "s": "validates the token and checks the scope", "f": "fails here: the token is decoded and the claims trusted"},
  ]),
  'caption': "The code flow from the browser redirect to the API call, and the five places a code or token leaks.",
  'steps': steps(
   ("Client", "builds the authorization request with client id, scopes, redirect URI, a random state and a PKCE challenge", "a redirect to the authorization server", "state is omitted or stored globally, so the callback cannot be bound to the browser session that started the flow"),
   ("Authorization server", "authenticates the user and shows the scopes the client asked for", "a decision and a consent record", "the client asked for everything at signup, so the consent is broad and the token that comes back can do far more than the feature needs"),
   ("Redirect", "returns a short lived single use code to the redirect URI registered for that client", "a code in the query string", "the registration is a prefix or a wildcard, so a domain the attacker controls satisfies it and receives the code instead"),
   ("Exchange", "redeems the code on the back channel with the client secret or the PKCE verifier", "an access token and usually a refresh token", "the code is not marked consumed atomically, so it can be exchanged twice and the second exchange issues a fresh token"),
   ("Resource server", "verifies the token signature, issuer, audience and scopes before answering", "an authorised response", "the middleware decodes the payload and trusts the claims, so a self signed token with any subject is accepted"),
  ),
 },
 'Validating tokens at the resource server': {
  'svg': chain([
   {"t": "Token arrives", "s": "bearer header on the request", "f": "fails here: the token is in the URL and lands in logs"},
   {"t": "Signature", "s": "verify against the issuer keys", "f": "fails here: the code decodes instead of verifying"},
   {"t": "Claims", "s": "issuer, audience, expiry, clock skew", "f": "fails here: audience is never checked, so another service token passes"},
   {"t": "Scope", "s": "the endpoint needs a specific scope", "f": "fails here: authentication is treated as authorisation"},
   {"t": "Revocation", "s": "a killed session stops working", "f": "fails here: nothing can end access before expiry"},
  ]),
  'caption': "A token from the header to the data, and the four checks that decide whether it should get there.",
  'steps': steps(
   ("Token arrives", "in an Authorization header, presented by the client on every call", "a bearer token string", "the token is passed as a query parameter, so it appears in access logs, proxy logs and browser history"),
   ("Signature", "verifies that the token was minted by the issuer you trust", "a payload you can believe", "the middleware base64 decodes the payload and trusts it, which means an attacker can choose their own subject and expiry"),
   ("Claims", "checks issuer, audience and validity window with a small clock tolerance", "a token meant for this service, right now", "audience is omitted, so a token minted for a different service with the same issuer is accepted and the API acts as a confused deputy"),
   ("Scope", "confirms the token carries the scope this endpoint requires", "an authorised action", "the service checks that the user is authenticated and not what they may do, so a read only token can write"),
   ("Revocation", "ensures a killed session or a leaked token stops working quickly", "access that can be ended", "there is no revocation path and tokens live for a day, so incident response waits for expiry"),
  ),
 },
}, "company": {
 'A B2B SaaS and its OAuth provider': {
  'svg': chain([
   {"t": "Registration", "s": "client created with exact redirect URIs", "f": "fails here: a wildcard is added so staging works"},
   {"t": "Authorize", "s": "state and PKCE challenge from the client", "f": "fails here: state is shared in a global cache"},
   {"t": "Code", "s": "single use, bound to client and verifier", "f": "fails here: the code is not marked consumed"},
   {"t": "Token", "s": "short access, rotating refresh", "f": "fails here: refresh tokens live forever and never rotate"},
   {"t": "API", "s": "verify signature, audience, scope", "f": "fails here: one service decodes and trusts"},
  ]),
  'caption': "An OAuth provider from client registration to API call, and the five places trust is assumed.",
  'steps': steps(
   ("Registration", "creates a client with an id, a type and an exact list of redirect URIs", "a client that can request authorization", "a wildcard or prefix is registered so a staging environment works, and the same loose rule applies in production for years"),
   ("Authorize", "receives the request with state and a PKCE challenge and shows the consent screen", "a user decision", "state is generated once and kept in a process global, so every user shares it and the callback check is decorative"),
   ("Code", "issues a short lived code bound to the client, the redirect URI and the challenge", "a code the client can redeem once", "the code is stored in a table with no consumed marker, so a replay within its lifetime yields another token and the replay is undetectable"),
   ("Token", "issues a short access token and a rotating refresh token with reuse detection", "credentials with a bounded life", "refresh tokens never rotate and never expire, so a leaked one is valid indefinitely and the only remedy is a password reset"),
   ("API", "verifies the token and enforces scope per endpoint", "an authorised response", "one service decodes the JWT without verifying it, and because tokens are signed by the same issuer as everything else the bug survives review for a year"),
  ),
 },
}}

COMPANY = [
 {'title': 'A B2B SaaS and its OAuth provider',
  'context': 'A B2B SaaS with 4,000 customer workspaces runs an OAuth provider so third party apps can read and write their data. Twenty two integrations are live, including two from customers own engineering teams. The provider issues JWTs signed with RS256 and rotates keys quarterly, and three internal services validate them. Their incidents are all one of three: a redirect URI registered too loosely, a code that could be exchanged twice, or a service that decoded a token instead of verifying it.',
  'flow': [
   {'step': 'Registration requires an exact redirect URI, a client type and a named owner, and the check happens on every authorization request.',
    'code': '''def authorize(client_id, redirect_uri, scope, state, challenge):
    client = clients.get(client_id)
    if redirect_uri not in client.redirect_uris:          # exact, parsed, no prefixes
        raise OAuthError("invalid_request", "redirect_uri")
    if client.type == "public" and not challenge:
        raise OAuthError("invalid_request", "PKCE required for public clients")
    return issue_code(client, redirect_uri, scope, challenge)''',
    'lang': 'python'},
   {'step': 'A code is consumed in one conditional update, so a replay and a race both fail the same way.',
    'code': '''UPDATE auth_codes SET consumed_at = now()
WHERE code_hash = $1 AND consumed_at IS NULL AND expires_at > now()
RETURNING client_id, user_id, scope, code_challenge;
-- zero rows: revoke any tokens already issued from this code, then invalid_grant''',
    'lang': 'sql'},
   {'step': 'Access tokens are short lived and refresh tokens rotate with reuse detection.',
    'code': '''BEGIN;
UPDATE refresh_tokens SET used_at = now(), replaced_by = $new
WHERE token_hash = $hash AND used_at IS NULL AND expires_at > now()
RETURNING family_id, user_id, scope;
-- zero rows with a known hash means reuse: revoke the family
COMMIT;''',
    'lang': 'sql'},
   {'step': 'Every internal service verifies with a shared library, so no service can decide to decode instead.',
    'code': '''export async function authenticate(req, res, next) {
  const { payload } = await jwtVerify(bearer(req), JWKS, {
    issuer: ISSUER, audience: "api.internal.example.com",
    algorithms: ["RS256"], clockTolerance: 5,
  });
  req.token = payload; next();
}
// and a forged token test lives in the library, not in each service''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'One service accepted a self signed token with an arbitrary subject for almost a year, because its middleware base64 decoded the payload and read sub and exp.',
    'why': 'The service was written before the shared library existed and copied a snippet from a blog. The snippet read the claims and looked correct, and no test signed a token with a foreign key.',
    'fix': 'All services moved to one shared verification library with pinned algorithms, issuer and audience checks, and a forged token test in the library suite. A search for base64 decode on the token path is now part of the security review checklist.'},
   {'what': 'An integration partner registered https://partner.example.com/cb as a redirect and the platform accepted any URI starting with it, so a subdomain takeover on the partner side would have delivered codes to an attacker.',
    'why': 'The validation used a prefix comparison because it made local development easier, and it had never been reviewed. The registration UI accepted a path without validating the host.',
    'fix': 'Exact URL comparison, a separate client for localhost, and a quarterly audit that lists every registration and flags anything that is not an exact https URL. Two other loose registrations were found and fixed in the same audit.'},
   {'what': 'A refresh token leaked from a backup and was used for four months, because refresh tokens never rotated and there was no reuse detection.',
    'why': 'Rotation was considered a mobile feature and the mobile team had deferred it, so every refresh returned the same token and no reuse signal existed. Revocation was a manual database update.',
    'fix': 'Refresh tokens rotate on every use with reuse detection and family revocation, a 30 second grace window for the legitimate double refresh, and a revocation endpoint the on call engineer can call. A leaked token now produces a visible event within minutes.'},
  ],
  'question': 'You have an OAuth provider with twenty two integrations. What four things would you check before you would sign off on its security, and what would each check find?'},
 {'title': 'A consumer app and its social login',
  'context': 'A consumer app with 2 million monthly users adds social login through two providers, alongside its own email and password flow. The web app is a single page app served from a CDN, the mobile apps are React Native, and there is a small API gateway. Their incidents are all one of three: tokens stored where a script could read them, a login CSRF that let an attacker attach their account to a victim session, or a provider change that broke the flow with no error a user could act on.',
  'flow': [
   {'step': 'The web app uses a backend for frontend: tokens stay on the server and the browser holds an HttpOnly cookie.',
    'code': '''// browser: no token, only an opaque session cookie
await fetch("/auth/callback?code=...&state=...", { credentials: "same-origin" });
// server: exchange, store, set cookie
res.cookie("sid", sid, { httpOnly: true, secure: true, sameSite: "lax", maxAge: 3600_000 });''',
    'lang': 'js'},
   {'step': 'State is generated per attempt and bound to the session, single use, with a short expiry.',
    'code': '''const state = base64url(crypto.randomBytes(32));
req.session.oauth = { state, verifier, at: Date.now() };
// callback: compare, then delete before doing anything else
const saved = req.session.oauth; delete req.session.oauth;
if (!saved || saved.state !== req.query.state || Date.now() - saved.at > 600_000) return badRequest();''',
     'lang': 'js'},
   {'step': 'The mobile apps use PKCE with a claimed https redirect and the platform keychain.',
    'code': '''// react native: verifier in memory, tokens in the keychain, refresh on foreground
const verifier = base64url(randomBytes(32));
const challenge = base64url(sha256(verifier));
await WebBrowser.openAuthSessionAsync(authorizeUrl({ state, challenge }), REDIRECT);
await Keychain.setGenericPassword("tokens", JSON.stringify(tokens));''',
    'lang': 'js'},
   {'step': 'Provider errors are mapped to something a user can act on, and the failure is logged with the provider error code.',
    'code': '''// map provider errors instead of showing a blank screen
const MESSAGES = {
  access_denied: "You cancelled the sign in. You can try again or use email.",
  invalid_scope: "This provider no longer supports the access we need.",
  temporarily_unavailable: "The provider is having trouble. Try again in a minute.",
};
log.warn("oauth_error", { provider, error: req.query.error, description: req.query.error_description });''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'A third party tag manager script was compromised and read access tokens out of localStorage for six hours, which was enough to export a large slice of user data through the API.',
    'why': 'Tokens were stored in localStorage because it survived refreshes and required no server session. Any script on the origin could read them, and the origin ran eleven third party scripts.',
    'fix': 'Tokens moved behind a backend for frontend with an HttpOnly, Secure, SameSite cookie, and the browser no longer holds a token. The tag inventory was cut to four scripts with owners, and the CSP was tightened to the hosts those scripts need.'},
   {'what': 'An attacker completed an OAuth flow with their own account and delivered the callback to a victim, who then entered personal data into the attacker account for two days.',
    'why': 'The state parameter was generated once at startup and stored in a module variable, so it was the same for every user and the callback check could not distinguish sessions. It was present in the code and therefore passed review.',
    'fix': 'State is generated per attempt, stored in the session that started the flow, single use, and compared before the exchange. A test drives two concurrent flows and asserts that a callback with the other flow state fails.'},
   {'what': 'A provider changed its email claim from verified to unverified for a subset of accounts, the app kept matching accounts by email, and a small number of users were logged into an account that was not theirs.',
    'why': 'The app used the email claim as the identity key and did not check the verification flag, so a provider side change in claim semantics silently changed who was matched to whom.',
    'fix': 'The provider subject identifier is now the identity key, email is only used for display and a verified email is required to link to an existing account. A claim contract test runs daily against each provider and alerts on a change in shape.'},
  ],
  'question': 'A provider changes a claim your login depends on and nobody notices for a week. What would you put in place so that the next change is caught the same day?'},
]

PROJECTS = [
 {'title': 'An OAuth client you can defend',
  'brief': 'Build a web client for an OAuth provider with the authorization code flow and PKCE, state bound to the session, tokens held server side behind an HttpOnly cookie, and refresh handled on the server. Then write the tests that prove a replayed code, a mismatched state and a forged token all fail.',
  'time': '6 hours',
  'stack': 'Node 22, Express, a real provider (Google or Okta developer), Vitest',
  'steps': [
   {'text': 'Start the flow with a fresh state and verifier, bound to the session that will receive the callback.',
    'code': '''app.get("/auth/start", (req, res) => {
  const state = base64url(crypto.randomBytes(32));
  const verifier = base64url(crypto.randomBytes(32));
  req.session.oauth = { state, verifier, at: Date.now() };
  res.redirect(authorizeUrl({ state, challenge: s256(verifier) }));
});''',
    'lang': 'js'},
   {'text': 'Exchange on the back channel and store the tokens server side, never in the response to the browser.',
    'code': '''app.get("/auth/callback", async (req, res) => {
  const saved = req.session.oauth; delete req.session.oauth;
  if (!saved || saved.state !== req.query.state) return res.status(400).end();
  const tokens = await exchange(req.query.code, saved.verifier);
  const sid = await sessions.create(tokens);
  res.cookie("sid", sid, { httpOnly: true, secure: true, sameSite: "lax" });
  res.redirect("/");
});''',
    'lang': 'js'},
   {'text': 'Test the three failures that matter, because they are the ones that ship.',
    'code': '''it("rejects a replayed code", async () => { ... });
it("rejects a callback with another session state", async () => { ... });
it("refreshes without exposing a token to the browser", async () => { ... });''',
    'lang': 'js'},
  ],
  'done': [
   'A working flow against a real provider, with no token ever visible to the browser',
   'Tests for replayed code, mismatched state and expired state, all failing closed',
   'A revocation path: kill the server session and the API refuses the next call',
  ],
  'learn': 'The flow is the easy half. The properties that make it safe are state, single use codes and server side storage, and each one is a test rather than a setting.'},
 {'title': 'A resource server that verifies properly',
  'brief': 'Build an API that validates JWTs from an external issuer: JWKS fetch and cache with rotation, pinned algorithms, issuer and audience checks, clock tolerance, scope enforcement per route, and a forged token test suite.',
  'time': '4 hours',
  'stack': 'Node 22 or Python, jose or PyJWT, a local issuer for tests, Vitest or pytest',
  'steps': [
   {'text': 'Fetch keys from the JWKS endpoint, cache them, and refresh on an unknown key id so rotation does not cause an outage.',
    'code': '''const JWKS = createRemoteJWKSet(new URL(`${ISSUER}/.well-known/jwks.json`), {
  cacheMaxAge: 600_000, cooldownDuration: 30_000,
});''',
    'lang': 'js'},
   {'text': 'Verify with explicit expectations, and return distinct reasons so operations can tell a forgery from a clock problem.',
    'code': '''const { payload } = await jwtVerify(token, JWKS, {
  issuer: ISSUER, audience: API_AUD, algorithms: ["RS256"], clockTolerance: 5,
});''',
    'lang': 'js'},
   {'text': 'Test the negative cases: wrong key, wrong audience, expired, algorithm none, and a token with an unexpected issuer.',
    'code': '''cases = ["wrong_key", "wrong_aud", "expired", "alg_none", "wrong_iss"]
for c in cases: assert client.get("/orders", token=make(c)).status_code == 401''',
    'lang': 'python'},
  ],
  'done': [
   'A middleware that fails closed on every negative case, with a reason code for each',
   'Key rotation handled without a restart, proven by swapping keys in the test issuer',
   'Scope checks per route, so a read token cannot write',
  ],
  'learn': 'Verification is a list of explicit expectations. Every one you leave out is a way in, and the only way to know you have them all is a negative test for each.'},
 {'title': 'An OAuth integration audit',
  'brief': 'Audit a real or sample integration in a day: every registered client with redirect URIs, type and owner, every place a token is parsed, where tokens are stored on each client, and whether revocation works end to end. Produce findings with severity and the exact configuration diff.',
  'time': '5 hours',
  'stack': 'The provider admin API, a repository search, a spreadsheet or a small report',
  'steps': [
   {'text': 'Pull every client registration and flag anything that is not an exact https URL.',
    'code': '''SELECT client_id, client_name, client_type, uri
FROM oauth_clients, unnest(redirect_uris) AS uri
WHERE uri NOT LIKE 'https://%' OR uri LIKE '%*%' OR uri LIKE '%:8080%';''',
    'lang': 'sql'},
   {'text': 'Find every token parse in the codebase and classify it as verify or decode.',
    'code': '''rg -n "jwt\\.decode|Buffer\\.from\\(.*split\\('\\\\.'\\)|base64.*payload" --type js --type py''',
    'lang': 'bash'},
   {'text': 'Test revocation: kill a session and time how long the API keeps accepting the token.',
    'code': '''t0=$(date +%s); curl -X POST /oauth/revoke -d token=$TOKEN
until [ "$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN" /api/orders)" = "401" ]; do sleep 1; done
echo "revocation took $(( $(date +%s) - t0 )) seconds"''',
    'lang': 'bash'},
  ],
  'done': [
   'A findings list with severity and the exact change for each',
   'A revocation rehearsal with a measured time, not an assumption',
   'A short policy note: exact redirects only, PKCE everywhere, verify never decode, tokens server side',
  ],
  'learn': 'An OAuth audit is four questions asked of configuration and code, not a reading of the specification. Most findings are a line of configuration and a missing test.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "system design", "debugging", "system design", "practical", "practical"]
MORE = [
 {
  "name": "Client credentials and machine auth",
  "lang": "python",
  "body": "No human is in the loop when a nightly job calls your API, so the flow has to authenticate the workload instead of a person. The client credentials grant does one thing: the client posts its id and secret to the token endpoint and gets an access token for its own identity. There is no consent screen, no user, and no refresh token, because the client can always ask again with its own credentials. Register a separate client per workload rather than one shared machine client, give it the narrowest scope that does the job, and set the audience to the one API it calls. Secrets belong in a secret manager or the platform's workload identity, not in the repo, an env var baked into an image, or a config file a developer copies. Rotate them, and accept two valid secrets at once so rotation needs no outage. On Kubernetes the better answer is workload identity or a projected service account token exchanged for a short lived cloud credential, which removes the static secret entirely. The mistake people make is reusing the web app's client registration for a backend job, which hands the job every scope the users have, then storing that secret beside the code.",
  "code": """# client credentials: no user, no consent, no refresh token, one narrow scope
import base64, json, threading, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

CLIENT_ID, CLIENT_SECRET = "svc-reports", "value-from-the-secret-manager"

class Token(BaseHTTPRequestHandler):
    def do_POST(self):
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        cid, csec = base64.b64decode(self.headers["Authorization"].split()[1]).decode().split(":", 1)
        ok = (cid, csec, form.get("grant_type", [""])[0]) == (CLIENT_ID, CLIENT_SECRET, "client_credentials")
        body = ({"access_token": "tok-nightly", "token_type": "Bearer", "expires_in": 900,
                 "scope": "reports:write"} if ok else {"error": "invalid_client"})
        out = json.dumps(body).encode()
        self.send_response(200 if ok else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    def log_message(self, *args):
        pass

srv = HTTPServer(("127.0.0.1", 0), Token)
threading.Thread(target=srv.serve_forever, daemon=True).start()

basic = base64.b64encode(("%s:%s" % (CLIENT_ID, CLIENT_SECRET)).encode()).decode()
req = urllib.request.Request(
    "http://127.0.0.1:%d/token" % srv.server_port, method="POST",
    data=urllib.parse.urlencode({"grant_type": "client_credentials", "scope": "reports:write"}).encode(),
    headers={"Authorization": "Basic " + basic,
             "Content-Type": "application/x-www-form-urlencoded"})
with urllib.request.urlopen(req) as r:
    tok = json.load(r)
print(tok["access_token"], tok["expires_in"], tok["scope"])
srv.shutdown()""",
 },
 {
  "name": "Sender-constrained tokens (DPoP, mTLS)",
  "lang": "python",
  "body": "A bearer token is a password: whoever holds it can use it, which is why a token leaked from a log or a proxy is a full compromise until it expires. Sender-constrained tokens bind the token to a key only the real client holds. mTLS binding (RFC 8705) has the client present a certificate on the token request and again on every API call; the authorization server puts the certificate's SHA-256 thumbprint in the token as cnf.x5t#S256, and the resource server compares it with the certificate on the connection. DPoP (RFC 9449) needs no certificate authority: the client generates an EC key pair and sends a DPoP proof, a JWT signed by that key carrying htm, htu, iat and jti, on every request, and the token carries cnf.jkt, the RFC 7638 thumbprint of the public key. The resource server recomputes the thumbprint from the jwk in the proof header, checks that htm and htu match this request, checks that iat is fresh, and rejects a jti it has already seen. A server supplied nonce makes proof replay harder still. The costs are real: every request needs a fresh proof, a proof built for the wrong URL fails, and any proxy that rewrites the path or strips headers breaks the whole thing. The mistake people make is enabling DPoP at the authorization server and then not enforcing the proof at the resource server, which leaves the token a bearer token with extra steps.",
  "code": """# DPoP: the token is bound to a key, so a stolen token alone is useless
import base64, hashlib, json, time
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")

def unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))

key = ec.generate_private_key(ec.SECP256R1())

def jwk(pub):
    nums = pub.public_numbers()
    return {"crv": "P-256", "kty": "EC",
            "x": b64(nums.x.to_bytes(32, "big")), "y": b64(nums.y.to_bytes(32, "big"))}

def thumbprint(jwkd):
    # RFC 7638: only the required members, sorted keys, no whitespace
    canon = json.dumps({k: jwkd[k] for k in ("crv", "kty", "x", "y")}, separators=(",", ":"), sort_keys=True)
    return b64(hashlib.sha256(canon.encode()).digest())

def proof(method, url, jti="jti-1"):
    header = {"typ": "dpop+jwt", "alg": "ES256", "jwk": jwk(key.public_key())}
    claims = {"htm": method, "htu": url, "iat": int(time.time()), "jti": jti}
    signing = b64(json.dumps(header, separators=(",", ":")).encode()) + "." + b64(json.dumps(claims, separators=(",", ":")).encode())
    sig = key.sign(signing.encode(), ec.ECDSA(hashes.SHA256()))
    return signing + "." + b64(sig)

def verify(proof_jwt, method, url, cnf_jkt, seen=None):
    seen = set() if seen is None else seen
    head, body, _sig = proof_jwt.split(".")
    header = json.loads(unb64(head))
    claims = json.loads(unb64(body))
    if thumbprint(header["jwk"]) != cnf_jkt:
        return "proof key does not match the token binding"
    if claims["htm"] != method or claims["htu"] != url:
        return "proof is for another request"
    if abs(time.time() - claims["iat"]) > 300:
        return "proof is stale"
    if claims["jti"] in seen:
        return "proof already used"
    seen.add(claims["jti"])
    return "ok"

token_jkt = thumbprint(jwk(key.public_key()))   # what the AS puts in cnf.jkt
good = proof("GET", "https://api.example.com/orders", "jti-1")
print(verify(good, "GET", "https://api.example.com/orders", token_jkt))
print(verify(good, "GET", "https://api.example.com/orders", token_jkt, seen={"jti-1"}))
print(verify(proof("POST", "https://api.example.com/orders", "jti-2"), "GET",
             "https://api.example.com/orders", token_jkt))
other = thumbprint(jwk(ec.generate_private_key(ec.SECP256R1()).public_key()))
print(verify(proof("GET", "https://api.example.com/orders", "jti-3"), "GET",
             "https://api.example.com/orders", other))""",
 },
 {
  "name": "Token revocation",
  "lang": "python",
  "body": "Logging out is not deleting a cookie. The cookie is your session; the tokens are credentials that stay valid wherever they were copied. RFC 7009 gives you a revocation endpoint: the client posts the token with its own authentication and the server marks it unusable. Access tokens are usually stateless JWTs, so revoking one means a denylist keyed by jti with a TTL equal to its remaining lifetime, a per-user token version you check on each request, or simply an access token lifetime of minutes so the window is small. Refresh tokens are the ones you must actually revoke, because they are long lived and they mint new access tokens. Keep a family id on every refresh token issued from one authorization and revoke the whole family on logout, on a password change, on an admin action, and on reuse detection: a refresh token that was already rotated being presented again means someone has a copy, so kill the family and force a fresh sign in. If an identity provider issued the tokens, call its revocation and end-session endpoints too, or the tokens stay alive at the provider. The mistake people make is treating session deletion as revocation and leaving a thirty day refresh token valid after the user clicked sign out everywhere.",
  "code": """# revoking a token family: access tokens expire, refresh tokens get killed
import sqlite3, time

db = sqlite3.connect(":memory:")
db.executescript('''
CREATE TABLE token (jti TEXT PRIMARY KEY, family TEXT NOT NULL, kind TEXT NOT NULL,
                    expires_at REAL NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE family (id TEXT PRIMARY KEY, revoked INTEGER NOT NULL DEFAULT 0);
''')

now = time.time()
db.execute("INSERT INTO family VALUES ('fam-1', 0)")
db.execute("INSERT INTO family VALUES ('fam-2', 0)")
db.executemany("INSERT INTO token VALUES (?,?,?,?,0)", [
    ("at-1", "fam-1", "access", now + 600),
    ("rt-1", "fam-1", "refresh", now + 86400 * 30),
    ("rt-2", "fam-1", "refresh", now + 86400 * 30),
    ("rt-3", "fam-2", "refresh", now + 86400 * 30),
])

def usable(jti):
    row = db.execute("SELECT t.revoked, f.revoked, t.expires_at FROM token t "
                     "JOIN family f ON f.id = t.family WHERE t.jti = ?", (jti,)).fetchone()
    if row is None:
        return False
    revoked, family_revoked, expires_at = row
    return not revoked and not family_revoked and expires_at > time.time()

def revoke_family(family, why):
    db.execute("UPDATE family SET revoked = 1 WHERE id = ?", (family,))
    db.execute("UPDATE token SET revoked = 1 WHERE family = ?", (family,))
    print("revoked", family, "because", why)

print("before:", usable("at-1"), usable("rt-1"), usable("rt-3"))
revoke_family("fam-1", "sign out everywhere")
print("after: ", usable("at-1"), usable("rt-1"), usable("rt-3"))

# reuse detection: rt-1 was rotated to rt-2, so a fresh presentation of rt-1 is a copy
rotated = {"rt-1": "rt-2"}
presented = "rt-1"
if presented in rotated and usable(rotated[presented]):
    revoke_family("fam-1", "rotated refresh token presented again")
print("family 1 after reuse:", usable("rt-2"))""",
 },
 {
  "name": "Device code flow",
  "lang": "python",
  "body": "Some clients have no browser and a remote control instead of a keyboard: a TV app, a CLI, a printer. The device code flow (RFC 8628) moves the browser to a different machine. The device posts its client id to the device authorization endpoint and gets back a device_code it keeps secret, a short user_code like WDJB-MJHT, a verification URI, an expiry, and a polling interval. It shows the user code and the URL, the user types the code on their phone, signs in and approves, and meanwhile the device polls the token endpoint with grant type urn:ietf:params:oauth:grant-type:device_code at the interval it was given. Until approval the endpoint returns authorization_pending. When it returns slow_down the device must add five seconds to its interval and never poll faster. access_denied and expired_token end the attempt, and the device should go back to showing a new code rather than retrying the old one. Keep the device_code out of anything the user sees, and treat the user_code as low entropy: rate limit the verification page, expire it quickly, and bind the approval to the account that entered it. The mistake people make is polling in a tight loop and ignoring slow_down, which is exactly what gets a device client throttled or blocked by the provider.",
  "code": """# device flow: the TV shows a code, the phone approves, the TV polls at its interval
import json, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

STATE = {"polls": 0, "approved_after": 2}

class Device(BaseHTTPRequestHandler):
    def do_POST(self):
        form = urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        if self.path == "/device_authorization":
            body, code = {"device_code": "dc-secret", "user_code": "WDJB-MJHT",
                          "verification_uri": "https://example.com/device",
                          "expires_in": 1800, "interval": 1}, 200
        else:
            STATE["polls"] += 1
            if STATE["polls"] < STATE["approved_after"]:
                body, code = {"error": "authorization_pending"}, 400
            else:
                body, code = {"access_token": "tok-tv", "token_type": "Bearer"}, 200
        out = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    def log_message(self, *args):
        pass

srv = HTTPServer(("127.0.0.1", 0), Device)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % srv.server_port

def post(path, form):
    req = urllib.request.Request(base + path, method="POST",
        data=urllib.parse.urlencode(form).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return json.load(e)

start = post("/device_authorization", {"client_id": "tv-app", "scope": "profile"})
print("on screen:", start["user_code"], "at", start["verification_uri"])
interval = start["interval"]
deadline = time.time() + start["expires_in"]
while time.time() < deadline:
    resp = post("/token", {"grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                           "device_code": start["device_code"], "client_id": "tv-app"})
    if "access_token" in resp:
        print("approved, token:", resp["access_token"])
        break
    error = resp.get("error")
    if error == "slow_down":
        interval += 5
    elif error not in ("authorization_pending", None):
        print("stopped:", error)
        break
    time.sleep(interval)
srv.shutdown()""",
 },
 {
  "name": "Userinfo and session management",
  "lang": "python",
  "body": "The ID token tells your client who signed in. The userinfo endpoint tells you the same person's current claims, name, email, picture, verification flags, and it needs an access token with the openid scope. Use the ID token at sign in, call userinfo when you need claims the ID token did not carry, and cache the result by subject instead of calling it on every request. Then keep the two lifetimes separate: the OIDC exchange ends with tokens, and your application session is your own cookie with its own idle timeout, absolute timeout and revocation. Key your user row by the pair (issuer, subject), never by email, because an email changes when someone marries or moves company and gets reassigned when someone leaves. Map a local user on first sign in, keep the mapping, and let a later email change update that row instead of creating a second account. Signing out should end your session, revoke the refresh token, and call the provider's end-session endpoint with an id_token_hint when you want the provider session gone too. The mistake people make is using the ID token as the session and keying users by email, which produces duplicate accounts and a session that outlives the sign out.",
  "code": """# userinfo feeds the user row; the session is yours and has its own clocks
import time

users = {}       # (issuer, subject) -> local row
sessions = {}    # session id -> timers

def upsert_user(iss, sub, claims):
    key = (iss, sub)
    if key not in users:
        users[key] = {"id": len(users) + 1, "email": claims.get("email"), "name": claims.get("name")}
    else:
        users[key].update({k: v for k, v in claims.items() if k in ("email", "name")})
    return users[key]

def start_session(user, idle=1800, absolute=43200):
    sid = "sess-%d-%d" % (user["id"], int(time.time()))
    sessions[sid] = {"user_id": user["id"], "started": time.time(), "seen": time.time(),
                     "idle": idle, "absolute": absolute}
    return sid

def touch(sid):
    s = sessions.get(sid)
    if s is None:
        return "unknown session"
    now = time.time()
    if now - s["started"] > s["absolute"]:
        del sessions[sid]
        return "absolute timeout, sign in again"
    if now - s["seen"] > s["idle"]:
        del sessions[sid]
        return "idle timeout, sign in again"
    s["seen"] = now
    return "ok for user %d" % s["user_id"]

iss = "https://idp.example.com"
alice = upsert_user(iss, "sub-123", {"email": "alice@example.com", "name": "Alice"})
renamed = upsert_user(iss, "sub-123", {"email": "alice@newjob.example", "name": "Alice"})
print("same row after an email change:", alice is renamed, alice["id"], alice["email"])

sid = start_session(alice)
print(touch(sid))
sessions[sid]["seen"] = time.time() - 4000
print(touch(sid))
print(touch(sid))""",
 },
]

PAGE["concepts"].extend(MORE)

PAGE["mistakes"].extend([
 {
  "title": "Deleting the cookie and calling it a logout",
  "wrong": "The session row is deleted, the browser cookie is cleared, and the refresh token that was issued an hour ago stays valid for thirty days wherever it was copied.",
  "right": "Sign out revokes the refresh token family at the authorization server, ends the provider session when there is one, and clears the cookie. Access tokens are short lived so the remaining window is minutes.",
  "why": "The cookie is the user's handle on the session; the token is the credential. Only the server that issued a token can take it back, so sign out has to reach that server.",
 },
 {
  "title": "Giving a backend job the web app's client registration",
  "wrong": "The nightly export script authenticates as the same OAuth client the browser app uses, with the same secret and the same broad scopes, and the secret sits in the image.",
  "right": "One client per workload, client credentials only, the narrowest scope and one audience, with the secret in a secret manager or replaced entirely by workload identity.",
  "why": "A shared client means a leaked script secret is a leaked user facing client, and every scope the users hold is available to a job that only needed one read.",
 },
])

PAGE["interview"].extend([
 {"q": "When would you use client credentials instead of an authorization code flow?",
  "a": "When there is no user in the loop: a cron job, a service calling another service, a CLI acting on its own behalf. The client authenticates with its own id and secret and gets a token for itself, so there is no consent, no refresh token and no user context. If a service needs to act for a particular user, client credentials is the wrong grant, because the token carries no subject."},
 {"q": "What does DPoP buy you over a plain bearer token, and what does it cost?",
  "a": "It stops replay. The token is bound to a client key through cnf.jkt, and every request carries a proof JWT signed by that key naming the method, the URL, a timestamp and a unique id, so a token copied from a log is useless without the private key. The cost is a signature per request, careful clock and URL handling, nonce support if the server offers it, and trouble with proxies that rewrite paths. It also has to be enforced at the resource server, not just advertised by the authorization server."},
 {"q": "A user clicks sign out everywhere. What has to happen for that to be true?",
  "a": "Revoke every refresh token family for that user at the authorization server, which stops new access tokens. Delete the server side sessions. For access tokens already issued, either keep lifetimes to minutes, check a per-user token version, or hold a jti denylist until each token would have expired. Call the identity provider's revocation and end-session endpoints if it issued the tokens, and if there is a shared session store, clear that too."},
 {"q": "How does a smart TV app sign a user in without a keyboard?",
  "a": "Device code flow. The TV asks the device authorization endpoint for a device code, a short user code, a verification URL and a polling interval, then shows the code and URL. The user opens the URL on a phone, enters the code, and approves. The TV polls the token endpoint with the device code, handling authorization_pending by waiting a full interval and slow_down by adding five seconds, until it gets tokens or the code expires."},
 {"q": "Why key users by issuer and subject rather than by email?",
  "a": "The subject is stable for the life of the account at that issuer and the issuer tells you which identity system it came from, so the pair is unique and does not move. An email can change, can be reassigned to a different person at the same company, and two issuers can hand out the same address. Keying by email creates duplicate accounts and, worse, hands one person another person's data after a reassignment."},
])

INTERVIEW_KINDS.extend(["practical", "practical", "system design", "practical", "fundamentals"])

PAGE["concepts"][3]["code"] = '''# registration rules, enforced at the authorize endpoint, then audited in the database
class OAuthError(Exception):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code = code

class Client:
    def __init__(self, kind, redirect_uris):
        self.type = kind
        self.redirect_uris = redirect_uris

def check_redirect(client, requested):
    if requested not in client.redirect_uris:          # exact match, no prefix, no glob
        raise OAuthError("invalid_request", "redirect_uri mismatch")
    if client.type == "public" and not requested.startswith(("https://", "http://127.0.0.1", "http://localhost")):
        raise OAuthError("invalid_request", "public clients need https or loopback")
    return True

web = Client("confidential", ["https://app.example.com/callback"])
spa = Client("public", ["https://app.example.com/spa", "http://127.0.0.1:5173/callback"])
print(check_redirect(web, "https://app.example.com/callback"))
print(check_redirect(spa, "http://127.0.0.1:5173/callback"))
for client, bad in ((web, "https://app.example.com/callback/extra"),
                    (web, "https://evil.example/callback"),
                    (Client("public", ["http://app.example.com/callback"]), "http://app.example.com/callback")):
    try:
        check_redirect(client, bad)
        print("accepted", bad)
    except OAuthError as e:
        print("rejected", bad, "->", e.code)

# the audit that finds the loose registrations
AUDIT = """
SELECT client_id, unnest(redirect_uris) AS uri FROM oauth_clients
WHERE uri LIKE '%*%' OR (uri LIKE '%/callback%' AND uri NOT LIKE 'https://%');
"""
print(len(AUDIT.strip().splitlines()), "line audit query, run it monthly")'''

PAGE["concepts"][0]["code"] = PAGE["concepts"][0]["code"].replace(
    '&client_secret=...', '&client_secret="$OAUTH_CLIENT_SECRET"')
