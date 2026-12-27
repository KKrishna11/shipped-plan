# -*- coding: utf-8 -*-
from base import s, MDN

# ---------------- Backend Frameworks & Runtime ----------------

s("nodejs",
  "The runtime: modules, the event loop, streams, buffers, the file system, environment variables and npm.",
  "Node is JavaScript with system access. Learn streams and backpressure and you stop loading whole files into memory.",
  [("Node.js docs", "https://nodejs.org/docs/latest/api/"), ("Node.js learn", "https://nodejs.org/en/learn")],
  "One thread, many connections. Anything CPU-heavy blocks every user, which is why queues exist.",
  "A CLI or small server that reads a big file as a stream and reports on it without freezing.")
s("expressjs",
  "Routing, middleware, error handling, request validation, and structuring a small service into routers.",
  "Express is unopinionated, which means every mistake is yours. Set the error handler and validation on day one.",
  [("Express guide", "https://expressjs.com/en/guide/routing.html")],
  "Middleware is a pipeline: order decides whether your auth check runs before or after the body parser.",
  "A REST API with five endpoints, validation and one global error handler, deployed.")
s("fastapi",
  "Path and query parameters, Pydantic models, dependency injection, async endpoints, and automatic OpenAPI docs.",
  "FastAPI gives you validation and docs for free, which is why AI and data teams in India reach for it first.",
  [("FastAPI docs", "https://fastapi.tiangolo.com/")],
  "The schema is the API. Declare the model once and validation, docs and serialisation all follow.",
  "A typed API that wraps a model or a dataset and documents itself at /docs.")
s("nestjs",
  "Modules, controllers, providers, dependency injection, pipes, guards and interceptors.",
  "NestJS is Angular's ideas on the server. If a team wants structure in Node, this is what they pick.",
  [("NestJS docs", "https://docs.nestjs.com/")],
  "Dependency injection is a testability decision. If you cannot swap a database for a fake, the structure is not done.",
  "A module-per-feature API with a guard protecting the write routes and a test that swaps the database.")
s("nextjs-api-routes",
  "Route handlers inside Next.js: request and response objects, dynamic segments, streaming and edge runtime.",
  "Useful for small backends next to the UI. The trap is doing heavy work in a request that should be a queue.",
  [("Next.js route handlers", "https://nextjs.org/docs/app/building-your-application/routing/route-handlers")],
  "The runtime you choose (node or edge) decides which libraries even load. Pick it before you write the handler.",
  "A Next.js app with three route handlers backed by a database and a protected one.")

# ---------------- Authentication & Security ----------------

s("jwt",
  "Structure, signing versus encryption, claims, expiry, and where to store a token.",
  "A JWT is signed, not secret. Anyone can read the payload, so put nothing private in it.",
  [("jwt.io introduction", "https://jwt.io/introduction")],
  "Stateless auth moves the session to the client, which means revocation becomes your problem.",
  "Login that issues a JWT, a protected route that verifies it, and a test that a tampered token fails.")
s("oauth",
  "Flows, scopes, consent, redirect URIs, access and refresh tokens, and the difference between OAuth and OIDC.",
  "OAuth is authorisation, not login. Confusing the two is how people ship account takeovers.",
  [("OAuth 2.0 simplified", "https://www.oauth.com/"), ("Auth0, OAuth 2.0", "https://auth0.com/docs/authenticate/protocols/oauth")],
  "Delegated access is a trust triangle: user, app and provider. Every bug is one side trusting the wrong one.",
  "Sign in with Google in your app, with scopes you can explain and a token you store correctly.")
s("sso",
  "SAML and OIDC in practice, identity providers, metadata, and what an enterprise buyer asks for.",
  "SSO is an enterprise sales feature before it is a technical one. Know what Okta or Entra integration costs you.",
  [("Microsoft Entra, SSO", "https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/what-is-single-sign-on")],
  "One identity provider, many apps. The design question is what happens when the provider is down.",
  "A small app that logs in through an identity provider, with a fallback plan written down.")
s("session-management",
  "Server sessions, cookies, flags, expiry, sliding windows, and logout that actually logs out.",
  "Cookie flags are the cheapest security win there is: HttpOnly, Secure, SameSite, and a real expiry.",
  [("OWASP, session management", "https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html")],
  "Sessions are server state with an id in a cookie. That id is the whole security boundary.",
  "Session login with rotating ids on privilege change, and a logout that invalidates server-side.")
