# -*- coding: utf-8 -*-
"""Deep page: WordPress plugin development."""

PAGE = {
    "title": "Plugin Development",
    "standfirst": "A WordPress plugin adds a feature without modifying WordPress core. The hard part is not putting code in a PHP file. It is choosing the right hook, saving and showing data safely, surviving other plugins and themes, and making an update that does not surprise the site owner.",
    "what": {
        "plain": "A WordPress plugin is a package of PHP, JavaScript, CSS, and assets that WordPress loads to extend a site. A plugin can add an admin screen, register a post type, expose a REST route, add a block or shortcode, connect to a service, or modify a value through a filter. The platform provides hooks and APIs so a plugin can add behavior without editing core files. That is the boundary that makes updates possible: WordPress may replace its own files, while the plugin owns only its files and data. A plugin still runs inside the same PHP process as themes and other plugins, so a global function collision, slow query, unsafe capability check, or fatal error can affect the whole site. Treat every setting, request parameter, stored value, remote response, and administrator action as a separate trust decision.",
        "picture": "A small publishing site wants editors to attach a review note to each article. The plugin adds one metadata field and one editor control, but only the right role can change it. On save, the server validates the value and associates it with the current post. On display, it escapes the note for the HTML context. An editor opening the screen gets no surprise database migration, network call, or public write endpoint. If the plugin is removed, the site owner can choose whether the note data remains.",
        "aside": "A plugin is a commitment to someone else's WordPress installation. Core APIs, themes, roles, PHP versions, and other plugins are part of the environment you do not control."
    },
    "why": {
        "problem": "A one-off snippet can prove an idea, but it is hard to review, test, update, translate, or safely remove when it grows. A plugin gives the feature a named package, a lifecycle, a version, and a place for tests and documentation. The structure matters because a site owner needs to install and update the feature without editing core or copying code into a theme. Once a plugin stores durable data or runs on a public request, a typo is no longer just a local coding problem. It can break a site, expose a record, or leave data that cannot be migrated.",
        "before": "Before hooks became the extension seam, a developer might copy a core file or add feature code to a theme. Those edits were hard to upgrade and coupled unrelated work to one site. WordPress plugins moved the customization into separately loaded packages and exposed lifecycle points where code could register behavior. The trade is that a plugin runs amid code it did not choose. Names, callbacks, storage, permissions, and update paths must be explicit so the feature composes with the rest of the installation.",
        "aside": "A good plugin starts with the smallest useful behavior and adds storage, admin UI, APIs, and build tooling only when the feature needs them."
    },
    "concepts": [
        {
            "name": "The plugin file and its boot sequence",
            "body": "The main plugin file contains a header that WordPress can read to identify the plugin, then loads the code needed to register its behavior. Keep the include path predictable and keep the boot step boring. Loading a file should register callbacks, not send a request to a remote service, rewrite a large table, or update every record. That work belongs in a specific hook or a background task with a clear limit. Use a unique prefix or a PHP namespace for functions, classes, and constants because every active plugin shares a process with other code. A class can collect related callbacks, but do not build an elaborate framework for a small option screen. A useful structure separates the main file, feature classes, admin code, public code, assets, and tests only as complexity grows. Protect direct access when a file is intended to be loaded only by WordPress, but do not mistake that guard for authorization. The plugin header is metadata, not a security boundary. Failure mode: the plugin activates on one site but fails when another plugin loads a class with the same global name. Prefix symbols or use a namespace, then test activation alongside common dependency combinations instead of relying on the developer's clean machine.",
            "code": "<?php\n/*\nPlugin Name: Catalog Notes\nDescription: Adds a private review note to selected content.\nVersion: 1.0.0\nText Domain: catalog-notes\n*/\n\ndefined( 'ABSPATH' ) || exit;\n\nrequire_once __DIR__ . '/includes/class-catalog-notes.php';\n\nadd_action( 'plugins_loaded', array( 'Catalog_Notes\\\\Plugin', 'boot' ) );\n",
            "lang": "php"
        },
        {
            "name": "Hooks, actions, filters, and ownership",
            "body": "A hook is a named extension point. An action announces that something happened and lets callbacks perform side effects, such as registering a menu or saving data. A filter passes a value through callbacks so code can transform it, and a filter callback must return the value it wants the next callback to receive. The callback name, priority, and accepted-argument count are part of how the hook behaves. Register only for the event that needs the feature: an admin-only settings callback should not run its database work on every public request. Keep callbacks narrow and make ownership clear. One function should validate and save a field; another should render it. If you add a public filter that other developers will use, name and document its arguments so the contract is understandable. Failure mode: a filter callback prints markup or forgets to return the original value, so a value becomes null or output appears in the wrong place. Test the hook with the original value, a modified value, and more than one callback at different priorities. Remove a callback with the same callable and priority that registered it, or the removal appears to work in code but does nothing at runtime.",
            "code": "add_action( 'admin_menu', 'catalog_notes_add_menu' );\nfunction catalog_notes_add_menu() {\n    add_options_page(\n        'Catalog Notes', 'Catalog Notes', 'manage_options',\n        'catalog-notes', 'catalog_notes_render_settings'\n    );\n}\n\nadd_filter( 'the_content', 'catalog_notes_append_note', 20, 1 );\nfunction catalog_notes_append_note( $content ) {\n    if ( ! is_singular() ) {\n        return $content;\n    }\n    return $content . catalog_notes_public_note_html();\n}",
            "lang": "php"
        },
        {
            "name": "Activation, deactivation, and uninstall",
            "body": "Activation is a setup event, not a request hook. It can set an initial option, create a table that the feature truly needs, or register rewrite rules and flush them after registering the relevant type. Keep that work idempotent so a repeated activation does not duplicate data. Deactivation is for reversible cleanup such as clearing temporary state or rewrite rules. It should not erase a site's records merely because the owner turned the feature off for a week. Permanent cleanup belongs to the uninstall path and should follow a documented retention decision. A plugin can provide an uninstall file or an uninstall hook, but it should check that the code is running in the intended WordPress context. For schema changes, store a version and run a bounded migration from an upgrade hook or scheduled job. Do not hold a web request open while rewriting a large table. Test upgrades from a prior version, not only a fresh install. Failure mode: a migration assumes every row has the newest field, hits a timeout halfway through, and leaves an installation that cannot safely retry. Make each step resumable, record progress or a schema version, and keep a backup or rollback plan appropriate to the data's value.",
            "code": "register_activation_hook( __FILE__, 'catalog_notes_activate' );\nfunction catalog_notes_activate() {\n    if ( false === get_option( 'catalog_notes_settings' ) ) {\n        add_option( 'catalog_notes_settings', array( 'enabled' => false ) );\n    }\n    catalog_notes_register_types();\n    flush_rewrite_rules();\n}\n\nregister_deactivation_hook( __FILE__, 'catalog_notes_deactivate' );\nfunction catalog_notes_deactivate() {\n    flush_rewrite_rules();\n    wp_clear_scheduled_hook( 'catalog_notes_cleanup' );\n}\n\n// Permanent deletion is a separate, documented uninstall decision.",
            "lang": "php"
        },
        {
            "name": "Admin pages and the Settings API",
            "body": "An admin screen is not just a form. It needs a menu entry with an appropriate capability, a settings registration, a sanitization or validation callback, and a form that uses the Settings API flow. Register the setting and its fields on admin initialization, and render the screen only for users who pass the page capability check. Use `register_setting` to declare the option and its sanitizer, then use sections and fields for the UI. The value returned from storage is still data, so escape it for the output context when rendering. Keep defaults explicit and validate allowed values against a short list instead of accepting arbitrary text when the field is a mode or enum. If a setting controls a remote integration, show an actionable error when validation fails and never render a credential back into the page. Failure mode: a checkbox left unchecked is absent from the posted form, so the old value remains enabled after the user believes they disabled it. Normalize missing booleans to false in the save path and test both checked and unchecked submissions. Keep a separate test for a user without the required capability; hiding a menu item alone is not access control.",
            "code": "add_action( 'admin_init', 'catalog_notes_register_settings' );\nfunction catalog_notes_register_settings() {\n    register_setting(\n        'catalog_notes_group',\n        'catalog_notes_settings',\n        array( 'sanitize_callback' => 'catalog_notes_sanitize_settings' )\n    );\n    add_settings_section(\n        'catalog_notes_main', 'Display', '__return_false', 'catalog-notes'\n    );\n    add_settings_field(\n        'enabled', 'Enable note display', 'catalog_notes_enabled_field',\n        'catalog-notes', 'catalog_notes_main'\n    );\n}\n\nfunction catalog_notes_render_settings() {\n    if ( ! current_user_can( 'manage_options' ) ) {\n        wp_die( esc_html__( 'You cannot edit these settings.', 'catalog-notes' ) );\n    }\n    echo '<form method=\"post\" action=\"options.php\">';\n    settings_fields( 'catalog_notes_group' );\n    do_settings_sections( 'catalog-notes' );\n    submit_button();\n    echo '</form>';\n}",
            "lang": "php"
        },
        {
            "name": "Persistent data, metadata, and schema changes",
            "body": "Choose storage by the shape and lifetime of the data. A small site-wide setting often fits an option. Data attached to one post or user may fit metadata or a custom post type. A custom table is a deliberate choice for high-volume or strongly queryable records that do not fit the existing model, and it adds schema ownership, indexes, migrations, cleanup, backup, and export responsibilities. Do not create a table because it feels more professional. If you do, use the site's table prefix and prepared queries. WordPress APIs can handle simple option and metadata writes, but an object ID from the request must still be checked against the current user's access. Version the schema and keep migrations repeatable. Avoid expensive full-table work inside `init`; use a bounded batch and report progress if data must be transformed. Failure mode: a plugin changes the meaning of a stored field without migrating existing rows, so new code interprets old values as if they had the new format. Keep a versioned migration that can read the old representation, transform it safely, and make it clear when a row could not be upgraded. Add tests with old and new records before shipping the update.",
            "code": "$table = $wpdb->prefix . 'catalog_notes';\n\n$wpdb->query(\n    $wpdb->prepare(\n        \"SELECT post_id, note FROM {$table} WHERE post_id = %d LIMIT 1\",\n        $post_id\n    )\n);\n\n$schema_version = get_option( 'catalog_notes_schema_version', '0' );\nif ( version_compare( $schema_version, CATALOG_NOTES_SCHEMA, '<' ) ) {\n    catalog_notes_run_bounded_migration( $schema_version );\n}",
            "lang": "php"
        },
        {
            "name": "REST routes, AJAX, and public entry points",
            "body": "A REST route is a public interface whether it serves anonymous reads, authenticated edits, or a webhook callback. Register custom WordPress routes on `rest_api_init`, choose a namespace that can be versioned, and define the method, callback, permission callback, and expected arguments. Validate shape and allowed values before the callback uses them, and return a `WP_Error` with an appropriate status for a rejected request. A nonce can help protect a logged-in browser request from cross-site request forgery, but it does not prove that the current user may edit a particular object. Check capabilities and ownership separately. For an AJAX handler, register the authenticated action; add the unauthenticated action only when the feature truly needs public access. Return structured JSON and avoid leaking debug details. Failure mode: a route works for an administrator in a local test but exposes another user's record when the object ID is changed. Bind the query to the authenticated user or an explicit capability, and test with a second low-privilege account and an ID it does not own.",
            "code": "add_action( 'rest_api_init', function () {\n    register_rest_route( 'catalog-notes/v1', '/notes/(?P<id>\\\\d+)', array(\n        'methods' => WP_REST_Server::READABLE,\n        'callback' => 'catalog_notes_get_note',\n        'permission_callback' => function ( $request ) {\n            return current_user_can( 'edit_post', (int) $request['id'] );\n        },\n        'args' => array(\n            'id' => array( 'validate_callback' => 'is_numeric' ),\n        ),\n    ) );\n} );\n\nfunction catalog_notes_get_note( $request ) {\n    $post_id = (int) $request['id'];\n    $note = get_post_meta( $post_id, '_catalog_note', true );\n    return rest_ensure_response( array( 'note' => $note ) );\n}",
            "lang": "php"
        },
        {
            "name": "Security: capabilities, nonces, sanitizing, and escaping",
            "body": "Treat security as several checks at different boundaries. Validate that a value has the shape the feature expects. Sanitize when transforming incoming data into an allowed stored representation. Authorize the current principal for the specific action and object. Escape at the moment of output for the HTML, attribute, URL, JavaScript, or other context. A nonce is useful against certain forged requests, but WordPress nonces are not a permission system and are not strictly single-use. A valid nonce does not make an unauthorized edit safe. Use `current_user_can` for the relevant capability and check object ownership where needed. For SQL values, use prepared queries rather than string concatenation. Use WordPress escaping helpers appropriate to each output context. Do not assume data from your own database is safe, because another plugin, an import, or an earlier version may have stored it. Failure mode: a form includes a nonce and the developer treats the nonce as proof that the user can change any post. A lower privilege user can submit a valid request for an object they cannot edit. Verify both the nonce and the capability on that exact object, then test a direct request that bypasses the visible form.",
            "code": "function catalog_notes_save( $post_id ) {\n    if ( ! isset( $_POST['catalog_note_nonce'] ) ) {\n        return;\n    }\n    if ( ! wp_verify_nonce(\n        sanitize_text_field( wp_unslash( $_POST['catalog_note_nonce'] ) ),\n        'catalog_note_' . $post_id\n    ) ) {\n        return;\n    }\n    if ( ! current_user_can( 'edit_post', $post_id ) ) {\n        return;\n    }\n    $raw = isset( $_POST['catalog_note'] )\n        ? wp_unslash( $_POST['catalog_note'] ) : '';\n    update_post_meta( $post_id, '_catalog_note', sanitize_text_field( $raw ) );\n}\n\necho esc_html( get_post_meta( $post_id, '_catalog_note', true ) );",
            "lang": "php"
        },
        {
            "name": "Testing, compatibility, and release workflow",
            "body": "Test a plugin from the point of view of a site owner. Check a clean install, activation, the first settings save, the public feature, a deactivation, an upgrade from the previous version, and uninstall behavior when the owner has selected data cleanup. Add tests for permissions and invalid inputs, not only the happy path. Use a local WordPress environment that can be reset, and run automated tests in the same PHP and WordPress combinations you claim to support. Static tools and Plugin Check can catch known patterns, but a passing report is not proof that the feature is safe or compatible. Translate user-facing strings through the plugin text domain and keep event/data names stable for integrations. Before release, package only files the plugin needs, document configuration and data retention, and use a versioned release process. Failure mode: the plugin passes a fresh-install test but its update path fails because an old option has a different shape. Install the previous version, seed realistic old values, upgrade, and verify both the saved data and page behavior. Keep a rollback artifact and a support path for the site owner.",
            "code": "// An integration test should exercise behavior, not just file loading.\n$this->assertSame( 'catalog-notes/v1', rest_get_server()\n    ->get_routes()['/catalog-notes/v1/notes/(?P<id>\\\\d+)'][0]['namespace'] );\n\n// Translation-ready output uses the plugin's text domain.\necho esc_html__( 'Review note', 'catalog-notes' );\n\n// Keep release checks reproducible.\n// 1. Install prior release and seed old option shape.\n// 2. Upgrade to the candidate package.\n// 3. Verify migration, capabilities, REST response, and cleanup choice.",
            "lang": "php"
        }
    ],
    "worked": [
        {
            "title": "Add a constrained setting without trusting the form",
            "problem": "Editors need one site-wide switch that controls whether private review notes appear in the editor. The setting is not a security control by itself, and unchecked HTML checkboxes are absent from a POST body.",
            "steps": [
                {"text": "Register one named option and a sanitizer that converts the submitted value to a real boolean. Keep the accepted set explicit.", "code": "register_setting( 'catalog_notes_group', 'catalog_notes_enabled', array(\n  'sanitize_callback' => 'catalog_notes_sanitize_enabled'\n) );\nfunction catalog_notes_sanitize_enabled( $value ) {\n  return in_array( $value, array( '1', 1, true ), true );\n}", "lang": "php"},
                {"text": "Render the Settings API form and its fields only on a page that is protected by the capability the site owner expects.", "code": "if ( ! current_user_can( 'manage_options' ) ) {\n  return;\n}\nsettings_fields( 'catalog_notes_group' );\ndo_settings_sections( 'catalog-notes' );", "lang": "php"},
                {"text": "Test checked and unchecked submissions. The unchecked case should save false instead of leaving a stale true value in the option.", "code": "// checked: POST includes catalog_notes_enabled=1\n// unchecked: normalize an absent field to false in the save path\nupdate_option( 'catalog_notes_enabled', false );", "lang": "php"},
                {"text": "Read the setting at the point it is used, but still check the current user's permission for the specific note operation.", "code": "$enabled = (bool) get_option( 'catalog_notes_enabled', false );\nif ( $enabled && current_user_can( 'edit_post', $post_id ) ) {\n  catalog_notes_render_editor_control( $post_id );\n}", "lang": "php"}
            ],
            "final": "The option can turn the control on or off, while the capability check still decides who can edit a note. The setting does not grant access."
        },
        {
            "title": "Upgrade a small table with a retryable schema version",
            "problem": "The first version stores one review record per post. A later release adds an updated timestamp. The migration must tolerate a retry after a timeout and must not assume that every site upgrades at once.",
            "steps": [
                {"text": "Define a schema version and a migration function that can run more than once without duplicating rows.", "code": "define( 'CATALOG_NOTES_SCHEMA', '2' );\n$installed = get_option( 'catalog_notes_schema_version', '0' );", "lang": "php"},
                {"text": "Use the site table prefix and WordPress database helpers for table creation. Keep the change in one migration step and do not rewrite all content in the activation request.", "code": "$table = $wpdb->prefix . 'catalog_notes';\n$charset = $wpdb->get_charset_collate();\n$sql = \"CREATE TABLE {$table} (\n  id bigint(20) unsigned NOT NULL AUTO_INCREMENT,\n  post_id bigint(20) unsigned NOT NULL,\n  note text NOT NULL,\n  updated_at datetime NOT NULL,\n  PRIMARY KEY  (id), KEY post_id (post_id)\n) {$charset};\";\nrequire_once ABSPATH . 'wp-admin/includes/upgrade.php';\ndbDelta( $sql );", "lang": "php"},
                {"text": "After the schema change is complete, record the version. If the request is interrupted before that write, rerunning the migration should be safe.", "code": "update_option( 'catalog_notes_schema_version', CATALOG_NOTES_SCHEMA );", "lang": "php"},
                {"text": "Test with an old table and a partial migration, then verify the old notes are still readable and the new index exists.", "code": "// Test: upgrade schema 1 to 2 from a copied fixture.\n// Assert: row count stays stable and updated_at is populated.\n// Assert: rerunning the migration changes no existing note text.", "lang": "php"}
            ],
            "final": "The migration is versioned, scoped to the site prefix, and safe to retry. For a large backfill, split the data conversion into bounded batches."
        },
        {
            "title": "Expose a private note through a REST read route",
            "problem": "The editor needs to load a note after the page renders. The caller can provide a post ID, but the route must not let a logged-in user read a post they cannot edit.",
            "steps": [
                {"text": "Register the endpoint under a plugin-owned namespace when the REST API initializes.", "code": "add_action( 'rest_api_init', function () {\n  register_rest_route( 'catalog-notes/v1', '/notes/(?P<id>\\\\d+)', array(\n    'methods' => 'GET',\n    'callback' => 'catalog_notes_get_note',\n    'permission_callback' => 'catalog_notes_can_read_note'\n  ) );\n} );", "lang": "php"},
                {"text": "Check access to the requested object in the permission callback. The request shape can be valid while the object is out of scope.", "code": "function catalog_notes_can_read_note( $request ) {\n  return current_user_can( 'edit_post', (int) $request['id'] );\n}", "lang": "php"},
                {"text": "Return only the fields the interface needs and use the API response helper so the REST server formats the response.", "code": "function catalog_notes_get_note( $request ) {\n  $post_id = (int) $request['id'];\n  return rest_ensure_response( array(\n    'post_id' => $post_id,\n    'note' => get_post_meta( $post_id, '_catalog_note', true )\n  ) );\n}", "lang": "php"},
                {"text": "Test with an editor who can edit the post and a subscriber who cannot. Also test a nonexistent ID and confirm that the response does not disclose another user's content.", "code": "// authenticated editor on own post: 200\n// lower-privilege user on same post: permission denied\n// missing post: stable not-found response", "lang": "php"}
            ],
            "final": "The browser can load a note without trusting client-side hiding. Server-side object authorization remains the decision point."
        },
        {
            "title": "Add a shortcode without leaking stored markup",
            "problem": "A site owner wants to place a public resource link in selected articles. The URL is stored as metadata, but a previously imported value may not be safe for an anchor attribute.",
            "steps": [
                {"text": "Register a shortcode with a callback that returns markup instead of echoing it into the page during registration.", "code": "add_shortcode( 'catalog_resource', 'catalog_notes_resource_shortcode' );", "lang": "php"},
                {"text": "Read a narrow set of attributes and validate the post ID before looking up a related record.", "code": "$post_id = get_the_ID();\nif ( ! $post_id ) {\n  return '';\n}\n$url = get_post_meta( $post_id, '_catalog_resource_url', true );", "lang": "php"},
                {"text": "Escape the value for its final context. URL attributes use URL escaping; visible link text uses HTML escaping.", "code": "if ( ! $url ) {\n  return '';\n}\nreturn sprintf(\n  '<a href=\"%1$s\">%2$s</a>',\n  esc_url( $url ),\n  esc_html__( 'Open resource', 'catalog-notes' )\n);", "lang": "php"},
                {"text": "Test with a valid HTTPS URL, an empty value, and a stored string containing markup or a JavaScript scheme. Inspect the rendered HTML rather than only the stored option.", "code": "// Valid value: https://example.test/resource\n// Invalid value: javascript:alert(1)\n// Confirm the second value is not emitted as an active link.", "lang": "php"}
            ],
            "final": "The shortcode remains quiet when there is no resource and emits a link only after escaping each value for its output context."
        },
        {
            "title": "Trace a plugin conflict from the first fatal error",
            "problem": "A plugin works in a clean local install but a theme update produces a fatal error on one customer site. The error mentions a duplicate function name and only appears when both packages load.",
            "steps": [
                {"text": "Capture the error location and the active plugin/theme versions. Do not disable every plugin on the production site as a first move.", "code": "// Record the PHP error, request path, WP version,\n// PHP version, theme version, and active plugins.", "lang": "text"},
                {"text": "Reproduce on a staging copy with the same versions and request. Toggle only the suspected combination so the cause is isolated.", "code": "// staging matrix: plugin off / theme on\n// plugin on / theme off\n// plugin on / theme on", "lang": "text"},
                {"text": "Find whether a global function or class name collides, then move symbols into a namespace or use a unique prefix.", "code": "namespace CatalogNotes;\n\nfinal class Plugin {\n  public static function boot() {\n    // register callbacks\n  }\n}", "lang": "php"},
                {"text": "Add a regression test or compatibility check for the combination and publish a small release note that tells the site owner how to update safely.", "code": "// CI: install WordPress, activate the plugin,\n// load the supported theme, and fail on PHP errors.", "lang": "yaml"}
            ],
            "final": "A minimal staging reproduction identifies the collision, and the fix stays within the plugin's namespace instead of patching another package."
        }
    ],
    "mistakes": [
        {
            "title": "Treating a nonce as permission",
            "wrong": "if ( wp_verify_nonce( $nonce, 'save_note' ) ) { update_post_meta( $post_id, '_note', $value ); }",
            "right": "if ( wp_verify_nonce( $nonce, 'save_note_' . $post_id ) && current_user_can( 'edit_post', $post_id ) ) { catalog_notes_save_note( $post_id, $value ); }",
            "why": "A nonce helps protect a request from certain forgery scenarios; it does not decide whether the current user may edit this specific object. Catch it by testing the handler directly with a lower-privilege account and a valid nonce for a post outside that account's permissions."
        },
        {
            "title": "Sanitizing once and never escaping output",
            "wrong": "echo get_option( 'catalog_notes_message' );",
            "right": "echo esc_html( get_option( 'catalog_notes_message', '' ) );",
            "why": "Input validation and output escaping solve different problems. The same stored value can be safe for plain text but unsafe in an HTML attribute or URL. Catch it with tests that store markup, quotes, and a rejected URL scheme, then inspect the generated page source."
        },
        {
            "title": "Flushing rewrite rules on every request",
            "wrong": "add_action( 'init', function () { catalog_notes_register_types(); flush_rewrite_rules(); } );",
            "right": "add_action( 'init', 'catalog_notes_register_types' );\nregister_activation_hook( __FILE__, 'catalog_notes_activate' );",
            "why": "A rewrite flush can rebuild routing state and is not needed on every page view. Catch this by profiling the request path and checking logs for repeated rule updates; register the type normally and flush only at the lifecycle boundary that needs it."
        },
        {
            "title": "Deleting user data at deactivation",
            "wrong": "register_deactivation_hook( __FILE__, function () { delete_option( 'catalog_notes_settings' ); } );",
            "right": "register_deactivation_hook( __FILE__, 'catalog_notes_clear_temporary_state' );\n// Remove durable data only through the documented uninstall decision.",
            "why": "A site owner may deactivate a plugin to troubleshoot or pause a feature. Catch the mistake with a lifecycle test that deactivates and reactivates the plugin and verifies the owner's saved notes remain."
        },
        {
            "title": "Interpolating user input into SQL",
            "wrong": "$wpdb->query( \"SELECT * FROM {$table} WHERE post_id = {$post_id}\" );",
            "right": "$wpdb->get_results( $wpdb->prepare( \"SELECT * FROM {$table} WHERE post_id = %d\", $post_id ) );",
            "why": "A value can change meaning when inserted into SQL syntax. Catch this with tests for quotes, unexpected types, and boundary values; use placeholders for values and a strict allow-list for structural choices that cannot be parameterized."
        }
    ],
    "interview": [
        {"q": "What does a WordPress plugin do, and what should it avoid changing?", "a": "It adds independently packaged behavior through WordPress APIs and hooks. It should not modify core files because core updates replace them and because a plugin should own its feature boundary. Explain what the plugin stores, which hooks it registers, and how the site owner can deactivate or remove it without losing unrelated data."},
        {"q": "How is an action hook different from a filter hook?", "a": "An action signals a lifecycle point where a callback may perform a side effect. A filter passes a value through callbacks, and the callback returns the transformed value. Mention callback priority and accepted arguments, then explain how you test ordering when multiple plugins register on the same hook."},
        {"q": "What belongs in activation, deactivation, and uninstall code?", "a": "Activation can perform small initial setup, deactivation can clear temporary state or routing changes, and uninstall is the separate path for permanent cleanup. State how you keep setup idempotent, protect user data, and make schema migrations versioned and retryable."},
        {"q": "How would you add an option page for a site administrator?", "a": "Use a menu callback guarded by an appropriate capability, register settings and fields on the expected admin hook, sanitize or validate the submitted values, and render through the Settings API. Escape stored values in their output context. Test checked and unchecked submissions because an unchecked checkbox is usually absent from the request."},
        {"q": "When would you use post meta, an option, or a custom table?", "a": "Use an option for a small site-wide value, metadata for values attached to a WordPress object, and a custom table only when the data shape or query pattern justifies owning a schema. Compare expected volume, indexes, migration cost, backups, privacy export, and uninstall behavior before choosing."},
        {"q": "What is the permission callback for a custom REST route responsible for?", "a": "It decides whether the current request may access the operation or object. Validate request arguments separately, bind object lookups to the authenticated user or their capability, and return a stable error when access is denied. A valid nonce or well-formed ID is not itself authorization."},
        {"q": "A form has a valid nonce. Why might the save still be unsafe?", "a": "The caller may lack the capability, may not own the requested object, or may send a value that is invalid for the feature. Check nonce, capability, object scope, input validation, storage, and output escaping as separate steps. Test a direct request that bypasses the visible form."},
        {"q": "A plugin update works on a fresh site but fails on an older site. How do you debug it?", "a": "Reproduce from the previous released version with representative old data. Inspect the migration version, error logs, and option or table shape. Make the migration idempotent and bounded, test a retry after interruption, and verify that the old data remains readable before marking the schema version complete."},
        {"q": "How do you find a compatibility conflict between a plugin and a theme?", "a": "Use a staging copy that matches the failing PHP, WordPress, theme, and plugin versions. Reproduce with a small toggle matrix, record the request and error, and check for duplicate global symbols, hook-order assumptions, or output side effects. Fix the plugin boundary and add a regression test rather than patching the theme."},
        {"q": "What is your release checklist for a plugin that stores site data?", "a": "Test install, activation, the main flow, invalid input, low-privilege access, upgrade from the prior version, deactivation, and uninstall choices. Run Plugin Check as an additional signal, review compatibility and translation readiness, document stored data and update steps, and keep a rollback artifact and support route."}
    ],
    "practice": [
        {"task": "Sketch a one-page settings feature for a plugin that stores a site-wide support email and an enabled flag. Name the capability, validation rules, option key, empty-checkbox behavior, and output context before writing the form.", "good": "A good answer uses one small registered option, validates the email and boolean separately, guards the page with a capability, renders through the Settings API, and escapes the value at output. It explains how an unchecked flag becomes false and how a low-privilege user is denied even if they call the save endpoint directly."},
        {"task": "Add a private per-post note through an authenticated REST route. Define the namespace, method, route arguments, permission callback, response shape, and three tests for an editor, a lower-privilege user, and a missing post.", "good": "A good answer binds the note lookup to the post ID and checks `edit_post` for that object. It validates the ID, returns a stable not-found or permission response, returns only required fields, and includes no route that reads all users' notes by default."},
        {"task": "Plan a versioned data migration that adds a `reviewed_at` column to an existing custom table. List how you would test a fresh install, an old release, a repeated migration, a partial run, backup, and rollback.", "good": "A good answer separates schema version from data conversion, makes table creation idempotent, uses the site's table prefix, and records completion only after the migration step succeeds. Large updates run in bounded chunks with progress that can resume. The rollback plan avoids dropping the old data until the new code is verified."}
    ],
    "next": [
        ["WordPress plugin fundamentals", "https://developer.wordpress.org/plugins/plugin-basics/"],
        ["WordPress plugin security", "https://developer.wordpress.org/apis/security/"],
        ["WordPress REST routes", "https://developer.wordpress.org/plugins/rest-api/routes-endpoints/"],
        ["OWASP XSS prevention", "https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html"],
        ["Plugin Check", "https://make.wordpress.org/plugins/2024/09/17/introducing-plugin-check-pcp/"]
    ]
}

