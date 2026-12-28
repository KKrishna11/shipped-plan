# -*- coding: utf-8 -*-
"""Deep page: RAML."""

from diagrams import chain, steps

PAGE = {
 "title": "RAML",
 "standfirst": "RAML is a YAML dialect for describing an HTTP API before anyone writes a handler: resources, methods, request and response bodies, and the shapes inside them. Its one real idea is reuse through traits and resource types, so a hundred endpoints can share paging, errors and auth without a hundred copies of the same text. The file is the contract and the tooling is what keeps it honest. Read it before you write the handler.",
 "what": {
  "plain": "A RAML file is a contract. You write down the base URL, the resources an API exposes, the methods on each one, the parameters and bodies they accept, and the shape of every response. The file is YAML with a few extensions, so it reads like a config file rather than code. Tools then generate documentation, a mock server that answers requests from your examples, client libraries and tests. The point is that the contract exists before the implementation and can be reviewed by people who do not read the code.",
  "picture": "Think of a printed menu with photographs: the dish, the price, what is in it. The kitchen can change how it cooks, but the menu is what the customer ordered from, and if the plate does not match the photograph that is a bug in one of them, not a matter of taste. A RAML file is that menu, and the mock server is the photograph, which is why the examples inside the file matter as much as the types.",
  "aside": "RAML 1.0 arrived in 2016 with types, libraries and fragments. The ecosystem then narrowed around MuleSoft, and OpenAPI took most of the rest. Learning RAML is worth it for the design habits, traits and resource types especially, even if the API you ship is described in OpenAPI. The page below is written so the file, the merge and the validation are all visible in one pass.",
 },
 "why": {
  "problem": "Without a written contract, the API lives in the heads of the people who built it and in whatever the client happened to code against. Every consumer discovers the shape by trying it, breaks when a field changes, and asks the same questions in chat. Two teams integrating with the same service write two different clients and two different sets of assumptions. The fix is mechanical once the mismatch is visible, which is why the check belongs in the pipeline rather than in a reviewer's memory. The cost shows up as integration tickets, each one a small negotiation about a field nobody wrote down.",
  "before": "Before specs, the answer was a wiki page and a Postman collection, which go stale in a week because nothing checks them. The step forward is to make the description machine readable: if a parser can read it, a mock can serve it, a linter can check it, and a diff in review shows exactly what a contract change does to consumers.",
  "aside": "The failure mode to name: a spec that drifts from the service. If nothing runs the spec against the implementation, it becomes a historical document within two sprints, and worse than nothing because people trust it. The page below is written so the file, the merge and the validation are all visible in one pass.",
 },
 "concepts": [
  {"name": "What RAML is, and why a spec before code",
   "body": "RAML is YAML with a fixed root shape and a handful of reserved keys, and the first line of every file names the version. Writing it before the code forces three decisions early: what the resources are, what each one returns, and what a caller can rely on. Those are the expensive decisions, and they are much cheaper to change in a text file than in a running service with consumers. The spec is also the only artifact every role can read: a product manager can review the resources, a client developer can generate a stub from the examples, and a reviewer can see in a diff that a field became required. What RAML is not is documentation generated afterwards from annotations in code, because that describes what was built rather than what was agreed. The test of a good spec is that a developer who has never spoken to your team can build the right client from it and be surprised by nothing. Keep the spec in the repository next to the code it describes, so a contract change and the implementation change land in the same review rather than in two systems that drift apart.",
   "code": r"""#%RAML 1.0
title: Orders API
version: v1
baseUri: https://api.example.com/{version}
mediaType: application/json

/orders:
  get:
    description: List orders for the calling customer.
    responses:
      200:
        body:
          application/json:
            type: Order[]
            example: !include examples/orders.json""",
   "lang": "yaml"},
  {"name": "The root file: version, baseUri, mediaType, protocols",
   "body": "The root block sets the frame everything else inherits: title, version, baseUri, mediaType, protocols, and the declaration line above them. The version belongs in the base URI once, usually as the {version} parameter, and nowhere else, which is the first place people go wrong: a baseUri with /v1 and version v1 produces /v1/v1 in every generated client. mediaType sets the default request and response type so individual bodies do not repeat application/json, and protocols lists the schemes the API actually serves, which matters when a generated client picks the first one and it is http. The root is also where the reusable building blocks are registered: types, traits, resourceTypes, securitySchemes, annotationTypes and uses. Nothing in those blocks does anything until a resource refers to it, so a root file full of unused traits is a warning sign rather than a feature. Set the base URI once, from one place, and treat every other URL in the file as derived rather than typed. Every value that appears in more than one place in the file is a future inconsistency, and the root block is where most of them start.",
   "code": r"""#%RAML 1.0
title: Orders API
version: v1
baseUri: https://api.example.com/{version}
protocols: [ HTTPS ]
mediaType: application/json

types:
  Order:
    type: object
    properties:
      id: string
      total: number
      status: string

traits:
  paged:
    queryParameters:
      page:
        type: integer
        default: 1

securitySchemes:
  oauth_2_0:
    type: OAuth 2.0
    describedBy:
      headers:
        Authorization: string""",
   "lang": "yaml"},
  {"name": "Resources, methods and the URI grammar",
   "body": "A resource is a path segment written as a key starting with a slash, and nesting a resource inside another one concatenates the paths, which is how RAML expresses hierarchy without repeating the prefix. A method is one of the HTTP verbs under that resource, and each method carries its description, queryParameters, headers, body and responses. The URI is the interface: nouns for resources, verbs for methods, plural collections with an identifier segment for one item, and no verbs smuggled into paths like /orders/create because the method already says it. Identifiers go in braces and are declared as uriParameters with a type, which is what lets a mock server reject a request with a non numeric id instead of passing it through. The grammar matters more than it looks, because every generated client inherits it and a bad path shape is expensive to change once it is in somebody's code. If a resource needs a verb in its path, that is usually a missing resource: the action is a thing with a state, so give it a name and a method. A path that reads well in a client is worth more than a path that mirrors the database, because the client is the thing you cannot change.",
   "code": r"""/orders:
  get:
    is: [ paged ]
    responses:
      200:
        body:
          application/json:
            type: Order[]
  post:
    body:
      application/json:
        type: Order
        example: !include examples/order-new.json
    responses:
      201:
        headers:
          Location: string
  /{orderId}:
    uriParameters:
      orderId:
        type: string
        pattern: "^ord_[A-Za-z0-9]+$"
    get:
      responses:
        200:
          body:
            application/json:
              type: Order
        404:
          body:
            application/json:
              type: Error
    delete:
      responses:
        204:""",
   "lang": "yaml"},
  {"name": "Types and schemas: declaring the shape once",
   "body": "RAML 1.0 types are JSON Schema with a friendlier surface: object, properties, required, enum, pattern, minimum, and the ability to build one type from another with type: and inherit. Declaring a type once and referring to it everywhere is the difference between a spec that survives and a spec that drifts, because a change to the shape is one edit and a diff shows it. Two defaults catch people: a property is optional unless it appears in required, and a type does not validate the examples next to it unless a tool is asked to check. That second one is why a spec can be internally inconsistent for months: the parser accepts an example that contradicts the type, the mock server serves the example, and the client is built against data the type forbids. Declare required explicitly, keep enums for closed sets, and run a validator that checks examples against types in CI. Where a type grows past a dozen properties, split it: a small type that is reused beats a large one that is copied with a field removed. A validator that runs in CI turns the type from a comment into a constraint, and a constraint is the only kind of documentation that stays true.",
   "code": r"""types:
  Money:
    type: object
    properties:
      amount: integer
      currency: string
    required: [ amount, currency ]

  OrderStatus:
    type: string
    enum: [ pending, paid, shipped, cancelled ]

  Order:
    type: object
    properties:
      id: string
      total: Money
      status: OrderStatus
      placedAt: datetime
      note?: string
    required: [ id, total, status, placedAt ]

  Error:
    type: object
    properties:
      code: string
      message: string
    required: [ code, message ]""",
   "lang": "yaml"},
 ],
}

