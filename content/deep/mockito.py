from diagrams import chain, steps

PAGE = {
  'title': 'Mockito',
  'standfirst': 'Mockito is the mock object library most Java teams reach for. Learn what a mock actually replaces, how stubbing and verification differ, and the failure messages that tell you which one you got wrong.',
  'what': {
    'plain': 'Mockito creates stand-in objects for the collaborators a class depends on, records how those stand-ins were called, and lets a test assert on those calls. A test builds the object under test, hands it mocks for everything else, states what each mock should return, runs one method, and checks the result or the interactions. It runs in the same JVM as the test with no container, no database and no network, which is why a Mockito test takes milliseconds. Since Java 21 and recent JUnit 5 releases, Mockito also handles static and constructor mocking without a separate inline artefact.',
    'picture': 'A PaymentService needs a gateway, a repository and a clock. The test creates three mocks, stubs the repository to return an order, stubs the gateway to return a captured payment, and runs pay(). It then asserts the returned receipt and verifies that the gateway was charged once with the right amount. Nothing touched the network. When the test fails, the message says either "expected 125000 but was 1250" or "wanted 1 invocation but got 2", and those two messages mean very different things.',
    'aside': 'Mockito is a tool for the boundaries. When a test needs five mocks to exercise one method, the method has five dependencies and the design, not the test, is the problem.',
  },
  'why': {
    'problem': 'A service that talks to a payment gateway, a database and a message broker cannot be tested quickly if the test uses all three. The test becomes slow, flaky and dependent on state nobody controls, so it stops being run. Mockito exists to cut those dependencies out of the unit test while keeping the interaction visible: you can prove not just that the code returned the right value, but that it sent one request with the right idempotency key. That second kind of assertion is often the actual requirement.',
    'before': 'Before Mockito, Java teams hand-wrote stub classes: one class per collaborator, per test scenario, with setters for the canned answers. EasyMock introduced record-and-replay expectations, which were strict and brittle. Mockito (2007) made stubbing a plain method call and verification a separate, explicit step, which is why it spread so quickly. JUnit 5 and Mockito 5 are now the default pairing in Spring projects, and the `mockito-junit-jupiter` extension removes most of the setup boilerplate.',
    'aside': 'The most common Mockito mistake is not a wrong matcher. It is testing the mock instead of the class: an assertion that the code called the thing you told it to call, with nothing proving the outcome.',
  },
  'concepts': [
    {
      'name': 'Mockito and the test double taxonomy',
      'body': r"""A dummy is passed but never used. A stub returns canned answers. A fake is a working but simplified implementation. A spy wraps a real object and records calls while keeping its behaviour. A mock is a stub that also lets you assert on interactions. Mockito blurs the last three on purpose: mock() gives a blank object, spy() wraps a real one, and verification works on both, so the class name in the test tells you nothing about which kind of double you have.

The distinction that matters in review is what the test asserts. If it asserts a return value, the double is a stub, and a hand-written fake would often be clearer and more reusable. If it asserts a call, the double is a mock, and the test is now coupled to the interaction, which is only acceptable when the interaction is the requirement: an email sent, a charge attempted, a message published. A test that asserts a call because the call was convenient is a test that will fail on the next refactor without a bug existing.

A worked case: one PaymentGateway double used three ways in three tests, as a stub that returns a captured charge, as a spy that keeps the real validation and stubs only the network call, and as a mock whose call count is the assertion. The mistake this prevents: calling every double a mock and then asserting interactions everywhere, so the suite tests the shape of the code rather than its behaviour and every refactor is expensive.""",
      'code': r"""// stub: only the return value matters
var repo = mock(OrderRepository.class);
when(repo.find("o-9")).thenReturn(new Order("o-9", 125000));
var service = new PaymentService(repo, gateway, clock);
assertThat(service.total("o-9")).isEqualTo(125000);

// mock: the interaction is the requirement
verify(gateway).charge(argThat(req -> req.amount() == 125000));""",
      'lang': 'java',
    },
    {
      'name': 'Stubbing with when, thenReturn, and argument matchers',
      'body': r"""when(mock.method(args)).thenReturn(value) programs a response. thenThrow, thenAnswer and thenCallRealMethod cover errors, computed answers and partial behaviour. Chained values are consumed in order, which is how a test models "fails once, then succeeds" without a state machine. Argument matchers replace literals: any(), eq(), anyString(), anyList(), argThat(predicate), with eq() needed for a literal that sits beside a matcher.

The rule that trips everyone: if one argument uses a matcher, every argument must. Mixing a raw value with any() throws InvalidUseOfMatchersException, and the message points at the last call rather than the mistake. For spies and void methods, doReturn(value).when(spy).method() is the form that does not invoke the real method while the stub is being set up. Stub only the calls the test actually makes: an unused stub is a lie about what the code needs, and with strict stubs it is also a failure.

A worked case: a retry path where the first call throws and the second returns, written as a chained thenThrow().thenReturn(), with a captor on the argument to prove the second attempt carried the same idempotency key. The mistake this prevents: stubbing the method the code calls internally instead of the collaborator it calls, which leaves the real network call in place and turns a unit test into a flaky integration test.""",
      'code': r"""when(gateway.charge(any())).thenThrow(new GatewayTimeout())
                              .thenReturn(new Capture("pay_2"));

when(repo.find(eq("o-9"))).thenReturn(order);
when(repo.find(argThat(id -> id.startsWith("o-")))).thenAnswer(inv ->
    new Order(inv.getArgument(0), 1000));

// every argument a matcher, or none of them
when(gateway.charge(any(), eq("INR"))).thenReturn(capture);""",
      'lang': 'java',
    },
    {
      'name': 'Verification: times, never, and order',
      'body': r"""verify(mock).method(args) asserts exactly one call with those arguments. times(n), never(), atLeast(n), atMost(n) and only() adjust the count; inOrder(first, second) asserts a sequence across several mocks; timeout(ms) and after(ms) exist for asynchronous code that calls back on another thread. Verification is the right assertion when the requirement is an effect you cannot observe through a return value: an email queued, a message published, a charge attempted.

It is the wrong assertion when a return value would prove the same thing, because a value assertion survives a refactor and a call assertion does not. The two strictness tools deserve care as well: verifyNoInteractions(mock) asserts the collaborator was never touched, and verifyNoMoreInteractions(mock) asserts that everything it did was already verified, which fails on any incidental call and makes a test brittle for no benefit. Use the first freely, the second only where the whole interaction set is genuinely part of the contract.

A worked case: a service that should send exactly one email, verified with times(1) on the mailer and never() on the SMS sender, with the argument checked by a captor so the test proves who the mail went to rather than only that something happened. The mistake this prevents: verifying every call a collaborator received, which turns an implementation detail into a requirement and breaks the test on the next harmless change.""",
      'code': r"""verify(gateway, times(1)).charge(any());
verify(gateway, never()).refund(any());
verify(mailer, timeout(500)).send(argThat(m -> m.to().equals("a@example.com")));

var order = inOrder(repo, gateway);
order.verify(repo).save(any());
order.verify(gateway).charge(any());""",
      'lang': 'java',
    },
    {
      'name': 'Spies, partial mocks, and when not to use them',
      'body': r"""A spy wraps a real object: unstubbed methods run their real implementation, and stubbed ones return what you programmed. That makes a spy the tool for a legacy class where one method does real work and another reaches the network. Partial mocks with doReturn(value).when(spy) exist because when(spy.method()) would call the real method while the stub is being set up, which for a method with side effects means the side effect happens before the test begins.

A spy is also the double most likely to mislead. It runs real code, so a spy on a class that writes files, sends mail or mutates a shared cache does all of that during the test. It needs the inline mock maker to spy on final classes and final methods, and it hides the fact that the class has two responsibilities. My rule is that a spy is a signal: the class is doing two things and one of them should be extracted, so use the spy as a temporary measure while refactoring rather than as the permanent design.

A worked case: a report builder that formats and also writes to S3, spied so formatting stays real and the write is stubbed, with a comment naming the extraction that will remove the spy. The mistake this prevents: a suite full of spies on classes that touch the world, which passes locally, fails in CI when the credentials are absent, and never gets refactored because the tests depend on the current shape.""",
      'code': r"""var repo = spy(new InMemoryOrders());
doReturn(0).when(repo).count();        // doReturn first: when() would call it

// the signal that a refactor is due
var service = spy(new ReportService(repo, renderer, mailer));
doNothing().when(service).send(any());   // service is doing rendering AND sending""",
      'lang': 'java',
    },
    {
      'name': 'Argument captors and asserting on captured values',
      'body': r"""An ArgumentCaptor records the argument a mock received so the test can assert on it afterwards. That matters when the value is built inside the code under test: a request object carrying an idempotency key, a timestamp, a computed total, an audit entry. You declare a captor for the type, pass capture() where the argument goes, call verify, then read getValue() or getAllValues() and assert the fields that carry meaning.

Use a captor when the assertion is about the content of a constructed object, and an inline matcher when the assertion is about one property that eq() or argThat() can express. Capturing to re-verify what a matcher could have asserted adds two lines and hides the intent. Captors are also the clean way to assert on a collection argument, where the count and the order are part of the requirement, and to assert that a value is not null before reading a field from it, which is where a bare matcher gives a NullPointerException instead of a useful failure.

A worked case: a payment call whose argument is a request object, captured so the test can assert the amount in minor units, the currency and the idempotency key, rather than only that some object was passed. The mistake this prevents: asserting that the method was called with any() and calling the test done, which passes when the amount is wrong, when the currency is missing and when the idempotency key changes on every retry.""",
      'code': r"""var captor = ArgumentCaptor.forClass(ChargeRequest.class);
verify(gateway).charge(captor.capture());

var sent = captor.getValue();
assertThat(sent.amount()).isEqualTo(125000);
assertThat(sent.currency()).isEqualTo("INR");
assertThat(sent.idempotencyKey()).isEqualTo("o-9");   // built inside the service""",
      'lang': 'java',
    },
    {
      'name': 'Mocking static methods and constructors',
      'body': r"""Static methods and constructors are mocked through the inline mock maker, which is the default from Mockito 5 and available earlier through the mockito-inline artifact. mockStatic(Foo.class) returns a MockedStatic scoped to a try-with-resources block, so the mock is closed and the real behaviour restored when the block exits; mockConstruction(Foo.class) intercepts new inside the block and hands back a controllable instance. Both are legitimate for code you cannot inject: a static utility that reads a clock, a client constructed with new inside a method, a vendor SDK with a static singleton.

Both are a smell in your own code. A static call you need to mock is a dependency you could have passed in, and a constructor you need to intercept is usually a factory you could have injected. The scoping matters in more than style: a static mock is global to the JVM while it is open, so a parallel test run in the same JVM can see it, and an unclosed MockedStatic leaks into the next test in the class.

A worked case: a service that calls Instant.now() through a static utility, with a static mock that fixes the clock to one instant so the test can assert the expiry it writes. The mistake this prevents: mocking your own static helper because it was quicker than adding a constructor parameter, and then having a test suite that cannot run in parallel and a class that cannot be tested without the mock maker.""",
      'code': r"""try (var clock = mockStatic(Instant.class)) {
    clock.when(Instant::now).thenReturn(Instant.parse("2026-03-01T10:00:00Z"));
    assertThat(service.expiresAt()).isEqualTo(Instant.parse("2026-03-01T10:30:00Z"));
}

try (var construction = mockConstruction(HttpClient.class,
        (mock, ctx) -> when(mock.send(any())).thenReturn(response))) {
    new LegacyClient().call();      // the new inside is intercepted
}""",
      'lang': 'java',
    },
    {
      'name': 'Common Mockito errors: unnecessary stubbing and strictness',
      'body': r"""Mockito's default strictness, applied by the Mockito extension, catches two things: a stub the test never uses (UnnecessaryStubbingException) and a stub that would fail if the code called it (PotentialStubbingProblem). Both are useful signals and both get silenced instead of fixed. An unnecessary stub usually means the test asserts a different path than its author believed, or the stub is left over from a copy of another test. A stubbing problem usually means the code calls the mock with arguments the stub did not expect, which is a real difference in behaviour rather than a test annoyance.

The third error is UnfinishedStubbingException, and its cause is a bug in the test: when() was called with a mock method inside its argument list, so Mockito saw a nested stubbing call and lost track of the outer one. The fix is to compute the argument before the when() call. lenient() exists for genuine cases, such as a shared setup method that stubs for several tests, and using it to silence a warning turns a check into a habit.

A worked case: a test with three stubs where the code path uses one, so two are unnecessary; the correct response is to delete them, and the deletion reveals that the test never exercised the branch it claims. The mistake this prevents: adding lenient() at the class level after the first failure, which disables the check for every test in the file and hides the next real problem.""",
      'code': r"""// UnnecessaryStubbingException: this stub is never used by the code path under test
when(repo.find(any())).thenReturn(order);       // remove it, or assert the path that uses it

// UnfinishedStubbingException: a mock call inside the argument list
when(repo.find(gateway.id())).thenReturn(order);   // fix: stub gateway.id() first

// last resort, never a habit
lenient().when(repo.count()).thenReturn(0);""",
      'lang': 'java',
    },
    {
      'name': 'Mockito in a Spring Boot test suite',
      'body': r"""Spring Boot has two different jobs and they want different tools. A unit test of a service uses @ExtendWith(MockitoExtension.class) with @Mock fields and @InjectMocks, starts no Spring context, and runs in milliseconds. A slice test of a controller uses @WebMvcTest with @MockitoBean (the current name; older code uses @MockBean) and starts a thin context to prove routing, serialisation and validation. A full @SpringBootTest is for wiring: does the context start, does the bean graph resolve.

Mixing them is how suites become slow. A @SpringBootTest with five mocks usually wanted to be a plain unit test, and the context it starts costs seconds per test class whether or not the test needs it. The practical split is one full-context test per application, slices for the web and persistence layers, and unit tests for everything with logic. The other mistake is injecting mocks into a context test and then asserting on the mock, which tests the test rather than the wiring.

A worked case: an order service tested with a mocked repository and clock as a plain unit test, the controller tested with @WebMvcTest and a mocked service, and one context test that proves the application starts with the real beans. The mistake this prevents: a suite that takes twenty minutes because every logic test boots Spring, so developers stop running it before pushing.""",
      'code': r"""@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {
  @Mock OrderRepository repo;
  @Mock Gateway gateway;
  @InjectMocks PaymentService service;      // constructor injection, no context
}

@WebMvcTest(PaymentController.class)
class PaymentControllerTest {
  @MockitoBean PaymentService service;      // slice: only the web layer
  @Autowired MockMvc mvc;
}""",
      'lang': 'java',
    },
    {
              'name': "Resetting and lifecycle",
              'body': r"""With the Mockito extension, mocks declared with @Mock are created fresh for each test method: call history, stubs and recorded interactions do not survive into the next test, and there is nothing to reset. That default is why reset() is rarely needed and why seeing it in a @BeforeEach is a signal rather than a routine. A reset in setup usually means the mock is shared: a field on a base class, a static, or a mock created in @BeforeAll, and a shared mock carries one test's stubs into another.

JUnit's lifecycle changes the picture. Under the default per-method lifecycle the extension rebuilds the mocks; with PER_CLASS and a @BeforeAll the same instance serves every test, so state leaks and reset() becomes necessary rather than decorative. A MockedStatic or MockedConstruction block is a different case again: it must be closed, and a try-with-resources is what guarantees the real behaviour comes back even when the test fails.

A worked case: a base test class holding a mocked mailer, where the first test's stub silently satisfied the second test's call so the second passed without its own setup, and the fix was to move the mock to each test class rather than reset it in setup. The mistake this prevents: reset() used to paper over a shared mock, which removes the symptom and leaves the design that produced it, so the next test to depend on order fails somewhere else.""",
              'code': r"""// the default: fresh mocks per test, nothing to reset
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {

    @Mock Mailer mailer;            // new instance for every @Test
    @InjectMocks OrderService service;

    @Test void sendsOneReceipt() {
        service.place(order);
        verify(mailer, times(1)).send(any());
    }
    // the next test starts with zero recorded interactions, no reset() needed
}

// the shape that does need care: one instance shared across the class
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedMockTest {
    @Mock Mailer mailer;

    @BeforeEach void clear() { Mockito.reset(mailer); }   // a signal: the mock is shared
}

// a scoped static mock closes itself, even when the test fails
try (MockedStatic<Clock> fixed = mockStatic(Clock.class)) {
    fixed.when(Clock::instant).thenReturn(Instant.parse("2026-12-28T00:00:00Z"));
    service.expireStaleOrders();
}""",
              'lang': "java",
    },
    {
              'name': "Over-mocking and test design",
              'body': r"""Every mock is a claim about how the code collaborates, so a test that mocks three internal collaborators is a test that the algorithm is shaped the way it is today. Mock the boundaries you do not own: the network, the database driver, the clock, the message broker, a third-party SDK. Let the domain objects run for real, because they are the thing whose behaviour you are trying to pin down, and use a hand-written fake for a collaborator with interesting behaviour, so several tests share one believable implementation instead of three stubs that disagree.

The classic over-mocking failure is a test that passes while the feature is broken. Every layer is mocked, each mock returns what the layer above expects, and nobody has run the real call, so a wrong field name in a JSON payload or a changed API path is invisible. The other failure is a suite that cannot survive a refactor: rename a private method or extract a class and twenty tests fail with no bug in the code. Both come from the same cause, which is asserting the structure instead of the behaviour.

A worked case: a service that talks to a payment provider through a small adapter interface of your own. The adapter is mocked in the service's unit tests, and one integration test runs the real adapter against the provider's sandbox, so the payload is proven in one place and the logic is tested in isolation. The mistake this prevents: mocking the provider's SDK directly in ten tests, which couples every test to a vendor API and still never proves the request was valid.""",
              'code': r"""// over-mocked: three internal collaborators, and the real request is never built
@Mock Pricing pricing;
@Mock TaxTable taxes;
@Mock PaymentClient payments;     // the vendor SDK, mocked in every test

// better: one boundary you own, plus one integration test for the adapter
interface PaymentGateway {                 // your interface, not the vendor's
    Charge charge(Money amount, IdempotencyKey key);
}

class CheckoutService {
    private final PaymentGateway gateway;  // mocked in the unit test
    private final Pricing pricing;         // real: it is the logic under test
}

// the adapter is proven once, against the sandbox, with a real payload
@Test void adapterSendsTheDocumentedPayload() {
    var gateway = new StripeGateway(sandboxClient);
    Charge charge = gateway.charge(Money.inr(1250), IdempotencyKey.of("o-9"));
    assertThat(charge.status()).isEqualTo("captured");
}""",
              'lang': "java",
    },
    {
              'name': "Performance of mocks",
              'body': r"""Mocks are cheap individually and expensive in aggregate. Each mock() generates a subclass of the target type at runtime, which means class generation and a class loader cache entry per type; the inline mock maker goes further and instruments the class under test so that statics and constructors can be intercepted, which slows class loading for that class. None of this shows up in one test. In a suite of several thousand tests, a meaningful share of the wall clock can be class generation and context startup rather than assertions.

The costs are unevenly distributed. Static and construction mocking are the most expensive per use. A @SpringBootTest per test class is usually the largest cost in the suite and has nothing to do with Mockito at all. Creating a mock inside a loop, or a mock per iteration of a parameterised test, multiplies the generation cost for no benefit. And the inline mock maker conflicts with some JVM optimisations, which is why a suite that switched mock makers can change its runtime without changing a single assertion.

A worked case: a suite that took minutes because every logic test booted Spring, where moving the logic tests to plain Mockito tests cut the time without touching a single assertion. The mistake this prevents: optimising the mock framework. Measure first: the surefire or Gradle report per class shows whether the time is in context startup, class generation or the code under test, and only one of those is worth changing.""",
              'code': r"""// three costs, in the order they usually matter
// 1. a Spring context per test class - the biggest cost, and not Mockito's
@SpringBootTest                      // seconds, per class
@ExtendWith(MockitoExtension.class)  // milliseconds, no context

// 2. static and construction mocking - the most expensive per use
try (MockedStatic<Clock> c = mockStatic(Clock.class)) { /* inline instrumentation */ }

// 3. mocks created inside a loop or per parameterised case
@ParameterizedTest @ValueSource(ints = {1, 2, 3, 4, 5})
void slow(int n) {
    Mailer mailer = mock(Mailer.class);   // a generated class per invocation
}

// measure before changing anything: the per-class time is already reported
// mvn test   -> target/surefire-reports/*.txt, one line per class
// gradle test -> build/reports/tests/test/index.html, sorted by duration""",
              'lang': "java",
    },
  ],
  'worked': [
    {
      'title': 'A charge sent twice after a retry',
      'problem': 'A payment service retries on timeout. In production, one customer is charged twice. The unit test passes because it only stubs the success path.',
      'steps': [
        {
          'text': 'Write the failing test first, with the timeout then success sequence, and assert one charge and one idempotency key.',
          'code': r"""when(gateway.charge(any())).thenThrow(new GatewayTimeout())
                              .thenReturn(new Capture("pay_2"));

service.pay("o-9");

verify(gateway, times(2)).charge(any());                     // it does retry
verify(gateway, times(2)).charge(argThat(r -> "o-9".equals(r.idempotencyKey())));""",
          'lang': 'java',
        },
        {
          'text': 'Make the key come from the order, not from a random value generated per attempt, which is the actual bug.',
          'code': r"""// before
var req = new ChargeRequest(order.total(), "INR", UUID.randomUUID().toString());
// after
var req = new ChargeRequest(order.total(), "INR", order.id());""",
          'lang': 'java',
        },
        {
          'text': 'Add the test that would have caught it: both attempts carry the same key, asserted with a captor across all invocations.',
          'code': r"""var captor = ArgumentCaptor.forClass(ChargeRequest.class);
verify(gateway, times(2)).charge(captor.capture());
var keys = captor.getAllValues().stream().map(ChargeRequest::idempotencyKey).distinct().toList();
assertThat(keys).containsExactly("o-9");""",
          'lang': 'java',
        },
        {
          'text': 'Keep the retry test in the suite as the regression, and add a contract test against the sandbox so the key is proven to be honoured by the provider.',
          'code': r"""// unit: same key on every attempt (this test)
// contract: the sandbox rejects a second charge with the same key""",
          'lang': 'java',
        },
      ],
      'final': 'A retry that carries one key, a captor test that proves it, and a contract test that proves the provider honours it.',
    },
    {
      'title': 'A test suite that took four minutes and proved nothing',
      'problem': 'A 900-test suite runs @SpringBootTest everywhere. It takes four minutes, fails randomly on three tests, and every test is a copy of the last one with a different mock.',
      'steps': [
        {
          'text': 'Classify the tests by what they need. Most are service tests with no interest in Spring at all, and they become MockitoExtension tests with no context.',
          'code': r"""// before: @SpringBootTest (context, 2-4s per class)
// after:  @ExtendWith(MockitoExtension.class)  (~10ms per class)""",
          'lang': 'java',
        },
        {
          'text': 'Move the HTTP-layer tests to @WebMvcTest and the persistence tests to @DataJpaTest, so each slice starts only what it needs.',
          'code': r"""@WebMvcTest(PaymentController.class)      // no database
@DataJpaTest                              // no web layer
@SpringBootTest                           // one test, for wiring only""",
          'lang': 'java',
        },
        {
          'text': 'Replace the copy-pasted stub blocks with a test fixture builder, so a change to the order shape is one edit rather than forty.',
          'code': r"""static Order anOrder() {
  return Order.builder().id("o-9").total(125000).currency("INR").build();
}
when(repo.find("o-9")).thenReturn(anOrder());""",
          'lang': 'java',
        },
        {
          'text': 'Find the three flaky tests and fix the cause: shared static state in one, a real clock in another, an unordered collection assertion in the third.',
          'code': r"""// 1. static counter reset in @BeforeEach
// 2. Clock injected: new PaymentService(repo, gateway, Clock.fixed(...))
// 3. assertThat(list).containsExactlyInAnyOrder(...) instead of isEqualTo""",
          'lang': 'java',
        },
      ],
      'final': 'A suite that runs in forty seconds, with each test starting only what it needs and three flaky causes removed.',
    },
    {
      'title': 'An unnecessary stubbing failure that was telling the truth',
      'problem': 'A pull request adds a stub and CI fails with UnnecessaryStubbingException. The developer adds lenient() and moves on. Two weeks later a bug ships through the path the test was supposed to cover.',
      'steps': [
        {
          'text': 'Read the message before silencing it. The stub was never used because the code returned early: the order status check failed, so the gateway was never reached.',
          'code': r"""when(gateway.charge(any())).thenReturn(capture);   // never called
// the test's fixture had status DRAFT, and pay() requires PLACED""",
          'lang': 'java',
        },
        {
          'text': 'Fix the fixture so the test exercises the path it names, and keep strictness on so the next such mistake is caught.',
          'code': r"""when(repo.find("o-9")).thenReturn(anOrder().status(PLACED).build());
verify(gateway).charge(any());""",
          'lang': 'java',
        },
        {
          'text': 'Add a test for the early return that the fixture was accidentally exercising, because that behaviour was untested and is real.',
          'code': r"""@Test
void does_not_charge_a_draft_order() {
  when(repo.find("o-9")).thenReturn(anOrder().status(DRAFT).build());
  assertThatThrownBy(() -> service.pay("o-9")).isInstanceOf(NotPayable.class);
  verifyNoInteractions(gateway);
}""",
          'lang': 'java',
        },
        {
          'text': 'Remove lenient() from the codebase and make it a review rule, because each one is a check the team decided to stop running.',
          'code': r"""grep -rn "lenient()" src/test | wc -l     # target: 0
// if a stub is genuinely conditional, assert the condition instead""",
          'lang': 'bash',
        },
      ],
      'final': 'A fixture that exercises the right path, a new test for the early return, and strictness kept as a working check.',
    },
    {
      'title': 'A static call that made the class untestable',
      'problem': 'A service calls a static utility that reads the system clock. Every test that needs a fixed date mocks the static, and the tests break when run in parallel.',
      'steps': [
        {
          'text': 'Mock the static once to prove the behaviour, scoped in try-with-resources so it cannot leak into another test.',
          'code': r"""try (var instant = mockStatic(Instant.class)) {
  instant.when(Instant::now).thenReturn(Instant.parse("2026-03-01T10:00:00Z"));
  assertThat(service.expiresAt()).isEqualTo(Instant.parse("2026-03-01T10:30:00Z"));
}""",
          'lang': 'java',
        },
        {
          'text': 'Recognise the leak: a static mock is global to the JVM while open, so two parallel tests that mock Instant interfere.',
          'code': r"""// symptom: passes alone, fails with -Djunit.jupiter.execution.parallel.enabled=true
// cause: two open mockStatic(Instant.class) scopes in different threads""",
          'lang': 'text',
        },
        {
          'text': 'Fix the design instead: inject a Clock, which is a JDK abstraction and needs no mocking at all.',
          'code': r"""public PaymentService(OrderRepository repo, Gateway gateway, Clock clock) { ... }
var service = new PaymentService(repo, gateway, Clock.fixed(Instant.parse("2026-03-01T10:00:00Z"), ZoneOffset.UTC));""",
          'lang': 'java',
        },
        {
          'text': 'Keep static mocking for third-party code you cannot change, and document why in the test so the next reader does not repeat the workaround.',
          'code': r"""// VendorSdk.init() reads a system property; the SDK is final and has no injection point,
// so this is the one place a static mock is justified. Replace if the SDK adds a builder.""",
          'lang': 'java',
        },
      ],
      'final': 'An injected Clock where the code is ours, one documented static mock at a real boundary, and a suite that runs in parallel again.',
    },
  ],
  'mistakes': [
    {
      'title': 'Testing the mock instead of the class',
      'wrong': r"""when(service.pay("o-9")).thenReturn(receipt);
assertThat(service.pay("o-9")).isEqualTo(receipt);   // proves nothing""",
      'right': r"""var service = new PaymentService(repo, gateway, clock);
var receipt = service.pay("o-9");
assertThat(receipt.amount()).isEqualTo(125000);""",
      'why': 'Stubbing the object under test replaces the code you meant to verify with the answer you wrote. The assertion then compares your own stub to itself and passes whatever the production code does.',
    },
    {
      'title': 'Mixing raw values and matchers',
      'wrong': r"""when(gateway.charge(any(), "INR")).thenReturn(capture);
// InvalidUseOfMatchersException: 2 matchers expected, 1 recorded""",
      'right': r"""when(gateway.charge(any(), eq("INR"))).thenReturn(capture);""",
      'why': 'Matchers are recorded on a stack, so one matcher makes Mockito expect all arguments as matchers. The exception is precise; the fix is to wrap every literal in eq().',
    },
    {
      'title': 'Silencing strictness with lenient()',
      'wrong': r"""lenient().when(repo.find(any())).thenReturn(order);""",
      'right': r"""// the stub was unused because the fixture took an early return:
when(repo.find("o-9")).thenReturn(anOrder().status(PLACED).build());""",
      'why': 'An unnecessary stub means the test is not exercising the path it claims. lenient() hides that and removes the check for every future reader of that test.',
    },
    {
      'title': 'Spying on a class that has side effects',
      'wrong': r"""var service = spy(new Mailer(realSmtpClient));
doNothing().when(service).send(any());   // too late: the constructor already connected""",
      'right': r"""var transport = mock(Transport.class);
var service = new Mailer(transport);      // inject the boundary, do not spy the service""",
      'why': 'A spy runs the real object, including its constructor and any side effects. Spying on the class under test usually means the class has two responsibilities that should be split.',
    },
    {
      'title': 'Verifying everything that happened',
      'wrong': r"""verifyNoMoreInteractions(repo, gateway, mailer);   // fails on any harmless extra call""",
      'right': r"""verify(gateway).charge(argThat(r -> r.amount() == 125000));
verify(mailer, never()).send(any());""",
      'why': 'verifyNoMoreInteractions turns every unrelated call into a failure, so a refactor that adds a cache lookup breaks twenty tests. Assert the interactions that carry meaning and leave the rest alone.',
    },
  ],
  'interview': [
    {
      'q': 'What is the difference between a stub and a mock in Mockito?',
      'a': 'A stub answers a call so the code under test can proceed; a mock is additionally verified. In Mockito the same object does both, and the distinction shows up in the assertion: a test asserting a return value is using the double as a stub, and a test asserting a call is using it as a mock. That matters because a call assertion couples the test to the implementation, so it should only be used when the interaction is the requirement.',
    },
    {
      'q': 'When would you use a spy, and why is it a warning sign?',
      'a': 'A spy is useful for a legacy class where one method must be real and another controlled, and as a temporary step while extracting a collaborator. It is a warning sign because it usually means the class has two responsibilities: if a test needs half the object real and half fake, the halves should be separate objects. I treat a spy as a refactoring note rather than a design.',
    },
    {
      'q': 'Explain the difference between when(...).thenReturn and doReturn(...).when(...).',
      'a': 'when(mock.method()) actually calls the method to record the stub, which is fine on a mock and dangerous on a spy because the real method runs. doReturn(value).when(spy).method() records the stub without invoking the method, so it is the safe form for spies and for stubbing void methods you cannot call in an expression.',
    },
    {
      'q': 'A test fails with UnnecessaryStubbingException. What do you do?',
      'a': 'I read it as a question about the test, not an obstacle. Usually the fixture does not reach the stubbed path: a status check returns early, or the test asserts a branch it never takes. I fix the fixture or the assertion, and if the early return is real behaviour I add a test for it. I do not add lenient(), because that removes the check for everyone who touches the test later.',
    },
    {
      'q': 'How do you assert on an object the code builds internally?',
      'a': 'With an ArgumentCaptor: verify the call, capture the argument, then assert the fields that carry meaning. I capture once and assert three or four specific fields rather than the whole object, so the test does not break when an unrelated field is added. If the object is small and stable, an equals-based assertion is fine, but a captor keeps the failure message readable.',
    },
    {
      'q': 'When is mockStatic acceptable?',
      'a': 'When the static is in third-party code with no injection point, such as an SDK that reads a system property in a static initialiser. In our own code a static call that needs mocking is a dependency we could pass in, so I would inject a Clock or a client instead. Either way the mock is scoped in try-with-resources, because a static mock is global to the JVM while it is open and breaks parallel tests.',
    },
    {
      'q': 'How do you structure a Spring Boot test suite so it stays fast?',
      'a': 'Three layers with three tools. Service logic uses MockitoExtension with no Spring context, which is milliseconds. The web layer uses @WebMvcTest with the service mocked, and persistence uses @DataJpaTest, so each starts only its slice. One @SpringBootTest proves the wiring. Anything that needs a database or a broker is an integration test with a container, and it does not run on every save.',
    },
    {
      'q': 'A test passes alone and fails in the full suite. What are the likely causes with Mockito?',
      'a': 'Shared static state, most often a static mock left open by another test, or a static counter that is not reset. Then mock reuse across tests when the mock is a field on a shared base class. Then a real clock or a random value making assertions order-dependent. MockitoExtension creates fresh mocks per test method, so most of these come from code outside the extension.',
    },
    {
      'q': 'How would you decide how many mocks a test should have?',
      'a': 'By counting the collaborators the behaviour genuinely needs. One or two is normal. Four or five is a signal that the class is doing too much or that the test is at the wrong level: it may be a service test that should be an integration test, or a class that should be split. I do not have a hard number, but when the setup block is longer than the assertion, the design is telling me something.',
    },
    {
      'q': 'How do you test a retry with a backoff without making the suite slow?',
      'a': 'Inject the scheduler or the sleeper rather than calling Thread.sleep, and drive it in the test: a fake sleeper records the delays, and the test asserts the sequence. Stub the first call to throw and the second to succeed with chained thenThrow().thenReturn(). The test then proves both the number of attempts and the delay schedule in milliseconds.',
    },
  ],
  'practice': [
    {
      'task': 'Write a service test for a refund path with three collaborators, where the requirement is one refund per order and never more than the original amount.',
      'good': 'The test asserts the outcome for the amount and the interaction for the single call, uses a captor for the request the service builds, and would fail if the refund were issued twice.',
    },
    {
      'task': 'Take a test that fails with UnnecessaryStubbingException and fix the cause rather than the symptom, then add the test the fixture was accidentally covering.',
      'good': 'The candidate explains which path the fixture actually took, fixes the fixture, adds the missing test for the early return, and leaves strictness on.',
    },
    {
      'task': 'Convert three @SpringBootTest classes into the cheapest tests that still prove the same behaviour, and measure the runtime before and after.',
      'good': 'Service tests use MockitoExtension, the web test uses @WebMvcTest, one full-context test remains for wiring, and the measured runtime drops by an order of magnitude with the same assertions.',
    },
  ],
  'next': [
    ['Mockito documentation', 'https://site.mockito.org/'],
    ['Mockito javadoc', 'https://javadoc.io/doc/org.mockito/mockito-core/latest/index.html'],
    ['JUnit 5 user guide', 'https://junit.org/junit5/docs/current/user-guide/'],
    ['Spring Boot testing reference', 'https://docs.spring.io/spring-boot/reference/testing/index.html'],
  ],
}