VIDEOS = {
 "The plugin file and its boot sequence": {"id": "FGxEjIGCGC8", "title": "Wordpress Plugin Development tutorial from scratch (Part 26) \"My Book\" Plugin asset libraries", "channel": "Online Web Tutor", "length": "20:08", "views": "4,227", "why": "Builds a plugin file by file and shows the header block and boot sequence in the order you actually write them, which is the part the codex explains badly."},
 "Hooks, actions, filters, and ownership": {"id": "VPpqajczp3A", "title": "Understanding WordPress Hooks: Actions, Filters, and Callbacks Explained", "channel": "Crocoblock", "length": "16:52", "views": "2,352", "why": "The clearest explanation of the difference between an action and a filter, which is the distinction that decides whether your plugin extends WordPress or fights it."},
 "Activation, deactivation, and uninstall": {"id": "nGLt7GdpS_8", "title": "WordCamp Europe 2026 - Build Your First AI-powered WordPress Plugin", "channel": "WordPress", "length": "1:16:46", "views": "259", "why": "A conference workshop that builds a plugin end to end, so the lifecycle hooks appear where they really sit in a working plugin. Long, and small numbers, but it is the official channel."},
 "Admin pages and the Settings API": {"id": "hbJiwm5YL5Q", "title": "WordPress Plugin Development: Gutenberg Blocks, React & More", "channel": "LearnWebCode", "length": "3:44:47", "views": "207,910", "why": "The most watched plugin course on the platform, and the admin-side chapters are the practical reference for settings screens. It is a full course, so treat it as a shelf rather than a single watch."},
 "Persistent data, metadata, and schema changes": {"id": "o11ezrjSDdE", "title": "A Thru-Hike of the WordPress API", "channel": "WordPress", "length": "35:45", "views": "40", "why": "Covers the WordPress APIs that store data, options, metadata and custom tables, in one pass. Very small numbers, so use it as a map and check the handbook for current signatures."},
 "REST routes, AJAX, and public entry points": {"id": "b8jFYVyMsdw", "title": "Execution Flow - Request", "channel": "rtCamp", "length": "7:50", "views": "96", "why": "Traces what happens to an incoming request before your code runs, which is what you need to understand before registering a route or an AJAX action. Small channel and small numbers."},
 "Security: capabilities, nonces, sanitizing, and escaping": {"id": "_IMtVON0AZk", "title": "Better WordPress Security with WordPress Nonces | WordPress PHP Security", "channel": "WPCasts", "length": "11:30", "views": "9,623", "why": "Nonces are the piece people copy without understanding, and this walks through what they do and do not protect against, with the capability check alongside."},
 "Testing, compatibility, and release workflow": {"id": "9x3mcwHUq0k", "title": "How to Properly Load CSS Stylesheet in Your Plugin The Right Way to Enqueue CSS", "channel": "eInstructor", "length": "6:16", "views": "1,133", "why": "Narrow, but enqueueing assets correctly is the most common way a plugin breaks another site and fails review. There is no good video on plugin testing, so this covers the release-quality basics instead."},
}
DIAGRAMS = {
    "concept": {
        "Hooks, actions, filters, and ownership": {
            "svg": '<svg viewBox="0 0 720 210" role="img" aria-label="Plugin callbacks attach to WordPress hook points"><rect x="20" y="50" width="150" height="95" rx="10" fill="#efe8d8" stroke="#3c3328"/><text x="95" y="92" text-anchor="middle" font-size="16">WordPress event</text><text x="95" y="118" text-anchor="middle" font-size="13">hook point</text><path d="M170 98h66" stroke="#b13d1e" stroke-width="3"/><path d="m226 90 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="240" y="25" width="190" height="75" rx="10" fill="#dfe9df" stroke="#3c3328"/><text x="335" y="58" text-anchor="middle" font-size="16">Action callback</text><text x="335" y="80" text-anchor="middle" font-size="13">does a side effect</text><rect x="240" y="115" width="190" height="75" rx="10" fill="#e0e6ef" stroke="#3c3328"/><text x="335" y="148" text-anchor="middle" font-size="16">Filter callback</text><text x="335" y="170" text-anchor="middle" font-size="13">returns changed value</text><path d="M430 152h72" stroke="#b13d1e" stroke-width="3"/><path d="m492 144 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="506" y="115" width="190" height="75" rx="10" fill="#efe8d8" stroke="#3c3328"/><text x="601" y="148" text-anchor="middle" font-size="16">Next consumer</text><text x="601" y="170" text-anchor="middle" font-size="13">receives the value</text></svg>',
            "caption": "Choose an action for side effects and a filter when the next callback needs a transformed value.",
            "steps": [
                {"box": "WordPress reaches a named hook", "does": "Runs callbacks at the lifecycle point the hook represents", "sends": "Current request state or a value, depending on the hook", "breaks": "A callback on every request can add work where the feature is not needed"},
                {"box": "Action callback", "does": "Performs a bounded side effect such as adding a menu or saving a record", "sends": "No replacement value is promised by the action pattern", "breaks": "Printing or writing from a registration callback can run at the wrong time"},
                {"box": "Filter callback", "does": "Changes the passed value and returns it", "sends": "The value for the next filter or consumer", "breaks": "Missing return or wrong priority silently changes later behavior"},
                {"box": "Next consumer", "does": "Uses the final value or registered behavior", "sends": "The result to the rest of the page or request", "breaks": "Another callback may have run first or changed the same value"}
            ]
        },
        "Security: capabilities, nonces, sanitizing, and escaping": {
            "svg": '<svg viewBox="0 0 720 210" role="img" aria-label="Plugin request passes validation, authorization, storage, and contextual output"><rect x="15" y="62" width="145" height="90" rx="10" fill="#efe8d8" stroke="#3c3328"/><text x="87" y="98" text-anchor="middle" font-size="15">Request data</text><text x="87" y="122" text-anchor="middle" font-size="12">untrusted</text><path d="M160 107h38" stroke="#b13d1e" stroke-width="3"/><path d="m192 99 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="204" y="62" width="145" height="90" rx="10" fill="#f4dfd8" stroke="#3c3328"/><text x="276" y="98" text-anchor="middle" font-size="15">Validate</text><text x="276" y="122" text-anchor="middle" font-size="12">shape and range</text><path d="M349 107h38" stroke="#b13d1e" stroke-width="3"/><path d="m381 99 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="393" y="62" width="145" height="90" rx="10" fill="#dfe9df" stroke="#3c3328"/><text x="465" y="98" text-anchor="middle" font-size="15">Authorize</text><text x="465" y="122" text-anchor="middle" font-size="12">user and object</text><path d="M538 107h38" stroke="#b13d1e" stroke-width="3"/><path d="m570 99 12 8-12 8" fill="none" stroke="#b13d1e" stroke-width="3"/><rect x="582" y="62" width="125" height="90" rx="10" fill="#e0e6ef" stroke="#3c3328"/><text x="644" y="98" text-anchor="middle" font-size="15">Store</text><text x="644" y="122" text-anchor="middle" font-size="12">then escape</text></svg>',
            "caption": "Validation, authorization, storage, and output encoding answer different questions. A nonce does not replace a permission check.",
            "steps": [
                {"box": "Request data", "does": "Arrives from a form, REST call, database, or remote response", "sends": "Raw value plus request identity", "breaks": "A familiar source can still be stale or manipulated"},
                {"box": "Validate and sanitize", "does": "Check allowed shape and normalize the value for its intended use", "sends": "A typed value or a validation error", "breaks": "Sanitizing does not grant access and does not encode every output context"},
                {"box": "Authorize", "does": "Checks capability and ownership for this action and object", "sends": "Allow or deny decision", "breaks": "A nonce may be valid while the user still lacks the capability"},
                {"box": "Store and render", "does": "Writes through the appropriate API and escapes at output time", "sends": "Data rendered as text or a safe intended link", "breaks": "A database value can become active markup if the output context is ignored"}
            ]
        }
    }
}

