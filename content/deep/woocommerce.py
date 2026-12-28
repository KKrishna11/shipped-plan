from diagrams import chain, steps

PAGE = {
  'title': 'WooCommerce',
  'standfirst': 'WooCommerce connects WordPress content to product, inventory, cart, checkout, order, and fulfillment systems. Learn how to follow the data and protect the payment and customer boundaries.',
  'what': {
    'plain': "WooCommerce is an ecommerce extension for WordPress. It models products, variations, prices, tax and shipping configuration, carts, orders, and customer-facing checkout. Developers can extend the store through hooks, APIs, blocks, payment integrations, and other plugins. Its storage and checkout features evolve, so an extension should use supported APIs and test against the store's installed versions rather than assuming one table layout or checkout path.",
    'picture': "A customer picks a particular variation, adds it to a cart, sees shipping and total, submits checkout, and later receives an order update. The storefront Store API, privileged REST API, payment gateway, order data store, and fulfillment record have different responsibilities. A working product page alone does not prove the selected variation, payment state, or tracking event is correct. Follow one order from catalog selection through post-purchase support and verify each system's authority.",
    'aside': 'Never put a privileged WooCommerce REST key in browser JavaScript. Use a customer-facing Store API for public cart and checkout flows.',
  },
  'why': {
    'problem': 'A small catalog can be managed manually, but variants, taxes, payments, shipping, refunds, and support create linked decisions. A store platform records the commercial state and gives an extension model for the storefront and back office.',
    'before': 'Teams often start with product pages and an email inbox for orders. That is not enough to coordinate stock, payment, fulfillment, refunds, or support when many orders are active. WooCommerce provides these structures, but every payment extension, theme override, and data migration adds its own conditions.',
    'aside': 'A paid order and a shipped package are different facts. Keep order, payment, and fulfillment state distinct.',
  },
  'concepts': [
    {
      'name': 'Products, attributes, and variations',
      'body': r"""A product is the catalog item; a variable product defines options that resolve to a particular variation. The selected variation may have its own SKU, price, image, dimensions, and stock behavior. The cart should receive the variation ID and the chosen option values, not just a product title. Product attributes can be used for variation choices, filters, or display, but those uses should be planned rather than inferred from a label. Keep the product page state aligned with the server-side cart result, since price and availability can change after a page loads. For imports, map an external SKU to the correct product or variation and record how duplicates are handled. Failure mode and diagnosis: a customer picks Medium/Blue but the cart line shows a different size or price. Compare the option combination, variation ID, SKU, server-side cart line, and displayed amount. Test unavailable combinations and a changed price. A parent product can exist even when a specific variation is out of stock. Use the product API's allowed fields rather than assuming a custom property will persist.

A variation matrix grows quickly when a product combines several options, so test the combinations that customers can actually select and reject impossible combinations early. Keep human-readable option labels distinct from stable product and variation IDs. An SKU is useful for fulfillment but it is not a substitute for a database identifier. When importing, map each source row deterministically and preserve a report of rejected rows. A change to a parent attribute can alter which variation combinations exist, so re-read the catalog after an update. In the order record, compare what the customer saw with what the server accepted; the server-side line is what fulfillment will act on.

Catalog updates should preserve a stable mapping between the external source, product ID, and variation ID. If an imported option disappears, decide whether the variation is retired, hidden, or deleted before updating the catalog. Keep a small audit row with source SKU, requested values, and the WooCommerce object returned. A color label can change for merchandising reasons without changing the variation's identity, so do not key all operations only by a display string. When the API returns a validation error, report the row and field rather than retrying the full catalog blindly.
""",
      'code': r"""Product: Trail Shell
Attributes: size, color
Variant: Medium / Blue -> variant ID
Cart line: variant ID + quantity
""",
      'lang': 'text',
    },
    {
      'name': 'Inventory, stock states, and availability',
      'body': r"""Inventory connects a product or variation to stock decisions and the customer-facing availability message. A single number may be affected by stock management settings, backorders, location or fulfillment configuration, and the timing of orders. Avoid treating a storefront cache as the authoritative inventory source. When an external warehouse owns stock, define which system is authoritative and how often changes synchronize. Make inventory updates idempotent where an event can be replayed, and reconcile mismatched quantities from a source record rather than incrementing blindly. Failure mode and diagnosis: the product page says available, but checkout cannot add the selected variation. Compare the current variation, stock setting, quantity, backorder policy, cache freshness, and any stock sync job. Record when the source quantity was observed. Test a quantity boundary, an out-of-stock variant, and a race where two carts request the last unit. The user-facing message should be honest about uncertainty rather than promise availability that checkout will reject.

Inventory is a time-sensitive statement. If a warehouse or POS owns the quantity, document the update direction, update frequency, and conflict rule. A sync should not add a delta repeatedly if the same event is replayed; prefer a stable source snapshot or operation ID. Decide whether backorders are permitted and how the store should present them. Test a cart that holds a quantity while another order changes stock, and verify the checkout response. A zero count, unknown count, and delayed count are different states; a safe storefront should not label an unknown value as available without a policy.

Quantity is a decision boundary between the source of truth and the buyer's expectation. A store may permit backorders or manage stock at a parent product, so do not hard-code that every variant has one independent quantity. Compare the admin setting, API response, and cart acceptance for one known item. For a multi-location workflow, define which location can fulfill and when a transfer is counted. If a feed is delayed, show that the stock was last checked rather than pretending the value is live. A safe test includes two requests competing for the final unit.
""",
      'code': r"""Variant stock: 3
Requested: 2
Check at cart and checkout
If sync is delayed, show last checked state
""",
      'lang': 'text',
    },
    {
      'name': 'Cart, Store API, and Checkout Blocks',
      'body': r"""The Store API is designed for customer-facing product, cart, and checkout features. The privileged WooCommerce REST API serves management/integration use and can expose sensitive store data based on credentials. Do not use an API key in browser code to solve a storefront problem. Checkout Blocks can use block-specific payment integrations, which are not always interchangeable with older shortcode checkout extensions. Model cart updates and checkout as state changes: selected variation, quantity, address, shipping option, payment method, validation, and confirmation. Recalculate or ask the server for the updated cart after meaningful changes. Failure mode and diagnosis: a custom checkout displays one total while the order records another. Compare cart state, tax/shipping configuration, server response, selected payment flow, and final order totals. Do not infer a successful payment from a browser redirect alone. Test guest and signed-in flows, invalid addresses, declined/cancelled payment, and a second attempt after a timeout. Keep session and nonce handling consistent with the Store API contract.

The Store API and management REST API do not share the same trust boundary. The Store API can support customer-facing catalog/cart flows without exposing privileged store records; the REST API can manage orders/products under credentials. A browser app should use the customer/session contract and let the server recalculate totals. A server integration should select only needed fields and keep credentials out of logs and builds. Checkout extensions should follow the supported block registration model for the version they target. Keep a compatibility matrix for shortcode and block checkout if a store supports both.

Checkout extensions must preserve the server as the authority for totals, taxes, shipping, and order creation. A React state value can improve the interface but cannot make a payment valid. If the checkout uses blocks, register the payment method through the documented block API and keep server validation for required fields. Test customer session creation, address edits, removing a line, applying a coupon, and switching payment methods. A UI can update before the server rejects the request, so surface a clear correction path and do not clear the cart on a recoverable failure.
""",
      'code': r"""Browser: Store API cart and checkout
Server: validate cart totals and shipping
Never embed a privileged REST key in the bundle
""",
      'lang': 'text',
    },
    {
      'name': 'Orders, payment states, refunds, and customer receipts',
      'body': r"""An order records the commercial request and its status; payment state may be confirmed by a gateway asynchronously, and a refund is its own operation with amount and line details. A gateway can redirect, use an iframe, collect payment directly, or support an offline method, and each has different data/security boundaries. A customer return URL does not by itself prove the processor settled funds. Keep a correlation ID between checkout, gateway event, order, and receipt while avoiding secrets in logs. Failure mode and diagnosis: checkout times out, the customer retries, and support sees two orders or an uncertain payment. Check the order ID, gateway transaction reference, webhook history, and current payment status before creating or refunding anything. Make retry behavior safe and explain pending state clearly. Test a failed payment and a delayed success callback. Store the minimum necessary payment reference, not card data. If a refund is partial, verify amount and affected lines before a customer-facing message.

Order state is a business record, not a synonym for a gateway screen. A customer can close a tab while the processor is still resolving a charge, and a webhook can arrive after the browser redirect. Correlate order and gateway references and reconcile before asking the customer to pay again. For refunds, confirm the amount and item allocation, then verify both the gateway operation and WooCommerce record. Never create a second order to make a timeout disappear. Customer-facing messages should say what is known and what remains pending.

A robust order workflow keeps the request, payment result, and customer notice linked by an order ID and a safe processor reference. A gateway may need a redirect or later callback, so maintain a pending state until the result is confirmed. Refunds may be full or partial and can have line-level implications. A customer should not receive a completion email merely because a frontend callback fired. Store only the references needed to reconcile a transaction, mask sensitive identifiers, and test the path where the browser closes before returning to the store.
""",
      'code': r"""Order -> gateway intent/reference -> verified payment event -> order state -> receipt
Refund is a separate recorded operation
""",
      'lang': 'text',
    },
    {
      'name': 'HPOS, CRUD objects, and data-store compatibility',
      'body': r"""High-Performance Order Storage uses dedicated tables for order data and sits behind WooCommerce order CRUD/data-store abstractions. Extensions that query post or postmeta records directly may not work the same way under HPOS. Use supported WooCommerce order APIs, declare/test compatibility, and inspect whether a shop is using HPOS before changing a storage assumption. Migration and compatibility synchronization can affect what data is visible during transition, so read the current documentation and test on a copy. Failure mode and diagnosis: an admin report or extension cannot find orders after a storage setting changes. Search through the supported order API, review extension compatibility declarations and synchronization state, and compare a known order across the admin and API. Do not fix a missing order by writing directly to both storage systems. Keep a rollback plan that preserves new orders created during the migration. The aim is to depend on order semantics, not a table implementation.

HPOS changes where order records live, not what an extension is allowed to infer. Treat CRUD methods as the supported contract and avoid SQL against legacy post tables for application logic. Before switching storage, enumerate extensions, reports, exports, and background jobs that touch orders. Test old orders, new orders, refunds, line items, and order metadata on a copy. Compatibility mode or synchronization behavior can be version-specific; check current docs and observe the exact store state. An upgrade is safe only when the extension behaves correctly after migration and can reconcile records during the transition.

Before changing order storage, make a compatibility inventory of plugins, custom reports, exports, and scheduled jobs that read orders. Test a copy with both historical and newly created orders. If a store uses synchronization between storage models, monitor the sync status and compare counts before and after. A migration is not finished because a settings checkbox changed; it is finished when the application reads, updates, refunds, and exports the same known records using supported APIs. Keep a rollback strategy that does not discard orders written during the migration window.
""",
      'code': r"""$order = wc_get_order($order_id);
if ($order) {
  $status = $order->get_status();
  $total = $order->get_total();
}
// Avoid direct postmeta queries for order logic.
""",
      'lang': 'php',
    },
    {
      'name': 'Webhooks, signature verification, and idempotency',
      'body': r"""A WooCommerce webhook sends an event topic and payload to a configured URL. The secret can be used to create an HMAC-SHA256 signature for the request body. Verify the signature against the raw body before parsing it, store a delivery/event identifier for deduplication, and acknowledge only after durable receipt. Delivery retries and disabling behavior require a receiver that can safely process duplicates and surface failures. An event tells you that a change occurred; it is not a transaction that makes your external side effect exactly once. Failure mode and diagnosis: a webhook handler creates duplicate shipment requests after a timeout and retry. Compare the signature, topic, order reference, timestamp, and delivery log; then check idempotency state before repeating the action. Persist the event to a queue, make the worker safe to rerun, and reconcile the external system before compensating. Never trust a claimed store name from the JSON body as authentication. Verify the HMAC and use the stored secret from a safe configuration boundary.

A webhook receiver must handle authenticity, durability, and replay. Use the body bytes in the signature calculation, compare signatures safely, and reject requests without a valid signature. Store a delivery identifier or business key with a unique constraint before starting a slow external operation. Acknowledge after the event is durably accepted, then let a worker check current order/fulfillment state. If the downstream API times out, query the downstream result before retrying. Keep a dead-letter or reconciliation path for events that cannot be resolved automatically.

Signature verification and idempotency solve different risks. HMAC establishes that the request body matches a sender who knows the secret; a dedupe key prevents the same valid event from triggering the same action twice. Keep the secret server-side, compare signatures safely, and use the raw body before JSON normalization. After verification, persist the event and a processing state. If a downstream request times out, look up whether it succeeded before sending again. Record a dead-letter reason that support can act on without copying customer data into logs.
""",
      'code': r"""raw body -> HMAC verify -> dedupe key -> durable queue -> idempotent worker
Return success only after durable receipt
""",
      'lang': 'text',
    },
    {
      'name': 'Shipping, split fulfillment, and tracking',
      'body': r"""Shipping is configured around zones, methods, rates, and a cart's destination; fulfillment is the later work of allocating ordered items to a location, carrier, or service. A single WooCommerce order can have multiple fulfillment records with separate item allocations and tracking. Do not reduce fulfillment to a single order status if the order is split or partially shipped. Track the source of each rate and the user-visible delivery promise. Failure mode and diagnosis: a customer receives a shipping email for only part of an order or sees no tracking for a second package. Compare order lines, fulfillment allocations, locations, tracking references, and notification logic. Test an order split across two packages, a partial fulfillment, and a cancelled line. Keep shipment state separate from payment and refund state. If a carrier integration is asynchronous, show a clear pending state and use an idempotent update path.

Fulfillment has its own state and granularity. One order can be allocated into packages or locations, and a package can have its own tracking and customer notice. A partial shipment should not imply that the remaining lines disappeared. Check the order's line allocation, item quantity, address, shipping method, and fulfillment action before changing a status. If shipping rates are calculated remotely, record which rate and rule the customer accepted. Handle cancellation and refund separately from carrier progress. A support screen should show a timestamped source, not a copied status that can drift.

Fulfillment records should carry only the lines and quantities assigned to that shipment. A tracking number belongs to a package or carrier event, not necessarily the entire order. If one item is backordered, a separate shipment can move while the rest stays open. Make the customer message explicit about what shipped and what remains. Reconcile cancellation, replacement, and refund events without deleting the original order history. A support view should show which system supplied the tracking state and when it last changed.
""",
      'code': r"""Order: items A, B
Fulfillment 1: A -> location North -> tracking N1
Fulfillment 2: B -> location South -> tracking S1
""",
      'lang': 'text',
    },
    {
      'name': 'REST API auth, extension compatibility, and operations',
      'body': r"""The WooCommerce REST API is for store management and integrations; its credentials carry privilege and must stay server-side. Use least privilege where the installed auth configuration allows, protect keys, paginate, and select only needed fields. Keep the Store API separate for customer-facing cart and checkout. Extensions should identify the WooCommerce/WordPress versions and checkout/storage paths they support. Failure mode and diagnosis: an API request returns 401/403, incomplete records, or old data. Check URL, key permissions, TLS, endpoint version, pagination, rate/timeout behavior, user permissions, and current storage compatibility. Avoid logging secrets or full customer records. Test a known order with the same account, then compare API results to the admin. Retry GET safely; for POST/PUT, use idempotency or a reconciliation check before repeating after a timeout. Keep a support runbook with the request ID, order ID, and safe diagnostic fields.

API reliability depends on pagination, least privilege, and safe retries. Test a known order, follow the endpoint's documented page/continuation behavior, and checkpoint each successful page. For a write, use a stable external reference and a read-after-write check. An API key can be rotated, scoped, and revoked; do not place it in an issue, analytics event, or client bundle. When an integration reports an error, keep the request ID, status, endpoint, and sanitized error code, not the full customer payload. Confirm a staging test before extending the integration to a real store.

An integration needs a checkpoint that can resume after a network failure. Request the smallest field set needed, follow the endpoint's pagination contract, and store the last confirmed page or cursor only after results are persisted. For write operations, use a stable external ID and read the resource back to confirm the change. Distinguish an authentication failure from a permission denial and a missing object. Logs should include status, endpoint, safe correlation ID, and elapsed time, but exclude keys and full addresses. Confirm the same behavior with a non-admin integration account.
""",
      'code': r"""GET /wp-json/wc/v3/orders?per_page=50&page=1
Server-side credentials only
Follow pagination and use a checkpoint
""",
      'lang': 'text',
    },
  {"name": "Hooks: where custom code belongs, and why filters must return",
   "body": r"""WooCommerce is extended through WordPress hooks, and the two kinds behave differently. An action is a moment you can add work to, and its callback returns nothing. A filter is a value passing through, and its callback must return that value, changed or not, or the value becomes null and something downstream breaks in a way that points at the wrong file. Three details decide whether an integration survives an update. Register on a specific hook rather than a general one, declare the priority and the number of arguments you accept, and put the code in a small plugin of your own rather than in the theme, because a theme change removes business logic that the shop depends on.""",
   "code": r'''<?php
/**
 * Plugin Name: Acme Checkout Rules
 * Description: Adds a handling note to orders that contain a fragile item.
 */

add_action( 'woocommerce_checkout_order_processed', 'acme_note_fragile_order', 10, 3 );

function acme_note_fragile_order( $order_id, $posted_data, $order ) {
    foreach ( $order->get_items() as $item ) {
        $product = $item->get_product();
        if ( $product && $product->get_meta( '_fragile' ) === 'yes' ) {
            $order->add_order_note( 'Contains a fragile item: pack with the double box.' );
            return;
        }
    }
}

// a filter must return the value, always
add_filter( 'woocommerce_email_recipient_new_order', 'acme_route_fragile_emails', 10, 2 );

function acme_route_fragile_emails( $recipient, $order ) {
    if ( ! $order instanceof WC_Order ) {
        return $recipient;
    }
    if ( $order->get_meta( '_fragile' ) === 'yes' ) {
        return 'warehouse@example.com';
    }
    return $recipient;
}''',
   "lang": "php"},
  {"name": "Tax and rounding: the two paise that fail reconciliation",
   "body": r"""WooCommerce can hold prices with tax included or excluded, and the setting changes every total you compute. The rule that saves a project: never add up tax yourself from the line items, ask the cart and the order for the totals, because they apply the store's rounding mode and the tax tables in the order they were configured. Rounding happens at a level the setting decides, so a line rounded to two decimals and then summed differs from a total rounded at the end, and the difference is the reconciliation break finance finds a month later. Coupons interact here too: a discount applied before tax changes the tax, applied after it does not, and the store setting decides which one happens.""",
   "code": r'''<?php
// ask the objects, never recompute: they apply the store's rounding and tax tables
$order = wc_get_order( $order_id );

$net_total   = (float) $order->get_total();
$tax_total   = (float) $order->get_total_tax();
$shipping    = (float) $order->get_shipping_total();
$discount    = (float) $order->get_discount_total();

foreach ( $order->get_items() as $item_id => $item ) {
    $line_net = (float) $item->get_total();          // after discount, before tax
    $line_tax = (float) $item->get_total_tax();
    // the sum of the lines is what the gateway charged, to the paise
    printf( "%s: %0.2f + %0.2f tax\n", $item->get_name(), $line_net, $line_tax );
}

// and the check that catches a rounding setting that changed under you
$sum_of_lines = 0.0;
foreach ( $order->get_items() as $item ) {
    $sum_of_lines += (float) $item->get_total() + (float) $item->get_total_tax();
}
if ( abs( $sum_of_lines - ( $net_total + $tax_total ) ) > 0.01 ) {
    error_log( "order {$order_id}: lines do not sum to the order total" );
}''',
   "lang": "php"},
  {"name": "Page cache, object cache, and the cart that must never be cached",
   "body": r"""A WooCommerce shop is a dynamic site with a cache in front of it, and the cart is the part that must not be cached by anyone. Three caches matter. The page cache holds rendered HTML, so the cart, checkout and account pages have to be excluded, which most hosts do by path and which a custom template can defeat by not looking like a cart page. The object cache holds query results in memory, and WooCommerce uses it heavily for product and term lookups, so a stale key is a price that does not change. The transients API is the same store with an expiry, which is the right place for an expensive report rather than a request path. Measure with the cache on, because a shop that is fast only when logged in as admin is a shop that is slow for everyone.""",
   "code": r'''<?php
// an expensive query cached for ten minutes, keyed by the inputs that change it
function acme_top_sellers( int $days = 30 ): array {
    $key = 'acme_top_sellers_' . $days;
    $cached = get_transient( $key );
    if ( is_array( $cached ) ) {
        return $cached;
    }

    global $wpdb;
    $rows = $wpdb->get_results(
        $wpdb->prepare(
            "SELECT order_item_name AS name, SUM(product_qty) AS units
               FROM {$wpdb->prefix}woocommerce_order_items
              WHERE order_item_type = 'line_item'
                AND order_id IN (
                    SELECT ID FROM {$wpdb->prefix}posts
                     WHERE post_type = 'shop_order'
                       AND post_date > DATE_SUB( NOW(), INTERVAL %d DAY )
                )
              GROUP BY order_item_name
              ORDER BY units DESC
              LIMIT 10",
            $days
        ),
        ARRAY_A
    );

    set_transient( $key, $rows, 10 * MINUTE_IN_SECONDS );
    return $rows;
}

// and the pages that must never be served from a page cache
add_action( 'template_redirect', function () {
    if ( function_exists( 'is_cart' ) && ( is_cart() || is_checkout() || is_account_page() ) ) {
        if ( ! defined( 'DONOTCACHEPAGE' ) ) {
            define( 'DONOTCACHEPAGE', true );
        }
    }
} );''',
   "lang": "php"},
  {"name": "Security in a store: nonces, capabilities, escaping, and the server as the judge",
   "body": r"""A shop has three kinds of request that need checking, and each has its own tool. A form or an AJAX call from your own page needs a nonce, which proves the request came from a page you rendered, not that the user is allowed to do it. The permission itself is a capability check, such as manage_woocommerce, and it is the one that matters, because a nonce is not authorization. Anything that reaches the database needs preparation, and anything that goes back into HTML needs escaping at the point of output. The client-side check is a convenience for the user, never a rule: prices, discounts and shipping are recomputed on the server, because the browser is the attacker's machine.""",
   "code": r'''<?php
add_action( 'wp_ajax_acme_apply_credit', 'acme_apply_credit' );

function acme_apply_credit(): void {
    // 1. the request came from our page
    check_ajax_referer( 'acme_credit_nonce', 'nonce' );

    // 2. and this user is allowed to do it
    if ( ! current_user_can( 'manage_woocommerce' ) ) {
        wp_send_json_error( array( 'message' => 'Not allowed' ), 403 );
    }

    // 3. the input is treated as hostile until it is cleaned
    $order_id = isset( $_POST['order_id'] ) ? absint( wp_unslash( $_POST['order_id'] ) ) : 0;
    $amount   = isset( $_POST['amount'] ) ? (float) wp_unslash( $_POST['amount'] ) : 0.0;

    $order = wc_get_order( $order_id );
    if ( ! $order || $amount <= 0 || $amount > (float) $order->get_total() ) {
        wp_send_json_error( array( 'message' => 'Invalid amount' ), 400 );
    }

    $order->add_order_note( sprintf( 'Store credit applied: %0.2f', $amount ) );
    $order->save();

    wp_send_json_success( array( 'note' => 'Credit applied' ) );
}

// and the output is escaped where it is printed, not where it is stored
echo '<p>' . esc_html( $order->get_order_number() ) . '</p>';''',
   "lang": "php"},
  {"name": "Testing a store: a clone, a test gateway, and orders you can create on demand",
   "body": r"""You cannot test a shop on the live site, and you cannot test it on an empty install either, because the bugs live in the interaction between the theme, six plugins and the tax tables. The setup that works is a clone of production with payment in test mode, a test gateway that can be told to decline, and a script that creates the orders you need rather than a person clicking through checkout twenty times. Then the cases worth running are the boring ones: a coupon at its expiry minute, a partial refund, a variation that goes out of stock mid-checkout, and an order email with a non-ASCII name. A staging clone also lets you rehearse the plugin update that scares you.""",
   "code": r'''#!/bin/bash
set -euo pipefail

# 1. a copy of the live database into a staging site, never the other way round
wp db export /tmp/live.sql
wp db import /tmp/live.sql --url=staging.example.com

# 2. payments in test mode, so a real card is never charged
wp option update woocommerce_ccavenue_settings --format=json <<'JSON'
{"enabled":"yes","mode":"test","title":"Card (test)"}
JSON

# 3. orders you can reproduce, instead of clicking through checkout by hand
wp wc order create --user=1 --status=processing \
  --line_items='[{"product_id":123,"quantity":2}]' \
  --billing='{"first_name":"Test","email":"test@example.com"}' \
  --payment_method="ccavenue"

# 4. and the refund path, which is where the accounting bugs are
wp wc order update 4321 --status=refunded
wp wc order note create 4321 --note="partial refund test: 250.00" --user=1''',
   "lang": "php"},
  {"name": "Email and transactional templates",
   "body": r"""Order emails are the part of a store customers judge it by, and they are generated from templates inside the plugin. The rule is the same as with any plugin file: do not edit it, override it in the theme at woocommerce/emails/ and keep the override to the smallest change, because a plugin update rewrites the original and your edit disappears without an error. Recipients and content are filters, so routing a warehouse copy or adding a line to the footer is a filter rather than a template fork. Then send a real one to a real mailbox, because the failure modes are delivery rather than rendering: the site sends from a domain with no SPF record, the mail lands in spam, and nobody notices until a customer says they never got the confirmation.""",
   "code": r'''<?php
// add a warehouse copy of the new order email, without touching the template
add_filter( 'woocommerce_email_recipient_new_order', function ( $recipient, $order ) {
    if ( ! $order instanceof WC_Order ) {
        return $recipient;
    }
    return $recipient . ', warehouse@example.com';
}, 10, 2 );

// add one line to the footer of every customer email
add_action( 'woocommerce_email_footer', function ( $email ) {
    if ( $email->id === 'customer_processing_order' ) {
        echo '<p style="font-size:12px">Questions? Reply to this email and a person will answer.</p>';
    }
} );

// and the setting that decides whether mail arrives at all: a from-address on
// a domain with SPF and DKIM, not the default wordpress@the-server-hostname
add_filter( 'woocommerce_email_from_address', function () {
    return 'orders@example.com';
} );''',
   "lang": "php"},
  {"name": "Long jobs belong on Action Scheduler",
   "body": r"""Sending five thousand back-in-stock emails inside a page request times out, and a cron job that does it in one pass does the same thing more slowly. WooCommerce ships Action Scheduler for exactly this: you queue a job, it runs in the background in small batches, and the queue survives a deploy because it lives in the database. Three habits make it usable. Schedule one action per item rather than one action for the whole list, so a failure is one item and not the run. Check whether the action is already scheduled before you queue it, or a page refresh queues it twice. And give the action a unique hook name with an argument that identifies the work, so a retry is idempotent.""",
   "code": r'''<?php
// queue one background job per order, and never the same one twice
function acme_queue_review_request( int $order_id ): void {
    $hook = 'acme_send_review_request';
    $args = array( $order_id );

    if ( as_has_scheduled_action( $hook, $args, 'acme' ) ) {
        return;                                   // already queued, so do not queue again
    }

    as_schedule_single_action(
        time() + 7 * DAY_IN_SECONDS,              // a week after the order
        $hook,
        $args,
        'acme'                                    // a group, so the queue is readable
    );
}

add_action( 'acme_send_review_request', function ( int $order_id ) {
    $order = wc_get_order( $order_id );
    if ( ! $order || $order->get_meta( '_review_requested' ) === 'yes' ) {
        return;                                   // idempotent: a retry does nothing
    }

    wp_mail(
        $order->get_billing_email(),
        'How was your order?',
        'One question, two clicks: https://example.com/review?order=' . $order_id
    );

    $order->update_meta_data( '_review_requested', 'yes' );
    $order->save();
} );''',
   "lang": "php"},
  {"name": "Updating a store without breaking it",
   "body": r"""A WooCommerce update is three updates at once: WordPress, the plugins, and the theme, each able to break the other. The order that works is a staging clone, the update applied there, and a checklist run against it: add to cart, checkout with the test gateway, an order email, a refund, and the payment webhook. Pin the versions in composer or in your deploy script so a plugin cannot update itself on a Friday. Two specific things bite: an extension that still reads the posts table after High Performance Order Storage is enabled, and a checkout block that a plugin has not declared compatible, which renders a fallback that looks fine and behaves differently. Check both before the update, not after.""",
   "code": r'''#!/bin/bash
set -euo pipefail

# what is installed, what is outdated, and which plugins claim block compatibility
wp plugin list --fields=name,version,status,update
wp wc hpos status

# pin what you have, so nothing updates itself between deploys
wp plugin list --format=json | jq -r '.[] | "\(.name):\(.version)"' > plugin-lock.txt

# rehearse on the clone, then run the same five checks a customer would
wp plugin update --all --dry-run
wp wc order create --user=1 --status=processing \
  --line_items='[{"product_id":123,"quantity":1}]' \
  --payment_method="ccavenue"
wp wc order note create 4322 --note="update rehearsal ok" --user=1

# and only then, on live, with a database backup taken first
wp db export /tmp/live-before-update.sql''',
   "lang": "php"},
  {"name": "Subscriptions are not repeated orders",
   "body": r"""A subscription is a contract with a schedule, not a row you create every month. The renewal engine owns the next payment date, the retry schedule and the state of the contract, and an order is what a renewal produces. That distinction decides the design. A failed renewal is a subscription in a dunning state rather than a failed order, so the retry ladder and the email sequence belong to the subscription. A pause, a skip, a plan change and a prorated upgrade all edit the contract and then produce an order, and none of them are a refund. The mistake is building renewals as a cron that creates orders, because the moment a customer pauses or a card fails, the cron and the customer's expectation disagree and nobody can say which one is right.""",
   "code": r'''<?php
// the renewal is the subscription's job; the order is its output
$subscription = wcs_get_subscription( $subscription_id );

if ( ! $subscription || ! $subscription->has_status( 'active' ) ) {
    return;                                   // a paused or cancelled contract renews nothing
}

// a plan change edits the contract, then the next renewal uses the new price
$subscription->set_total( 1499.00 );
$subscription->add_order_note( 'Plan changed to Pro from the next renewal.' );
$subscription->save();

// and a failed renewal is a state on the contract, with a retry ladder
add_action( 'woocommerce_subscription_payment_failed', function ( $subscription ) {
    $attempts = (int) $subscription->get_meta( '_failed_payment_attempts' ) + 1;
    $subscription->update_meta_data( '_failed_payment_attempts', $attempts );
    $subscription->save();

    if ( $attempts >= 3 ) {
        $subscription->update_status( 'on-hold', 'Three failed renewal attempts.' );
    }
}, 10, 1 );''',
   "lang": "php"},
  {"name": "Scaling the orders table",
   "body": r"""Orders are the fastest growing table in a shop and the one every report reads. Two things make it survive: the storage the platform now recommends, and the queries you are allowed to write. High Performance Order Storage moves orders out of the posts table into their own tables with their own indexes, which turns a report from a meta-join over millions of postmeta rows into an indexed range scan. The habit that matters more is never querying by meta: an order query filtered on a meta key cannot use an index, so it reads the whole table, and the report that took two seconds at ten thousand orders takes two minutes at a million. Archive what is closed, and report from a copy.""",
   "code": r'''<?php
// slow: a meta filter cannot use an index, so it scans every order
$slow = wc_get_orders( array(
    'limit'      => -1,
    'meta_query' => array( array( 'key' => '_delivery_slot', 'value' => 'evening' ) ),
) );

// better: a first-class field or a lookup table you can index
$fast = wc_get_orders( array(
    'limit'  => 100,
    'status' => array( 'wc-processing', 'wc-completed' ),
    'date_created' => '>' . gmdate( 'Y-m-d', strtotime( '-30 days' ) ),
) );

// and the archive: closed orders older than a year move to a reporting copy
// so the live table stays small enough to index and to back up nightly
global $wpdb;
$wpdb->query(
    $wpdb->prepare(
        "DELETE FROM {$wpdb->prefix}wc_orders
          WHERE status IN ('wc-completed','wc-cancelled','wc-refunded')
            AND date_created_gmt < %s
          LIMIT 5000",
        gmdate( 'Y-m-d H:i:s', strtotime( '-1 year' ) )
    )
);''',
   "lang": "php"},
  {"name": "Multi-currency: a price per currency, not a conversion at checkout",
   "body": r"""Selling in two currencies is a pricing decision before it is a technical one. Converting the store currency at the current rate means the price moves every hour, which customers notice and finance cannot reconcile. Setting a price per currency keeps the number stable and lets you round it to something a human would write, and it means the order stores the currency it was placed in, with its own totals. The three places this breaks: a gateway that does not support the currency, a refund issued in the store currency instead of the order's, and a report that adds two currencies together. Check the gateway first, then the refund path, then the reporting.""",
   "code": r'''<?php
// the price per currency is data on the product, not a conversion at render time
add_filter( 'woocommerce_product_get_price', function ( $price, $product ) {
    $currency = get_woocommerce_currency();
    if ( $currency === get_option( 'woocommerce_currency' ) ) {
        return $price;                        // the store currency keeps its own price
    }

    $local = $product->get_meta( '_price_' . strtolower( $currency ) );
    return $local !== '' ? (float) $local : $price;
}, 10, 2 );

// and a refund must be issued in the currency the order was placed in
$order = wc_get_order( $order_id );
$refund = wc_create_refund( array(
    'order_id' => $order->get_id(),
    'amount'   => 25.00,
    'currency' => $order->get_currency(),     // never the store default
    'reason'   => 'Goodwill',
) );

if ( is_wp_error( $refund ) ) {
    error_log( 'refund failed: ' . $refund->get_error_message() );
}''',
   "lang": "php"},
  ],
  'worked': [
    {
      'title': 'The selected variation does not match the cart',
      'problem': 'A shopper chooses Medium and Blue, but support sees the small red variation in the order.',
      'steps': [
        {
          'text': 'Capture the product page option values, variation ID, SKU, and current price before adding to the cart.',
          'code': 'Expected: Medium / Blue',
          'lang': 'text',
        },
        {
          'text': 'Read the cart line from the server-side cart response and compare its variation ID.',
          'code': 'Check labels, price, quantity, and stock state.',
          'lang': 'text',
        },
        {
          'text': 'Test every supported option combination and a stale page after a catalog edit.',
          'code': 'Do not trust only the selected label in the browser.',
          'lang': 'text',
        },
        {
          'text': 'Fix the mapping and verify the final order line in a development store.',
          'code': 'Keep the product ID and variation ID distinct.',
          'lang': 'text',
        },
        {
          'text': 'Capture a failing selection from the UI and compare the variation ID and option values in the cart API response, then test the same item with a fresh catalog read.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Checkout returns after payment, but the order is still pending',
      'problem': 'A customer completes a gateway flow and returns to the store while the order status remains unchanged.',
      'steps': [
        {
          'text': 'Find the order ID, gateway transaction reference, and callback/webhook delivery status.',
          'code': 'Never use a browser redirect as settlement evidence.',
          'lang': 'text',
        },
        {
          'text': 'Check whether the handler verified the event and reached the order update path.',
          'code': 'Inspect safe logs and one delivery record.',
          'lang': 'text',
        },
        {
          'text': 'Make a timed retry safe by checking the current order and gateway state first.',
          'code': 'Do not create a second order or charge blindly.',
          'lang': 'text',
        },
        {
          'text': 'Test delayed success, cancellation, duplicate event, and declined payment.',
          'code': 'Show a pending explanation when confirmation is delayed.',
          'lang': 'text',
        },
        {
          'text': 'Use an order whose gateway result is pending, then simulate a delayed callback and duplicate delivery. The expected result is one order and one confirmed payment reference.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'An extension loses orders under HPOS',
      'problem': 'A custom admin report queries postmeta and stops showing some orders after a data-store change.',
      'steps': [
        {
          'text': 'Confirm whether HPOS is enabled and inspect the extension compatibility declaration.',
          'code': 'Use a copy of the store for testing.',
          'lang': 'text',
        },
        {
          'text': 'Replace direct post storage reads with WooCommerce order CRUD APIs.',
          'code': 'Read status, totals, and items through supported order objects.',
          'lang': 'text',
        },
        {
          'text': 'Compare the report with the WooCommerce admin and REST API for known order IDs.',
          'code': 'Include migrated and newly created orders.',
          'lang': 'text',
        },
        {
          'text': 'Run the extension tests and verify rollback does not lose orders created during the test.',
          'code': 'Document supported version/storage combinations.',
          'lang': 'text',
        },
        {
          'text': 'Record the storage setting and extension versions before switching. Compare a known old order and a new one through the CRUD API and the admin view.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A webhook retry creates duplicate fulfillment work',
      'problem': 'A receiver times out after asking a warehouse to ship; WooCommerce redelivers the event.',
      'steps': [
        {
          'text': 'Verify the signature on the raw payload and persist the delivery identifier.',
          'code': 'Reject invalid signatures before reading the order body.',
          'lang': 'text',
        },
        {
          'text': 'Store the event in a durable queue before acknowledging it.',
          'code': 'Deduplicate on the event/delivery key and relevant business action.',
          'lang': 'text',
        },
        {
          'text': 'Check the current fulfillment state before a repeated side effect.',
          'code': 'Make the worker safe to rerun.',
          'lang': 'text',
        },
        {
          'text': 'Replay the event in a test store and confirm one external shipment request.',
          'code': 'Keep a manual reconciliation path for ambiguous timeouts.',
          'lang': 'text',
        },
        {
          'text': 'Test a duplicate webhook delivery, worker restart, and downstream timeout. Reconcile the warehouse state before retrying a shipment request.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Treating a product as the selected variation',
      'wrong': 'Add the parent product ID and assume the cart knows which size/color the shopper chose.',
      'right': 'Resolve and verify the exact variation ID and option values before changing the cart.',
      'why': 'The parent product does not uniquely identify all options. Catch it by comparing the variation in the page state, cart line, and final order, including an unavailable combination. Include an option combination that does not exist and assert that the server rejects it instead of creating a default variation line.',
    },
    {
      'title': 'Putting a privileged API key in storefront code',
      'wrong': 'Ship the WooCommerce REST key to a browser to make checkout easier.',
      'right': 'Use the customer-facing Store API for the storefront and keep privileged credentials on the server.',
      'why': 'A browser bundle is visible to customers. Catch this in a built asset scan and revoke any exposed key; then use a server-side integration with limited access. Test with a delayed stock update and a backorder setting. Capture when the source quantity was read and what checkout actually accepted.',
    },
    {
      'title': 'Reading order storage directly',
      'wrong': 'Query wp_posts and postmeta as if every order must always live there.',
      'right': 'Use WooCommerce CRUD/data-store APIs and verify HPOS compatibility.',
      'why': 'Order storage can use dedicated tables. Catch it on a test store with HPOS enabled and compare known order IDs against the supported API. Inspect the built JS and network requests for privileged credentials. Test checkout without loading a manager-only REST key.',
    },
    {
      'title': 'Assuming webhooks are exactly once',
      'wrong': 'Run a shipment action every time an order-created event arrives.',
      'right': 'Verify the raw-body signature, deduplicate events, and make each side effect idempotent.',
      'why': 'Timeouts and retries can repeat delivery. Catch it with a replay test and compare the number of unique shipments with event deliveries. Reconcile order ID, gateway reference, refund record, and receipt before a retry. A redirect alone is not evidence that payment was captured.',
    },
    {
      'title': 'Treating payment, order, and shipment as one status',
      'wrong': 'Mark an order complete when payment returns, even if only one package shipped.',
      'right': 'Track payment settlement, order state, and fulfillment allocations separately.',
      'why': 'An order can split, refund, or wait for delayed payment confirmation. Catch it with a partial shipment and a delayed callback scenario before customer notification. Replay the exact event twice, then stop the worker after durable queue receipt and restart it. Confirm one business action and one tracked result.',
    },
  ],
  'interview': [
    {
      'q': 'What is the difference between a WooCommerce product and a variation?',
      'a': 'The product defines the catalog item and option structure; the variation is a specific combination that may have its own SKU, price, image, and stock. The cart must carry the chosen variation.',
    },
    {
      'q': 'How would you diagnose a cart line with the wrong option?',
      'a': 'Compare the option values, variation ID, SKU, server cart response, and final order line. Reproduce every supported combination and test stale page state.',
    },
    {
      'q': 'When should an extension use the Store API instead of the REST API?',
      'a': 'Use Store API patterns for customer-facing product, cart, and checkout interactions. Privileged management resources belong on the server behind the REST API and appropriate authorization.',
    },
    {
      'q': 'How do Checkout Blocks affect a payment gateway extension?',
      'a': 'Blocks have a separate client integration/registration path. Verify whether the gateway supports the block checkout, implement the documented integration, and test both client and server validation.',
    },
    {
      'q': 'What is HPOS and how should an extension access orders?',
      'a': "HPOS stores order data in dedicated tables behind WooCommerce CRUD/data-store APIs. Use supported order objects and test the extension's compatibility instead of querying postmeta directly.",
    },
    {
      'q': 'How do you verify a WooCommerce webhook?',
      'a': 'Use the configured secret to compare an HMAC-SHA256 signature over the raw request body, then validate the event and persist it safely before processing.',
    },
    {
      'q': 'How do you prevent a webhook retry from shipping twice?',
      'a': "Persist a deduplication key, check the current fulfillment state, and make the worker's external action idempotent. Test a timeout and replay.",
    },
    {
      'q': 'How can one order have more than one fulfillment?',
      'a': "Items can be allocated separately to locations or packages. Track each fulfillment's items, state, tracking, and notifications separately from the order's payment state.",
    },
    {
      'q': 'What should you check before repeating an API write after a timeout?',
      'a': 'Read the current order or gateway state, use a safe idempotency/reconciliation key, and only retry when the previous result is known or the action is repeat-safe.',
    },
    {
      'q': 'How do you test a refund or partial fulfillment safely?',
      'a': 'Use a development store and known test order; verify amount/line allocation, gateway result, order record, notification, and inventory behavior without exposing customer or payment details.',
    },
  {"q": "A filter you added returns nothing and a price shows as blank. What happened?",
   "a": r"""The callback did not return the value. A filter is a value passing through, so returning nothing replaces the value with null, and the symptom appears downstream in a template rather than in my code. I check that every filter returns its input on every path, including the early return when the condition does not apply, and I keep the callback's accepted arguments and priority declared so it is registered as intended."""},
  {"q": "Where does the tax rounding difference come from, and how do you avoid it?",
   "a": r"""From rounding at two levels: the store can round each line and then sum, or sum and round the total, and the setting decides which. I never recompute tax from line items. I read the totals from the order and cart objects, which apply the same setting the checkout did, and I run a reconciliation check that the lines sum to the order total within a paisa. Coupons add the second variable, because a discount before tax changes the tax and one after does not."""},
  {"q": "A customer says the cart shows an old price. Where do you look?",
   "a": r"""Caches in order: the page cache, which must exclude cart and checkout and sometimes does not because a custom template does not look like a cart page to the host's rules; the object cache, where a stale product key survives a price change until it expires; and finally the browser. I reproduce logged out, because an admin session usually bypasses both caches and hides the problem."""},
  {"q": "What checks does an AJAX endpoint in a store need?",
   "a": r"""A nonce to prove the request came from a page we rendered, a capability check to prove this user may do it, and sanitising on the way in with escaping at the point of output. The nonce is not authorization, which is the mistake I see most. And any value that affects money is recomputed on the server, because the browser is the attacker's machine."""},
  {"q": "How do you test a checkout change before it goes live?",
   "a": r"""On a clone of production with payments in test mode, with orders created by script rather than by hand so the cases are reproducible: a coupon at its expiry minute, a partial refund, a variation going out of stock mid-checkout, and an email with a non-ASCII name. That clone is also where I rehearse plugin updates, because the bugs live in the interaction between the theme, the plugins and the tax settings."""},
  {"q": "An order email never arrived. What do you check?",
   "a": r"""Whether the site sent it and whether it was delivered, in that order. The WooCommerce email log or the mail plugin tells me it was generated, the from-address tells me the domain, and the domain's SPF and DKIM records tell me whether receiving servers will trust it. Rendering problems are visible in the preview; delivery problems are only visible in a real mailbox, which is why I send a real one after every template change."""},
  {"q": "How do you send five thousand emails without timing out?",
   "a": r"""Action Scheduler, one action per recipient, so a failure costs one item rather than the run. I check as_has_scheduled_action before queueing so a page refresh does not double the list, name the hook and its arguments so the action is idempotent, and put the queue in its own group so it is readable in the admin. The work runs in batches in the background and survives a deploy because the queue is in the database."""},
  {"q": "How do you update plugins on a live store without breaking checkout?",
   "a": r"""On a staging clone first, with the same five checks a customer would run: add to cart, checkout with the test gateway, an order email, a refund, and the payment webhook. I pin versions so nothing updates itself, and I check the two things that bite: an extension still reading the posts table after HPOS is on, and a checkout block whose plugin has not declared compatibility. Then the live update, with a database backup taken first."""},
  ],
  'practice': [
    {
      'task': 'Create a variable product catalog and verify the selected variation and stock from storefront to order.',
      'good': 'Every supported option maps to the expected ID and price, unavailable variants are rejected, and the saved order line is checked.',
    },
    {
      'task': 'Build a webhook receiver that verifies HMAC, stores event IDs, queues work, and makes one fulfillment action idempotent.',
      'good': 'An invalid signature is rejected, a duplicate event is recognized, and a timeout/replay produces one shipment request.',
    },
    {
      'task': 'Run an extension compatibility check with HPOS enabled on a staging store.',
      'good': 'The extension reads orders through CRUD APIs, the report matches known orders, and rollback preserves newly created records.',
    },
  ],
  'next': [
    [
      'HPOS developer documentation',
      'https://developer.woocommerce.com/docs/features/orders/high-performance-order-storage',
    ],
    [
      'HPOS extension recipe book',
      'https://developer.woocommerce.com/docs/features/orders/high-performance-order-storage/recipe-book',
    ],
    [
      'WooCommerce Store API',
      'https://developer.woocommerce.com/docs/apis/store-api/',
    ],
    [
      'WooCommerce webhooks',
      'https://developer.woocommerce.com/docs/apis/rest-api/v3/webhooks',
    ],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: independent apparel merchant',
    'context': 'This illustrative case describes a generic small apparel merchant, not a named store. The catalog has size/color variations, two stock locations, an online checkout, and customer support that needs truthful order status. Use fictional product IDs and test orders. Keep real card information, customer addresses, and merchant credentials out of the example and logs.',
    'flow': [
      {
        'text': 'Model product options and identify each sellable variation.',
        'code': r"""Product: Trail Shell
Variations: size x color
""",
        'lang': 'text',
      },
      {
        'text': 'Read stock from the configured source and show an honest cart state.',
        'code': 'At add-to-cart: validate variation and available quantity',
        'lang': 'text',
      },
      {
        'text': 'Accept payment through the configured gateway and record the order reference.',
        'code': 'Do not log full payment details.',
        'lang': 'text',
      },
      {
        'text': 'Allocate order items to one or more fulfillments and send tracking per package.',
        'code': 'Keep shipment state separate from payment state.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A shopper receives a different size than selected.',
        'why': 'The storefront maps a product ID where the cart needs a variation ID.',
        'fix': 'Compare the selected option, variation ID, SKU, cart line, and final order in a test purchase.',
      },
      {
        'what': 'A cart shows stock that checkout rejects.',
        'why': 'The product cache or inventory sync is stale, or stock settings differ for the variation.',
        'fix': 'Check the source quantity, variant stock policy, and timestamp; revalidate at cart and checkout.',
      },
      {
        'what': 'A tracking message covers only part of the order.',
        'why': 'The order was split but notifications assume one package.',
        'fix': "Use each fulfillment's allocated lines and tracking; test a split and partial shipment before enabling customer notices.",
      },
    ],
    'question': "Which record is authoritative for the variation, available stock, payment state, and each package's tracking?",
  },
  {
    'title': 'Sector deployment pattern: multi-location commerce operations',
    'context': 'This illustrative case describes a generic retailer with several fulfillment locations and a separate warehouse integration, not a named company. The store must keep checkout, order storage, and warehouse actions aligned without duplicating orders. Model order, payment, and fulfillment as separate records. A status change in the warehouse should not overwrite a refund or payment result.',
    'flow': [
      {
        'text': 'Create an order and store the event ID plus the WooCommerce order reference.',
        'code': 'Queue event after HMAC verification.',
        'lang': 'text',
      },
      {
        'text': 'Read order lines through CRUD objects so storage choice does not leak into the integration.',
        'code': 'Map variation IDs, not product labels.',
        'lang': 'text',
      },
      {
        'text': 'Allocate lines by location and create separate fulfillment records where needed.',
        'code': 'Keep order/payment and fulfillment states separate.',
        'lang': 'text',
      },
      {
        'text': 'Reconcile webhook results with the warehouse before retrying a timed-out action.',
        'code': 'Deduplicate and make dispatch safe to replay.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'Orders disappear from a reconciliation report after storage changes.',
        'why': 'The integration reads legacy post tables rather than the supported order API.',
        'fix': 'Switch to CRUD/data-store access and compare a known old and new order under HPOS.',
      },
      {
        'what': 'A webhook creates two warehouse shipments.',
        'why': 'The receiver repeated a side effect after a timeout without a deduplication check.',
        'fix': 'Persist the event/action key and inspect current fulfillment state before the retry.',
      },
      {
        'what': 'Support tells a buyer that the order shipped when only payment completed.',
        'why': 'Order, payment, and fulfillment states were collapsed into one status.',
        'fix': 'Check gateway confirmation and each fulfillment record separately; revise the customer message to name what is known.',
      },
    ],
    'question': 'What evidence is required before an integration reports payment received, fulfillment started, or order completed?',
  },
]

PROJECTS = [
  {
    'title': 'A variation-safe catalog importer',
    'brief': 'Import a small fictional catalog with variable products and compare the results from the API and storefront.',
    'time': 'One weekend',
    'stack': 'WooCommerce staging store, REST API, CSV fixture, test script',
    'steps': [
      {
        'text': 'Define a mapping from external SKU and option values to product and variation IDs.',
        'code': 'Keep a duplicate policy and source timestamp.',
        'lang': 'text',
      },
      {
        'text': 'Validate required fields and create/update products using supported endpoints.',
        'code': 'Do not log API secrets.',
        'lang': 'text',
      },
      {
        'text': 'Read each variation back and check price, SKU, stock, image, and visibility.',
        'code': 'Use a small test catalog.',
        'lang': 'text',
      },
      {
        'text': 'Add an unavailable option and a repeated import to test safety.',
        'code': 'Reprocessing the same source row should not duplicate a variant.',
        'lang': 'text',
      },
    ],
    'done': [
      'A chosen option maps to the expected variation and SKU.',
      'A malformed row is reported without corrupting the rest of the catalog.',
      'Replaying the fixture does not create duplicate variations.',
      'The storefront and saved order line show the same selected variation.',
    ],
    'learn': 'Catalog correctness depends on stable identifiers and testing the same choice at the storefront, cart, and order boundaries. An invalid variation is rejected without changing the product; re-importing the same data does not create duplicate SKUs.',
  },
  {
    'title': 'A webhook-to-fulfillment adapter',
    'brief': 'Build a test integration that accepts order events, verifies signatures, queues work, and safely coordinates one fulfillment request.',
    'time': 'Two weekends',
    'stack': 'WooCommerce staging site, PHP or Node service, durable queue, request inspector',
    'steps': [
      {
        'text': 'Configure a test webhook topic and secret in staging.',
        'code': 'Use a non-production endpoint and sample orders.',
        'lang': 'text',
      },
      {
        'text': 'Verify HMAC against the raw request body before parsing JSON.',
        'code': 'Reject invalid signature and record a safe diagnostic.',
        'lang': 'text',
      },
      {
        'text': 'Persist event ID and order reference before returning success.',
        'code': 'Deduplicate repeated deliveries.',
        'lang': 'text',
      },
      {
        'text': 'Use WooCommerce order/fulfillment APIs and an idempotent worker action.',
        'code': 'Check current state before retry.',
        'lang': 'text',
      },
      {
        'text': 'Test malformed payload, invalid signature, duplicate event, timeout, and partial fulfillment.',
        'code': 'Record one expected external shipment per line allocation.',
        'lang': 'text',
      },
    ],
    'done': [
      'Invalid signatures cannot start fulfillment work.',
      'Duplicate delivery is stored once or safely recognized.',
      'A timeout and replay do not duplicate the external action.',
      'A partial shipment and tracking event are visible as separate fulfillment state.',
    ],
    'learn': 'A webhook is a delivery signal, not an exactly-once transaction. Durable receipts, deduplication, reconciliation, and idempotency make the integration supportable. The webhook receiver verifies raw bytes, records a unique key, queues durably, and passes duplicate/timeout replay tests.',
  },
  {
    'title': 'An HPOS-compatible order support view',
    'brief': 'Build a safe internal report that helps support locate a test order, its payment reference, refunds, and fulfillment records.',
    'time': 'One weekend',
    'stack': 'WooCommerce staging store, CRUD APIs, admin screen or CLI, test data',
    'steps': [
      {
        'text': 'Choose only fields needed for the support task and keep customer data minimal.',
        'code': 'Order ID, status, total, safe gateway reference, fulfillment IDs.',
        'lang': 'text',
      },
      {
        'text': 'Read orders through WooCommerce CRUD/data-store APIs.',
        'code': 'Do not query postmeta directly for order logic.',
        'lang': 'text',
      },
      {
        'text': 'Render payment, order, refund, and fulfillment states as separate facts.',
        'code': 'Include source timestamp and order reference.',
        'lang': 'text',
      },
      {
        'text': 'Test the view with HPOS enabled and with an account lacking order-management capability.',
        'code': 'Verify access and known results.',
        'lang': 'text',
      },
    ],
    'done': [
      'A known order matches the WooCommerce admin under HPOS.',
      'No API key or full payment data appears in browser assets or logs.',
      'A restricted user cannot read the support view.',
      'Refund and fulfillment states are distinct and explainable.',
    ],
    'learn': 'A support view should reduce lookup time without becoming a second, privileged system of record. The report works with the selected HPOS setting and returns only approved fields to an authorized support account.',
  },
]

INTERVIEW_KINDS = ['fundamentals', 'practical', 'system design', 'practical', 'system design', 'debugging', 'system design', 'practical', 'debugging', 'practical', 'fundamentals', 'debugging', 'debugging', 'practical', 'practical', 'debugging', 'practical', 'practical']

DIAGRAMS = {
  "concept": {
    'Cart, Store API, and Checkout Blocks': {
      "svg": chain([
          {
            't': 'Selected variation',
            's': 'specific option ID and quantity',
            'f': 'fails when the parent product ID is used instead',
          },
          {
            't': 'Store API cart',
            's': 'server validates line and totals',
            'f': 'fails when a stale browser total is trusted',
          },
          {
            't': 'Checkout validation',
            's': 'address, shipping, and payment choice',
            'f': 'fails when a block gateway is not registered',
          },
          {
            't': 'Gateway event',
            's': 'processor confirms or declines',
            'f': 'fails when a redirect is treated as settlement',
          },
          {
            't': 'Order and fulfillment',
            's': 'order record plus package work',
            'f': 'fails when payment and shipment are one status',
          },
        ]),
      "caption": 'A selected variation moves through a server-validated cart and checkout; payment confirmation and fulfillment are separate events.',
      "steps": steps(*(('Selected variation', 'The browser collects option values and quantity.', 'The exact variation ID enters the cart.', 'A product ID alone cannot name every size or color.'), ('Store API cart', 'The server recalculates cart lines and totals.', 'Checkout displays current cart state.', 'A cached page can show an old price or availability.'), ('Checkout validation', 'The store checks address, shipping, and payment selection.', 'A valid checkout creates an order request.', 'Block checkout needs a compatible payment integration.'), ('Gateway event', 'The payment processor returns a result or later callback.', 'Only a verified result updates payment state.', 'A success redirect is not proof of settlement.'), ('Order and fulfillment', 'The order records the purchase and fulfillment records handle packages.', 'The buyer sees payment and shipment state separately.', 'A split order may have multiple packages and tracking IDs.'))),
    },
    'Webhooks, signature verification, and idempotency': {
      "svg": chain([
          {
            't': 'Webhook request',
            's': 'topic, headers, raw body',
            'f': 'fails when parsed or changed bytes are verified',
          },
          {
            't': 'HMAC check',
            's': 'signature matches shared secret',
            'f': 'fails when secret is exposed or signature ignored',
          },
          {
            't': 'Deduplication record',
            's': 'event/action key stored once',
            'f': 'fails when timeout retries repeat the effect',
          },
          {
            't': 'Durable queue',
            's': 'payload and order reference persist',
            'f': 'fails when success is returned before storage',
          },
          {
            't': 'Idempotent worker',
            's': 'reads current order and fulfillment state',
            'f': 'fails when warehouse shipment is created twice',
          },
        ]),
      "caption": 'A webhook is verified and durably queued; a safe worker checks current state before each side effect.',
      "steps": steps(*(('Webhook request', 'Receive the raw body and delivery headers.', 'The signature check must use the original bytes.', 'Parsing JSON before verification can change bytes.'), ('HMAC check', 'Compute and compare the signature using the configured secret.', 'Reject unauthenticated events before side effects.', 'A secret in logs or browser code can let an attacker forge events.'), ('Deduplication record', 'Store a delivery or business-operation key with a unique constraint.', 'A retry can be recognized before queueing the same work.', 'A second delivery may arrive after the first worker already acted.'), ('Durable queue', 'Persist the event before acknowledging receipt.', 'Workers can retry after process interruption.', 'A memory-only queue loses accepted events on restart.'), ('Idempotent worker', 'Read the current order and fulfillment state before action.', 'The external operation is safe to repeat or reconcile.', 'A timeout can hide success; do not create a second shipment blindly.'))),
    },
  },
}

VIDEOS = {
  'Products, attributes, and variations': {
    'id': 's-IgX-PpMDI',
    'title': 'WooCommerce Variable Product Tutorial: Custom Prices, Images & Categories (2026)',
    'channel': 'Darrel Wilson Clips',
    'length': '6:42',
    'views': '360',
    'why': 'A variable-product walkthrough showing catalog choices. Check the selected variation ID and current fields in the WooCommerce developer docs.',
  },
  'Inventory, stock states, and availability': {
    'id': 'E8GJi4O2N4I',
    'title': 'How to Add Product Quantity in WooCommerce',
    'channel': 'Learn with DD',
    'length': '1:02',
    'views': '43',
    'why': 'A short quantity setup tutorial. Use it as a UI orientation, then verify stock policy and availability on the selected variation.',
  },
  'Cart, Store API, and Checkout Blocks': {
    'id': 'EGjY3X868YQ',
    'title': 'Woocommerce Checkout Page Customization | react js | wpgraphql woocommerce | wp-graphql-woocommerce',
    'channel': 'Imran Sayed - Codeytek Academy',
    'length': '11:06',
    'views': '10k',
    'why': "A React and GraphQL checkout customization example. It is a headless/extension example, not a current Checkout Blocks specification; verify the target store's supported API.",
  },
  'Orders, payment states, refunds, and customer receipts': {
    'id': 'H8wTxE91a20',
    'title': 'Complete WooCommerce Tutorial | Setup Your Own eCommerce Website',
    'channel': 'Ferdy․com | Ferdy Korpershoek',
    'length': '2:36:54',
    'views': '25k',
    'why': 'A broad store setup course that shows order concepts in context. Use official docs for current REST fields, refunds, and payment behavior.',
  },
  'HPOS, CRUD objects, and data-store compatibility': {
    'id': '4ZcEYFkRe8w',
    'title': 'How To Speed Up & Optimize WooCommerce Database',
    'channel': 'WP Speed Fix - WordPress Speed Optimization & SEO',
    'length': '25:47',
    'views': '626',
    'why': 'A WooCommerce database performance walkthrough, not an HPOS migration recipe. Use it for query/debugging context and follow the current HPOS CRUD guide for compatibility.',
  },
  'Webhooks, signature verification, and idempotency': {
    'id': '9mYYhgx81tU',
    'title': 'Deep Dive: Verifying Webhook Signatures | Secure Automations | Nirvik Ready',
    'channel': 'Nirvik Ready',
    'length': '3:49',
    'views': '1',
    'why': "A short webhook-signature session. Pair it with WooCommerce's HMAC docs and test raw-body verification plus duplicate delivery handling.",
  },
  'Shipping, split fulfillment, and tracking': {
    'id': 'JbJEIOnv0FI',
    'title': 'Order Fulfillments Beta: Advanced Shipping Management & Tracking | WooCommerce 10.2',
    'channel': 'WooCommerce',
    'length': '4:01',
    'views': '1.5k',
    'why': 'WooCommerce demonstrates its order fulfillments feature. Check the installed version and supported fulfillment actions before using it in a store.',
  },
  'REST API auth, extension compatibility, and operations': {
    'id': 'ESugG-wgNSI',
    'title': 'WooCommerce REST API Integration',
    'channel': 'WordPress',
    'length': '29:16',
    'views': '73k',
    'why': 'A long-standing WooCommerce REST API tutorial. Endpoint details can change, so verify authentication, pagination, and current API version in the docs.',
  },
}
