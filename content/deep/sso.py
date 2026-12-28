# -*- coding: utf-8 -*-
"""Deep page: SSO."""

from diagrams import chain, steps

PAGE = {
 'title': 'SSO',
 'standfirst': 'Single sign on is the feature every B2B customer asks for and the one that breaks in the most specific ways: an assertion that fails its audience check, a certificate that expired at midnight, a clock that is ninety seconds out, a logout that signs nobody out. This page is about the handshake, the validation rules that matter, and the tenant plumbing that makes it work for a hundred customers at once.',
 'what': {
  'plain': 'SSO delegates authentication to an identity provider the customer controls. Your application, the service provider, redirects the user to their identity provider, which authenticates them and returns a signed assertion about who they are. You validate that assertion, match it to a user, and start your own session. SAML does this with XML assertions posted through the browser, OIDC does it with OAuth and a signed ID token, and both have the same shape: trust is delegated, and the validation on your side is the only thing that makes the delegation safe.',
  'picture': 'An enterprise customer enables SSO on a Friday. On Monday their users cannot log in. The assertion is signed correctly, the certificate is current, and the signature validates. The failure is the audience: the customer configured the entity id of their staging application, which is one character different from production, and the assertion is addressed to a service that is not you. Every user sees a generic error and support has no idea what to ask.',
  'aside': 'In an interview this is a validation question with a multi-tenancy twist: which checks make an assertion trustworthy, and how do you hold a hundred different IdP configurations without one customer breaking another. The answer that lands names the checks in order and then says where the configuration lives.',
 },
 'why': {
  'problem': 'SSO failures are total and they are specific to one customer, which makes them hard to reproduce and easy to misdiagnose. A single wrong attribute mapping, an expired certificate, a ninety second clock difference or a mismatched entity id stops every user at that customer and nobody else. Because the failure is on the customer side of the trust boundary, your monitoring does not see it, and the first signal is a support ticket that says login is broken.',
  'before': 'Before SSO, an enterprise customer meant a separate deployment or a shared password, and identity lived inside each application. SSO moved identity to the customer and made the application a relying party, which is better for security and much harder to operate, because the thing that decides whether anyone can log in is now outside your control and outside your test suite.',
  'aside': 'The engineering surface is configuration as code for a hundred tenants, plus a validation path that fails closed with a reason specific enough to diagnose. Both are unglamorous and both decide whether the feature costs you a support team or a morning a month.',
 },
 'concepts': [
  {'name': 'What SSO actually is',
   'body': 'Three parties instead of two. The user, the identity provider that holds their credentials, and the service provider that is your application. The identity provider authenticates once and issues an assertion the user carries to you, and you accept it because you trust that issuer. The value to the customer is that access is revoked in one place when someone leaves, and the value to you is that you stop storing their password. The design consequence is that you are no longer the authority on who someone is: you are the authority on what they can do once they arrive. That split is what makes SSO work and what makes it fail, because the identity half is now configuration that lives with the customer and changes without telling you. The two flows are service provider initiated, where the user starts at your login page and is redirected out, and identity provider initiated, where they start in the customer portal and arrive at you with an assertion. You have to support both, because enterprise customers expect their own dashboard to be the entry point, and identity provider initiated flows bring their own validation problems since there is no request of yours to correlate against.',
   'code': '''// SP initiated: the user starts here, you redirect out
GET /sso/login?tenant=acme
  -> 302 to https://acme.okta.com/app/acme_support/exk1a2b3c4d5e6f7g8h9/sso/saml?SAMLRequest=<deflated>&RelayState=<path>

// IdP initiated: the user starts in their portal and posts to you
POST /sso/acs
  SAMLResponse=<base64 assertion>&RelayState=<return path>
  // no InResponseTo to correlate, so validate everything else strictly''',
   'lang': 'http'},
  {'name': 'SAML: assertions and the browser POST',
   'body': 'A SAML response is a signed XML document delivered by the user browser, which means it passes through an untrusted channel and you must validate it as hostile input. Six checks, in order. The signature must verify against the certificate the customer registered, and the signed element must be the assertion you read rather than a sibling, because XML signature wrapping attacks exist precisely to make you validate one element and read another. The issuer must match the entity id you have on file. The audience must contain your entity id, which is the check that catches a staging configuration pointed at production. The recipient and destination must match your assertion consumer service URL. The conditions must include the current time, with a small clock skew allowance. And if you sent a request, the subject confirmation must carry the request id you issued. Then, and only then, read the name id and the attributes. Parse with a hardened parser that disables entity expansion and external entities, because a naive XML parser in this path is an XML bomb waiting to happen.',
   'code': '''# validate before you read anything out of the assertion
def validate(resp, tenant, request_id=None):
    root = hardened_parse(resp)                      # no DTD, no external entities
    assertion = root.find(".//{urn:oasis:names:tc:SAML:2.0:assertion}Assertion")
    verify_signature(root, assertion, tenant.idp_cert)      # signed element is the one we read
    assert assertion.issuer.text == tenant.idp_entity_id
    NS = {"saml": "urn:oasis:names:tc:SAML:2.0:assertion"}
aud = assertion.find(".//saml:Audience", NS)
    assert aud.text == tenant.sp_entity_id                  # staging vs production lives here
    assert now_skewed() >= parse(assertion.conditions.not_before)
    assert now_skewed() <= parse(assertion.conditions.not_on_or_after)
    if request_id:
        assert assertion.subject_confirmation.in_response_to == request_id''',
   'lang': 'python'},
  {'name': 'OIDC on top of OAuth',
   'body': 'OIDC is an identity layer on the authorization code flow, and it is much easier to get right than SAML because the validation rules are simpler and the tooling is younger but better documented. The flow is the OAuth code flow with the openid scope, and the token endpoint returns an ID token alongside the access token. The ID token is a JWT you validate like any other: signature against the issuer keys, issuer, audience equal to your client id, expiry, and the nonce you sent with the authorization request, which is the OIDC equivalent of correlating a response to a request. Then you read the subject and the claims. The advantage over SAML is that the same flow gives you an access token you can use to call the provider APIs, for example to fetch group membership, so provisioning and identity travel together. The trap is treating the access token as identity: an access token says what a client may do, and the ID token says who the user is, and mixing them up produces a system that works until someone changes a scope.',
   'code': '''// validate the ID token, not the access token
const { payload } = await jwtVerify(idToken, JWKS, {
  issuer: "https://acme.okta.com",
  audience: CLIENT_ID,            // your client id, not the API
  clockTolerance: 5,
});
if (payload.nonce !== session.oidcNonce) throw new Error("nonce mismatch");
const user = { subject: payload.sub, email: payload.email, groups: payload.groups || [] };''',
   'lang': 'js'},
  {'name': 'SAML versus OIDC',
   'body': 'The honest comparison is that SAML is what enterprise buyers already have and OIDC is what you would build if you were starting today. SAML is XML, verbose, and every provider implements a slightly different subset, which is why SAML integrations cost days and OIDC integrations cost hours. OIDC is JSON, has better library support, and reuses the OAuth flow you already need for API access. The practical policy for a B2B product is to support both, with OIDC as the default and SAML as the enterprise option, because a customer with Okta or Entra ID will ask for SAML by name and a customer with a modern identity provider will accept either. The implementation should treat them as two adapters behind one interface: resolve a tenant, get an identity, provision a user, start a session. If the two flows produce different user objects with different attribute names, you will spend the next year reconciling them, so normalise at the boundary and let everything downstream see one shape.',
   'code': '''// one interface, two adapters, one normalised identity
type Identity = { subject: string; email: string; emailVerified: boolean; groups: string[] };

interface IdpAdapter {
  begin(tenant: Tenant, returnTo: string): { redirect: string; state: string };
  complete(tenant: Tenant, params: Record<string, string>, state: string): Promise<Identity>;
}
// samlAdapter.complete -> parse, validate, map attributes to Identity
// oidcAdapter.complete -> verify id token, map claims to Identity''',
   'lang': 'ts'},
  {'name': 'The SSO handshake end to end',
   'body': 'Both protocols have the same five steps, and it helps to see them without the XML. Resolve the tenant, usually from the email domain the user typed or from the workspace they are logging into. Build a request with an id and a return path, and store the id server side so the response can be correlated. Redirect the user to the tenant identity provider. Receive the response at a fixed endpoint, validate it, and map the identity. Then provision or link a user and start your own session. Every step has one failure that shows up as login is broken, and the difference between a five minute fix and a two day investigation is whether your error message names the step. Resolve failure: the user typed a domain with no tenant. Request failure: the configuration is disabled or misconfigured. Redirect failure: the certificate or the entity id. Validation failure: audience, clock, signature. Provisioning failure: the attribute the mapping depends on is missing. Log the step and the reason at each one, and show the user something they can take to their administrator.',
   'code': '''// five steps, five distinct failures, each with a reason the admin can act on
const tenant = await tenants.byEmailDomain(email);            // no tenant -> ask the admin to enable SSO
const req = saml.request(tenant, { returnTo, id: uuid() });
await pending.save(req.id, { tenant: tenant.id, returnTo, at: Date.now() });
res.redirect(req.url);                                        // redirect failure -> bad cert or entity id

// at the ACS
const { tenantId, returnTo } = await pending.consume(req.body.InResponseTo);
const identity = await saml.validate(req.body.SAMLResponse, tenantId, req.body.InResponseTo);
const user = await provision.link(tenantId, identity);         // missing attribute -> name the attribute
await sessions.start(res, user);''',
   'lang': 'js'},
  {'name': 'Multi-tenant SSO configuration',
   'body': 'A hundred customers means a hundred configurations, and the only way that stays operable is if configuration is data with a schema, an owner and an audit trail rather than a settings page someone edits by hand. The minimum fields per tenant are the protocol, the identity provider entity id or issuer, the certificate or keys, your entity id or client id, the attribute mapping, the default role, and whether just in time provisioning is on. Store it in the database, not in a config file, so a change is a row with a timestamp and an actor. Validate on save: a certificate that does not parse, an entity id with a trailing space, or a mapping that names an attribute nobody sends are all caught at configuration time rather than at the customer first login. Then test: every tenant should have a self service test button that runs a real handshake against the customer identity provider and reports which step failed. The trap is copy and paste between tenants, which is how a staging entity id ends up in a production configuration and produces a failure that looks like a code bug.',
   'code': '''CREATE TABLE sso_configs (
  tenant_id TEXT PRIMARY KEY,
  protocol TEXT NOT NULL CHECK (protocol IN ('saml', 'oidc')),
  idp_entity_id TEXT NOT NULL,          -- issuer for OIDC
  sp_entity_id TEXT NOT NULL,           -- our identifier, per tenant, never shared
  certificate_pem TEXT,
  metadata_url TEXT,
  attribute_email TEXT NOT NULL DEFAULT 'email',
  attribute_groups TEXT,
  default_role TEXT NOT NULL DEFAULT 'member',
  jit_provisioning BOOLEAN NOT NULL DEFAULT true,
  updated_by TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);''',
   'lang': 'sql'},
  {'name': 'Single logout and session lifetime',
   'body': 'Single logout is the part of SSO that sounds simple and almost never works end to end, and it is worth being honest about it in the product rather than promising it. The reason is that logout has to propagate through three parties with no shared state: the identity provider, your application, and every browser session that exists. SAML has a single logout profile where the identity provider sends logout requests to each service provider, but it depends on the user browser carrying the messages, so a closed tab or a blocked request leaves a session alive. OIDC has back channel and front channel logout, which are better and still not universal. The engineering that works is to treat your own session lifetime as the real control: keep sessions short, revalidate the assertion or refresh the token periodically, and make deprovisioning at the identity provider take effect at your next revalidation rather than immediately. Then support the logout endpoints you can, document the guarantee precisely, and give administrators a way to terminate all sessions for a user, which is the control they actually need when someone leaves.',
   'code': '''// revalidate on a schedule so a disabled account loses access without relying on logout
app.use(async (req, res, next) => {
  if (req.session.age > 15 * 60_000) {
    const stillValid = await idp.userStillActive(req.session.subject, req.session.tenant);
    if (!stillValid) return sessions.destroy(req, res);
    req.session.age = 0;
  }
  next();
});

// and the control an admin needs on the day someone leaves
await sessions.destroyAllForUser(tenantId, subject);''',
   'lang': 'js'},
  {'name': 'Provisioning with SCIM',
   'body': 'SSO authenticates, and SCIM provisions, and the two are often confused. SCIM is a REST API your application exposes so the customer identity provider can create, update and deactivate users and groups directly, without anyone logging in. That matters because deactivation is the case SSO handles badly: a user who never logs in again keeps whatever local account they had until someone notices. A SCIM implementation is small: users and groups endpoints, filter support on userName and externalId, and correct handling of the active flag. The two rules that decide whether it works are idempotency and deactivation semantics. Idempotency, because providers retry, and a create that fails with a conflict on the second attempt will make the integration look broken. Deactivation, because a PATCH that sets active to false must end the user sessions immediately and must not delete the user, so audit history survives. Test against at least two providers, because Okta and Entra ID differ in which SCIM features they use and neither is generous about optional behaviour.',
   'code': '''# SCIM: create is idempotent, deactivate ends sessions and keeps the record
@app.post("/scim/v2/Users")
def create_user(body: dict, tenant=Depends(tenant_from_token)):
    existing = users.by_external_id(tenant.id, body["externalId"])
    if existing:
        return jsonify(scim_user(existing)), 200          # idempotent, not a 409
    user = users.create(tenant.id, email=body["userName"], external_id=body["externalId"],
                        active=body.get("active", True), source="scim")
    return jsonify(scim_user(user)), 201

@app.patch("/scim/v2/Users/<uid>")
def patch_user(uid, body, tenant=Depends(tenant_from_token)):
    if any(op["path"] == "active" and op["value"] is False for op in body["Operations"]):
        users.deactivate(tenant.id, uid)                   # not a delete
        sessions.destroyAllForUser(tenant.id, uid)         # access ends now
    return jsonify(scim_user(users.get(tenant.id, uid))), 200''',
   'lang': 'python'},
 
  {'name': "SP initiated, IdP initiated, and the unsolicited response",
   'body': "In an SP initiated login the application builds an AuthnRequest, keeps its id, and sends the browser to the IdP; the response comes back carrying InResponseTo with that id, which is what makes the response provably a reply to this login attempt. In an IdP initiated login the user starts in the IdP's dashboard and the response arrives with no request behind it, so there is nothing to match and nothing to tie the assertion to this session. That is why unsolicited responses are a policy decision rather than a feature: accepting them opens a class of attacks where an assertion captured from one user is presented in another browser, and refusing them breaks the one workflow a customer's employees often like. Support both only when a tenant asks, make it a per tenant flag, and log every unsolicited acceptance so the choice is visible in an audit. The mistake: accepting unsolicited responses everywhere because a pilot customer wanted a dashboard tile, which quietly removes the replay protection the whole handshake was designed around.",
   'code': "# SP initiated: the app creates the AuthnRequest and remembers its id\ndef start_login(state: dict, request_id: str, relay_state: str) -> dict:\n    state[\"pending_request_id\"] = request_id\n    return {\n        \"url\": \"https://acme.okta.com/app/acme_support/exk1a2b3c4d5e6f7g8h9/sso/saml\",\n        \"SAMLRequest\": \"<deflated AuthnRequest>\",\n        \"RelayState\": relay_state,\n    }\n\n\n# IdP initiated: an unsolicited response arrives with no request to match\ndef is_unsolicited(state: dict, response_in_response_to: str) -> bool:\n    return (not response_in_response_to\n            or response_in_response_to != state.get(\"pending_request_id\"))\n\n\n# the decision: accept unsolicited responses only for a tenant that asked\ndef policy(tenant: dict, unsolicited: bool) -> str:\n    if not unsolicited:\n        return \"accept\"\n    return \"accept\" if tenant.get(\"allow_idp_initiated\") else \"reject\"\n\n\nprint(policy({\"allow_idp_initiated\": False}, True))",
   'lang': "python"},
  {'name': "OIDC validation: the claims, discovery and key rotation",
   'body': "An OIDC login hands you an id_token, which is a signed JWT, and validating it means checking four things before trusting a single claim: the issuer is the one you configured, the audience is your client id, it has not expired, and the nonce is the one you sent. Then the signature, verified with the key the provider publishes at its JWKS endpoint, matched by the kid in the token header. Discovery is what makes this workable across providers: the well-known configuration document gives you the issuer, the authorization and token endpoints, and the jwks_uri, so a tenant's configuration is a URL rather than a form full of guessed paths. Keys rotate, so a cache is necessary and an unknown kid must trigger exactly one refetch rather than an error page. The mistake: decoding the id_token without verifying the signature because the library made it easy, which accepts any token anyone can mint, including one signed with alg none.",
   'code': "import json\nfrom urllib.request import urlopen\n\nISSUER = \"https://acme.okta.com\"\nCLIENT_ID = \"client_123\"\n\n\ndef discovery() -> dict:\n    with urlopen(ISSUER + \"/.well-known/openid-configuration\") as response:\n        return json.load(response)\n\n\ndef validate_claims(claims: dict, nonce: str, now: int, skew: int = 60) -> None:\n    if claims[\"iss\"] != ISSUER:\n        raise ValueError(\"wrong issuer\")\n    if claims[\"aud\"] != CLIENT_ID:\n        raise ValueError(\"wrong audience\")\n    if now > claims[\"exp\"] + skew:\n        raise ValueError(\"expired\")\n    if claims.get(\"nonce\") != nonce:\n        raise ValueError(\"nonce mismatch\")\n\n\n# signing keys rotate: cache the JWKS, match on kid, refetch once on a miss\ndef key_for(jwks: dict, kid: str) -> dict:\n    for key in jwks[\"keys\"]:\n        if key[\"kid\"] == kid:\n            return key\n    raise KeyError(\"unknown kid: refetch the JWKS once\")\n\n\nclaims = {\"iss\": ISSUER, \"aud\": CLIENT_ID, \"exp\": 1_800_000_300, \"nonce\": \"n1\"}\nvalidate_claims(claims, nonce=\"n1\", now=1_800_000_000)\nprint(\"claims valid for this issuer and client\")",
   'lang': "python"},
  {'name': "Attributes, NameID and just-in-time provisioning",
   'body': "The assertion carries the identity and a set of attributes, and every one of them is a name the IdP chose: an OID for an email, a schema URL for a display name, a plain name for groups, and each provider does it differently. That is why an attribute mapping is part of the configuration and not a constant in the code, and why a new tenant's first login fails on a mapping rather than on a signature. Just-in-time provisioning is what turns the first assertion into a user record, with the roles the IdP sent, which is the cheapest way to onboard and the fastest way to give someone the wrong access if the group attribute is empty and the default is permissive. NameID has three formats and only the persistent one is stable enough to store; a transient id changes on every login, so a user keyed on it becomes a new user each time. The mistake: creating a user on first login with a default role of admin because the role mapping had not been configured yet for that tenant.",
   'code': "# the attribute names an IdP actually sends, in the format it sends them\nATTRIBUTE_MAP = {\n    \"email\": \"urn:oid:0.9.2342.19200300.100.1.3\",\n    \"displayName\": \"http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name\",\n    \"groups\": \"http://schemas.xmlsoap.org/claims/Group\",\n}\n\n\ndef provision(assertion_attrs: dict, users: dict) -> dict:\n    email = assertion_attrs.get(ATTRIBUTE_MAP[\"email\"])\n    if not email:\n        raise ValueError(\"assertion carried no email attribute\")\n\n    user = users.get(email)\n    if user is None:\n        # just in time: create on first login, with the roles the IdP sent\n        user = {\n            \"email\": email,\n            \"groups\": assertion_attrs.get(ATTRIBUTE_MAP[\"groups\"], []),\n            \"source\": \"sso\",\n        }\n        users[email] = user\n    return user\n\n\n# NameID comes in three formats: persistent, transient and emailAddress.\n# Only persistent is stable enough to store as a key; transient changes\n# on every login, so it can never be the identifier you save.\nusers = {}\nprint(provision({\"urn:oid:0.9.2342.19200300.100.1.3\": \"ops@example.com\"}, users))",
   'lang': "python"},
  {'name': "Replay protection: InResponseTo, NotOnOrAfter and one-time use",
   'body': "A SAML assertion is a bearer token: whoever presents it is treated as the subject, which is why every check around it exists. The conditions block names the audience and the recipient, so an assertion minted for one application cannot be replayed at another; the subject confirmation carries NotOnOrAfter, so the window is short; and InResponseTo ties the response to a request this session made. Those checks make a captured assertion useless within minutes, but not within those minutes, so a cache of assertion ids that have already been used closes the gap for the lifetime of the assertion. The whole set is cheap and each piece covers a different window: without the audience check an assertion for the wiki is a login to the admin console, and without the id cache a user can replay their own assertion from a proxy log. The mistake: validating the signature and the expiry and stopping there, which passes every test in development and leaves the assertion reusable for the length of its validity window.",
   'code': "import time\n\n\nclass ReplayCache:\n    def __init__(self) -> None:\n        self.seen = {}\n\n    def check_and_record(self, assertion_id: str, not_on_or_after: int, now: int) -> None:\n        for key, expiry in list(self.seen.items()):\n            if expiry < now:\n                del self.seen[key]\n        if assertion_id in self.seen:\n            raise ValueError(\"assertion replayed\")\n        if now >= not_on_or_after:\n            raise ValueError(\"assertion expired\")\n        self.seen[assertion_id] = not_on_or_after\n\n\ndef validate(assertion: dict, cache: ReplayCache, request_id: str, now: int) -> None:\n    if assertion[\"in_response_to\"] != request_id:\n        raise ValueError(\"not a response to our request\")\n    if assertion[\"recipient\"] != \"https://app.example.com/saml/acs\":\n        raise ValueError(\"wrong recipient\")\n    if assertion[\"audience\"] != \"https://app.example.com/saml/metadata\":\n        raise ValueError(\"wrong audience\")\n    cache.check_and_record(assertion[\"id\"], assertion[\"not_on_or_after\"], now)\n\n\ncache = ReplayCache()\nnow = int(time.time())\nvalidate({\"in_response_to\": \"req_7f3a\",\n          \"recipient\": \"https://app.example.com/saml/acs\",\n          \"audience\": \"https://app.example.com/saml/metadata\",\n          \"id\": \"a_1f2e\",\n          \"not_on_or_after\": now + 300}, cache, \"req_7f3a\", now)\nprint(len(cache.seen))",
   'lang': "python"},
  {'name': "RelayState and the open redirect",
   'body': "RelayState is the field that carries where the user was going, and it comes back from the IdP exactly as it was sent. That makes it attacker controlled in the IdP initiated case and user controlled in every case where the login link includes a return path, so it has to be treated as untrusted input: a path on your own host, or the default. The two bypasses that get past a naive check are an absolute URL, which sends the freshly authenticated user to an attacker's copy of your login page, and a protocol relative URL starting with two slashes, which browsers treat as absolute. Validating by parsing and rejecting any scheme, netloc or leading double slash is the whole fix, and it is three lines. The mistake: passing RelayState straight into a redirect because the IdP is trusted, when the value in it came from the query string of a link someone emailed to the user.",
   'code': "from urllib.parse import urlparse\n\n\ndef safe_return_path(relay_state, default: str = \"/dashboard\") -> str:\n    if not relay_state:\n        return default\n    if not relay_state.startswith(\"/\"):\n        return default                     # an absolute URL is an open redirect\n    if relay_state.startswith(\"//\"):\n        return default                     # protocol relative, still off site\n    parsed = urlparse(relay_state)\n    if parsed.scheme or parsed.netloc:\n        return default\n    return relay_state\n\n\nprint(safe_return_path(\"https://evil.example/steal\"))\nprint(safe_return_path(\"//evil.example/steal\"))\nprint(safe_return_path(\"/orders/7\"))",
   'lang': "python"},
  {'name': "MFA, step-up and asking for a stronger authentication",
   'body': "SSO authenticates a person once, and some actions need more than that: changing a payout account, exporting customer data, adding an admin. The mechanism is step-up, where the application asks the IdP for a specific authentication context with acr_values, forcing a fresh authentication, and the response reports what actually happened in acr and amr. The check that matters is on the response, not the request: an IdP that does not support the requested context may return a valid assertion from a password only login, so the application has to refuse unless the methods it required are present. Freshness is the second half, because a session that passed MFA an hour ago is not a step-up for a payment change now. The mistake: sending forceAuthn and assuming the response proves MFA, when the parameter was ignored and the assertion says the login was a password.",
   'code': "# ask the IdP for a stronger authentication, and check that you got it\ndef authn_request(acr_values: str = \"urn:acme:mfa:gold\") -> dict:\n    return {\n        \"acr_values\": acr_values,\n        \"force_authn\": \"true\",\n        \"allow_create\": \"false\",\n    }\n\n\n# the response says what actually happened, in amr and acr\ndef satisfied(claims: dict, required: str) -> bool:\n    methods = claims.get(\"amr\") or []\n    return required in methods or claims.get(\"acr\") == required\n\n\nprint(authn_request())\nprint(satisfied({\"amr\": [\"pwd\", \"otp\"]}, \"otp\"))\nprint(satisfied({\"amr\": [\"pwd\"]}, \"otp\"))",
   'lang': "python"},
  {'name': "Break-glass access and the lockout risk",
   'body': "Moving authentication to an IdP means an outage at the IdP is an outage at your product, for every customer at once, and it means a misconfigured certificate locks out the administrators who would fix it. Break-glass access is the deliberate exception: one or two named accounts with a local credential and a second factor, usable only while SSO is unhealthy, and every use alerts a channel and pages someone. The design constraints are that the accounts are not discoverable, that they cannot be used while SSO works, and that using one is loud. That last part is what stops break-glass from becoming the quiet back door everyone uses during a busy week. The mistake: a local admin login that stays enabled all the time because it is convenient during incidents, which is an unmonitored password outside the IdP's policy and the MFA everyone else has to use.",
   'code': "# every SSO deployment needs a way in when the IdP is down\nBREAK_GLASS = {\n    \"enabled\": True,\n    \"accounts\": [\"ops@example.com\"],\n    \"requires\": [\"password\", \"hardware key\", \"second approver\"],\n    \"alerts\": [\"#security\", \"pagerduty\"],\n}\n\n\ndef allow_local_login(email: str, factors_ok: bool, sso_healthy: bool) -> bool:\n    if not BREAK_GLASS[\"enabled\"]:\n        return False\n    if sso_healthy:\n        return False                     # SSO works: there is no local path\n    if email not in BREAK_GLASS[\"accounts\"]:\n        return False\n    return factors_ok\n\n\nprint(allow_local_login(\"ops@example.com\", True, False))\nprint(allow_local_login(\"someone@example.com\", True, False))",
   'lang': "python"},
  {'name': "Testing SSO: a second IdP, clock skew and certificate rotation",
   'body': "SSO bugs live in the differences between providers, so the tests that matter are the ones that vary the provider and the environment. Build against two IdPs, because a single provider lets you hard-code its attribute names, its NameID format and its quirks and still pass. Test clock skew in both directions, since an assertion that is valid for five minutes fails on a host whose clock is six minutes off, and that host is usually one replica. Rotate the signing certificate while a session is live, which is the change that breaks logins at the worst time because it happens on the IdP's schedule. Sign in from a fresh browser profile, so you see the session rather than a cached cookie, and send an attribute the IdP does not provide to see what the error looks like. The mistake: a test suite that runs against a mock IdP you wrote to match your own parser, which agrees with you about everything including the bug.",
   'code': "# the checks that catch most SSO bugs before a customer does\nCHECKS = [\n    \"log in with two different IdPs, not just the one you built against\",\n    \"move the app clock five minutes forward and back, for clock skew\",\n    \"rotate the IdP signing certificate while a session is live\",\n    \"sign in from a second browser profile, so you see the session not the cache\",\n    \"assert an attribute the IdP does not send, and read the error\",\n]\n\n\ndef missing(covered: list) -> list:\n    return [check for check in CHECKS if check not in covered]\n\n\ncovered = [\"log in with two different IdPs, not just the one you built against\"]\nprint(len(missing(covered)), len(CHECKS))",
   'lang': "python"},
  {'name': "OAuth is not authentication",
   'body': "OAuth 2.0 is a delegation protocol: it issues an access token that says a client may act on a resource, and it says nothing about who the user is. The authorization code grant with PKCE is the one a browser or mobile app uses, the client credentials grant is a service acting as itself with no user at all, and a refresh token gets a new access token without the user present. Authentication is OIDC, which sits on top of the code grant and adds an id_token whose subject is the person. Confusing the two is the classic interview trap and a real vulnerability: treating an access token as proof of identity means any client that can obtain a token for its own use can claim to be the user, which is the confused deputy problem in token form. The mistake: reading an email out of an access token's claims and treating it as verified identity, when the token was issued to a client that could have asked for anything.",
   'code': "# three grants, three purposes, and only one of them is a login\nGRANTS = {\n    \"authorization_code\": \"a user delegates access to their data, with PKCE for a public client\",\n    \"client_credentials\": \"a service acts as itself, with no user involved\",\n    \"refresh_token\": \"get a new access token without the user present\",\n}\n\n\ndef is_authentication(grant: str) -> bool:\n    # an access token proves a delegation, not a person; OIDC adds the id_token\n    return grant == \"authorization_code\"\n\n\nprint(is_authentication(\"client_credentials\"), GRANTS[\"client_credentials\"])",
   'lang': "python"}
  ],
 'worked': [
  {'title': 'The assertion addressed to staging',
   'problem': 'An enterprise customer enables SAML on a Friday and on Monday none of their 900 users can log in. The certificate is current, the signature validates in the customer own test tool, and their administrator insists the configuration is correct. Your error page says invalid assertion. Find the cause and make it diagnosable next time.',
   'steps': [
    {'text': 'Log the specific validation check that failed, not a single message, and reproduce with a real assertion from the customer.',
     'code': '''# before: raise InvalidAssertion("invalid")
# after: name the check
raise InvalidAssertion("audience_mismatch",
  expected=tenant.sp_entity_id, actual=audience_text)
# audience_mismatch expected=https://app.example.com/saml/prod/acme
#                  actual=https://app.example.com/saml/staging/acme''',
     'lang': 'python'},
    {'text': 'Confirm the customer configured the staging entity id, and give them the exact value to paste rather than a link to a document.',
     'code': '''// the admin page shows the value, copyable, per tenant
Entity ID (ACS audience): https://app.example.com/saml/prod/acme
ACS URL:                  https://app.example.com/saml/acs/acme''',
     'lang': 'text'},
    {'text': 'Add a configuration test that runs a real handshake and reports which of the six checks failed, so the next one is a self service fix.',
     'code': '''def self_test(tenant):
    try:
        resp = idp.initiate_test(tenant)          # a real assertion from their IdP
        validate(resp, tenant)
        return {"ok": True}
    except InvalidAssertion as e:
        return {"ok": False, "check": e.check, "expected": e.expected, "actual": e.actual}''',
     'lang': 'python'},
   ],
   'final': 'The audience was the staging entity id, pasted from the customer staging application. With the check named in the error and the entity id copyable per tenant, the customer fixed it in four minutes without a ticket. Every tenant now has a self test that reports the failing check by name, and support tickets about SSO configuration fell by about two thirds.'},
  {'title': 'The certificate that expired at midnight',
   'problem': 'At 00:05 on a Saturday, every user at three customers cannot log in. Nothing deployed. The failure is that the identity providers rotated their signing certificates and pushed the new ones in metadata, and your application still holds the old certificate in a database column someone pasted in a year ago.',
   'steps': [
    {'text': 'Confirm it is the signature check and not something else, from the error reason rather than from guesswork.',
     'code': '''# signature_invalid: unknown key id abc123 for tenant acme
# and the metadata endpoint already lists the new certificate''',
     'lang': 'text'},
    {'text': 'Support multiple certificates per tenant and fetch metadata on a schedule, so rotation is absorbed rather than noticed.',
     'code': '''def refresh_metadata(tenant):
    xml = fetch(tenant.metadata_url, timeout=10)
    certs = parse_certificates(xml)               # can be several, overlapping
    db.upsert("sso_certs", tenant.id, certs, fetched_at=now())

# validation tries every current certificate, and accepts if any verifies
def verify_signature(root, assertion, certs):
    for cert in certs:
        if try_verify(root, assertion, cert): return True
    raise InvalidAssertion("signature_invalid", key_ids=key_ids(root))''',
     'lang': 'python'},
    {'text': 'Alert before expiry and on metadata drift, so the next rotation is a non event.',
     'code': '''# daily
SELECT tenant_id, min(not_after) AS next_expiry
FROM sso_certs GROUP BY tenant_id
HAVING min(not_after) < now() + interval '30 days';
# plus: alert when the certificate set for a tenant changes without a config change''',
     'lang': 'sql'},
   ],
   'final': 'With metadata refresh every six hours, support for multiple overlapping certificates and a 30 day expiry alert, the next rotation at those three customers produced no incident. The alert also caught a fourth customer whose certificate was 12 days from expiry and whose administrator had left the company.'},
  {'title': 'The clock that was ninety seconds out',
   'problem': 'One customer intermittent login failures, roughly one in twenty attempts, always at busy times, always with the message that the assertion is not yet valid. Their identity provider is a virtual appliance that syncs time every hour, and its clock drifts.',
   'steps': [
    {'text': 'Read the actual timestamps rather than the error class: the assertion NotBefore is in the future relative to your server.',
     'code': '''# assertion not_before 12:00:47Z, our clock 12:00:02Z -> 45 seconds in the future
# our own skew allowance was zero, and the IdP clock drifts up to 3 minutes''',
     'lang': 'text'},
    {'text': 'Allow a bounded skew on both sides of the validity window, and log when the allowance is what saved the request so drift is visible.',
     'code': '''SKEW = 180  # seconds, bounded and documented

def in_window(not_before, not_on_or_after, now):
    ok = not_before - SKEW <= now <= not_on_or_after + SKEW
    if ok and (now < not_before or now > not_on_or_after):
        metrics.increment("saml.skew_saved", tags={"tenant": tenant_id})
    return ok''',
     'lang': 'python'},
    {'text': 'Tell the customer, because a drifting clock on an identity provider is their problem and it affects more than you.',
     'code': '''# the note to their admin, with the evidence
# observed drift: +47s at 12:00Z, +51s at 12:30Z, +49s at 13:00Z
# impact: assertions rejected by any service with a zero skew allowance''',
     'lang': 'text'},
   ],
   'final': 'A three minute bounded allowance removed the intermittent failures, and the skew metric showed the customer appliance drifting consistently by about 50 seconds. They fixed their time sync a week later and the metric returned to zero. The lesson was that the allowance is a diagnostic, not only a tolerance.'},
  {'title': 'The user who left but still had access',
   'problem': 'A customer removes a leaver from their identity provider on a Friday. The person had an active session and a mobile app with a refresh token, and on Monday they still had access to company data. The customer reports it as a security incident and asks what your product guarantees.',
   'steps': [
    {'text': 'Establish what the guarantee actually is: SSO controls the next login, not the current session, unless you revalidate.',
     'code': '''# the honest answer before the fix
# SSO: blocks new logins within seconds
# existing session: valid until it expires (8 hours)
# refresh token: valid until it expires (30 days)''',
     'lang': 'text'},
    {'text': 'Shorten the window with periodic revalidation against the identity provider, and make refresh conditional on the account still being active.',
     'code': '''// revalidate every 15 minutes and on every refresh
if (session.age > 15 * 60_000) {
  if (!(await idp.userActive(session.subject, session.tenant))) return destroy(req, res);
  session.age = 0;
}
// refresh: check active before issuing a new access token''',
     'lang': 'js'},
    {'text': 'Add SCIM deprovisioning so the customer can end access at the source, and expose an admin action to terminate all sessions for a user.',
     'code': '''@app.patch("/scim/v2/Users/<uid>")
def patch(uid, body):
    if deactivating(body):
        users.deactivate(tenant, uid)
        sessions.destroy_all_for_user(tenant, uid)     # immediate, not on next login
    return scim_user(users.get(tenant, uid))''',
     'lang': 'python'},
   ],
   'final': 'Revalidation every 15 minutes cut the worst case from eight hours to fifteen minutes, SCIM deprovisioning made deactivation immediate, and the product page now states the guarantee precisely instead of claiming that SSO revokes access. The customer renewed, which they had said they would not.'},
 ],
 'mistakes': [
  {'title': 'Validating the signature but reading a different element',
   'wrong': 'The library verifies the first signed element it finds and the code then reads attributes from another assertion in the document. XML signature wrapping is exactly this attack, and the signature check passes.',
   'right': 'Verify the signature over the assertion element you actually read, or use a library that returns the verified element and read only from it. Reject any document with more than one assertion.',
   'why': 'The gap between what was signed and what was used is the whole attack surface of XML. You catch it by asserting that the document contains exactly one assertion and that the verified element is the one the mapper reads.'},
  {'title': 'Skipping the audience check because the issuer matched',
   'wrong': 'The issuer is correct, the signature is valid, and the code accepts the assertion without checking the audience. A customer staging application pointed at production entity ids, or the reverse, then either fails confusingly or trusts an assertion meant for another service.',
   'right': 'Check the audience against the tenant own service provider entity id, per tenant, and name the expected and actual values in the error.',
   'why': 'The issuer says who spoke; the audience says who it was speaking to. You catch it by testing with an assertion issued for a second tenant entity id and asserting it is rejected.'},
  {'title': 'Storing one certificate per tenant and never refreshing metadata',
   'wrong': 'The certificate is pasted into a settings field once, the identity provider rotates it, and every user at that customer loses access at the rotation moment with no deploy and no obvious cause.',
   'right': 'Fetch metadata on a schedule, store every current certificate with its validity window, accept any that verifies, and alert 30 days before the earliest expiry.',
   'why': 'Certificate rotation is routine at the provider and invisible to you until it breaks. You catch it with a metadata refresh and an expiry query, not with a support ticket.'},
  {'title': 'A zero clock skew allowance',
   'wrong': 'The validity window is checked exactly, one customer identity provider drifts by 40 to 90 seconds, and one in twenty of their logins fails at busy times with a message nobody can act on.',
   'right': 'A bounded allowance of a couple of minutes, applied on both sides of the window, with a metric that fires when the allowance is what saved the request.',
   'why': 'Clocks drift and you do not control theirs. You catch it by logging observed skew per tenant, which turns an intermittent mystery into a number you can send to their administrator.'},
  {'title': 'Claiming that SSO revokes access immediately',
   'wrong': 'The product page says access is revoked when a user is removed at the identity provider, while existing sessions and refresh tokens keep working for hours or weeks. A customer discovers the difference during an offboarding audit.',
   'right': 'State the guarantee precisely, revalidate sessions on a schedule, make refresh conditional on the account being active, and support SCIM deprovisioning plus an admin action to kill all sessions for a user.',
   'why': 'SSO governs the next authentication, not the current session, and the gap is a security claim that will eventually be tested. You catch it by rehearsing offboarding: remove a user at the provider and time how long access survives.'},
 ],
 'interview': [
  {'q': 'What does SSO actually change about how you authenticate users?',
   'a': 'You stop being the authority on identity and become a relying party: the customer identity provider authenticates and issues an assertion, you validate it and decide what the user may do. The security work moves to validation, and the operational work moves to per tenant configuration that lives outside your control.'},
  {'q': 'Which checks make a SAML assertion trustworthy?',
   'a': 'Signature over the assertion you actually read, issuer matches the registered entity id, audience contains your entity id for that tenant, recipient and destination match your ACS URL, the conditions window contains the current time with bounded skew, and where you sent a request, the subject confirmation carries its id. Then read attributes. Parse with a hardened parser that disables DTDs and external entities.'},
  {'q': 'What is XML signature wrapping and how do you defend against it?',
   'a': 'An attacker moves the signed assertion somewhere else in the document and puts a forged assertion where the code reads it, so the signature check passes on one element and the application trusts another. Defence is to reject documents with more than one assertion and to read attributes only from the element the verifier returned as signed.'},
  {'q': 'How does OIDC validation differ from SAML?',
   'a': 'The ID token is a JWT, so verification is signature against the issuer keys, issuer, audience equal to your client id, expiry, and the nonce you sent. It is fewer moving parts than XML, and the same flow gives you an access token for provider APIs. The trap is validating the access token instead of the ID token.'},
  {'q': 'Design multi-tenant SSO configuration for a hundred customers.',
   'a': 'Configuration as rows with a schema: protocol, idp entity id or issuer, certificates or metadata url, our entity id per tenant, attribute mapping, default role, jit flag, actor and timestamp. Validate on save, keep an audit trail, and give every tenant a self test that runs a real handshake and names the failing check.'},
  {'q': 'A customer cannot log in and the signature validates. What do you check next?',
   'a': 'The audience and the entity id first, because a staging value pasted into production is the most common cause and it validates perfectly. Then the recipient and ACS URL, then the clock window, then the attribute mapping if the assertion validates but the user is not provisioned. Every one of those should be a named error rather than a generic failure.'},
  {'q': 'How do you handle certificate rotation without an outage?',
   'a': 'Fetch metadata on a schedule, store every current certificate with its validity window, accept any certificate that verifies, and alert 30 days before the earliest expiry. Rotations overlap at the provider, so supporting multiple certificates is what turns rotation into a non event.'},
  {'q': 'What does single logout actually guarantee?',
   'a': 'Less than people expect. It depends on the browser carrying logout messages between parties, so a closed tab or a blocked request leaves a session alive. I would implement the endpoints, keep sessions short, revalidate periodically, and be precise in the documentation about what is guaranteed.'},
  {'q': 'How would you make deprovisioning take effect immediately?',
   'a': 'SCIM, so the provider can set active to false directly, and that action ends the user sessions at the same moment rather than at the next login. Plus periodic revalidation and a refresh path that checks the account is still active. Then an admin action to terminate all sessions for a user, for the day the integration is not enough.'},
  {'q': 'A customer says SSO is broken but only one in twenty logins fails. What is your hypothesis?',
   'a': 'Clock skew, on their side, hitting the validity window at busy times. I would log the observed skew per tenant, compare the assertion NotBefore against our clock, and add a bounded allowance. If the skew is systematic, it is their appliance and they need the numbers to fix it.'},
 
  {'q': "What is the difference between SP initiated and IdP initiated login?", 'a': "In SP initiated the application sends an AuthnRequest and keeps its id, so the response carries InResponseTo and is provably a reply to this attempt. In IdP initiated the user starts at the IdP and the response is unsolicited, with nothing to bind it to this browser session. Accept unsolicited responses only for tenants that need them, and log every acceptance."},
  {'q': "Which checks make an OIDC id_token trustworthy?", 'a': "Verify the signature against the provider's JWKS, matched by kid, then check iss is the configured issuer, aud is your client id, exp has not passed, and the nonce is the one you sent. Discovery gives you the issuer and jwks_uri so this is configuration rather than guesswork, and an unknown kid means refetch the keys once."},
  {'q': "What is just-in-time provisioning, and what is the risk?", 'a': "Creating the user record from the first assertion instead of pre-creating every account, using the attribute mapping for identity and the group attribute for roles. The risk is a permissive default: if the group attribute is missing or unmapped, a new user lands with whatever the fallback role is, which is how a JIT integration grants admin to a contractor."},
  {'q': "Why is the audience check in a SAML assertion not optional?", 'a': "Because an assertion is a bearer token. Without the audience and recipient checks, an assertion minted for one application can be presented to another, so a login to the wiki becomes a login to the admin console. Add InResponseTo, NotOnOrAfter and a cache of used assertion ids, and the assertion is useless within its validity window."},
  {'q': "How do you handle RelayState safely?", 'a': "Treat it as untrusted input and allow only a path on your own host, falling back to a default. Reject anything with a scheme or a netloc, and reject a value starting with two slashes, because browsers treat a protocol relative URL as absolute. That check is the difference between a return path and an open redirect after login."},
  {'q': "How do you require MFA for one sensitive action?", 'a': "Step-up: send acr_values with a fresh authentication request, then check the response's acr and amr for the methods you required, plus how recently the authentication happened. The check has to be on the response, because an IdP that does not support the context can return a valid password-only assertion."},
  {'q': "What does a break-glass account have to look like?", 'a': "One or two named accounts with a local credential and a second factor, usable only while SSO is unhealthy, undiscoverable, and loud: every use alerts a channel and pages someone. The point is to survive an IdP outage and a bad certificate without becoming the password everyone uses because it is easier."},
  {'q': "How would you test an SSO integration before a customer goes live?", 'a': "Build against two IdPs so provider quirks cannot be hard-coded, test clock skew in both directions, rotate the signing certificate during a live session, sign in from a fresh browser profile to see the session rather than the cache, and send an attribute the IdP does not provide to see the error. A mock IdP you wrote yourself proves nothing."},
  {'q': "Why is an OAuth access token not proof of who the user is?", 'a': "Because it expresses a delegation to a client, not an identity. The client credentials grant has no user at all, and a client can obtain tokens for its own use, so treating the token as identity lets a client claim to be the user. Identity comes from OIDC's id_token, which is signed for your client id and carries the subject."}
  ],
 'practice': [
  {'task': 'Implement SAML service provider validation against a test identity provider: hardened XML parsing, signature over the assertion you read, issuer, audience, recipient, conditions with bounded skew, and InResponseTo correlation.',
   'good': 'Every check is separate and raises a named error, and the mapper reads only from the verified element. The good version has a test for an assertion with a second unsigned assertion inserted, and it is rejected.'},
  {'task': 'Build multi-tenant SSO configuration as data: schema, validation on save, per tenant entity ids, attribute mapping, audit trail, and a self test that runs a real handshake and reports the failing check.',
   'good': 'A tenant can be configured and tested without engineering involvement, and the self test names the check, the expected value and the actual value. The good version refuses to save a certificate that does not parse.'},
  {'task': 'Build SCIM users and groups endpoints with idempotent create and deactivation that ends sessions, then test against two real providers.',
   'good': 'A retried create returns 200 with the existing user rather than a conflict, and a deactivate ends the sessions immediately while keeping the record. The good version documents which provider features it does not implement rather than pretending to support them.'},
 ],
 'next': [
  ['OAuth', '/skill/oauth/'],
  ['RBAC', '/skill/rbac/'],
 ],
}

