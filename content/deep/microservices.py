# -*- coding: utf-8 -*-
"""Deep page: microservices."""
PAGE = {'title': 'Microservices',
 'standfirst': 'Microservices is an organisational idea wearing an architecture costume. You split a system into '
               'services that deploy independently, and you pay for it in network calls, data consistency and '
               'operations. The trade is worth it at a certain size and ruinous below it.',
 'what': {'plain': 'A microservice is a small application with its own deployment, its own data store and a clear '
                   'responsibility, which other services reach over the network. Instead of one process with many '
                   'modules, you run many processes that talk over HTTP, gRPC or a message broker. Each can be '
                   'written in a different language, scaled separately and deployed without touching the others. In '
                   'exchange, every call can fail or be slow, no single transaction spans two services, and you now '
                   'operate a fleet of processes with versioning, discovery, monitoring and deployment pipelines for '
                   'each. Most teams meet the definition long before they meet the costs, which is why the split so '
                   'often arrives as a surprise: the first quarter feels like clean interfaces and the second feels '
                   'like pager duty.',
          'picture': 'A checkout request that used to be one function call is now six network calls. Under load one '
                     'of them slows down, the caller retries, the retries multiply, and a service that was merely '
                     'slow becomes the reason the whole site is down. Nobody designed that outcome; each retry '
                     'looked reasonable on its own, and the system had no budget, no breaker and no timeout to stop '
                     'the multiplication.',
          'aside': 'The honest version: microservices solve a people problem, many teams shipping without stepping '
                   'on each other. If you have one team, a modular monolith is almost always the better engineering '
                   'choice. If you have many teams and a release queue that is longer than a sprint, services are '
                   'worth the cost. If you have one team and a clear domain, they are an expensive way to feel '
                   'modern.'},
 'why': {'problem': 'A large system with one deployment has one queue. Every team waits for the same release, a '
                    'change in one area risks everything else, and scaling means scaling the whole thing even when '
                    'only one part is hot. Services break that coupling: each team owns a deployable, a data store '
                    'and an on call rotation, and the blast radius of a bad change is one service. The queue is the '
                    'symptom and the real cost is risk: every change, however small, rides in the same release as '
                    "everyone else's changes, so the blast radius of a typo is the whole product.",
         'before': 'Before services, the answer was a monolith with modules and a shared database, which works well '
                   'until the team count passes the point where everyone needs to coordinate every release. The '
                   'service split is a response to that coordination cost, which is why the pattern spread from '
                   'organisations with hundreds of engineers and then got copied by teams of five. It works, and it '
                   'keeps working until the coordination overhead of every release exceeds the overhead of the '
                   'network, which is later than advocates claim and earlier than sceptics admit.',
         'aside': 'The failure mode to name: a distributed monolith. All the network complexity of services, none of '
                  'the independence, because everything still deploys together and shares a database. It is the most '
                  'common outcome of an unplanned split, and the cheapest way to spot it is to ask how many services '
                  'one release window contains.'},
 'concepts': [{'name': 'What a service is, and the four costs you take on',
               'body': 'A service is a deployable unit with a boundary: it owns its data, exposes an interface and '
                       'can be replaced without its callers knowing. That is the definition worth holding on to, '
                       'because it is about independence rather than size. Four costs come with it. The network '
                       'replaces function calls, so every interaction can be slow, fail, or succeed without the '
                       'caller learning that it did. Data stops being transactional across boundaries, so '
                       'consistency becomes a design problem rather than a database feature. Operations multiply: '
                       'more deployments, more logs, more dashboards, more on call. And versioning becomes '
                       'continuous, because two services that talk to each other are almost never on the same '
                       'version. A team that adopts services without budgeting for those four is adopting the parts '
                       'they can see and discovering the parts they cannot. Practical test: if you cannot name what '
                       'breaks when this service is down, you have not yet decided what it is for.',
               'code': '# the boundary in practice: a service owns its data and its schema\n'
                       'orders-service/\n'
                       '  api/            # the contract it publishes\n'
                       '  migrations/     # its own database schema\n'
                       '  src/            # its own code and deploy pipeline\n'
                       '\n'
                       '# what the caller sees: an interface, not a table\n'
                       'GET  /orders/{id}\n'
                       'POST /orders\n'
                       'GET  /orders?customer_id=42\n'
                       '\n'
                       '# what the caller must never see\n'
                       '# the orders database, its tables, or its migrations\n'
                       "# a join across two services' tables\n"
                       '\n'
                       '# the four costs, written down before you split\n'
                       '# network failure, no cross service transaction, more operations, versioning',
               'lang': 'bash'},
              {'name': 'Where to draw the boundary',
               'body': 'The boundary should follow a business capability and a change cadence, not a technical '
                       'layer. Orders, payments, inventory and notifications are capabilities; controllers, services '
                       'and repositories are layers, and splitting by layer produces services that must change '
                       'together for every feature, which is the distributed monolith. Two tests are worth applying '
                       'to a candidate boundary. The data test: can this service own its tables outright, with '
                       'nobody else reading them? If two services need the same table, the boundary is in the wrong '
                       'place. The change test: do the things inside the boundary change together and for the same '
                       'reasons, and does the interface change rarely? A boundary that needs a coordinated release '
                       'every sprint is not a boundary. Write the interface down before the code, because the '
                       'interface is the only part other teams are allowed to depend on, and it is the part that '
                       'costs money to change later.',
               'code': '# good boundaries: capability, owned data, slow changing interface\n'
                       'orders        owns orders, order_lines\n'
                       'payments      owns payments, refunds\n'
                       'inventory     owns stock_levels, reservations\n'
                       'notifications owns templates, delivery_log\n'
                       '\n'
                       '# bad boundaries: layers, shared data, chatty interfaces\n'
                       'order-controller-service   -> must change with every feature\n'
                       'database-service           -> a distributed database, not a service\n'
                       'utils-service              -> everything depends on it, so it deploys with everything\n'
                       '\n'
                       '# the test before splitting\n'
                       '# 1. can it own its tables with no outside readers?\n'
                       '# 2. does its interface change less often than its internals?',
               'lang': 'bash'},
              {'name': 'Communication: synchronous, asynchronous, and what a contract means',
               'body': 'There are two shapes of call. Synchronous, over HTTP or gRPC, is easy to reason about: the '
                       "caller waits and gets an answer or an error, which means the caller's availability now "
                       "includes the callee's. Asynchronous, over a broker, decouples the two in time: the publisher "
                       'writes a message and moves on, and the consumer processes it when it can, which means the '
                       'system can absorb a spike and also means a failure arrives later and out of order. The '
                       'choice is per interaction, not per system. Reads that a user is waiting for are usually '
                       'synchronous; side effects that can happen after the response, an email, a stock update, an '
                       'analytics event, are usually events. Either way the contract is the interface: the fields, '
                       'their types, which are required, and what a client may rely on. Writing it down and '
                       'versioning it is what makes independent deploys possible. A contract that lives only in a '
                       'client library is not a contract, it is a shared release, and the first consumer on a '
                       'different language will prove it.',
               'code': "# synchronous: the caller waits, and inherits the callee's availability\n"
                       "resp = requests.get(f'{ORDERS_URL}/orders/{oid}', timeout=2.0)\n"
                       'resp.raise_for_status()\n'
                       'order = resp.json()\n'
                       '\n'
                       '# asynchronous: publish and move on\n'
                       "broker.publish('order.created', {\n"
                       "    'order_id': order['id'],\n"
                       "    'customer_id': order['customer_id'],\n"
                       "    'total': order['total'],\n"
                       "    'occurred_at': order['created_at'],\n"
                       '})\n'
                       '\n'
                       '# the contract, versioned with the service that owns it\n'
                       '# OrderCreated v1: order_id, customer_id, total, occurred_at\n'
                       '# adding a field is compatible; renaming or removing one is not',
               'lang': 'py'},
              {'name': 'Data: one owner per table, and consistency you design',
               'body': 'The hardest part of services is data, because the database was doing something you now have '
                       'to do yourself. Each service owns its tables and nobody else reads them, which means a '
                       'report that used to be a join is now a call or a copy. Cross service consistency becomes a '
                       'saga: a sequence of local transactions with compensating actions, where a failure halfway '
                       'means undoing what was done rather than rolling back. The dual write problem is the other '
                       'trap: writing to your database and publishing an event are two operations that can fail '
                       'independently, so a crash between them leaves the two out of step. The outbox pattern fixes '
                       'it by writing the event into the same transaction as the data and having a separate process '
                       'publish from that table, which makes the write and the intent atomic. Everything the '
                       'consumer does with an event has to be safe to do twice, because at least once delivery is '
                       'the only promise a broker can honestly make.',
               'code': '# dual write: the two can disagree\n'
                       "db.execute('INSERT INTO orders (id, total) VALUES (%s, %s)', (oid, total))\n"
                       "broker.publish('order.created', {'id': oid})   # crash here: order exists, event lost\n"
                       '\n'
                       '# outbox: one transaction, then publish from the table\n'
                       'with db.transaction():\n'
                       "    db.execute('INSERT INTO orders (id, total) VALUES (%s, %s)', (oid, total))\n"
                       "    db.execute('INSERT INTO outbox (topic, payload) VALUES (%s, %s)',\n"
                       "               ('order.created', json.dumps(payload)))\n"
                       '\n'
                       '# a separate publisher drains the outbox and marks rows sent\n'
                       "for row in db.query('SELECT * FROM outbox WHERE sent_at IS NULL ORDER BY id LIMIT 100'):\n"
                       '    broker.publish(row.topic, row.payload)\n'
                       "    db.execute('UPDATE outbox SET sent_at = now() WHERE id = %s', (row.id,))",
               'lang': 'py'},
              {'name': 'Deployment, discovery and the gateway',
               'body': 'Each service is built into an image and deployed on its own schedule, which is the whole '
                       'point and also the whole burden. In a cluster, services find each other by name through the '
                       "platform's DNS or a registry rather than by hard coded addresses, and a gateway or ingress "
                       'sits at the edge to route external traffic, terminate TLS and apply rate limits. Two rules '
                       'keep this manageable. Nothing calls a service by an address that has to be configured by '
                       'hand, because the first scaling event breaks it. And the deploy pipeline is per service, '
                       'with its own tests, its own migration step and its own rollback, because a pipeline that '
                       'deploys everything at once reintroduces the coupling the split was meant to remove. A shared '
                       'library of common code is fine until it forces a coordinated release, at which point it has '
                       'become a distributed monolith with extra steps. Configuration belongs in the platform, not '
                       'in the image, so the same artifact can run in staging and production without a rebuild.',
               'code': '# a service in a cluster: found by name, scaled on its own\n'
                       'apiVersion: apps/v1\n'
                       'kind: Deployment\n'
                       'metadata:\n'
                       '  name: orders\n'
                       'spec:\n'
                       '  replicas: 3\n'
                       '  template:\n'
                       '    spec:\n'
                       '      containers:\n'
                       '        - name: orders\n'
                       '          image: registry/orders:1.42.0\n'
                       '          env:\n'
                       '            - name: PAYMENTS_URL\n'
                       '              value: http://payments.default.svc.cluster.local\n'
                       '\n'
                       '# the edge: one gateway, many services behind it\n'
                       '# /orders/*    -> orders\n'
                       '# /payments/*  -> payments\n'
                       '# rate limits, TLS and auth applied here, once\n'
                       '\n'
                       '# per service pipeline: build, test, migrate, deploy, roll back\n'
                       '# never a single pipeline that releases four services together',
               'lang': 'yaml'},
              {'name': 'Observability: logs, metrics and one trace across services',
               'body': 'In a monolith a stack trace tells you what happened. Across services it does not, because '
                       'the work is spread over several processes and the failure may be three calls away. Three '
                       'things make a distributed system debuggable. Structured logs with a correlation id that is '
                       'generated at the edge and passed through every call, so one request can be reassembled from '
                       'many services. Metrics per service for the four signals that matter: request rate, error '
                       'rate, duration and saturation, which is what an alert should be built on. And distributed '
                       'tracing, which records the span of each call with its parent, so a slow request shows the '
                       'exact hop that took the time. Without the correlation id, the other two are much harder to '
                       'use, which is why it belongs in the first version of the first service rather than in a '
                       'later hardening sprint. Alert on symptoms users feel, not on every metric that moves, or the '
                       'on call rotation learns to ignore the pager.',
               'code': '# the correlation id starts at the edge and travels with every call\n'
                       "request_id = request.headers.get('x-request-id') or str(uuid4())\n"
                       '\n'
                       "log.info('order fetched', extra={\n"
                       "    'request_id': request_id, 'service': 'orders', 'order_id': oid,\n"
                       '})\n'
                       '\n'
                       "resp = requests.get(f'{PAYMENTS_URL}/payments/{pid}',\n"
                       "                    headers={'x-request-id': request_id}, timeout=2.0)\n"
                       '\n'
                       '# the four golden signals, per service\n'
                       '# rate, errors, duration, saturation\n'
                       '# alert on symptoms the user feels, not on every counter that moves\n'
                       '\n'
                       '# a trace shows the hop that took the time\n'
                       '# checkout 820ms -> orders 40ms -> payments 760ms -> bank 740ms',
               'lang': 'py'},
              {'name': 'Failure: timeouts, retries, circuit breakers and backpressure',
               'body': 'In a distributed system something is always failing, and the design question is what happens '
                       'next. A timeout is the first defence: without one, a slow dependency holds your threads '
                       'until you run out of them. A retry helps with a transient failure and makes things worse '
                       'when the dependency is overloaded, so retries need a limit, exponential backoff with jitter, '
                       'and idempotency on the receiving end, or they turn a blip into an outage. A circuit breaker '
                       'stops calling a dependency that is failing, which gives it room to recover and gives your '
                       'users a fast error instead of a slow one. Bulkheads isolate resources so one slow dependency '
                       'cannot consume every thread. And backpressure, refusing work when you are saturated, is '
                       'kinder than accepting it and timing out later. The pattern behind all of them is the same: '
                       'fail fast, fail small, and never amplify. Budget the retries across the whole call chain '
                       'rather than per hop, or three services each retrying three times become twenty seven '
                       'attempts at the bottom.',
               'code': '# a timeout, a bounded retry, and idempotency on the receiving side\n'
                       'for attempt in range(3):\n'
                       '    try:\n'
                       "        resp = requests.post(f'{PAYMENTS_URL}/charges', json=payload,\n"
                       "                             headers={'Idempotency-Key': key},\n"
                       '                             timeout=2.0)\n'
                       '        resp.raise_for_status()\n'
                       '        break\n'
                       '    except (requests.Timeout, requests.HTTPError) as exc:\n'
                       '        if attempt == 2:\n'
                       '            raise\n'
                       '        time.sleep((2 ** attempt) * 0.1 + random.uniform(0, 0.1))\n'
                       '\n'
                       '# the breaker: stop calling a dependency that is down\n'
                       '# closed -> open after N failures -> half open after a cooldown\n'
                       'breaker.call(charge, payload)\n'
                       '\n'
                       '# backpressure: refuse early rather than queue forever\n'
                       'if queue.depth() > MAX_DEPTH:\n'
                       "    return Response(status=429, headers={'Retry-After': '2'})",
               'lang': 'py'},
              {'name': 'The migration path, and the honest alternative',
               'body': 'Nobody sensible starts with fifteen services. The path that works is to keep the monolith '
                       'and extract one capability at a time, starting with the one that has the clearest boundary '
                       'and the most independent change cadence. That is the strangler fig: a facade routes some '
                       'traffic to the new service and the rest to the old code, and the old code shrinks as '
                       'capabilities move out. The prerequisite is a modular monolith, a single deployment with '
                       'strict internal boundaries and no cross module table access, because a ball of mud cannot be '
                       'split cleanly. And for many teams the honest answer is to stop there: one deployment, clear '
                       'modules, a shared database with schemas per module, and a rule that modules talk through '
                       'interfaces. That gives most of the design benefit of services with none of the operational '
                       'cost, and it can be split later if the team count demands it. Decide the split by team count '
                       'and release friction, not by ambition, and revisit the decision when either changes.',
               'code': '# the strangler fig: route by capability, move one at a time\n'
                       'def handle(path, request):\n'
                       "    if path.startswith('/orders'):\n"
                       "        return proxy('http://orders', request)      # extracted\n"
                       '    return monolith.handle(path, request)            # everything else\n'
                       '\n'
                       '# the prerequisite: a modular monolith with enforced boundaries\n'
                       '# modules: orders, payments, inventory, notifications\n'
                       '# rules: no cross module table access, interfaces only, one deployment\n'
                       '\n'
                       '# the honest default for a small team\n'
                       '# one deployable, clear modules, schemas per module, no service mesh\n'
                       '# split when the coordination cost of one release exceeds the cost of the network',
               'lang': 'py'},
              {'name': 'Eventual consistency, and what the user sees in the meantime',
               'body': 'Once two services own two tables, a write that spans them is consistent in one of them '
                       'first, and the window between is a product decision rather than a technical detail. The '
                       'patterns are well worn: a saga coordinates local transactions with compensations, an outbox '
                       'makes the event reliable, and an idempotent consumer makes the replay safe. What decides the '
                       'design is the read. If a user can see the order before the payment service has seen it, the '
                       'UI needs a pending state, and the API needs a way to answer from the write model while the '
                       'read model catches up. Read-your-writes is the specific guarantee people forget: a customer '
                       'who just placed an order must see it, so either the read goes to the owner of the write or '
                       'the write returns enough state to render the next screen. Eventual consistency is not a '
                       'licence for a confusing interface; it is a schedule you have to design the interface around.',
               'lang': 'python',
               'code': 'def place_order(cmd):\n'
                       '    with db.transaction():\n'
                       '        order = db.insert("orders", cmd)                  # local commit\n'
                       '        db.insert("outbox", {"type": "order.created", "id": order.id, "payload": cmd})\n'
                       '        # the outbox row commits with the order: no lost event, no phantom event\n'
                       '    return order\n'
                       '\n'
                       'def read_order(order_id, customer_id, just_wrote=False):\n'
                       '    if just_wrote:\n'
                       '        return write_model.get(order_id)                  # read your own write\n'
                       '    return read_model.get(order_id) or write_model.get(order_id)\n'
                       '\n'
                       '# the order shows as "pending payment" until payment.succeeded arrives,\n'
                       '# which is the state the customer sees rather than a spinner or an error'},
              {'name': 'Centralised logging: one query across every service',
               'body': 'In a monolith you grep one file. Across ten services you need the logs in one place, with a '
                       'correlation id that ties a request to every service it touched, and a schema that makes the '
                       'fields searchable rather than buried in a message string. The correlation id is generated at '
                       'the edge, passed in a header and put in every log line and every event, which is the same id '
                       'a trace uses. Log JSON, not prose, so a field can be filtered and a dashboard can count it. '
                       'Two rules keep the bill sane: log at the boundary and at the decision, not every function '
                       'call, and sample the high volume path while keeping every error. The test of a logging setup '
                       'is a support question: given an order id and a time, can one query show what happened across '
                       'services without ssh to a host?',
               'lang': 'python',
               'code': 'import json, logging, uuid\n'
                       '\n'
                       'log = logging.getLogger("orders")\n'
                       '\n'
                       'def handler(event, context):\n'
                       '    request_id = event["headers"].get("x-request-id") or str(uuid.uuid4())\n'
                       '    log.info(json.dumps({\n'
                       '        "msg": "order.create.start",\n'
                       '        "request_id": request_id,\n'
                       '        "customer_id": event["body"]["customer_id"],\n'
                       '        "service": "orders",\n'
                       '    }))\n'
                       '    order = place_order(event["body"])\n'
                       '    log.info(json.dumps({\n'
                       '        "msg": "order.create.done",\n'
                       '        "request_id": request_id,\n'
                       '        "order_id": order.id,\n'
                       '        "service": "orders",\n'
                       '    }))\n'
                       '    return {"statusCode": 201, "headers": {"x-request-id": request_id}}\n'
                       '\n'
                       '# one query in the log store, after the fact:\n'
                       '#   request_id:"8f14e45f" | sort by @timestamp\n'
                       '# shows the edge, orders, payments and fulfilment lines for one request'},
              {'name': 'Health checks: liveness, readiness and the dependency trap',
               'body': 'Two checks, two questions, two different consequences. Liveness asks whether the process '
                       'should be restarted, so it must not check a dependency: a database blip that fails liveness '
                       'restarts every instance at once, which turns a slow dependency into an outage. Readiness '
                       'asks whether this instance should receive traffic, so it may check what it needs to serve, '
                       'and failing it removes the instance from the load balancer without killing it. A startup '
                       'probe covers the case where the first minute is slow and a liveness probe would otherwise '
                       'kill a process that is still booting. The other half is the shutdown: on SIGTERM, fail '
                       'readiness first, wait for the load balancer to notice, drain in-flight requests, then exit, '
                       'or a rolling deploy drops requests that were in flight on the instance it just removed.',
               'lang': 'yaml',
               'code': 'containers:\n'
                       '  - name: orders\n'
                       '    image: registry.example.com/orders:1.4.0\n'
                       '    ports: [{ containerPort: 8080 }]\n'
                       '    startupProbe:                 # give a slow boot a chance\n'
                       '      httpGet: { path: /healthz, port: 8080 }\n'
                       '      failureThreshold: 30\n'
                       '      periodSeconds: 2\n'
                       '    livenessProbe:                # restart only if the process is stuck\n'
                       '      httpGet: { path: /healthz, port: 8080 }\n'
                       '      periodSeconds: 10\n'
                       '      failureThreshold: 3\n'
                       '    readinessProbe:               # traffic only when it can serve\n'
                       '      httpGet: { path: /ready, port: 8080 }\n'
                       '      periodSeconds: 5\n'
                       '      failureThreshold: 2\n'
                       '    lifecycle:\n'
                       '      preStop:\n'
                       '        exec: { command: ["sh", "-c", "sleep 5"] }   # let the LB notice first'},
              {'name': 'Security between services: identity, mTLS and authorisation',
               'body': 'Inside a network boundary, a service that trusts every caller is a service that any '
                       'compromised pod can call. The first step is identity per workload rather than per network: a '
                       'service account or a SPIFFE identity, a short lived certificate, and mTLS so the caller '
                       'proves who it is rather than where it is. The second step is authorisation at the callee, '
                       'because authentication alone only says who called, not whether they may. That is a policy '
                       'per endpoint, such as orders may create a payment and reporting may only read it, and it '
                       'belongs in the service rather than in a network rule, because a network rule cannot tell two '
                       'callers apart once they are inside. Secrets follow the same logic: a token fetched at '
                       'startup with an expiry and rotated, not a password in an environment variable that lives as '
                       'long as the deployment.',
               'lang': 'python',
               'code': 'from functools import wraps\n'
                       '\n'
                       'ALLOWED = {\n'
                       '    "payments.create": {"orders"},\n'
                       '    "payments.read": {"orders", "reporting", "support"},\n'
                       '}\n'
                       '\n'
                       'def require(capability):\n'
                       '    def decorator(fn):\n'
                       '        @wraps(fn)\n'
                       '        def wrapper(request, *args, **kwargs):\n'
                       '            caller = request.peer_identity()          # from the mTLS certificate\n'
                       '            if caller.service not in ALLOWED.get(capability, set()):\n'
                       '                raise PermissionError(f"{caller.service} may not {capability}")\n'
                       '            return fn(request, *args, **kwargs)\n'
                       '        return wrapper\n'
                       '    return decorator\n'
                       '\n'
                       '@require("payments.create")\n'
                       'def create_payment(request):\n'
                       '    return payments.create(request.json)\n'
                       '\n'
                       '# the certificate is short lived and rotated by the platform, so a stolen\n'
                       '# credential expires; the network rule alone would not distinguish the callers'},
              {'name': 'Contracts and consumer driven testing',
               'body': 'A service API is a contract with consumers you may not know about, and the failure mode is a '
                       'producer that ships a compatible-looking change and breaks a consumer in another repository '
                       'that its tests never ran. Consumer driven contract testing flips the direction: each '
                       'consumer publishes the requests it makes and the responses it relies on, the provider runs '
                       'those contracts in its own pipeline, and a change that would break a consumer fails before '
                       'the deploy. It is cheaper than an end to end environment per team and it tests the thing '
                       'that actually breaks, which is the shape of the payload rather than the behaviour inside '
                       'either service. The discipline is to keep the contracts small, to version them with the '
                       "code, and to treat a consumer's unused field as not part of the contract, so the producer is "
                       'free to remove what nobody reads.',
               'lang': 'python',
               'code': '# consumer side: the shape this service depends on, published as a contract\n'
                       'CONTRACT = {\n'
                       '    "consumer": "fulfilment",\n'
                       '    "provider": "orders",\n'
                       '    "request": {"method": "GET", "path": "/orders/ord_42"},\n'
                       '    "response": {\n'
                       '        "status": 200,\n'
                       '        "body": {\n'
                       '            "id": "ord_42",\n'
                       '            "status": "paid",           # the only fields fulfilment reads\n'
                       '            "lines": [{"sku": "TEA-01", "qty": 2}],\n'
                       '        },\n'
                       '    },\n'
                       '}\n'
                       '\n'
                       '# provider side: replay every published contract against the real service\n'
                       'def test_contracts():\n'
                       '    for contract in load_contracts("orders"):\n'
                       '        resp = client.request(contract["request"]["method"], contract["request"]["path"])\n'
                       '        assert resp.status_code == contract["response"]["status"]\n'
                       '        assert matches(resp.json(), contract["response"]["body"])\n'
                       '\n'
                       '# a producer that renames status fails here, in its own pipeline, before deploy'},
              {'name': 'Monorepo or polyrepo: the decision that follows the boundary',
               'body': 'A monorepo keeps every service in one repository with one build graph and one review '
                       'process; a polyrepo gives each service its own repository, its own pipeline and its own '
                       'owners. The trade is coupling against autonomy. A monorepo makes a change across three '
                       'services a single atomic commit that cannot be half merged, which is exactly what a shared '
                       'contract change needs, and it costs you a build system that understands which projects '
                       'changed. A polyrepo makes a service independent to change and to release, and it costs you '
                       'version skew, duplicated tooling and a contract change that arrives as three pull requests '
                       'in three queues. The honest answer is that the repository layout follows the team topology: '
                       'if one team owns five services and changes them together, a monorepo is cheaper; if five '
                       'teams own five services, a polyrepo matches the ownership.',
               'lang': 'bash',
               'code': '# a monorepo needs a build graph that knows what changed\n'
                       '# turbo.json (or nx.json, or bazel): one pipeline, per project caching\n'
                       '# {\n'
                       '#   "pipeline": {\n'
                       '#     "build": { "dependsOn": ["^build"], "outputs": ["dist/**"] },\n'
                       '#     "test": { "dependsOn": ["build"], "outputs": [] }\n'
                       '#   }\n'
                       '# }\n'
                       '\n'
                       '# only build and test the projects affected by this diff\n'
                       "npx turbo run test --filter='...[origin/main]'\n"
                       '\n'
                       '# a polyrepo needs the version in the contract instead\n'
                       '# fulfilment/go.mod:  require github.com/org/orders-client v1.4.2\n'
                       '# and a compatibility promise the provider actually tests'},
              {'name': 'Team ownership, Conway, and the boundary that keeps moving',
               'body': 'A service boundary that does not match a team boundary produces a service with two owners '
                       'and no owner, and the interface becomes a negotiation rather than a design. Conway observed '
                       'that a system mirrors the communication structure of the organisation, which is why the '
                       'useful question about a proposed split is who will be on call for it. A service should have '
                       'one team that can change it end to end, including its schema, its deploy and its alerts, '
                       'because a boundary that requires a meeting to change is a boundary in the wrong place. That '
                       'is also the argument against splitting by technical layer: a front end team, a business '
                       'logic team and a database team produce three services per feature and a release that needs '
                       'all three. The boundary moves as the organisation moves, and a split that made sense with '
                       'four teams stops making sense with twelve, which is why the migration is a continuous '
                       'activity rather than a project.',
               'lang': 'text',
               'code': '# the ownership question, asked before the split\n'
                       '# 1. who is on call for this service at 2am?\n'
                       '# 2. can that team change the schema, the deploy and the alert without asking?\n'
                       '# 3. does a feature change cross this boundary in one commit or three?\n'
                       '#\n'
                       '# a split with no single owner for the data and the deploy:\n'
                       '#   orders-api      owned by "backend"\n'
                       '#   orders-db       owned by "dba"\n'
                       '#   orders-events   owned by "platform"\n'
                       '# -> every feature is a three team release, which is a distributed monolith\n'
                       '#\n'
                       '# a split that matches a team:\n'
                       '#   orders          owned by "orders", schema, deploy, alerts and on call'}],
 'worked': [{'title': 'The retry storm that took the platform down',
             'problem': 'A payments dependency slows down for ninety seconds. The whole site goes down for eleven '
                        'minutes and the payment provider reports a traffic spike far above normal.',
             'steps': [{'text': 'Look at the request volume, not the error rate. Each caller was retrying three '
                                'times, and each of those calls fanned out to more callers, so a slow dependency '
                                'received a multiple of normal traffic.',
                        'code': '# what the graph showed\n'
                                '# provider latency: 120ms -> 4s\n'
                                '# our request rate to the provider: 1x -> 9x\n'
                                '# our error rate: near 100 percent'},
                       {'text': 'Add a timeout so slow calls fail rather than holding threads, and bound the retries '
                                'with backoff and jitter so callers do not synchronise.',
                        'code': 'for attempt in range(3):\n'
                                '    try:\n'
                                '        return call(timeout=1.5)\n'
                                '    except Timeout:\n'
                                '        if attempt == 2: raise\n'
                                '        time.sleep((2 ** attempt) * 0.2 + random.uniform(0, 0.2))'},
                       {'text': 'Add a circuit breaker so a failing dependency is not called at all for a cooldown, '
                                'and make the caller degrade rather than queue.',
                        'code': '# open after 20 failures in 10s, half open after 30s\n'
                                'breaker = CircuitBreaker(fail_max=20, reset_timeout=30)\n'
                                'if breaker.is_open:\n'
                                '    return queued_for_retry(payload)     # a real alternative, not an error page'},
                       {'text': 'Make the receiving side idempotent, so the retries that do get through cannot '
                                'charge twice.',
                        'code': '# client sends a key per logical charge; the server ignores a repeat\n'
                                "headers={'Idempotency-Key': f'order-{order_id}-charge'}"}],
             'final': 'Unbounded retries turned a slow dependency into an outage. Timeouts, jittered backoff, a '
                      'breaker and idempotency are the four pieces, and each one is cheap before the incident and '
                      'expensive after it. The order matters too: a timeout without a breaker still lets every '
                      'caller hammer the dependency, and a breaker without idempotency turns retries into '
                      'duplicates.'},
            {'title': 'The order that existed but was never paid',
             'problem': 'A customer is charged but the order stays in pending, or the order is created and the '
                        'charge never happens. It happens rarely, always under load, and never reproduces locally.',
             'steps': [{'text': 'Find the two writes. The handler wrote to its own database and then published an '
                                'event, and a crash or a timeout between them left the two out of step in one '
                                'direction or the other.',
                        'code': "db.execute('INSERT INTO orders (id, total) VALUES (%s, %s)', (oid, total))\n"
                                "broker.publish('order.created', payload)    # not atomic with the insert"},
                       {'text': 'Replace the dual write with an outbox: the event is written in the same transaction '
                                'as the data, so either both exist or neither does.',
                        'code': 'with db.transaction():\n'
                                "    db.execute('INSERT INTO orders (id, total) VALUES (%s, %s)', (oid, total))\n"
                                "    db.execute('INSERT INTO outbox (topic, payload) VALUES (%s, %s)',\n"
                                "               ('order.created', json.dumps(payload)))"},
                       {'text': 'Publish from the outbox in a separate process, with at least once delivery, and '
                                'make the consumer idempotent because a duplicate is now expected.',
                        'code': '# publisher: read unsent rows, publish, mark sent\n'
                                '# consumer: dedupe on event_id before applying the effect\n'
                                "if seen(event['id']):\n"
                                '    return\n'
                                'apply(event)'},
                       {'text': 'Add a reconciliation check that compares orders without a payment after a delay, so '
                                'a gap is detected rather than reported by a customer.',
                        'code': "stale = db.query('''SELECT id FROM orders\n"
                                "                     WHERE status = 'pending' AND created_at < now() - interval '10 "
                                "minutes' ''')\n"
                                'alert_if(stale)'}],
             'final': 'Two writes that could fail independently, with no compensation. The outbox makes the write '
                      'and the intent atomic, at least once delivery plus an idempotent consumer makes duplicates '
                      'safe, and reconciliation catches what is left. Note the cost: reconciliation is not a failure '
                      'of the design, it is part of it, and a system without one is relying on luck it cannot '
                      'measure.'},
            {'title': 'The split that made checkout slower',
             'problem': 'A checkout page that took 200 milliseconds now takes 1.4 seconds. The code is the same '
                        'logic, distributed across four services, and each one looks fast in its own dashboard.',
             'steps': [{'text': 'Count the calls on the critical path. The page made eighteen sequential calls, '
                                'several of them to the same service for related data.',
                        'code': '# the trace\n'
                                '# page -> orders (1) -> order_lines (1)\n'
                                '#      -> inventory (5, one per line item)\n'
                                '#      -> pricing (5, one per line item)\n'
                                '#      -> shipping (6, one per option)'},
                       {'text': 'Replace the per item calls with batch endpoints, which is the network version of '
                                'fixing an N plus one query.',
                        'code': '# before: one call per line item\n'
                                'for line in lines: inventory.get(line.sku)\n'
                                '\n'
                                '# after: one call for the set\n'
                                'inventory.get_many([line.sku for line in lines])'},
                       {'text': 'Make independent calls concurrent rather than sequential, and put a budget on the '
                                'whole page rather than a timeout on each call.',
                        'code': 'results = await asyncio.gather(\n'
                                '    inventory.get_many(skus),\n'
                                '    pricing.quote(skus, customer_id),\n'
                                '    shipping.options(address),\n'
                                ')\n'
                                '# total budget 400ms: fail the page fast rather than slowly'},
                       {'text': 'Move what does not need to be in the response off the critical path, and cache what '
                                'rarely changes.',
                        'code': '# after the response: send the confirmation, update analytics, notify the '
                                'warehouse\n'
                                "broker.publish('checkout.completed', payload)\n"
                                '\n'
                                '# cache: pricing rules per customer tier, 5 minute TTL'}],
             'final': 'Eighteen sequential calls replaced by three batched ones plus a cache and an event. The '
                      'lesson is that the network turns an N plus one query into a latency problem, and the fix is '
                      'the same shape as the database one. The same reasoning applies to the client: a page that '
                      'fires four independent calls should wait on all four at once, not one after another, because '
                      'the slowest call sets the budget either way.'},
            {'title': 'The release that needed four services at once',
             'problem': 'Adding a field to an order requires deploying orders, payments, shipping and the front end '
                        'together. A deploy window is booked, one service fails to deploy, and the site is half '
                        'updated for twenty minutes.',
             'steps': [{'text': 'Look at what actually changed. The field was added to a shared library used by four '
                                'services, and each service read it positionally, so all four had to move together.',
                        'code': '# the coupling: one shared model, four deployables\n'
                                '# every consumer had to be on the same version at the same moment'},
                       {'text': 'Decouple the change into expand and contract: add the field in a backward '
                                'compatible way, let consumers adopt it, then remove the old shape in a later '
                                'release.',
                        'code': '# release 1: producers send both fields, consumers ignore the new one\n'
                                "{'total': 1200, 'total_cents': 120000}\n"
                                '\n'
                                '# release 2: consumers read total_cents when present\n'
                                '# release 3: producers stop sending total'},
                       {'text': 'Make the consumers tolerant: ignore unknown fields, treat new fields as optional, '
                                'and never break on an added enum value.',
                        'code': 'data = json.loads(body)\n'
                                "total = data.get('total_cents', int(data['total'] * 100))\n"
                                "status = data.get('status', 'unknown')      # an unknown value must not crash"},
                       {'text': 'Prove it with a compatibility test in CI: the previous version of each contract '
                                'must still validate against the new producer.',
                        'code': '# contract tests: old consumer schema against new producer output\n'
                                'assert validate(old_consumer_schema, new_producer_output)'}],
             'final': 'A shared model forced a lockstep release. Expand and contract, tolerant consumers and '
                      'contract tests turn one coordinated deploy into three independent ones, which is the entire '
                      'point of the split. The general shape is worth memorising, because every contract change in a '
                      'distributed system is either an expand and contract or an incident waiting for a busy release '
                      'window.'}],
 'mistakes': [{'title': 'Splitting by technical layer',
               'wrong': 'order-controller-service\n'
                        'order-service\n'
                        'order-repository-service\n'
                        '// every feature change touches all three, released together',
               'right': 'orders-service      # owns orders end to end: api, logic, data\n'
                        'payments-service    # owns payments end to end',
               'why': 'A boundary that follows layers produces services that must change together for every feature, '
                      'which is a monolith with network calls between its layers. The split has to follow a business '
                      'capability and a change cadence, so that a change lives in one service and its interface '
                      'stays stable.'},
              {'title': 'Sharing a database between services',
               'wrong': '# two services, one schema\n'
                        'SELECT o.id, p.status FROM orders o JOIN payments p ON p.order_id = o.id',
               'right': '# each service owns its tables; the join becomes a call or a copy\n'
                        'order = orders_api.get(oid)\n'
                        'payment = payments_api.for_order(oid)',
               'why': 'A shared table is a shared release: any schema change breaks the other service, and neither '
                      'can be deployed or scaled independently. The join that used to be free becomes a call or a '
                      'projected copy, which is the cost of the boundary, and if it is unacceptable then the '
                      'boundary is wrong.'},
              {'title': 'Retrying without a limit, backoff or idempotency',
               'wrong': 'for _ in range(5):\n    try: return call()\n    except Exception: continue',
               'right': 'for attempt in range(3):\n'
                        '    try: return call(timeout=1.5, idempotency_key=key)\n'
                        '    except Timeout:\n'
                        '        time.sleep((2 ** attempt) * 0.2 + random.uniform(0, 0.2))',
               'why': 'An unbounded retry against a struggling dependency multiplies traffic and turns a slow '
                      'service into an outage, and without idempotency it also duplicates the effect. Timeouts, a '
                      'small retry budget with jitter, a breaker and an idempotency key are the four pieces that '
                      'keep a failure local.'},
              {'title': 'Deploying the fleet together',
               'wrong': '# one pipeline, four services, one release\ndeploy orders payments shipping notifications',
               'right': '# per service pipeline, expand and contract for the contract change\n'
                        'deploy orders && deploy payments   # only what changed, independently',
               'why': 'A single pipeline for several services gives you the coordination cost of a monolith and the '
                      'failure modes of a distributed system. Independent deploys are the point of the split, and '
                      'they only work when contracts are backward compatible and consumers tolerate change.'},
              {'title': 'Shipping without a correlation id or a trace',
               'wrong': "log.error('payment failed')      # no request id, no order id, no trace",
               'right': "log.error('payment failed', extra={'request_id': rid, 'order_id': oid})",
               'why': "Without a correlation id, one user's request is scattered across several services' logs with "
                      'nothing tying it together, and an incident becomes archaeology. The id is cheap to add in the '
                      'first service and expensive to retrofit across fifteen.'},
              {'title': 'A liveness probe that checks the database',
               'wrong': 'livenessProbe hitting an endpoint that runs SELECT 1',
               'right': 'liveness on the process only, readiness on the dependencies',
               'why': 'A database blip fails liveness on every instance at once, so the platform restarts the whole '
                      'service and turns a slow dependency into an outage. You find it as a restart storm during a '
                      'database incident. Liveness answers "is this process stuck", and nothing else.'},
              {'title': 'Retries with no jitter and no budget',
               'wrong': 'three retries on every call, immediately, from every caller',
               'right': 'jittered backoff, a deadline for the whole request, and a circuit breaker',
               'why': 'Every caller retries at the same moment, so a dependency that is merely slow receives three '
                      'times the load and stops. You find it as a traffic graph that triples during an incident. '
                      'Retry at one layer only, with jitter, and stop when the deadline is gone.'},
              {'title': 'Reading a table from two services',
               'wrong': 'reporting reads the orders database directly because it is faster than an API',
               'right': 'the owner publishes data or an event, and reporting keeps its own copy',
               'why': 'The schema is now a public interface that nobody can change, and the two services are coupled '
                      'at the storage layer while looking independent. You find it when a migration needs a meeting '
                      'with a team that does not own the table. One owner per table, and everything else through a '
                      'contract.'},
              {'title': 'A synchronous chain that fails as a whole',
               'wrong': 'checkout calls inventory, pricing, payment and email in sequence, all required',
               'right': 'the critical path is synchronous and everything else is an event',
               'why': 'The availability of the chain is the product of its parts, so four services at 99.9 percent '
                      'make checkout 99.6 percent, and the slowest one sets the latency. You find it in the '
                      'availability arithmetic after the first bad week. Keep the write path short and move the rest '
                      'off it.'},
              {'title': 'Correlation ids that stop at the first service',
               'wrong': 'a request id generated per service, so logs cannot be joined',
               'right': 'one id at the edge, in a header, in every log line and every event',
               'why': 'Support has an order id and a time and no way to reconstruct the request, so every incident '
                      'starts with grep across hosts. You find it the first time you debug across two services. '
                      'Generate once, propagate everywhere, and log it as a field.'},
              {'title': 'Deploying a contract change without the consumers',
               'wrong': 'rename a response field and deploy, because the provider tests pass',
               'right': 'a published contract per consumer, replayed in the provider pipeline',
               'why': 'The consumer breaks in another repository whose tests never ran against the change, and the '
                      'failure lands in production. You find it as a 500 in a service you did not touch. Consumer '
                      'driven contracts catch it before the deploy.'},
              {'title': 'Splitting by technical layer',
               'wrong': 'a front end service, a logic service and a data service, so one feature is three releases',
               'right': 'boundaries along business capabilities with one owning team',
               'why': 'Every change crosses all three, the release needs all three, and the latency is the sum of '
                      'the hops, which is a monolith with network calls. You find it as a feature that takes a week '
                      'to ship. Split where a capability and a team both end.'},
              {'title': 'Assuming eventual consistency means the UI can be vague',
               'wrong': 'the order exists but the page shows nothing until a projection catches up',
               'right': 'a pending state, and read-your-writes for the customer who just wrote',
               'why': 'The user sees an empty list after a successful write and assumes it failed, so they retry and '
                      'create a duplicate. You find it in duplicate orders and support tickets. Return enough from '
                      'the write, or read from the write model for a moment.'},
              {'title': 'A shared library that every service upgrades together',
               'wrong': 'one internal framework, pinned to the same version, with breaking changes quarterly',
               'right': 'a thin library, versioned, with each service upgrading on its own schedule',
               'why': 'The coupling you removed from the runtime you reintroduced in the build, and a change now '
                      'needs twelve coordinated deploys. You find it in a release train. Keep the shared code small '
                      'and additive, and let services lag a version.'},
              {'title': 'Logging everything to be safe',
               'wrong': 'a log line per function call, on every request, at full volume',
               'right': 'log the boundary and the decision, keep errors, sample the rest',
               'why': 'The bill grows faster than the traffic and the useful line is buried in noise nobody can '
                      'query. You find it on the observability invoice. Log structured fields at the edges, and let '
                      'traces cover the inside of a request.'}],
 'interview': [{'q': 'What makes something a microservice, rather than just a small app?',
                'a': 'Independent deployability and data ownership: it can be deployed without coordinating with '
                     'other services, and it owns its data so nobody else reads its tables. Size is a consequence '
                     'rather than the definition. If two services must be released together, or share a database, '
                     'they are one service with network calls inside it.'},
               {'q': 'How do you decide where the boundaries go?',
                'a': 'By business capability and change cadence. Orders, payments, inventory and notifications are '
                     'capabilities; controllers and repositories are layers, and splitting by layer produces '
                     'services that change together. The tests are whether the service can own its tables outright, '
                     'and whether its interface changes less often than its internals.'},
               {'q': 'Synchronous or asynchronous communication?',
                'a': 'Per interaction. Reads a user is waiting for are synchronous, and the caller inherits the '
                     "callee's availability. Side effects that can happen after the response, an email, a stock "
                     'update, an analytics event, are events: the publisher moves on, and the system absorbs spikes '
                     'at the cost of later, possibly out of order, processing.'},
               {'q': 'How do you keep data consistent across services?',
                'a': 'You design it rather than relying on a transaction. A saga is a sequence of local transactions '
                     'with compensating actions for the steps already done. The dual write problem is handled with '
                     'an outbox: write the event in the same transaction as the data, publish from that table '
                     'separately, and make consumers idempotent because delivery is at least once.'},
               {'q': 'What is a distributed monolith and how do you recognise one?',
                'a': 'A system split into services that still has to be deployed together, or that shares a '
                     'database, or that has a shared library forcing coordinated releases. You recognise it by the '
                     'release process: if a change to one feature requires four deploys in one window, the split '
                     'bought nothing and added the network.'},
               {'q': 'What happens when a dependency slows down?',
                'a': 'Without protection, your threads fill with waiting calls and your service fails too, which is '
                     'a cascading failure. The defences are timeouts, bounded retries with backoff and jitter, a '
                     'circuit breaker to stop calling a failing dependency, bulkheads to isolate resources, and '
                     'backpressure to refuse work early rather than queue it.'},
               {'q': 'How do you debug a request that spans six services?',
                'a': 'A correlation id generated at the edge and passed through every call, structured logs that '
                     'carry it, and distributed tracing that records each span with its parent. The trace shows '
                     'which hop took the time and the id pulls the logs for that request out of every service. '
                     'Without the id, the other two are much harder to use.'},
               {'q': 'How do you change a contract without a coordinated release?',
                'a': 'Expand and contract: add the new field in a backward compatible way, have consumers adopt it '
                     'while tolerating the old shape, then remove the old field in a later release. Consumers ignore '
                     'unknown fields and treat new fields as optional, and a contract test in CI checks the previous '
                     'consumer schema against the new producer output.'},
               {'q': 'When would you tell a team not to use microservices?',
                'a': 'When one team owns the system, the domain boundaries are still moving, or there is no platform '
                     'capability to run and observe a fleet. A modular monolith gives most of the design benefit '
                     'with none of the operational cost, and it can be split later when the coordination cost of a '
                     'single release actually exceeds the cost of the network.'},
               {'q': 'What is the migration path from a monolith?',
                'a': 'Keep the monolith, enforce module boundaries inside it, then extract one capability at a time '
                     'behind a facade that routes some traffic to the new service, which is the strangler fig. Start '
                     'with the capability that has the clearest boundary and the most independent change cadence, '
                     'and accept that the monolith will keep the rest for a long time.'},
               {'q': 'How do you decide where a service boundary goes?',
                'a': 'Along a business capability and a change cadence, with one team that owns the data, the deploy '
                     'and the alerts. If a feature change has to cross the boundary in three pull requests, the '
                     'boundary is in the wrong place. Technical layers are the classic wrong split: they make every '
                     'feature a coordinated release.'},
               {'q': 'What does eventual consistency require from the product?',
                'a': 'A state the user can understand while the system catches up, and read-your-writes for the '
                     'person who just wrote. I design the pending state first, because a customer who sees an empty '
                     'list after a successful order retries and creates a duplicate. The consistency window is a '
                     'schedule the interface has to be built around.'},
               {'q': 'How do you make a write and its event atomic?',
                'a': 'An outbox. The row and the outbox entry commit in one local transaction, and a relay publishes '
                     'from the outbox and marks it sent, so a crash either loses both or keeps both. A direct '
                     'publish after the commit has a window where the order exists and the event does not, which is '
                     'the failure that shows up as an order nobody shipped.'},
               {'q': 'What is the difference between a liveness and a readiness probe?',
                'a': 'Liveness asks whether the process should be restarted, so it must not touch dependencies; '
                     'readiness asks whether this instance should take traffic, so it may. A liveness probe on the '
                     'database restarts every instance during a database blip, which turns a slow dependency into an '
                     'outage. A startup probe covers a slow boot.'},
               {'q': 'Why do retries make an outage worse?',
                'a': 'Because every caller retries at once, so a slow dependency receives a multiple of its normal '
                     'load and stops serving. The fixes are jitter, a deadline for the whole request so retries stop '
                     'when it is gone, retries at one layer only, and a circuit breaker that stops calling a failing '
                     'dependency. Retries are for transient failures, not for a dependency that is down.'},
               {'q': 'How do you debug a request that crossed five services?',
                'a': 'A correlation id generated at the edge, propagated in a header, and written as a field in '
                     'every log line and event, plus a trace that records the spans. Without it, support has an '
                     'order id and a time and no way to join the logs, so every incident starts with grep across '
                     'hosts. One id, everywhere, from the first service.'},
               {'q': 'What is consumer driven contract testing?',
                'a': 'Each consumer publishes the requests and response fields it depends on, and the provider '
                     'replays those contracts in its own pipeline, so a breaking change fails before the deploy '
                     'rather than in a consumer repository nobody was watching. It is cheaper than an environment '
                     'per team and it tests the thing that breaks, which is the payload shape.'},
               {'q': 'How do services authenticate each other?',
                'a': 'Per workload identity with short lived certificates and mTLS, so the callee knows which '
                     'service called rather than which network it came from, plus an authorisation check per '
                     'endpoint, because identity alone does not say whether the caller may do this. A network rule '
                     'cannot tell two callers apart once they are both inside the boundary.'},
               {'q': 'Monorepo or one repository per service?',
                'a': 'It follows the team topology. One team owning five services that change together is cheaper in '
                     'a monorepo, where a contract change is one atomic commit and the build graph only rebuilds '
                     'what changed. Five teams owning five services fit a polyrepo, at the cost of version skew and '
                     'a change that arrives as three pull requests in three queues.'},
               {'q': 'What is the availability of a chain of four services at 99.9 percent each?',
                'a': 'About 99.6 percent, because a synchronous chain multiplies the availabilities, and the slowest '
                     'service sets the latency. That arithmetic is the argument for keeping the critical write path '
                     'short and moving everything that can be asynchronous off it. A chain is also a chain of '
                     'timeouts, so the deadlines have to shrink as they go down.'},
               {'q': 'What does Conway law mean for a split?',
                'a': 'That the system will mirror the communication structure of the organisation, so a boundary '
                     'without a single owning team becomes a service with two owners and no owner. The practical '
                     'test is who is on call for it and whether that team can change the schema, the deploy and the '
                     'alerts without asking. If not, the boundary is in the wrong place.'},
               {'q': 'How much should services share as a library?',
                'a': 'As little as possible, versioned, additive and optional to upgrade. A shared framework that '
                     'every service pins to the same version reintroduces the coupling you removed at runtime, and a '
                     'breaking change becomes a coordinated release across every team. Clients generated from a '
                     'contract are fine; a common framework is a release train.'}],
 'practice': [{'task': 'Take a small monolith with three modules and write down the boundaries you would extract '
                       'first, with the data each would own and the interface it would publish. Do not write code '
                       'yet.',
               'good': 'Each proposed service owns its tables outright, its interface is small and stable, and you '
                       'can name the change that would force a coordinated release if you got it wrong.'},
              {'task': 'Build two services that talk over HTTP with a timeout, a bounded retry with jitter, an '
                       'idempotency key and a correlation id in the logs. Break one of them on purpose and observe '
                       'what the other does.',
               'good': 'The caller fails fast rather than hanging, a duplicate request does not duplicate the '
                       "effect, and one grep on the correlation id pulls the whole request out of both services' "
                       'logs.'},
              {'task': 'Implement the outbox pattern for one event: write the row in the same transaction as the '
                       'data, publish from a separate loop, and make the consumer deduplicate on the event id.',
               'good': 'Killing the process between the write and the publish loses nothing, a duplicate delivery '
                       'changes nothing, and a reconciliation query finds any order that never got its event.'}],
 'next': [['RAML', 'raml'], ['API design', 'api-design'], ['GraphQL', 'graphql']]}