COMPANY = [
    {
        "title": "Publishing workflow for a regional media site",
        "context": "A regional publisher wants private editorial notes attached to a story. The plugin adds an editor control and a small REST read endpoint for its internal editorial interface. This is a sector example, not a report about a named publisher.",
        "flow": [
            {"step": "Write a feature contract with the editor role, the post types that may carry notes, retention expectations, and the exact fields exposed to the interface.", "code": "$allowed_types = array( 'post', 'review' );", "lang": "php"},
            {"step": "Register the post metadata and admin UI through WordPress hooks without changing the theme or core files.", "code": "add_action( 'init', 'catalog_notes_register_meta' );", "lang": "php"},
            {"step": "When an editor saves the story, verify the nonce, current capability, and post type before validating the value.", "code": "if ( ! current_user_can( 'edit_post', $post_id ) ) { return; }", "lang": "php"},
            {"step": "Store one private note value per post and keep the schema or option version available for future updates.", "code": "update_post_meta( $post_id, '_catalog_note', $note );", "lang": "php"},
            {"step": "Serve only the authorized editor through a REST route with a permission callback bound to the same post.", "code": "register_rest_route( 'catalog-notes/v1', '/notes/(?P<id>\\\\d+)', $args );", "lang": "php"},
            {"step": "Render the editorial view with text escaping, then test as an editor, a subscriber, and an account that cannot edit the story.", "code": "echo esc_html( $note );", "lang": "php"},
            {"step": "Release from a staging copy and keep private notes during deactivation. Document uninstall cleanup as a separate site-owner choice.", "code": "// Release notes identify stored data and the upgrade path.", "lang": "text"}
        ],
        "failures": [
            {"what": "A subscriber can read another editor's note by changing the post ID.", "why": "The UI hid the editor control, but the route did not check capability or post ownership on the requested object.", "fix": "Add a permission callback that checks `edit_post` for the requested ID and test a direct REST request from a lower-privilege account."},
            {"what": "A note containing markup runs in the editorial page.", "why": "The save path normalized the value but the template printed it as raw HTML.", "fix": "Treat note text as text and escape it at the output context. If a feature truly accepts limited markup, use the appropriate allowlist sanitizer and still review its use."},
            {"what": "Deactivating the plugin removes all notes and the team assumes the data is lost.", "why": "The plugin bundled permanent cleanup into a reversible deactivation hook.", "fix": "Move permanent cleanup to a documented uninstall path with an explicit retention decision, and test deactivate/reactivate separately."}
        ],
        "question": "How do you prove the route is authorized for every post type and role without making the editorial workflow slow?"
    },
    {
        "title": "Appointment directory for a public service",
        "context": "A public-service directory uses a plugin to store a small set of translated service annotations on selected pages. The plugin must let authorized editors update the annotations while public readers see only the approved, escaped text. This example describes a sector pattern, not a named deployment.",
        "flow": [
            {"step": "Map the fields to their lifecycle: page-scoped annotation, language text, owner role, public display, and retention on uninstall.", "code": "// Keep public copy separate from private editorial notes.", "lang": "text"},
            {"step": "Register the settings and text domain, then add an editor control only for the selected content type.", "code": "add_action( 'admin_init', 'service_notes_register_settings' );", "lang": "php"},
            {"step": "Validate that the annotation fits the allowed plain-text length and does not contain a URL where a URL is not expected.", "code": "$note = sanitize_text_field( wp_unslash( $raw_note ) );", "lang": "php"},
            {"step": "Check the editor capability for the page and save the value with the existing post metadata API.", "code": "if ( current_user_can( 'edit_post', $page_id ) ) { update_post_meta( $page_id, '_service_note', $note ); }", "lang": "php"},
            {"step": "Load the translated label through the plugin text domain and keep the stored annotation in the language-specific field the product defines.", "code": "esc_html__( 'Service information', 'catalog-notes' );", "lang": "php"},
            {"step": "Render the public note as escaped text. Add a cache invalidation or version note if a page cache stores the older rendering.", "code": "echo esc_html( $approved_note );", "lang": "php"},
            {"step": "Test with an editor, a public visitor, a translation update, and an uninstalled plugin that preserves content by default.", "code": "// Confirm the visitor cannot read private fields through REST.", "lang": "text"}
        ],
        "failures": [
            {"what": "The public API returns a private editorial note along with the approved public annotation.", "why": "The route serialized a whole metadata record instead of selecting an allowlisted field set.", "fix": "Return the specific public field only, enforce access in the route, and test the raw response for disallowed keys."},
            {"what": "A translation changes the label but not the stored text, confusing editors about which language will be displayed.", "why": "The design treated translated interface strings and user-entered content as the same data category.", "fix": "Separate the translatable plugin UI from language-specific content and define the fallback behavior before storage is added."},
            {"what": "After an update, public pages show an old annotation for several minutes.", "why": "The plugin changed the stored value but did not account for the site's page cache or its invalidation path.", "fix": "Integrate with the site's cache invalidation mechanism and test a save through the real page cache, not only the editor preview."}
        ],
        "question": "Which data is public, which is editorial-only, and how do you verify that separation after an API or cache change?"
    }
]