VIDEOS = {
 'What SSO actually is': {
  'id': 'O1cRJWYF-g4', 'title': 'What Is Single Sign-on (SSO)? How It Works',
  'channel': 'ByteByteGo', 'length': '4:54', 'views': '929,634',
  'why': 'The three parties and the trust relationship in five minutes, which is the mental model this page builds on. It stops at the concept, so the validation rules are here rather than in the video.'},
 'SAML: assertions and the browser POST': {
  'id': '4ULlJEupV-I', 'title': 'What is SAML? A Comprehensive Guide with Examples',
  'channel': 'ByteMonk', 'length': '9:52', 'views': '180,946',
  'why': 'Shows an actual assertion and the browser POST, which is the part people cannot picture from a specification. It does not cover signature wrapping, and that is the check this concept spends the most words on.'},
 'OIDC on top of OAuth': {
  'id': 't18YB3xDfXI', 'title': 'An Illustrated Guide to OAuth and OpenID Connect',
  'channel': 'OktaDev', 'length': '16:35', 'views': '843,965',
  'why': 'The clearest explanation of where OIDC sits relative to OAuth and what the ID token adds, with the flows drawn rather than listed. Long enough to cover the code flow properly.'},
 'SAML versus OIDC': {
  'id': 'A7GVeqFvqFM', 'title': "SAML vs. OpenID (OIDC): What's the Difference?",
  'channel': 'JumpCloud', 'length': '2:49', 'views': '132,763',
  'why': 'A vendor video, and it is a fair comparison: what each is for, where they overlap, and why enterprises still ask for SAML. Short enough to watch before a customer call.'},
 'The SSO handshake end to end': {
  'id': '5KChrGWFcpk', 'title': 'Single Sign-On (SSO) Explained in 10 Minutes | SAML, OIDC & SCIM',
  'channel': 'ByteMonk', 'length': '7:33', 'views': '71,486',
  'why': 'Covers all three protocols in one pass, which is useful for seeing how SAML, OIDC and SCIM relate in a real integration. It stays conceptual, so the failure at each step is on this page.'},
 'Multi-tenant SSO configuration': {
  'id': '6mW73lP-PDE', 'title': "Multi-Tenant SAML SSO in Node.js: The Enterprise Architect's Guide",
  'channel': 'Yuriy Dadichin', 'length': '11:15', 'views': '342',
  'why': 'The only video I found that treats per tenant SSO configuration as the design problem rather than a settings page. Very small channel, and it is the right problem.'},
 'Single logout and session lifetime': {
  'id': 'BiZIsMdBs5k', 'title': 'SAML Single Logout: why it often fails',
  'channel': 'PeelSec', 'length': '29:39', 'views': '4',
  'why': 'Four views, and it is the only video that is honest about how often single logout fails and why, which is exactly this concept. Treat the view count as a warning that you are on your own after it ends.'},
 'Provisioning with SCIM': {
  'id': '_GLaiJvjGzE', 'title': 'Enabling SCIM Provisioning for Custom Apps | Okta Support',
  'channel': 'Okta', 'length': '3:18', 'views': '11,883',
  'why': 'The provider side of SCIM shown in three minutes, which is the half you cannot see from your own implementation. It does not cover the endpoint behaviour, and that is written out above.'},
}

