from diagrams import chain, steps

PAGE = {
  'title': 'JWT',
  'standfirst': 'A JSON Web Token is three base64url parts and a signature: a way to carry claims that the receiver can verify without a database lookup. Learn what is actually signed, which claims you must check, how keys rotate, where a token should live in a browser, and how to test the checks you wrote.',
  'what': {
    'plain': 'A JWT is a compact, URL-safe string with three parts separated by dots: a header, a payload, and a signature. The header says which algorithm produced the signature and often which key id was used. The payload is a JSON object of claims, such as who the subject is, who issued it, who it is for, when it expires, and what it may do. The signature is computed over the first two parts, so any change to either invalidates it. A token is not encrypted by default: anyone holding it can read the payload. It is also not a session: it is a bearer credential, which means whoever presents it is treated as its owner, so it must travel over TLS and must be stored somewhere an attacker cannot read. The value is that a resource server can verify it locally, without a database call, which is what makes stateless authentication scale.',
    'picture': 'A user signs in, and the identity provider returns an access token and a refresh token. The access token has sub, aud, iss, exp, and a scope claim, signed with an asymmetric key whose public half is published at a JWKS endpoint. The API receives it in the Authorization header, fetches the matching public key, verifies the signature, checks that aud is this API and that exp has not passed, and reads the subject and scopes from the claims. No session table, no lookup, and the same token works across five services behind the gateway.',
    'aside': 'A JWT proves that the issuer signed these claims. It does not prove the user is still allowed to do the thing, and it cannot be un-issued.',
  },
  'why': {
    'problem': 'A session cookie works while one server holds the session. Spread the same application across twenty services and twenty regions, and every request needs a shared session store lookup, which becomes a bottleneck and a single point of failure. Mobile clients and third-party integrations do not want cookies either. Teams need a credential that any service can verify locally, that carries the identity and permissions the service needs, and that can be issued by a central provider rather than by each application.',
    'before': 'Before JWTs, the common options were server-side sessions with a shared store, opaque bearer tokens looked up in a database, or SAML assertions for enterprise single sign-on. Sessions and opaque tokens require a lookup per request; SAML is XML, verbose, and painful to handle in mobile apps. JWT (RFC 7519) plus the JOSE family gave a JSON format with standard signing, standard claims, and published keys, which made local verification practical. The trade is that revocation becomes hard, because a verified token needs no lookup, and the claims inside it are only as fresh as the moment they were signed.',
    'aside': 'Stateless verification is the whole benefit and the whole problem. You cannot un-sign a token.',
  },
  'concepts': [
    {
      'name': 'Three parts and one signature',
      'body': r"""A JWT is base64url(header).base64url(payload).base64url(signature). Base64url is not encryption: decode any part with a one-line command and read it. The header is a small JSON object with alg (the signing algorithm), typ (usually JWT), and optionally kid (which key to use). The payload is a JSON object of claims, and the signature is the algorithm applied to the ASCII string header.payload using a key. Verification recomputes the signature over the exact bytes received and compares. The encoding has two consequences worth remembering. First, the payload is readable, so never put secrets, passwords, or personal data that the client should not see in it. Second, the signature covers the encoded text, not a re-serialised object, so a verifier must sign and verify the raw segments rather than parsing and re-encoding them, or a whitespace difference will fail a valid token.""",
      'code': r"""eyJhbGciOiJSUzI1NiIsImtpZCI6ImsyMDI2LTEyIn0.eyJzdWIiOiJ1c2VyXzQyIiwiYXVkIjoiaHR0cHM6Ly9hcGkuZXhhbXBsZS5jb20iLCJpc3MiOiJodHRwczovL2F1dGguZXhhbXBsZS5jb20iLCJleHAiOjE3Njc0NDAwMDAsInNjb3BlIjoib3JkZXJzOnJlYWQifQ.c2lnbmF0dXJl

# decode the payload, no key needed
python3 -c "import base64,sys;p=sys.argv[1].split('.')[1];print(base64.urlsafe_b64decode(p+'='*(-len(p)%4)).decode())" '<the token above>'
{"sub":"user_42","aud":"https://api.example.com","iss":"https://auth.example.com","exp":1767440000,"scope":"orders:read"}

# the signature is over the exact bytes of header.payload, so never re-serialise""",
      'lang': 'bash',
    },
    {
      'name': 'Signing, encryption, and the alg header',
      'body': r"""The alg header tells the verifier how to check the signature, and that is exactly the field attackers target. The classic bug is algorithm confusion: a server that reads alg from the token and trusts it, so an attacker sends alg none, or swaps RS256 for HS256 and signs with the public key as the HMAC secret. The fix is to decide the algorithm on the server, per issuer or per key, and reject any token whose header disagrees. Never accept none, and never let the token choose between symmetric and asymmetric verification. Prefer asymmetric algorithms (RS256, ES256, EdDSA) for anything a third party verifies, because the verifier only needs a public key. Symmetric HS256 is fine when one service both signs and verifies and the secret never leaves it. JWE is the encrypted variant, where the payload is unreadable; it is a different token type and a different library, so do not confuse the two when reading docs.""",
      'code': r"""// wrong: the token picks the algorithm
const { alg } = decodeHeader(token);
verify(token, alg === 'HS256' ? secret : publicKey);

// right: the server picks, per issuer, and rejects anything else
const ALLOWED = new Set(['RS256']);
const header = decodeHeader(token);
if (!ALLOWED.has(header.alg)) throw new Error('alg not allowed');
verify(token, keyFor(header.kid), { algorithms: ['RS256'] });""",
      'lang': 'js',
    },
    {
      'name': 'Claims, and which ones you must check',
      'body': r"""Claims are the data inside the token. Registered claims have standard meaning: iss (issuer), sub (subject), aud (audience), exp (expiry, seconds since epoch), nbf (not before), iat (issued at), and jti (unique id). Private claims are yours, such as scope, roles, or tenant. A valid signature only proves the issuer signed the claims; it does not prove they are acceptable for this service. Check iss against the exact issuer you trust, check aud contains this API and not another one in the same family, check exp and nbf with a small clock skew allowance, and check that a required claim is actually present. Skipping aud is a real vulnerability: a token minted for a different service in the same identity provider will verify correctly and should still be refused. Treat every claim as input from outside your system, and never use a claim as a database key without checking the scope that allows it.""",
      'code': r"""const now = Math.floor(Date.now() / 1000);
const skew = 60;                       // tolerate small clock drift

if (claims.iss !== 'https://auth.example.com') throw new Error('bad issuer');
if (![].concat(claims.aud).includes('https://api.example.com')) throw new Error('bad audience');
if (typeof claims.exp !== 'number' || claims.exp + skew < now) throw new Error('expired');
if (claims.nbf && claims.nbf - skew > now) throw new Error('not yet valid');
if (!claims.sub) throw new Error('missing subject');""",
      'lang': 'js',
    },
    {
      'name': 'Keys, rotation, and JWKS',
      'body': r"""A signing key has a lifetime, and rotating it without breaking verification is the operational part of JWTs. The standard approach is a JSON Web Key Set: the issuer publishes its public keys at a well-known URL, each with a kid, and signs tokens with the current private key while the header names the kid. A verifier fetches the set, caches it, and looks up the key by kid. Rotation then means adding a new key to the set, waiting long enough for caches to refresh, switching signing to the new key, and only then removing the old one. That overlap window is the thing teams get wrong: removing the old key immediately invalidates every token signed with it and every verifier whose cache still holds the old set. Cache the set with a TTL, refresh on an unknown kid at most once, and rate-limit that refresh so a forged kid cannot make you hammer the issuer. Keep private keys in a managed store, never in the repository, and prefer a KMS or HSM for signing so the key never exists in application memory as plain text.""",
      'code': r"""GET https://auth.example.com/.well-known/jwks.json
{
  "keys": [
    {
      "kty": "RSA", "kid": "k2026-12", "use": "sig", "alg": "RS256",
      "n": "ibMi9XE-oFZk_W4qzI6qyOGG7RQalxuqzXxdzy-duF8Y7G8DiEtrIoAmHDbI3vsmJqnJXKSmGmUJ4JkbZj81xuoAfOcuJ93zGUnn0CnStr1wPI9OQTPt4JLj94eO36d4d-DTMYcyWB5_CbR5cC0DCHpF_kVHFuFZiVthJgD-NNht6R4Q0lZmEGv_0bEhwz-NsPNltl_feXtQR5e6e0k1gsa6rVslPyaJp7vp8blK6BK76uzRUHXNHqPcOcIRQeCZyTS60EwowWrPpn0w1DOPEFKrtkQgjJbLtp4lT8op2z8kI_ywlA5uARq-Q67KAX7nPKo-pzXClP1_FRXg9VDo6Q",
      "e": "AQAB"
    }
  ]
}
# during a rotation the set holds two keys, the old kid and the new one

# rotation order
1. publish new key in JWKS (both keys present)
2. wait >= cache TTL (e.g. 1h) + skew
3. sign with the new kid
4. after the longest token lifetime, remove the old key""",
      'lang': 'json',
    },
    {
      'name': 'Where the token lives in the browser',
      'body': r"""A browser has to keep the token somewhere, and every option is a trade. localStorage is readable by any JavaScript on the page, so one XSS bug exfiltrates every token; it is also sent by no request automatically, so you must attach it, which is why many tutorials use it. A non-HttpOnly cookie is also readable by JavaScript. An HttpOnly, Secure, SameSite cookie is not readable by script, which removes the exfiltration path, but the browser sends it automatically, so you now need CSRF protection: SameSite=Lax or Strict, plus a CSRF token for state-changing requests, or a double-submit cookie. In-memory storage loses the token on refresh and forces a silent re-auth. The honest summary: keep the access token in memory where you can, keep the refresh token in an HttpOnly Secure cookie scoped to the refresh endpoint, and treat XSS as the threat that decides everything, because no storage choice survives script execution in your origin.""",
      'code': r"""// refresh token: HttpOnly, Secure, SameSite=Strict, path-scoped
Set-Cookie: rt=8f3c1d9a7b2e4c60a1d5e9f0b3c7a2d4; HttpOnly; Secure; SameSite=Strict; Path=/auth/refresh; Max-Age=2592000

// access token: memory only, sent explicitly
fetch('/api/orders', { headers: { Authorization: `Bearer ${accessToken}` } })

// state-changing request also needs CSRF protection when cookies are involved
X-CSRF-Token: 4b1f7c02e8d94a15""",
      'lang': 'http',
    },
    {
      'name': 'Expiry, refresh, and revocation',
      'body': r"""Short access tokens and long refresh tokens are the compromise that makes local verification survivable. Keep the access token lifetime short, on the order of minutes, so a leaked token has a small window, and use a refresh token to obtain a new one without asking the user to sign in again. Refresh tokens should be single-use and rotated: each refresh returns a new refresh token and invalidates the old one, so a stolen refresh token fails the second time it is used, and a reused token is a signal that something leaked. Revocation is the hard part. A verified access token needs no lookup, so you cannot revoke it before it expires unless you add a denylist or a token version check, which reintroduces the lookup you were avoiding. The practical answer is short lifetimes plus refresh-token revocation, and for the few actions that must be immediate, such as a password change or an account lock, bump a per-user token version that services check. Log out by revoking the refresh token, and accept that the access token stays valid for its remaining minutes.""",
      'code': r"""# refresh with rotation
POST /auth/refresh
Cookie: rt=old_token
-> 200 { access_token, expires_in: 300 } + Set-Cookie: rt=new_token

# reuse detection: presenting an already-rotated token revokes the family
if (usedRefreshToken.revoked) revokeFamily(usedRefreshToken.familyId);

# immediate lockout for sensitive actions
users.token_version = users.token_version + 1   // tokens carry tv, mismatch is rejected""",
      'lang': 'http',
    },
    {
      'name': 'Scopes and roles inside the token',
      'body': r"""It is convenient to put permissions in the token, and dangerous to treat them as the whole authorization story. A scope claim describes what the client was granted at consent time; a role claim describes what the user is. Both are snapshots, so a permission removed in the identity provider stays valid until the token expires, which is the same staleness you accepted for revocation. Use scopes for coarse, stable grants that a resource server can enforce locally, such as orders:read, and keep fine-grained, fast-changing rules in the service that owns the data, where they can consult the current state. Never trust a claim that names another user or a tenant unless it was signed for that audience and you verified the audience. If a token carries roles, check them on the server against the resource, not only in the UI, and remember that a role in a token is a claim about the past, not a guarantee about the present.""",
      'code': r"""// token: {"sub":"user_42","scope":"orders:read orders:write","tenant":"t_9","tv":3}

// coarse check from the token
requireScope('orders:write')

// fine check against current state, not the claim
const order = await orders.byId(id);
if (order.tenantId !== ctx.token.tenant) throw forbidden();
if (!(await policy.canEdit(ctx.token.sub, order))) throw forbidden();""",
      'lang': 'js',
    },
    {
      'name': 'Testing a token implementation',
      'body': r"""A token implementation needs negative tests, because the happy path is the part that works by accident. Build a test suite that mutates a valid token in each meaningful way and asserts rejection: change one character of the payload without re-signing, sign with the wrong key, use alg none, use a token signed for another audience, use one issued by another issuer, use an expired one, use one whose nbf is in the future, drop a required claim, and swap a role claim. Then test the operational paths: an unknown kid triggers one JWKS refresh and then fails, a JWKS fetch failure does not fall back to an unverified token, and a rotated-out key stops verifying after the overlap window. Add a clock-injection hook so expiry tests do not sleep, and run the suite against the real verifier library rather than a mock of it. Most JWT incidents are a check that was never written, so the test list is the design document.""",
      'code': r"""const cases = [
  ['tampered payload', mutate(payload), 'invalid signature'],
  ['wrong key', signWith(otherKey), 'invalid signature'],
  ['alg none', signNone(), 'alg not allowed'],
  ['wrong audience', sign({ aud: 'https://other.example.com' }), 'bad audience'],
  ['expired', sign({ exp: now - 120 }), 'expired'],
  ['future nbf', sign({ nbf: now + 600 }), 'not yet valid'],
  ['missing sub', sign({ sub: undefined }), 'missing subject'],
];
for (const [name, token, expected] of cases) {
  assert.throws(() => verifyRequest(token), new RegExp(expected), name);
}""",
      'lang': 'js',
    },
    {
      'name': "Token size and statelessness",
      'body': r"""Statelessness is the property that makes a JWT cheap. The resource server verifies a signature with a key it already holds and answers without asking the issuer or a session store, so a request needs no lookup and no shared database, which is why tokens suit a fleet of services that share nothing but a public key. The cost is paid at the edges: nothing can be revoked before it expires, and every claim is a snapshot of the moment it was signed.

Size is the part teams meet by accident. Base64url inflates JSON by about a third, and the signature adds characters of its own: 342 for a 2048-bit RSA key, 43 for HS256. Measured on a real token: sub, iss, aud, exp and one scope is 243 bytes as HS256 and 542 as RS256; add twenty roles and ten groups and the same token becomes 657 and 956 bytes. The header goes out on every request, so a 2 KB token on forty requests per page is 80 KB of upload per page view, and it will not sit comfortably inside a 4 KB cookie next to the rest of the session. If permissions must travel, carry a role or group identifier and resolve the list on the server, and keep claims to facts the verifier cannot look up cheaply.

The mistake this prevents: putting the whole permission list in the token to avoid one database read. A removed permission then stays valid until the token expires, the header grows past what a proxy will accept, and the fix requires both a revocation story and a smaller claim set that the design deliberately avoided.""",
      'code': r"""// measure before you argue about it
const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
const claims = { sub: 'user_42', iss: 'https://auth.example.com',
                 aud: 'https://api.example.com', exp: 1767440000, scope: 'orders:read' };
const header = { alg: 'HS256', typ: 'JWT' };
const signingInput = b64(header) + '.' + b64(claims);
const sig = crypto.createHmac('sha256', 'k').update(signingInput).digest('base64url');
console.log((signingInput + '.' + sig).length);       // 243 bytes

// the same claims with 20 roles and 10 groups, HS256 and RS256
// 657 bytes and 956 bytes; the RS256 signature alone is 342 characters

// what travels instead of a role list
{ "sub": "user_42", "tenant": "t_9", "roles_ref": "u42", "tv": 3 }""",
      'lang': "js",
    },
    {
      'name': "Introspection",
      'body': r"""The alternative to local verification is asking the issuer about the token on every request, which is what token introspection does. The resource server posts the token to the issuer's introspection endpoint, authenticating as itself, and receives a JSON object whose first field is active. When active is true the response may carry scope, client_id, username, exp and token_type; when it is false the token is expired, revoked, malformed or simply unknown to that issuer, and all four must be treated as a refusal without trying to guess which.

Introspection buys immediate revocation and works for opaque tokens that carry no claims at all, which is why high-value APIs and banks use it. It costs a round trip on the request path, so it is normally paired with a short cache, a few seconds, keyed on a hash of the token, and with a rule that refuses rather than allows when the issuer is unreachable. It also keeps the token small and unreadable: an opaque string plus a lookup tells the client nothing about the user.

The mistake this prevents: calling introspection on every request with no cache and no timeout budget. The issuer becomes a hard dependency with the latency of your slowest hop, and its outage becomes an authentication outage across every service that trusted it.""",
      'code': r"""POST /oauth/introspect
Authorization: Basic <resource-server client id and secret>
Content-Type: application/x-www-form-urlencoded

token=8f3c1d9a7b2e4c60a1d5e9f0b3c7a2d4&token_type_hint=access_token

200 OK
{
  "active": true,
  "scope": "orders:read",
  "client_id": "store-web",
  "username": "user_42",
  "token_type": "Bearer",
  "exp": 1767440000
}

# an expired, revoked or foreign token returns exactly this, and nothing else
{ "active": false }

# the request path around it
cache key = sha256(token), ttl 5s
issuer timeout -> refuse the request (fail closed), never allow""",
      'lang': "http",
    },
    {
      'name': "The OIDC id_token, and what it is not",
      'body': r"""An OpenID Connect id_token is a JWT with a narrower job than an access token: it tells the client who just authenticated, and when. It arrives at sign-in from the token endpoint, and its claims are iss, sub, aud, exp, iat, and often nonce, auth_time, acr and amr. Four checks decide whether it can be trusted. The signature must verify against the provider's published keys; iss must be the provider you configured; aud must contain the client_id of the application that asked; and nonce must match the value that client generated for this login. Without the audience and nonce checks, any other application registered with the same provider can produce a token that verifies against the same keys.

The id_token is not an API credential. Sending it to your own APIs is a common and damaging mistake, because those APIs would be checking an audience that names the client rather than themselves, which means a token minted for any client of the provider passes. Use the access token for APIs, use the id_token only inside the client that performed the login, and store its sub as the local user key, since sub is stable for that user at that issuer and the email claim is not.

The mistake this prevents: accepting an id_token that verifies, without checking aud and nonce. The token is genuine, the signature is valid, and the attacker has signed in as a user of a different application on the same identity provider.""",
      'code': r"""// id_token payload from a sign-in at auth.example.com for client store-web
{
  "iss": "https://auth.example.com",
  "sub": "user_42",
  "aud": "store-web",
  "exp": 1767440000,
  "iat": 1767439700,
  "nonce": "n-7f3a91c2",
  "auth_time": 1767439698,
  "amr": ["pwd", "otp"]
}

// the four checks, in order, before any claim is used
const header = decodeHeader(idToken);
const key = jwks[header.kid];
verifySignature(idToken, key, { algorithms: ['RS256'] });
if (payload.iss !== 'https://auth.example.com') throw new Error('bad issuer');
if (![].concat(payload.aud).includes('store-web')) throw new Error('bad audience');
if (payload.nonce !== session.nonce) throw new Error('bad nonce');
if (payload.exp + 60 < nowSeconds()) throw new Error('expired');

// the API never sees this token: it takes the access token, aud = https://api.example.com""",
      'lang': "js",
    },
  ],
  'worked': [
    {
      'title': 'An API that accepted tokens minted for another service',
      'problem': 'Two services share one identity provider. A token issued for the reporting service is accepted by the orders service, so a read-only analytics integration can call order-writing endpoints.',
      'steps': [
        {
          'text': 'Reproduce it: take a token with aud set to the reporting API and send it to the orders API.',
          'code': 'aud: "https://reports.example.com"  ->  orders API returns 200',
          'lang': 'text',
        },
        {
          'text': 'Add an audience check that requires this API in aud, and an issuer check against the exact issuer URL.',
          'code': "if (![].concat(c.aud).includes('https://api.example.com')) throw new Error('bad audience');",
          'lang': 'js',
        },
        {
          'text': 'Add the two cases to the negative test suite so the check cannot be removed silently.',
          'code': 'assert.throws(() => verify(tokenFor("reports")), /bad audience/)',
          'lang': 'js',
        },
        {
          'text': 'Check every service for the same omission, since the provider mints tokens for all of them.',
          'code': 'grep -rn "verify(token" services/ | grep -v "audience"',
          'lang': 'bash',
        },
      ],
      'final': 'A token is only valid for the service it was minted for, the check exists in every service, and the negative tests make a regression visible.',
    },
    {
      'title': 'An algorithm confusion attack that signed its own token',
      'problem': 'A penetration test forges an admin token by switching alg to HS256 and signing with the public key, which the service accepts as an HMAC secret.',
      'steps': [
        {
          'text': 'Confirm the behaviour: decode the header, change alg, and sign with the public key bytes.',
          'code': '{"alg":"HS256"} + HMAC(publicKeyPem, header.payload) -> accepted',
          'lang': 'text',
        },
        {
          'text': 'Stop reading alg from the token. Pin the algorithm per issuer and pass the allowlist to the verifier.',
          'code': "verify(token, key, { algorithms: ['RS256'] })",
          'lang': 'js',
        },
        {
          'text': 'Reject none explicitly and refuse any token whose header disagrees with the pinned algorithm.',
          'code': 'if (header.alg !== "RS256") throw new Error("alg not allowed");',
          'lang': 'js',
        },
        {
          'text': 'Add both forged tokens to the test suite, and add a lint rule or a wrapper so no handler calls the raw verifier.',
          'code': 'verifyRequest() is the only exported entry point',
          'lang': 'js',
        },
      ],
      'final': 'The forged tokens fail, the algorithm is a server decision, and the only way to verify a token is through one wrapper that cannot be configured wrong at a call site.',
    },
    {
      'title': 'A key rotation that logged everyone out',
      'problem': 'The team rotates the signing key, removes the old one from the JWKS immediately, and every active session fails within a minute.',
      'steps': [
        {
          'text': 'Check the failure: tokens are valid but verification reports an unknown kid, because the old key is gone from the set.',
          'code': 'error: no matching key for kid "k2026-11"',
          'lang': 'text',
        },
        {
          'text': 'Restore the old key to the JWKS and confirm verification recovers without any client change.',
          'code': '{"keys":[k2026-11, k2026-12]}',
          'lang': 'json',
        },
        {
          'text': 'Publish the rotation order: add, wait for cache TTL plus clock skew, sign with the new key, then remove the old one after the longest token lifetime.',
          'code': 'add -> wait 1h -> sign new -> wait 15m (max access token) -> remove old',
          'lang': 'text',
        },
        {
          'text': 'Add a metric for unknown-kid verifications and an alert if it rises after a rotation.',
          'code': 'jwt_unknown_kid_total > 0 after rotation -> page',
          'lang': 'text',
        },
      ],
      'final': 'Rotations become uneventful, the overlap window is documented, and an unknown kid is a signal you see before users do.',
    },
    {
      'title': 'A refresh token that could be replayed forever',
      'problem': 'A stolen refresh token keeps working for its full thirty-day life, and there is no way to tell it apart from the legitimate client.',
      'steps': [
        {
          'text': 'Confirm the token is static: refresh twice with the same value and get two valid access tokens.',
          'code': 'POST /auth/refresh with rt=A -> 200 | POST with rt=A again -> 200',
          'lang': 'http',
        },
        {
          'text': 'Rotate on every use: issue a new refresh token, mark the old one used, and bind both to a family id.',
          'code': 'rt=A (used) -> rt=B ; family f_1',
          'lang': 'text',
        },
        {
          'text': 'Detect reuse: presenting a used token revokes the whole family, which logs the attacker and the user out.',
          'code': 'if (token.used) revokeFamily(token.familyId)',
          'lang': 'js',
        },
        {
          'text': 'Shorten the access token lifetime so a leaked one expires quickly, and test the reuse path explicitly.',
          'code': 'access 5m, refresh 30d rotating, reuse -> 401 + family revoked',
          'lang': 'text',
        },
      ],
      'final': 'A stolen refresh token is usable at most once, reuse is detectable, and the damage window for a stolen access token is measured in minutes.',
    },
  ],
  'mistakes': [
    {
      'title': 'Trusting the alg header',
      'wrong': 'Read alg from the token and choose the verification key or algorithm from it',
      'right': 'Pin the algorithm per issuer, reject anything else, and never accept none',
      'why': 'Algorithm confusion lets an attacker sign with the public key as an HMAC secret, or skip verification entirely with none. Catch it by allowing the algorithm list at the verifier, by rejecting a header that disagrees, and by adding both forged tokens to the negative tests.',
    },
    {
      'title': 'Checking the signature and nothing else',
      'wrong': 'verify(token, key) returns true, so the request is authenticated',
      'right': 'Also check iss, aud, exp, nbf, and the presence of sub before trusting any claim',
      'why': 'A valid signature only proves who signed it, not that the token was meant for this service or is still current. A token minted for another audience in the same provider verifies perfectly and must still be refused. Catch it with negative tests per claim.',
    },
    {
      'title': 'A long-lived access token',
      'wrong': 'Issue an access token that lasts seven days because refresh was inconvenient to build',
      'right': 'Minutes-long access tokens with a rotating refresh token, and revocation through the refresh path',
      'why': 'A verified token cannot be un-issued, so its lifetime is the blast radius of a leak. Seven days of admin scope in a stolen token is an incident. Catch it by asserting the exp claim in a test and by reviewing the issuer configuration, not the client.',
    },
    {
      'title': 'Secrets inside the payload',
      'wrong': 'Put an internal API key, a full address, or a password hash in the claims',
      'right': 'Keep claims to identifiers and coarse permissions, and remember the payload is readable by anyone holding the token',
      'why': 'Base64 is not encryption, and tokens end up in logs, browser storage, and crash reports. Catch it by decoding every token shape your system issues during review and asking whether each claim is safe to publish.',
    },
    {
      'title': 'Storing the token in localStorage and calling it done',
      'wrong': 'localStorage.setItem("token", jwt) and an Authorization header added by an interceptor',
      'right': 'Access token in memory, refresh token in an HttpOnly Secure SameSite cookie, with CSRF protection for cookie-based flows',
      'why': 'One XSS bug reads localStorage and exfiltrates every token, and script-readable storage also means a malicious dependency can steal it. Catch it by treating XSS as the primary threat, avoiding third-party scripts on authenticated pages, and adding a CSP that blocks inline script.',
    },
  ],
  'interview': [
    {
      'q': 'What is actually signed in a JWT?',
      'a': 'The signature covers the ASCII string base64url(header) + "." + base64url(payload), using the algorithm in the header and a key. That means the exact encoded bytes are covered, not a re-serialised object, so a verifier must sign and verify the raw segments. The payload itself is not encrypted, so anyone holding the token can read the claims.',
    },
    {
      'q': 'Why is trusting the alg header dangerous?',
      'a': 'Because the token then chooses how it is verified. An attacker can set alg to none and skip verification, or switch from RS256 to HS256 and sign with the public key treated as an HMAC secret. The server must pin the algorithm per issuer, reject any other value, and never accept none.',
    },
    {
      'q': 'Which claims must a resource server check, and what happens if it skips aud?',
      'a': 'iss against the trusted issuer, aud against this service, exp and nbf with a small clock skew, and the presence of sub before using it. Skipping aud means a token minted for a sibling service in the same identity provider is accepted here, which is a privilege escalation between services that share a provider.',
    },
    {
      'q': 'How does key rotation work without breaking verification?',
      'a': 'Publish keys in a JWKS with a kid per key, sign with the current one, and let verifiers cache the set and look up by kid. Rotate by adding the new key, waiting at least the cache TTL plus clock skew, switching signing, and removing the old key only after the longest token lifetime has passed. Removing it immediately invalidates every token signed with it and every cache that still holds the old set.',
    },
    {
      'q': 'Where should a browser keep a token?',
      'a': 'Access token in memory, refresh token in an HttpOnly, Secure, SameSite cookie scoped to the refresh endpoint, with CSRF protection for cookie-based flows. localStorage is readable by any script on the page, so one XSS bug exfiltrates everything. No storage choice survives script execution in your origin, which is why XSS prevention and a strict CSP matter more than the storage decision.',
    },
    {
      'q': 'How do you revoke a JWT?',
      'a': 'You cannot revoke a signed access token that a service verifies locally, so you bound its damage: keep it short-lived, revoke the refresh token, and rotate refresh tokens so reuse is detectable. For actions that must be immediate, such as a password change or a lockout, bump a per-user token version that services compare, which reintroduces one cheap lookup only where it matters.',
    },
    {
      'q': 'A user reports being logged out randomly. Where do you look?',
      'a': 'Check token lifetimes against the client\'s refresh timing, clock skew between the issuer and the verifier, and whether a key rotation removed a key too early. Unknown-kid errors point at rotation; a burst of exp failures points at skew or a refresh loop; a 401 only on one service points at an audience or issuer check that is stricter there.',
    },
    {
      'q': 'Design authentication for a mobile app and five backend services.',
      'a': 'A central identity provider issues short-lived access tokens and rotating refresh tokens. Access tokens carry sub, aud per service, iss, exp, scope, and a token version; services verify locally with cached JWKS keys and pinned algorithms. Refresh tokens live in the platform secure store and rotate on every use with reuse detection. Sensitive actions check the token version, and the gateway enforces coarse scopes while each service enforces its own resource rules.',
    },
    {
      'q': 'What would you put in the token versus look up on every request?',
      'a': 'Put stable identifiers and coarse permissions in the token: subject, tenant, scope, token version. Look up anything that changes quickly or that a stale copy would make dangerous: current role assignments, account status, resource ownership, and fine-grained policy. The token is a claim about the past, and the cost of a lookup is worth paying wherever a wrong answer is expensive.',
    },
    {
      'q': 'How do you test a JWT implementation?',
      'a': 'Negative tests per claim and per attack: tampered payload, wrong key, alg none, algorithm confusion, wrong audience, wrong issuer, expired, future nbf, missing sub, swapped role. Then the operational paths: unknown kid triggers one JWKS refresh and then fails, a JWKS outage does not fall back to unverified tokens, and a rotated-out key stops verifying after the overlap window. Inject a clock so expiry tests do not sleep.',
    },
  ],
  'practice': [
    {
      'task': 'Decode a real JWT by hand, then write a verifier that checks iss, aud, exp, nbf, and the algorithm allowlist.',
      'good': 'The verifier rejects a token minted for another audience, a tampered payload, and alg none, and each rejection has a test with a clear message.',
    },
    {
      'task': 'Implement JWKS lookup with caching, rotation, and an unknown-kid refresh that is rate-limited.',
      'good': 'Rotation completes without a single failed verification, an unknown kid causes exactly one refresh, and a JWKS outage fails closed.',
    },
    {
      'task': 'Build a refresh flow with rotation and reuse detection, then replay a used token.',
      'good': 'The replay revokes the token family, the user is signed out, and the access token lifetime is short enough that the leak window is minutes.',
    },
  ],
  'next': [
    ['RFC 7519: JSON Web Token', 'https://www.rfc-editor.org/rfc/rfc7519.html'],
    ['RFC 8725: JWT Best Current Practices', 'https://www.rfc-editor.org/rfc/rfc8725.html'],
    ['RFC 7517: JSON Web Key', 'https://www.rfc-editor.org/rfc/rfc7517.html'],
    ['OWASP: JSON Web Token cheat sheet', 'https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html'],
    ['jwt.io: introduction', 'https://jwt.io/introduction'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a multi-tenant SaaS product',
    'context': 'This is an illustrative pattern for a B2B product where one identity provider serves a web app, a mobile app, and a public API, not a report about a named company. Tenants share infrastructure, so a claim that names the wrong tenant is a data leak rather than a bug. Every service verifies tokens locally, which is what makes the tenant claim the most load-bearing field in the system.',
    'flow': [
      {
        'step': 'The identity provider issues a short-lived access token with sub, aud per API, tenant, scope, and a token version.',
        'code': '{"sub":"user_42","aud":"https://api.example.com","tenant":"t_9","scope":"orders:write","tv":3}',
        'lang': 'json',
      },
      {
        'step': 'Each service verifies locally: pinned algorithm, key by kid from a cached JWKS, then iss, aud, exp, and nbf.',
        'code': "verify(token, keyFor(kid), { algorithms: ['RS256'] })",
        'lang': 'js',
      },
      {
        'step': 'Every query is scoped by the tenant claim, and the resource check confirms the record belongs to that tenant.',
        'code': 'WHERE tenant_id = $1 AND id = $2',
        'lang': 'sql',
      },
      {
        'step': 'Sensitive actions compare the token version against the user record, so a lockout or password change takes effect immediately.',
        'code': 'if (claims.tv !== user.tokenVersion) throw new Error("stale token")',
        'lang': 'js',
      },
    ],
    'failures': [
      {
        'what': 'A support engineer can read another tenant\'s orders by changing a path id.',
        'why': 'The service checked the scope from the token but queried by the id alone, so the tenant claim was never applied to the query.',
        'fix': 'Scope every query by the tenant claim, test a cross-tenant read as a second tenant, and treat a UI-only rule as no rule at all.',
      },
      {
        'what': 'A deactivated employee keeps working for hours after offboarding.',
        'why': 'Access tokens last eight hours and nothing checks current account status, so a verified token outlives the account.',
        'fix': 'Shorten access tokens to minutes, rotate refresh tokens with reuse detection, and check a token version on sensitive actions so deactivation takes effect immediately.',
      },
      {
        'what': 'One service starts rejecting every token after a routine key rotation.',
        'why': 'That service cached the JWKS for 24 hours and the old key was removed immediately after signing switched.',
        'fix': 'Publish the rotation order with a wait at least as long as the cache TTL, alert on unknown-kid verifications, and refresh on an unknown kid at most once per minute.',
      },
    ],
    'question': 'Who owns the tenant claim, and what stops a service from trusting a tenant value that arrives in a request body instead?',
  },
  {
    'title': 'Sector deployment pattern: a consumer app with third-party sign-in',
    'context': 'This is an illustrative pattern for a consumer product that signs users in with a social provider and also runs its own API, not a report about a named company. The browser holds the session, third-party scripts run on the page, and the mobile app uses the same API. Storage and XSS decide the security of the whole system.',
    'flow': [
      {
        'step': 'The user signs in through the provider, and the app exchanges the authorization code at its own backend rather than in the browser.',
        'code': 'POST /auth/callback { code }  ->  Set-Cookie: rt=...; HttpOnly; Secure; SameSite=Strict',
        'lang': 'http',
      },
      {
        'step': 'The backend verifies the provider token, maps the subject to a local user, and issues its own short-lived access token.',
        'code': '{"sub":"local_42","aud":"https://api.example.com","exp":1767440300,"scope":"profile"}',
        'lang': 'json',
      },
      {
        'step': 'The browser keeps the access token in memory and sends it explicitly; the refresh token stays in the HttpOnly cookie.',
        'code': 'Authorization: Bearer <access token in memory>',
        'lang': 'http',
      },
      {
        'step': 'State-changing requests carry a CSRF token, and a strict CSP blocks inline script so an injected payload cannot read memory.',
        'code': "Content-Security-Policy: script-src 'self' https://trusted.cdn.example",
        'lang': 'http',
      },
    ],
    'failures': [
      {
        'what': 'A marketing script reads a token from localStorage and posts it to an unknown host.',
        'why': 'The access token was stored in localStorage, which any script on the page can read, and a third-party tag was added without review.',
        'fix': 'Move the access token to memory and the refresh token to an HttpOnly cookie, restrict third-party scripts with a CSP, and review every new script tag.',
      },
      {
        'what': 'A state-changing request from another site succeeds.',
        'why': 'The refresh cookie was SameSite=None to make a cross-site flow work, and there was no CSRF token check.',
        'fix': 'Scope the cookie to the refresh path with SameSite=Strict, require a CSRF token bound to the session for state changes, and verify the Origin header as a second check.',
      },
      {
        'what': 'Users are silently logged out after fifteen minutes of use.',
        'why': 'The access token expires in five minutes and the client only refreshes on a 401 from a page load, not from background calls.',
        'fix': 'Refresh proactively before expiry, serialize concurrent refreshes so one rotation is used, and test the flow with the clock advanced past the expiry.',
      },
    ],
    'question': 'Which party owns the user\'s identity in this product, and what happens to a local session when the provider account is deleted?',
  },
]

PROJECTS = [
  {
    'title': 'A verifier with a negative test suite',
    'brief': 'Write a JWT verifier that pins the algorithm, checks iss, aud, exp, and nbf, and passes a suite of forged tokens.',
    'time': 'One weekend',
    'stack': 'Any language with a JOSE library, a local JWKS fixture, a test runner',
    'steps': [
      {
        'text': 'Implement verification with an explicit algorithm allowlist and a key lookup by kid.',
        'code': "verify(token, keyFor(kid), { algorithms: ['RS256'] })",
        'lang': 'js',
      },
      {
        'text': 'Add claim checks: exact issuer, audience contains this API, exp and nbf with skew, sub present.',
        'code': "if (![].concat(c.aud).includes(AUD)) throw new Error('bad audience');",
        'lang': 'js',
      },
      {
        'text': 'Build forged tokens for each attack: tampered payload, wrong key, alg none, wrong aud, expired, future nbf.',
        'code': 'sign({ aud: "https://other" }) -> expect /bad audience/',
        'lang': 'js',
      },
      {
        'text': 'Add a clock injection point so expiry tests do not sleep, and run the suite in CI.',
        'code': 'verify(token, { now: () => fixedTime })',
        'lang': 'js',
      },
    ],
    'done': [
      'Every forged token is rejected with a specific reason.',
      'The algorithm cannot be chosen by the token.',
      'Expiry and not-before are tested without sleeping.',
      'The verifier is the only entry point; no handler calls the library directly.',
    ],
    'learn': 'Most JWT bugs are checks that were never written. You will have the suite that proves yours exist and keeps them.',
  },
  {
    'title': 'JWKS with caching and rotation',
    'brief': 'Fetch keys from a JWKS, cache them, refresh on an unknown kid, and rotate a key without a single failed verification.',
    'time': 'A weekend',
    'stack': 'Any HTTP client and cache, a local issuer you can rotate keys on',
    'steps': [
      {
        'text': 'Fetch the key set, cache by kid with a TTL, and rate-limit refreshes.',
        'code': 'cache.set(kid, key, ttl=3600) | refreshAtMost(once per 60s)',
        'lang': 'python',
      },
      {
        'text': 'Rotate: publish the new key alongside the old, wait past the TTL, then sign with the new kid.',
        'code': 'keys: [k2026-11, k2026-12] -> wait 1h -> sign with k2026-12',
        'lang': 'text',
      },
      {
        'text': 'Remove the old key only after the longest token lifetime, and watch unknown-kid metrics.',
        'code': 'jwt_unknown_kid_total stays at 0',
        'lang': 'text',
      },
      {
        'text': 'Fail closed: if the JWKS fetch fails, reject tokens rather than skipping verification.',
        'code': 'jwks_unavailable -> 503, never unverified',
        'lang': 'text',
      },
    ],
    'done': [
      'Rotation produces no failed verifications for active sessions.',
      'An unknown kid triggers exactly one refresh and then a clean failure.',
      'A JWKS outage fails closed with a 503, not an unverified pass.',
      'The old key is removed only after the documented overlap window.',
    ],
    'learn': 'Key rotation is a cache-coordination problem. You will have the order of operations and the metrics that show it working.',
  },
  {
    'title': 'A refresh flow with reuse detection',
    'brief': 'Build refresh-token rotation with family revocation, and prove that replaying a used token ends the session.',
    'time': 'Two weekends',
    'stack': 'Any backend, a database table for refresh families, a small client',
    'steps': [
      {
        'text': 'Issue refresh tokens bound to a family id and store a hash, never the token itself.',
        'code': 'refresh(id, family_id, token_hash, used_at, revoked_at)',
        'lang': 'sql',
      },
      {
        'text': 'Rotate on every refresh: mark the presented token used and issue a new one in the same transaction.',
        'code': 'UPDATE refresh SET used_at = now() WHERE id = $1 AND used_at IS NULL',
        'lang': 'sql',
      },
      {
        'text': 'On reuse, revoke the whole family and return 401 with a clear error code.',
        'code': 'used_at IS NOT NULL -> revoke family -> 401 refresh_reused',
        'lang': 'text',
      },
      {
        'text': 'Test the replay: refresh with a used token and assert the family is revoked and the new token also fails.',
        'code': 'assert refresh(old).status == 401 and refresh(new).status == 401',
        'lang': 'python',
      },
    ],
    'done': [
      'A refresh token works exactly once.',
      'Reuse revokes the family and signs the user out everywhere.',
      'Only hashes of refresh tokens are stored.',
      'Access tokens are short enough that the leak window is minutes.',
    ],
    'learn': 'Rotation turns a stolen refresh token into a detectable event. You will have the flow and the test that proves the detection works.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Three parts and one signature': {
      'svg': chain([
        {'t': 'Token string', 's': 'header.payload.signature', 'f': 'fails here: someone assumes base64 means encrypted'},
        {'t': 'Header', 's': 'alg, typ, kid', 'f': 'fails here: the verifier trusts alg from the token'},
        {'t': 'Payload', 's': 'iss, sub, aud, exp, scope', 'f': 'fails here: a claim is read before it is validated'},
        {'t': 'Signature check', 's': 'recomputed over the raw segments', 'f': 'fails here: the token is re-encoded before verifying and fails a valid signature'},
        {'t': 'Acceptance', 's': 'algorithm, issuer, audience, time all pass', 'f': 'fails here: the signature is valid but the audience is another service'},
      ]),
      'caption': 'A token is readable by anyone; only the signature is a security control, and only after the claim checks pass.',
      'steps': steps(*(
        ('Token string', 'is three base64url segments joined by dots', 'the exact bytes that were signed', 'assuming base64 is encryption puts secrets in logs and crash reports'),
        ('Header', 'names the algorithm and the key id', 'the algorithm the issuer used', 'a verifier that follows alg from the token lets an attacker choose none or swap to HMAC'),
        ('Payload', 'carries the claims the receiver will act on', 'iss, sub, aud, exp, scope, and private claims', 'reading a claim before validating it is how a tenant id from an unsigned token leaks data'),
        ('Signature check', 'recomputes the signature over header.payload with the issuer key', 'a pass or fail for the exact bytes received', 'parsing and re-encoding before verification changes whitespace and fails valid tokens'),
        ('Acceptance', 'requires the algorithm, issuer, audience, and time window to pass together', 'an authenticated subject with its scopes', 'a valid signature for another audience is still a valid token and still must be refused'),
      )),
    },
    'Expiry, refresh, and revocation': {
      'svg': chain([
        {'t': 'Login', 's': 'access 5m plus refresh 30d', 'f': 'fails here: the access token is issued for a day'},
        {'t': 'API call', 's': 'verified locally, no lookup', 'f': 'fails here: a revoked user still passes until exp'},
        {'t': 'Access expiry', 's': '401 with a refresh hint', 'f': 'fails here: the client cannot tell expiry from a bad token'},
        {'t': 'Refresh', 's': 'rotate: new pair, old marked used', 'f': 'fails here: concurrent refreshes race and one wins'},
        {'t': 'Reuse detection', 's': 'used token revokes the family', 'f': 'fails here: a static refresh token replays forever'},
      ]),
      'caption': 'Short access tokens plus rotating refresh tokens are how a stateless credential is contained.',
      'steps': steps(*(
        ('Login', 'issues a short access token and a long refresh token bound to a family', 'both tokens, one in memory and one in an HttpOnly cookie', 'a long access token cannot be revoked and turns a leak into a long incident'),
        ('API call', 'verifies the access token locally with no database lookup', 'the subject and scopes', 'nothing checks current account status, so a deactivated user keeps working'),
        ('Access expiry', 'returns 401 with a code the client can distinguish from invalid credentials', 'a signal to refresh rather than to sign in', 'a client that cannot tell the two apart sends users to the login page mid-session'),
        ('Refresh', 'rotates: marks the presented token used and issues a new pair', 'a new access token and a new refresh token', 'two parallel refreshes race, and the loser presents an already-used token'),
        ('Reuse detection', 'revokes the whole family when a used token appears again', 'a signed-out session and an alert', 'a static refresh token can be replayed for its whole lifetime with no signal'),
      )),
    },
  },
}

VIDEOS = {
  'Three parts and one signature': {
    'id': 'griCRYOmOqg',
    'title': "What's the Structure of a JSON Web Token?",
    'channel': 'The Cyber Mentors',
    'length': 'explainer',
    'views': '3.7k',
    'why': 'Shows the three parts and decodes a real token. Watch it with jwt.io open so the encoding stops feeling like magic.',
  },
  'Signing, encryption, and the alg header': {
    'id': 'I-vjt5dU7wQ',
    'title': 'JWT Algorithm Confusion: How One Header Field Bypasses Authentication',
    'channel': 'Security Explained',
    'length': 'walkthrough',
    'views': '1',
    'why': 'A focused walkthrough of the confusion attack. Small channel, but the attack is the one that matters most, and RFC 8725 is the normative fix.',
  },
  'Claims, and which ones you must check': {
    'id': 'ZDiS3fbVqh8',
    'title': 'JWT claims explained: registered, public and private',
    'channel': 'Hacker University',
    'length': 'explainer',
    'views': '8.1k',
    'why': 'Separates registered claims from custom ones clearly, which is the distinction that stops people inventing a claim for something standard.',
  },
  'Keys, rotation, and JWKS': {
    'id': '-8qZpEtENyY',
    'title': 'Understanding JOSE: JWS, JWE, JWA, and JWK (The JWT Family)',
    'channel': 'Auth0',
    'length': 'explainer',
    'views': '7.1k',
    'why': 'Untangles the acronyms and explains how keys are published and referenced. The clearest map of the JOSE family available.',
  },
  'Where the token lives in the browser': {
    'id': 'M6N7gEZ-IUQ',
    'title': 'Why LocalStorage is Vulnerable to XSS (and cookies are too)',
    'channel': 'Ben Awad',
    'length': 'explainer',
    'views': '105k',
    'why': 'An honest comparison that does not pretend cookies are safe either. Watch it before deciding that storage choice alone solves XSS.',
  },
  'Expiry, refresh, and revocation': {
    'id': 'f4VwkFjYFEE',
    'title': 'RFC 7009: OAuth 2.0 Token Revocation',
    'channel': 'Musings Of A Marmot',
    'length': 'walkthrough',
    'views': '99',
    'why': 'A walk through the revocation specification, which is the piece most tutorials skip. It explains why refresh-token revocation is the practical lever.',
  },
  'Scopes and roles inside the token': {
    'id': '86kppZwaAS0',
    'title': 'Five things every developer should know about using JSON Web tokens',
    'channel': 'Update Conference',
    'length': 'conference talk',
    'views': '8',
    'why': 'A security engineer listing the mistakes he sees repeatedly, including claims used as authorization. Dated in view count, not in relevance.',
  },
  'Testing a token implementation': {
    'id': 'OMqTF431PyA',
    'title': "The Hacker's Guide to JWT Security",
    'channel': 'Microsoft Developer',
    'length': 'talk',
    'views': '3.5k',
    'why': 'Attacks from an attacker\'s perspective, which is the right source for a negative test list. Turn each attack into a test case.',
  },
}