PROJECTS = [
    {
        "title": "A safe settings plugin",
        "brief": "Build a small plugin with one settings screen for a display label and enabled flag. Use the Settings API, a capability check, validation, and context-aware escaping.",
        "time": "1 to 2 days",
        "stack": "PHP, WordPress, PHPUnit or WordPress test suite",
        "steps": [
            {"text": "Create a plugin header and a prefixed main file that loads a small settings class.", "code": "// Keep the main file focused on loading and hooks.", "lang": "php"},
            {"text": "Register an options page for the selected role and define defaults and a sanitizer for each field.", "code": "register_setting( 'label_plugin', 'label_plugin_settings', $args );", "lang": "php"},
            {"text": "Render the setting form with Settings API helpers and escape every existing value for its context.", "code": "settings_fields( 'label_plugin' );", "lang": "php"},
            {"text": "Test checked, unchecked, invalid, and unauthorized submissions plus a normal page render.", "code": "// Assert invalid values never become active output.", "lang": "text"}
        ],
        "done": ["A clean WordPress install activates without errors.", "A low-privilege account cannot save the setting.", "Invalid values are rejected or normalized by a documented rule.", "Unchecked booleans save false, not a stale true value.", "Rendered output is escaped and the setting can be removed only by the documented uninstall path."],
        "learn": "Settings registration, permissions, validation, and output-context handling."
    },
    {
        "title": "A versioned custom metadata feature",
        "brief": "Add one private note to a chosen post type, define an upgrade path, and document data retention and uninstall behavior.",
        "time": "2 to 3 days",
        "stack": "PHP, WordPress, local database, PHPUnit",
        "steps": [
            {"text": "Decide whether post metadata is sufficient; document why before creating a custom table.", "code": "// Record expected volume, query shape, and retention.", "lang": "text"},
            {"text": "Register metadata for the intended object and expose only the editor UI it needs.", "code": "register_post_meta( 'post', '_review_note', $args );", "lang": "php"},
            {"text": "Add a versioned migration for any new fields and ensure it is repeatable after a timeout.", "code": "if ( version_compare( $old, CATALOG_NOTES_SCHEMA, '<' ) ) { catalog_notes_migrate(); }", "lang": "php"},
            {"text": "Test install, prior-version upgrade, deactivation, reactivation, and the selected uninstall path with realistic old data.", "code": "// Compare row count and public rendering before and after upgrade.", "lang": "text"}
        ],
        "done": ["The feature uses the smallest adequate storage model.", "An older fixture upgrades without losing note content.", "The migration can be retried after partial completion.", "A backup and rollback path are documented.", "Uninstall behavior matches the site owner's stated data-retention choice."],
        "learn": "Choosing storage, migration safety, and reversible release design."
    },
    {
        "title": "A capability-scoped REST endpoint",
        "brief": "Build a REST endpoint that returns one private field only to users who can edit the requested post, then test it with multiple roles.",
        "time": "2 to 3 days",
        "stack": "PHP, WordPress REST API, PHPUnit or integration tests",
        "steps": [
            {"text": "Define a versioned namespace, route, method, argument schema, and response shape.", "code": "register_rest_route( 'review-notes/v1', '/notes/(?P<id>\\\\d+)', $args );", "lang": "php"},
            {"text": "Write a permission callback that checks the user and object capability, not only route access.", "code": "return current_user_can( 'edit_post', (int) $request['id'] );", "lang": "php"},
            {"text": "Validate the ID, return a stable error, and serialize only the required field.", "code": "return rest_ensure_response( array( 'note' => $note ) );", "lang": "php"},
            {"text": "Exercise successful, unauthorized, malformed, and missing-object requests without relying on the admin UI.", "code": "// Include a direct request where the caller changes the ID.", "lang": "text"}
        ],
        "done": ["An editor can read the note for a post they may edit.", "A subscriber cannot read the same note by guessing its ID.", "Malformed IDs receive a stable client error.", "The response contains no unrelated metadata.", "Automated tests cover both the callback and the permission boundary."],
        "learn": "REST route contracts, object-level authorization, and negative testing."
    }
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "practical", "practical", "system design", "practical", "debugging", "debugging", "system design"]
C = []