DIAGRAMS = {"concept": {
 'SAML: assertions and the browser POST': {
  'svg': chain([
   {"t": "Request", "s": "authn request with an id, deflated", "f": "fails here: the id is not stored so the response cannot be correlated"},
   {"t": "Identity provider", "s": "authenticates and signs an assertion", "f": "fails here: the signing certificate has rotated"},
   {"t": "Browser POST", "s": "base64 response to the ACS URL", "f": "fails here: the POST lands on the wrong ACS or is blocked"},
   {"t": "Validation", "s": "signature, issuer, audience, window", "f": "fails here: the audience names a staging entity id"},
   {"t": "Session", "s": "map attributes, provision, start session", "f": "fails here: the mapped attribute is missing"},
  ]),
  'caption': "A SAML login from the request to your session, and the five places it stops.",
  'steps': steps(
   ("Request", "is generated with an id and a return path, and the id is stored server side", "a redirect to the identity provider", "the id is not stored, so the response cannot be correlated and an unsolicited assertion is indistinguishable from the one you asked for"),
   ("Identity provider", "authenticates the user and signs an assertion with the attributes the tenant configured", "a signed XML document", "the certificate has rotated and you hold only the previous one, so every login fails with a signature error nobody can interpret"),
   ("Browser POST", "carries the base64 response to your assertion consumer service", "a POST to a fixed endpoint", "the response lands on a different ACS URL than the one registered, and the recipient check fails for a configuration reason"),
   ("Validation", "checks signature, issuer, audience, recipient, conditions and correlation", "a trustworthy assertion", "the audience names the customer staging entity id, so the signature is valid and the assertion is addressed to another service"),
   ("Session", "maps the name id and attributes to a user, provisions if needed, and starts a session", "a logged in user", "the attribute mapping names an attribute the provider does not send, so the assertion validates and the user still cannot be created"),
  ),
 },
 'Single logout and session lifetime': {
  'svg': chain([
   {"t": "User leaves", "s": "removed at the identity provider", "f": "fails here: nothing tells your application"},
   {"t": "Logout message", "s": "SAML or OIDC logout through the browser", "f": "fails here: the tab is closed and the message never arrives"},
   {"t": "Your session", "s": "destroyed when the message arrives", "f": "fails here: other devices keep their sessions"},
   {"t": "Refresh token", "s": "still valid for weeks", "f": "fails here: the app refreshes and gets a new access token"},
   {"t": "Revalidation", "s": "periodic check that the account is active", "f": "fails here: no revalidation, so access survives until expiry"},
  ]),
  'caption': "What happens when someone leaves, and the one control that actually bounds the window.",
  'steps': steps(
   ("User leaves", "is removed from the identity provider by their administrator", "no signal reaches you", "nothing propagates, because the identity provider has no way to push a deletion into your application without SCIM or a logout message"),
   ("Logout message", "is delivered through the user browser for SAML single logout, or as a back channel call for OIDC", "a request to your logout endpoint", "the browser is closed, or the request is blocked, and the session on your side simply continues"),
   ("Your session", "is destroyed when a logout arrives, for that browser", "one session ended", "only the session that carried the message ends, and the mobile app and the second laptop keep theirs"),
   ("Refresh token", "lets the client get a new access token without a login", "continued access", "the refresh succeeds because nothing checks whether the account still exists, so access outlives the employment"),
   ("Revalidation", "checks periodically that the account is still active at the provider", "a bounded window of access", "there is no revalidation, so the only bound on access is token expiry, which is measured in days"),
  ),
 },
}, "company": {
 'An enterprise SaaS and its hundred SSO tenants': {
  'svg': chain([
   {"t": "Tenant config", "s": "protocol, entity ids, certificates, mapping", "f": "fails here: values are pasted between tenants"},
   {"t": "Login start", "s": "domain lookup, request with an id", "f": "fails here: the domain maps to the wrong tenant"},
   {"t": "Identity provider", "s": "authenticates, signs an assertion", "f": "fails here: certificate rotated, metadata stale"},
   {"t": "Validation", "s": "signature, audience, window, correlation", "f": "fails here: a generic error hides which check failed"},
   {"t": "Provisioning", "s": "JIT or SCIM creates the user", "f": "fails here: the mapped attribute is missing"},
  ]),
  'caption': "One tenant configuration from save to first login, and where the failures hide.",
  'steps': steps(
   ("Tenant config", "stores protocol, entity ids, certificates, attribute mapping and the default role, per tenant, as data with an audit trail", "a configuration that can be validated and tested", "values are copied between tenants, so a staging entity id ends up in production and the failure looks like a code bug rather than a configuration one"),
   ("Login start", "resolves the tenant from the email domain and starts a request with an id and a return path", "a redirect to the right identity provider", "the domain maps to the wrong tenant because two customers share a parent company domain, and the user is sent to an identity provider that has never heard of them"),
   ("Identity provider", "authenticates the user and signs an assertion with the configured attributes", "a signed response", "the provider rotates its certificate and your stored metadata is a year old, so every login at that tenant fails at the same moment"),
   ("Validation", "runs the six checks and raises a named error for the one that failed", "a trustworthy assertion or a diagnosable failure", "the error is generic, so support cannot tell an audience mismatch from a clock problem and the customer is asked to re-check everything"),
   ("Provisioning", "creates or links the user from the mapped attributes and applies the default role", "a user with the right access", "the mapping names an attribute the provider does not send, so the assertion validates, the user is never created, and the login fails at the last step"),
  ),
 },
}}