MORE_CONCEPTS = [
  {"name": "Traits and resource types: reuse without copy paste",
   "body": "Two mechanisms carry almost all the reuse in RAML. A trait is a fragment of a method that gets merged in with is: [ paged ], which is how paging parameters, error responses, auth headers and rate limit documentation stay identical across endpoints. A resource type is a fragment of a whole resource, applied with type:, which is how a collection with get and post and an item with get and delete get their common shape from one definition. Both merge into the resource rather than replacing it, so a method can add its own parameters and responses on top. The rule that keeps this readable is one trait per concern: paging, errors, auth, idempotency. The rule that keeps it correct is that a trait only declares what the method actually implements, because a trait is a promise and the mock server will happily serve a parameter the real service ignores. If a trait cannot be described in one sentence, it is two traits, and the merge will be harder to reason about than the duplication it replaced. The merge is the feature and the risk: it removes duplication and it hides where a declaration came from, so the resolved output deserves a read of its own.",
   "code": r"""resourceTypes:
  collection:
    get:
      is: [ paged, errors ]
      responses:
        200:
          body:
            application/json:
              type: array
    post:
      is: [ errors ]
      responses:
        201:
  member:
    get:
      is: [ errors ]
    delete:
      is: [ errors ]
      responses:
        204:

traits:
  paged:
    queryParameters:
      page: { type: integer, default: 1 }
      perPage: { type: integer, default: 20, maximum: 100 }
  errors:
    responses:
      400:
        body: { application/json: { type: Error } }
      401:
        body: { application/json: { type: Error } }

/orders:
  type: collection
  /{orderId}:
    type: member
    uriParameters:
      orderId: string""",
   "lang": "yaml"},
  {"name": "Examples, mocking and contract tests",
   "body": "An example is the part of the spec a client developer actually reads, and the part a mock server serves. RAML 1.0 lets you attach one example or a named map of examples per body, with displayName and description, and include them from files so the payloads stay readable JSON rather than a YAML block with line breaks. That is what makes a design review useful: the reviewer reads a real response instead of inferring it from a type. The trap is that examples are free text until a tool validates them, so a mock can serve a shape the type forbids and everyone builds against it. Run the parser in CI, validate every example against its declared type, and generate the mock from the spec rather than maintaining it by hand. A mock that answers from the spec is the cheapest contract test you get, and it catches the client's assumptions before they reach a real server. A spec with examples in files is reviewable in a pull request; a spec with examples inline in YAML is reviewed by nobody. An example that a human has read and a validator has checked is worth more than a page of prose about the shape of the response.",
   "code": r"""body:
  application/json:
    type: Order
    examples:
      paid:
        displayName: A paid order
        value: !include examples/order-paid.json
      pending:
        displayName: An unpaid order
        value: !include examples/order-pending.json

# CI: parse the spec, then check every example against its type
# npx raml-validate --spec api.raml --examples strict
# npx osprey-mock-service -f api.raml -p 3000""",
   "lang": "yaml"},
  {"name": "Security schemes and the annotation layer",
   "body": "securitySchemes declares how a caller proves who they are: OAuth 2.0 with the header it reads and the responses it returns, Basic, Digest, Pass Through, or an x- custom type for anything else. securedBy applies a scheme at the root for everything and at a method or resource to narrow or override it, and securedBy: [ null ] is how you mark an endpoint as deliberately public, which is far clearer in review than an endpoint that simply forgot its scheme. The scheme describes the mechanism, not the policy: scopes and roles belong in the description and in the implementation, and a spec that lists oauth_2_0 everywhere tells a reviewer nothing about who may call what. annotationTypes are the escape hatch for anything the spec does not model, such as an internal owner, a monitoring flag or a deprecation date, and they are typed so a linter can check them too. Declaring the mechanism is not the same as declaring the policy, and a reviewer who cannot see the permission a call needs will assume it has none. Where the spec can say who may call what, say it: a permission that exists only in a wiki is a permission nobody enforces.",
   "code": r"""securitySchemes:
  oauth_2_0:
    type: OAuth 2.0
    describedBy:
      headers:
        Authorization: string
      responses:
        401:
          description: Missing or invalid token.
        403:
          description: Valid token, insufficient scope.
    settings:
      authorizationUri: https://auth.example.com/authorize
      accessTokenUri: https://auth.example.com/token
      scopes: [ orders:read, orders:write ]

annotationTypes:
  owner:
    type: string
  deprecationDate:
    type: date-only

securedBy: [ oauth_2_0 ]

/health:
  get:
    securedBy: [ null ]
    (owner): platform-team""",
   "lang": "yaml"},
  {"name": "Versioning, fragments and the OpenAPI trade",
   "body": "Versioning in RAML is mostly a URI decision made once at the root, plus the discipline of not breaking the shape inside a version. A version is a promise about the contract, so additive changes stay in place and anything that removes or retypes a field waits for the next version. Fragments keep a large spec maintainable: a library declares types and traits, a DataType fragment holds one shape, a NamedExample holds one payload, and uses: or !include pulls them in, which is also how several APIs share one error model. The honest trade is with OpenAPI. RAML has better reuse primitives, traits and resource types have no real equivalent, and the syntax is shorter for humans. OpenAPI has the ecosystem: generators, gateways, validators, and every cloud vendor. If your organisation runs MuleSoft, RAML is native there. Everywhere else, the same design habits transfer directly, and the spec format is a detail compared with getting the resources right. The design habits are the transferable part: resources as nouns, one concern per reusable fragment, examples that a validator can check. A spec that outlives its tooling is still useful, because the design decisions it records are the expensive part and the format is replaceable.",
   "code": r"""#%RAML 1.0 Library
usage: Shared shapes for the platform APIs.

types:
  Error:
    type: object
    properties:
      code: string
      message: string
      traceId: string
    required: [ code, message ]

traits:
  traceable:
    headers:
      X-Trace-Id:
        type: string
        required: false

# in the API root
uses:
  common: libraries/common.raml

/orders:
  get:
    is: [ common.traceable ]
    responses:
      400:
        body:
          application/json:
            type: common.Error""",
   "lang": "yaml"},
]