C.append({
 "name": "Removing and overriding hooks",
 "lang": "php",
 "body": "Every hook you add is a change to a global that another plugin can also change, and the two operations that make that manageable are remove and re-prioritise. remove_action and remove_filter need the exact same callback and priority that was registered, which is why a callback registered inside a closure or as an anonymous function cannot be removed by anyone, including you later. Register named functions or a class method array, and store the priority in a constant so the add and the remove cannot drift. The priority is the other lever: the default is ten, lower numbers run earlier, and a plugin that needs to run after another one registers at twenty rather than editing the other plugin. To replace a behaviour, remove the original at the same priority it was added and add your own, and do it on a hook that runs after the original registered, which is usually after_setup_theme or init rather than plugins_loaded. Be careful with what you override: replacing another plugin's behaviour is a support commitment, and it breaks silently when that plugin changes its callback name. The mistake people make is removing a filter inside the same function that added it, on the same priority, so the order of execution decides whether the removal ever takes effect.",
 "code": """<?php
/**
 * Plugin Name: Catalog Notes Overrides
 */

// named callbacks and a shared priority: add and remove cannot drift apart
const CATALOG_NOTES_PRIORITY = 20;

function catalog_notes_render_badge( $html ) {
    return '<span class="badge">New</span> ' . $html;
}
add_filter( 'the_title', 'catalog_notes_render_badge', CATALOG_NOTES_PRIORITY );

// remove it later, with the same callback and the same priority
function catalog_notes_maybe_disable_badge() {
    if ( is_admin() ) {
        remove_filter( 'the_title', 'catalog_notes_render_badge', CATALOG_NOTES_PRIORITY );
    }
}
add_action( 'wp', 'catalog_notes_maybe_disable_badge' );

// replace another plugin's callback: remove theirs, add yours at the same priority
add_action( 'init', function () {
    remove_action( 'woocommerce_after_shop_loop_item', 'other_plugin_price_note', 10 );
    add_action( 'woocommerce_after_shop_loop_item', 'catalog_notes_price_note', 10 );
} );

function catalog_notes_price_note() {
    echo '<p class="price-note">' . esc_html__( 'Price includes tax', 'catalog-notes' ) . '</p>';
}

// an anonymous callback cannot be removed by anyone: prefer a named one
add_filter( 'the_content', function ( $content ) {
    return $content . '<p>Anonymous callbacks are not removable.</p>';
}, 15 );""",
})