s("rbac",
  "Roles, permissions, resources, policy checks, and where the check belongs in the stack.",
  "Check permissions on the server, on every request, against the resource. Hiding a button is not authorisation.",
  [("OWASP, access control", "https://owasp.org/www-community/Access_Control")],
  "Authorisation is a matrix of who may do what to which object. Write the matrix down before coding it.",
  "Role-based access on your API with a test that a lower role gets 403 on every write route.")
s("refresh-tokens",
  "Short-lived access tokens, long-lived refresh tokens, rotation, reuse detection and revocation.",
  "Rotation with reuse detection is the difference between a refresh token and a permanent password.",
  [("Auth0, refresh token rotation", "https://auth0.com/docs/secure/tokens/refresh-tokens/refresh-token-rotation")],
  "Two tokens are a compromise: the short one limits damage, the long one keeps users logged in.",
  "Access plus refresh tokens with rotation, and a test that a reused refresh token kills the session.")

# ---------------- Cloud Platforms ----------------

s("aws",
  "Accounts, regions, IAM, the core services (compute, storage, database, network), billing, and the console you will live in.",
  "AWS rewards knowing ten services well over knowing a hundred names. Learn IAM and billing first, they are where the surprises live.",
  [("AWS documentation", "https://docs.aws.amazon.com/")],
  "The cloud is somebody else's computers with an API and a meter. Every design is a cost decision.",
  "A small app deployed on AWS with an alarm on the bill, and a written cost per month.")
s("ec2",
  "Instances, AMIs, security groups, key pairs, elastic IPs, user data and the difference from a managed platform.",
  "A raw VM teaches you what a platform hides. Do it once, then move to managed services for real work.",
  [("Amazon EC2 docs", "https://docs.aws.amazon.com/ec2/")],
  "A VM is a machine you own the patches for. That responsibility is the whole trade.",
  "Your app on an EC2 instance with a security group, a deploy script and a restart that survives a reboot.")
s("s3",
  "Buckets, objects, keys, permissions, presigned URLs, versioning, lifecycle rules and static hosting.",
  "Bucket policies are where people leak data. Never make a bucket public to fix a permissions bug.",
  [("Amazon S3 docs", "https://docs.aws.amazon.com/s3/")],
  "Object storage is a key-value store with no folders. The prefix is just part of the key.",
  "Uploads from a browser straight to S3 with a presigned URL, and a bucket that stays private.")
s("lambda",
  "Handlers, events, cold starts, memory and timeout settings, layers, and the pricing model.",
  "Lambda is cheap until you do something long or chatty. Learn the cold start before you promise a fast API.",
  [("AWS Lambda docs", "https://docs.aws.amazon.com/lambda/")],
  "Serverless moves scaling to the platform and moves debugging to logs. That is the trade.",
  "A function behind an HTTP endpoint with a database write, and a measured cold start.")
s("google-cloud-platform-gcp",
  "Projects, IAM, Compute Engine, Cloud Run, Cloud Storage, BigQuery and the console.",
  "Cloud Run is the easiest way to deploy a container on any cloud. GCP is strongest when the data work is BigQuery.",
  [("Google Cloud docs", "https://cloud.google.com/docs")],
  "GCP organises around projects and IAM policies. Getting the project boundary right saves months.",
  "A container deployed on Cloud Run with a public URL and a log you can read.")
s("azure",
  "Subscriptions, resource groups, App Service, Azure SQL, Entra ID, and the portal.",
  "Azure is the default in Indian enterprises because of Microsoft contracts. Entra ID alone is worth learning.",
  [("Azure docs", "https://learn.microsoft.com/en-us/azure/")],
  "Resource groups are billing and lifecycle boundaries, not folders. Put things together that die together.",
  "An app deployed on App Service with Entra ID sign-in and a resource group you could delete cleanly.")
s("api-gateway",
  "Routing, throttling, auth, request transformation, and putting one door in front of many services.",
  "A gateway is a policy point. Rate limits and auth belong there, business logic does not.",
  [("AWS API Gateway docs", "https://docs.aws.amazon.com/apigateway/")],
  "One front door means one place to enforce rules, and one place to become the bottleneck.",
  "Two services behind a gateway with a rate limit and a key requirement on one route.")
