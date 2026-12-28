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
      'body': r"""A product is the container a merchant edits: a title, description, media, options, and merchandising data. A variant is the thing a buyer can actually purchase, one combination of the options, and it owns the price, the SKU, the barcode, the weight and the inventory item. Everything that matters downstream hangs off the variant id, not the product id: a cart line, an inventory level, an order line item. Collections organise products for navigation, and metafields hold the extra data a theme or an app needs without inventing a second database. Model options deliberately rather than duplicating products: five near-identical products for five colours is a catalogue nobody can update, while one product with a colour option is five variants and one edit. The failure to watch for is a page that renders correctly and submits the wrong id: an option selector that displays the chosen size but posts the product id, or the first variant id, gives a cart line with the wrong price or the wrong stock, and the page looks perfect while it happens. Trace the selected variant id from the control to the cart line before trusting any product page.""",
      'code': r"""# Admin API: a product with its variants, the shape everything else references
query Product($handle: String!) {
  productByHandle(handle: $handle) {
    id                          # gid://shopify/Product/9001
    title
    options { name values }     # Size, Colour
    variants(first: 50) {
      nodes {
        id                      # gid://shopify/ProductVariant/41001
        title                   # "Small / Blue"
        price
        sku
        inventoryItem { id }
        selectedOptions { name value }
      }
    }
  }
}

# Storefront API: the buyer picks options, you resolve them to one variant id
query VariantByOptions($handle: String!) {
  product(handle: $handle) {
    variants(first: 50) {
      nodes { id title availableForSale price { amount currencyCode } }
    }
  }
}

# the check that catches the wrong-id bug: the cart line must carry the variant
# gid://shopify/ProductVariant/41001, never gid://shopify/Product/9001""",
      'lang': 'graphql',
    },
    {
      'name': 'Themes, Liquid, sections, and templates',
      'body': r"""A theme is a directory of layouts, templates, sections, snippets, assets and configuration. Liquid renders data into markup, and it is deliberately limited: it reads what the platform gives it, it does not run arbitrary code, and it cannot validate a business rule. Sections are the unit merchants edit, and a section carries a schema that describes its settings and blocks, so the theme editor can render a form for it without a developer. JSON templates and section groups let a merchant arrange sections per page type, which is why replacing a template file in a live theme can silently drop a merchant's arrangement. The boundary worth holding is that business data stays in Shopify and presentation stays in the theme: a theme that keeps its own price table or stock counter is a second source of truth that drifts. Work in a development theme, test the empty states (no image, no variants, sold out, a very long title), and publish only after the saved JSON template still renders.""",
      'code': r"""{% comment %} sections/promo-band.liquid {% endcomment %}
<div class="promo-band" style="--band-bg: {{ section.settings.background }}">
  {% for block in section.blocks %}
    <div class="promo-band__item" {{ block.shopify_attributes }}>
      <h2>{{ block.settings.heading | escape }}</h2>
      <p>{{ block.settings.copy }}</p>
      {% if block.settings.link != blank %}
        <a href="{{ block.settings.link }}">{{ block.settings.label }}</a>
      {% endif %}
    </div>
  {% endfor %}
</div>

{% schema %}
{
  "name": "Promo band",
  "settings": [
    { "id": "background", "type": "color", "label": "Background", "default": "#f5f1e8" }
  ],
  "blocks": [
    {
      "type": "promo",
      "name": "Promo",
      "settings": [
        { "id": "heading", "type": "text", "label": "Heading" },
        { "id": "copy", "type": "richtext", "label": "Copy" },
        { "id": "link", "type": "url", "label": "Link" },
        { "id": "label", "type": "text", "label": "Link label" }
      ]
    }
  ],
  "presets": [{ "name": "Promo band", "blocks": [{ "type": "promo" }] }]
}
{% endschema %}

{% comment %} templates/index.json - the merchant's arrangement, do not clobber it {% endcomment %}
{
  "sections": {
    "hero": { "type": "promo-band", "settings": { "background": "#0f172a" } },
    "main": { "type": "main-collection", "settings": {} }
  },
  "order": ["hero", "main"]
}""",
      'lang': 'liquid',
    },
    {
      'name': 'Performance and theme speed',
      'body': r"""Theme performance is decided by four things, in this order: the largest image on the page, the scripts that block rendering, the number of apps that inject scripts, and how much Liquid work a page does per request. The hero image is usually the largest contentful paint, so it is sized for the display width rather than the camera width, served in a modern format, and preloaded when it is the first thing on screen. Scripts belong at the end of the body or with defer, and every app that adds a script to content_for_header is a request you did not write and cannot easily remove. Liquid loops matter when a collection section renders two hundred products with two hundred images: paginate, and let the CDN do the resizing with the image_url filter at the widths you actually use. Measure with field data rather than a laptop: the theme inspector and the browser's performance panel on a throttled phone, before and after each change, because a change that feels faster is not a measurement.""",
      'code': r"""{% comment %} one image, sized per breakpoint, lazy except the hero {% endcomment %}
{{ product.featured_image
   | image_url: width: 1200
   | image_tag:
       loading: 'eager',
       fetchpriority: 'high',
       widths: '400,600,900,1200',
       sizes: '(min-width: 900px) 50vw, 100vw',
       alt: product.featured_image.alt | default: product.title }}

{% comment %} everything below the fold loads late {% endcomment %}
{{ block.settings.image | image_url: width: 600 | image_tag: loading: 'lazy' }}

{% comment %} a collection grid: bound the loop, do not render the whole catalogue {% endcomment %}
{% paginate collection.products by 24 %}
  {% for product in collection.products %}
    {% render 'product-card', product: product %}
  {% endfor %}
  {{ paginate | default_pagination }}
{% endpaginate %}

{% comment %} scripts: deferred, and only the ones this template needs {% endcomment %}
<script src="{{ 'product.js' | asset_url }}" defer></script>""",
      'lang': 'liquid',
    },
    {
      'name': 'Storefront API and headless commerce',
      'body': r"""The Storefront API is the buyer-facing GraphQL API, authenticated with a public storefront access token that is safe to ship to a browser because it can only read published products and manage carts. It is the whole surface of a headless storefront: products and collections, search, the cart, customer accounts where enabled, and localisation. The cart is the important part, because the API does not let you take payment: cartCreate and cartLinesAdd return a cart id and a checkoutUrl, and handing the buyer to that URL is how the purchase happens, with Shopify rechecking price, stock and discounts at that moment. Two boundaries keep a headless build safe. The Admin token never appears in a browser, because it can read every order and customer in the store. And a price read from the Storefront API is a display value, not a commitment, so a total you compute yourself is a total that can disagree with the checkout.""",
      'code': r"""// the public token: published products and carts only, safe in the browser
const STORE = 'https://your-store.myshopify.com/api/2025-07/graphql.json';
const TOKEN = process.env.NEXT_PUBLIC_STOREFRONT_TOKEN;

async function storefront(query, variables) {
  const res = await fetch(STORE, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Shopify-Storefront-Access-Token': TOKEN },
    body: JSON.stringify({ query, variables }),
  });
  const json = await res.json();
  if (json.errors) throw new Error(json.errors.map((e) => e.message).join('; '));
  return json.data;
}

// add a variant to a cart, and get the URL that completes the purchase
const data = await storefront(`
  mutation AddLine($cartId: ID!, $variantId: ID!, $qty: Int!) {
    cartLinesAdd(cartId: $cartId, lines: [{ merchandiseId: $variantId, quantity: $qty }]) {
      cart { id totalQuantity cost { totalAmount { amount currencyCode } } }
      userErrors { field message }
    }
  }`, { cartId, variantId: 'gid://shopify/ProductVariant/41001', qty: 1 });

const cart = data.cartLinesAdd.cart;
// window.location = cart.checkoutUrl  -- Shopify rechecks price and stock here""",
      'lang': 'javascript',
    },
    {
      'name': 'Hydrogen: a headless storefront on Shopify stack',
      'body': r"""Hydrogen is Shopify's React framework for headless storefronts, built on Remix and deployed to Oxygen, Shopify's hosting for it. It exists because a headless commerce build otherwise re-solves the same four problems badly: routing and server rendering, a Storefront API client with the right token and cache behaviour, a cart that survives a page load, and a deploy target. Hydrogen ships those as conventions, so a route is a loader that fetches and a component that renders, and the cart is a session you read on the server rather than a cookie you parse by hand. The trade is the same as any headless build and worth stating plainly to a merchant: the theme editor is gone, so every content change is a deploy or a CMS, and the merchant's ability to rearrange a page becomes a feature request. Choose it when the storefront is an application, and stay on a theme when the storefront is a catalogue.""",
      'code': r"""// app/routes/products.$handle.jsx - a Hydrogen route: loader fetches, component renders
import { useLoaderData } from '@remix-run/react';
import { json } from '@shopify/remix-oxygen';

const PRODUCT_QUERY = `#graphql
  query Product($handle: String!) {
    product(handle: $handle) {
      title
      description
      variants(first: 20) {
        nodes { id title availableForSale price { amount currencyCode } }
      }
    }
  }`;

export async function loader({ params, context }) {
  const { product } = await context.storefront.query(PRODUCT_QUERY, {
    variables: { handle: params.handle },
    cache: context.storefront.CacheLong(),   // a product page can be cached
  });
  if (!product) throw new Response('Not found', { status: 404 });
  return json({ product });
}

export default function Product() {
  const { product } = useLoaderData();
  return (
    <main>
      <h1>{product.title}</h1>
      <ul>
        {product.variants.nodes.map((v) => (
          <li key={v.id}>
            {v.title} - {v.price.amount} {v.price.currencyCode}
            {v.availableForSale ? '' : ' (sold out)'}
          </li>
        ))}
      </ul>
    </main>
  );
}""",
      'lang': 'js',
    },
    {
      'name': 'Carts, checkout, and purchase boundaries',
      'body': r"""A cart is a record of intent, not a reservation and not an order. The cart id lives in a cookie, the lines reference variant ids, and the total on the cart is a display value that Shopify recalculates when the buyer reaches checkout. That single fact explains most cart bugs: a discount applied in the theme, a price cached in local storage, a stock check done once when the line was added, and a total computed by the storefront that disagrees with what the buyer is charged. The boundary to design around is the handoff: cartCreate or cartLinesAdd returns a checkoutUrl, and the buyer leaves your storefront at that URL. On a theme, the platform renders that flow and your job is the cart drawer. On a headless build, your job is everything up to the handoff. Checkout itself is editable only through Checkout UI extensions, which need a Plus plan, so a request to add a step or change the markup on a standard plan is a request the platform will not meet.""",
      'code': r"""// create a cart, then keep its id: it is the only handle the buyer has
const created = await storefront(`
  mutation CartCreate($lines: [CartLineInput!]) {
    cartCreate(input: { lines: $lines }) {
      cart { id checkoutUrl totalQuantity }
      userErrors { field message }
    }
  }`, { lines: [{ merchandiseId: variantId, quantity: 1 }] });

const cartId = created.cartCreate.cart.id;
// httpOnly cookie, same site lax: the cart id is not a credential, but it is the cart
// Set-Cookie: cart=<id>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=1209600

// read the cart back on every page load, so a stale total is impossible
const current = await storefront(`
  query Cart($id: ID!) {
    cart(id: $id) {
      totalQuantity
      cost { subtotalAmount { amount } totalAmount { amount } }
      lines(first: 50) {
        nodes { quantity merchandise { ... on ProductVariant { id title price { amount } } } }
      }
    }
  }`, { id: cartId });

// the only honest handoff: let Shopify price it and take the payment
// res.redirect(303, current.cart.checkoutUrl)""",
      'lang': 'javascript',
    },
    {
      'name': 'GraphQL Admin API and access scopes',
      'body': r"""The Admin API is for merchant data: products, orders, customers, inventory, fulfilments, metafields. It is GraphQL, it is versioned quarterly, and every call is authorised by the scopes the app was granted at install, so a query for orders fails with an access error rather than returning nothing when the scope is missing. Two habits make it usable at scale. Paginate with cursors, because page numbers do not exist and a first: 250 without a following request silently truncates. And watch the cost: the response carries a calculated cost and a throttle status, so a loop that ignores it will be throttled rather than stopped, and the fix is to read the throttle status and wait rather than to retry blindly. For a large export, do not paginate at all: start a bulk operation, let Shopify write a JSONL file, and download it when the webhook says it is ready.""",
      'code': r"""# Admin API: a versioned endpoint, authorised by the app's granted scopes
# POST https://your-store.myshopify.com/admin/api/2025-07/graphql.json
# X-Shopify-Access-Token: shpat_4f9c2a7e1b8d            <- server side only, never in a browser

query Products($cursor: String) {
  products(first: 100, after: $cursor) {
    pageInfo { hasNextPage endCursor }
    nodes { id title updatedAt variants(first: 5) { nodes { id sku } } }
  }
  shop { name }
}

# every response reports what the query cost and how much budget is left
# "extensions": { "cost": { "requestedQueryCost": 42,
#   "throttleStatus": { "maximumAvailable": 1000, "currentlyAvailable": 812 } } }

# a large export: do not paginate, run a bulk operation
# POST /admin/api/2025-07/graphql.json
{
  "query": "mutation { bulkOperationRunQuery(query: \"{ products { edges { node { id title updatedAt } } } }\") { bulkOperation { id status } userErrors { field message } } }"
}
# then poll the operation, or wait for the bulk_operations/finish webhook,
# and download the JSONL url it returns""",
      'lang': 'graphql',
    },
    {
      'name': 'App authentication and OAuth',
      'body': r"""An app has two ways in and they are easy to mix up. A public app installed by many merchants uses OAuth: you redirect the merchant to the authorize URL with your client id, the scopes you need, a redirect uri and a state value, the merchant approves, and Shopify sends them back to your callback with a code and an hmac. You verify the hmac against your app secret, check the state you issued, and exchange the code for an access token for that shop. Store the token per shop, because it is the only thing that authorises your calls, and treat the shop parameter as untrusted input. An embedded app, one that runs inside the Shopify admin, uses a session token from App Bridge instead: the token is a short-lived JWT signed by Shopify, and it replaces cookies, which browsers block inside an iframe. In both cases, scopes are granted rather than assumed, so read the granted scopes after install and handle the merchant who uninstalls, which invalidates the token.""",
      'code': r"""import crypto from 'node:crypto';
import express from 'express';

const app = express();
const APP_URL = 'https://app.example.com';

// the hmac on the callback query: sorted params, no hmac, hex digest
function validHmac(query, secret) {
  const { hmac, signature, ...rest } = query;
  const message = Object.keys(rest).sort()
    .map((k) => `${k}=${Array.isArray(rest[k]) ? rest[k].join(',') : rest[k]}`).join('&');
  const digest = crypto.createHmac('sha256', secret).update(message).digest('hex');
  return hmac?.length === digest.length &&
    crypto.timingSafeEqual(Buffer.from(digest), Buffer.from(String(hmac)));
}

// 1. the install: send the merchant to the authorize URL
app.get('/auth', (req, res) => {
  const shop = String(req.query.shop);          // untrusted until the callback proves it
  const state = crypto.randomBytes(16).toString('hex');   // store against the session
  const authorize = `https://${shop}/admin/oauth/authorize?` + new URLSearchParams({
    client_id: process.env.SHOPIFY_API_KEY,
    scope: 'read_products,write_orders',
    redirect_uri: `${APP_URL}/auth/callback`,
    state,
  });
  res.redirect(authorize);
});

// 2. the callback: verify the hmac and the state before trusting anything
// 3. exchange the code for a token that belongs to this shop
app.get('/auth/callback', async (req, res) => {
  if (!validHmac(req.query, process.env.SHOPIFY_API_SECRET)) {
    return res.status(401).send('bad hmac');
  }
  if (req.query.state !== req.session?.oauthState) {
    return res.status(401).send('bad state');
  }

  const shop = String(req.query.shop);
  const tokenRes = await fetch(`https://${shop}/admin/oauth/access_token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      client_id: process.env.SHOPIFY_API_KEY,
      client_secret: process.env.SHOPIFY_API_SECRET,
      code: req.query.code,
    }),
  });
  const { access_token, scope } = await tokenRes.json();
  await saveInstall({ shop, accessToken: access_token, scopes: scope.split(',') });
  res.redirect(`https://${shop}/admin/apps/${process.env.SHOPIFY_API_KEY}`);
});""",
      'lang': 'javascript',
    },
    {
      'name': 'Webhooks, HMAC verification, and duplicate delivery',
      'body': r"""A webhook is how Shopify tells you something changed, and it is delivered at least once rather than exactly once: the same order can arrive twice, out of order, and again after a retry. Three rules follow. Verify the HMAC over the raw request body before parsing anything, because the body you validate has to be the body you act on, and a JSON re-serialisation changes the bytes. Deduplicate on the X-Shopify-Webhook-Id header, which is stable across retries of the same event, and store the id before doing the work so a crash does not lose the guard. Respond quickly and do the work after, because a slow handler gets retried and the retries multiply the load that made it slow. The other habit that prevents most webhook bugs is to treat the payload as a notification rather than as data: fetch the resource by id when you process it, so a later update that arrived first does not leave you with a stale row.""",
      'code': r"""import crypto from 'node:crypto';
import express from 'express';

const app = express();

// raw body: the HMAC is over the exact bytes Shopify sent
app.post('/webhooks/orders', express.raw({ type: 'application/json' }), async (req, res) => {
  const hmac = req.get('X-Shopify-Hmac-Sha256') ?? '';
  const digest = crypto.createHmac('sha256', process.env.SHOPIFY_API_SECRET)
    .update(req.body)                       // a Buffer, not a parsed object
    .digest('base64');

  const ok = hmac.length === digest.length &&
    crypto.timingSafeEqual(Buffer.from(hmac), Buffer.from(digest));
  if (!ok) return res.status(401).send('bad hmac');

  const id = req.get('X-Shopify-Webhook-Id');
  if (await seen(id)) return res.status(200).send('duplicate');   // retry of the same event
  await remember(id);

  res.status(200).send('ok');               // answer before doing the work
  const { id: orderId } = JSON.parse(req.body.toString('utf8'));
  await queue.add('order-sync', { orderId });   // fetch the order yourself when it runs
});

// the retry that proves the rule: the same order twice, one row in your system
// X-Shopify-Webhook-Id: 8f2c1a9b-4e5d-4c3b-9a80-1d2e3f4a5b6c (same id on both attempts)""",
      'lang': 'javascript',
    },
    {
      'name': 'Inventory, locations, and stock states',
      'body': r"""Inventory is not a number on a variant. Each variant has an inventory item, and that item has a level at each location, so a store with three warehouses has three levels and one aggregate. The states that matter are available, which is what a buyer can add, on hand, which is what is physically there, committed, which is in an unfulfilled order, and incoming, which is on a purchase order. The distinction that causes overselling is between a cart and a commitment: a cart does not reserve stock, so two buyers can add the last unit and only one checkout succeeds, which is the correct behaviour and surprises everyone who expected the cart to hold it. Adjust levels with a reason code so the audit trail says why, and never write a level from a spreadsheet without reading the current one first, because a blind write overwrites a sale that happened while the file was open.""",
      'code': r"""# the levels for one variant, per location, before you change anything
query Levels($id: ID!) {
  inventoryItem(id: $id) {
    id
    tracked
    inventoryLevels(first: 10) {
      nodes {
        id
        location { id name }
        quantities(names: ["available", "on_hand", "committed", "incoming"]) { name quantity }
      }
    }
  }
}

# adjust by delta with a reason, so the history explains itself
mutation Adjust($input: InventoryAdjustQuantitiesInput!) {
  inventoryAdjustQuantities(input: $input) {
    inventoryAdjustmentGroup { reason changes { name delta } }
    userErrors { field message }
  }
}
# variables:
# { "input": { "name": "available", "reason": "correction",
#     "changes": [{ "delta": -2, "inventoryItemId": "gid://shopify/InventoryItem/77001",
#                   "locationId": "gid://shopify/Location/55001" }] } }

# what the storefront should ask: can this variant be bought right now
query Buyable($id: ID!) {
  productVariant(id: $id) { availableForSale quantityAvailable }
}""",
      'lang': 'graphql',
    },
    {
      'name': 'Orders, fulfillment, and app extensions',
      'body': r"""An order is not a single shippable thing. When it is created, Shopify splits it into fulfillment orders, one per location that has something to send, and each one is fulfilled, partially fulfilled, put on hold, or cancelled on its own. That is why a fulfilment integration that assumes one tracking number per order breaks on the first multi-location order, and why the correct question is which fulfillment order is open. Refunds, returns and exchanges hang off the order too, and an app that writes its own order status alongside Shopify's creates the classic drift where the storefront says delivered and the admin says unfulfilled. The extension points are worth knowing because they decide what an app can build: admin action and admin block extensions put UI inside the admin, checkout UI extensions change the checkout on Plus, and theme app extensions add blocks a merchant can place in the theme editor without editing Liquid.""",
      'code': r"""# the order, and the units of work inside it
query Order($id: ID!) {
  order(id: $id) {
    name
    displayFulfillmentStatus          # UNFULFILLED, PARTIALLY_FULFILLED, FULFILLED
    fulfillmentOrders(first: 10) {
      nodes {
        id
        status                        # OPEN, IN_PROGRESS, CLOSED, CANCELLED
        assignedLocation { name }
        lineItems(first: 50) {
          nodes { remainingQuantity lineItem { id name sku } }
        }
      }
    }
  }
}

# fulfil one fulfillment order, with tracking, and only the units it owns
mutation Fulfil($fulfillment: FulfillmentInput!) {
  fulfillmentCreateV2(fulfillment: $fulfillment) {
    fulfillment { id status trackingInfo { number url } }
    userErrors { field message }
  }
}
# variables: { "fulfillment": {
#   "lineItemsByFulfillmentOrder": [{ "fulfillmentOrderId": "gid://shopify/FulfillmentOrder/1" }],
#   "trackingInfo": { "number": "1Z999", "url": "https://carrier.example/1Z999" },
#   "notifyCustomer": true } }""",
      'lang': 'graphql',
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