C.append({
 "name": "Shortcodes and blocks",
 "lang": "php",
 "body": "Shortcodes are the older way to put dynamic content inside a post, and blocks are the current one, and a plugin that wants to be useful in both needs to understand the difference. A shortcode is a function registered with add_shortcode that returns a string, never echoes it, because the output is placed into the post content and an echo breaks the page structure. Attributes come in as an array and every one of them is user input, so shortcode_atts for defaults and esc_attr or esc_html on the way out, always. A block is a registered client side type with a PHP render callback for the front end, and the modern way is a block.json plus a render callback, which lets the same block work in the editor and in the front end without a shortcode parser. Register the block on init, keep the render callback pure, and escape inside it exactly as you would in a shortcode. If a plugin has both, the block should not depend on the shortcode, because the shortcode will eventually be the thing that is deprecated. The mistake people make is echoing inside a shortcode callback, which works on some themes and breaks inside a REST response, an RSS feed or a block template, and then looks like a theme bug.",
 "code": """<?php
/**
 * Plugin Name: Catalog Notes Blocks
 */

// a shortcode: build a string, escape it, never echo
function catalog_notes_shortcode( $atts ) {
    $atts = shortcode_atts(
        array(
            'sku'   => '',
            'label' => __( 'Note', 'catalog-notes' ),
        ),
        $atts,
        'catalog_note'
    );

    if ( '' === $atts['sku'] ) {
        return '';
    }

    $note = get_post_meta( (int) $atts['sku'], '_catalog_note', true );
    if ( '' === $note ) {
        return '';
    }

    return sprintf(
        '<aside class="catalog-note"><strong>%1$s</strong> %2$s</aside>',
        esc_html( $atts['label'] ),
        esc_html( $note )
    );
}
add_shortcode( 'catalog_note', 'catalog_notes_shortcode' );

// a block: block.json plus a render callback, registered on init
function catalog_notes_register_block() {
    register_block_type(
        __DIR__ . '/blocks/note',
        array(
            'render_callback' => 'catalog_notes_render_block',
        )
    );
}
add_action( 'init', 'catalog_notes_register_block' );

function catalog_notes_render_block( $attributes, $content = '' ) {
    $sku = isset( $attributes['sku'] ) ? sanitize_text_field( $attributes['sku'] ) : '';
    if ( '' === $sku ) {
        return '';
    }
    $note = get_post_meta( (int) $sku, '_catalog_note', true );

    return sprintf(
        '<div class="catalog-note-block" data-sku="%1$s">%2$s</div>',
        esc_attr( $sku ),
        esc_html( (string) $note )
    );
}""",
})

