from diagrams import chain, steps

PAGE = {
  'title': 'OpenAPI/Swagger',
  'standfirst': 'OpenAPI is a machine-readable description of an HTTP API: every path, parameter, body, response, and error, in one document that tools can read. Swagger is the tool family around it. Learn the document well enough to design an API in it, lint it, generate clients from it, and prove it still matches the code.',
  'what': {
    'plain': 'OpenAPI is a specification format, written in JSON or YAML, that describes an HTTP API. It records the servers, the paths, the operations on each path, the parameters and bodies each operation accepts, the responses it can return, the schemas of those responses, and the security schemes that protect them. Because the format is standard, one document feeds many tools: documentation pages, request validators, mock servers, client SDK generators, server stubs, and contract tests. Swagger is the older name: Swagger 2.0 was donated and became OpenAPI 3.0, and Swagger now refers to the tooling (Swagger UI, Swagger Editor) around the specification. The practical difference matters when you read documentation, because a tutorial about Swagger 2.0 uses a structure that OpenAPI 3.1 no longer accepts.',
    'picture': 'A team writes openapi.yaml before the handler exists. A reviewer reads the diff and sees that the new endpoint returns 422 for validation and 409 for a duplicate, which is the conversation they needed to have. CI lints the document, generates a TypeScript client, and runs a contract test that calls the running service and validates the response against the schema. The frontend team installs the generated client the same day, and the docs page is the document rendered, not a wiki that drifts.',
    'aside': 'The document is the API. If it is wrong, every generated client, test, and doc page is wrong in the same direction.',
  },
  'why': {
    'problem': 'An API without a written contract is described in a wiki, a Postman collection, and three people\'s memory. Each drifts. Clients hand-write HTTP calls and guess at field names; the guess that ships becomes a dependency nobody can remove. Reviewers cannot see that a new field is optional or that an error code changed, because the shape only exists in code. Every consumer rebuilds the same client, badly.',
    'before': 'Before OpenAPI, teams wrote prose docs or generated them from annotations in a framework, which produced a document nobody could validate. WADL and RAML tried to solve the same problem with different trade-offs, and Swagger 2.0 became the de facto standard because the tooling was good. OpenAPI 3.0 (2017) added oneOf, anyOf, nullable, and better request bodies; 3.1 (2021) aligned the schema with JSON Schema 2020-12, which fixed a long list of incompatibilities. Teams that kept 2.0 documents found that modern generators and validators either refuse them or translate them lossily.',
    'aside': 'A document that is not validated is a wish. A document that is validated in CI is a contract.',
  },
  'concepts': [
    {
      'name': 'The document, not the tool',
      'body': r"""An OpenAPI document is one file, or a set of files joined by references, with a fixed top-level structure: openapi (the version), info (title, version, description), servers, paths, components, and optionally security, tags, and externalDocs. The openapi field decides which rules apply, and the difference between 3.0 and 3.1 is not cosmetic: 3.1 uses JSON Schema 2020-12 for schemas, so type can be an array, nullable is expressed as a type union, and exclusiveMinimum is a number rather than a boolean. Tools declare which versions they support, so pick the newest one your toolchain handles and pin it. Keep the document in the repository next to the code it describes, review it in pull requests, and treat the version in info.version as the API version clients see, not the build number. A single file is easier to review; a split file is easier to own across teams, and bundling can flatten it for publishing. Choose deliberately and keep the output deterministic so a diff is readable.""",
      'code': r"""openapi: 3.1.0
info:
  title: Orders API
  version: 2.4.0
  description: Creates and reads orders for the storefront.
servers:
  - url: https://api.example.com
    description: production
paths: {}
components: {}
security: []
tags: []""",
      'lang': 'yaml',
    },
    {
      'name': 'Paths, operations, and parameters',
      'body': r"""Paths are the URLs, and each path holds one operation per HTTP method: get, post, put, patch, delete, options, head, trace. Every operation needs an operationId, because generators use it as the function name in the client, and two operations sharing one produces a broken SDK. Parameters are declared with name, in (path, query, header, cookie), required, and a schema; a path parameter must be required. Reuse repeated parameters with components.parameters and $ref. Declare every parameter the operation accepts, including the ones with defaults, because a generated client that cannot send a filter is a client developers bypass with raw HTTP. Responses are keyed by status code or by a range such as 4XX, and each needs a description. Document the error responses, not only the happy path: a client that cannot see the 409 has to guess. Use tags to group operations in rendered docs, and keep the summary short and the description specific.""",
      'code': r"""paths:
  /v1/orders:
    get:
      operationId: listOrders
      tags: [Orders]
      parameters:
        - $ref: '#/components/parameters/Limit'
        - name: status
          in: query
          schema: { type: string, enum: [pending, paid, shipped] }
      responses:
        '200':
          description: A page of orders
          content:
            application/json:
              schema: { $ref: '#/components/schemas/OrderPage' }
        '400': { $ref: '#/components/responses/BadRequest' }""",
      'lang': 'yaml',
    },
    {
      'name': 'Schemas, components, and $ref',
      'body': r"""Schemas describe the shape of a body or a parameter, and components hold the named pieces that paths refer to: schemas, responses, parameters, examples, requestBodies, headers, securitySchemes, and links. A $ref points at one of those, which keeps the document small and gives a field one definition. Compose schemas with allOf to extend, oneOf for a choice with validation, and anyOf when more than one may apply; prefer a discriminated oneOf with a discriminator when clients must switch on a type. required is a list of property names, not a per-property flag, and additionalProperties: false makes a schema strict, which is right for inputs and dangerous for outputs because adding a field then becomes a break. Set formats for dates, date-times, emails, and UUIDs so generators emit useful types. Keep money as an integer of minor units plus a currency string, never a float. Name schemas after the domain object, not after the endpoint, so two endpoints returning the same order share one definition.""",
      'code': r"""components:
  schemas:
    Order:
      type: object
      required: [id, status, total_cents, currency]
      properties:
        id: { type: string }
        status: { type: string, enum: [pending, paid, shipped] }
        total_cents: { type: integer, minimum: 0 }
        currency: { type: string, pattern: '^[A-Z]{3}$' }
        placed_at: { type: string, format: date-time }
      additionalProperties: false
    OrderPage:
      type: object
      required: [items]
      properties:
        items: { type: array, items: { $ref: '#/components/schemas/Order' } }
        next_cursor: { type: [string, 'null'] }""",
      'lang': 'yaml',
    },
    {
      'name': 'Bodies, media types, and examples',
      'body': r"""A request body is declared with requestBody, required, a description, and a content map keyed by media type. Each media type carries a schema and optionally an example or examples. Responses use the same content map, which is how you document that an error is application/problem+json and a success is application/json. Examples do more work than most teams expect: they appear in rendered docs, they seed mock servers, and they make a reviewer notice that a field is missing. Use the examples object with named entries so a reader can compare a success and a failure side by side, and keep them valid against the schema, because a linter will flag one that is not. For uploads, declare multipart/form-data with the file field as type string, format binary. For binary downloads, declare application/octet-stream with a binary schema. If an endpoint streams, say so in the description and point at the protocol, because the format has no first-class way to describe an event stream.""",
      'code': r"""requestBody:
  required: true
  content:
    application/json:
      schema: { $ref: '#/components/schemas/PlaceOrder' }
      examples:
        minimal:
          summary: One line, no promo
          value: { lines: [{ sku: "SKU-1", quantity: 1 }] }
responses:
  '422':
    description: Validation failed
    content:
      application/problem+json:
        schema: { $ref: '#/components/schemas/Problem' }""",
      'lang': 'yaml',
    },
    {
      'name': 'Security schemes and scopes',
      'body': r"""Security schemes are declared once in components.securitySchemes and applied globally or per operation. The common types are http with a bearer scheme for a JWT, oauth2 with flows and scopes, apiKey in a header or cookie, openIdConnect with a discovery URL, and mutualTLS in 3.1. For OAuth 2, list each flow you actually support with its authorizationUrl, tokenUrl, and scopes, because the scopes become the permission vocabulary a client can request and a gateway can enforce. Apply security at the operation level when an endpoint differs, and use an empty security array on an operation that must be public, which is the explicit way to override a global requirement. Document the error responses for missing or insufficient credentials: 401 for a bad token and 403 for a valid token without the scope. Keep the scheme names stable, because generated clients expose them as configuration and renaming one breaks every consumer's setup.""",
      'code': r"""components:
  securitySchemes:
    bearerAuth: { type: http, scheme: bearer, bearerFormat: JWT }
    oauth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.example.com/authorize
          tokenUrl: https://auth.example.com/token
          scopes:
            orders:read: Read orders
            orders:write: Create and change orders
security:
  - bearerAuth: []
paths:
  /v1/health:
    get:
      security: []          # public, overrides the global requirement
      operationId: health""",
      'lang': 'yaml',
    },
    {
      'name': 'Linting and contract tests',
      'body': r"""A document that parses is not a good document. A linter checks style and consistency: every operation has an operationId, every response has a description, examples validate against their schemas, tags are declared, and no path uses a verb. Spectral is the common choice, with a ruleset you can extend for house rules such as "money fields end in _cents" or "every operation documents a 429". A linter catches the boring mistakes that make generated clients painful. A contract test catches the interesting ones: it calls the running service and validates the real response against the schema, so a handler that returns a string where the document says integer fails. Run both in CI, and run the contract test against a seeded environment so the response has realistic data. Neither replaces the other: the linter checks the document, the contract test checks reality.""",
      'code': r"""# .spectral.yaml
extends: ["spectral:oas"]
rules:
  operation-operationId: error
  oas3-valid-media-example: error
  money-fields-cents:
    given: "$..properties[?(@property.match(/amount|total|price/))]"
    then: { field: "type", function: "enum", functionOptions: { values: ["integer"] } }

spectral lint openapi.yaml --fail-severity=error""",
      'lang': 'yaml',
    },
    {
      'name': 'Generating clients and servers',
      'body': r"""Generation is the payoff for a correct document. OpenAPI Generator produces clients and server stubs in dozens of languages, and openapi-typescript produces types without a runtime. Generate into a directory you do not hand-edit, commit the output or publish it as a package, and pin the generator version, because a generator upgrade changes code and needs review like any dependency. For clients, prefer a thin typed wrapper around your own transport so auth, retries, and base URLs stay in your code rather than in generated files. For servers, use the stub only as a skeleton: a generated handler that validates requests against the schema is useful, but business logic belongs in your service. Regenerate in CI and fail if the committed output differs, which catches a document change that nobody regenerated. The one thing generation cannot fix is a bad document: a vague schema produces a client full of any types and no help at all.""",
      'code': r"""openapi-generator-cli generate \
  -i openapi.yaml -g typescript-fetch -o clients/web \
  --additional-properties=useSingleRequestParameter=true

npx openapi-typescript openapi.yaml -o src/api.d.ts

# CI: generated output must match the document
git diff --exit-code clients/ src/api.d.ts""",
      'lang': 'bash',
    },
    {
      'name': 'Keeping the document and the API in step',
      'body': r"""A document rots the moment it stops being generated from or validated against the code. Two workflows keep it honest. Design-first: the document is written and reviewed before the handler, and the handler is written to satisfy it. Code-first: annotations in the framework produce the document at build time, which guarantees it matches, at the cost of expressing less design intent and leaking framework details into the contract. Both can work; mixing them without a rule cannot. Whichever you choose, add a drift check: a contract test that validates live responses against the schema, a CI job that regenerates the document from annotations and fails on a diff, and a rule that a merged pull request changing behaviour must change the document in the same commit. Keep a changelog generated from the document diff so consumers can see what changed without reading YAML.""",
      'code': r"""# design-first: document reviewed, then handler
openapi.yaml (review) -> handler implements -> contract test validates

# code-first: annotations, regenerate, fail on drift
make docs && git diff --exit-code docs/openapi.yaml

# changelog from the diff
oasdiff changelog --base origin/main --revision HEAD > CHANGELOG-API.md""",
      'lang': 'bash',
    },
  ],
  'worked': [
    {
      'title': 'A generated client that could not send a filter',
      'problem': 'The TypeScript client generated from the document has no way to pass status or limit, so developers bypass it with raw fetch and the client stops being used.',
      'steps': [
        {
          'text': 'Open the document and check whether the query parameters are declared at all.',
          'code': 'GET /v1/orders -> parameters: []   # nothing declared',
          'lang': 'yaml',
        },
        {
          'text': 'Declare each parameter with name, in, schema, and a default, reusing shared ones from components.',
          'code': "parameters:\n  - $ref: '#/components/parameters/Limit'\n  - name: status\n    in: query\n    schema: { type: string, enum: [pending, paid] }",
          'lang': 'yaml',
        },
        {
          'text': 'Regenerate the client and confirm the new function signature includes the options object.',
          'code': 'listOrders({ limit: 20, status: "paid" })',
          'lang': 'js',
        },
        {
          'text': 'Add a lint rule that every operation declares at least the pagination parameters it documents, so the gap cannot reappear.',
          'code': 'operation-parameters-declared: error',
          'lang': 'yaml',
        },
      ],
      'final': 'The generated client can express every documented query, developers stop hand-rolling requests, and the linter refuses an operation that documents a parameter it does not declare.',
    },
    {
      'title': 'A response that stopped matching the schema',
      'problem': 'A handler starts returning total as a string while the document says integer. Every generated client breaks at parse time, and the docs still look correct.',
      'steps': [
        {
          'text': 'Add a contract test that calls the running service and validates the body against the schema in the document.',
          'code': 'const schema = doc.paths["/v1/orders/{id}"].get.responses["200"].content["application/json"].schema;\najv.validate(schema, body) || throw new Error("contract violation")',
          'lang': 'js',
        },
        {
          'text': 'Run it against a seeded environment and confirm the failure names the field and the expected type.',
          'code': 'total_cents: expected integer, got string ("4900")',
          'lang': 'text',
        },
        {
          'text': 'Fix the handler, not the document, because the document is the contract the clients were generated from.',
          'code': 'res.json({ total_cents: Math.round(total * 100) })',
          'lang': 'js',
        },
        {
          'text': 'Gate the pull request on the contract test so a type change cannot merge without a document change and a version decision.',
          'code': 'npm test -- contract   # required check',
          'lang': 'bash',
        },
      ],
      'final': 'The service and the document agree again, the test that caught it runs on every build, and a future type change has to be a deliberate, reviewed contract change.',
    },
    {
      'title': 'A document split across six teams that nobody could review',
      'problem': 'Each team owns a path file, the combined document is generated by a script nobody trusts, and a pull request shows a 3,000-line diff.',
      'steps': [
        {
          'text': 'Split by domain with explicit $ref entry points, one file per resource, and a root document that only composes.',
          'code': 'openapi.yaml -> paths/orders.yaml, paths/customers.yaml, components/schemas/*.yaml',
          'lang': 'yaml',
        },
        {
          'text': 'Bundle to a single file for publishing so consumers get one artifact with no external references.',
          'code': 'redocly bundle openapi.yaml -o dist/openapi.yaml',
          'lang': 'bash',
        },
        {
          'text': 'Make the bundle deterministic and commit it, so the diff shows only real changes.',
          'code': 'git diff --exit-code dist/openapi.yaml',
          'lang': 'bash',
        },
        {
          'text': 'Add CODEOWNERS per path file so the right reviewer is required for each domain.',
          'code': '/paths/orders.yaml @team-orders',
          'lang': 'text',
        },
      ],
      'final': 'Each team reviews its own file, the published artifact is one deterministic bundle, and the diff of a change is small enough to read.',
    },
    {
      'title': 'A breaking change that reached partners through a docs update',
      'problem': 'A field is marked required in a response schema, the generator emits a non-optional type, and every consumer\'s build fails after they regenerate.',
      'steps': [
        {
          'text': 'Run a diff between the released document and the branch to see exactly what changed semantically.',
          'code': 'oasdiff breaking --base dist/openapi.yaml --revision openapi.yaml',
          'lang': 'bash',
        },
        {
          'text': 'Reclassify: making a response field required is additive for the wire but breaking for generated typed clients.',
          'code': 'required added to a response field -> breaking for typed clients',
          'lang': 'text',
        },
        {
          'text': 'Keep the field optional in the response schema and enforce presence in a contract test instead.',
          'code': 'required: [id, status]   # total_cents stays optional in the schema',
          'lang': 'yaml',
        },
        {
          'text': 'Add the diff to CI with a rule that a breaking change needs a version bump and a changelog entry in the same pull request.',
          'code': 'oasdiff breaking base.yaml head.yaml || exit 1   # a breaking change fails the build',
          'lang': 'bash',
        },
      ],
      'final': 'The document stays compatible for typed clients, the intent is enforced by a test, and any future breaking diff has to carry a version bump and a changelog line.',
    },
  ],
  'mistakes': [
    {
      'title': 'A document nobody validates',
      'wrong': 'Write the YAML once, publish it to a docs site, and never run a tool against it again',
      'right': 'Lint in CI, validate live responses against the schema, and fail the build on drift',
      'why': 'An unvalidated document drifts within weeks, and every generated client and doc page inherits the error. Catch it by making the linter and the contract test required checks, and by reviewing the document in the same pull request as the behaviour change.',
    },
    {
      'title': 'Strict response schemas',
      'wrong': 'additionalProperties: false on a response, and every field marked required',
      'right': 'Strict on inputs, tolerant on outputs: allow extra properties and keep newly added response fields optional',
      'why': 'A strict response schema turns an additive server change into a breaking client build, which is the opposite of what the format is for. Catch it by diffing the document on every pull request and by treating required-list additions in responses as breaking for typed clients.',
    },
    {
      'title': 'One operationId for two operations',
      'wrong': 'Copy an operation block and leave operationId unchanged, or omit it entirely',
      'right': 'A unique, stable operationId per operation, in camelCase, reviewed like a public function name',
      'why': 'Generators use operationId as the method name, so duplicates overwrite each other and the client silently loses a method. Catch it with a linter rule, and by regenerating the client in CI so a collision fails the build.',
    },
    {
      'title': 'A global security requirement with no public exception',
      'wrong': 'Set security at the top level and leave the health and docs endpoints relying on it',
      'right': 'Apply security globally and set security: [] on the operations that must be public',
      'why': 'A generated client will demand credentials for endpoints that do not need them, and a gateway rule may reject the health check that your uptime monitor depends on. Catch it by testing the public endpoints without credentials and by asserting 401 and 403 in the contract tests.',
    },
    {
      'title': 'Generated code that is hand-edited',
      'wrong': 'Patch the generated client to add a header, then regenerate and lose the patch',
      'right': 'Wrap the generated client in your own thin transport layer and keep customisation there',
      'why': 'Generated output is replaced on every run, so a hand patch is a bug scheduled for the next regeneration. Catch it by regenerating in CI and failing on any diff, which makes hand edits impossible to merge.',
    },
  ],
  'interview': [
    {
      'q': 'What is the difference between OpenAPI and Swagger?',
      'a': 'OpenAPI is the specification format, currently at 3.1, maintained by the OpenAPI Initiative. Swagger was the original specification name and is now the tool family around it: Swagger UI renders a document, Swagger Editor edits one, Swagger Codegen generates from one. A document written for Swagger 2.0 uses a structure that OpenAPI 3.1 no longer accepts, which is why the version field matters when you copy an example.',
    },
    {
      'q': 'What does a minimal valid document need?',
      'a': 'The openapi version, an info block with a title and version, and a paths object. Servers, components, security, and tags are optional. In practice every real document also needs operationIds, response descriptions, and schemas, because generators and linters rely on them.',
    },
    {
      'q': 'How do you decide between design-first and code-first?',
      'a': 'Design-first when the contract is a product decision reviewed by consumers, which is usual for external APIs: the document is written, reviewed, and then implemented. Code-first when the document must never drift from the code and the team is small, at the cost of design review happening later and framework details leaking into the contract. Either works; mixing them without a rule does not.',
    },
    {
      'q': 'Why is additionalProperties: false risky on a response?',
      'a': 'It makes an additive server change a breaking change for any client that validates strictly, including generated typed clients. Inputs benefit from strictness because they catch typos; outputs benefit from tolerance because you want to add fields without a version bump. The same logic applies to marking a response field required.',
    },
    {
      'q': 'What does a linter catch that a contract test cannot, and the reverse?',
      'a': 'The linter checks the document itself: missing operationIds, undescribed responses, examples that do not validate, house style rules. The contract test checks reality: it calls the running service and validates the response, catching a handler that returns the wrong type. Neither covers the other, so both belong in CI.',
    },
    {
      'q': 'A generated client is missing a parameter developers need. Where do you look?',
      'a': 'First the document: is the parameter declared on that operation, with the right name, location, and schema? Then the generator version and its options, since some generators ignore parameters declared only at the path level. Fix the document rather than the generated code, regenerate, and add a lint rule so an undocumented parameter cannot reappear.',
    },
    {
      'q': 'How do you model a oneOf with a discriminator?',
      'a': 'Declare oneOf with the candidate schemas, add a discriminator with the propertyName and a mapping from each value to its schema, and mark the property required in every candidate. That lets validators and generators switch on the value instead of trying every branch, which produces far better typed clients than a bare oneOf.',
    },
    {
      'q': 'How would you roll out a v2 of a large document without breaking consumers?',
      'a': 'Keep v1 and v2 in the same repository with separate paths or a server-level version, generate a client per version, and publish a changelog from the document diff. Mark v1 operations deprecated in the description, add the sunset date, and keep the v1 schemas frozen except for additive changes. Only remove v1 after measured client traffic stops.',
    },
    {
      'q': 'Design the contract workflow for twelve teams owning one public API.',
      'a': 'Split the document by domain with $ref entry points and CODEOWNERS per file, bundle deterministically for publishing, and require a lint plus a breaking diff on every pull request. Generate clients from the bundle, run contract tests against staging, and keep one changelog generated from the diff. The root document composes and nothing else, so no team can silently change another team\'s paths.',
    },
    {
      'q': 'What is the cost of an inaccurate document?',
      'a': 'Every consumer inherits the error: generated clients with the wrong types, doc pages that mislead, mock servers that return shapes the real service never sends, and reviewers who approve a break because the diff looked harmless. The cost compounds because the document is the source everyone trusts, so one wrong schema produces many wrong decisions.',
    },
  ],
  'practice': [
    {
      'task': 'Write an OpenAPI document for a two-endpoint API, lint it, and generate a typed client.',
      'good': 'Every operation has a unique operationId and documented error responses, the linter passes at error severity, and the generated client can call both endpoints without hand-written types.',
    },
    {
      'task': 'Add a contract test that validates a live response against the document, then break the handler on purpose.',
      'good': 'The test names the field and the expected type, fails the build, and passes again once the handler is fixed rather than the document.',
    },
    {
      'task': 'Add a breaking-change diff to CI and prove it with a required response field and a removed parameter.',
      'good': 'Both changes fail the check with a readable message, an additive optional field passes, and a version bump plus changelog entry makes the breaking change acceptable.',
    },
  ],
  'next': [
    ['OpenAPI Specification 3.1', 'https://spec.openapis.org/oas/v3.1.0.html'],
    ['OpenAPI learn', 'https://learn.openapis.org/'],
    ['Spectral: linting for OpenAPI', 'https://github.com/stoplightio/spectral'],
    ['OpenAPI Generator', 'https://openapi-generator.tech/'],
    ['oasdiff: breaking change detection', 'https://github.com/oasdiff/oasdiff'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a platform API with partner integrations',
    'context': 'This is an illustrative pattern for a B2B platform whose API is used by partner systems that integrate once and rarely change, not a report about a named company. The document is the product surface: partners read it, generate clients from it, and file bugs against it. That makes document accuracy a support cost and a sales asset at the same time.',
    'flow': [
      {
        'step': 'A product change starts as a document diff in a pull request, reviewed by the partner solutions team before any code exists.',
        'code': 'openapi.yaml: new field total_cents (optional) + deprecation note on total',
        'lang': 'yaml',
      },
      {
        'step': 'CI lints the document, generates the TypeScript and Python clients, and fails if the committed output differs.',
        'code': 'spectral lint && openapi-generator generate && git diff --exit-code clients/',
        'lang': 'bash',
      },
      {
        'step': 'A contract test calls staging and validates every documented response against the schema.',
        'code': 'ajv.validate(schema, body) -> 200 items[0].total_cents: integer',
        'lang': 'js',
      },
      {
        'step': 'The published docs are the bundled document, and a changelog generated from the diff goes to partner channels.',
        'code': 'redocly bundle openapi.yaml -o dist/openapi.yaml',
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'Partners report a field the docs promise but the API never returns.',
        'why': 'The document was written ahead of the handler and the field was dropped during implementation, with no contract test to catch the gap.',
        'fix': 'Validate live responses against the schema in CI, and require the contract test to pass before the pull request merges.',
      },
      {
        'what': 'Every partner build breaks after a docs release.',
        'why': 'A response field was marked required in the schema, so generated typed clients changed from optional to non-optional.',
        'fix': 'Keep response schemas tolerant, treat required-list additions as breaking for typed clients, and gate the change on a diff plus a version decision.',
      },
      {
        'what': 'A generated client is missing an endpoint after a release.',
        'why': 'Two operations shared an operationId, so the generator overwrote one method with the other.',
        'fix': 'Enforce unique operationIds with a linter rule at error severity, and fail the build when the generated client loses a method.',
      },
    ],
    'question': 'Who owns the document as a product surface, and which team signs off when a schema change would force partners to regenerate?',
  },
  {
    'title': 'Sector deployment pattern: a bank exposing a documented internal API',
    'context': 'This is an illustrative pattern for a bank whose mobile, web, and partner channels all consume one documented internal API, not a report about a named institution. The document feeds security review, so the security schemes and error responses are audited alongside the code. Every generated client is reviewed, which makes document quality a release dependency.',
    'flow': [
      {
        'step': 'Security schemes and scopes are declared once, and every operation states which scope it needs.',
        'code': 'security: [{ oauth: [accounts:read] }]   # per operation',
        'lang': 'yaml',
      },
      {
        'step': 'A gateway enforces the scopes from the same document, so the contract and the policy cannot diverge.',
        'code': 'gateway.policy <- openapi.yaml securitySchemes',
        'lang': 'text',
      },
      {
        'step': 'Error responses are documented per operation, including 401, 403, 409, and 429 with their problem schemas.',
        'code': "'429': { $ref: '#/components/responses/TooManyRequests' }",
        'lang': 'yaml',
      },
      {
        'step': 'The document is signed and published per release, and clients are generated from the signed artifact.',
        'code': 'dist/openapi.yaml.sig -> clients build',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A mobile client sends a request the gateway rejects with 403 and shows a generic error.',
        'why': 'The scope requirement was documented in prose but not declared on the operation, so the generated client had no way to know it needed a different token.',
        'fix': 'Declare the required scope on every operation, generate the client from that, and document the 403 body so the app can prompt for re-consent.',
      },
      {
        'what': 'A release ships an endpoint that is not in the reviewed document.',
        'why': 'The handler was added code-first while the document was maintained by hand, and nothing compared the two.',
        'fix': 'Add a drift check that regenerates or compares the document on every build and fails on a diff, so an undocumented endpoint cannot deploy.',
      },
      {
        'what': 'A rate limit change surprises partners after an incident.',
        'why': 'The 429 response and its headers were undocumented, so partners had no contract to build against.',
        'fix': 'Document the 429 with its Retry-After and rate-limit headers, include it in the changelog, and test it so the documented behaviour is the real one.',
      },
    ],
    'question': 'When the gateway policy and the document disagree, which one is authoritative, and how is that enforced?',
  },
]

PROJECTS = [
  {
    'title': 'A linted document with a generated client',
    'brief': 'Write a document for a two-endpoint API, lint it with house rules, and generate a typed client you can actually use.',
    'time': 'One weekend',
    'stack': 'OpenAPI 3.1, Spectral, openapi-typescript or OpenAPI Generator, a small server',
    'steps': [
      {
        'text': 'Write the document with components for schemas, parameters, and responses, and unique operationIds.',
        'code': 'components: { schemas: {Order, OrderPage, Problem}, parameters: {Limit} }',
        'lang': 'yaml',
      },
      {
        'text': 'Add a Spectral ruleset with three house rules, one of them about money fields.',
        'code': 'money-fields-cents: amount|total|price must be integer',
        'lang': 'yaml',
      },
      {
        'text': 'Generate the client and call both endpoints from a script.',
        'code': 'npx openapi-typescript openapi.yaml -o src/api.d.ts',
        'lang': 'bash',
      },
      {
        'text': 'Add a CI job that lints, regenerates, and fails on any diff in the generated output.',
        'code': 'spectral lint && git diff --exit-code src/api.d.ts',
        'lang': 'bash',
      },
    ],
    'done': [
      'The linter passes at error severity with the house rules enabled.',
      'The generated client covers every documented operation and parameter.',
      'Hand-editing generated output fails CI.',
      'The document is the only place response shapes are described.',
    ],
    'learn': 'A document plus a linter plus generation is a contract with teeth. You will have the pipeline that makes the document worth trusting.',
  },
  {
    'title': 'A contract test against a live service',
    'brief': 'Validate real responses against the document on every build, and prove the test catches a wrong type.',
    'time': 'A weekend',
    'stack': 'Any server, a JSON Schema validator, a seeded test database',
    'steps': [
      {
        'text': 'Load the document, resolve the response schema per operation, and compile a validator.',
        'code': 'const validate = ajv.compile(schemaFor("/v1/orders/{id}", "get", 200))',
        'lang': 'js',
      },
      {
        'text': 'Seed one record with edge values: a large total, a null optional field, and an unusual currency.',
        'code': '{ total_cents: 999999999, placed_at: null, currency: "INR" }',
        'lang': 'json',
      },
      {
        'text': 'Break the handler on purpose and confirm the failure names the field and the expected type.',
        'code': 'total_cents: expected integer, got string',
        'lang': 'text',
      },
      {
        'text': 'Make the test a required check on the pull request that changes the handler.',
        'code': 'required check: contract',
        'lang': 'text',
      },
    ],
    'done': [
      'A wrong type in a response fails the build with the field named.',
      'Edge values pass, including a null optional field.',
      'The test runs against the real server, not a mock of the document.',
      'The check is required, so the failure blocks the merge.',
    ],
    'learn': 'The document is only true when something compares it to reality. You will have that comparison running on every build.',
  },
  {
    'title': 'A breaking-change gate with a changelog',
    'brief': 'Add a document diff to CI that blocks breaking changes unless the pull request carries a version bump and a changelog entry.',
    'time': 'A weekend',
    'stack': 'oasdiff, GitHub Actions, a committed published bundle',
    'steps': [
      {
        'text': 'Publish a deterministic bundle on release and use it as the base for every diff.',
        'code': 'redocly bundle openapi.yaml -o dist/openapi.yaml',
        'lang': 'bash',
      },
      {
        'text': 'Run a breaking diff against the base on every pull request.',
        'code': 'oasdiff breaking --base dist/openapi.yaml --revision openapi.yaml',
        'lang': 'bash',
      },
      {
        'text': 'Require a version bump and a changelog line when the diff reports a break.',
        'code': 'if breaking: require info.version bump + CHANGELOG-API.md entry',
        'lang': 'text',
      },
      {
        'text': 'Prove it with two pull requests: one additive that passes, one breaking that fails until versioned.',
        'code': 'additive -> pass | required response field -> fail -> bump -> pass',
        'lang': 'text',
      },
    ],
    'done': [
      'A removed or retyped field fails CI with the field named.',
      'An additive optional field passes without a version bump.',
      'A breaking change passes only with a version bump and a changelog entry.',
      'The published bundle is deterministic, so the diff shows only real changes.',
    ],
    'learn': 'Compatibility becomes a rule a machine enforces, not a promise people remember. You will have the gate and the changelog that consumers can actually read.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Schemas, components, and $ref': {
      'svg': chain([
        {'t': 'Domain object', 's': 'an order as the business sees it', 'f': 'fails here: the schema copies the database table instead'},
        {'t': 'Component schema', 's': 'named once in components/schemas', 'f': 'fails here: two endpoints define the same object twice and drift'},
        {'t': '$ref from paths', 's': 'operations point at the component', 'f': 'fails here: a copy-pasted inline schema goes stale'},
        {'t': 'Validation', 's': 'required, formats, patterns, enums', 'f': 'fails here: required is added to a response and breaks typed clients'},
        {'t': 'Generated client', 's': 'types derived from the schema', 'f': 'fails here: additionalProperties false makes additive change breaking'},
      ]),
      'caption': 'One named schema, referenced everywhere, is what makes a document consistent and a client predictable.',
      'steps': steps(*(
        ('Domain object', 'defines the fields and their meaning, with units in the names', 'the properties and which are required', 'a schema that mirrors the table leaks internal columns into a public contract'),
        ('Component schema', 'holds the single definition other parts of the document reference', 'a named schema other files can $ref', 'two copies of the same object diverge the first time one is edited'),
        ('$ref from paths', 'points each operation at the shared definition', 'the same shape in every response that returns it', 'an inline copy drifts silently because nothing compares it to the component'),
        ('Validation', 'expresses required fields, formats, patterns, and enums', 'a schema a validator and a generator both understand', 'marking a response field required is additive on the wire but breaking for typed clients'),
        ('Generated client', 'turns the schema into types in the consumer language', 'compiled types that match the contract', 'additionalProperties false turns every new server field into a client build failure'),
      )),
    },
    'Keeping the document and the API in step': {
      'svg': chain([
        {'t': 'Behaviour change', 's': 'a new field, code, or rule', 'f': 'fails here: the change is merged without touching the document'},
        {'t': 'Document edit', 's': 'same pull request, reviewed', 'f': 'fails here: the document is owned by another team and waits'},
        {'t': 'Lint and diff', 's': 'style rules plus a breaking check', 'f': 'fails here: the diff base is stale so nothing looks changed'},
        {'t': 'Generation', 's': 'clients and docs rebuilt', 'f': 'fails here: committed output is hand-edited and the diff hides it'},
        {'t': 'Contract test', 's': 'live response validated', 'f': 'fails here: the test runs against a mock instead of the service'},
      ]),
      'caption': 'The five places a document drifts, and the check that closes each one.',
      'steps': steps(*(
        ('Behaviour change', 'starts in code or in the document, but both must end up in the same commit', 'a pull request touching both', 'a handler merged alone leaves the document describing an API that no longer exists'),
        ('Document edit', 'updates the contract with the reviewer who owns that domain', 'a reviewed schema change', 'a document owned by a team that is not shipping becomes a queue and then a lie'),
        ('Lint and diff', 'checks style and compares against the published base', 'a pass or a named break', 'a stale base makes a breaking change look additive'),
        ('Generation', 'rebuilds clients and docs from the document', 'regenerated output committed or published', 'hand-edited generated code hides the drift until the next regeneration wipes it'),
        ('Contract test', 'validates real responses against the schema', 'a failing field name when reality and document disagree', 'a test against a mock proves the document matches itself, not the service'),
      )),
    },
  },
}

VIDEOS = {
  'The document, not the tool': {
    'id': 'X7K2lW71YVg',
    'title': 'Open API Initiative - OpenAPI Spec v3 Introduction',
    'channel': 'Pablo FM',
    'length': 'overview',
    'views': '1.1k',
    'why': 'A short introduction to the document structure and its purpose. Use it for orientation, then read the 3.1 specification for the rules.',
  },
  'Paths, operations, and parameters': {
    'id': '6kwmW_p_Tig',
    'title': 'OpenAPI 3.0: How to Design and Document APIs with OpenAPI Specification 3.0',
    'channel': 'SmartBear',
    'length': 'walkthrough',
    'views': '394k',
    'why': 'A full walkthrough of paths, operations, and parameters from the vendor behind Swagger. Note that it targets 3.0, so check 3.1 differences before copying.',
  },
  'Schemas, components, and $ref': {
    'id': 'mBYKFTbkM8c',
    'title': 'Getting the most out of OpenAPI - a conversation with Phil Sturgeon',
    'channel': 'Zuplo',
    'length': 'conversation',
    'views': '156',
    'why': 'A practitioner talking about what makes documents useful in practice, including reuse and naming. Good for the judgement calls a spec cannot make.',
  },
  'Bodies, media types, and examples': {
    'id': 'sD5vpLl09vg',
    'title': 'What is the use of Accept and Content-Type Headers in HTTP Request?',
    'channel': 'Software Interviews Prep',
    'length': 'explainer',
    'views': '2',
    'why': 'Short and specific about the two headers that decide which media type block a body belongs to. Enough to fix the most common content-map mistake.',
  },
  'Security schemes and scopes': {
    'id': 'tEUIsc6skJQ',
    'title': "Not your Uncle's Auth: OAuth2.1 and Other Updates in Securing Your API",
    'channel': 'OpenAPI Initiative',
    'length': 'talk',
    'views': '1.3k',
    'why': 'Covers how security schemes are described and what is changing in OAuth 2.1. Useful before writing a securitySchemes block you will have to live with.',
  },
  'Linting and contract tests': {
    'id': 'j7csiC2NUHc',
    'title': 'Level up API Governance with OpenAPI',
    'channel': 'Tyk API Management',
    'length': 'talk',
    'views': '25',
    'why': 'Frames linting as governance rather than style policing, which is the argument you need when proposing house rules to a team.',
  },
  'Generating clients and servers': {
    'id': '6K21-vAcrDE',
    'title': 'How to Use OpenAPI Generator Maven Plugin to Generate Code',
    'channel': 'Khanh Nguyen J',
    'length': 'tutorial',
    'views': '385',
    'why': 'A concrete generation setup in a build pipeline. The workflow transfers even if you never use Maven.',
  },
  'Keeping the document and the API in step': {
    'id': 'DhLj2pCrA1U',
    'title': 'API-First vs Code-First With OpenAPI: Which is the Best Approach?',
    'channel': 'florianjsx',
    'length': 'explainer',
    'views': '1.7k',
    'why': 'Lays out both workflows and their costs, which is the decision you actually have to make. Watch it before promising design-first to a team that annotates.',
  },
}
C = []

C.append({
 "name": "Documentation UI: Swagger UI and Redoc",
 "lang": "yaml",
 "body": "The document is the contract, and the UI is a rendering of it, which is why the choice of renderer matters less than what the document contains. Swagger UI is the interactive one: it lists the operations, builds a form from the schema, and lets a reader send a real request with a real token, which makes it the right tool for an internal team trying an endpoint. Redoc is the reading one: it renders the whole document as a single navigable page with the schemas inline and a three panel layout, which makes it the right tool for a partner who needs to understand the API rather than poke it. Both read the same OpenAPI file, so the decision is about audience rather than about capability, and serving both is cheap. The details that decide whether the UI is useful: a server entry per environment so the try it out button does not point at production, an authentication scheme declared so the authorize button appears, examples on the schemas so the form is prefilled with something realistic, and tags with descriptions so the operation list is grouped rather than alphabetical. Then the access question, because a UI with a try it out button is a live client, so it belongs behind the same authentication as the API or it should be restricted to a network. The mistake people make is publishing the UI with no server entry and no security scheme, so every reader gets a form that cannot authenticate and a try it out that fails, which teaches them the document is unreliable.",
 "code": """# one document, two renderers, and a server entry per environment
openapi: 3.1.0
info:
  title: Orders API
  version: 2.3.0
servers:
  - url: https://api.example.com
    description: production
  - url: https://api.staging.example.com
    description: staging
security:
  - bearerAuth: []
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
paths:
  /orders:
    get:
      tags: [Orders]
      summary: List orders for the caller
      parameters:
        - name: status
          in: query
          schema: { type: string, enum: [placed, paid, shipped] }
          example: paid
      responses:
        "200":
          description: a page of orders
          content:
            application/json:
              schema: { $ref: "#/components/schemas/OrderPage" }
              example:
                data: [{ id: "o-1041", status: "paid", totalCents: 4200 }]
                nextCursor: null

# Swagger UI: interactive, good for the team trying an endpoint
# docker run -p 8080:8080 -e SWAGGER_JSON=/spec/openapi.yaml \\
#   -v "$PWD:/spec" swaggerapi/swagger-ui

# Redoc: a single navigable page, good for a partner reading the API
# npx @redocly/cli preview-docs openapi.yaml
# npx @redocly/cli build-docs openapi.yaml -o public/api.html""",
})

C.append({
 "name": "Callbacks and webhooks in the contract",
 "lang": "yaml",
 "body": "A webhook is part of your API contract even though the direction is reversed, and OpenAPI describes it with callbacks: an operation declares that after a request, the server will call a URL the client supplied, and the callback describes the request the server will send. The shape is a path expression keyed by a runtime expression that points at where the callback URL lives, usually in the request body, and under it a normal path item with methods, bodies and responses. That is what makes a webhook reviewable, because the payload the partner will receive is in the same document as the endpoint that registers it, and a change to the event shape shows up in the same diff. The details that make it usable: the event envelope with an id, a type and a created timestamp, a signature header declared as a parameter, and a documented retry and delivery policy, since a receiver needs to know whether to expect a retry and how to deduplicate. Then the operational half, which the document cannot enforce: an idempotency key in the envelope, a test event the partner can trigger, and a delivery log the partner can read. The mistake people make is documenting the registration endpoint and leaving the event payload to a wiki page, so the payload drifts from the contract and the partner discovers the change in production.",
 "code": """openapi: 3.1.0
info:
  title: Orders API
  version: 2.3.0
paths:
  /webhooks:
    post:
      summary: Register a webhook endpoint
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [url, events]
              properties:
                url: { type: string, format: uri }
                events:
                  type: array
                  items: { type: string, enum: [order.paid, order.shipped, order.refunded] }
      responses:
        "201": { description: registered }
      callbacks:
        orderEvent:
          "{$request.body#/url}":
            post:
              summary: an order event delivered to the registered URL
              parameters:
                - name: X-Signature
                  in: header
                  required: true
                  schema: { type: string }
                  description: HMAC-SHA256 of the timestamp and the raw body
                - name: X-Event-Id
                  in: header
                  required: true
                  schema: { type: string }
                  description: stable id, use it to deduplicate a redelivery
              requestBody:
                required: true
                content:
                  application/json:
                    schema:
                      type: object
                      required: [id, type, created, data]
                      properties:
                        id: { type: string }
                        type: { type: string, enum: [order.paid, order.shipped, order.refunded] }
                        created: { type: integer, description: unix seconds }
                        data:
                          type: object
                          properties:
                            orderId: { type: string }
                            amountCents: { type: integer }
              responses:
                "2XX":
                  description: received, the sender stops retrying
                "410":
                  description: the endpoint is gone, the sender disables it""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "A published UI with no server entry and no security scheme",
  "wrong": "The documentation site is published with the spec as generated, so every reader gets a try it out form that points at localhost and cannot authenticate.",
  "right": "A servers list with one entry per environment, a declared security scheme so the authorize button appears, and examples on the schemas so the form is prefilled.",
  "why": "The UI is a live client, and an unusable one teaches readers that the document is unreliable. They then stop reading it and ask a person instead, which is the cost the document was meant to remove.",
 },
])

PAGE["interview"].extend([
 {"q": "Swagger UI or Redoc, and how do you decide?",
  "a": "By the audience. Swagger UI is interactive, so it suits an internal team that wants to send a request and see a response. Redoc renders the whole document as one navigable page with schemas inline, which suits a partner reading the API. Both read the same OpenAPI file, so serving both costs almost nothing."},
 {"q": "How do you document a webhook in OpenAPI?",
  "a": "With a callback on the operation that registers it: the callback key is a runtime expression pointing at the URL in the request body, and under it a normal path item describes the request the server will send, with the signature header, the event envelope and the responses. That keeps the event payload in the same document and the same diff as the endpoint that registers it."},
])

INTERVIEW_KINDS.extend(["practical", "practical"])