PAGE["concepts"].extend(MORE_CONCEPTS)

PAGE["worked"] = [
 {"title": "The spec parsed, the mock served, and the client was built against a lie",
  "problem": "A team wrote a RAML file for an orders API, generated a mock from it, and built the mobile client against the mock. In production the client crashed on the first response: the example showed total as an object with amount and currency, the type declared total as a number, and the service returned the number. Nobody had noticed because the parser accepted both and the mock served the example. The lesson is that reuse is a merge and merges need an assertion. A machine readable contract is also the only documentation that a diff can review, which is what makes a change to a public API visible before it ships.",
  "steps": [
   {"text": "Reproduce it against the spec rather than the service. Point the client at the mock generated from the RAML and confirm the shape it gets.",
    "code": r"""npx osprey-mock-service -f api.raml -p 3000
curl -s localhost:3000/orders/ord_1 | jq '.total'
# { "amount": 1999, "currency": "INR" }   <- from the example"""},
   {"text": "Compare the example with the type it is supposed to satisfy. The mismatch is visible in the spec, not in the code.",
    "code": r"""types:
  Order:
    properties:
      total: number        # declared
# examples/order-paid.json
# { "total": { "amount": 1999, "currency": "INR" } }   # example"""},
   {"text": "Pick the shape that the service can actually keep and change the type or the example to match it. Money as an object is the safer choice because a float loses cents.",
    "code": r"""types:
  Money:
    properties:
      amount: integer
      currency: string
    required: [ amount, currency ]
  Order:
    properties:
      total: Money"""},
   {"text": "Add the check that would have caught it, so the next change is caught the same way.",
    "code": r"""# in CI, after the parser accepts the file
npx raml-validate --spec api.raml --examples strict
# fails: examples/order-paid.json does not match type Order"""},
  ],
  "final": "The spec was self consistent in the parser and inconsistent with itself in the examples, which is the failure mode RAML makes easy. Validation in CI is the whole fix, and it is one command once the examples live in files. The habit to take away: the parser passing is the start of the review, not the end of it."},
 {"title": "A trait applied twice, and the query parameter that appeared twice",
  "problem": "An endpoint returned a 400 for a request with page=2, and the generated client was sending page twice. The endpoint had is: [ paged ] on the method and inherited a resource type whose get also applied paged, so the parameter was declared in two places and the generator emitted it twice. The portability of a spec is decided by the paths inside it, not by the machine it was written on.",
  "steps": [
   {"text": "Read the merged result rather than the source file. Tools expand traits and types, and the expansion is where the duplicate shows up.",
    "code": r"""npx raml2html api.raml > out.html
# or: npx webapi-parser -> inspect the resolved method
grep -c 'name: page' <(npx raml2html api.raml --template minimal 2>/dev/null)"""},
   {"text": "Find both declarations. One is in the trait, the other in the resource type the resource applies.",
    "code": r"""resourceTypes:
  collection:
    get:
      is: [ paged ]     # first
/orders:
  type: collection
  get:
    is: [ paged ]       # second"""},
   {"text": "Keep the reuse in one place. The resource type owns paging for collections, so the method does not repeat it, and anything that needs different paging overrides the parameter instead.",
    "code": r"""/orders:
  type: collection
  get:
    queryParameters:
      perPage: { type: integer, default: 50 }"""},
   {"text": "Add a check on the resolved output, because this is a merge problem and the source reads fine.",
    "code": r"""# fail the build if a method declares the same parameter twice
node -e "const p=require('raml-1-parser'); const a=p.loadApiSync('api.raml'); /* assert no duplicate param names per resolved method */"
# any duplicate is a build failure, not a warning"""},
  ],
  "final": "Traits and resource types merge, so the same declaration can arrive twice and the source never shows it. Review the expanded spec, keep each concern in exactly one place, and assert uniqueness in CI. When two mechanisms can declare the same thing, exactly one of them should, and a test should say so."},
 {"title": "The include that worked on a laptop and failed in CI",
  "problem": "A spec with twenty !include lines parsed locally and failed in the pipeline with a file not found error on examples/Order-Paid.json. The file on disk was order-paid.json. macOS is case insensitive by default and the Linux build agent is not. One version declaration, referenced by parameter, removes the whole class of bug.",
  "steps": [
   {"text": "Read the actual error, which names the path the parser tried, and compare it with the directory listing.",
    "code": r"""Error: File not found: examples/Order-Paid.json
ls examples/
# order-paid.json  order-pending.json"""},
   {"text": "Fix the reference rather than the filename, because a spec is read by tools on many platforms and the reference is the thing that must be portable.",
    "code": r"""example: !include examples/order-paid.json"""},
   {"text": "Make the pipeline run the same parser as the design tool, in a case sensitive environment, so the class of bug cannot come back quietly.",
    "code": r"""# CI step
npx raml-1-parser --validate api.raml
# runs on Linux, so a case mismatch fails here and not in production"""},
   {"text": "Check relative paths from the file that contains them, not from the repository root, which is the other half of this failure.",
    "code": r"""# api/orders.raml  includes examples/order-paid.json
# means api/examples/order-paid.json, not examples/order-paid.json"""},
  ],
  "final": "Includes are paths on the machine that reads them. Fix the reference, validate on the platform that builds, and resolve every relative path from its own file. A spec that only works on the machine it was written on is a draft, whatever its extension."},
 {"title": "The version that appeared twice in every URL",
  "problem": "Every generated client called https://api.example.com/v1/v1/orders. The root had version: v1 and a baseUri ending in /v1 instead of using the version parameter, so the base URI and the version both contributed a segment.",
  "steps": [
   {"text": "Print the base URI the parser resolves, which is the value every generator uses.",
    "code": r"""node -e "const p=require('raml-1-parser');
p.loadApiSync('api.raml').expand(true).then(a=>console.log(a.baseUri))"
# https://api.example.com/v1/v1"""},
   {"text": "Find both contributors in the root block.",
    "code": r"""version: v1
baseUri: https://api.example.com/v1"""},
   {"text": "Keep the version in one place and refer to it with the reserved parameter, so the two can never disagree.",
    "code": r"""version: v1
baseUri: https://api.example.com/{version}"""},
   {"text": "Assert the resolved base URI in a test, because this is a one line change that silently breaks every consumer.",
    "code": r"""# test/api.test.js
assert.equal(api.baseUri, 'https://api.example.com/v1')"""},
  ],
  "final": "The base URI is computed from the root block, and two sources for one segment produce a duplicated path in every client. One version declaration, referenced by parameter, plus an assertion on the resolved value. A version in one place, referenced everywhere, is the whole discipline of versioning in a spec."},
]

