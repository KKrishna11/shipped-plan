from diagrams import chain, steps

PAGE = {
  'title': 'Shopify',
  'standfirst': "Shopify development connects a merchant's catalog and operations to a storefront, checkout, and supporting apps. Learn the product model, themes, APIs, inventory, orders, and the security boundaries that keep customer data and commerce decisions in the right place.",
  'what': {
    'plain': 'Shopify is a commerce platform with products, variants, inventory, checkout, orders, and storefronts. Developers can customize themes, build apps, connect operational systems, or create headless storefronts. Each surface has its own extension model and API. The GraphQL Admin API is the main API for apps that work with merchant data, while the Storefront API supports buyer-facing storefronts and carts. Shopify Checkout owns the final purchase flow. A cart is an estimate of purchase intent, not a committed order or a reserved inventory promise.',
    'picture': 'A merchant creates a product with sizes and colors, tracks inventory at locations, displays variants in a theme, and lets a buyer add a variant to a cart. The buyer proceeds to Shopify Checkout, where the platform rechecks availability and completes the order. An app may receive a webhook and update another system, but it must verify that event and handle duplicates safely.',
    'aside': 'Separate merchant data, buyer-facing data, checkout, and fulfillment. Each has a different owner, permission boundary, and source of truth.',
  },
  'why': {
    'problem': "Commerce features affect catalog accuracy, shopper trust, order handling, inventory, and personal data. A useful implementation fits Shopify's product model and extension points instead of bypassing them with a second inventory database or a fragile theme hack.",
    'before': 'An early storefront can show products from hard-coded JSON and add items to a local cart. That stops being reliable when there are product variants, multiple locations, discounts, tax and shipping decisions, customer accounts, or real order fulfillment. Shopify provides structured APIs and managed checkout, but developers still have to respect access scopes, versioned APIs, and supported extension points.',
    'aside': 'Build the smallest feature that uses the correct Shopify surface, then test the state and permission boundaries that surround it.',
  },
  'concepts': [
    {
      'name': 'Products, variants, and the catalog model',
      'body': r"""A Shopify product describes a good or service and can include a title, description, media, options, and other merchandising data. A variant represents one purchasable combination of options such as size or color. Storefronts render variants, not only a generic product. Inventory and a SKU are associated with the sellable variant and its inventory item, so one product can have several separately tracked choices. Collections organize products for navigation and discovery. Model product options deliberately: a product with dozens of near-duplicate records is harder to update than one product with the intended variants. The GraphQL Admin API exposes product data behind granted access scopes, and a public storefront should not receive a merchant Admin token.

Failure mode and diagnosis: the page shows a product but the selected option has the wrong price or stock. Trace the selected variant ID from the option control to the Storefront API response and inventory state. Check that the theme does not submit a product ID where the cart expects merchandise for a specific variant. Use test fixtures for every option combination and compare SKU, price, availability, and media. If a product edit changes options, verify existing variant references and integrations before updating code. A product title can look correct while the selected variant is wrong. Keep internal merchandising fields separate from buyer-facing copy and request only the fields the storefront needs.

When a catalog has multiple choices, test the customer path as a sequence: product, selected options, variant, cart line, and checkout. A selector can display the right text but submit the wrong ID, so inspect the cart result rather than judging by the page. Keep product copy, internal SKU, barcode, variant ID, and inventory item distinct. If the merchant edits options, rebuild the fixtures and verify any integration that matches on a handle or SKU. Use structured identifiers for synchronization, and keep the storefront display separate from the source-of-truth record.
""",
      'code': r"""Product: Trail Shell
Options: Size, Color
Variant A: Small / Blue, SKU TS-S-BLUE
Variant B: Medium / Blue, SKU TS-M-BLUE
Test each variant ID, price, selected option, and availability before release.
""",
      'lang': 'text',
    },
    {
      'name': 'Themes, Liquid, sections, and templates',
      'body': r"""A Shopify theme controls storefront layout and presentation. Its files are organized into layouts, templates, sections, snippets, assets, and configuration. Liquid renders theme data into markup. JSON templates and section groups let merchants assemble page layouts through the theme editor, while section schemas and blocks describe configurable content. A section can be reused across a product or collection page, and an app block can expose app content in a supported section without asking a merchant to edit theme code. Theme files should keep business data in Shopify and presentation logic in the theme. Use the Shopify CLI and a development theme to preview a change before publishing it.

Failure mode and diagnosis: an edit appears on one product page but breaks another template or removes a merchant's section configuration. Identify whether the affected file is a layout, JSON template, section, snippet, asset, or config. Reproduce the issue on a development theme with representative products and empty or unusual data. Check Liquid conditions and schema defaults, then compare the rendered page at desktop and mobile widths. Before replacing a live theme file, preserve the previous version and test the merchant's saved JSON template. A theme is part of a merchant's operating surface, so do not treat a visual change as harmless until navigation, accessibility, and purchase paths still work.

A theme section should make configuration choices explicit and avoid assuming every product has every field. Liquid templates render data but do not validate an operational promise. Check the empty image, long title, unavailable variant, translated label, and mobile layout. Keep interactive controls keyboard accessible and expose the selected option to assistive technology. Preview changes in a development theme, compare the saved JSON template, and publish only after a representative set of templates works. If an app block is unavailable, confirm the section supports app blocks instead of duplicating the app's content directly in the theme.
""",
      'code': r"""Theme outline:
layout/theme.liquid
templates/product.json
sections/main-product.liquid
sections/featured-collection.liquid
snippets/price.liquid
assets/product.js
config/settings_schema.json
Keep merchant-configurable choices in section schema and test the rendered template with real-shaped sample data.
""",
      'lang': 'text',
    },
    {
      'name': 'Storefront API and headless commerce',
      'body': r"""A headless storefront uses a custom web or mobile front end with Shopify commerce services behind it. The Storefront API supports buyer-facing catalog and cart operations. Customer Account API handles logged-in buyer data with its own authentication model. The Admin API is for merchant-authorized app operations and should stay on a trusted server. A headless architecture gives more control over the presentation layer but also makes the team responsible for routing, caching, localization, accessibility, SEO, cart persistence, and safe checkout handoff. Use the API designed for the caller. A public Storefront token can be used in supported public-client flows; a private token belongs on a server and must not be shipped in browser code.

Failure mode and diagnosis: a headless page works for the developer but leaks a private token or shows stale catalog data. Inspect the network panel and built JavaScript for Admin credentials, test with a public client, and compare cached product data with the current storefront response. Keep buyer identity and customer account operations on their documented path. Clear or revalidate cache after a product or availability change where freshness matters. A headless front end does not own checkout pricing, payment, or inventory reservation just because it displays a cart. Trace the final checkout URL and explain which system owns the final amount and order.

Choose the API by caller and trust boundary. The Storefront API serves buyer-facing data; the Customer Account API serves logged-in buyer operations; the Admin API belongs to an installed app with merchant-granted scopes. Keep private tokens on a server and public tokens in the client only where the API documents that use. Test caching against product and market changes, and avoid returning customer data to public pages. For a headless site, the team also owns routing, canonical URLs, search discoverability, accessible forms, cart persistence, and failure states that a standard theme may already provide.
""",
      'code': r"""# Query a buyer-facing cart through the Storefront API
# Keep a private storefront token on a server, never in browser assets.
POST /api/{version}/graphql.json
{
  "query": "mutation CreateCart($input: CartInput) { cartCreate(input: $input) { cart { id checkoutUrl } userErrors { field message } } }",
  "variables": { "input": { "lines": [{ "merchandiseId": "gid://shopify/ProductVariant/123", "quantity": 1 }] } }
}
""",
      'lang': 'json',
    },
    {
      'name': 'Carts, checkout, and purchase boundaries',
      'body': r"""A cart represents merchandise a buyer intends to purchase and an estimated cost during a session. It can include lines, buyer identity, delivery choices, attributes, and a checkout URL. The total can change before checkout as shipping, discounts, taxes, address, and availability are considered. Use Shopify Checkout to complete the supported purchase flow, and use the URL returned by the cart when the buyer is ready. Do not represent an estimated cart as a paid order or a confirmed inventory hold. Shopify Help describes inventory checks during checkout and says stock is held only when the customer submits payment information; a failed payment releases the hold.

Failure mode and diagnosis: a custom cart says an item is available but checkout rejects it or shows a different total. The stock or delivery context changed, or the cart estimate was treated as final. Reconcile the cart lines and buyer identity, send the shopper to checkout, and present errors from the authoritative response. Avoid promising a reserve time unless a separate supported contract confirms it. Test payment failure, out-of-stock variants, changed shipping details, and invalid discount codes. Keep card entry and payment processing inside supported checkout surfaces. A front-end calculation is not proof of the amount Shopify will charge.

Checkout customizations have their own extension and plan constraints. A Checkout UI extension can add supported UI at documented targets; Shopify Functions add server-side logic at supported decision points. Some checkout targets are limited by plan, and the available targets change over time. Check current documentation for the merchant's plan and target before designing a feature around it.

A cart can estimate cost and carry buyer context, but final checkout may recompute availability and amount. Show a useful message when the cart changes, when shipping cannot be calculated, or when a variant becomes unavailable. The platform-hosted checkout is the boundary for sensitive payment entry unless a supported payment integration explicitly applies. Do not create a fake order from a cart response. Wait for the authoritative order result or event, and make customer-facing confirmation depend on that result. Test retry and refresh behavior so a double click does not create duplicate lines or a misleading success state.
""",
      'code': r"""Checkout handoff:
1. Add the selected variant ID to the cart.
2. Read back cart lines and estimated cost.
3. Show that the total is an estimate until checkout.
4. Direct the buyer to checkout URL from the cart.
5. Let Shopify Checkout validate availability and payment.
6. Handle an order event only after verifying the resulting event.
""",
      'lang': 'text',
    },
    {
      'name': 'GraphQL Admin API and access scopes',
      'body': r"""The GraphQL Admin API is the primary API for most new Shopify apps that read or change merchant data such as products, orders, customers, inventory, and metafields. A request is authenticated as an app with an access token and scopes granted by a merchant. Use the smallest set of scopes required by shipped features. Query only needed fields, paginate connections, and inspect GraphQL errors and user errors separately from HTTP status. The REST Admin API is marked legacy in current Shopify developer docs. Storefront and Customer Account APIs serve different buyer-facing use cases and do not replace Admin permissions.

Failure mode and diagnosis: a GraphQL request returns HTTP 200 but the intended mutation did not happen. Inspect the `errors` and mutation `userErrors`, check the input IDs and scope, and read the object back before advancing an integration checkpoint. A field can be unavailable for the selected API version, a permission can be missing, or the merchant can have changed the app's scopes. Keep the API version pinned in app configuration, review Shopify's current version schedule, and test migrations in a development store. Do not use an Admin token in theme JavaScript. Redact tokens and protected customer data from logs. For every write, define whether it can be retried safely and whether the mutation is idempotent.

Use GraphQL Admin API queries and mutations that are scoped to the feature, request only needed fields, and paginate large connections. A response may contain top-level GraphQL errors or mutation user errors even when the HTTP request succeeded. Check both before changing a sync checkpoint. Pin the API version in app configuration, read current changelog notes before upgrading, and keep a test store for version migration. Use stable Shopify IDs instead of matching only on a product title. If a write can be retried, understand whether it is idempotent or store a request key and verify the resulting object before replaying it.
""",
      'code': r"""# Server-side GraphQL Admin API request sketch
POST $SHOPIFY_ADMIN_GRAPHQL_ENDPOINT
Authorization: Bearer $SHOPIFY_ADMIN_ACCESS_TOKEN

query ProductsForSync($first: Int!, $after: String) {
  products(first: $first, after: $after) {
    nodes { id title handle }
    pageInfo { hasNextPage endCursor }
  }
}
# Keep token values in a secret store and request only required scopes.
""",
      'lang': 'text',
    },
    {
      'name': 'Webhooks, HMAC verification, and duplicate delivery',
      'body': r"""Shopify webhooks notify an app about events such as orders or inventory changes, which can be more efficient than repeatedly polling an API. Subscriptions can be declared in the app configuration or through the Admin API. A delivery includes headers and a payload. Verify the webhook HMAC against the raw request body before trusting its contents, and use the webhook ID to detect duplicate deliveries. Store only the fields needed for the downstream task. Persist an event or queue it quickly, then process it with an idempotent worker. A webhook is a signal to read or update state, not automatically a complete event-sourced history of every business fact.

Failure mode and diagnosis: a downstream order is processed twice or the webhook endpoint accepts unverified data. Confirm signature validation uses the exact raw body and the app's secret, record the event ID, and make duplicate handling explicit. Compare the delivery with an Admin API read when the payload lacks a field the business action needs. Track retry or failed-delivery logs in the app, alert on a growing backlog, and provide a replay path that does not double-ship or double-credit. Never rely on IP allowlists or a plausible shop domain as a substitute for HMAC verification. Avoid long-running work in the request handler; acknowledge only after durable acceptance according to the endpoint's contract.

Webhook handlers should be fast and durable. Verify the signature on raw bytes before parsing; reject invalid signatures without returning details that help an attacker. Use the webhook ID to prevent duplicate work, and make downstream actions safe to retry. Queue an event before acknowledging it according to the documented contract. Store a minimal event record and avoid full customer payloads in application logs. Monitor queue age and repeated processing failures, and provide an operator path to replay or dead-letter a stuck event. A webhook topic is a trigger to reconcile state, not an exactly-once database transaction.
""",
      'code': r"""Webhook handler outline:
1. Read raw request bytes.
2. Verify X-Shopify-Hmac-Sha256 using the app secret.
3. Reject invalid signatures.
4. Check X-Shopify-Webhook-Id against the idempotency store.
5. Persist accepted event metadata and enqueue work.
6. Return the documented acknowledgment; process safely in a worker.
""",
      'lang': 'text',
    },
    {
      'name': 'Inventory, locations, and stock states',
      'body': r"""Shopify inventory is associated with inventory items and locations, not only a product title. A location represents where stock can be stored or fulfilled. Inventory APIs expose states such as available and incoming, with other states used for stock already committed, damaged, or otherwise unavailable. The exact quantities, scopes, and mutations depend on the current API version and inventory model. A merchant can adjust a count, move stock, or manage several locations. A customer-facing storefront needs a clear availability rule, while an operations app needs to preserve location and state information. Do not sum every number that appears in an inventory response and call it available to sell.

Failure mode and diagnosis: a storefront says stock is available at the wrong location or an app's total differs from the merchant's count. Trace the variant to its inventory item, inspect the location assignment and quantity state, then compare the action with the merchant's fulfillment settings. Keep the reason, source, and location with adjustments. Test transfers and reservations with a small fixture before writing inventory across multiple locations. When the API version changes, review any new or deprecated inventory representation rather than copying old REST examples. A stock count is an operational reconciliation, not a purchase order. Expose freshness so users can distinguish a recent count from a delayed sync.

Inventory availability depends on the location, the variant, the quantity state, and the checkout moment. Distinguish incoming from available stock and include the timestamp of a sync when an external warehouse is involved. A product page may need a conservative availability message if the latest inventory event is delayed. Before an adjustment, preserve the reason, location, and source event. Test two locations, a transfer in progress, and an order that consumes a quantity. A single summed number can conceal a local stockout or an item that is already committed elsewhere.
""",
      'code': r"""Inventory review questions:
- Which variant and inventory item does this line reference?
- Which locations can fulfill it?
- Which quantity state represents sellable stock here?
- Is the value stale or reserved by an active checkout?
- What action changes the count, and how is it audited?
""",
      'lang': 'text',
    },
    {
      'name': 'Orders, fulfillment, and app extensions',
      'body': r"""An order records a purchase, while fulfillment orders represent work expected to be fulfilled from a location or service. One order can have more than one fulfillment order, delivery method, or location. Shopify creates fulfillment orders as part of order processing; apps should use the supported actions and access scopes rather than manually inventing a fulfillment state. Order management apps may need protected customer data approval. Checkout UI extensions and Shopify Functions add behavior at supported points, but their availability depends on extension target, feature status, and merchant plan. Theme app blocks add content in theme sections without requiring a merchant to edit theme files.

Failure mode and diagnosis: a fulfillment app assumes one order equals one package and marks every line shipped after receiving one carrier update. Inspect all fulfillment orders, line items, assigned locations, and supported actions. Match an event to the correct fulfillment order and make partial fulfillment explicit. If an extension is missing from a merchant's checkout editor, confirm the extension target, app installation, current plan, API version, and current platform support before rewriting the feature. Keep app configuration and scopes in source control, but never commit secrets. Test a multi-location order and a partial shipment in a development store. Let the platform's order state remain authoritative and reconcile external carrier status as a separate signal.

Order management has multiple state machines: order payment and fulfillment work are related but not identical. A fulfillment order represents work for a location or service and an order can have more than one. Inspect supported actions and line quantities before marking anything fulfilled. When checkout extensions or Shopify Functions are used, confirm target availability, merchant plan, access scopes, and feature state from current docs. Keep extension logic small and test what the buyer sees on the relevant checkout step. Do not assume a tutorial from a previous API version still works unchanged.
""",
      'code': r"""Order handling sketch:
Order -> fulfillment orders by assigned location -> fulfillment line items -> carrier update
For each fulfillment order, inspect supported actions and remaining quantities.
Do not mark unrelated locations or unshipped lines complete.
""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A product page shows the wrong variant after selection',
      'problem': 'The shopper chooses Medium / Blue, but the cart contains Small / Blue and the price or availability is wrong.',
      'steps': [
        {
          'text': 'Inspect the product options and the exact variant ID selected by the form.',
          'code': r"""Product: Trail Shell
Selected options: Medium, Blue
Expected variant: TS-M-BLUE
""",
          'lang': 'text',
        },
        {
          'text': 'Read the cart line after adding the item and compare its merchandise ID, quantity, and displayed selection.',
          'code': r"""Check: cart line merchandiseId matches selected variant
Check: price and availability belong to that variant
""",
          'lang': 'text',
        },
        {
          'text': 'Test every option combination on a development theme, including unavailable and missing combinations.',
          'code': r"""Small/Blue, Medium/Blue, Medium/Black
Expected: each selection maps to one correct variant
""",
          'lang': 'text',
        },
        {
          'text': 'Fix the option-to-variant mapping and retest with keyboard and touch input.',
          'code': 'Acceptance: selected label, cart line, and checkout item agree',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A headless cart shows an estimate as a final total',
      'problem': 'A custom storefront displays a number as guaranteed, but checkout shows a changed amount after shipping information is entered.',
      'steps': [
        {
          'text': 'Label cart cost as estimated and identify which context affects it, such as delivery address or discount eligibility.',
          'code': r"""Cart: merchandise and estimated cost
Checkout: shipping, payment, and final purchase flow
""",
          'lang': 'text',
        },
        {
          'text': 'Verify the selected variant, buyer identity, cart lines, and checkout URL returned by Shopify.',
          'code': r"""Check: buyer context and selected variant
Check: cart checkoutUrl is present
""",
          'lang': 'text',
        },
        {
          'text': 'Send the buyer through the supported checkout flow and present validation errors from the platform response.',
          'code': r"""No custom payment capture
Do not promise an inventory hold before the platform applies it
""",
          'lang': 'text',
        },
        {
          'text': 'Test changed address, out-of-stock state, and failed payment in a development store.',
          'code': 'Expected: stale estimate is not shown as paid or reserved',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A webhook creates duplicate downstream order work',
      'problem': 'The app receives the same order event again after a timeout and starts a second fulfillment workflow.',
      'steps': [
        {
          'text': 'Verify the signature against the raw body before parsing or trusting the request.',
          'code': r"""Header: X-Shopify-Hmac-Sha256
Input: raw bytes and configured app secret
""",
          'lang': 'text',
        },
        {
          'text': 'Store the webhook ID with a unique constraint before enqueueing work.',
          'code': r"""If webhook ID already exists: acknowledge without reapplying the side effect
If new: store then enqueue
""",
          'lang': 'text',
        },
        {
          'text': 'Make the worker read the current order and supported fulfillment actions before acting.',
          'code': r"""Use current order and fulfillment order state
Do not assume the payload is the complete history
""",
          'lang': 'text',
        },
        {
          'text': 'Test a timeout and replay, and verify that one intended fulfillment action remains.',
          'code': 'Acceptance: repeated delivery produces one downstream effect',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'An inventory sync disagrees with the merchant admin',
      'problem': 'An app reports positive stock while the merchant sees no available quantity at the fulfillment location.',
      'steps': [
        {
          'text': 'Trace the variant to its inventory item and read the location-scoped quantities with the required scopes.',
          'code': r"""Variant -> inventory item -> location quantities
Use the current GraphQL Admin API model
""",
          'lang': 'text',
        },
        {
          'text': 'Separate available from incoming, committed, and other non-sellable states; confirm which location can fulfill the item.',
          'code': 'Do not sum every quantity state into sellable stock',
          'lang': 'text',
        },
        {
          'text': 'Compare the sync timestamp and transfer or adjustment history with expected count in the merchant view.',
          'code': 'Record: location, state, observed time, adjustment source',
          'lang': 'text',
        },
        {
          'text': 'Fix the mapping and add a test for two locations plus a transfer in progress.',
          'code': 'Acceptance: the storefront availability matches the selected location policy',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Using a product ID where the cart requires a variant',
      'wrong': 'Add the parent product to a cart and assume Shopify can infer the selected option.',
      'right': 'Send the selected ProductVariant ID and verify the returned cart line.',
      'why': 'A variant represents a purchasable option combination. Test each selection, including sold-out or unavailable options, and confirm the cart line matches the UI.',
    },
    {
      'title': 'Putting an Admin API token in storefront JavaScript',
      'wrong': 'Embed a merchant Admin token in a theme asset so the browser can call private product or order APIs.',
      'right': 'Keep Admin API credentials on a trusted server and use the Storefront or Customer Account API for supported buyer-facing operations.',
      'why': 'A browser asset can be inspected by anyone who loads the page. Request only the needed scopes, protect tokens, and test the built output for secret leakage.',
    },
    {
      'title': 'Treating a cart cost as the final checkout total',
      'wrong': 'Show an estimated cart cost as guaranteed and imply that inventory is already reserved.',
      'right': 'Tell the buyer the estimate can change and hand off to Shopify Checkout for the final purchase flow.',
      'why': 'Address, delivery, discounts, and stock can affect checkout. Test the out-of-stock and changed-address cases, and do not report an order as placed before the platform confirms it.',
    },
    {
      'title': 'Processing every webhook delivery as a new event',
      'wrong': 'Create a new order job every time an endpoint receives an event.',
      'right': 'Verify HMAC, dedupe by webhook ID, persist durably, and make downstream actions idempotent.',
      'why': 'Events can be delivered more than once or retried after an acknowledgement problem. Simulate a duplicate delivery and verify that the business effect happens once.',
    },
    {
      'title': 'Customizing checkout without checking the target and plan',
      'wrong': 'Promise the same checkout UI customization to every merchant.',
      'right': 'Check the current extension target, feature status, merchant plan, and supported API before building.',
      'why': 'Checkout customization availability varies by target and plan. A developer preview or old tutorial may not match current plan eligibility. Verify current official docs and test on the right development store.',
    },
  ],
  'interview': [
    {
      'q': 'How are a Shopify product and a product variant different?',
      'a': 'A product is the merchandising record; a variant represents a purchasable combination of options such as size and color. Cart lines should reference the correct variant, and inventory is traced through its inventory item and location.',
    },
    {
      'q': 'Which Shopify API would you use for a buyer-facing storefront?',
      'a': 'Use the Storefront API for storefront and cart operations. Use Customer Account API for buyer account data with its documented authentication. Keep the GraphQL Admin API on a trusted backend with the merchant-granted scopes.',
    },
    {
      'q': 'Why should an Admin API token never be shipped to the browser?',
      'a': 'A browser bundle is readable by visitors. A leaked Admin token can expose merchant data or allow writes within its scopes. Keep it server-side, request minimum scopes, and inspect built assets for secrets.',
    },
    {
      'q': 'What does a Shopify cart cost represent?',
      'a': 'It is an estimate associated with a cart created by a buyer. It can change before checkout as delivery, taxes, discounts, or availability are resolved. The checkout URL from the cart hands the buyer to the hosted purchase flow.',
    },
    {
      'q': 'How would you process Shopify webhooks safely?',
      'a': 'Verify the HMAC over the raw body, dedupe using the webhook ID, persist the event, enqueue idempotent work, and read current Shopify state for details the payload does not establish.',
    },
    {
      'q': 'How do Shopify themes let merchants customize pages?',
      'a': 'Theme layouts, templates, sections, blocks, Liquid, assets, and configuration work together. Section schema exposes merchant-editable settings, while JSON templates arrange sections for page types.',
    },
    {
      'q': 'What should a theme developer test before publishing?',
      'a': 'Test representative products and variants, empty or unavailable states, mobile and desktop layouts, keyboard use, template settings, and the buyer path to checkout. Use a development theme before changing a live one.',
    },
    {
      'q': 'What is the difference between Admin API and Storefront API?',
      'a': 'Admin API is for merchant-authorized app operations and requires granted access scopes. Storefront API supports buyer-facing storefront and cart interactions. The caller, token type, and data permissions differ.',
    },
    {
      'q': 'How do inventory locations affect availability?',
      'a': 'Inventory is associated with inventory items and locations, and quantity states have different meanings. Check which locations can fulfill, what quantity is available, and whether the data is fresh before showing availability.',
    },
    {
      'q': 'What should an order management app inspect before fulfilling an order?',
      'a': 'Read the order and all its fulfillment orders, line items, assigned locations, supported actions, and required scopes. One order may split across locations or delivery methods, so do not assume a single package.',
    },
  ],
  'practice': [
    {
      'task': 'Create a development catalog with one product and at least three variants, then render the correct choice and availability in a theme section.',
      'good': 'Each choice maps to the expected variant ID, price, SKU, and availability; tests include a sold-out choice; the theme remains configurable and works on mobile.',
    },
    {
      'task': 'Build a headless cart flow that adds a selected variant and hands the buyer to Shopify Checkout.',
      'good': 'The cart uses the variant ID, presents costs as estimates, preserves buyer context safely, uses the returned checkout URL, and does not expose an Admin token.',
    },
    {
      'task': 'Create a webhook receiver that verifies signatures, deduplicates events, and queues an order update.',
      'good': 'An invalid signature is rejected, a duplicate webhook ID does not repeat a side effect, work is persisted before processing, and logs do not expose secrets or protected customer data.',
    },
  ],
  'next': [
    ('Shopify APIs for apps', 'https://shopify.dev/docs/apps/build/apis'),
    ('Product GraphQL object', 'https://shopify.dev/docs/api/admin-graphql/2026-04/objects/Product'),
    ('Shopify webhooks', 'https://shopify.dev/docs/apps/build/webhooks'),
    ('Shopify theme architecture', 'https://shopify.dev/docs/storefronts/themes/architecture'),
    ('Storefront API cart', 'https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api/cart/manage'),
    ('Checkout customization technologies', 'https://shopify.dev/docs/apps/build/checkout/technologies'),
    ('Request only needed app scopes', 'https://shopify.dev/docs/apps/build/security/credentials-and-data/request-only-the-scopes-you-use'),
    ('OWASP API Security Project', 'https://owasp.org/projects/api-security-project'),
    ('WCAG 2.2', 'https://www.w3.org/TR/WCAG22/'),
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: independent merchant storefront',
    'context': 'This illustrative scenario describes a generic small merchant, not a named shop. The merchant sells apparel with size and color variants, manages stock at two locations, and uses a theme plus a small integration to keep products accurate. Shopify owns checkout and order records; the integration must not create a second source of truth.',
    'flow': [
      {
        'step': 'Model products, options, variants, and location inventory before building the product page.',
        'code': r"""Product: Trail Shell
Variants: Small/Blue, Medium/Blue, Medium/Black
Inventory: variant item at each active location
""",
        'lang': 'text',
      },
      {
        'step': 'Render the selected variant from the theme and verify the cart uses that exact variant ID.',
        'code': r"""Selection -> variant ID -> cart line
Check SKU, price, image, and availability
""",
        'lang': 'text',
      },
      {
        'step': 'Show cart costs as estimates and use the checkout URL returned by Shopify.',
        'code': r"""Cart cost: estimate
Checkout: platform-hosted flow
Order: not considered placed until confirmed
""",
        'lang': 'text',
      },
      {
        'step': 'Process order webhooks through HMAC verification and idempotent inventory or fulfillment work.',
        'code': 'Verify signature -> dedupe event ID -> durable queue -> read current order state',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A shopper selects a variant that is not the one added to cart.',
        'why': 'The theme stored a product-level identifier or stale option mapping instead of the selected variant ID.',
        'fix': 'Test every option combination and read back the cart line to compare merchandise ID, label, price, and availability.',
      },
      {
        'what': 'The storefront exposes a merchant Admin token.',
        'why': 'A private integration request was moved into browser code for convenience.',
        'fix': 'Rotate the exposed token, move Admin operations to a trusted server, request only needed scopes, and scan the built assets before release.',
      },
      {
        'what': 'A duplicate order webhook starts fulfillment twice.',
        'why': 'The handler treats each delivery as a new order event and lacks idempotency.',
        'fix': 'Verify HMAC, dedupe by webhook ID, persist before enqueueing, and make the downstream action safe to retry.',
      },
    ],
    'question': 'Which system owns catalog, inventory, checkout, and fulfillment truth, and what is the freshness promise shown to the shopper?',
  },
  {
    'title': 'Sector deployment pattern: headless storefront and order operations',
    'context': 'This illustrative design exercise is for a generic merchant using a custom storefront with operational apps. It does not claim that a particular brand uses this stack. The storefront needs buyer-facing catalog and cart data, while internal tools need scoped Admin API access to products, inventory, and fulfillment orders.',
    'flow': [
      {
        'step': 'Use the Storefront API for buyer-facing product and cart interactions and keep Admin credentials on a backend.',
        'code': r"""Browser: public storefront operations
Server: merchant-authorized Admin operations
No private token in public assets
""",
        'lang': 'text',
      },
      {
        'step': 'Cache catalog data with an explicit freshness strategy and invalidate it when product state changes.',
        'code': r"""Cache key: product and market context
Invalidate: product update event or bounded refresh policy
""",
        'lang': 'text',
      },
      {
        'step': 'Read all fulfillment orders and location assignments before an order-management action.',
        'code': 'Order -> fulfillment orders -> assigned locations -> supported actions',
        'lang': 'text',
      },
      {
        'step': 'Review checkout extension eligibility, plan requirements, and accessibility before proposing a custom step.',
        'code': 'Check: extension target, current plan, feature state, keyboard and screen-reader behavior',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'An order update misses a second fulfillment location.',
        'why': 'The integration assumes an order has one fulfillment order and one delivery path.',
        'fix': 'Iterate every fulfillment order and delivery group, then apply a supported action only to the matching line items.',
      },
      {
        'what': 'A product remains stale in the headless storefront after an update.',
        'why': 'The cache key or invalidation rule does not include the affected catalog context.',
        'fix': 'Compare the API result with the cached page, define an explicit freshness strategy, and test invalidation using a product update event.',
      },
      {
        'what': 'A checkout extension is unavailable in the store.',
        'why': 'The selected target or functionality is not enabled for that plan or current platform state.',
        'fix': 'Confirm the current target and eligibility in official Shopify docs and development store before making a promise or changing architecture.',
      },
    ],
    'question': 'Which parts of the commerce flow benefit from a custom storefront, and which responsibilities are safer to leave to Shopify Checkout and supported extensions?',
  },
]

PROJECTS = [
  {
    'title': 'Build a variant-aware theme section',
    'brief': 'Create a small product detail page section that shows the selected option, price, image, and availability without confusing the product record with its variants.',
    'time': 'One weekend',
    'stack': 'Shopify development store, Shopify CLI, Liquid, JSON template, browser tests',
    'steps': [
      {
        'text': 'Create a product with size and color options and at least one unavailable variant.',
        'code': 'Use synthetic catalog data and no real customer information.',
        'lang': 'text',
      },
      {
        'text': 'Build a section schema for a merchant-editable heading and choose the appropriate product template.',
        'code': r"""Section setting: title and explanatory note
Template: product.json
""",
        'lang': 'text',
      },
      {
        'text': 'Connect option selection to the correct variant ID and cart action.',
        'code': 'Test: selected option, SKU, image, price, and cart line agree',
        'lang': 'text',
      },
      {
        'text': 'Preview on mobile and keyboard-only navigation before publishing the development theme.',
        'code': 'Check focus, labels, sold-out state, and responsive layout',
        'lang': 'text',
      },
    ],
    'done': [
      'Every option combination maps to a tested variant.',
      'The section remains editable through its schema.',
      'Unavailable variants have an honest, accessible state.',
      'The theme is previewed in a development store before publish.',
    ],
    'learn': 'Commerce UI should express Shopify data model. Testing a selected variant in the cart catches errors that a screenshot alone cannot.',
  },
  {
    'title': 'Create a safe webhook-to-order sync',
    'brief': 'Receive a limited set of order events, verify them, deduplicate deliveries, and create a durable downstream work item without exposing customer details in logs.',
    'time': 'One week',
    'stack': 'Shopify development store, small server, queue or durable database, test harness',
    'steps': [
      {
        'text': 'Subscribe only to the topic and fields needed by the feature.',
        'code': r"""Store subscription config in the app project
Review the access scopes with the feature owner
""",
        'lang': 'text',
      },
      {
        'text': 'Verify the HMAC using the raw request bytes and app secret before reading the event as trusted.',
        'code': r"""Reject invalid signature
Never log the app secret or full protected payload
""",
        'lang': 'text',
      },
      {
        'text': 'Persist the webhook ID with a unique constraint and enqueue idempotent processing.',
        'code': r"""Duplicate ID: do not repeat the side effect
New ID: store and queue
""",
        'lang': 'text',
      },
      {
        'text': 'Simulate a duplicate and a timeout, then inspect the queue and order state.',
        'code': 'Acceptance: one event can be replayed without double fulfillment',
        'lang': 'text',
      },
    ],
    'done': [
      'Invalid signatures are rejected.',
      'Duplicate event IDs do not repeat downstream actions.',
      'The event is durable before asynchronous processing.',
      'Logs exclude secrets and unnecessary customer data.',
    ],
    'learn': 'Webhooks are an event delivery mechanism, not proof that every side effect happened exactly once. Design for authentication, dedupe, replay, and repair.',
  },
  {
    'title': 'Build a headless cart and checkout handoff',
    'brief': 'Use a buyer-facing Storefront API flow to create a cart with a selected variant, show its estimate, and send the shopper to Shopify Checkout.',
    'time': 'One week',
    'stack': 'Shopify development store, Storefront API, a small web app, accessibility checks',
    'steps': [
      {
        'text': 'Query a small product and variant list with pagination and a public-client token where supported.',
        'code': r"""Storefront API: buyer-facing product data
Keep Admin API credentials server-side
""",
        'lang': 'text',
      },
      {
        'text': 'Create or update a cart line with the selected variant ID and quantity.',
        'code': r"""Read cart line after mutation
Check selected merchandise and user errors
""",
        'lang': 'text',
      },
      {
        'text': 'Display cost as an estimate and pass the buyer to the returned checkout URL.',
        'code': r"""Cart cost can change before checkout
Do not claim an order or stock hold yet
""",
        'lang': 'text',
      },
      {
        'text': 'Test changed address, unavailable inventory, and failed checkout with a development store.',
        'code': 'Acceptance: errors are visible and no false order confirmation appears',
        'lang': 'text',
      },
    ],
    'done': [
      'The browser never receives a private Admin token.',
      'The selected variant appears in the returned cart line.',
      'Estimated cost is labeled and the buyer uses Shopify Checkout.',
      'Failure states do not imply payment or reservation.',
    ],
    'learn': 'Headless control increases frontend responsibility. Cart, checkout, and order responses from Shopify remain authoritative for purchase state.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'practical',
  'system design',
  'practical',
  'system design',
  'debugging',
  'debugging',
  'practical',
  'debugging',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Products, variants, and the catalog model': {
      "svg": chain([
          {
            't': 'Product',
            's': 'merchandising record and options',
            'f': 'fails when options are modeled as duplicate products',
          },
          {
            't': 'Variant',
            's': 'one purchasable option combination',
            'f': 'fails when the UI selects the wrong ID',
          },
          {
            't': 'Inventory item',
            's': 'stock identity associated with the variant',
            'f': 'fails when a SKU maps to another item',
          },
          {
            't': 'Location state',
            's': 'quantity tracked where stock is stored',
            'f': 'fails when unavailable states are counted as sellable',
          },
          {
            't': 'Cart line',
            's': 'buyer intent for a variant and quantity',
            'f': 'fails when the line does not match the selection',
          },
        ]),
      "caption": 'A product page choice must resolve to a specific variant before the cart can represent what the buyer intends to purchase.',
      "steps": steps(*(('Product', 'The product holds buyer-facing information and option definitions.', 'Options determine the variants a buyer can choose.', 'Duplicating near-identical products makes catalog updates inconsistent.'), ('Variant', 'The selected option combination is the item the cart needs.', 'The variant ID identifies a purchasable choice.', 'A product ID alone cannot express every selected option.'), ('Inventory item', 'Inventory and SKU information attach to the stock identity.', 'The item can have quantity at a location.', 'Wrong ID mapping makes a correct-looking product show bad stock.'), ('Location state', 'Availability depends on location and quantity state.', 'Storefront availability follows the configured rule.', 'Incoming or committed quantity is not automatically sellable.'), ('Cart line', 'The cart records the selected merchandise and quantity.', 'Checkout can revalidate price, stock, and delivery.', 'A cart line can reveal a mismatch before checkout.'))),
    },
    'Webhooks, HMAC verification, and duplicate delivery': {
      "svg": chain([
          {
            't': 'Shopify event',
            's': 'topic and payload describe a change',
            'f': 'fails when the receiver trusts a claimed shop name',
          },
          {
            't': 'Signature check',
            's': 'validates the raw body with the app secret',
            'f': 'fails when parsed content replaces raw bytes',
          },
          {
            't': 'Webhook ID',
            's': 'provides a dedupe key',
            'f': 'fails when duplicate delivery repeats a side effect',
          },
          {
            't': 'Durable queue',
            's': 'accepts work before processing',
            'f': 'fails when the request is acknowledged before storage',
          },
          {
            't': 'Idempotent worker',
            's': 'checks current state and applies safe work',
            'f': 'fails when replay ships or credits twice',
          },
        ]),
      "caption": 'A trusted event is verified, recorded once, queued durably, and processed with an idempotent action.',
      "steps": steps(*(('Shopify event', 'A subscribed topic sends a change to the configured endpoint.', 'Headers and payload reach the application.', 'A plausible payload is still untrusted until verified.'), ('Signature check', 'Verify HMAC using the app secret and the raw request body.', 'Only a valid signature proceeds.', 'Parsing or changing bytes before validation breaks the comparison.'), ('Webhook ID', 'Record the event ID with a uniqueness check.', 'A replay can be recognized.', 'No dedupe makes retries create duplicate business work.'), ('Durable queue', 'Persist the accepted event before expensive processing.', 'A worker can resume after a process restart.', 'Acknowledging before storage can lose work.'), ('Idempotent worker', 'Read current order or fulfillment state before action.', 'The worker can safely retry a side effect.', 'A webhook should not be treated as an exactly-once transaction.'))),
    },
  },
}

VIDEOS = {
  'Products, variants, and the catalog model': {
    'id': 'C4Z9CLg6YRo',
    'title': 'Shopify Development Deep Dive, Part 15: The Admin GraphQL API',
    'channel': 'AI Tutorials Pack',
    'length': '10:20',
    'views': '5',
    'why': "An Admin GraphQL API introduction. Treat code as version-sensitive and verify fields and permissions in Shopify's current API reference.",
  },
  'Themes, Liquid, sections, and templates': {
    'id': 'm-jNFr-km6c',
    'title': 'Understanding Shopify Online Store 2.0',
    'channel': 'Taylor Page | Web Dev + Shopify Expert',
    'length': '59:35',
    'views': '229',
    'why': 'A longer Online Store 2.0 session about theme structure. Use it to orient your edits, then test sections and templates on a development theme.',
  },
  'Storefront API and headless commerce': {
    'id': 'uF0KGzbHlak',
    'title': 'Shopify API for Beginners (2026) – Full Guide for Theme & App Developers',
    'channel': 'Coding with Jan - Shopify Developer',
    'length': '9:58',
    'views': '17k',
    'why': 'A beginner overview of Shopify theme and app APIs. Check the API version and whether a flow belongs in the theme, app, or storefront.',
  },
  'Carts, checkout, and purchase boundaries': {
    'id': 'ufZFIoiBobE',
    'title': 'Shopify Cart API Full Guide For Shopify Theme Developers (Beginner Friendly Tutorial)',
    'channel': 'Bosidev | Shopify Developer',
    'length': '32:35',
    'views': '7.5k',
    'why': 'A focused cart API tutorial for theme developers. Validate cart behavior, buyer intent, and checkout boundaries using a development storefront.',
  },
  'GraphQL Admin API and access scopes': {
    'id': '8-KKPr-QFIA',
    'title': 'Shopify App Tutorial - Using GraphQL Admin API | Part 4',
    'channel': 'Lima Dev',
    'length': '1:32:04',
    'views': '868',
    'why': 'A longer app-building session using the Admin GraphQL API. Check current schema, access scopes, and rate-limit behavior before adapting examples.',
  },
  'Webhooks, HMAC verification, and duplicate delivery': {
    'id': 'ursnox-Pbgs',
    'title': 'Shopify App Webhooks 2026: shopify.app.toml Subscriptions, HMAC, Retries & Price-Change Events',
    'channel': 'Fayyaz Ahmed | Shopify Developer',
    'length': '9:52',
    'views': '59',
    'why': 'A webhook implementation lesson covering HMAC and delivery concerns. Verify the raw-body signature and idempotent handling in a test app.',
  },
  'Inventory, locations, and stock states': {
    'id': 'EB78lgVDefg',
    'title': 'Shopify Inventory Management Tutorial: How to Manage Inventory in Shopify',
    'channel': 'Speak About Digital',
    'length': '10:43',
    'views': '3.2k',
    'why': 'A merchant-focused inventory tour. Use it to understand the interface, then verify inventory states and locations in the API docs.',
  },
  'Orders, fulfillment, and app extensions': {
    'id': 'klWLZq7bivE',
    'title': 'Building a custom workflow in Shopify Flow || Shopify Academy',
    'channel': 'Shopify Academy',
    'length': '15:00',
    'views': '7.8k',
    'why': 'Shopify Academy demonstrates a custom Shopify Flow workflow. Check its trigger and actions against your plan and test with a non-production order.',
  },
}