C.append({
 "name": "Multisite considerations",
 "lang": "php",
 "body": "Multisite turns one installation into a network of sites, and a plugin that ignores it breaks in ways that are hard to reproduce. The first question is scope: is this plugin's data per site or per network? Options and post meta are per site by default, while network options live on the main site with get_site_option, and the two are not interchangeable, so a licence key belongs in a network option and a per site setting belongs in a site option. Activation is the second difference: network activation runs the activation hook once for the network, not once per site, so tables that need per site setup have to be created on new site creation as well, through wpmu_new_blog or the newer wp_initialize_site. Table names use $wpdb->prefix, which is per site in a network, so a query built with a hard coded prefix will read the wrong table on every site except the main one. Capabilities are per site too, so a network admin is not automatically a site admin, and the check has to say which one it means. Then the uninstall path, which must clean up across every site or explicitly leave data behind and say so. The mistake people make is writing a plugin on a single site, enabling it on a network, and discovering the schema only exists on the first site.",
 "code": """<?php
/**
 * Plugin Name: Catalog Notes Network
 */

// a licence is network wide; a display preference is per site
function catalog_notes_get_license() {
    return get_site_option( 'catalog_notes_license', '' );
}

function catalog_notes_get_display_mode() {
    return get_option( 'catalog_notes_display', 'compact' );
}

// activation: create the table for the current site, and for every site on a network
function catalog_notes_create_table() {
    global $wpdb;
    $table = $wpdb->prefix . 'catalog_notes';          // prefix is per site
    $charset = $wpdb->get_charset_collate();
    require_once ABSPATH . 'wp-admin/includes/upgrade.php';

    dbDelta(
        "CREATE TABLE {$table} (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            post_id BIGINT UNSIGNED NOT NULL,
            note TEXT NOT NULL,
            created_at DATETIME NOT NULL,
            PRIMARY KEY (id),
            KEY post_id (post_id)
        ) {$charset};"
    );
}

register_activation_hook( __FILE__, function ( $network_wide ) {
    if ( ! is_multisite() || ! $network_wide ) {
        catalog_notes_create_table();
        return;
    }
    $sites = get_sites( array( 'fields' => 'ids', 'number' => 0 ) );
    foreach ( $sites as $site_id ) {
        switch_to_blog( (int) $site_id );
        catalog_notes_create_table();
        restore_current_blog();
    }
} );

// a site created later needs the same table
add_action( 'wp_initialize_site', function ( $site ) {
    switch_to_blog( (int) $site->blog_id );
    catalog_notes_create_table();
    restore_current_blog();
} );

// the capability check has to say which level it means
function catalog_notes_can_manage() {
    if ( is_multisite() && is_network_admin() ) {
        return current_user_can( 'manage_network' );
    }
    return current_user_can( 'manage_options' );
}""",
})

C.append({
 "name": "Testing and coding standards",
 "lang": "php",
 "body": "A plugin is tested at three levels and each catches a different failure. Unit tests cover the pure functions, the parsing, the formatting and the capability logic, with WordPress functions stubbed. Integration tests run against a real WordPress with a test database, which is where the hooks, the queries and the schema actually get exercised, and where most plugin bugs live. Then a smoke test on a real installation with a default theme and one popular plugin, because that is the combination your users will have. The tooling is standard: PHPUnit with the WordPress test suite for integration, WP-CLI to set up the test database, and PHPCS with the WordPress coding standards, which catches the escaping and sanitising mistakes before a reviewer does. Then the compatibility matrix that matters more than any of it: the minimum PHP version, the minimum WordPress version, and the two or three plugins your plugin is most likely to meet. Test the upgrade path too, from the previous version with data in the database, because an activation hook does not run on an update and a schema change needs its own migration. The mistake people make is testing only on a fresh install of the current version, so the upgrade that runs on a thousand existing sites is the first time the migration code executes.",
 "code": """# the tooling: standards, unit tests, integration tests, then the upgrade path
composer require --dev wp-coding-standards/wpcs phpcompatibility/php-compatibility \\
  yoast/phpunit-polyfills phpunit/phpunit

vendor/bin/phpcs --standard=WordPress --extensions=php includes/ catalog-notes.php
vendor/bin/phpcs --standard=PHPCompatibility --runtime-set testVersion 8.1- includes/

# a unit test with WordPress functions stubbed out
cat > tests/Unit/EscapingTest.php <<'PHP'
<?php
use PHPUnit\\Framework\\TestCase;

final class EscapingTest extends TestCase {
    public function test_note_is_escaped(): void {
        $note = '<script>alert(1)</script>';
        $html = sprintf( '<aside>%s</aside>', htmlspecialchars( $note, ENT_QUOTES, 'UTF-8' ) );
        $this->assertStringNotContainsString( '<script>', $html );
    }

    public function test_empty_note_renders_nothing(): void {
        $note = '';
        $this->assertSame( '', '' === $note ? '' : $note );
    }
}
PHP

vendor/bin/phpunit --testsuite unit

# an integration test against a real WordPress with the official test suite
WP_TESTS_DIR=/tmp/wordpress-tests-lib vendor/bin/phpunit --testsuite integration

# the upgrade path, which a fresh install never exercises
wp plugin install catalog-notes --version=1.4.0 --activate
wp plugin update catalog-notes --minor
wp eval 'global $wpdb; echo $wpdb->get_var( "SELECT COUNT(*) FROM {$wpdb->prefix}catalog_notes" );'""",
})

