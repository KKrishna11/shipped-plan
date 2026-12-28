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
      'body': 'A dummy is passed but never used. A stub returns canned answers. A spy wraps a real object and records calls while keeping its behaviour. A mock is a stub that also lets you assert on interactions. Mockito blurs the last three on purpose: mock() gives a blank object, spy() gives a wrapper around a real one, and verification works on both. The distinction that matters in review is what a test asserts. If it asserts a return value, the double is a stub and could be a hand-written fake. If it asserts a call, the double is a mock and the test is coupled to the interaction, which is only acceptable when the interaction is the requirement.',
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
      'body': 'when(mock.method(args)).thenReturn(value) programs a response. thenThrow, thenAnswer and thenCallRealMethod cover errors, computed answers and partial behaviour. Chained thenReturn values are consumed in order, which is how a test models "fails once, succeeds on retry". Argument matchers replace literal arguments: any(), eq(), anyString(), argThat(predicate). The rule that trips everyone: if one argument uses a matcher, every argument must, or Mockito throws InvalidUseOfMatchersException. Stub the calls the test actually makes, and no more: an unused stub is a lie about what the code needs.',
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
      'body': 'verify(mock).method(args) asserts exactly one call with those arguments. times(n), never(), atLeastOnce() and atMost(n) adjust the count; inOrder(a, b) asserts sequence across mocks. Verification is the right assertion when the requirement is about an effect you cannot observe: an email sent, a queue published, a charge attempted. It is the wrong assertion when a return value would prove the same thing, because a value assertion survives refactoring and a call assertion does not. verifyNoMoreInteractions is a strictness trap: it fails on any unverified call, including calls that are harmless, so use verifyNoUnverifiedInteractions only where the interaction set is genuinely part of the contract.',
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
      'body': 'A spy calls the real method unless you stub it, which makes it useful for legacy classes where you want one method real and another controlled. It is also the double most likely to mislead: a spy on a class with side effects runs them, and a spy on a final class or a class with constructor dependencies needs care. Partial mocks with doReturn().when(spy) exist because when(spy.method()) would call the real method while setting up the stub. My rule is that a spy is a signal: the class is doing two things and one of them should be extracted. Use it as a temporary measure while refactoring, not as a permanent design.',
      'code': r"""var repo = spy(new InMemoryOrders());
doReturn(0).when(repo).count();        // doReturn first: when() would call it

// the signal that a refactor is due
var service = spy(new ReportService(repo, renderer, mailer));
doNothing().when(service).send(any());   // service is doing rendering AND sending""",
      'lang': 'java',
    },
    {
      'name': 'Argument captors and asserting on captured values',
      'body': 'An ArgumentCaptor records the argument a mock received so the test can assert on it after the fact. That matters when the value is built inside the code under test: a request object with an idempotency key, a timestamp, a computed total. Capture once, assert the fields that carry meaning, and avoid capturing to re-verify what a matcher could have asserted inline. Captors are also the clean way to assert on a collection argument, where the ordering or the count is part of the requirement.',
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
      'body': 'Mockito 5 mocks static methods through mockStatic, scoped to a try-with-resources block so the mock is closed and the real behaviour restored. Constructors are mocked with mockConstruction, which intercepts new and returns a controllable instance. Both are legitimate for third-party code you cannot inject, such as a static utility that reads a system clock or a client built with new inside a method. Both are a smell in your own code: a static call you need to mock is a dependency you could have passed in. The scoping matters in parallel test runs, because a static mock is global to the JVM while it is open.',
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
      'body': 'Mockito’s default strictness catches stubs the test never uses (UnnecessaryStubbingException) and stubs that would fail if called (PotentialStubbingProblem). Both are helpful and both are frequently silenced instead of fixed. An unnecessary stub usually means the test asserts a different path than it thinks, or the stub was left over from a copy-paste. An unfinished stubbing exception means when() was called with a mock inside its argument list, which is a real bug in the test. Fix the test; do not add lenient() to make it pass, because lenient() turns a check into a habit.',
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
      'body': 'In Spring Boot there are two different jobs and they use different tools. A unit test of a service uses @ExtendWith(MockitoExtension.class) with @Mock fields and @InjectMocks, no Spring context, and runs in milliseconds. A slice test of a controller uses @WebMvcTest with @MockitoBean (formerly @MockBean) and starts a thin context to prove the HTTP layer. Mixing them is how suites become slow: a @SpringBootTest with five mocks usually wanted to be a plain unit test. Use the unit test for logic, the slice for serialisation and routing, and one full-context test for wiring.',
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
      'a': 'when(mock.method()) actually calls the method to record the stub, which is fine on a mock and dangerous on a spy because the real method runs. doReturn(...).when(spy).method() records the stub without invoking the method, so it is the safe form for spies and for stubbing void methods you cannot call in an expression.',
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
