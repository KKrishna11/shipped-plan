from diagrams import chain, steps

PAGE = {
  'title': 'WordPress',
  'standfirst': 'WordPress is a content platform and application runtime. Learn how requests become pages, how themes and plugins extend the site, and how to protect the data and releases that keep it working.',
  'what': {
    'plain': 'WordPress is an open-source content management system that combines a content model, themes, plugins, accounts, and a request-serving runtime. A site can use the block editor and block themes, classic PHP themes, or a mix of current extensions. The core query selects content and context; a template and its parts turn that context into a page; plugins add behavior through hooks and APIs. The public REST API can expose selected content and custom endpoints. A WordPress site is not only a theme or a database table. Its behavior also depends on the core version, extensions, PHP runtime, web server, and host.',
    'picture': 'A visitor asks for /events/summer/. WordPress parses the route, builds a query, chooses an archive template through its hierarchy, loads blocks and styles, and returns HTML. A plugin can add an event type or a filter, but that plugin should not quietly bypass a permission check. An editor publishes a page through the content API, while a backup and release process protect recovery. When a page looks wrong, check the request, content type, template, plugin hooks, and cache separately.',
    'aside': 'Choose the smallest extension point that owns the behavior. A page layout belongs in a theme; reusable business behavior usually belongs in a plugin.',
  },
  'why': {
    'problem': 'Content teams need to publish and maintain pages without a developer editing every line of markup. Developers need a platform that can be extended for content types, workflows, and integrations while preserving roles and an editable admin experience.',
    'before': 'A small static site is easy to understand, but a changing catalog of articles, events, staff, or member resources often needs structured editing, search, permissions, and scheduled publishing. WordPress supplies shared content and extension patterns. It does not remove the need to plan ownership, update compatibility, accessibility, security, backups, or deployment.',
    'aside': 'A plugin count is not a quality score. Each dependency adds behavior and an update surface.',
  },
  'concepts': [
    {
      'name': 'The request cycle and template hierarchy',
      'body': r"""A page request contains a path, query arguments, and site state. WordPress parses the request, determines what content and archive context it represents, and the template loader searches a hierarchy for an appropriate template. The exact first match depends on the query type: a singular post, archive, search, front page, or not-found page can follow different paths. A theme then supplies templates and parts, while plugins may change the query or add rendering hooks. Learn to inspect the selected template before overriding it. A child theme can alter a parent theme without changing the original, but a template override can still become stale when the parent structure changes. In a block theme, the template may be assembled as block markup and theme settings instead of a classic PHP file. Keep the URL, query, content type, chosen template, and relevant hook in a small debugging record. This makes a front-end mismatch easier to reproduce and avoids fixing the wrong layer. Failure mode and diagnosis: one URL shows the wrong layout after a theme update. Compare the queried object, selected hierarchy path, child-theme override, and cache state. Test another URL of the same type before changing the whole theme. A correct hierarchy is a search rule, not a guarantee that the site has a matching file.

A reliable template diagnosis starts from the URL that failed and the content object the query resolved, then checks the hierarchy in order. Do not change rewrite rules or flush permalinks on every request; a rewrite change is a deliberate admin operation and should be followed by a route check. Compare one failing archive with a known working archive of the same type. If the URL is correct but the HTML is old, check a page cache and any theme-level saved template before editing a file. A child theme can be a safe customization boundary, but every override creates a maintenance obligation when the parent theme changes. Record which layer owns the fix so another developer can reproduce it.
""",
      'code': r"""Request -> route/query -> queried content -> template hierarchy -> blocks/parts -> rendered response
Check the selected template before changing CSS.
""",
      'lang': 'text',
    },
    {
      'name': 'Block themes, template parts, and theme.json',
      'body': r"""A block theme describes templates and reusable parts with blocks, while theme.json can set global styles, settings, and editor behavior. This lets an editor change layouts in the site editor and keeps design options connected between editor and front end. Patterns offer reusable arrangements, but they are not a replacement for a clear template hierarchy. Classic themes use PHP templates and the loop; block themes follow a different file and rendering model. Before copying an example, identify the active theme style and target WordPress version. Organize the block theme around actual page families such as single content, archive, search, and page templates. Put shared header, footer, or navigation blocks in template parts rather than duplicating them. Use the editor for design choices an editor should own, and keep hard rules in templates or code. Failure mode and diagnosis: a block appears in the editor but the front end ignores a style or template. Confirm which theme is active, whether the file is in the expected location, whether the template is assigned to that content, and whether a saved editor template overrides the file. Test with one page and clear caches before changing global style tokens. Changes to theme.json can affect many templates, so document the tokens and regression-check mobile, keyboard, and contrast behavior.

Theme.json is a shared design and editor contract, not a dump of arbitrary CSS. Use named tokens so blocks inherit consistent type, color, and spacing choices; avoid making a global style change to solve one component defect. A template part should represent layout used in more than one place, while a pattern should help an editor insert a reusable arrangement. Confirm which version of the site editor and theme model is active before copying examples, because a block theme and a classic theme do not resolve every template the same way. Test a template change in the editor and the front end, including the mobile breakpoint and keyboard focus. If editor-saved content and a file disagree, identify which one is authoritative for the current page.
""",
      'code': r"""theme.json: settings and style tokens
templates/: page structure
parts/: header, footer, reusable layout
patterns/: reusable content arrangements
""",
      'lang': 'text',
    },
    {
      'name': 'Posts, custom post types, taxonomies, and metadata',
      'body': r"""WordPress posts, pages, custom post types, taxonomies, and metadata solve different modeling problems. A post type gives a kind of content its own editing behavior and query identity; a taxonomy groups related content with terms; metadata stores properties that are not themselves a hierarchy or content category. A site that lists events might register an event type and use taxonomies for location or audience, while dates are validated fields. Do not make a separate post type for every one-off layout or store a list in an unvalidated text field when structured queries are required. Decide which fields authors must edit, which values need indexes or filters, and which content should be available through the REST API. Register labels, capabilities, and REST exposure intentionally. WordPress stores post types in its posts table and uses APIs to query and render them. Failure mode and diagnosis: editorial pages cannot filter reliably, so staff duplicate entries or search descriptions by hand. Draw the entity, category, and field model, then test a query with realistic content. Check whether the type is public, has archive behavior, and exposes the fields the interface needs. A change to a registered type or slug can affect URLs, queries, and integrations. Keep permalinks and redirects in scope during migration.

Separate identity, grouping, and properties in the content model. A taxonomy supports a shared vocabulary and archive; a custom field stores a property; a post type gives the record its own editing and query behavior. Do not create a new type for every layout variant. Check if editors need filtered lists, whether the type should be public or private, and which capabilities should control editing. Query a representative set and inspect what appears in archives, search, REST, and sitemaps. Changing a slug or public setting can affect routes and integrations, so plan redirects and compatibility before migration. Keep sample data that exercises empty and populated values.
""",
      'code': r"""Type: event
Taxonomy: audience, region
Fields: start_at, venue, registration_url
Query: upcoming events by region and start time
""",
      'lang': 'text',
    },
    {
      'name': 'Plugins, hooks, actions, and filters',
      'body': r"""A plugin adds behavior that should remain independent of a theme's presentation. Hooks are named extension points: actions let callbacks perform work at a point in execution, while filters receive a value and return a modified value. Keep callbacks small, namespaced, and easy to disable. Avoid relying on load order or undocumented internal functions. Use activation hooks for one-time setup only, and design deactivation so it does not erase a site's content unexpectedly. Store plugin options deliberately and document which settings change public behavior. Prefer public APIs over direct database writes. Check PHP compatibility, WordPress version constraints, extension dependencies, and multisite behavior before distribution. Failure mode and diagnosis: a plugin change works on the developer machine but fails in production after another extension updates. Reproduce with a minimal plugin set, inspect the PHP error log and hook order, and confirm the expected API exists on the target version. Do not silence all warnings or patch another plugin's files. Add a regression test for the conflicting hook and document the required version or extension relationship. Keep presentation and domain behavior separate so changing themes does not remove core site behavior.

Hooks let independent code cooperate, but callback order and side effects can become invisible. Give custom hooks and functions a prefix or namespace, register behavior on the documented lifecycle point, and keep expensive queries out of hooks that run on every page if they are not needed. Activation and upgrade routines should be repeatable; deactivation should not delete user content by surprise. Document required extensions and the minimum supported runtime. When a hook conflict appears, reproduce it with the smallest relevant set of extensions and log the hook name, callback, and safe context. Never patch vendor plugin files as a permanent fix because an update can overwrite the patch.
""",
      'code': r"""add_action('init', 'events_register_type');
add_filter('the_content', 'events_add_notice');
// Return the filtered value; do not echo from a filter.
""",
      'lang': 'php',
    },
    {
      'name': 'REST API routes, schemas, and permissions',
      'body': r"""The WordPress REST API exposes default routes and allows custom routes. A custom endpoint should have a namespace, route, methods, argument schema, validation/sanitization, and a permission callback. The schema is a contract for clients and helps reject malformed requests. A permission callback must decide whether the current actor may perform the requested operation; returning a nonce alone is not that decision. Cookie authentication for a logged-in admin session uses a REST nonce to help guard cross-site request forgery, while other integrations may use application passwords or authentication extensions. Follow pagination and response formats for the endpoint in use. Avoid exposing private fields just because the route is convenient. Failure mode and diagnosis: an endpoint works as an administrator but returns forbidden or leaks too much for another role. Test with accounts that represent actual roles, inspect the permission callback, and review fields in the response. Check that the client requests only necessary fields and that pagination does not silently stop after the first page. Use an endpoint version or schema migration plan when clients depend on field names. Read access and write access are separate decisions.

A custom route is a public interface and needs a versioned namespace, documented fields, pagination, and an explicit permission decision. Validate request arguments against the data model and return predictable errors, not PHP warnings. For public reads, expose only fields intended for anonymous visitors; for writes, authorize the specific record and operation. Test with a user that lacks permission, not only an administrator. For a sync job, keep a cursor or checkpoint and compare counts so a stopped import can resume without skipping records. If an endpoint changes, support a transition period or coordinate the consumer update instead of silently renaming a field.
""",
      'code': r"""register_rest_route('catalog/v1', '/events', [
  'methods' => 'GET',
  'callback' => 'catalog_list_events',
  'permission_callback' => 'catalog_can_read_events',
  'args' => ['region' => ['sanitize_callback' => 'sanitize_text_field']],
]);
""",
      'lang': 'php',
    },
    {
      'name': 'Capabilities, nonces, validation, and safe output',
      'body': r"""Treat all input as untrusted, including data already in the database and values supplied by an administrator. Validate a value against an explicit allowed format before storing it; sanitize when the input must be normalized; and escape at the point where it is rendered for HTML, an attribute, a URL, or JavaScript. Use a capability check to decide whether the current user may perform the action. A WordPress nonce helps mitigate CSRF, but it is not authentication or authorization and may remain valid for more than one request during its life window. Check a nonce and the actor capability for a state-changing form or endpoint. Keep secrets out of public HTML, logs, and browser JavaScript. Failure mode and diagnosis: a settings form saves malicious markup or lets a lower-privilege user update an option. Trace the value from request to validation, capability check, storage, and output escaping. Test valid and invalid values, a user without the capability, an expired nonce, and output in each rendering context. A sanitization function that removes characters is not a substitute for a domain rule; reject invalid states clearly. Do not use a role name where the decision is about a capability.

Security is a chain of distinct checks. A capability check asks whether the actor can do this action; a nonce helps ensure the request came from the expected flow; validation checks that the data represents an allowed state; escaping protects the output context. File uploads add file type, size, storage, and access questions. A login alone does not authorize editing every object. Test for direct object access using a different account, and inspect both HTML output and REST responses. Remove secrets and private form values from error logs. If a fix only passes as an administrator, the access design is not finished.
""",
      'code': r"""if (!current_user_can('edit_posts')) {
  return new WP_Error('forbidden', 'Not allowed', ['status' => 403]);
}
check_admin_referer('save_event');
$start = sanitize_text_field($_POST['start'] ?? '');
echo esc_html($start);
""",
      'lang': 'php',
    },
    {
      'name': 'Updates, backups, and restore practice',
      'body': r"""A WordPress site includes code, uploads, and a database that can change on different schedules. A backup must cover the parts needed to rebuild the site and should be stored away from the same failure domain. An update may change WordPress core, a plugin, a theme, or the PHP runtime; each can affect compatibility. Before a risky update, take a fresh backup, use a staging copy, run the representative authoring and customer flows, and compare logs and error rates. A completed backup job is not proof a restore works. Practice restoring files and database into a safe environment, then check uploads, permalinks, user access, scheduled jobs, and integration behavior. Failure mode and diagnosis: the dashboard reports a green backup, but a recovery test misses uploads or has stale database state. Check the backup's components, timestamp, destination, and restore procedure. Verify the recovered site, not just the archive file. Keep a change log with the version and rollback action. Automatic updates can reduce lag, but they do not remove the need to test a critical workflow after a change. Host-level backups and WordPress plugin backups may cover different things.

A restore drill should run against the same kinds of components the production site depends on: database, uploads, theme/plugin code, configuration, and external integration setup. Establish how much data loss and downtime are acceptable before selecting backup frequency. Keep the restore target isolated so it cannot send live emails, charge payment, or call a production webhook. A smoke test should verify an editor can publish, a visitor can read, a media file loads, and a scheduled task is present. Do not describe an archive as recoverable until someone has restored it and recorded what was missing. Keep the last known-good release until the new one passes those checks.
""",
      'code': r"""Recovery drill:
1. Restore database and files to staging.
2. Verify uploads, permalinks, and one authoring flow.
3. Check forms, scheduled tasks, and permissions.
4. Record time to restore and missing pieces.
""",
      'lang': 'text',
    },
    {
      'name': 'Deployment, performance checks, and troubleshooting',
      'body': r"""A safe deployment promotes a tested change to the host that owns the site. The exact workflow varies between managed WordPress hosting, container-based delivery, and manual file transfer, so document the actual environment. Keep secrets and site-specific configuration outside the code bundle. Use staging to review a change with representative content, but remember that production may have different traffic, cache state, extensions, and external services. Measure a user task such as opening an archive, searching, or saving a form rather than chasing a single score. Caching must not serve private pages or stale cart/checkout data. When a page fails, distinguish a PHP error, a template mismatch, a REST/API error, a database issue, and a stale cache before applying a fix. Failure mode and diagnosis: a deploy works in staging but live pages are blank or slow. Compare deployed revision, PHP errors, plugin/theme versions, cache status, database load, and the last successful request. Roll back only when the change is the cause and data remains compatible. Do not overwrite production content with an old staging database. A useful incident note states the first observed symptom, scope, most likely change, safe mitigation, and verification result.

Performance work should follow a measured page or workflow. Check server response, database query behavior, cache hit/miss, assets, and third-party calls separately. A cache that improves public pages may be wrong for account, admin, cart, or personalized content. Staging can find compatibility issues, but production has different data volume and traffic, so keep a safe rollback and watch the first live cohort. For incidents, preserve a request ID, time window, affected route, and deployed versions. Avoid clearing every cache before collecting evidence because that can hide the cause and temporarily worsen load.
""",
      'code': r"""Release note: commit and changed extension
Smoke tests: home, archive, one post, one form, REST health
Recovery: revert code if data schema remains compatible
""",
      'lang': 'text',
    },
  {"name": "wpdb and prepared statements",
   "body": r"""WordPress gives you two data layers and the choice matters. For posts, terms and users, use WP_Query and the CRUD functions, because they apply caching, permissions and hooks you would otherwise reimplement. For your own tables, use $wpdb, and use it properly: prepare every value that came from outside, never interpolate it into the SQL string, and remember that prepare takes the placeholders as %d, %s and %f rather than as quoted values. The table prefix is a variable, so a query built with a hardcoded wp_ is a query that breaks on a site with a custom prefix. For schema, dbDelta is the migration tool, and it is fussy about formatting: two spaces after PRIMARY KEY, one column per line.""",
   "code": r'''<?php
global $wpdb;

$table = $wpdb->prefix . 'acme_events';

// the value is passed as a placeholder, never pasted into the string
$rows = $wpdb->get_results(
    $wpdb->prepare(
        "SELECT id, kind, created_at FROM {$table}
          WHERE user_id = %d AND kind = %s
          ORDER BY created_at DESC
          LIMIT %d",
        $user_id,
        $kind,
        50
    ),
    ARRAY_A
);

// a write, with the format of each column declared so nulls and numbers behave
$wpdb->insert(
    $table,
    array( 'user_id' => $user_id, 'kind' => $kind, 'created_at' => current_time( 'mysql', true ) ),
    array( '%d', '%s', '%s' )
);

// and the schema, applied on activation through dbDelta
function acme_install_table(): void {
    global $wpdb;
    $table   = $wpdb->prefix . 'acme_events';
    $charset = $wpdb->get_charset_collate();

    require_once ABSPATH . 'wp-admin/includes/upgrade.php';
    dbDelta(
        "CREATE TABLE {$table} (
            id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
            user_id bigint(20) unsigned NOT NULL,
            kind varchar(32) NOT NULL,
            created_at datetime NOT NULL,
            PRIMARY KEY  (id),
            KEY user_kind (user_id,kind)
        ) {$charset};"
    );
}
register_activation_hook( __FILE__, 'acme_install_table' );''',
   "lang": "php"},
  {"name": "Headless WordPress",
   "body": r"""WordPress can be the content system for a front end you build elsewhere: editors keep the block editor and the media library, and a Next or React app reads posts and pages over the REST API or WPGraphQL. The reasons to do it are a front end the theme layer cannot express, a build step that ships static pages, and a team that wants the content workflow without PHP templates. The costs are real and worth stating: you own routing, SEO metadata, redirects and caching, previews need a draft endpoint and a shared secret, and every plugin that assumed it could render on the page now has to expose its data. Authentication for writes needs application passwords or a token, and nothing that uses one may run in the browser.""",
   "code": r'''<?php
// the content side stays WordPress; the front end asks for JSON
add_action( 'rest_api_init', function () {
    register_rest_route( 'acme/v1', '/homepage', array(
        'methods'             => 'GET',
        'permission_callback' => '__return_true',      // public content only
        'callback'            => function () {
            $hero = get_posts( array( 'post_type' => 'hero', 'numberposts' => 1 ) );
            return array(
                'title'   => get_bloginfo( 'name' ),
                'hero'    => $hero ? array(
                    'heading' => get_the_title( $hero[0] ),
                    'image'   => get_the_post_thumbnail_url( $hero[0], 'full' ),
                ) : null,
                'updated' => get_lastpostmodified( 'GMT' ),
            );
        },
    ) );

    // and a draft endpoint, guarded by a token, so the front end can preview
    register_rest_route( 'acme/v1', '/preview/(?P<id>\d+)', array(
        'methods'             => 'GET',
        'permission_callback' => function ( WP_REST_Request $request ) {
            return hash_equals( ACME_PREVIEW_TOKEN, (string) $request->get_param( 'token' ) );
        },
        'callback'            => function ( WP_REST_Request $request ) {
            $post = get_post( (int) $request['id'] );
            return $post ? array( 'title' => $post->post_title, 'content' => apply_filters( 'the_content', $post->post_content ) ) : null;
        },
    ) );
} );''',
   "lang": "php"},
  {"name": "Internationalisation: strings, plurals and right to left",
   "body": r"""A theme or plugin is translatable when every string a person reads goes through a translation function with a text domain, and when the strings are whole sentences rather than fragments glued together. Concatenation is the mistake that cannot be fixed later, because word order differs between languages and no translator can repair a sentence assembled from three pieces. Plurals need _n with the count, dates and numbers need the locale formatters rather than date(), and a right-to-left language needs its own stylesheet loaded conditionally rather than a mirrored copy of the CSS. Then the file has to be generated and loaded: a .pot for translators, a .mo per locale, and load_theme_textdomain called on after_setup_theme.""",
   "code": r'''<?php
// whole sentences, with the count passed in rather than glued on
$message = sprintf(
    /* translators: %s: customer name */
    __( 'Hello %s, your order is on the way.', 'acme' ),
    $customer_name
);

$items = _n( '%d item in your basket', '%d items in your basket', $count, 'acme' );
printf( esc_html( $items ), (int) $count );

// locale aware dates and numbers, not date() and number_format()
echo esc_html( wp_date( get_option( 'date_format' ), $timestamp ) );
echo esc_html( number_format_i18n( $total, 2 ) );

// load the translations, and the right-to-left stylesheet, at the right time
add_action( 'after_setup_theme', function () {
    load_theme_textdomain( 'acme', get_template_directory() . '/languages' );
} );

add_action( 'wp_enqueue_scripts', function () {
    if ( is_rtl() ) {
        wp_enqueue_style( 'acme-rtl', get_template_directory_uri() . '/rtl.css', array( 'acme' ) );
    }
} );''',
   "lang": "php"},
  {"name": "Scaling a WordPress site",
   "body": r"""Most WordPress sites do not need a bigger server; they need one query fixed and one cache enabled. The order of work: find the slow query, because a meta_query over a large postmeta table is the usual culprit and no amount of hardware fixes an unindexed join; add a persistent object cache, so the options and term lookups that every request makes stop hitting the database; put a full-page cache in front, with the logged-in cookie and the cart paths excluded; and move static files and media to a CDN. A read replica helps read-heavy traffic and breaks the moment a plugin writes and immediately reads. Autoscaling PHP workers without the cache only multiplies the database load, which is the failure mode to name in an interview.""",
   "code": r'''<?php
// 1. find the query that costs the most, rather than guessing
add_action( 'shutdown', function () {
    if ( ! defined( 'SAVEQUERIES' ) || ! SAVEQUERIES ) {
        return;
    }
    global $wpdb;
    $slow = array_filter( $wpdb->queries, fn( $q ) => $q[1] > 0.05 );
    foreach ( $slow as $q ) {
        error_log( sprintf( '%.3fs %s', $q[1], substr( $q[0], 0, 300 ) ) );
    }
} );

// 2. cache the expensive result, keyed by the inputs that change it
function acme_featured_ids( int $limit = 12 ): array {
    $key = 'acme_featured_' . $limit;
    $ids = wp_cache_get( $key, 'acme' );
    if ( false === $ids ) {
        $ids = get_posts( array(
            'post_type'      => 'post',
            'posts_per_page' => $limit,
            'fields'         => 'ids',
            'meta_key'       => 'featured',
            'meta_value'     => '1',
        ) );
        wp_cache_set( $key, $ids, 'acme', 300 );
    }
    return $ids;
}

// 3. and invalidate it where the data changes, or the cache becomes the bug
add_action( 'save_post', function () {
    wp_cache_delete( 'acme_featured_12', 'acme' );
} );''',
   "lang": "php"},
  ],
  'worked': [
    {
      'title': 'A new event archive uses the wrong template',
      'problem': 'Editors report that the event list looks like a post archive after a theme change.',
      'steps': [
        {
          'text': 'Confirm the request URL, queried object, and whether the route resolves as a custom post type archive.',
          'code': '/events/ -> query -> event archive',
          'lang': 'text',
        },
        {
          'text': 'Check the chosen template and the active theme family before editing.',
          'code': r"""Block theme: inspect site editor and templates.
Classic theme: inspect template hierarchy and archive template.
""",
          'lang': 'text',
        },
        {
          'text': 'Test one event and one standard archive so the fix does not change both layouts.',
          'code': 'Expected: event cards show date/venue; standard blog archive remains unchanged.',
          'lang': 'text',
        },
        {
          'text': 'Before editing the theme, record the active theme, query type, template override, and cache layer so the change can be reversed without affecting unrelated pages.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Model a directory without turning metadata into a search problem',
      'problem': 'A community directory needs named organizations, regions, and a public profile page.',
      'steps': [
        {
          'text': 'Choose a custom post type for organizations and a taxonomy for region if editors need to filter by it.',
          'code': r"""Organization: title, address, contact URL
Taxonomy: region
""",
          'lang': 'text',
        },
        {
          'text': 'Decide which fields need validation and which are public in REST responses.',
          'code': r"""Public: name, region, summary
Restricted: editorial notes
""",
          'lang': 'text',
        },
        {
          'text': 'Create sample records and test an archive query and editor permissions.',
          'code': 'Check: search, regional filter, REST response, and edit capability.',
          'lang': 'text',
        },
        {
          'text': 'Add one example record with a missing optional field and one with an invalid field, then check the editor, archive, search, and public API response.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A REST endpoint returns records to the wrong role',
      'problem': 'A custom mobile directory app needs public summaries but must not reveal moderation notes.',
      'steps': [
        {
          'text': 'List response fields and the actors that may read or edit each operation.',
          'code': r"""GET public summary: public
PATCH editorial notes: capability required
""",
          'lang': 'text',
        },
        {
          'text': 'Add schema validation and a permission callback to the write route.',
          'code': 'Reject unknown status and missing region values.',
          'lang': 'text',
        },
        {
          'text': 'Test anonymous, editor, and administrator requests and verify the returned fields.',
          'code': 'Keep allowed/denied cases in integration tests.',
          'lang': 'text',
        },
        {
          'text': 'For each role, test one allowed read, one denied read, and one denied write against a known record. Save the expected status code and fields.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'A plugin update breaks the public registration form',
      'problem': 'A form disappears on the live site after a dependency update, while the dashboard still loads.',
      'steps': [
        {
          'text': 'Preserve the error log, commit/version, and affected URL before disabling extensions.',
          'code': 'Record PHP error, plugin version, and time.',
          'lang': 'text',
        },
        {
          'text': 'Reproduce on staging with a minimal plugin set and compare hook/API changes.',
          'code': 'Check only the form path and its REST/AJAX requests.',
          'lang': 'text',
        },
        {
          'text': 'Apply a tested fix or roll back code, then confirm no submitted records were lost.',
          'code': 'Verify one valid and one invalid submission.',
          'lang': 'text',
        },
        {
          'text': 'Run a staging backup/restore, verify a representative upload and form, then document the production promotion and rollback decision without overwriting fresh content.',
          'code': 'Check: preserve evidence, test the smallest change, then verify the user outcome.',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Using a template override before finding the selected template',
      'wrong': 'Add a broad CSS override and assume WordPress is using the expected archive file.',
      'right': 'Inspect the queried object and the actual hierarchy match, then change the narrowest template or block template.',
      'why': 'A page can use a different query type, saved site-editor template, or child-theme override. Catch it by comparing the same route on staging and reading the chosen template before changing global styles. Add a template screenshot and its selected file path to the issue. When the theme editor supplies a saved template, verify it before assuming the file is active.',
    },
    {
      'title': 'Using a nonce as permission',
      'wrong': 'If the request has a nonce, allow the update.',
      'right': "Check the nonce for CSRF protection and separately check the actor's capability for the action.",
      'why': 'A nonce does not prove identity or authorization. Test with a valid nonce from a lower-privilege account and confirm the permission callback or handler denies the operation. Try a lower-privilege account and an invalid nonce separately. The two checks answer different questions and must not be folded into one pass/fail result.',
    },
    {
      'title': 'Putting business behavior in a theme',
      'wrong': "Store a site directory or integration behavior only in the active theme's functions file.",
      'right': 'Keep reusable content behavior in a plugin and page presentation in the theme.',
      'why': 'Switching themes can remove critical functionality. Catch it by switching to a test theme and inventorying which behavior disappears; keep the stable API and content model in an extension. Switch themes in staging and verify the content type and endpoint still work. If the feature disappears, move behavior into a plugin instead of adding another theme workaround.',
    },
    {
      'title': 'Trusting a backup job without restoring it',
      'wrong': 'Mark recovery complete because a backup task reports success.',
      'right': 'Restore database and files to an isolated site, then verify representative pages and admin tasks.',
      'why': 'Archives can be incomplete or unusable. Catch it by recording a restore drill, including uploads, plugins, permalinks, and auth; keep the last working restore point until the new one passes. Restore to an isolated target and check file count, database tables, media URLs, and a sample admin action. Keep a timestamped restore log.',
    },
    {
      'title': 'Updating several layers at once',
      'wrong': 'Update core, PHP, theme, and every plugin together, then guess which change broke the page.',
      'right': 'Stage compatible changes, run smoke tests, and preserve a rollback path for each release.',
      'why': 'Multiple simultaneous changes obscure the cause and can break shared APIs. Catch it with versioned changes and one reproducible failure case, then roll back only the incompatible layer. Change one dependency at a time and compare route latency, error logs, and the same user flow. Keep the previous working artifact available.',
    },
  ],
  'interview': [
    {
      'q': 'How does WordPress choose a template for a request?',
      'a': 'It builds query context from the request and searches a template hierarchy for the first match. The hierarchy differs by query type, so inspect the queried object and selected template before editing a file.',
    },
    {
      'q': 'What is the difference between an action and a filter?',
      'a': 'An action lets a callback perform work at an execution point. A filter receives a value and returns a modified value. Keep callbacks narrowly scoped and avoid output from a filter.',
    },
    {
      'q': 'When would you use a custom post type rather than post metadata?',
      'a': "Use a type when content needs its own editing/query behavior. Use a taxonomy for a meaningful grouping and metadata for validated attributes. Test the model against the editors' workflows and filters.",
    },
    {
      'q': 'What should a custom REST endpoint define?',
      'a': 'A namespace, route, method, argument schema and validation, response behavior, and a permission callback. Test expected roles and fields instead of treating an administrator request as proof.',
    },
    {
      'q': 'What does a WordPress nonce protect, and what does it not protect?',
      'a': "It helps prevent CSRF for a request in a context. It is not an authentication or authorization check. Verify the user's capability separately.",
    },
    {
      'q': 'How do you safely handle a value from a form?',
      'a': 'Validate it against an allowed format, sanitize only when needed, store it deliberately, and escape it for its final output context. Also check capability and nonce where relevant.',
    },
    {
      'q': 'When should a feature live in a theme or plugin?',
      'a': 'The theme owns presentation. A plugin owns behavior or a content model that should survive a theme change. Keep boundaries small and document dependencies.',
    },
    {
      'q': 'How would you troubleshoot a blank page after an update?',
      'a': 'Preserve the error, identify the changed versions, inspect logs and the failing route, reproduce on staging, then isolate the changed layer and test a rollback or fix.',
    },
    {
      'q': 'What makes a backup useful?',
      'a': 'It covers the files and database needed for recovery, is stored away from the same failure, and has been restored into a safe target with expected behavior checked.',
    },
    {
      'q': 'How can a team measure WordPress performance without guessing?',
      'a': 'Name a user task, collect timing and error evidence, separate cache and database behavior, and compare a known baseline. Avoid changing multiple caching layers without tests.',
    },
  {"q": "When do you use WP_Query and when do you drop to wpdb?",
   "a": r"""WP_Query for posts, terms, users and anything the CMS models, because it brings caching, permissions and the hooks other plugins rely on. wpdb for my own tables and for aggregate reports the query API cannot express. On the wpdb path every external value goes through prepare with %d, %s or %f, the table name comes from $wpdb->prefix, and the schema is applied through dbDelta on activation rather than by hand."""},
  {"q": "What does headless WordPress cost you?",
   "a": r"""Routing, SEO metadata, redirects, caching and previews become my job, and every plugin that rendered on the page has to expose its data instead. In exchange the front end can be anything and the content team keeps the editor they know. Writes need application passwords or a token, and the token stays on the server, never in the browser. I would only take that on when the front end is the product."""},
  {"q": "Why can a translated string not be built by concatenation?",
   "a": r"""Because word order differs between languages, so a sentence assembled from three pieces cannot be translated into one that reads correctly, and the translator has no way to fix it. Every user-visible string is a whole sentence passed through __() with a text domain, plurals go through _n with the count, and dates and numbers use the locale formatters. Then the .pot is generated, the .mo loaded, and the RTL stylesheet enqueued when is_rtl()."""},
  {"q": "A WordPress site is slow under load. What do you do, in order?",
   "a": r"""Find the slow query first, because a meta_query over postmeta is the usual cause and hardware does not fix an unindexed join. Then a persistent object cache so the per-request option and term lookups stop hitting the database. Then a full-page cache with logged-in users and cart paths excluded, then a CDN for static files and media. Autoscaling workers before those three only multiplies the load on the database."""},
  ],
  'practice': [
    {
      'task': 'Trace three sample URLs through the WordPress template hierarchy and note the selected template for each.',
      'good': 'The result distinguishes singular/archive/search cases and names the actual file or block template before proposing a change.',
    },
    {
      'task': 'Design a small event post type, region taxonomy, and REST response schema for a sample site.',
      'good': 'The content model has a clear editor, validates dates/URLs, restricts private fields, and includes one allowed and one denied API test.',
    },
    {
      'task': 'Run a staging restore from a site backup and verify a public page, upload, login, form, and scheduled task.',
      'good': 'The test records the restore point, missing dependencies, elapsed time, and the exact checks that pass or fail.',
    },
  ],
  'next': [
    [
      'WordPress Template Hierarchy',
      'https://developer.wordpress.org/themes/templates/template-hierarchy/',
    ],
    [
      'Plugin Hooks',
      'https://developer.wordpress.org/plugins/hooks/',
    ],
    [
      'REST API: Adding Custom Endpoints',
      'https://developer.wordpress.org/rest-api/extending-the-rest-api/adding-custom-endpoints/',
    ],
    [
      'WordPress Backups',
      'https://developer.wordpress.org/advanced-administration/security/backup/',
    ],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: editorial network',
    'context': 'This illustrative example describes a group of regional publications, not a named customer. Editors manage articles, event listings, and public author pages. The team uses WordPress for its content model, a block theme for page layout, and separate tools for analytics and delivery. Keep publication permissions, content data, and page presentation as separate ownership decisions. A change to a block theme should not silently widen who can publish an event.',
    'flow': [
      {
        'text': 'Define an editorial type and the fields needed for its archive.',
        'code': r"""Type: event
Fields: start time, venue, registration URL
""",
        'lang': 'text',
      },
      {
        'text': 'Set review roles and the exact capability needed to publish.',
        'code': 'Draft -> editor review -> scheduled -> published',
        'lang': 'text',
      },
      {
        'text': 'Render archive and detail templates using blocks and shared parts.',
        'code': r"""Template: archive-event
Part: site header and footer
""",
        'lang': 'text',
      },
      {
        'text': 'Test REST response, cache behavior, and a rollback on staging.',
        'code': 'Check one public record and one private editorial note.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A page uses the wrong archive layout.',
        'why': 'A route resolves to a different query/template than the developer expected.',
        'fix': 'Log the queried object and template match, then change the narrowest template and retest a standard archive.',
      },
      {
        'what': 'A reviewer cannot publish a scheduled article.',
        'why': 'The workflow assumes a role/capability the account does not have.',
        'fix': 'Check the actual capability and approval step with a non-admin account; do not grant a broad role just to bypass the gate.',
      },
      {
        'what': 'An event page shows a stale registration link after an edit.',
        'why': 'A cache or stale content field remains in the public path.',
        'fix': 'Trace the saved field, API response, and cache invalidation; confirm the updated URL from a public session.',
      },
    ],
    'question': 'Who owns the content model, the publishing decision, and the public template when a new content type is added?',
  },
  {
    'title': 'Sector deployment pattern: member association portal',
    'context': 'This is an illustrative membership portal, not a report about a named association. Members find training sessions and resources; staff publish events and manage pages. WordPress presents the content while the identity and payment systems remain separate authorities. Use test accounts and fake events in the restore exercise. Prevent staging from sending real reminders or exposing member notes.',
    'flow': [
      {
        'text': 'Define which public content and member-only fields belong in the WordPress response.',
        'code': r"""Public: event title, time, location
Private: membership notes
""",
        'lang': 'text',
      },
      {
        'text': 'Use a capability-aware endpoint for staff edits.',
        'code': r"""GET: public summary
POST: require the editor capability
""",
        'lang': 'text',
      },
      {
        'text': 'Validate and escape event fields at the input and output boundaries.',
        'code': 'Validate date -> store UTC value -> render localized time',
        'lang': 'text',
      },
      {
        'text': 'Test public and staff access after a plugin or theme update.',
        'code': 'Use a test member and a test editor, not an administrator only.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A member-only field appears in a public response.',
        'why': 'The custom endpoint returns an entire object instead of an explicit allowlist.',
        'fix': 'Return only intended fields and test the unauthenticated response for private values.',
      },
      {
        'what': 'An editor submits a date that renders on the wrong day.',
        'why': 'The site mixes local time, stored time, and display format.',
        'fix': 'Define the time-zone rule, validate the value, and test near a daylight-saving boundary.',
      },
      {
        'what': 'A site restore leaves the directory but loses media.',
        'why': 'The backup included the database but not the upload files or a required plugin.',
        'fix': 'Restore code, database, and uploads to staging and verify representative records and media URLs.',
      },
    ],
    'question': 'Which system owns member identity, and what may WordPress expose to an anonymous visitor?',
  },
]

PROJECTS = [
  {
    'title': 'A block theme with three intentional templates',
    'brief': 'Build a small block theme for a fictional event publication. Let editors manage layout while keeping shared navigation and typography consistent.',
    'time': 'One weekend',
    'stack': 'WordPress development install, block theme files, theme.json, Git',
    'steps': [
      {
        'text': 'Define the page families and file structure before writing blocks.',
        'code': r"""templates/index.html
templates/single.html
templates/archive.html
parts/header.html
parts/footer.html
""",
        'lang': 'text',
      },
      {
        'text': 'Add a small set of theme settings and style tokens.',
        'code': 'Set content width, font sizes, colors, and spacing in theme.json.',
        'lang': 'text',
      },
      {
        'text': 'Create one pattern for an event card and one for a registration callout.',
        'code': 'Use a semantic heading and link label.',
        'lang': 'text',
      },
      {
        'text': 'Test keyboard navigation, a narrow viewport, and a standard post archive.',
        'code': 'Keep the blog archive unchanged when the event archive is added.',
        'lang': 'text',
      },
    ],
    'done': [
      'The event archive uses its own template and a standard post still uses the expected template.',
      'A shared header/footer change updates all three templates without duplicated markup.',
      'A keyboard-only user can reach the navigation and call-to-action.',
      'A screenshot at mobile width shows no horizontal overflow.',
    ],
    'learn': 'A theme is a presentation contract. The template hierarchy and editor experience should be understood before applying global styles. The archive layout has a separate template from the standard blog and passes a mobile/keyboard review.',
  },
  {
    'title': 'An event directory plugin with safe public data',
    'brief': 'Create a plugin that registers events and region terms, validates a date and URL, and exposes an explicit public REST response.',
    'time': 'Two weekends',
    'stack': 'WordPress, PHP, WP-CLI or admin UI, REST API tests',
    'steps': [
      {
        'text': 'Register the event type and a region taxonomy with intentional public/query settings.',
        'code': 'Use a unique namespace and stable slug.',
        'lang': 'php',
      },
      {
        'text': 'Validate the event date and registration URL when saving.',
        'code': 'Reject malformed date and non-HTTP(S) URL values.',
        'lang': 'text',
      },
      {
        'text': 'Add a GET route with an explicit response schema and only public fields.',
        'code': 'Do not serialize editorial notes.',
        'lang': 'text',
      },
      {
        'text': 'Add a write route guarded by a capability check and nonce where applicable.',
        'code': 'Test anonymous, editor, and administrator contexts.',
        'lang': 'text',
      },
      {
        'text': 'Test migration, template rendering, and one backup restore.',
        'code': 'Keep the plugin independent from the active theme.',
        'lang': 'text',
      },
    ],
    'done': [
      'Public responses contain only the approved event fields.',
      'Invalid dates and URLs fail with useful errors.',
      'A user without the edit capability cannot change an event.',
      'A theme switch leaves the event records and API behavior intact.',
    ],
    'learn': 'Data modeling, permission checks, response contracts, and theme independence make a content extension safer to maintain. The route has schema validation, an explicit permission rule, test coverage for allowed/denied actors, and no private fields in public output.',
  },
  {
    'title': 'A recoverable WordPress staging release',
    'brief': 'Set up a repeatable staging-to-production checklist for a fictional content site and rehearse rollback without overwriting live editorial content.',
    'time': 'A weekend',
    'stack': 'Git, staging host, backup tool, smoke-test checklist',
    'steps': [
      {
        'text': 'Record the code revision, plugin/theme versions, and configuration that differ by environment.',
        'code': 'Keep credentials outside the repository.',
        'lang': 'text',
      },
      {
        'text': 'Take a backup of both database and uploads and record how to restore it.',
        'code': 'Use an isolated target for the drill.',
        'lang': 'text',
      },
      {
        'text': 'Run smoke tests for a page, archive, form, login, REST route, and media file.',
        'code': 'Capture errors and timing before and after.',
        'lang': 'text',
      },
      {
        'text': 'Simulate a failed plugin update and choose a rollback that preserves new editorial data.',
        'code': 'Revert code first; do not restore an old production database without approval.',
        'lang': 'text',
      },
    ],
    'done': [
      'The release has a tested staging build and a named owner.',
      'The restore drill recovers a page, upload, and form successfully.',
      'The rollback does not discard content created after the backup.',
      'A brief runbook identifies the first diagnostic checks.',
    ],
    'learn': 'Release safety depends on data and code boundaries, not only a button labelled backup or deploy. A second developer can restore the site from the runbook and verify a page, upload, form, and permission boundary.',
  },
]

INTERVIEW_KINDS = ['fundamentals', 'practical', 'debugging', 'fundamentals', 'practical', 'security', 'reliability', 'debugging', 'reliability', 'debugging', 'practical', 'system design', 'fundamentals', 'practical']

DIAGRAMS = {
  "concept": {
    'The request cycle and template hierarchy': {
      "svg": chain([
          {
            't': 'Request URL',
            's': 'path, query, and method',
            'f': 'fails when rewrite rules do not match',
          },
          {
            't': 'Query context',
            's': 'queried post, archive, or search',
            'f': 'fails when the wrong object is queried',
          },
          {
            't': 'Template match',
            's': 'hierarchy chooses first available template',
            'f': 'fails when a stale override wins',
          },
          {
            't': 'Blocks and parts',
            's': 'theme content and reusable pieces',
            'f': 'fails when editor template differs from file',
          },
          {
            't': 'Rendered response',
            's': 'HTML, styles, and public data',
            'f': 'fails when cache or permissions leak old state',
          },
        ]),
      "caption": 'A URL becomes query context, then WordPress selects a template and renders its content.',
      "steps": steps(*(('Request URL', 'The path and query establish what the visitor asks for.', 'The rewrite and query layer selects a route.', 'A stale permalink rule can send the visitor to the wrong handler.'), ('Query context', 'The query describes the content or archive that WordPress resolved.', 'The context narrows the template hierarchy.', 'A route that resolves as a regular post will not use an event archive template.'), ('Template match', 'The template loader searches the hierarchy for a matching file or block template.', 'The match decides page structure before styling.', 'A child-theme override or saved editor template can shadow the intended template.'), ('Blocks and parts', 'The theme composes content and reusable layout pieces.', 'Shared parts keep headers and footers consistent.', 'A stale theme file can differ from an editor-saved template.'), ('Rendered response', 'The server returns the page and any intended public data.', 'The visitor sees a result that matches the route and role.', 'A cache can serve stale or private content if its key is too broad.'))),
    },
    'Capabilities, nonces, validation, and safe output': {
      "svg": chain([
          {
            't': 'Request value',
            's': 'untrusted input',
            'f': 'fails when format is assumed',
          },
          {
            't': 'Capability check',
            's': 'actor may perform this action',
            'f': 'fails when role name is mistaken for permission',
          },
          {
            't': 'Nonce check',
            's': 'mitigates cross-site request forgery',
            'f': 'fails when nonce is treated as authorization',
          },
          {
            't': 'Validate and store',
            's': 'allow expected states',
            'f': 'fails when invalid data enters the model',
          },
          {
            't': 'Escape output',
            's': 'encode for final context',
            'f': 'fails when HTML/URL/JS contexts are mixed',
          },
        ]),
      "caption": 'A safe write checks actor permission and request intent, validates data, stores it, and escapes at output.',
      "steps": steps(*(('Request value', 'The request may contain malformed or hostile values.', 'The handler reads a value only after choosing the operation.', 'A hidden form field is still untrusted input.'), ('Capability check', 'The current user must have the capability for the requested change.', 'Permission is checked before writing.', 'A valid login does not mean the user may edit every record.'), ('Nonce check', 'A nonce helps prove the request originated from the expected flow.', 'CSRF protection supplements the capability decision.', 'A nonce is not authentication or authorization.'), ('Validate and store', 'Check allowed formats and domain rules before persisting.', 'Stored values match the application model.', 'Sanitization alone may silently turn an invalid state into a different value.'), ('Escape output', 'Encode the value for HTML text, an attribute, a URL, or JavaScript when rendering.', 'The browser treats data as data in its final context.', 'Escaping for HTML text is not safe for every attribute or script context.'))),
    },
  },
}

VIDEOS = {
  'The request cycle and template hierarchy': {
    'id': 'APsu8Jc570A',
    'title': 'Zero to Block Theme Series #4: Templates and Template Parts',
    'channel': 'Daisy Olsen',
    'length': '56:36',
    'views': '760',
    'why': 'A focused template and template-part walkthrough. The WordPress template handbook is the source for the complete hierarchy and current block/classic distinctions.',
  },
  'Block themes, template parts, and theme.json': {
    'id': 'MFY4GijHsgM',
    'title': 'Introduction to WordPress theme.json: Design Tokens, Styling & Block Theme Development',
    'channel': 'WPShout',
    'length': '7:50',
    'views': '276',
    'why': 'An introductory theme.json tutorial. Check token and editor behavior against the current Theme Handbook before changing a live theme.',
  },
  'Posts, custom post types, taxonomies, and metadata': {
    'id': 'E-LMO7OGUww',
    'title': 'How to Add Custom Post Types in WordPress (2025) – Step-by-Step Guide for Beginners & Developers',
    'channel': 'We Will Code',
    'length': '4:20',
    'views': '547',
    'why': 'A practical custom post type example. Use it to see the registration flow, then check taxonomy, capabilities, and REST exposure in the official docs.',
  },
  'Plugins, hooks, actions, and filters': {
    'id': 'VPpqajczp3A',
    'title': 'Understanding WordPress Hooks: Actions, Filters, and Callbacks Explained',
    'channel': 'Crocoblock',
    'length': '16:51',
    'views': '2.3k',
    'why': 'A clear explanation of actions, filters, and callbacks. Follow it with a small hook test and verify the callback return behavior.',
  },
  'REST API routes, schemas, and permissions': {
    'id': 'M0VVrYzIc88',
    'title': 'Locking Down the WordPress REST API',
    'channel': 'David McCan',
    'length': '16:18',
    'views': '564',
    'why': 'A REST API security walkthrough. Compare its checks with the current endpoint permission callback and schema guidance before copying code.',
  },
  'Capabilities, nonces, validation, and safe output': {
    'id': 'xaUX9YCSnKE',
    'title': 'WordCamp Europe 2026 - Secure-by-design: Hardening Plugins with PHP 8.x',
    'channel': 'WordPress',
    'length': '29:20',
    'views': '128',
    'why': 'A WordCamp security session about plugin hardening. Treat it as a security prompt and map each change to a tested capability, validation, and output context.',
  },
  'Updates, backups, and restore practice': {
    'id': 'W5MIpRMw2nE',
    'title': '[111] Automated WordPress Backups & Live Restore Test – WordPress Series #3',
    'channel': 'Hend Grow',
    'length': '15:16',
    'views': '9',
    'why': 'A hands-on backup and restore test. The important lesson is to restore files and database in an isolated target, not merely trust a green backup job.',
  },
  'Deployment, performance checks, and troubleshooting': {
    'id': 'uYZl4nbrJKk',
    'title': 'Troubleshooting your site: Plugin and theme conflicts',
    'channel': 'WordPress',
    'length': '10:07',
    'views': '1.6k',
    'why': 'A troubleshooting walkthrough for theme/plugin conflicts. Use it to structure a safe isolation test and preserve logs before changing production.',
  },
}