COMPANY = [
 {'title': 'An enterprise SaaS and its hundred SSO tenants',
  'context': 'A B2B SaaS with 100 enterprise customers runs SSO for 62 of them: 44 SAML, 18 OIDC. Users arrive from Okta, Entra ID, OneLogin and three home grown identity providers, some of which drift in time and rotate certificates on their own schedule. Configuration lives in the database, validation runs in one service, and provisioning is just in time with SCIM available for the larger customers. Their incidents are all one of three: a login that fails at one tenant and nowhere else, a certificate rotation nobody noticed, or a leaver who kept access.',
  'flow': [
   {'step': 'Tenant configuration is data with a schema and an audit trail, validated on save.',
    'code': '''CREATE TABLE sso_configs (
  tenant_id TEXT PRIMARY KEY,
  protocol TEXT NOT NULL CHECK (protocol IN ('saml','oidc')),
  idp_entity_id TEXT NOT NULL, sp_entity_id TEXT NOT NULL,
  metadata_url TEXT, certificate_pem TEXT,
  attribute_email TEXT NOT NULL DEFAULT 'email',
  attribute_groups TEXT, default_role TEXT NOT NULL DEFAULT 'member',
  jit_provisioning BOOLEAN NOT NULL DEFAULT true,
  updated_by TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- on save: certificate parses, entity ids have no whitespace, mapping names exist in the metadata''',
    'lang': 'sql'},
   {'step': 'Validation raises a named error per check, so a failure is diagnosable by the customer administrator.',
    'code': '''def validate(resp, tenant, request_id=None):
    root = hardened_parse(resp)
    assertions = root.findall(".//{urn:oasis:names:tc:SAML:2.0:assertion}Assertion")
    if len(assertions) != 1: raise InvalidAssertion("multiple_assertions")
    a = assertions[0]
    verify_signature(root, a, tenant.certs)                    # over the element we read
    if a.issuer.text != tenant.idp_entity_id: raise InvalidAssertion("issuer_mismatch", a.issuer.text)
    if audience(a) != tenant.sp_entity_id: raise InvalidAssertion("audience_mismatch", audience(a))
    if not in_window(a, now(), SKEW): raise InvalidAssertion("time_window")
    if request_id and in_response_to(a) != request_id: raise InvalidAssertion("request_mismatch")''',
    'lang': 'python'},
   {'step': 'Metadata refreshes on a schedule and every current certificate is accepted, so rotation is absorbed.',
    'code': '''def refresh_all():
    for tenant in tenants.with_metadata():
        certs = parse_certificates(fetch(tenant.metadata_url, timeout=10))
        db.upsert("sso_certs", tenant.id, certs, fetched_at=now())''',
    'lang': 'python'},
   {'step': 'Access is bounded by revalidation and SCIM, not by a logout promise.',
    'code': '''# revalidate every 15 minutes and on refresh
if session.age > 900 and not await idp.user_active(session.subject, session.tenant):
    return destroy(req, res)

# and SCIM deactivation ends sessions immediately
@app.patch("/scim/v2/Users/<uid>")
def patch(uid, body):
    if deactivating(body):
        users.deactivate(tenant, uid); sessions.destroy_all_for_user(tenant, uid)''',
    'lang': 'python'},
  ],
  'failures': [
   {'what': 'A customer with 900 users could not log in for two days. The signature validated in their own test tool, their administrator insisted the configuration was correct, and the only error the product showed was invalid assertion.',
    'why': 'Their assertion was addressed to the staging entity id, which is a legitimate configuration mistake that produces a perfectly valid signature. The validation collapsed six distinct checks into one error, so nobody could see which one failed, and support had no way to ask a specific question.',
    'fix': 'Each check raises a named error with expected and actual values, the tenant admin page shows the exact entity id and ACS URL to copy, and a self test runs a real handshake and reports the failing check. That class of ticket fell by about two thirds.'},
   {'what': 'Three customers lost all logins at 00:05 on a Saturday when their identity providers rotated signing certificates, with no deploy and no code change.',
    'why': 'Each tenant had one certificate pasted into a settings field a year earlier, and nothing fetched metadata or stored overlapping certificates. Rotation is routine at the provider and completely invisible to the application until it breaks.',
    'fix': 'Metadata refresh every six hours, all current certificates stored with validity windows, validation accepting any certificate that verifies, and a 30 day expiry alert. The next rotation produced no incident, and the alert caught a fourth customer whose administrator had left.'},
   {'what': 'A leaver retained access for a week: an active browser session and a mobile refresh token both survived removal at the identity provider, and the customer reported it as a security incident.',
    'why': 'The product promised that SSO revokes access, while the implementation only controlled the next login. There was no revalidation, no SCIM, and no way for an administrator to terminate sessions.',
    'fix': 'Revalidation every 15 minutes and on every refresh, SCIM deactivation that ends sessions immediately, an admin action to terminate all sessions for a user, and a product page that states the guarantee precisely instead of overclaiming.'},
  ],
  'question': 'A customer says their users cannot log in and their identity provider test tool says the configuration is correct. What are the first three checks you would run, and what would each one tell you?'},
 {'title': 'A healthcare portal and its OIDC migration',
  'context': 'A healthcare portal with 40 hospital customers runs SAML for all of them and wants to move to OIDC where possible, because the SAML implementation is a decade old and each new customer takes two weeks to onboard. The portal handles patient data, so sessions are short and every access is logged. Their incidents are all one of three: an onboarding that takes weeks because the identity provider implements a different SAML subset, a session that outlives an offboarding, or an access log that cannot answer who did what.',
  'flow': [
   {'step': 'Two adapters behind one interface, so downstream code sees one identity shape.',
    'code': '''type Identity = { subject: string; email: string; emailVerified: boolean; groups: string[]; idp: "saml" | "oidc" };

interface IdpAdapter {
  begin(tenant, returnTo): { redirect: string; state: string };
  complete(tenant, params, state): Promise<Identity>;
}''',
    'lang': 'ts'},
   {'step': 'The OIDC adapter validates the ID token and the nonce, and never treats the access token as identity.',
    'code': '''const { payload } = await jwtVerify(idToken, JWKS, {
  issuer: tenant.idpEntityId, audience: tenant.spEntityId, clockTolerance: 5,
});
if (payload.nonce !== state.nonce) throw new SsoError("nonce_mismatch");
return { subject: payload.sub, email: payload.email, emailVerified: !!payload.email_verified,
         groups: payload.groups || [], idp: "oidc" };''',
    'lang': 'js'},
   {'step': 'Sessions are short, revalidated, and every access log row carries the identity source and the subject.',
    'code': '''CREATE TABLE access_log (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL,
  tenant_id TEXT NOT NULL, subject TEXT NOT NULL, idp TEXT NOT NULL,
  session_id TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL
);
-- "who did what" is answerable because subject and idp are on every row''',
    'lang': 'sql'},
   {'step': 'Onboarding is a self test, so a new customer is configured and verified without an engineering call.',
    'code': '''// admin runs: Connect -> test -> result
// {"ok": false, "check": "audience_mismatch",
//  "expected": "https://portal.example.com/saml/hospital-x",
//  "actual": "https://portal.example.com/saml/hospital-x-test"}''',
    'lang': 'text'},
  ],
  'failures': [
   {'what': 'Onboarding a new hospital took two weeks on average and sometimes four, because each identity provider implemented a different subset of SAML and every mismatch surfaced as a generic login failure during a scheduled call.',
    'why': 'The integration was validated by an engineer on a call rather than by a self test, and the errors did not name the check that failed. Most of the time went into asking the customer to re-check configuration they had already checked.',
    'fix': 'A self test that runs a real handshake and names the failing check with expected and actual values, plus an admin page that shows the exact entity id and ACS URL per tenant. Median onboarding fell to two days, and the engineering call became optional.'},
   {'what': 'A clinician who left a hospital kept portal access for four days, and the access log could not say what they had opened because it recorded the user email rather than a stable subject.',
    'why': 'Sessions were eight hours and there was no revalidation, and the audit log keyed on email, which changes and is not unique across tenants. Nobody had rehearsed offboarding.',
    'fix': 'Sessions revalidate every 15 minutes, SCIM deactivation ends sessions immediately, and every access log row carries tenant, subject and idp. The audit question now answers in one query.'},
   {'what': 'During the OIDC migration, one customer account could be logged into with an access token minted for a different client, because the adapter validated the access token instead of the ID token and skipped the audience check.',
    'why': 'The adapter was written by copying an API client example, where the access token is the thing you validate. The audience check was inherited from the API code and pointed at the API rather than at the client.',
    'fix': 'The adapter validates the ID token with the client id as audience and the nonce from the stored state, and a test mints a token for another client and asserts rejection. The migration checklist now names the ID token explicitly.'},
  ],
  'question': 'You have to move 40 SAML customers to OIDC without breaking any of them. What would you build first, and how would you know a migration had worked?'},
]

