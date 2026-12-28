# -*- coding: utf-8 -*-
"""Deep page: Ext JS."""

PAGE = {
    'title': 'Ext JS',
    'standfirst': 'Ext JS is a commercial JavaScript framework for data heavy business applications: grids, forms, layouts, and a component model that predates React. You will meet it in insurance, banking and logistics back offices, where it has been running for a decade and nobody is rewriting it this year.',
    'what': {
     'plain': 'Ext JS is a component framework from Sencha. You describe a UI as a tree of components in JavaScript, Ext creates the DOM, and a class system with lazy loading ties it together. It ships a data package (models, stores, proxies), a grid that handles paging, grouping and buffered rendering, a layout engine, an MVVM layer, and a Sass based theming and build tool called Sencha Cmd. Version 6 split into two toolkits, classic for desktop and modern for touch, and version 7 is what most current projects run.',
     'picture': 'An insurance back office has 200 screens built over eight years on Ext JS. A new developer adds a grid inside a panel, and the grid renders at zero height because the parent has no layout. Nothing throws, nothing logs, and the fix is one config line that only makes sense once you know that Ext sizes components with a layout system rather than with CSS.',
     'aside': 'Ext JS is not fashionable and it is not going away in the places that use it. The skill that matters is reading an existing app: which toolkit, which build, which store feeds which grid, and why a component is invisible.',
    },
    'why': {
     'problem': 'Enterprise back offices are full of Ext JS, and those teams hire for it. The work is unglamorous and well paid: add a screen, fix a grid, upgrade a theme, keep a ten year old application running while the business changes underneath it. It is also a good lesson in how frameworks age.',
     'before': 'Before React and Vue, building a data grid with editing, paging and grouping meant writing all of it. Ext JS shipped those components with a consistent API and a layout engine in 2007, which is why a bank could build an internal system in months. The trade was a framework that owns the whole page and a commercial licence.',
     'aside': 'The honest trade today: you get components that would take months to build and a stable, slow moving API, and you accept a paid licence, a small talent pool, and a framework that does not interoperate with the modern front end toolchain.',
    },
    'concepts': [
     {
      'name': 'What Ext JS is: components, toolkits, and a licence',
      'body': 'An Ext JS application is JavaScript that builds a component tree. There is almost no HTML: you write a viewport, a border layout, a grid, and Ext creates the DOM and keeps it in sync. That is the opposite of the HTML first model in React or Vue, and it is why an Ext app feels like a desktop application in a browser. Since version 6 there are two toolkits: classic, for mouse and keyboard desktop layouts, and modern, for touch and smaller screens. A universal app shares models and stores in one folder and keeps the views separate per toolkit. The framework is commercially licensed, with a free trial and a GPL option on some older releases, so before you adopt it you check the licence rather than assuming. The practical consequence for a developer joining a team is that the first question is not how to build a component but which toolkit and which version the app is on, because the answers change the API.',
      'code': r'''// the entry point of a classic app: no HTML, just components
Ext.application({
    name: 'BackOffice',
    extend: 'BackOffice.Application',
    mainView: 'BackOffice.view.main.Main',
});

Ext.define('BackOffice.view.main.Main', {
    extend: 'Ext.container.Viewport',
    layout: 'border',
    items: [{
        region: 'west',
        xtype: 'navigation',
        width: 240,
    }, {
        region: 'center',
        xtype: 'orderGrid',
    }],
});

// the toolkit and the version decide what exists
// classic: Ext.grid.Panel, Ext.form.Panel, border layout
// modern:  Ext.dataview.List, Ext.form.Panel, different layout set
// check before you write: Ext.getVersion().version, and app.json "toolkit\"''',
      'lang': 'js',
     },
     {
      'name': 'Ext.define, xtypes, and the class system',
      'body': "Ext.define declares a class: a name, a parent, optional mixins, requires, and a config block. Configs are the important part. A property in config generates a getter, a setter, and optional apply and update hooks, so a component can react when a value changes instead of being told to. That is the mechanism behind almost everything in the framework. An xtype is a short alias that lets a component be created lazily by config rather than by an instance, which is how a layout can declare items without paying for them until they are rendered. requires tells the loader which classes to fetch, and getting it wrong produces the synchronous loading warning that slows the first paint. Two habits separate code that ages well from code that does not: use xtype and config in views, and put behaviour in a ViewController rather than in the component's own methods.",
      'code': '''Ext.define('BackOffice.view.order.Grid', {
    extend: 'Ext.grid.Panel',
    alias: 'widget.orderGrid',            // the xtype: 'orderGrid'
    requires: ['BackOffice.store.Orders'],

    config: {
        title: 'Orders',                  // generates getTitle and setTitle
        pageSize: 50,                     // generates applyPageSize, updatePageSize
    },

    applyPageSize: function (size) {      // runs before the value is stored
        return Math.min(Math.max(size, 10), 200);
    },

    initComponent: function () {
        this.store = this.store || Ext.create('BackOffice.store.Orders');
        this.callParent(arguments);        // always, and last
    },
});

// create lazily by xtype, which is what a layout does
Ext.create('widget.orderGrid', { pageSize: 100 });

// the warnings that mean you got requires wrong
// [Ext.Loader] Synchronously loading 'BackOffice.store.Orders'; consider
// adding Ext.require('BackOffice.store.Orders') above Ext.onReady''',
      'lang': 'js',
     },
     {
      'name': 'Layouts: how a component gets a size',
      'body': "Ext JS does not size components with CSS the way a normal page does. A container has a layout, and the layout is responsible for measuring and positioning its children. That is why a grid inside a plain panel can render at zero height: the parent had no layout that gives it a size, so it got none, and nothing threw. The layouts you will use are fit, which gives the single child the container's size, vbox and hbox with flex for stacks and rows, border for an application shell with regions, card for a wizard or a tab-like switch, and anchor for forms. Layout runs when the container is rendered and when it is resized, and if you add a component later you either add it through the container API or call updateLayout on the parent. Understanding this one idea removes most of the mystery in an Ext codebase: a component is not invisible because of CSS, it is invisible because no layout gave it a box.",
      'code': '''// the shell: border layout with regions
Ext.create('Ext.container.Viewport', {
    layout: 'border',
    items: [
        { region: 'north', xtype: 'toolbar', height: 48 },
        { region: 'west',  xtype: 'sideNav', width: 240, split: true },
        { region: 'center', layout: 'fit', items: [{ xtype: 'orderGrid' }] },
    ],
});

// fit gives the single child the parent's size, which is how a grid fills a tab
{ xtype: 'tabpanel', items: [{ title: 'Orders', layout: 'fit', items: [{ xtype: 'orderGrid' }] }] }

// vbox with flex for a stack that shares height
{ layout: { type: 'vbox', align: 'stretch' }, items: [
    { xtype: 'filterBar', height: 56 },
    { xtype: 'orderGrid', flex: 1 },
] }

// the bug: no layout, so no size
{ xtype: 'panel', items: [{ xtype: 'orderGrid' }] }   // grid renders 0px tall''',
      'lang': 'js',
     },
     {
      'name': 'Stores, models and proxies: the data layer',
      'body': "Ext separates the data from the widget. A model describes a record and its fields, validators and associations. A store holds a collection of models and knows how to load and save them through a proxy. The proxy is the transport: an ajax proxy with a URL, a rest proxy that maps verbs to URLs, a reader that knows where the rows are in the response, and a writer for saves. Paging is a store feature, not a grid feature: set pageSize and a paging toolbar reads from the same store. Two configuration mistakes account for most empty grids. The reader's rootProperty must match the shape of the response, so a response whose rows sit under a data key next to a total needs rootProperty data and totalProperty total. And a store with autoLoad loads when it is created, which may be before the component that uses it exists, so the timing matters. Writes are explicit: store.sync sends added, updated and removed records in one request, and commitChanges is what clears the modified flags after a successful save.",
      'code': '''Ext.define('BackOffice.model.Order', {
    extend: 'Ext.data.Model',
    fields: [
        { name: 'id', type: 'int' },
        { name: 'customer', type: 'string' },
        { name: 'total', type: 'float' },
        { name: 'created', type: 'date', dateFormat: 'c' },
    ],
    validators: { total: { type: 'range', min: 0 } },
});

Ext.define('BackOffice.store.Orders', {
    extend: 'Ext.data.Store',
    alias: 'store.orders',
    model: 'BackOffice.model.Order',
    pageSize: 50,
    remoteSort: true,
    remoteFilter: true,
    proxy: {
        type: 'ajax',
        url: '/api/orders',
        reader: {
            type: 'json',
            rootProperty: 'data',        // must match the response shape
            totalProperty: 'total',      // what the paging toolbar reads
        },
        writer: { type: 'json', writeAllFields: false },
    },
    autoLoad: true,
});

// saving is explicit, and the modified flags are yours to clear
store.sync();
store.commitChanges();

// an empty grid usually means one of these
// rootProperty mismatch, or the request failed and nothing surfaced it''',
      'lang': 'js',
     },
     {
      'name': 'Grids: paging, editing and the buffered renderer',
      'body': 'The grid is why teams choose Ext. A column has a dataIndex, a text and a renderer, and the renderer returns HTML for that cell, which is where formatting, badges and action buttons live. Editing is a plugin: cellEditing edits one cell, rowEditing a whole row, and both write back into the record so the store knows what changed. Selection is a model, so a checkbox column is a config rather than a custom implementation. For large data sets the buffered renderer is the important setting: it keeps a fixed number of rows in the DOM and recycles them as you scroll, which is what makes a grid with 100,000 rows usable. Without it, the browser has to lay out every row and the tab freezes. Paging and buffering are alternatives rather than a pair: page when the server can page cheaply and the user expects pages, buffer when they need to scroll through a long list. Either way the number that matters is rows in the DOM, not rows in the store.',
      'code': '''Ext.define('BackOffice.view.order.Grid', {
    extend: 'Ext.grid.Panel',
    alias: 'widget.orderGrid',
    title: 'Orders',
    store: { type: 'orders' },

    columns: [
        { text: 'ID', dataIndex: 'id', width: 80 },
        { text: 'Customer', dataIndex: 'customer', flex: 1 },
        { text: 'Total', dataIndex: 'total', width: 120, align: 'right',
          renderer: function (value) { return Ext.util.Format.currency(value, '₹', 2); } },
        { text: 'Created', dataIndex: 'created', width: 160,
          renderer: Ext.util.Format.dateRenderer('d M Y') },
        { xtype: 'actioncolumn', width: 60, items: [{ iconCls: 'x-fa fa-eye', handler: 'onView' }] },
    ],

    plugins: [{ ptype: 'rowediting', clicksToEdit: 2 }],
    selModel: { selType: 'checkboxmodel', mode: 'MULTI' },
    bufferedRenderer: true,             // 100,000 rows, a few hundred in the DOM

    bbar: { xtype: 'pagingtoolbar', displayInfo: true },
});

// the grid asks the store, the store asks the proxy: no data logic in the view''',
      'lang': 'js',
     },
     {
      'name': 'MVVM: ViewModel, formulas and binds',
      'body': "Ext's MVVM is two objects per view. The ViewModel holds data, child stores and formulas: values derived from other values, recomputed when their inputs change. The ViewController holds the event handlers and a reference to the view, with lookup to reach components by reference instead of by id. A bind connects a component config to a ViewModel value, and the binding is live in both directions when the config is declared twoWayBindable, which is how a text field and a model stay in step. The failure modes are predictable. A bind to a path that does not exist is silent: you get undefined, not an error. A formula that writes to a value it also reads creates a loop, which shows up as a stack overflow or a UI that flickers. And two stores with the same storeId in different ViewModels collide, so the grid shows another screen's data. The discipline that keeps it manageable is one ViewModel per screen, ids namespaced per screen, and business rules in the ViewModel or the server rather than in a renderer.",
      'code': '''Ext.define('BackOffice.view.order.ViewModel', {
    extend: 'Ext.app.ViewModel',
    alias: 'viewmodel.order',

    data: { selected: null, currency: 'INR' },
    stores: { orders: { type: 'orders', autoLoad: true } },

    formulas: {
        canEdit: function (get) { return !!get('selected') && !get('selected.locked'); },
        totalLabel: {
            bind: { bindTo: '{selected.total}', deep: true },
            get: function (total) { return total ? Ext.util.Format.currency(total, '₹', 2) : '-'; },
            set: function (value) { /* parse and write back if two way */ },
        },
    },
});

Ext.define('BackOffice.view.order.Panel', {
    extend: 'Ext.panel.Panel',
    viewModel: 'order',
    controller: 'order',
    items: [{
        xtype: 'orderGrid',
        bind: { store: '{orders}', title: 'Orders ({orders.count})' },
        listeners: { selectionchange: 'onSelectionChange' },
    }, {
        xtype: 'button', text: 'Edit', bind: { disabled: '{!canEdit}' },
    }],
});''',
      'lang': 'js',
     },
     {
      'name': 'Theming and Sencha Cmd builds',
      'body': 'An Ext app is built, not served. Sencha Cmd reads app.json, walks the class dependencies, compiles the Sass theme, and produces a production bundle with only the framework classes you use plus a cache manifest. The difference is large: a development page that loads ext-all.js pulls several megabytes, while a production build of the same app is typically a few hundred kilobytes to about a megabyte of JavaScript. Theming is Sass variables: base colour, font family, panel and grid variables, and per component mixins, compiled from a theme package rather than overridden with ad hoc CSS. That matters because Ext components generate their own DOM structure, so a CSS override aimed at a class name is likely to break on the next version. The build is also the thing that catches missing requires, since the dependency walk needs to find every class statically. When a production build breaks and development works, the cause is nearly always a class loaded dynamically at runtime, a missing requires entry, or a toolkit mismatch in app.json.',
      'code': '''# app.json decides the toolkit and the theme
{
  "name": "BackOffice",
  "toolkit": "classic",
  "theme": "theme-backoffice",
  "requires": ["font-awesome"],
  "builds": { "classic": { "toolkit": "classic" }, "modern": { "toolkit": "modern" } }
}

# generate a theme package and edit its variables, do not override CSS
sencha generate theme theme-backoffice
# theme-backoffice/sass/var/Component.scss
#   $base-color: #1f4e79;
#   $font-family: 'Inter', helvetica, arial, sans-serif;

sencha app build production        # minified bundle plus cache manifest
sencha app build testing           # readable output for debugging
sencha app watch                   # development server, incremental rebuild

# what the build catches that the dev server hides
# [ERR] Failed to resolve dependency Ext.grid.feature.Grouping for class MyApp.view.Orders''',
      'lang': 'bash',
     },
     {
      'name': 'Classic vs modern, and living with an upgrade',
      'body': 'Version 6 split the framework in two. Classic keeps the desktop component set: border layouts, the full grid, tree panels, desktop form controls. Modern replaces much of that with touch first components: lists instead of grids in many places, a different layout set, a different navigation model. A universal app puts models, stores and non visual logic in app/ and the views in classic/src and modern/src, and the build produces one bundle per toolkit. That is the right structure for a product that ships a desktop back office and a tablet app from one codebase, and the wrong structure for a team that only has desktop users, where the extra folder and the toolkit conditional configs are pure overhead. Upgrades are the other half of the job. Ext JS 4 to 6 changed the class system, the theming and the build; 6 to 7 changed the modern toolkit most. The reliable upgrade path is a version by version move with the test suite running at each step, not a jump, and the first task is always to inventory custom overrides of framework classes, because those are what break silently.',
      'code': r'''universal-app/
  app/                 shared models, stores, view models, non visual logic
  classic/src/view/    desktop views (Ext.grid.Panel, border layout)
  modern/src/view/     touch views (Ext.dataview.List, different layouts)
  classic/sass/        classic theme overrides
  modern/sass/
  app.json             "builds": { "classic": {...}, "modern": {...} }

// shared logic lives once, in app/
Ext.define('BackOffice.store.Orders', { extend: 'Ext.data.Store', model: 'BackOffice.model.Order' });

// per toolkit, the view differs, the data does not
// classic: Ext.grid.Panel with columns and a paging toolbar
// modern:  Ext.dataview.List with an itemTpl and infinite scrolling

// before any upgrade, find every framework override
// grep -rn "Ext.override\|override:" app/ classic/src/ modern/src/''',
      'lang': 'bash',
     },
     {
      'name': 'Routing: hash URLs for a single-page Ext app',
      'body': 'Ext JS routing maps the URL hash to a method, so a single-page app can have bookmarkable state and a working back button. In Ext JS 7 the `routes` config lives on a ViewController: the key is a token pattern, `:id` captures a segment, `*` is a wildcard, and the value is the method that receives the captures. A `defaultToken` handles an empty hash, and a `before` block names methods that run first and can veto the navigation by returning false, which is where an auth check belongs. Two mechanics worth knowing. The router matches the hash with `Ext.util.History`, so the hash is the state: setting `window.location.hash` navigates, and a route that changes a filter should write the hash rather than only changing the store. And a route handler runs on every navigation to that token, including the back button, so it must be idempotent: rebuilding a view each time is fine, pushing another history entry is not.',
      'code': '''// Ext JS 7: routes on a ViewController
Ext.define('MyApp.view.orders.OrdersController', {
    extend: 'Ext.app.ViewController',
    alias: 'controller.orders',

    // the hash is the state: #/orders, #/orders/42
    routes: {
        'orders': 'onList',
        'orders/:id': 'onDetail',
        'orders/:id/edit': 'onEdit'
    },

    // what an empty hash resolves to
    defaultToken: 'orders',

    // a route handler runs on every navigation, including the back button,
    // so it must be safe to run twice
    onList: function () {
        var vm = this.getViewModel();
        vm.set('selectedId', null);
        this.lookup('detailPanel').hide();
    },

    onDetail: function (id) {
        var vm = this.getViewModel();
        vm.set('selectedId', parseInt(id, 10));
        this.lookup('detailPanel').show();
    },

    onEdit: function (id) {
        this.onDetail(id);
        this.lookup('editWindow').show();
    }
});

// navigating is writing the hash, not calling the method
Ext.util.History.add('orders/42');

// a guard runs before the handler and can veto by returning false
Ext.define('MyApp.view.admin.AdminController', {
    extend: 'Ext.app.ViewController',
    alias: 'controller.admin',
    routes: {
        'admin': { before: 'ensureAdmin', action: 'onAdmin' }
    },
    ensureAdmin: function () {
        if (!MyApp.currentUser.isAdmin) {
            Ext.Msg.alert('Not allowed', 'You do not have access to that page.');
            return false;         // the navigation is cancelled
        }
    },
    onAdmin: function () { /* render the admin view */ }
});''',
      'lang': 'js',
     },
     {
      'name': 'Localisation: locale files, formatters and the build',
      'body': "Ext JS localisation has two layers and they are configured in different places. The framework layer is a locale override file shipped with the SDK, `ext-lang-<locale>.js` under the classic or modern build's locale directory, which translates framework strings, date formats and number separators; you include it in the build with Sencha Cmd's `--locale` flag, and `app.json` declares the locales the app supports so a build produces one bundle per locale. The application layer is your own strings, which the framework does not manage at all: you put them in a per-locale overrides class or a resource bundle, and read them through one accessor so a missing key is a visible failure rather than an undefined in the middle of a label. The traps are date and number formatting, which follow the locale file rather than your own format string, and pluralisation, which no formatter gives you, so it needs a small function per language. Right-to-left locales also need the `rtl` build, which is a separate output rather than a runtime flip.",
      'code': '''// the framework layer: a locale file and the build that selects it
//
// app.json
// {
//   "locales": ["en", "fr", "ar"],
//   "production": { "compressor": { "compressionLevel": "high" } }
// }
//
//   sencha app build production --locale fr
//   sencha app build production --locale ar --enable-rtl
//
// classic/locale/overrides/fr/ext-lang-fr.js is loaded by that build and
// replaces Ext.Date month and day names, Ext.util.Format separators and the
// framework's own strings.

// the application layer: one accessor, one bundle per locale
Ext.define('MyApp.i18n.Bundle', {
    singleton: true,

    strings: {
        en: { save: 'Save', cancel: 'Cancel', items: '{0} items' },
        fr: { save: 'Enregistrer', cancel: 'Annuler', items: '{0} articles' }
    },

    get: function (key) {
        var locale = Ext.manifest.locale || 'en',
            table = this.strings[locale] || this.strings.en,
            value = table[key];
        // a missing key should be visible, not an undefined in a label
        return value === undefined ? '[' + key + ']' : value;
    },

    format: function (key) {
        var args = Ext.Array.slice(arguments, 1);
        return Ext.String.format.apply(Ext.String, [this.get(key)].concat(args));
    }
});

// dates and numbers follow the locale file, not your format string
Ext.Date.format(new Date(), 'F j, Y');        // "January 5, 2026" or "5 janvier 2026"
Ext.util.Format.number(1234.5, '0,000.00');   // separators come from the locale

// pluralisation is yours: no formatter does it
Ext.define('MyApp.i18n.plural', {
    singleton: true,
    items: function (n) {
        var locale = Ext.manifest.locale || 'en';
        if (locale === 'fr') return n > 1 ? n + ' articles' : n + ' article';
        return n === 1 ? '1 item' : n + ' items';
    }
});''',
      'lang': 'js',
     },
     {
      'name': 'Memory management and destroy: what a component owns',
      'body': "Ext JS components hold DOM, listeners, stores and child components, and none of that is garbage collected until `destroy()` runs. The framework handles the common cases: a component added to a container is destroyed with the container, a controller's `control` listeners are cleaned up when the controller is destroyed, and a store created through a view model is destroyed with the view model. The leaks come from the cases it does not cover. A component you created with `Ext.create` and never added to a container has no owner, so it lives until you destroy it. A store you created yourself and handed to a grid stays alive with its listeners and its data. A listener on a global event bus, `Ext.GlobalEvents` or a singleton, keeps its scope alive, so it must be removed. `mon` and `mun` exist for exactly this: `mon` records what to unbind later, `mun` unbinds it, and `destroy` calls `mun` for you. When you override `destroy`, call the parent at the end.",
      'code': '''Ext.define('MyApp.view.orders.OrderPanel', {
    extend: 'Ext.panel.Panel',
    xtype: 'orderpanel',

    initComponent: function () {
        // a store this view owns: it must die with the view
        this.store = Ext.create('Ext.data.Store', {
            model: 'MyApp.model.Order',
            autoDestroy: true
        });

        // a global listener would keep this component alive forever;
        // mon records it so mun (called by destroy) can remove it
        this.mon(Ext.GlobalEvents, 'ordersync', this.onOrderSync, this);

        this.callParent(arguments);
    },

    onOrderSync: function (orderId) {
        if (this.store.getById(orderId)) {
            this.store.load();
        }
    },

    destroy: function () {
        // components created but never added to a container have no owner
        Ext.destroy(this.previewWindow, this.exportMenu);

        // the parent destroy runs mun() for everything mon() recorded,
        // removes the DOM and destroys child items
        this.callParent(arguments);
    }
});

// the leak that shows up in a profiler as rising component counts:
//   var win = Ext.create('MyApp.view.Preview');   // never added, never destroyed
// fix it by giving it an owner, or by destroying it in the caller's cleanup:
//   Ext.destroy(win);

// and for a set of references in one call
Ext.destroyMembers(this, 'previewWindow', 'exportMenu');''',
      'lang': 'js',
     },
     {
      'name': 'Performance and deferred render: fewer layouts, less DOM',
      'body': 'Ext JS performance work is mostly about two things: how many layouts run, and how much DOM exists. Every `add`, `show` and size change can trigger a layout, and a layout pass walks the tree, so creating twenty components one at a time causes twenty passes. `Ext.suspendLayouts()` and `Ext.resumeLayouts(true)` batch them into one, and `Ext.batchLayouts(fn)` does the same for a block. DOM volume is the other half: a grid with 50,000 rows cannot render 50,000 row elements, so `bufferedRenderer: true` renders a window of rows and recycles them as you scroll, which is what makes a large grid usable. Deferred rendering is the older cousin: a tab panel that has not been activated should not render its contents, which `deferredRender: true` gives you on a card layout. And a hidden component still occupies memory, so for a rarely used heavy view, create it on first use and destroy it on close rather than keeping it hidden.',
      'code': '''// batch a build-up into a single layout pass
Ext.suspendLayouts();
try {
    Ext.Array.each(rows, function (row) {
        panel.add({ xtype: 'orderrow', viewModel: { data: row } });
    });
} finally {
    // true = run one layout for everything queued
    Ext.resumeLayouts(true);
}

// the same thing as a block
Ext.batchLayouts(function () {
    panel.add([{ xtype: 'orderrow' }, { xtype: 'orderrow' }]);
    panel.setTitle('Orders');
});

// a big grid: render a window of rows and recycle them
Ext.create('Ext.grid.Panel', {
    renderTo: Ext.getBody(),
    store: largeStore,
    bufferedRenderer: true,        // required for large stores in Ext 5+
    columns: [
        { text: 'Order', dataIndex: 'id', width: 120 },
        { text: 'Customer', dataIndex: 'customer', flex: 1 }
    ],
    height: 600
});

// a card layout that does not render inactive tabs until they are shown
Ext.create('Ext.tab.Panel', {
    renderTo: Ext.getBody(),
    deferredRender: true,
    items: [
        { title: 'Summary', html: 'cheap' },
        { title: 'Report', items: [{ xtype: 'heavyreport' }] }
    ]
});

// a heavy window that is rarely opened: create on first use, destroy on close
var reportWindow = null;
function openReport() {
    if (!reportWindow) {
        reportWindow = Ext.create('MyApp.view.ReportWindow', {
            listeners: { close: function () { Ext.destroy(this); } }
        });
    }
    reportWindow.show();
}''',
      'lang': 'js',
     },
     {
      'name': 'XSS and template safety: encoding is opt-in',
      'body': "Ext JS renders text through templates and through `html` configs, and in both places encoding is a decision you make rather than one the framework makes for you. An XTemplate inserts `{name}` as-is, so a customer name containing a script tag becomes markup; the fix is the `htmlEncode` formatter, `{name:htmlEncode}`, applied to every value that came from a user or a server. The `html` config on a component is the same hole with a shorter name, so `html: user.bio` is unsafe and `html: Ext.util.Format.htmlEncode(user.bio)` is not. The safe paths are the ones that set a property instead of markup: a form field's `value`, a grid column's `renderer` returning encoded text, `Ext.String.htmlEncode`. Two more places people miss: a `tpl` inside a tooltip or a bound view model string, and a URL in an `href` where a `javascript:` scheme is still executable, so encode the value and validate the scheme. Store data is not trusted just because it came through a model.",
      'code': r'''// unsafe: a customer name containing markup becomes markup
var unsafe = new Ext.XTemplate('<div class="name">{name}</div>');

// safe: encode every value that came from a user or a server
var safe = new Ext.XTemplate('<div class="name">{name:htmlEncode}</div>');

var data = { name: '<img src=x onerror="alert(1)">' };
unsafe.apply(data);   // injects an img element with a handler
safe.apply(data);     // renders the text, as text

// a grid renderer must encode too, because it returns HTML
Ext.create('Ext.grid.Panel', {
    columns: [{
        text: 'Customer',
        dataIndex: 'customer',
        flex: 1,
        renderer: function (value) {
            return Ext.String.htmlEncode(value);
        }
    }]
});

// the html config is the same hole with a shorter name
var panel = Ext.create('Ext.panel.Panel', {
    html: Ext.util.Format.htmlEncode(order.notes)   // never order.notes raw
});

// a link: encode the value AND check the scheme, or javascript: still runs
function safeLink(url) {
    var encoded = Ext.String.htmlEncode(url || '');
    return /^https?:\/\//i.test(url || '') ? encoded : '#';
}

// the safe paths set a property rather than markup: a field's value, a
// renderer's encoded return, and Ext.String.htmlEncode at the boundary.''',
      'lang': 'js',
     },
    ],
    'worked': [
     {
      'title': 'The grid that rendered with no rows',
      'problem': 'A new orders screen shows the column headers and an empty body. The network tab shows a 200 response with 240 rows in it. Nothing appears in the console.',
      'steps': [
       {
        'text': 'Read the raw response first, before touching the store. The shape of the JSON decides the reader config, and this one nests the rows: {"data": [...], "total": 240}.',
        'code': '''// the response, copied from the network tab
{ "data": [ { "id": 1, "customer": "A", "total": 1200 }, ... ], "total": 240 }

// the store as written
proxy: { type: 'ajax', url: '/api/orders', reader: { type: 'json' } }
// rootProperty defaults to 'data' in modern versions but older code assumed
// the root was the array itself, and this store was copied from such a file''',
       },
       {
        'text': 'Set the reader explicitly. Being explicit costs two lines and survives a copy into an app on a different framework version.',
        'code': '''reader: {
    type: 'json',
    rootProperty: 'data',
    totalProperty: 'total',
}''',
       },
       {
        'text': 'Confirm the store itself received the rows, separate from the grid. If the store count is 240 and the grid is still empty, the problem is the columns, not the data.',
        'code': '''// in the console, with the grid's store
grid.getStore().getCount();          // 240 means the reader is right
grid.getStore().getAt(0).get('customer');
grid.getColumns().map(c => c.dataIndex);  // do the dataIndex values match the fields?''',
       },
       {
        'text': 'Add the guard that makes this class of bug visible next time: log a warning when a load succeeds but returns nothing, so an empty grid is never silent again.',
        'code': '''listeners: {
    load: function (store, records, ok) {
        if (ok && records.length === 0) {
            Ext.log.warn('Orders load returned zero records; check rootProperty');
        }
    },
}''',
       },
      ],
      'final': 'The reader was missing rootProperty, inherited from a file written against a version where the default differed. Two config lines and a load warning later, the grid fills. The lesson generalised: when a grid is empty, check the store count before the grid, and check the response before the store.',
     },
     {
      'title': 'The panel that had zero height',
      'problem': 'A grid added inside an existing panel is invisible. The DOM contains the grid element, its height is 0px, and no error appears anywhere. The same grid renders correctly on another screen.',
      'steps': [
       {
        'text': 'Check the parent chain for a layout. Ext sizes components through layouts, so a plain panel with items and no layout gives its children no box.',
        'code': '''// the broken structure
{ xtype: 'panel', title: 'Orders', items: [{ xtype: 'orderGrid' }] }
// the panel's default layout does not stretch a single child to fill it''',
       },
       {
        'text': "Fix the immediate parent with layout fit, which gives the single child the parent's size, and make sure every ancestor up to the viewport also has a layout that passes a size down.",
        'code': "{ xtype: 'panel', title: 'Orders', layout: 'fit', items: [{ xtype: 'orderGrid' }] }",
       },
       {
        'text': 'If the component was added after render, run the layout explicitly. Adding through the container API does this for you; poking at the DOM does not.',
        'code': '''panel.add({ xtype: 'orderGrid', flex: 1 });
panel.updateLayout();          // needed when the add bypassed the container API''',
       },
       {
        'text': 'Verify by reading the computed size rather than by eyeballing the screen, so the same check works on a headless test run.',
        'code': '''var g = panel.down('orderGrid');
g.getHeight();                 // > 0 means a layout gave it a box
g.getEl().getHeight();
Ext.getBody().getSize();       // if the body is 0 tall, the problem is above this panel''',
       },
      ],
      'final': "One layout config on the parent. The general rule for Ext: a component that exists but shows nothing is usually a sizing problem in its ancestors, and the fastest diagnosis is to walk up from the component logging each container's layout and height.",
     },
     {
      'title': 'The page that shipped four megabytes of JavaScript',
      'problem': 'An internal app takes nine seconds to become interactive on the office network and much longer over VPN. The network tab shows ext-all.js and a theme CSS file of several megabytes, uncompressed.',
      'steps': [
       {
        'text': 'Confirm that the deployed page is a development build. A production build replaces the ext-all script tag with a generated bundle and a cache manifest; if ext-all.js is in the network tab, nobody ran the build.',
        'code': '''# in the built index.html, a production app has this shape
<script src="build/production/BackOffice/app.js"></script>
# not this
<script src="ext/build/ext-all.js"></script>''',
       },
       {
        'text': 'Run the production build and compare the byte counts. The dependency walk is what strips unused framework classes.',
        'code': '''sencha app build production
du -sh build/production/BackOffice/
# before: ext-all.js plus the whole framework, several MB
# after:  app.js bundle in the hundreds of KB, theme CSS compiled and minified''',
       },
       {
        'text': 'Turn on gzip or brotli at the server. Ext bundles compress well because they are repetitive JavaScript, and this is a config change rather than a code change.',
        'code': '''# nginx
gzip on;
gzip_types application/javascript text/css;
# a 900 KB bundle typically lands near 250 KB over the wire''',
       },
       {
        'text': 'Set a size budget in the build so the next person notices. A check in CI that fails when the bundle grows past a threshold keeps the problem from coming back.',
        'code': '''# in CI, after the build
size=$(stat -c%s build/production/BackOffice/app.js)
[ "$size" -lt 1500000 ] || { echo "bundle grew to $size bytes"; exit 1; }''',
       },
      ],
      'final': 'The app had been deployed from a developer machine for two years. The production build cut the payload by roughly four fifths and the time to interactive with it. In Ext, if ext-all.js is on the wire in production, the build never ran.',
     },
     {
      'title': 'The form that saved twice',
      'problem': 'Saving an order sometimes creates two rows on the server. It happens when the user edits a field and clicks save quickly, and only in production, never in local testing where the API is instant.',
      'steps': [
       {
        'text': 'Look for more than one save path. This screen had autoSync on the store and a save handler that also called sync, so a keystroke could trigger a request and the button another.',
        'code': '''// the cause
Ext.define('BackOffice.store.Orders', { extend: 'Ext.data.Store', autoSync: true });
// and in the controller
onSave: function () { this.getView().lookup('grid').getStore().sync(); }''',
       },
       {
        'text': 'Pick one path. For a form with an explicit save button, drop autoSync and sync from the handler only, which also gives you a place to disable the button while the request is in flight.',
        'code': '''onSave: function (btn) {
    var store = this.getView().lookup('grid').getStore();
    if (this.saving) { return; }
    this.saving = true;
    btn.setDisabled(true);
    store.sync({
        success: function () { this.saving = false; btn.setDisabled(false); },
        failure: function () { this.saving = false; btn.setDisabled(false); },
        scope: this,
    });
}''',
       },
       {
        'text': 'Make the server side idempotent anyway. A client guard reduces the window; a request id makes a duplicate harmless, which is the part that survives a second browser tab.',
        'code': '''// send a client generated key per save attempt, and let the server ignore a repeat
proxy: { type: 'ajax', url: '/api/orders', extraParams: { requestId: Ext.id() } }
// server: if a row with this requestId exists, return it instead of inserting''',
       },
       {
        'text': 'Prove it with a slow network profile rather than a fast one, because that is the condition that exposed it.',
        'code': '''// chrome devtools: network throttling, slow 3G, then double click save
// before the fix: two POSTs, two rows
// after: one POST, one row, button disabled during the request''',
       },
      ],
      'final': 'Two save paths collapsed into one, a button guard, and an idempotency key on the server. The double submit was a client bug that only a server side guard makes safe, which is the pattern worth remembering for every Ext form that writes.',
     },
    ],
    'mistakes': [
     {
      'title': 'Using Ext.getCmp and global component ids',
      'wrong': '''// ids are global and collide across screens
items: [{ xtype: 'textfield', id: 'customerName' }]
// later, from anywhere
Ext.getCmp('customerName').setValue('A');''',
      'right': '''// a reference, resolved through the view or the controller
items: [{ xtype: 'textfield', reference: 'customerName' }]
// in the ViewController
this.lookup('customerName').setValue('A');''',
      'why': 'Ids live in one global registry. Two instances of the same screen, which happens the moment a tab or a window opens twice, fight over the id and one of them gets the wrong component or none. Lookup scopes the search to the view, so each instance resolves its own. The failure is quiet until the second instance exists, which is why it survives testing and breaks in production.',
     },
     {
      'title': 'Relying on synchronous loading instead of requires',
      'wrong': '''Ext.define('BackOffice.view.OrderGrid', {
    extend: 'Ext.grid.Panel',
    // no requires: the loader fetches classes one by one at runtime
});''',
      'right': '''Ext.define('BackOffice.view.OrderGrid', {
    extend: 'Ext.grid.Panel',
    requires: ['BackOffice.store.Orders', 'BackOffice.model.Order'],
});''',
      'why': 'In development the loader fetches missing classes synchronously, one request each, and logs a warning nobody reads. In production the build cannot see a class that is only referenced at runtime, so it is not in the bundle and the app fails on the screen nobody opened during testing. Requires is what makes the dependency visible to the build.',
     },
     {
      'title': 'Creating the store in the view and binding one in the ViewModel',
      'wrong': '''Ext.define('BackOffice.view.OrderPanel', {
    extend: 'Ext.panel.Panel',
    viewModel: 'order',                                  // stores: { orders: {...} }
    items: [{ xtype: 'orderGrid', store: Ext.create('BackOffice.store.Orders') }],
});''',
      'right': '''Ext.define('BackOffice.view.OrderPanel', {
    extend: 'Ext.panel.Panel',
    viewModel: 'order',
    items: [{ xtype: 'orderGrid', bind: { store: '{orders}' } }],
});''',
      'why': 'Two stores exist, one in the ViewModel and one created by the view. The grid shows the second, filters update the first, and the screen looks like it ignores its own filter. The store count is double on the server too. One owner per store, and the binding is the only link.',
     },
     {
      'title': 'Putting business logic in renderers and component methods',
      'wrong': '''columns: [{
    text: 'Status', dataIndex: 'status',
    renderer: function (v, meta, rec) {
        if (rec.get('total') > 100000 && v === 'pending') {
            api.escalate(rec.getId());      // a render call now writes to the server
        }
        return v;
    },
}]''',
      'right': '''// the renderer formats, nothing else
renderer: function (v) { return Ext.String.capitalize(v); }
// the rule lives in the ViewModel formula or the server, the action in a controller
onSelectionChange: function (_, selected) { this.applyEscalationRule(selected[0]); }''',
      'why': 'A renderer runs every time a row is painted, including on scroll with the buffered renderer, and its return value is HTML. Side effects there fire many times per second and are impossible to reason about. Logic in the controller or the server runs once per intent, which is the only place a write belongs.',
     },
     {
      'title': 'Overriding framework CSS instead of the theme',
      'wrong': '''/* a new stylesheet loaded after the theme */
.x-grid-cell-inner { padding: 2px 4px !important; }
.x-panel-header { background: #1f4e79 !important; }''',
      'right': '''// theme-backoffice/sass/var/grid/column/Column.scss
$grid-cell-inner-padding: 2px 4px;

// theme-backoffice/sass/var/panel/Panel.scss
$panel-header-background-color: #1f4e79;''',
      'why': 'Ext generates DOM structure and class names from its own templates, and a version upgrade can rename or restructure them. Important flagged overrides then apply to the wrong element or stop applying, and the visual regression appears in a place unrelated to the change. Theme variables are compiled by Sencha Cmd against the version you actually run, so they follow the upgrade.',
     },
    ],
    'interview': [
     {
      'q': 'How does a component get its size in Ext JS?',
      'a': "Through its container's layout, not through CSS. The container's layout measures its children and sets their size and position, which is why a grid inside a panel with no layout renders at zero height. fit gives the single child the container's size, vbox and hbox distribute with flex, border uses regions, and card shows one child at a time. Layout runs at render and on resize, and adding a component later needs the container API or an explicit updateLayout on the parent.",
     },
     {
      'q': 'What does a config property generate, and why does that matter?',
      'a': 'A property in config generates a getter, a setter, and optional apply and update hooks: apply transforms or validates the value before it is stored, update runs after. That is how components react to changes instead of being told to, and it is the mechanism behind binding and much of the framework. Writing to the private property directly skips the hooks, so the component never learns the value changed.',
     },
     {
      'q': 'A grid is empty but the API returns rows. Where do you look?',
      'a': "The store first, then the columns. Check the response shape against the reader's rootProperty and totalProperty, then check store.getCount to see whether the store got records at all. If the count is right, the problem is on the grid side: a dataIndex that does not match a model field, a hidden column set, or a layout that gave the grid no height.",
     },
     {
      'q': 'When would you use bufferedRenderer instead of paging?',
      'a': 'Buffering when the user needs to scroll a long list continuously and the server can send a large chunk, because the renderer keeps only a few hundred rows in the DOM and recycles them. Paging when the server can page cheaply and the user expects page boundaries, or when the data changes often enough that a stable scroll position is misleading. The metric in both cases is rows in the DOM, not rows in the store.',
     },
     {
      'q': 'Explain the difference between a ViewModel and a ViewController.',
      'a': 'The ViewModel holds state: data, child stores, and formulas derived from them, with bindings connecting that state to component configs. The ViewController holds behaviour: event handlers and lookups against the view. Keeping them apart means the state can be tested and bound without event code, and the handlers do not need to know how the values are stored.',
     },
     {
      'q': 'What does Sencha Cmd actually do?',
      'a': 'It reads app.json, walks the class dependencies statically, compiles the Sass theme, and emits a production bundle containing only the framework classes used, plus a cache manifest and minified CSS. It is also the tool that surfaces missing requires, because the dependency walk needs every class to be findable. A deployment that still loads ext-all.js is a development build.',
     },
     {
      'q': 'How do the classic and modern toolkits differ, and when do you build universal?',
      'a': 'Classic keeps the desktop component set: border layouts, the full grid, tree panels. Modern is touch first: lists, a different layout set, a different navigation model. A universal app shares models, stores and non visual logic in app/ and keeps views in classic/src and modern/src, producing one bundle per toolkit. Build universal when you genuinely ship both desktop and tablet from one codebase; otherwise the extra structure is overhead.',
     },
     {
      'q': 'What breaks in a production build that works in development?',
      'a': 'Almost always a class that only exists at runtime: a name built from a string, a class not listed in requires, or a toolkit conditional that resolves differently in the build. Development loads missing classes synchronously and hides the problem; the build cannot see them. The second common cause is a runtime path in app.json that points at a different toolkit than the one being built.',
     },
     {
      'q': 'How do you theme an Ext application without fighting the framework?',
      'a': 'Through a theme package built with Sencha Cmd: set Sass variables for base colour, fonts, and per component variables, and use the provided mixins for structural changes. Do not override generated class names with important flagged CSS, because Ext owns that DOM and can restructure it between versions. The compiled theme also keeps the variables consistent across components, which hand written CSS does not.',
     },
     {
      'q': 'What is your approach to upgrading an Ext JS application a major version?',
      'a': 'Inventory first: framework overrides, custom themes, and any code that reaches into private properties, because those break silently. Then move one version at a time with tests running at each step, rebuild the theme with the new version rather than carrying the old compiled CSS, and re-check the toolkits if the app is universal. A jump across two majors turns every one of those problems into a single debugging session with no way to bisect.',
     },
     {
      'q': 'How does routing work in an Ext JS 7 app, and what must a route handler be?',
      'a': 'The routes config on a ViewController maps hash tokens to methods, with :id captures, a defaultToken for an empty hash and a before block for guards that can veto by returning false. The hash is the state, so navigation writes Ext.util.History. A handler runs on every navigation including back, so it must be idempotent and must not push another history entry.',
     },
     {
      'q': 'Where do framework strings and your own strings get localised?',
      'a': "Framework strings come from the shipped ext-lang-<locale>.js override, selected by Sencha Cmd's --locale flag with the locales declared in app.json. Your own strings are yours to manage: a bundle per locale behind one accessor so a missing key is visible. Dates and numbers follow the locale file, pluralisation does not exist, and RTL is a separate --enable-rtl build.",
     },
     {
      'q': 'Name three ways an Ext JS app leaks memory.',
      'a': 'A component created with Ext.create and never added to a container, so nothing owns it. A store created by hand and handed to a grid, which stays alive with its listeners. A listener on a global bus such as Ext.GlobalEvents, which keeps its scope alive. mon and mun exist for the last one, and destroy calls mun for you.',
     },
     {
      'q': 'A grid with 50,000 rows is slow. What do you change?',
      'a': 'Turn on bufferedRenderer so only a window of rows exists in the DOM and rows are recycled while scrolling, and batch any build-up with suspendLayouts/resumeLayouts or batchLayouts so you get one layout pass instead of one per add. For rarely used heavy views, create on first use and destroy on close rather than keeping them hidden.',
     },
     {
      'q': 'Is {name} in an Ext.XTemplate safe against XSS?',
      'a': 'No. An XTemplate inserts the value as-is, so you need {name:htmlEncode}, and the html config is the same hole. Encode every value from a user or a server, use renderers that encode, and for a link validate the scheme as well as encoding, because a javascript: URL still executes.',
     },
    ],
    'practice': [
     {
      'task': "Build a CRUD screen: a model, an ajax store with paging, a grid with cell editing, and a form that saves through the store. Then break the reader's rootProperty on purpose, confirm the grid goes empty, and add a load listener that warns.",
      'good': 'The grid shows 50 of 240 rows with a paging toolbar, edits mark the record dirty, sync sends one request per save, and commitChanges clears the flags. With rootProperty removed the grid empties and the warning fires, so the failure is visible instead of silent.',
     },
     {
      'task': 'Build a dashboard with one ViewModel: a selected customer, a child store filtered by that selection, a formula computing a total, and three components bound to it. Open the screen twice in tabs and confirm each instance keeps its own selection.',
      'good': "Selecting a customer in one tab filters that tab's store and updates its total, and the other tab is untouched. Nothing uses a global id, the store is bound rather than created in the view, and the formula recomputes without a loop.",
     },
     {
      'task': 'Generate a theme, change the base colour and grid cell padding through Sass variables, run a production build, and record the bundle size before and after. Then load the page with the development build and compare.',
      'good': 'The production bundle is a fraction of the development payload, the theme change appears without any important flagged CSS, and a CI size check fails if the bundle grows past the budget. The before and after numbers are written down, which is the part that makes the exercise worth anything.',
     },
    ],
    'next': [
     [
      'Chart.js',
      'chartjs',
     ],
     [
      'Squarespace',
      'squarespace',
     ],
     [
      'Wix',
      'wix',
     ],
    ],
}
