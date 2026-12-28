# -*- coding: utf-8 -*-
"""Deep page: Headless Commerce."""

PAGE = {
  'title': 'Headless Commerce',
  'standfirst': "Headless commerce separates the storefront interface from the commerce platform behind it. The frontend freedom is real, but it moves rendering, caching, sessions, integration reliability, and recovery into your team's ownership.",
  'what': {
   'plain': 'A headless commerce system separates the shopper-facing storefront from the services that manage products, prices, carts, customers, checkout, and orders. A frontend calls the platform through APIs and decides how pages are rendered and deployed. The commerce platform remains the source of truth for important business state. Headless does not require replacing the commerce backend with a collection of new services, and it does not automatically improve page speed, search visibility, or conversion. It changes who owns the frontend and how requests cross the boundary. The team now has to decide which data may be cached, how a guest cart survives a browser restart, how an authenticated buyer is represented, how checkout is handed off, how an inventory change invalidates a page, and what happens when an API is slow. A headless build is useful when the value of a custom experience justifies that operating work.',
   'picture': 'A regional food retailer uses a custom storefront for product discovery and local editorial content. A product page can be statically rendered from catalog data, but the price depends on the active market and the stock display must be fresh enough for a purchase decision. The browser holds a cart identifier, not a trusted final price. At checkout, the commerce platform validates the latest cart and owns the payment step. When the order changes, a webhook wakes the fulfillment integration, which fetches the current order before updating its own projection.',
   'aside': 'Headless separates presentation from commerce capabilities. It does not remove the need to keep those capabilities consistent.',
  },
  'why': {
   'problem': 'A packaged storefront can cover common product pages, navigation, carts, and checkout with less custom infrastructure. A separate frontend can make a distinctive experience possible across web, app, kiosk, or embedded surfaces, but the team must build and operate the connection to commerce data. Catalog queries, cart mutations, identity, caching, payment handoff, and webhooks form a system boundary, not a single API call. The decision is an investment in product control and integration ownership, not a shortcut to an automatically faster store.',
   'before': 'Earlier commerce sites often used one platform to render templates and process shopping flows together. The frontend and backend shared deployment conventions and state. Modern APIs let another frontend request commerce data, so a team can use a different framework or reuse the same commerce services across multiple surfaces. The split permits independent presentation work, while making cache policy, browser sessions, API versioning, error handling, and rollout coordination explicit responsibilities.',
   'aside': "Compare a custom frontend with the platform's supported storefront before migrating. If the business need fits the default surface, fewer moving parts can be the better architecture.",
  },
  'concepts': [
   {
    'name': 'The headless boundary and service ownership',
    'body': 'The frontend owns page composition, interaction state, accessibility, rendering strategy, asset delivery, and the contract it exposes to the browser. The commerce platform owns product records, selling rules, cart validation, order creation, and the checkout or payment capabilities it provides. A CMS, search provider, identity service, tax calculator, and fulfillment system may sit beside the commerce platform, but each extra service adds a dependency and a failure mode. Headless describes a separation of the presentation layer; it does not mean every capability is replaced or that the backend must be composable. Draw the boundary before writing the client. For each piece of state, decide which system is authoritative and which copy is a read model. A product card may use a cached representation; a final charge must not rely on a stale browser value. Failure mode: the frontend owns a second mutable copy of price or inventory and treats it as authoritative after the platform has changed. Define a single owner for each field, include a freshness policy, and re-read sensitive values at the operation that commits the order.',
    'code': 'type ProductView = {\n  id: string;\n  title: string;\n  imageUrl: string;\n  displayPrice: string; // presentation only, not a payment authority\n};\n\nasync function renderProduct(handle: string, market: string) {\n  const product = await commerce.readProduct(handle, { market });\n  return page({ product: toViewModel(product) });\n}\n\n// The browser submits a cart identifier and lines.\n// The commerce service validates price, inventory, and eligibility again.',
    'lang': 'typescript',
   },
   {
    'name': 'Catalog, variants, and price context',
    'body': 'A catalog response is not always one universal price and one universal availability flag. Variants may differ by option, market, currency, sales channel, or customer eligibility. A page model should identify the requested product and variant, and preserve the context needed to explain its displayed price. Query only fields the page needs. Avoid sending a giant catalog response to the browser when a server-side component can reduce it. Decide whether product description data can use a longer cache than stock or contextual pricing. A cache key may need locale, market, channel, currency, and other context that changes the response; omitting one can leak or misstate the wrong representation. Failure mode: a product page reuses one cached response for buyers in different markets, so it shows the wrong currency or price. Include the required context in the cache key, or avoid shared caching for personalized values. Validate a selected variant again at cart mutation time because the product may have changed after page render.',
    'code': 'const product = await storefront.query(PRODUCT_QUERY, {\n  variables: { handle, country: market.countryCode },\n  // Cache public descriptive content separately from volatile stock.\n});\n\nconst selectedVariant = product.variants.find(\n  (variant) => variant.id === requestedVariantId\n);\nif (!selectedVariant) throw new NotFoundError();\n\n// Display a localized price from the platform response.\n// Never infer a checkout total by adding values in the browser.',
    'lang': 'javascript',
   },
   {
    'name': 'Cart state, identity, and guest sessions',
    'body': "A cart is mutable commerce state. The browser needs a way to resume it, but a cart identifier should be handled as a sensitive reference and must not grant access to another person's account data. The application must decide how a guest cart is created, persisted, and associated with an authenticated customer after sign-in. When two carts are combined, the policy for duplicate lines, quantity limits, discounts, and unavailable products has to be explicit. Store a cart reference with an expiry or session boundary that matches the provider's behavior; do not put a privileged admin token in browser code. When the browser retries a cart mutation after a timeout, use the platform's mutation semantics and reconcile the result before repeating a change that could duplicate quantity. Failure mode: the UI retries an add-to-cart request after a lost response and increments the line twice. Keep a stable operation identifier where supported, read the cart after an unknown outcome, and make the UI show pending or reconciled state rather than assuming the request failed.",
    'code': "async function addLine(cartId: string, variantId: string) {\n  const operationId = crypto.randomUUID();\n  const result = await cartApi.addLine({\n    cartId, variantId, quantity: 1, operationId\n  });\n  if (result.outcome === 'unknown') {\n    return await cartApi.read(cartId); // reconcile before another write\n  }\n  return result.cart;\n}\n\n// After login, merge guest and account carts through an explicit rule.\n// The platform recalculates eligibility and totals.",
    'lang': 'typescript',
   },
   {
    'name': 'Checkout and payment handoff',
    'body': "Checkout is the boundary where an intent to buy becomes an order or an authorized payment. Use the platform's current supported cart and checkout path, and keep sensitive payment collection inside the provider's approved flow unless the architecture and compliance obligations explicitly support a different design. The frontend can prepare a cart, let a buyer review it, and send the buyer to a checkout URL or supported embedded flow. The commerce backend recalculates prices, taxes, discounts, shipping eligibility, and inventory under its own rules. Do not assume that a previously available checkout endpoint still exists; API versions and retirement notices change what is supported. The Shopify migration guide states that older Storefront and Admin Checkout APIs have shut down, with a specific exception for abandoned checkouts, and directs custom storefronts toward the Storefront Cart API. Failure mode: a team follows an old tutorial and launches code that calls a retired endpoint. Pin the API version, verify the current migration docs before release, add a contract test, and fail with a useful recovery path if the checkout handoff is unavailable.",
    'code': 'const cart = await cartApi.read(cartId);\nconst refreshed = await cartApi.refreshForCheckout(cart.id);\nif (!refreshed.checkoutUrl) {\n  throw new CheckoutUnavailableError();\n}\n\nreturn redirect(refreshed.checkoutUrl);\n\n// Do not accept a client-provided total as the amount to charge.\n// The commerce platform recalculates and validates at checkout.',
    'lang': 'javascript',
   },
   {
    'name': 'Caching, rendering, and freshness',
    'body': 'Rendering strategy and cache policy are separate decisions. Server rendering can keep tokens off the browser and provide a complete first response, while static generation can make public product content fast to deliver. Neither makes volatile data fresh by itself. Split data by volatility and audience. Public descriptions and image references may tolerate longer reuse. Inventory, market price, cart contents, account data, and checkout state need stricter handling and may need short-lived or private caching. Include every response-changing dimension in the cache key and never reuse an authenticated or cart-specific response as shared content. Use a bounded revalidation window or on-demand invalidation when an update event can identify the affected product or route. Framework cache defaults depend on the framework version and configuration; Next.js now documents different behavior for apps with Cache Components than for the previous model. Failure mode: inventory is cached as public static content and a shopper reaches checkout after the item has sold out. The checkout must revalidate, and the UI must treat a stock change as a normal state transition with an explanation, not as a silent failure.',
    'code': '// Example policy, not a universal Next.js default.\nconst productCopy = await fetch(productUrl, {\n  next: { revalidate: 900, tags: [`product:${productId}`] }\n});\n\n// For a mutation or trusted event, invalidate the relevant tag.\nrevalidateTag(`product:${productId}`);\n\n// Keep customer and cart responses private and out of shared caches.',
    'lang': 'typescript',
   },
   {
    'name': 'Customer identity and authorization',
    'body': "A storefront can show public catalog data without a customer session, but account pages and saved addresses require an authenticated identity and server-side authorization. Keep access tokens that can change merchant data on the server. A public storefront token may have a different scope from an Admin API credential; follow the platform's current documentation and expose only the minimum capability needed. Do not place secrets in browser bundles, logs, analytics events, or cache keys. After sign-in, bind the customer's identity to the cart using the provider's supported mechanism. When the session expires, distinguish a recoverable sign-in step from an empty cart or a failed order. Failure mode: a customer ID arrives in a request body and the server uses it to retrieve an account's orders without checking the authenticated session. Derive identity from the verified session, scope the lookup on the server, and add a test where one user requests another user's identifier.",
    'code': 'async function getAccountOrders(request: Request) {\n  const session = await requireVerifiedSession(request);\n  const orders = await commerce.ordersForCustomer({\n    customerId: session.customerId,\n    token: process.env.COMMERCE_PRIVATE_TOKEN!\n  });\n  return json(orders);\n}\n\n// The browser never supplies customerId as authority.\n// Keep private tokens out of client bundles and diagnostic output.',
    'lang': 'typescript',
   },
   {
    'name': 'Webhooks, idempotency, and order reconciliation',
    'body': "Webhooks let a commerce platform notify an integration when an event occurs, but a callback is not an immutable, exactly-once business record. Delivery can be delayed, duplicated, or retried after an endpoint times out. Verify the callback using the platform's current authentication mechanism, keep a compact event identifier, and queue work that may take longer than the request budget. Make the handler idempotent. For an order update, store the event and then read the current order from the source of truth before updating a local projection. A stale webhook payload should not roll the local record backward after a newer state has already arrived. Keep correlation IDs across cart, checkout, and fulfillment so support staff can follow a single purchase without logging payment secrets. Failure mode: an inventory event is processed twice and decrements local availability two times. Deduplicate by the provider event identifier where possible, and make the state update derive from the latest authoritative inventory value rather than applying an unbounded decrement each time.",
    'code': "async function receiveWebhook(request: Request) {\n  const event = await verifyAndParseWebhook(request);\n  if (await inbox.alreadySeen(event.id)) return new Response('ok');\n  await inbox.record(event.id, event.topic);\n  await jobs.enqueue({ eventId: event.id, entityId: event.entityId });\n  return new Response('accepted', { status: 202 });\n}\n\nasync function processOrderJob(job: Job) {\n  const order = await commerce.readCurrentOrder(job.entityId);\n  await projection.upsertFromAuthoritativeOrder(order);\n}",
    'lang': 'typescript',
   },
   {
    'name': 'Observability, performance, and rollback',
    'body': "Measure the whole shopper journey, not just a homepage load. Track server response time, API latency by dependency, cache hit and invalidation behavior, cart mutation outcomes, checkout handoff failures, and order reconciliation lag. Use correlation IDs that connect a storefront request to the commerce platform and downstream job without exposing a payment token or personal data. For a checkout issue, record the cart or order identifier in a protected support log and keep the shopper-facing message short and recoverable. Rate limits and timeouts should be explicit. Apply bounded retries only where the operation is safe to repeat. A fallback can render cached public product copy or link to the platform's supported storefront, but should not fabricate stock or silently discard a cart. Keep frontend deploy and API version changes staged so a rollback is possible without losing orders already created by the commerce system. Failure mode: the custom frontend is down while the backend still accepts orders, and the operator cannot tell whether to retry. Preserve the external order identifier, reconcile from the source of truth, and make rollback steps distinguish a UI rollback from an order cancellation.",
    'code': "const requestId = crypto.randomUUID();\nlogger.info({ requestId, step: 'cart_read', latencyMs });\nmetrics.histogram('commerce_api_latency_ms', latencyMs, {\n  operation: 'cart_read', market\n});\n\n// A checkout timeout is an unknown outcome. Query by cart/order reference\n// before asking the shopper to repeat a potentially consequential action.",
    'lang': 'typescript',
   },
   {
    'name': 'SSR, SSG and edge rendering: choosing per route',
    'body': 'There are three ways to turn a product URL into HTML, and the decision belongs to each route rather than to the storefront. Static generation writes the HTML at build time, so a CDN serves a file and the origin sees nothing; it is the fastest and the most stale. Server rendering builds the HTML per request, so the response can depend on the session, the cart and the market, at the cost of an origin round trip on every view. Edge rendering runs the same request-time code at a point of presence near the shopper with a short cache in front, which is the middle: fresh enough for price and stock, fast enough for a sale. Two questions pick the mode for a route. Does the response depend on who is asking, and how stale can the data be before it misleads someone. A product description, a category list and a blog page depend on nobody and tolerate minutes, so they are static. Price, stock and delivery promise depend on the market and must be minutes fresh at worst, so they are request-time with a tagged cache. A cart, an account page and checkout depend on the session and must never be cached at all. The mistake is a single global strategy. Static everything means the add to cart button works on a sold out item until the next deploy, and server everything means the origin takes the full Black Friday load. The listing declares the strategy per route and shows the tagged fetch that makes the volatile part fresh without giving up the cache.',
    'code': 'type Strategy = \'static\' | \'isr\' | \'ssr\' | \'edge\';\n\ninterface Route {\n  path: string;\n  strategy: Strategy;\n  revalidateSeconds: number;\n  personal: boolean;\n  why: string;\n}\n\nconst ROUTES: Route[] = [\n  { path: \'/products/[handle]\', strategy: \'isr\', revalidateSeconds: 30, personal: false,\n    why: \'description and images are stable, price and stock are not\' },\n  { path: \'/collections/[handle]\', strategy: \'static\', revalidateSeconds: 3600, personal: false,\n    why: \'membership changes on merchandising, not on every view\' },\n  { path: \'/search\', strategy: \'ssr\', revalidateSeconds: 0, personal: true,\n    why: \'results depend on the query and the market\' },\n  { path: \'/cart\', strategy: \'ssr\', revalidateSeconds: 0, personal: true,\n    why: \'session state: never cache, never share\' },\n];\n\n// the volatile part of a page is fetched with a tag, so a webhook can expire it\ninterface PriceResponse { cents: number; currency: string; inStock: boolean }\n\nasync function readPrice(sku: string, market: string): Promise<PriceResponse> {\n  const res = await fetch(`https://commerce.example.com/prices/${sku}?market=${market}`, {\n    next: { revalidate: 30, tags: [`price:${sku}`, `market:${market}`] },\n  } as RequestInit);\n  if (!res.ok) throw new Error(`price lookup failed: ${res.status}`);\n  return (await res.json()) as PriceResponse;\n}\n\n// the webhook path that keeps the cache honest after a stock change\nasync function onInventoryWebhook(sku: string): Promise<string[]> {\n  return [`price:${sku}`];        // revalidateTag("price:" + sku) in the request handler\n}\n\nconst risky = ROUTES.filter((r) => r.strategy === \'static\' && r.personal);\nconsole.log(\'routes that would leak a session:\', risky.length);\nconsole.log(ROUTES.map((r) => `${r.path} -> ${r.strategy} (${r.revalidateSeconds}s)`).join(\'\\n\'));',
    'lang': 'typescript',
   },
   {
    'name': 'SEO considerations: what the storefront owes a crawler',
    'body': 'A headless storefront is a client rendered application by default, and a crawler that does not run your JavaScript sees an empty div where the product was. So the first obligation is server rendered HTML on every indexable route: the title, the description, the price, the availability and the internal links, all present in the first response. The second is that one product has one URL. Variants, facet filters, tracking parameters and market prefixes all multiply URLs, and the storefront has to declare which one is canonical, keep sitemaps honest, and decide deliberately which facets are crawlable rather than letting a filter combination create ten thousand near duplicate pages. The third is the migration, which is where headless replatforms lose traffic: every old URL needs a 301 to its new equivalent before launch, the sitemap needs resubmitting, and the old paths must keep resolving for as long as links and ads point at them. Structured data is the fourth: Product with Offer and price, BreadcrumbList, Organization, and the review markup only when reviews are actually visible on the page, because mismatched markup is a penalty rather than a bonus. And Core Web Vitals are SEO: LCP is usually the hero image, CLS usually a banner injected after paint, INP usually hydration. The mistake it prevents is the launch that 404s every legacy product URL and loses a third of organic sessions in a fortnight while everyone blames the algorithm. The listing builds the metadata and the redirect map a launch actually needs.',
    'code': "interface Product { handle: string; title: string; description: string; cents: number;\n  currency: string; inStock: boolean; image: string; breadcrumb: string[]; }\n\ninterface Head { title: string; description: string; canonical: string;\n  jsonLd: Record<string, unknown>; }\n\nfunction head(product: Product, origin: string, market: string): Head {\n  const canonical = `${origin}/${market}/products/${product.handle}`;\n  return {\n    title: `${product.title} | Example Store`.slice(0, 60),\n    description: product.description.slice(0, 155),\n    canonical,\n    jsonLd: {\n      '@context': 'https://schema.org',\n      '@type': 'Product',\n      name: product.title,\n      image: [product.image],\n      offers: {\n        '@type': 'Offer',\n        price: (product.cents / 100).toFixed(2),\n        priceCurrency: product.currency,\n        availability: product.inStock\n          ? 'https://schema.org/InStock'\n          : 'https://schema.org/OutOfStock',\n        url: canonical,\n      },\n    },\n  };\n}\n\n// the launch checklist, as data: every old path must resolve to one new path\nconst REDIRECTS: Record<string, string> = {\n  '/product/4471': '/in/products/linen-shirt',\n  '/shop/linen-shirt.html': '/in/products/linen-shirt',\n  '/category/shirts': '/in/collections/shirts',\n};\n\nfunction audit(paths: string[], redirects: Record<string, string>): string[] {\n  return paths.filter((p) => !(p in redirects));      // every miss is a 404 in waiting\n}\n\nconst product: Product = {\n  handle: 'linen-shirt', title: 'Linen shirt', description: 'Washed linen, relaxed fit.',\n  cents: 349000, currency: 'INR', inStock: false, image: 'https://cdn.example.com/ls.jpg',\n  breadcrumb: ['Home', 'Shirts'],\n};\n\nconsole.log(head(product, 'https://example.com', 'in').canonical);\nconsole.log('unmapped legacy paths:', audit(Object.keys(REDIRECTS).concat(['/old/home']), REDIRECTS));",
    'lang': 'typescript',
   },
  ],
  'worked': [
   {
    'title': 'Render a product page without freezing a stale price',
    'problem': 'A catalog page should render quickly, but price depends on market and inventory can change after the page is cached.',
    'steps': [
     {
      'text': 'Select the exact product and market context, and fetch only public fields for the page model.',
      'code': 'const product = await api.product(handle, { country: market });',
      'lang': 'javascript',
     },
     {
      'text': 'Cache public descriptive fields using a key that includes locale and market; do not share a customer-specific response globally.',
      'code': 'const key = `product:${id}:${market}:${locale}`;',
      'lang': 'javascript',
     },
     {
      'text': 'Use a shorter freshness policy for inventory or price if the platform returns them in the same query, or fetch them separately.',
      'code': "const stock = await api.inventory(id, { cache: 'private-short' });",
      'lang': 'javascript',
     },
     {
      'text': 'At cart mutation time, ask the commerce service to revalidate selected variant, price, and availability.',
      'code': 'const cart = await api.addLine(cartId, variantId, 1);',
      'lang': 'javascript',
     },
    ],
    'final': 'The page stays cacheable where the data is public, while the commerce platform remains responsible for the price and inventory accepted by the cart.',
   },
   {
    'title': 'Merge a guest cart after sign-in',
    'problem': 'A shopper adds products as a guest, signs in on another device, and should not lose valid items or see a stale total.',
    'steps': [
     {
      'text': 'Keep a guest cart reference in the session; do not trust the browser to calculate authoritative prices.',
      'code': "const guestCartId = session.get('cartId');",
      'lang': 'javascript',
     },
     {
      'text': 'After authentication, load the account cart from the commerce platform and compare lines.',
      'code': 'const accountCart = await api.getCustomerCart(session.customerId);',
      'lang': 'javascript',
     },
     {
      'text': 'Apply a documented merge rule for duplicate variants, limits, unavailable lines, and promotion eligibility.',
      'code': 'const plan = mergePolicy.plan(guestCart, accountCart);',
      'lang': 'javascript',
     },
     {
      'text': 'Submit the merge and re-read the returned cart so the interface displays the recalculated result.',
      'code': 'const merged = await api.mergeCarts(plan);\nreturn await api.getCart(merged.id);',
      'lang': 'javascript',
     },
    ],
    'final': 'The account cart is revalidated with current commerce rules, and the UI can explain if an item could not be carried over.',
   },
   {
    'title': 'Hand off a cart to current checkout',
    'problem': "A custom storefront must let a buyer review the cart while ensuring the checkout path matches the platform's current supported APIs.",
    'steps': [
     {
      'text': 'Read the cart again and let the platform recalculate totals before presenting the final handoff.',
      'code': 'const cart = await cartApi.read(cartId);\nconst refreshed = await cartApi.validateForCheckout(cart);',
      'lang': 'javascript',
     },
     {
      'text': 'Use the current platform documentation to choose the supported checkout handoff for this storefront and client type.',
      'code': 'const handoff = await checkoutApi.createSupportedHandoff(refreshed);',
      'lang': 'javascript',
     },
     {
      'text': 'Do not turn an old tutorial endpoint into a compatibility layer without checking its retirement status.',
      'code': 'if (!handoff.url) throw new CheckoutUnavailableError();',
      'lang': 'javascript',
     },
     {
      'text': "Redirect to the provider's approved checkout and retain the cart/order reference for later reconciliation.",
      'code': 'return redirect(handoff.url);',
      'lang': 'javascript',
     },
    ],
    'final': 'The browser carries a valid cart reference into the supported checkout, and the backend remains responsible for final eligibility and payment state.',
   },
   {
    'title': 'Process a repeated order webhook safely',
    'problem': 'A fulfillment worker receives the same order-created notification twice after a timeout and must not create duplicate work or roll the projection backward.',
    'steps': [
     {
      'text': "Verify the callback with the provider's documented signature or authentication mechanism before accepting it.",
      'code': 'const event = await verifyWebhook(request);',
      'lang': 'javascript',
     },
     {
      'text': 'Store the event identifier with a uniqueness constraint before queuing the job.',
      'code': 'const inserted = await inbox.insertIfNew(event.id);\nif (!inserted) return accepted();',
      'lang': 'javascript',
     },
     {
      'text': 'Queue long-running work and acknowledge only after the event is safely recorded.',
      'code': 'await jobs.enqueue({ orderId: event.entityId });',
      'lang': 'javascript',
     },
     {
      'text': 'Fetch the latest order state and idempotently upsert the local projection.',
      'code': 'const order = await commerce.readOrder(event.entityId);\nawait projection.upsert(order);',
      'lang': 'javascript',
     },
    ],
    'final': 'Duplicate delivery becomes a no-op, and the projection follows the current order instead of trusting an old callback payload.',
   },
   {
    'title': 'Invalidate a product page after a stock update',
    'problem': 'A product detail page is cached for public speed, but a stock update should not leave shoppers with a misleading buy button for an extended period.',
    'steps': [
     {
      'text': 'Tag or key the rendered product route with a stable product identifier and market.',
      'code': 'const tag = `product:${productId}:${market}`;',
      'lang': 'javascript',
     },
     {
      'text': 'Receive the trusted update event, verify it, and enqueue invalidation rather than doing long work in the callback.',
      'code': "await jobs.enqueue({ type: 'invalidate_product', productId, market });",
      'lang': 'javascript',
     },
     {
      'text': 'Invalidate the relevant route or data tag using the current framework API and avoid flushing every page.',
      'code': 'revalidateTag(tag);',
      'lang': 'javascript',
     },
     {
      'text': 'Keep checkout validation in place even if invalidation is delayed, so a stale page cannot create a false purchase promise.',
      'code': 'const current = await commerce.checkAvailability(variantId);',
      'lang': 'javascript',
     },
    ],
    'final': 'A webhook improves freshness, while the cart and checkout remain the final authority if the cache event is late.',
   },
  ],
  'mistakes': [
   {
    'title': 'Caching a cart or account page as public content',
    'wrong': "return fetch('/api/cart', { cache: 'force-cache' });",
    'right': "return fetch('/api/cart', { cache: 'no-store' });",
    'why': "A shared cache can return one shopper's cart or account data to another session. Catch this by inspecting response cache headers and testing two isolated browser sessions. Use private/no-store behavior for user-specific responses, and verify the current framework's caching semantics.",
   },
   {
    'title': 'Putting a private commerce token in browser code',
    'wrong': "const token = 'private-admin-token';\nfetch(apiUrl, { headers: { Authorization: token } });",
    'right': 'const product = await serverCommerceClient.readPublicProduct(handle);',
    'why': 'A browser bundle is visible to visitors and extensions. Catch this by searching built assets and source maps for secrets. Keep privileged tokens server-side, scope public tokens for public access, and rotate exposed credentials.',
   },
   {
    'title': "Trusting the browser's cart total",
    'wrong': 'await payment.charge({ amount: Number(localStorage.total) });',
    'right': 'const current = await commerce.validateCart(cartId);\nreturn checkout.handoff(current);',
    'why': "The browser's price may be stale, modified, or based on a different market. Catch it with a test that changes the submitted total while keeping the cart ID fixed. Let the commerce backend reprice and validate before checkout.",
   },
   {
    'title': 'Using an endpoint from an old checkout tutorial',
    'wrong': "await fetch('/old-checkout-api', { method: 'POST' });",
    'right': "// Verify the provider's current Cart API and checkout guide before release.\nconst cart = await supportedCartApi.update(cartId, lines);",
    'why': "Commerce APIs retire and migrate. Catch this with a current-version contract test and a review of the platform's migration notice. Pin supported versions and fail deployment tests when the endpoint is unsupported.",
   },
   {
    'title': 'Assuming webhooks arrive once and in order',
    'wrong': 'onWebhook(event) { projection.apply(event.payload); }',
    'right': 'onWebhook(event) { dedupe(event.id); projection.refreshFromSource(event.entityId); }',
    'why': 'Callbacks can be retried or delayed; replaying a stale payload can duplicate a side effect or overwrite newer state. Catch it by replaying the same event and sending an older event after a newer one in tests. Deduplicate and reconcile against the current record.',
   },
  ],
  'interview': [
   {
    'q': 'What does headless commerce separate, and what does it not imply?',
    'a': 'It separates the shopper-facing presentation from commerce capabilities exposed through APIs. It does not require replacing the commerce backend, and it does not guarantee a faster or more discoverable store. Explain which system owns product, price, cart, checkout, order, and identity state.',
   },
   {
    'q': 'When would you keep the platform storefront instead of building a headless one?',
    'a': 'When the packaged experience meets the business need and the team cannot justify owning custom rendering, caching, sessions, API versions, and operations. Compare the required experience, multi-surface roadmap, team capacity, checkout limitations, and ongoing support cost rather than choosing headless for novelty.',
   },
   {
    'q': 'How do you decide what to cache?',
    'a': 'Classify data by audience and volatility. Public descriptions can often tolerate longer reuse, while market price, inventory, customer data, and cart state need stricter treatment. Include response-changing context in the cache key and validate price and availability again at cart or checkout time.',
   },
   {
    'q': 'How would you make a guest cart survive sign-in?',
    'a': 'Keep a session-bound cart reference and define a merge rule for duplicate lines, quantities, discounts, and unavailable products. After sign-in, load the account cart from the commerce source, reconcile the two, and re-read the result so the UI shows recalculated totals.',
   },
   {
    'q': 'What belongs in the browser and what belongs on the server?',
    'a': 'The browser can render public catalog content and carry a limited cart reference. Privileged credentials, customer authorization, order reconciliation, and sensitive business decisions stay server-side. Never trust a client-provided customer ID or total as authority.',
   },
   {
    'q': 'How do you handle an unknown outcome after a cart or checkout timeout?',
    'a': 'Do not assume a timeout means the operation failed. Query the cart or order using a durable reference, reconcile with the platform, and only repeat a safe operation. If the state cannot be established, tell the shopper that the result is pending and provide a safe way to continue.',
   },
   {
    'q': 'Why are webhooks not a source of final order truth?',
    'a': 'A webhook is a notification that an event occurred, not necessarily a complete, current snapshot. Delivery can be repeated or delayed. Verify it, deduplicate the event, enqueue long work, and fetch the current order from the source of truth before updating a projection.',
   },
   {
    'q': 'How would you detect stale inventory in a headless storefront?',
    'a': 'Track cache age, inventory refresh lag, cart rejections, and checkout availability changes. Use a freshness policy appropriate to the product, invalidate by product or market after trusted updates, and keep final validation in the commerce system. Test the flow with delayed invalidation.',
   },
   {
    'q': 'A storefront loads quickly but checkout conversion drops after a release. What do you inspect?',
    'a': 'Compare funnel steps and segment by market, device, release, API latency, and checkout error. Check whether cart totals or authentication handoff changed, and correlate the browser request with provider records. Roll back the frontend if the backend orders are healthy, while reconciling any in-flight carts before retrying.',
   },
   {
    'q': 'What operational plan do you need before launch?',
    'a': 'Define API version policy, secrets handling, cache invalidation, webhook verification and retry, reconciliation, dashboards, support identifiers, rollback, and fallback behavior. Separate a frontend rollback from cancellation of orders already created by the commerce backend.',
   },
  ],
  'practice': [
   {
    'task': "Design a product page with public description, market price, stock state, and a buyer-specific discount. Mark each field's source of truth, cache class, cache key dimensions, and revalidation point.",
    'good': 'A good answer separates shared descriptive content from volatile and personalized values, includes locale/market where they alter a response, keeps buyer-specific content private, and revalidates price and stock before cart or checkout. It names the fallback shown when a value cannot be refreshed.',
   },
   {
    'task': 'Specify a guest-cart merge for a buyer who signs in on a second device. Define line identity, duplicate handling, quantity caps, unavailable products, promotion rules, and the response shown when the merge cannot complete.',
    'good': 'A good answer loads both carts from the commerce platform, applies a deterministic policy, submits one supported merge operation or a safe sequence, and rereads the final cart. It does not accept a browser-submitted total or silently lose unavailable lines.',
   },
   {
    'task': 'Build a webhook inbox for order changes. Define authentication, event ID uniqueness, queue behavior, retries, source-of-truth refresh, idempotent projection update, and a manual reconciliation view.',
    'good': 'A good answer verifies the callback, records a unique event key, acknowledges after durable receipt, moves long work to a queue, fetches current order state, and makes updates repeatable. It records correlation IDs without storing payment secrets.',
   },
  ],
  'next': [
   [
    'Shopify headless overview',
    'https://shopify.dev/docs/storefronts/headless/overview',
   ],
   [
    'Shopify Storefront API',
    'https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api',
   ],
   [
    'Shopify Cart API migration',
    'https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api/cart/migrate-to-cart-api',
   ],
   [
    'BigCommerce headless overview',
    'https://docs.bigcommerce.com/developer/docs/storefront/headless/overview',
   ],
   [
    'Next.js caching',
    'https://nextjs.org/docs/app/getting-started/caching',
   ],
  ],
 }