PAGE["mistakes"] = [
 {"title": "Writing the spec after the service",
  "wrong": r"""# sprint 1: build it
# sprint 3: document what we built, in a wiki page""",
  "right": r"""# sprint 0: api.raml reviewed by the client team
# sprint 1: implementation against the mock""",
  "why": "A spec written afterwards describes what exists, including its accidents, and nobody has reviewed the decisions that are expensive to change. Writing it first is the only version where the contract is a decision rather than a transcript. If the spec is generated from code annotations, it is still a transcript. A spec written after the fact records the accidents as if they were decisions, and the accidents are what consumers then depend on."},
 {"title": "Leaving properties optional by default",
  "wrong": r"""properties:
  id: string
  total: Money""",
  "right": r"""properties:
  id: string
  total: Money
required: [ id, total ]""",
  "why": "In RAML a property is optional unless it is listed in required, so a type written without that list promises almost nothing and every client has to handle every field as possibly absent. Declaring required is what makes the type a contract, and it is the field reviewers skip. Optional by default is the quiet default that makes a spec look complete while promising nothing, and it is invisible unless you look for the list."},
 {"title": "Trusting the mock because it answered",
  "wrong": r"""# mock returns 200 with plausible JSON, ship the client""",
  "right": r"""# validate examples against types, then mock from the validated spec""",
  "why": "A mock answers from examples, and examples are unchecked text unless a tool validates them. The mock therefore proves the network path and nothing about the shape. Validate examples against types in CI or the mock is a plausible lie. The mock is a tool for building a client, not evidence about the service, and the only thing that turns it into evidence is validation."},
 {"title": "Putting verbs in the URI",
  "wrong": r"""/orders/create
/orders/{id}/cancelOrder
/getOrderById""",
  "right": r"""POST /orders
POST /orders/{id}/cancellation
GET    /orders/{id}""",
  "why": "The method already carries the verb, so a verb in the path means two vocabularies for one action and a generator that produces awkward clients. A state change that is not a create, update or delete is a sub resource, which keeps the grammar uniform. A uniform grammar is what lets a generator produce a client that reads like it was written by hand."},
 {"title": "One giant root file with everything in it",
  "wrong": r"""# api.raml, 4,000 lines, every type and trait inline""",
  "right": r"""# api.raml + libraries/common.raml + examples/*.json""",
  "why": "A spec that nobody can review in one screen stops being reviewed, and the merge conflicts make people avoid touching it. Libraries and fragments keep the root readable and let several APIs share one error model, which is also how the shapes stay consistent. A spec nobody can read in one screen stops being reviewed, and an unreviewed spec drifts faster than code."},
]