s("cloudfront",
  "Distributions, origins, cache behaviours, TTLs, invalidation and signed URLs.",
  "A CDN is a cache with geography. Cache keys and TTLs decide whether it helps or serves stale junk.",
  [("CloudFront docs", "https://docs.aws.amazon.com/cloudfront/")],
  "Putting compute near the user changes what you can cache. Decide what may be stale and for how long.",
  "Static assets served through CloudFront with a cache hit ratio you measured.")
s("cloudwatch",
  "Metrics, log groups, alarms, dashboards and log insights queries.",
  "An alarm nobody reads is not monitoring. Wire one alarm to your phone before you add the second.",
  [("CloudWatch docs", "https://docs.aws.amazon.com/cloudwatch/")],
  "Metrics are cheap, logs are expensive. Sample the logs and alert on the metrics.",
  "A dashboard with three numbers and an alarm that reached your phone when you broke the app.")
s("iam",
  "Users, roles, policies, trust relationships, and least privilege in practice.",
  "IAM is the most common cause of both breaches and 3am deploy failures. Write policies as code and keep them small.",
  [("AWS IAM docs", "https://docs.aws.amazon.com/iam/")],
  "Permissions are a graph of who may assume what. The trust policy is the interesting half.",
  "A role your app assumes, with a policy that can only touch the one bucket it needs.")
s("vpc",
  "Subnets, route tables, internet and NAT gateways, security groups and network ACLs.",
  "If you cannot draw your VPC, you do not know why the database is unreachable. Draw it once and keep the diagram.",
  [("Amazon VPC docs", "https://docs.aws.amazon.com/vpc/")],
  "Network design is blast radius. Private subnets exist so a mistake cannot reach the internet.",
  "A two-subnet VPC with a private database and a public app, and a diagram in the README.")

# ---------------- E-Commerce Development ----------------

s("shopify",
  "Themes, sections, Liquid, products and variants, collections, checkout, apps and the admin API.",
  "Shopify is where Indian D2C brands live. The money is in the theme edge cases: variants, discounts, COD, and the checkout you are not allowed to touch.",
  [("Shopify dev docs", "https://shopify.dev/docs")],
  "A storefront is a catalogue plus a cart plus a payment provider. The platform owns the last one for good reasons.",
  "A custom section on a real theme, built so the client can edit it without you.",
  edge="A prompt can write Liquid; it cannot sit with a brand owner and decide which three product facts belong above the fold, then make the theme enforce it.")
s("wordpress",
  "The loop, templates, hooks, custom post types, plugins, and the difference between a page builder site and a built theme.",
  "WordPress runs a third of the web and most Indian SMB sites. Learn hooks and custom post types and you stop being a page-builder operator.",
  [("WordPress developer docs", "https://developer.wordpress.org/")],
  "It is a PHP CMS with a plugin ecosystem as its real product. Security is the tax on that ecosystem.",
  "A small custom theme or plugin on a real site, with an admin screen the client understands.",
  edge="A prompt can paste a snippet; it cannot tell which of forty plugins is fighting another, or why the site got slow after an update nobody remembers making.")
s("woocommerce",
  "Products, variations, shipping zones, tax, payment gateways, order statuses and hooks.",
  "Woo is the default when a small Indian business wants control of its own store. The work is shipping, tax and COD, not the theme.",
  [("WooCommerce docs", "https://woocommerce.com/documentation/")],
  "An order is a state machine. Every bug you will meet is an order stuck in the wrong state.",
  "A live store with three products, shipping rules and a test order that went through end to end.",
  edge="A prompt can configure a plugin; it cannot reason about GST, shipping slabs and refund states together and tell the owner which rule will bite in month two.")
s("app-development",
  "Building an installable app for a store: mobile app SDKs, storefront APIs, deep links and push.",
  "App development for commerce means one thing in practice: a faster repeat-purchase path for existing customers.",
  [("Shopify mobile docs", "https://shopify.dev/docs/api")],
  "An app is a client of the same API as the site. If the API is bad, the app is worse.",
  "A storefront app shell that lists products and completes one purchase path.",
  edge="A prompt can scaffold screens; it cannot decide which two screens deserve to exist on a phone when the whole catalogue does not fit.")