COMPANY = [
  {
    'title': 'A payments service where the unit tests are the review',
    'context': 'A fintech team of five owns a payment service in Java 21 on Spring Boot. Money paths must be proven before merge: the service charges, refunds and settles through a provider, and a wrong amount is a support ticket within the hour. Their rule is that a pull request touching a money path needs a unit test that fails without the change, and the review reads the test before the code.',
    'flow': [
      {
        'step': 'Every money path is a plain class with constructor-injected collaborators, so a unit test needs no Spring context and runs in milliseconds.',
        'code': r"""public PaymentService(OrderRepository repo, Gateway gateway, Clock clock, Ledger ledger) { ... }""",
        'lang': 'java',
      },
      {
        'step': 'The gateway is stubbed for the happy path and for the two failures that happen: a timeout and a decline. Each failure has its own test, because the behaviour differs.',
        'code': r"""when(gateway.charge(any())).thenThrow(new GatewayTimeout()).thenReturn(new Capture("pay_2"));
when(gateway.charge(any())).thenThrow(new Declined("insufficient_funds"));""",
        'lang': 'java',
      },
      {
        'step': 'The idempotency key is asserted with a captor across all invocations, so a retry that generates a new key fails the build rather than the customer.',
        'code': r"""var captor = ArgumentCaptor.forClass(ChargeRequest.class);
verify(gateway, times(2)).charge(captor.capture());
assertThat(captor.getAllValues()).extracting(ChargeRequest::idempotencyKey).containsOnly("o-9");""",
        'lang': 'java',
      },
      {
        'step': 'The ledger write is verified once and never on a decline, because a settlement entry without a charge is the failure mode that costs days of reconciliation.',
        'code': r"""verify(ledger, times(1)).record(any());
verify(ledger, never()).record(any());     // in the decline test""",
        'lang': 'java',
      },
      {
        'step': 'A nightly contract job runs the same payloads against the provider sandbox, because a mock cannot tell you the provider still accepts the request shape.',
        'code': r"""# nightly: real sandbox, real decline card, same assertions on the response shape""",
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'A retry charged a customer twice',
        'why': 'The idempotency key was generated per attempt with UUID.randomUUID(), and the test only covered the success path so nothing observed the second request.',
        'fix': 'Key on the order id, assert the key with a captor across invocations, and keep a contract test that proves the provider rejects a duplicate key.',
      },
      {
        'what': 'A pull request went green while the service charged the wrong unit',
        'why': 'The test asserted the returned receipt, which was built from the same wrong value, so it agreed with the bug.',
        'fix': 'Assert the request the gateway received, not only the object the service returned: the captor caught the paise-versus-rupees mistake on the next change.',
      },
      {
        'what': 'A lenient() crept in and stayed for a year',
        'why': 'A failing UnnecessaryStubbingException was silenced during a release crunch, and the test then proved nothing about the path it named.',
        'fix': 'Ban lenient() in review and add a grep check to CI, so silencing strictness is a visible change rather than a local fix.',
      },
    ],
    'question': 'When a mock makes a money path pass and the sandbox disagrees, which test does the team trust, and who owns the contract job when it goes red on a Friday?',
  },
  {
    'title': 'An insurance platform migrating a 12-year-old suite',
    'context': 'An insurer has 4,000 JUnit 4 tests with hand-written stubs, PowerMock for static calls, and a suite that takes 38 minutes. Two teams are migrating to JUnit 5 and Mockito 5 while still shipping weekly. The constraint is that no behaviour change ships inside the migration, so every converted test must be provably equivalent.',
    'flow': [
      {
        'step': 'Convert by module, not by pattern, and keep the old and new tests running side by side until the module is fully converted.',
        'code': r"""module claims-pricing: 214 tests converted, old suite still green
gate: converted module must pass with the same assertions""",
        'lang': 'text',
      },
      {
        'step': 'Replace PowerMock static mocking with an injected dependency where the code is theirs, and with scoped mockStatic where it is not.',
        'code': r"""// before: PowerMockito.mockStatic(DateUtil.class)
try (var fixed = mockStatic(DateUtil.class)) { fixed.when(DateUtil::today).thenReturn(LocalDate.of(2026,3,1)); ... }""",
        'lang': 'java',
      },
      {
        'step': 'Hand-written stubs become Mockito mocks only where the stub had no behaviour; a stub with logic becomes a small fake class, which stays readable and survives a Mockito upgrade.',
        'code': r"""// stub with behaviour -> fake
class InMemoryPolicies implements PolicyRepository { ... }""",
        'lang': 'java',
      },
      {
        'step': 'A nightly job runs the full converted suite in parallel, and the runtime target is enforced, because the migration is partly a speed project.',
        'code': r"""mvn -T4 test -Dtest='!*IT'    # target: under 8 minutes""",
        'lang': 'bash',
      },
      {
        'step': 'Every converted test that changes an assertion is reviewed as a behaviour change, with a linked ticket, so the migration cannot quietly alter what the suite proves.',
        'code': r"""# review rule: converted test with a changed assertion needs a ticket reference""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A converted test passed while the old one failed',
        'why': 'The hand-written stub had returned a list in a fixed order, and the Mockito stub returned an unordered list, so an assertion that depended on order silently stopped checking it.',
        'fix': 'Assert order explicitly where the order is part of the requirement, and run both suites until the module is fully converted.',
      },
      {
        'what': 'Static mocks leaked between parallel test classes',
        'why': 'A converted class mocked Instant in a static field rather than a scoped try-with-resources block, so the mock stayed open for the whole JVM.',
        'fix': 'Scope every static mock in try-with-resources and add a test that fails if a static mock outlives its method.',
      },
      {
        'what': 'The suite got slower after the migration',
        'why': 'Converted tests kept @SpringBootTest because it was the shortest diff, so the context cache was rebuilt with different mock configurations on every class.',
        'fix': 'Convert service tests to MockitoExtension and keep a small number of context tests with identical configuration so the cache is reused.',
      },
    ],
    'question': 'Who signs off that a converted test is equivalent: the engineer who converted it, or the owner of the behaviour it proves?',
  },
]

PROJECTS = [
  {
    'title': 'A unit-tested payment service with no Spring context',
    'brief': 'Build a payment service with three collaborators, cover the happy path, a timeout with retry, and a decline, and prove the idempotency key with a captor.',
    'time': 'One evening',
    'stack': 'Java 21, JUnit 5, Mockito 5, AssertJ',
    'steps': [
      {
        'text': 'Write the tests first for the three paths, with the timeout-then-success sequence as a chained stub.',
        'code': r"""when(gateway.charge(any())).thenThrow(new GatewayTimeout()).thenReturn(new Capture("pay_2"));""",
        'lang': 'java',
      },
      {
        'text': 'Assert the outcome for the amount and the interaction for the call, and keep the two assertions in separate tests so a failure names one thing.',
        'code': r"""@Test void charges_the_order_total() { ... assertThat(receipt.amount()).isEqualTo(125000); }
@Test void charges_once_per_attempt_with_one_key() { ... }""",
        'lang': 'java',
      },
      {
        'text': 'Capture the request and assert the fields the provider depends on, including the key.',
        'code': r"""var captor = ArgumentCaptor.forClass(ChargeRequest.class);
verify(gateway, times(2)).charge(captor.capture());
assertThat(captor.getAllValues()).extracting(ChargeRequest::idempotencyKey).containsOnly("o-9");""",
        'lang': 'java',
      },
      {
        'text': 'Run it with strictness on, and treat any UnnecessaryStubbingException as a finding rather than an obstacle.',
        'code': r"""mvn test -Dtest=PaymentServiceTest     # target: under 2 seconds, zero lenient()""",
        'lang': 'bash',
      },
    ],
    'done': [
      'Three paths tested with no Spring context and no network',
      'The idempotency key is proven identical across retries',
      'The decline path proves no ledger entry is written',
      'The suite has no lenient() and runs in under two seconds',
    ],
    'learn': 'Stubbing sequences, argument captors, interaction assertions where they belong, and the value of strictness.',
  },
  {
    'title': 'A Spring Boot suite split into three layers',
    'brief': 'Take a controller, a service and a repository, and write the cheapest test that proves each one, then measure the runtime difference against @SpringBootTest everywhere.',
    'time': 'A weekend',
    'stack': 'Spring Boot 3, JUnit 5, Mockito 5, @WebMvcTest, @DataJpaTest, Testcontainers',
    'steps': [
      {
        'text': 'Service logic with MockitoExtension and constructor injection, no context at all.',
        'code': r"""@ExtendWith(MockitoExtension.class)
class OrderServiceTest { @Mock OrderRepository repo; @InjectMocks OrderService service; }""",
        'lang': 'java',
      },
      {
        'text': 'The controller with @WebMvcTest and the service mocked, proving routing, validation and JSON shape without a database.',
        'code': r"""@WebMvcTest(OrderController.class)
class OrderControllerTest { @MockitoBean OrderService service; @Autowired MockMvc mvc; }""",
        'lang': 'java',
      },
      {
        'text': 'The repository with @DataJpaTest, and one Testcontainers test for the query that only works on the real database.',
        'code': r"""@DataJpaTest
class OrderRepositoryTest { ... }

@Testcontainers
class OrderQueryIT { @Container static PostgreSQLContainer<?> db = new PostgreSQLContainer<>("postgres:16"); }""",
        'lang': 'java',
      },
      {
        'text': 'Measure: record the runtime per layer and keep one full-context test for wiring, then assert the budget in CI.',
        'code': r"""unit ~10ms/class | slice ~400ms/class | full context ~3s/class
budget: unit+slice under 60s, full context limited to 3 classes""",
        'lang': 'text',
      },
    ],
    'done': [
      'Each layer tested with the cheapest tool that can prove it',
      'One full-context test proves wiring and nothing else does',
      'The runtime is measured per layer and budgeted in CI',
      'No test mocks a class it is supposed to be testing',
    ],
    'learn': 'Test slicing in Spring Boot, @MockitoBean versus @Mock, and treating suite runtime as a design constraint.',
  },
  {
    'title': 'A static-mock audit and refactor',
    'brief': 'Find every static mock in a codebase, classify each as third-party or our own code, and replace the ones you own with an injected dependency.',
    'time': 'A few hours',
    'stack': 'Java 21, Mockito 5, ripgrep, JUnit 5',
    'steps': [
      {
        'text': 'Inventory them first: count the static mocks per module and per class mocked, because the list is the argument for the refactor.',
        'code': r"""rg -n "mockStatic\(" src/test | awk -F: '{print $1}' | sort | uniq -c | sort -rn | head""",
        'lang': 'bash',
      },
      {
        'text': 'Classify: JDK types such as Instant and LocalDate mean a missing Clock; your own utilities mean a missing dependency; vendor SDKs mean a real boundary.',
        'code': r"""Instant/LocalDate -> inject Clock
MoneyUtil        -> inject a formatter or make it an instance method
VendorSdk.init() -> keep the static mock, documented""",
        'lang': 'text',
      },
      {
        'text': 'Refactor one class at a time, with the existing tests green before and after, and delete the static mock in the same commit that adds the injection point.',
        'code': r"""// before: mockStatic(Instant.class) in 14 test classes
// after:  Clock injected; 0 static mocks for JDK types""",
        'lang': 'text',
      },
      {
        'text': 'Prove the win: run the suite in parallel, which the static mocks were blocking, and record the runtime.',
        'code': r"""mvn test -Djunit.jupiter.execution.parallel.enabled=true
# before: 2 of 40 classes failed intermittently
# after:  0 failures across 20 runs""",
        'lang': 'bash',
      },
    ],
    'done': [
      'Every static mock is inventoried and classified',
      'JDK and own-code static mocks are replaced with injected dependencies',
      'The remaining ones are documented at the boundary that justifies them',
      'The suite runs in parallel with no intermittent failures',
    ],
    'learn': 'Reading a codebase for testability smells, the difference between a boundary and a shortcut, and using parallel runs as the proof.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'practical', 'fundamentals', 'debugging', 'practical',
  'system design', 'debugging', 'system design', 'practical', 'practical',
]

DIAGRAMS = {
  'concept': {
    'Mockito and the test double taxonomy': {
      'svg': chain([
        {'t': 'Class under test', 's': 'real object, real logic', 'f': 'mocking it replaces the thing you verify'},
        {'t': 'Collaborators', 's': 'gateway, repository, clock', 'f': 'a collaborator left real makes the test slow'},
        {'t': 'Double choice', 's': 'stub, fake, spy, mock', 'f': 'a spy runs the real code and its side effects'},
        {'t': 'Stubbing', 's': 'canned answers per call', 'f': 'an unused stub means the path is not exercised'},
        {'t': 'Execution', 's': 'one method call', 'f': 'several calls make a failure ambiguous'},
        {'t': 'Assertion', 's': 'value, or interaction', 'f': 'asserting the mock proves only the stub'},
      ]),
      'caption': 'Where each double belongs, and the point at which a test stops proving anything.',
      'steps': steps(
        ('Class under test', 'Runs the real logic that the test exists to verify.',
         'A real instance, built by the test.',
         'Mocking it means the assertion compares the test’s own stub to itself and passes regardless of production code.'),
        ('Collaborators', 'Supplies everything the class needs from outside.',
         'Constructor arguments the test controls.',
         'A collaborator left real brings the network, the clock or a database into a unit test, and with them flakiness.'),
        ('Double choice', 'Picks the simplest double that fits the need.',
         'A stub for data, a fake for behaviour, a mock for interactions.',
         'A spy on the class under test runs its real methods and side effects, which is the most common way a unit test starts doing damage.'),
        ('Stubbing', 'Programs the answers the code path needs.',
         'A response per matching call.',
         'An unused stub is a signal: either the path returned early or the test asserts a branch it never reaches.'),
        ('Execution', 'Calls one method so a failure has one cause.',
         'A return value or an exception.',
         'Several calls in one test make a verification failure ambiguous about which call was wrong.'),
        ('Assertion', 'States the outcome that matters.',
         'A value assertion, or a verified interaction.',
         'An assertion on the mock itself proves that the stub works, which nobody doubted.'),
      ),
    },
    'Stubbing with when, thenReturn, and argument matchers': {
      'svg': chain([
        {'t': 'Call signature', 's': 'method plus arguments', 'f': 'a signature that does not match never stubs'},
        {'t': 'Matchers', 's': 'eq, any, argThat', 'f': 'one matcher requires all arguments as matchers'},
        {'t': 'Answer', 's': 'thenReturn, thenThrow, thenAnswer', 'f': 'a sequence consumed in the wrong order'},
        {'t': 'Invocation', 's': 'the code calls the mock', 'f': 'a call with different arguments falls through to the default'},
        {'t': 'Default', 's': 'null, 0, false, empty list', 'f': 'a null return becomes a NullPointerException far away'},
      ]),
      'caption': 'A stub is a pattern match plus an answer, and both halves can miss.',
      'steps': steps(
        ('Call signature', 'Identifies the method and the argument pattern.',
         'A recorded invocation on the mock.',
         'A stub for charge(Request) never matches charge(Request, String), and the call silently returns null.'),
        ('Matchers', 'Describes which arguments match.',
         'A predicate per argument.',
         'Mixing a raw value with a matcher throws InvalidUseOfMatchersException, because Mockito counts matchers per call.'),
        ('Answer', 'Decides what the call returns or throws.',
         'A value, an exception, or a computed answer.',
         'Chained answers are consumed in call order; a test that assumes the sequence backwards fails in a confusing way.'),
        ('Invocation', 'The production code calls the mock.',
         'A matching answer, or the type default.',
         'A near-miss argument falls through to the default, which is why a null in the middle of the code points back at the stub.'),
        ('Default', 'Returns null, zero, false or an empty collection.',
         'Whatever the return type’s default is.',
         'A null default travels three frames before it throws, and the stack trace names the wrong class.'),
      ),
    },
    'Verification: times, never, and order': {
      'svg': chain([
        {'t': 'Requirement', 's': 'an effect you cannot observe', 'f': 'a value would prove it better'},
        {'t': 'Verify call', 's': 'verify with a matcher', 'f': 'verify(mock) on an unstubbed mock passes trivially'},
        {'t': 'Count', 's': 'times, never, atLeast', 'f': 'a count without arguments passes on wrong data'},
        {'t': 'Order', 's': 'inOrder across mocks', 'f': 'order asserted where it does not matter'},
        {'t': 'Strictness', 's': 'no more interactions', 'f': 'any harmless extra call fails the test'},
      ]),
      'caption': 'Verification is for effects, and it is easy to over-specify.',
      'steps': steps(
        ('Requirement', 'Confirms the interaction is the requirement.',
         'A statement such as "one email, once".',
         'If a return value would prove the same thing, a verification couples the test to the implementation for nothing.'),
        ('Verify call', 'Names the method and the arguments that matter.',
         'A pass or a precise failure message.',
         'verify(mock) on a method that was never stubbed still passes if the call happened, which is easy to misread as proving behaviour.'),
        ('Count', 'Pins how many times it happened.',
         'One invocation, none, or at least one.',
         'Asserting a count without arguments lets a wrong recipient or a wrong amount pass.'),
        ('Order', 'Pins sequence where sequence is the rule.',
         'An ordered verification across several mocks.',
         'inOrder on interactions whose order is incidental breaks on a harmless refactor.'),
        ('Strictness', 'Decides how much else is allowed.',
         'A test that fails on unexpected calls.',
         'verifyNoMoreInteractions fails on every harmless extra call, so a caching change breaks twenty tests.'),
      ),
    },
  },
}

VIDEOS = {
  'Mockito and the test double taxonomy': {
    'id': 'vZm0lHciFsQ', 'title': 'Java Unit Testing with JUnit - Tutorial',
    'channel': 'Coding with John', 'length': '21:35', 'views': '927,521',
    'why': 'The most-watched practical introduction to JUnit with Mockito in the same project, which is how most people meet the library.',
  },
  'Stubbing with when, thenReturn, and argument matchers': {
    'id': '_-EKS7kkeKo', 'title': 'Mockito 2 tutorial for beginners: Argument Matchers',
    'channel': 'Craft Of Programming', 'length': '17:59', 'views': '3,567',
    'why': 'Focused entirely on matchers, including the mixed-matcher exception and how to avoid it.',
  },
  'Verification: times, never, and order': {
    'id': 'jvYB-ZitHkU', 'title': 'Mockito Part 2 | Mockito verify | Matchers vs Captors',
    'channel': 'Geekific', 'length': '6:21', 'views': '3,047',
    'why': 'Covers verify with counts, doNothing and the captor comparison in one short, accurate pass.',
  },
  'Spies, partial mocks, and when not to use them': {
    'id': 'PJNcxY4I1F8', 'title': 'Introduction to Mockito | Mock vs Spy | thenReturn vs thenAnswer',
    'channel': 'Geekific', 'length': '7:24', 'views': '13,449',
    'why': 'Draws the mock-versus-spy line with running code, which is the distinction that changes how a test behaves.',
  },
  'Argument captors and asserting on captured values': {
    'id': 'xbGxKWtk0oI', 'title': 'Java - Mockito ArgumentCaptor',
    'channel': 'Tomer Ben David', 'length': '15:14', 'views': '119',
    'why': 'A patient walk through ArgumentCaptor with several values captured from one call, which is the part people miss.',
  },
  'Mocking static methods and constructors': {
    'id': '8itp53xoa4c', 'title': 'How to Mock Static Methods with Mockito',
    'channel': 'Imran Shaikh', 'length': '6:39', 'views': '189',
    'why': 'Shows mockStatic and the scoped try-with-resources form on a real class, without PowerMock.',
  },
  'Common Mockito errors: unnecessary stubbing and strictness': {
    'id': 'CeRkI2HpZg0', 'title': 'Mockito misuse - UnfinishedStubbingException',
    'channel': 'Dinesh Varyani', 'length': '4:17', 'views': '5,046',
    'why': 'Takes the exact exception people hit when a mock call sits inside a when() argument, and fixes it on screen.',
  },
  'Mockito in a Spring Boot test suite': {
    'id': '4l3EFprMqpU', 'title': 'Spring Boot Unit Testing With Mockito - Mocking Explained',
    'channel': 'Teddy Smith', 'length': '15:30', 'views': '49,291',
    'why': 'Builds service-layer tests with @Mock and @InjectMocks in Spring Boot, which is the pairing this page recommends.',
  },
}