PAGE["interview"] = [
 {"q": "What is RAML, in one sentence?",
  "a": "A YAML based language for describing an HTTP API before it is built: resources, methods, parameters, bodies, types and examples, with traits and resource types for reuse. It is a contract that tools can parse, so documentation, mocks, clients and tests come from one source. The rest is detail you can look up."},
 {"q": "Why would a team choose RAML over OpenAPI?",
  "a": "Reuse and readability: traits and resource types have no real OpenAPI equivalent, and a large API reads much shorter. If the organisation runs MuleSoft, RAML is native there. Otherwise OpenAPI's ecosystem, generators and gateway support is the bigger factor, and most teams choose it. The rule is one declaration per fact."},
 {"q": "What is a trait and what is a resource type?",
  "a": "A trait is a fragment of a method merged in with is:, used for cross cutting concerns like paging, errors and auth headers. A resource type is a fragment of a whole resource applied with type:, used for the collection and member patterns. Both merge, so the resource can add to them. The parser is the source of truth, not the file as typed."},
 {"q": "How do you keep a large spec maintainable?",
  "a": "Libraries and fragments: types, traits and examples live in their own files and are pulled in with uses: or !include, so the root file stays readable and shared shapes have one definition. The other half is running the parser in CI so the includes cannot silently break. Review the resolved output, not the source."},
 {"q": "What does a mock server generated from RAML prove?",
  "a": "That the resources, methods and status codes are described, and that a client can be written against them. It does not prove the shapes are consistent, because examples are not validated against types by default. Validate the examples in CI or the mock is only as good as its worst example. The mock is a tool, not evidence."},
 {"q": "How do you handle authentication in a RAML spec?",
  "a": "Declare a securityScheme of the right type with the header it reads and the responses it returns, apply it with securedBy at the root, and override per method. Mark public endpoints with securedBy: [ null ] so a missing scheme is visibly deliberate rather than an oversight. A public endpoint should look public on purpose."},
 {"q": "How do you version a RAML API?",
  "a": "One version declaration at the root, referenced in the base URI as {version}, and a rule that changes inside a version are additive. Removing or retyping a field is a new version, and the spec for the old one stays in the repository so consumers can still read it. One version declaration, referenced by parameter."},
 {"q": "What is the difference between a type and an example?",
  "a": "A type is the constraint: which properties exist, their types, which are required, what the enum allows. An example is one instance that should satisfy it. The type is what the client must handle, the example is what a human reads, and only a validator keeps the two in agreement. If nothing checks them, they drift."},
 {"q": "Where does RAML stop being the right tool?",
  "a": "When the consumer is not HTTP, or when the API is internal and generated from code that is the real source of truth, or when the toolchain the team needs only speaks OpenAPI. A spec that no tool consumes and no review uses is a document that will drift. A spec nobody consumes is a document."},
 {"q": "How do you review a RAML change?",
  "a": "Read the resolved spec, not the source: traits and types are expanded, so the diff of the resolved output is what consumers actually see. Then check the three things a diff hides: a field becoming required, a status code disappearing, and a path or parameter being renamed. The diff of the resolved spec is the review."},
]