C.append({
 "name": "Performance and caching",
 "lang": "php",
 "body": "A plugin becomes a performance problem in three predictable ways: a query inside a loop, an unbounded query on every page load, and an option that is read on every request and never autoloaded well. The first is the classic, a get_post_meta or a wp_query called per item in a loop instead of once with all the ids, and the fix is to batch: one query for the whole page, then index the results in an array. The second is a settings read or a table scan on init that runs on every request including admin and REST, so the plugin adds latency everywhere for a feature used on one page. Guard the work behind the page it belongs to, and cache the result in a transient with an explicit invalidation on the write that changes it, rather than a timeout that leaves stale data with no explanation. The third is the object cache: on a site with a persistent cache, wp_cache_set and a group with a version key is the cheapest correct caching, and on a site without one it is per request only, so do not design around it being shared. Then measure: query count and page time with Query Monitor on a realistic page, because a plugin that adds forty queries is invisible until someone looks. The mistake people make is caching a rendered HTML fragment without a key that includes the user's role or the current site, which then leaks one user's view to another.",
 "code": """<?php
/**
 * Plugin Name: Catalog Notes Performance
 */

// one query for the page, not one per post
function catalog_notes_prime( array $post_ids ): array {
    global $wpdb;
    if ( array() === $post_ids ) {
        return array();
    }
    $placeholders = implode( ',', array_fill( 0, count( $post_ids ), '%d' ) );
    $table = $wpdb->prefix . 'catalog_notes';
    $rows = $wpdb->get_results(
        $wpdb->prepare(
            "SELECT post_id, note FROM {$table} WHERE post_id IN ({$placeholders})",
            $post_ids
        ),
        ARRAY_A
    );
    $by_post = array();
    foreach ( $rows as $row ) {
        $by_post[ (int) $row['post_id'] ] = $row['note'];
    }
    return $by_post;
}

// cache with a version in the key, and invalidate on the write that changes it
function catalog_notes_version(): int {
    return (int) get_option( 'catalog_notes_cache_version', 1 );
}

function catalog_notes_bump_cache(): void {
    update_option( 'catalog_notes_cache_version', catalog_notes_version() + 1, false );
}

function catalog_notes_page_notes( int $page_id ): array {
    $key = sprintf( 'page_notes_%d_v%d', $page_id, catalog_notes_version() );
    $cached = wp_cache_get( $key, 'catalog_notes' );
    if ( is_array( $cached ) ) {
        return $cached;
    }
    global $wpdb;
    $table = $wpdb->prefix . 'catalog_notes';
    $notes = $wpdb->get_results(
        $wpdb->prepare( "SELECT post_id, note FROM {$table} WHERE page_id = %d LIMIT 200", $page_id ),
        ARRAY_A
    );
    wp_cache_set( $key, $notes, 'catalog_notes', 300 );
    return $notes;
}

// do the work only where the feature is used, not on every request
add_action( 'template_redirect', function () {
    if ( ! is_singular() ) {
        return;
    }
    $notes = catalog_notes_page_notes( (int) get_queried_object_id() );
    if ( array() !== $notes ) {
        add_action( 'wp_footer', function () use ( $notes ) {
            echo '<script type="application/json" id="catalog-notes">'
                . wp_json_encode( $notes ) . '</script>';
        } );
    }
} );""",
})

C.append({
 "name": "Licensing and the GPL",
 "lang": "php",
 "body": "WordPress is GPL, and the plugin ecosystem inherits that: a plugin distributed publicly is generally expected to be GPL compatible, because it is a derivative work of WordPress. In practice that means the PHP code you ship must be GPL or a compatible licence, and the parts that are not PHP, such as JavaScript bundles and images, can carry their own compatible terms. The commercial model that grew around this is not a licence on the code but a licence on updates and support: the plugin code is GPL, and the customer pays for access to updates, a support desk and sometimes hosted services. That distinction is the whole business model and it is worth stating plainly in the readme, because a customer who expects proprietary code and finds GPL code feels misled even when the terms are legal. Bundled third party libraries have their own licences, and a GPL incompatible one, such as a proprietary SDK, cannot be shipped inside the plugin; it can be called over the network as a service instead. Declare the licence and the licence URI in the plugin header, ship a copy of the licence, and keep the readme consistent with it. The mistake people make is writing a licence that forbids redistribution of GPL code, which is not enforceable and damages trust more than it protects revenue.",
 "code": """<?php
/**
 * Plugin Name: Catalog Notes
 * Plugin URI:  https://example.com/catalog-notes
 * Description: Adds internal notes to catalog entries.
 * Version:     1.6.0
 * Requires at least: 6.4
 * Requires PHP: 8.1
 * Author:      Acme
 * License:     GPL-2.0-or-later
 * License URI: https://www.gnu.org/licenses/gpl-2.0.html
 * Text Domain: catalog-notes
 */

// the code is GPL; the commercial part is updates and support, and the readme says so
function catalog_notes_license_notice() {
    $screen = get_current_screen();
    if ( ! $screen || 'plugins' !== $screen->id ) {
        return;
    }
    printf(
        '<div class="notice notice-info"><p>%s</p></div>',
        esc_html__(
            'Catalog Notes is free software under the GPL. Your subscription pays for updates and support, not for the code.',
            'catalog-notes'
        )
    );
}
add_action( 'admin_notices', 'catalog_notes_license_notice' );

// bundled libraries keep their own licence, and an incompatible one cannot ship
$bundled = array(
    'vendor/acme/sdk'      => 'MIT',
    'vendor/acme/pdf'      => 'Apache-2.0',
);
foreach ( $bundled as $package => $license ) {
    if ( ! in_array( $license, array( 'MIT', 'Apache-2.0', 'GPL-2.0-or-later' ), true ) ) {
        error_log( sprintf( 'Catalog Notes: %s is not GPL compatible and must not ship', $package ) );
    }
}""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Echoing inside a shortcode",
  "wrong": "The shortcode callback echoes its markup and returns nothing, so it works in a post body and breaks inside a REST response, a feed or a block template.",
  "right": "Build the string, escape each part, and return it, so the shortcode is a value wherever it is expanded.",
  "why": "A shortcode is substituted into content, not executed in place. Anything it echoes ends up before or after the content rather than inside it, and the failure depends on the context it is rendered in.",
 },
 {
  "title": "A query per item in a loop",
  "wrong": "The plugin calls get_post_meta or a wp_query inside a loop over fifty posts, adding fifty queries to a page that already had a dozen.",
  "right": "Collect the ids, run one query with an IN clause, index the results by id, and read from the array inside the loop.",
  "why": "WordPress will not batch for you. The query count is the metric, and it is visible with Query Monitor before anyone complains about the page.",
 },
])

PAGE["interview"].extend([
 {"q": "Why can you not remove an anonymous hook callback?",
  "a": "remove_action and remove_filter identify a callback by identity plus priority. An anonymous function has no name you can reference, and a new closure is a different value, so there is nothing to pass to the remove call. Register a named function or a method array and share the priority constant between the add and the remove."},
 {"q": "What is the difference between a shortcode and a block?",
  "a": "A shortcode is a PHP callback that returns a string and is parsed out of post content at render time. A block is a registered editor type with a client side definition and an optional PHP render callback, which is the current way to build editor content. Both need the same escaping, and a block should not depend on a shortcode."},
 {"q": "What breaks when a single site plugin is network activated?",
  "a": "The activation hook runs once for the network rather than per site, so per site tables only exist on the main site. Table prefixes are per site, so hard coded prefixes read the wrong table, and capabilities are per site so a network admin is not automatically a site admin. New sites need the setup on wp_initialize_site, and uninstall has to decide what to clean across every site."},
 {"q": "How do you test a plugin properly?",
  "a": "Unit tests for the pure logic with WordPress stubbed, integration tests against the official WordPress test suite so hooks and queries run for real, a smoke test on a default install with a popular plugin, PHPCS with the WordPress standards, and an upgrade test from the previous version with existing data, because activation hooks do not run on update."},
 {"q": "What does the GPL mean for a commercial plugin?",
  "a": "The distributed PHP code has to be GPL compatible, so the commercial model is a subscription for updates and support rather than a proprietary licence on the code. Bundled libraries must be licence compatible too, which is why a proprietary SDK is called as a service instead of shipped. Say it plainly in the readme, because a customer who expects closed code and finds GPL code feels misled."},
])

INTERVIEW_KINDS.extend(["fundamentals", "fundamentals", "practical", "practical", "fundamentals"])