s("plugin-development",
  "Hooks, filters, admin pages, settings API, shortcodes, and shipping something another site can install.",
  "A plugin is the smallest unit of reusable work in the WordPress and Shopify world, and the easiest thing to sell twice.",
  [("WordPress plugin handbook", "https://developer.wordpress.org/plugins/")],
  "A plugin is a contract with strangers' sites. Backwards compatibility is the whole job.",
  "A plugin that solves one small problem and survives being installed on someone else's site.",
  edge="A prompt can write the code; it cannot decide what to break and what to keep when a stranger's site depends on it.")
s("headless-commerce",
  "Storefront APIs, a separate front end, carts over the API, and the trade-offs against a themed store.",
  "Headless buys speed and design freedom and costs you the platform's built-in checkout. Know which side you are on before quoting.",
  [("Shopify headless docs", "https://shopify.dev/docs/storefronts/headless")],
  "Splitting the front end from commerce moves caching and SEO into your problem, not the platform's.",
  "A headless storefront reading real products with a working cart and a measured Lighthouse score.",
  edge="A prompt can wire an API; it cannot judge whether a brand's traffic and catalogue justify giving up the platform's checkout.")
s("custom-checkout-flows",
  "Cart state, address and shipping steps, payment intent, failure paths, and the recovery email that saves the sale.",
  "Checkout is where money leaks. Every failed payment you do not measure is a customer you lost silently.",
  [("Stripe, checkout best practices", "https://docs.stripe.com/payments/checkout")],
  "Checkout is a state machine with a payment provider in the middle. Every state needs a way back.",
  "A checkout with three failure paths handled: declined, timed out, and abandoned, each with its own recovery.",
  edge="A prompt can build the happy path; it cannot feel where a real buyer hesitates at 11pm on a phone with patchy data and fix that step.")
s("order-processing",
  "Order states, payment capture, invoicing, cancellations, returns and the events between them.",
  "Orders are the part of commerce that outlives the website. Get the state machine right or you will reconcile spreadsheets forever.",
  [("Shopify order API", "https://shopify.dev/docs/api/admin-rest/latest/resources/order")],
  "An order is an event log, not a row. Every status change is a fact someone may need to prove later.",
  "An order pipeline with states, an audit trail and a cancellation that reverses stock and payment.",
  edge="A prompt can write status transitions; it cannot decide what the business must be able to prove to a customer or a tax officer two months later.")
s("fulfillment-systems",
  "Pick, pack, ship, tracking, split shipments, returns and the handoff to a courier API.",
  "Fulfilment is where Indian e-commerce gets real: COD, RTO, pin codes and couriers that lie about attempts.",
  [("Shiprocket API", "https://apidocs.shiprocket.in/")],
  "A shipment is a physical process modelled in software. The model is always behind reality, so reconciliation is a feature.",
  "A shipping flow that books a courier, stores tracking and handles one return.",
  edge="A prompt can call a courier API; it cannot reason about RTO rates and pin-code serviceability to tell a seller which courier loses them least money.")
s("discount-engine-system",
  "Rules, stacking, coupons, BOGO, cart versus product level, and the order of application.",
  "Discounts are the fastest way to lose money through a bug. Rules interact, and the interaction is where the loss hides.",
  [("Shopify discounts API", "https://shopify.dev/docs/api/admin-graphql/latest/objects/Discount")],
  "Discount logic is a rules engine with money attached. Precedence must be explicit or the answer depends on cart order.",
  "A discount engine with three rule types, a precedence table and tests that prove stacking cannot exceed a cap.",
  edge="A prompt can write a coupon check; it cannot enumerate the combinations a marketing team will invent and prove none of them gives away the margin.")
s("aov-optimization",
  "Bundles, thresholds, cross-sell placement, shipping incentives and the measurement that proves it worked.",
  "AOV work is measurement work. Without an experiment you are just moving buttons and calling it growth.",
  [("Shopify, average order value", "https://www.shopify.com/blog/average-order-value")],
  "Every nudge trades conversion for basket size. Instrument both or you will not know which you broke.",
  "One change to a real store's product page or cart, run as an A/B test with the numbers reported honestly.",
  edge="A prompt can suggest tactics; it cannot read a store's actual data and say which one lever will move AOV without hurting conversion.")