PAGE["practice"] = [
 {"task": "Write a RAML 1.0 spec for a small resource with two methods, typed bodies, named examples in files, and a paging trait applied to the collection.",
  "good": "The spec parses with raml-1-parser, every example validates against its type, and the resolved spec shows the paging parameters exactly once. Parse it in CI before you call it done, and read the resolved output once."},
 {"task": "Generate a mock from the spec, then write a client against the mock and change one field from optional to required.",
  "good": "The client breaks at the point where the change lands, which is the point: the contract is what the client was built against, not the service. The break is the demonstration that the contract is real."},
 {"task": "Extract the shared error type and the trace header into a library fragment and apply it from two specs.",
  "good": "One definition, two consumers, and a change to the error shape shows up in both resolved specs without either file being edited. The diff of both resolved specs is the proof that reuse worked."},
]

PAGE["next"] = [
 ["API design", "api-design"],
 ["OpenAPI / Swagger", "openapi-swagger"],
 ["GraphQL", "graphql"],
]

COMPANY = [
 {"title": "An integration platform team at a logistics company",
  "context": "A logistics company exposes shipment and tracking APIs to forty partner couriers, each with its own integration team, and the APIs are described in RAML because the integration platform is MuleSoft.",
  "flow": [
   "A designer writes the RAML for a new shipment endpoint in a design centre",
   "Partners review the examples and the mock before any code exists",
   "The implementation is built against the mock and validated in CI",
   "The published spec and the mock are the contract, and a change is a reviewed diff"],
  "failures": [
   {"what": "Partners built against a field the type marked optional and the service never sent.",
    "why": "The example payload included the field, the type did not list it in required, and nothing checked the two against each other.",
    "fix": "Every property is either required or documented as optional with a default, and examples are validated against types in the pipeline."},
   {"what": "A paging change broke three partner integrations in one day.",
    "why": "The perPage maximum dropped from 200 to 100 without a version change, so partners sending 200 got a 400 they had never seen.",
    "fix": "The limit went back, the new cap shipped under a new version, and the old version stayed documented for a deprecation window."},
   {"what": "A release failed because a partner could not parse the error body.",
    "why": "Each endpoint declared its own error shape, so the partners handled five variants of the same failure.",
    "fix": "One Error type in a shared library, referenced by every endpoint through a trait, so the shape is defined once and changes once."},
  ],
  "question": "Which part of this spec is a promise to a partner, and which part is an internal convenience?"},
 {"title": "A bank's internal API programme",
  "context": "A bank standardises the APIs between its core banking system and twelve internal product teams, with a design review before any service is allowed to call another.",
  "flow": [
   "A team drafts the RAML and applies the shared library for errors, tracing and auth",
   "The design review reads the resolved spec, not the source, and checks the shapes",
   "The mock is generated and the consuming team builds against it first",
   "The service ships and a contract test runs the spec against the running implementation"],
  "failures": [
   {"what": "Two services described the same customer differently and both passed review.",
    "why": "Each team wrote its own Customer type, and the review looked at each spec on its own.",
    "fix": "Customer moved into the shared library, and the review now diffs the resolved types across specs."},
   {"what": "The spec and the service drifted within one quarter.",
    "why": "The spec was written once for the review and nothing ran it against the implementation afterwards.",
    "fix": "A contract test in the service's pipeline parses the published spec and asserts the live responses match its types."},
   {"what": "Every endpoint was secured, and nobody could say who was allowed to call what.",
    "why": "securedBy declared oauth_2_0 globally and the scopes existed only in prose.",
    "fix": "Scopes were added to the security scheme and applied per method, so the spec now names the permission each call needs."},
  ],
  "question": "What stops this spec from becoming a document nobody runs?"},
]