VIDEOS = {
 "The headless boundary and service ownership": {"id": "A1zZxoqgBKw", "title": "What is Headless Commerce?", "channel": "Shogun", "length": "1:22", "views": "14,603", "why": "A minute and a half on what the boundary actually is, which is a better use of time than most of the longer explainers. Vendor channel, so read it for the definition, not the recommendation."},
 "Catalog, variants, and price context": {"id": "mP6m9Yq0rS8", "title": "What is Composable Commerce (and how does MACH compare)?", "channel": "Going Headless with John", "length": "6:54", "views": "10,237", "why": "Explains why the catalogue, the price book and the storefront are separate services with separate ownership, which is the idea underneath variants and price context."},
 "Cart state, identity, and guest sessions": {"id": "kKZ_-9tM6dg", "title": "Beyond the Shopify Storefront: Headless Commerce Considerations", "channel": "Netlify", "length": "9:51", "views": "5,117", "why": "The most honest video in this set about what you take on when you leave the hosted storefront, including the state that used to live in a cookie you did not manage."},
 "Checkout and payment handoff": {"id": "-FCmSvKwQGs", "title": "Get to Know Headless Commerce & Plan Your Headless Commerce Implementation", "channel": "Manoj Tech Solution", "length": "1:48", "views": "116", "why": "Short and planning-focused, and it does name checkout as the part that decides the architecture. Very small channel, so pair it with the payment provider's own docs."},
 "Caching, rendering, and freshness": {"id": "ZttAJgE_wSE", "title": "JARGON BUSTED: Breaking down Modern (Composable) eCommerce in to lay terms", "channel": "SwiftOtter: eCommerce, B2B and AI", "length": "14:11", "views": "112", "why": "Cuts through the vocabulary and gets to the operational consequences, freshness among them. Small channel and small numbers, but it is one of the few that discusses the trade rather than the pitch."},
 "Customer identity and authorization": {"id": "06kR8N2L8CU", "title": "What is the Difference between Headless Commerce, MACH and Composable Commerce?", "channel": "Elastic Path Software", "length": "3:18", "views": "711", "why": "Useful for the vocabulary that decides where identity lives in a MACH stack. Vendor content, so treat the architecture claims as a position rather than a fact."},
 "Webhooks, idempotency, and order reconciliation": {"id": "kGvWtkLS_Xw", "title": "Decoding the Future: Headless vs MACH vs Composable Architecture Explained!", "channel": "Royal Cyber Inc", "length": "4:51", "views": "220", "why": "Explains the event-driven backbone a composable stack depends on, which is where webhooks and reconciliation come from. Small channel, conceptual rather than code."},
 "Observability, performance, and rollback": {"id": "rhE7DYUnj5Y", "title": "Composable Commerce with Shopware 6: MACH Architecture & Best Practices", "channel": "Shopware | Scalable Flexible Ecommerce Platform", "length": "25:39", "views": "123", "why": "The closest thing to a practitioner talk on running a composable stack: deployment, performance and what breaks in production. Vendor channel with a small audience, so weigh it accordingly."},
}
DIAGRAMS = {
    "concept": {
        "The headless boundary and service ownership": {
            "svg": '<svg viewBox="0 0 760 220" role="img" aria-label="Storefront calls a commerce platform while owned state remains authoritative"><rect x="18" y="60" width="185" height="92" rx="10" fill="#e0e6ef" stroke="#3c3328"/><text x="110" y="96" text-anchor="middle" font-size="16">Storefront</text><text x="110" y="121" text-anchor="middle" font-size="13">render and interaction</text><path d="M203 106h67" stroke="#b13d1e" stroke-width="3"/><path d="m262 98 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="275" y="40" width="205" height="132" rx="10" fill="#dfe9df" stroke="#3c3328"/><text x="377" y="78" text-anchor="middle" font-size="16">Commerce platform</text><text x="377" y="105" text-anchor="middle" font-size="13">catalog, cart, checkout</text><text x="377" y="130" text-anchor="middle" font-size="13">price and order authority</text><path d="M480 106h67" stroke="#b13d1e" stroke-width="3"/><path d="m539 98 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="552" y="60" width="190" height="92" rx="10" fill="#efe8d8" stroke="#3c3328"/><text x="647" y="96" text-anchor="middle" font-size="16">Buyer session</text><text x="647" y="121" text-anchor="middle" font-size="13">limited reference</text></svg>',
            "caption": "The storefront renders the experience, while the commerce platform remains authoritative for cart and order decisions.",
            "steps": [
                {"box": "Storefront", "does": "Renders product and interaction views", "sends": "Requests with market or session context", "breaks": "A cached response can outlive the data it describes"},
                {"box": "API boundary", "does": "Maps frontend needs to commerce operations", "sends": "Narrow queries and validated mutations", "breaks": "An unscoped token or oversized query increases exposure and fragility"},
                {"box": "Commerce platform", "does": "Owns catalog rules, cart validity, checkout, and orders", "sends": "Authoritative result or a typed failure", "breaks": "A stale client assumption can be rejected at the cart boundary"},
                {"box": "Buyer session", "does": "Carries only the identity or cart reference needed by the request", "sends": "A session-bound reference", "breaks": "A customer ID from the browser is not authentication"}
            ]
        },
        "Webhooks, idempotency, and order reconciliation": {
            "svg": '<svg viewBox="0 0 760 220" role="img" aria-label="Webhook event is verified, deduplicated, queued, and reconciled"><rect x="18" y="62" width="150" height="90" rx="10" fill="#efe8d8" stroke="#3c3328"/><text x="93" y="98" text-anchor="middle" font-size="15">Webhook</text><text x="93" y="122" text-anchor="middle" font-size="12">untrusted request</text><path d="M168 107h43" stroke="#b13d1e" stroke-width="3"/><path d="m205 99 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="217" y="62" width="145" height="90" rx="10" fill="#f4dfd8" stroke="#3c3328"/><text x="289" y="98" text-anchor="middle" font-size="15">Verify + dedupe</text><text x="289" y="122" text-anchor="middle" font-size="12">unique event ID</text><path d="M362 107h43" stroke="#b13d1e" stroke-width="3"/><path d="m399 99 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="411" y="62" width="145" height="90" rx="10" fill="#dfe9df" stroke="#3c3328"/><text x="483" y="98" text-anchor="middle" font-size="15">Queue worker</text><text x="483" y="122" text-anchor="middle" font-size="12">bounded retries</text><path d="M556 107h43" stroke="#b13d1e" stroke-width="3"/><path d="m593 99 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="605" y="62" width="145" height="90" rx="10" fill="#e0e6ef" stroke="#3c3328"/><text x="677" y="98" text-anchor="middle" font-size="15">Reconcile</text><text x="677" y="122" text-anchor="middle" font-size="12">current order</text></svg>',
            "caption": "Treat callbacks as repeatable notifications and refresh the current order before changing a local projection.",
            "steps": [
                {"box": "Webhook request", "does": "Notifies the application that a commerce event may have occurred", "sends": "Event ID and entity reference", "breaks": "A request may be delayed or delivered more than once"},
                {"box": "Verify and dedupe", "does": "Checks the platform's documented authenticity mechanism and claims a unique event key", "sends": "One accepted event", "breaks": "Trusting unverified payloads invites spoofed state changes"},
                {"box": "Queue worker", "does": "Performs bounded work outside the short request handler", "sends": "A job with a durable entity reference", "breaks": "A retry without idempotency can duplicate a side effect"},
                {"box": "Reconcile", "does": "Reads the current order from the source of truth", "sends": "Current projection update", "breaks": "Applying a stale payload can roll back a newer state"}
            ]
        }
    }
}