PROJECTS = [
 {'title': 'A SAML service provider with named failures',
  'brief': 'Build a SAML service provider against a real or test identity provider: request with correlation id, hardened parsing, signature over the assertion you read, issuer, audience, recipient, conditions with bounded skew, and an error that names the check and the values.',
  'time': '7 hours',
  'stack': 'Python with python3-saml or Node with a SAML library, a test IdP (SimpleSAMLphp or an Okta developer tenant), pytest or Vitest',
  'steps': [
   {'text': 'Start with the validation function and write the checks as separate named errors before wiring any UI.',
    'code': '''def validate(resp, tenant, request_id=None):
    root = hardened_parse(resp)
    a = single_assertion(root)
    verify_signature(root, a, tenant.certs)
    check(a.issuer.text == tenant.idp_entity_id, "issuer_mismatch", tenant.idp_entity_id, a.issuer.text)
    check(audience(a) == tenant.sp_entity_id, "audience_mismatch", tenant.sp_entity_id, audience(a))
    check(in_window(a, now(), SKEW), "time_window", None, None)''',
    'lang': 'python'},
   {'text': 'Add the tests that a reviewer would ask for: a second unsigned assertion, a wrong audience, an expired window, a tampered signature.',
    'code': '''def test_rejects_signature_wrapping(): ...
def test_rejects_wrong_audience(): ...
def test_accepts_clock_skew_within_bound(): ...
def test_rejects_replayed_response(): ...''',
    'lang': 'python'},
   {'text': 'Wire the ACS endpoint and store the request id so the response can be correlated, then delete it after use.',
    'code': '''@app.post("/saml/acs")
def acs():
    pending = store.consume(form["InResponseTo"])     # single use
    identity = validate(form["SAMLResponse"], tenant(pending.tenant_id), pending.request_id)
    return login(identity, pending.return_to)''',
    'lang': 'python'},
  ],
  'done': [
   'A working login against a real identity provider, with correlation and single use responses',
   'Named failures for every check, each carrying expected and actual values',
   'Tests for signature wrapping, wrong audience, skew and replay, all failing closed',
  ],
  'learn': 'The security of an SSO integration is the specificity of its validation. A check you cannot name in an error is a check you cannot debug, and often one you did not really make.'},
 {'title': 'Multi-tenant SSO configuration with a self test',
  'brief': 'Build the tenant configuration layer: schema, validation on save, per tenant entity ids and certificates, metadata refresh, attribute mapping, an audit trail, and a self test that runs a real handshake and reports the failing check.',
  'time': '6 hours',
  'stack': 'Postgres, Node or Python, a scheduler for metadata refresh, an admin page',
  'steps': [
   {'text': 'Model the configuration as rows with constraints, so a malformed certificate cannot be saved.',
    'code': '''CREATE TABLE sso_configs (
  tenant_id TEXT PRIMARY KEY, protocol TEXT NOT NULL,
  idp_entity_id TEXT NOT NULL, sp_entity_id TEXT NOT NULL,
  metadata_url TEXT, attribute_email TEXT NOT NULL DEFAULT 'email',
  default_role TEXT NOT NULL DEFAULT 'member',
  updated_by TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);''',
    'lang': 'sql'},
   {'text': 'Refresh metadata on a schedule and keep every current certificate with its validity window.',
    'code': '''for tenant in tenants.with_metadata():
    certs = parse_certificates(fetch(tenant.metadata_url))
    upsert("sso_certs", tenant.id, certs)
# and alert on the earliest expiry per tenant, 30 days out''',
    'lang': 'python'},
   {'text': 'Ship the self test, which is the feature that removes engineering from onboarding.',
    'code': '''{"ok": False, "check": "audience_mismatch",
 "expected": "https://app.example.com/saml/acme",
 "actual": "https://app.example.com/saml/acme-test"}''',
    'lang': 'json'},
  ],
  'done': [
   'A tenant can be configured, tested and fixed by an administrator without an engineering call',
   'Metadata refresh that absorbs certificate rotation, with an expiry alert',
   'An audit trail showing who changed which field and when',
  ],
  'learn': 'For a hundred tenants the configuration is the product. The self test is what turns a two week onboarding into a two day one.'},
 {'title': 'SCIM deprovisioning that actually ends access',
  'brief': 'Build SCIM users and groups endpoints with idempotent create, correct filter support, and deactivation that ends sessions immediately and keeps the record. Test against two real providers and rehearse an offboarding end to end.',
  'time': '5 hours',
  'stack': 'Python or Node, Postgres, an Okta developer tenant and an Entra ID trial',
  'steps': [
   {'text': 'Make create idempotent, because providers retry and a 409 reads as a broken integration.',
    'code': '''existing = users.by_external_id(tenant, body["externalId"])
if existing: return scim_user(existing), 200
return scim_user(users.create(...)), 201''',
    'lang': 'python'},
   {'text': 'Handle the active flag as deactivation, not deletion, and end sessions at the same moment.',
    'code': '''if deactivating(body):
    users.deactivate(tenant, uid)
    sessions.destroy_all_for_user(tenant, uid)''',
    'lang': 'python'},
   {'text': 'Rehearse it: remove a user at the provider and time how long their access survives.',
    'code': '''# t0: deactivate in Okta
# expect: next API call 401 within 5 seconds, refresh refused, sessions gone
# record the measured time in the runbook''',
    'lang': 'text'},
  ],
  'done': [
   'SCIM endpoints that pass the provider test suites for users and groups',
   'A measured offboarding window, recorded in a runbook rather than assumed',
   'An admin action to terminate all sessions for a user, independent of SCIM',
  ],
  'learn': 'Deprovisioning is the half of SSO that customers actually audit. A measured window is worth more than a promise on a marketing page.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "debugging", "system design", "practical",
 "debugging", "practical", "practical", "system design", "debugging"]