PROJECTS = [
 {"title": "A spec first API",
  "brief": "Design a small API in RAML before writing any handler: two resources, typed bodies, a paging trait, named examples in files and a shared error type.",
  "time": "",
  "stack": "RAML 1.0, YAML, raml-1-parser, a mock server",
  "steps": ["Write the root block with title, version, baseUri and mediaType",
            "Add the resources, methods, parameters and typed responses",
            "Move errors and tracing into a library and apply them with a trait",
            "Put examples in files and validate them against the types"],
  "done": ["The spec parses and the resolved output reads cleanly",
           "Every example validates against its type",
           "A mock answers from the spec and a client can be built against it"],
  "learn": ""},
 {"title": "A contract test between spec and service",
  "brief": "Take the spec from the first project and make the pipeline fail when the running service stops matching it.",
  "time": "",
  "stack": "RAML parser, a test runner, schema assertions",
  "steps": ["Parse the spec in a test and collect each method's response type",
            "Call the running service for each documented case",
            "Assert the response validates against the declared type",
            "Fail the build on a missing status code or an undeclared field"],
  "done": ["A renamed field breaks the build rather than a consumer",
           "An undocumented endpoint is visible as a gap",
           "The spec is enforced, not archived"],
  "learn": ""},
 {"title": "Two APIs on one library",
  "brief": "Split shared types and traits into a library fragment and consume it from two specs without copying a line.",
  "time": "",
  "stack": "RAML libraries, uses, !include",
  "steps": ["Extract Error, Money and the trace trait into a library",
            "Reference them from both API roots with uses",
            "Change the error shape once and re-resolve both specs",
            "Diff the resolved output to confirm both moved together"],
  "done": ["One definition, two consumers",
           "A shape change appears in both resolved specs",
           "Neither API file was edited for the change"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "fundamentals", "practical",
 "practical", "practical", "fundamentals", "system design", "practical",
]

DIAGRAMS = {
 "concept": {
  "Resources, methods and the URI grammar": {
   "svg": chain([
    {"t": "/orders", "s": "a collection", "f": "verbs in the path"},
    {"t": "get / post", "s": "the methods", "f": "a create that is a GET"},
    {"t": "/{orderId}", "s": "one item", "f": "id not typed"},
    {"t": "get / delete", "s": "item methods", "f": "no 404 documented"},
   ]),
   "caption": "The path is the noun and the method is the verb, and every client inherits both.",
   "steps": steps(
    ("Collect", "the resource", "a path segment", "a verb in the path"),
    ("Verb", "the method", "get, post, patch, delete", "a create as a GET"),
    ("Identify", "the item", "a typed uriParameter", "an id with no pattern"),
    ("Answer", "the responses", "documented status codes", "only 200 declared"),
   ),
  },
  "Traits and resource types: reuse without copy paste": {
   "svg": chain([
    {"t": "Resource type", "s": "the collection shape", "f": "copied per resource"},
    {"t": "Traits", "s": "paging, errors, auth", "f": "a promise nothing implements"},
    {"t": "Merge", "s": "into the method", "f": "the same trait applied twice"},
    {"t": "Resolved spec", "s": "what clients see", "f": "reviewed as source, not resolved"},
   ]),
   "caption": "Reuse in RAML is a merge, so the resolved spec is the contract and the source is only the input.",
   "steps": steps(
    ("Type", "the resource shape", "a reusable resource", "a copy per endpoint"),
    ("Trait", "one concern per trait", "paging, errors, auth", "a trait the service ignores"),
    ("Merge", "applied with is: and type:", "one resolved method", "a duplicate parameter"),
    ("Review", "the resolved output", "a readable diff", "reviewing only the source"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What RAML is, and why a spec before code": {
  "id": "rWLJFkKkVHY",
  "title": "RAML Tutorial",
  "channel": "Akshar Goswami",
  "length": "13:50",
  "views": "39.6K",
  "why": "A walkthrough of a first RAML file from the top: the declaration line, the root block, a resource and a response. Short enough to watch before writing your own file, and it shows the syntax rather than talking about it.",
 },
 "The root file: version, baseUri, mediaType, protocols": {
  "id": "jWGHFI7i7Sw",
  "title": "Designing APIs Using MuleSoft Part 1 | Basics of RAML",
  "channel": "Salesforce Apex Hours",
  "length": "39:59",
  "views": "40.0K",
  "why": "The longest and most thorough of the pool on the root block and the design centre workflow. Watch the first fifteen minutes for the root file and mediaType, and skip the MuleSoft specific setup if you are not on that platform.",
 },
 "Resources, methods and the URI grammar": {
  "id": "wiv93Pgzms4",
  "title": "RAML Module | RAML Basics | Root File | Media Types | Status Codes",
  "channel": "Unity Devz",
  "length": "27:18",
  "views": "6.3K",
  "why": "Covers resources, methods and status codes in one pass with the file on screen, which is the fastest way to see how a nested resource resolves. The audio is uneven, so read the code blocks here alongside it.",
 },
 "Types and schemas: declaring the shape once": {
  "id": "7DrUU1bhE3Y",
  "title": "RAML Tutorials For Beginners Part 1",
  "channel": "Adaptive Brains",
  "length": "15:40",
  "views": "387",
  "why": "Honest gap: the pool has no dedicated video on RAML 1.0 types or schema validation, and this beginner walkthrough is the closest. It covers the basic declarations, and the type inheritance and validation here come from the spec rather than from a video.",
 },
 "Traits and resource types: reuse without copy paste": {
  "id": "iR0Kl88_J2E",
  "title": "MuleSoft RAML Introduction",
  "channel": "Backend: Connect the Dots!",
  "length": "15:12",
  "views": "229",
  "why": "The clearest of the small channels on why traits and resource types exist, shown as a refactor from copy pasted methods. Low view count, but it is the only one in the pool that treats reuse as the point rather than a syntax feature.",
 },
 "Examples, mocking and contract tests": {
  "id": "F5XHXWHIeXU",
  "title": "RAML | MuleSoft Beginners | Mocking Service",
  "channel": "SPMuleys",
  "length": "6:16",
  "views": "237",
  "why": "Six minutes on generating a mock from a RAML file and calling it, which is the loop worth internalising: spec, mock, client, then implementation. It does not cover validating examples against types, so pair it with the CI step on this page.",
 },
 "Security schemes and the annotation layer": {
  "id": "Je56tkMT424",
  "title": "MuleSoft RAML 1.0 Tutorial Part 2",
  "channel": "Mulesoft integration",
  "length": "11:30",
  "views": "174",
  "why": "Part two of a small series and the only video in the pool that shows securitySchemes and securedBy in a file. Narrow and unpolished, but it demonstrates the shape of the declaration rather than describing it.",
 },
 "Versioning, fragments and the OpenAPI trade": {
  "id": "vloLqFk7QXk",
  "title": "Create and Publish a RAML API Fragment",
  "channel": "NetBook",
  "length": "13:26",
  "views": "1.7K",
  "why": "Walks through a fragment from creation to publishing, which is the practical half of splitting a large spec. Honest gap: no video in this pool compares RAML and OpenAPI fairly, so that judgement here is from experience.",
 },
}
C = []

C.append({
 "name": "URI and query parameters",
 "lang": "yaml",
 "body": "In RAML the URI is the resource and the query parameters are declared on the method, and the difference matters because a parameter in the path is part of the resource identity while a parameter in the query is a modifier of the representation. A path parameter is declared in the resource's uriParameters with a type, a pattern and an example, and it is required by definition, since a resource without it is a different resource. A query parameter is declared in the method's queryParameters, and each one carries the type, whether it is required, a default, an enum or a pattern, and an example, which is what makes the document testable rather than descriptive. Then the rules that keep the surface predictable: a filter parameter is optional with a default that means no filter, a pagination pair is declared together with a maximum, and a parameter that changes the representation belongs in the query rather than in a header, because a header is invisible in a browser and in a log. RAML also lets a trait carry the shared parameter set, so pagination is declared once and applied to every collection. The mistake people make is declaring a query parameter as a free string when it is an enum of four values, which throws away the validation the document could give a client generator and leaves the API accepting anything.",
 "code": """#%RAML 1.0
title: Orders API
version: v2
baseUri: https://api.example.com/{version}

traits:
  pageable:
    queryParameters:
      limit:
        type: integer
        required: false
        default: 20
        maximum: 100
        example: 20
      cursor:
        type: string
        required: false
        description: opaque cursor from the previous page
        example: eyJpZCI6MTA0MX0

/orders:
  get:
    is: [pageable]
    queryParameters:
      status:
        type: string
        required: false
        enum: [placed, paid, shipped, refunded]
        example: paid
      since:
        type: date-only
        required: false
        example: 2026-03-01
      customerId:
        type: string
        required: false
        pattern: "^[0-9a-f-]{36}$"
    responses:
      200:
        body:
          application/json:
            example: |
              { "data": [], "nextCursor": null }

  /{orderId}:
    uriParameters:
      orderId:
        type: string
        pattern: "^[0-9a-f-]{36}$"
        example: 8f2c1a44-9b3d-4e5f-8a1b-2c3d4e5f6a7b
    get:
      queryParameters:
        expand:
          type: string
          required: false
          enum: [lines, customer]
          description: include a related representation inline
      responses:
        200:
          body:
            application/json:""",
})

C.append({
 "name": "Named types and reuse",
 "lang": "yaml",
 "body": "A RAML type declared once and used everywhere is the difference between a specification and a description, because a change to the type then changes every place it appears and a client generator produces one model rather than twenty near copies. The types live in a types library file, a fragment with a uses declaration, and each type can inherit from another with a discriminator, which is how an envelope with a shared id and created timestamp is defined once and specialised per event. The other reuse mechanisms are traits, which carry parameters and responses that apply to several methods, resource types, which carry a whole method set for a family of resources, and libraries, which hold types, traits and resource types for an organisation. The discipline that keeps it working is the same as with any shared model: a small number of types with clear names, no type that exists to serve one endpoint, and a fragment per domain rather than one enormous file. Then the validation, since a RAML parser and a linter will catch a reference to a type that does not exist and a duplicate key, which is the cheap part of the review. The mistake people make is copying a type inline into three resources because it was quicker, so a field added to one of them is a change the others never get and the client sees three different shapes for the same concept.",
 "code": """# libraries/types.raml: the shared model, in one fragment
#%RAML 1.0 Library
types:
  OrderStatus:
    type: string
    enum: [placed, paid, shipped, refunded]

  OrderLine:
    type: object
    properties:
      sku: string
      quantity: integer
      unitCents: integer

  Order:
    type: object
    properties:
      id: string
      status: OrderStatus
      totalCents: integer
      placedAt: datetime
      lines?: OrderLine[]

  Page:
    type: object
    properties:
      nextCursor: string | nil

  OrderPage:
    type: Page
    properties:
      data: Order[]

  OrderEvent:
    type: object
    discriminator: type
    properties:
      id: string
      type: string
      created: integer
      data: Order

# the root file uses the library, so the types exist in one place
#%RAML 1.0
title: Orders API
uses:
  types: libraries/types.raml

/orders:
  get:
    responses:
      200:
        body:
          application/json:
            type: types.OrderPage
  /{orderId}:
    uriParameters:
      orderId: string
    get:
      responses:
        200:
          body:
            application/json:
              type: types.Order
    patch:
      body:
        application/json:
          properties:
            status: types.OrderStatus""",
})

PAGE["mistakes"].extend([
 {
  "title": "A free string where the document could be an enum",
  "wrong": "The status query parameter is declared as a string, so the document accepts anything, the generated client has no type, and the API rejects the value at runtime with a 400 the reader did not expect.",
  "right": "Declare the enum, the pattern and the default in the parameter, so the document validates the value and the generated client carries the type.",
  "why": "A specification that describes a parameter as a string has thrown away the only information a client generator could use. The document is the contract, and a loose type is a contract that says nothing.",
 },
])

PAGE["interview"].extend([
 {"q": "How do you keep a RAML spec from drifting into twenty near identical types?",
  "a": "A types library fragment with a small number of named types, inheritance for the envelope and the specialisations, traits for parameter sets that apply to several methods, and resource types for a family of resources. Then a linter in CI, so a reference to a type that does not exist fails the build rather than the review."},
 {"q": "Where does a parameter belong, the path, the query or a header?",
  "a": "The path when it identifies the resource, because a resource without it is a different resource and it is required by definition. The query when it modifies the representation, filters, paginates or expands, because it is visible in a browser, in a log and in a cache key. A header only for something about the request itself, such as authentication or content negotiation, never for a value the caller is choosing from a documented set."},
])

INTERVIEW_KINDS.extend(["practical", "fundamentals"])

PAGE["concepts"] = PAGE["concepts"] + C