COMPANY = [
    {
        "title": "Regional grocery storefront",
        "context": "A regional grocery retailer wants a custom product discovery experience across web and kiosk. The commerce service still owns product, pricing, cart, checkout, and order rules. This is a sector deployment pattern, not a case study of a named retailer.",
        "flow": [
            {"step": "Select the market and fulfillment area before querying the catalog so the page shows the correct catalog context.", "code": "const context = { marketId, fulfillmentZone };", "lang": "typescript"},
            {"step": "Fetch public product descriptions and variants through a narrow storefront query, then build a small view model.", "code": "const product = await store.product(handle, context);", "lang": "typescript"},
            {"step": "Cache descriptive content by product and market, but keep volatile availability and customer-specific values out of shared cache.", "code": "const cacheKey = `product:${product.id}:${context.marketId}`;", "lang": "typescript"},
            {"step": "Create a cart in the commerce platform and persist its scoped reference in the buyer session.", "code": "const cart = await store.createCart({ marketId: context.marketId });", "lang": "typescript"},
            {"step": "Revalidate the cart and stock when the shopper requests checkout, then hand off to the supported checkout path.", "code": "const checkout = await store.prepareCheckout(cart.id);", "lang": "typescript"},
            {"step": "Verify order webhooks, deduplicate events, and fetch the latest order before updating fulfillment state.", "code": "await jobs.enqueue({ orderId: event.entityId, eventId: event.id });", "lang": "typescript"},
            {"step": "Watch cart rejection, API latency, and stale-cache indicators by market, while keeping order references available for support.", "code": "logger.info({ requestId, cartId: cart.id, step: 'checkout' });", "lang": "typescript"}
        ],
        "failures": [
            {"what": "A shelf page displays stock after the inventory has reached zero.", "why": "The cache policy treated inventory as durable product copy and did not invalidate by market or fulfillment area.", "fix": "Separate inventory from long-lived description data, invalidate using a trusted change event, and require checkout to revalidate availability."},
            {"what": "A guest sees another buyer's cart after opening a shared kiosk session.", "why": "The cart reference lived in reusable local storage without a session reset or identity boundary.", "fix": "Bind cart references to a short-lived server session, clear kiosk state between buyers, and test consecutive shoppers on the same device."},
            {"what": "A webhook retry duplicates an order handoff to fulfillment.", "why": "The worker applied every callback as a new side effect and trusted the event payload as exactly-once.", "fix": "Verify and deduplicate by event ID, use an idempotent fulfillment key, and reconcile current order state before dispatch."}
        ],
        "question": "How does the storefront distinguish a stale display from an order the platform has already accepted?"
    },
    {
        "title": "Multi-region apparel storefront",
        "context": "A multi-region apparel business needs different language, currency, and product options while using a custom frontend. The platform owns price and order eligibility. The example illustrates a sector pattern without naming a company.",
        "flow": [
            {"step": "Resolve locale and market from the request using a trusted route or user selection, not an unvalidated query string.", "code": "const market = resolveMarket(request);", "lang": "typescript"},
            {"step": "Fetch product descriptions and variant identifiers under the selected market context.", "code": "const product = await api.product(handle, { market });", "lang": "typescript"},
            {"step": "Render localized content and include market in any cache key that changes price or availability.", "code": "const key = `page:${handle}:${market.id}:${locale}`;", "lang": "typescript"},
            {"step": "Keep customer identity and account credentials on the server, then request only the order fields the account page needs.", "code": "const customer = await requireSession(request);", "lang": "typescript"},
            {"step": "Create or update the cart through the storefront API and let the platform recalculate promotions and price.", "code": "const cart = await api.updateCart(cartId, variantLines);", "lang": "typescript"},
            {"step": "Hand off to the current supported checkout and keep the reference needed to reconcile a return or timeout.", "code": "return redirect(cart.checkoutUrl);", "lang": "typescript"},
            {"step": "Run one synthetic purchase path per market and alert on checkout failures or unexpected price changes.", "code": "metrics.count('checkout_handoff', { market: market.id });", "lang": "typescript"}
        ],
        "failures": [
            {"what": "An EU buyer sees the price or language selected for a different region.", "why": "Market and locale were not included in the data request or cache key.", "fix": "Resolve and validate market context, include every response-changing dimension in cache keys, and compare the displayed cart against the platform's recalculated result."},
            {"what": "A privileged token appears in a browser bundle after deployment.", "why": "A server-only credential was imported into code that is compiled for the client.", "fix": "Keep private token calls in server-only modules, inspect production assets and source maps for secrets, and rotate a leaked credential."},
            {"what": "A buyer returns from a checkout handoff but the UI shows the order as failed.", "why": "The browser timed out or lost a response after the platform accepted the order.", "fix": "Keep the cart or order reference, query the source of truth, and report an unknown/pending state until reconciliation confirms the outcome."}
        ],
        "question": "Which data can be shared across regions, which needs a private or market-specific cache, and how is that proven in a release?"
    }
]

PROJECTS = [
    {
        "title": "A market-aware catalog storefront",
        "brief": "Render a small product catalogue from a commerce API with locale and market context, a clear price freshness policy, and accessible loading and failure states.",
        "time": "A weekend",
        "stack": "Next.js or another server-rendering framework, commerce Storefront API, TypeScript",
        "steps": [
            {"text": "Define a product view model and label which values are public, volatile, or customer-specific.", "code": "type ProductView = { id: string; title: string; price: string };", "lang": "typescript"},
            {"text": "Create a server-side client that requests only public catalog fields with an explicit market.", "code": "const product = await api.product(handle, { market });", "lang": "typescript"},
            {"text": "Set cache keys and freshness separately for description, price, and stock.", "code": "const key = `product:${id}:${market.id}`;", "lang": "typescript"},
            {"text": "Add tests for a market switch, a missing variant, and an unavailable inventory result.", "code": "// Ensure market context does not reuse a prior response.", "lang": "text"}
        ],
        "done": ["Product page uses a narrow API query.", "Market and locale are reflected in the correct cache scope.", "No private token is in browser assets.", "Stock and price are revalidated before a cart mutation.", "Errors show a safe, useful state rather than fabricated availability."],
        "learn": "Storefront API modeling, cache policy, and source-of-truth boundaries."
    },
    {
        "title": "A persistent guest cart and checkout handoff",
        "brief": "Build a guest cart flow that preserves a cart reference across pages, reconciles timeouts, and hands off to a currently supported checkout path.",
        "time": "3 to 5 days",
        "stack": "TypeScript, commerce Cart API, server session store",
        "steps": [
            {"text": "Create a cart on the server and store only the scoped cart reference in the buyer session.", "code": "session.set('cartId', cart.id);", "lang": "typescript"},
            {"text": "Add update and remove operations with explicit line identity and quantity limits.", "code": "await cartApi.updateLine(cartId, lineId, quantity);", "lang": "typescript"},
            {"text": "Reconcile unknown operation outcomes by rereading the cart before retrying.", "code": "const current = await cartApi.read(cartId);", "lang": "typescript"},
            {"text": "Prepare the supported checkout handoff using current cart state and display a recovery path if it fails.", "code": "const handoff = await checkoutApi.prepare(current);", "lang": "typescript"}
        ],
        "done": ["Cart state survives navigation but not another buyer's session.", "Duplicate lines follow a documented policy.", "A timeout does not cause an unsafe duplicate mutation.", "Checkout eligibility is recalculated by the platform.", "Tests cover guest, signed-in, expired, and unavailable cart states."],
        "learn": "Session ownership, cart mutation semantics, and checkout boundaries."
    },
    {
        "title": "An idempotent order webhook consumer",
        "brief": "Receive order notifications, verify them, place accepted events in an inbox and queue, and reconcile current state before updating a local fulfillment view.",
        "time": "3 to 4 days",
        "stack": "Node.js, queue, database uniqueness constraint, commerce API",
        "steps": [
            {"text": "Verify requests using the provider's documented webhook authentication method.", "code": "const event = await verifyWebhook(request);", "lang": "javascript"},
            {"text": "Record the provider event identifier with a uniqueness constraint before acknowledging it.", "code": "const firstDelivery = await inbox.insertIfNew(event.id);", "lang": "javascript"},
            {"text": "Enqueue work and return promptly after durable receipt.", "code": "if (firstDelivery) await queue.publish(event.entityId);", "lang": "javascript"},
            {"text": "Refresh the current order and idempotently update the projection.", "code": "await projection.upsert(await api.currentOrder(event.entityId));", "lang": "javascript"}
        ],
        "done": ["Invalid signatures are rejected.", "Repeated event IDs do not enqueue duplicate work.", "Delayed or stale payloads do not roll back current order state.", "Failures retry with a bounded policy and alert when stuck.", "Support can locate an order by a safe correlation identifier."],
        "learn": "Webhook verification, deduplication, queue work, and reconciliation."
    }
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "system design", "debugging", "system design", "debugging", "debugging", "system design"]
