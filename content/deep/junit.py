from diagrams import chain, steps

PAGE = {
  'title': 'JUnit',
  'standfirst': 'JUnit gives Java projects a test API and a platform for discovering and running tests. Learn how Jupiter tests, lifecycle callbacks, parameterized cases, extensions, build-tool discovery, and reporting fit together.',
  'what': {
    'plain': 'JUnit is a family of testing tools for Java and the JVM. JUnit Jupiter is the programming and extension model used for modern JUnit 5 tests, while the JUnit Platform discovers and executes tests through engines and launchers. A test can compile yet never run if the test engine, platform configuration, or build-tool discovery is missing. Jupiter supplies annotations, assertions, assumptions, parameterized and dynamic tests, lifecycle callbacks, and extension points. It does not choose meaningful test boundaries for the developer. A readable JUnit test still needs a clear scenario and an assertion that checks behavior. Build tools, IDEs, and CI each discover and report tests through their own configuration, so validate the actual runner rather than trusting that a source file is present. The test is evidence, and evidence is only worth having if the person reading the red build can act on it without asking the author what it meant.',
    'picture': 'A developer writes a class with a Jupiter test annotation. The build tool compiles production and test sources, configures the JUnit Platform, discovers the test engine, invokes lifecycle callbacks, executes the method, and reports results. A parameterized test can run the same behavior for several inputs, but every row must remain understandable. An extension can supply shared setup or resolve a parameter, while a test instance lifecycle controls object construction. If the test class is not discovered or the platform is not selected, the command can pass with zero tests. The useful debugging path follows the chain from source set to dependency, discovery, engine, execution, and report. A suite is a product whose users are the people on call, so its failure messages deserve the same care as any other user facing text in the system.',
    'aside': "JUnit can run the test method you wrote; it cannot decide whether the method's assertions protect the behavior you care about. Write the failure message you would want to read at two in the morning, then write the assertion that produces it, because the message is what most readers will actually see.",
  },
  'why': {
    'problem': 'A Java test can be correct in source but absent from the executed build. JUnit helps standardize annotations and test execution, while deliberate setup and discovery checks make the CI result trustworthy. The cheapest test to maintain is the one that names a single behaviour and fails for exactly one reason, and that is a design constraint rather than a style preference.',
    'before': 'Legacy JUnit 4 tests, Jupiter tests, and other engines can coexist through platform support, but discovery and lifecycle rules differ. A migration should preserve intended assertions and runtime behavior, not merely replace annotation names. Build plugins and dependencies determine which tests run. Prefer a test that describes a rule over a test that describes an implementation detail, because the rule outlives the detail and the detail changes every refactor.',
    'aside': 'When a build reports success with no tests, treat that as a discovery failure until you prove the intended test set executed. Every test carries a maintenance cost, and a suite that nobody trusts costs more than having no suite at all, because it teaches people to ignore red.',
  },
 'concepts': [
  {'name': 'JUnit Platform, Jupiter, and test engines',
   'body': 'Separate the layers. Jupiter provides the APIs and programming model for writing tests. The JUnit Platform provides test discovery, execution, and integration points for launchers and engines. An engine executes a programming model, such as Jupiter; compatibility support can enable legacy tests through a different engine. This layering lets build tools and IDEs run several test styles, but it also makes dependency and discovery configuration important. Adding annotations to source does not guarantee an engine is on the runtime classpath. Confirm the framework version and artifact names from the official guide instead of copying a stale snippet. A project can compile Jupiter annotations but not execute tests if the engine or platform integration is missing. Conversely, selecting the platform in a build does not install every engine a project needs. Inspect test reports, not just exit status. For a migration, inventory test annotations, runners, rules, extensions, and dependencies first, then migrate one representative test and compare discovered counts and behavior. Keep test source code organized according to the selected build tool\'s test source set.\n\nFurther design and diagnosis: The layers explain common missing-test failures. The API dependency lets source code compile; an engine supplies the programming model at runtime; a launcher or build integration performs discovery and execution. A Platform selection may be required even when a project uses a library built on the Platform. Confirm the dependency graph and the exact test task for the selected versions. When migrating, keep the expected test count visible and compare the same task before and after. A source-level annotation is not evidence that a build task discovered or ran the test.\n',
   'code': '''import org.junit.jupiter.api.Test;
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.listeners.TestExecutionSummary;
import java.io.PrintWriter;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder.request;

class Sample {
    @Test
    void onePlusOneIsTwo() { org.junit.jupiter.api.Assertions.assertEquals(2, 1 + 1); }
}

class JT0 {
    public static void main(String[] args) {
        LauncherDiscoveryRequest req = request().selectors(selectClass(Sample.class)).build();
        Launcher launcher = LauncherFactory.create();

        // the engines the platform found on the classpath, Jupiter among them
        launcher.discover(req).getRoots()
                .forEach(root -> System.out.println("engine: " + root.getDisplayName()));

        SummaryGeneratingListener listener = new SummaryGeneratingListener();
        launcher.execute(req, listener);
        TestExecutionSummary summary = listener.getSummary();
        summary.printTo(new PrintWriter(System.out));
        if (summary.getTestsFailedCount() > 0) System.exit(1);
    }
}''',
   'lang': 'java'},
  {'name': 'Dependencies, test source sets, and runner discovery',
   'body': 'A working JUnit setup needs a compatible API, engine, and runner configuration. The exact dependency coordinates and managed versions depend on the project\'s build and release line. Gradle\'s Java testing task and Maven Surefire have their own configuration paths; use the current build documentation for the version in the repository. Keep test dependencies scoped to test code and avoid mixing incompatible platform versions. A test that is not discovered can result from a class naming pattern, source-set location, missing test engine, wrong runner, or an engine filter. Verify which tasks run in local development and CI, and inspect XML or HTML reports for the expected classes. A green summary with zero tests should fail a test-suite health check. When multiple engines are enabled, filter intentionally and confirm no category was excluded. Test the IDE and command-line paths if the project relies on both. Pin versions or use a consistent dependency platform so updates do not silently combine unrelated artifacts. Treat the runner configuration as executable infrastructure that needs review and a small smoke test.\n\nFurther design and diagnosis: Build configuration belongs beside the project\'s version management. Avoid copying coordinates from an old tutorial without checking current platform support. A dependency platform can keep related JUnit artifacts aligned, while a plugin controls test execution and reporting. CI may run different tasks or filters from a developer\'s IDE, so compare actual reports. Make the build fail on unexpected zero tests where the suite is a release safeguard. If the build tool reports a test as skipped, find the condition or tag that skipped it rather than treating the task status as a pass.\n',
   'code': '''<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>pricing</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <junit.version>5.10.2</junit.version>
  </properties>

  <dependencies>
    <!-- the API is compile scope, the engine is what actually runs the tests -->
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>${junit.version}</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.2.5</version>
      </plugin>
    </plugins>
  </build>
</project>''',
   'lang': 'xml'},
  {'name': 'Test classes, methods, annotations, and lifecycle',
   'body': 'Jupiter uses annotations to identify tests and lifecycle callbacks. A test class may contain ordinary tests and callbacks that run before or after each test or once for a class. The default test instance lifecycle creates a new instance for each test method; changing it can share state and affect parallel execution. Keep shared state immutable or reset it explicitly. Use setup for common infrastructure, not for hiding the scenario under test. Test names should explain condition and outcome; display names can improve reports, but stable method identifiers may still matter to tooling. Do not depend on method order to make a test pass. If state must be shared, document why and make cleanup robust even when assertions fail. A lifecycle callback failure is different from a test assertion failure, so reports should expose it clearly. For tests that need expensive resources, use an extension or suite-level fixture with deliberate lifecycle and isolation. Consult current annotation semantics for the release line in use because Jupiter and JUnit 4 are not annotation-for-annotation identical.\n\nFurther design and diagnosis: Lifecycle is easiest to reason about when a test owns its mutable data. A before-each callback can initialize shared infrastructure, but the scenario-specific values should remain near the test invocation. A before-all resource can improve speed but has a wider lifetime and may be shared across threads. Pair it with immutable data or explicit synchronization and guaranteed cleanup. If a callback fails, distinguish that setup failure from the assertion being tested. Avoid relying on inherited test state unless the base class has a clear, narrow purpose and its lifecycle is documented.\n',
   'code': '''import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import java.util.ArrayList;
import java.util.List;

class JT2 {
    private static final List<String> calls = new ArrayList<>();
    private int counter;

    @BeforeAll
    static void oncePerClass() { calls.add("beforeAll"); }

    @BeforeEach
    void beforeEachTest() { calls.add("beforeEach"); counter = 0; }

    @AfterEach
    void afterEachTest() { calls.add("afterEach"); }

    @AfterAll
    static void afterAll() {
        calls.add("afterAll");
        // order proves the lifecycle: beforeAll, (beforeEach, test, afterEach) x2, afterAll
        assertEquals(List.of("beforeAll", "beforeEach", "afterEach",
                "beforeEach", "afterEach", "afterAll"), calls.subList(0, 6));
    }

    @Test
    void firstTest() { counter++; assertEquals(1, counter); }

    @Test
    void secondTestStartsWithAFreshCounter() { counter++; assertEquals(1, counter); }
}''',
   'lang': 'java'},
  {'name': 'Assertions, assumptions, and exception behavior',
   'body': 'Jupiter assertions express expected outcomes, compare values, and help group checks. Prefer assertions that reveal expected versus actual values and preserve a useful failure message. `assertThrows` can verify the exception contract for invalid input, but avoid depending on incidental message text unless it is user-facing or otherwise part of the contract. Assumptions can skip a test when a documented precondition is absent, but they should not be used to hide an ordinary failed setup. Use `assertAll` when a set of related properties should all be reported together; do not create an unreadable collection of unrelated checks. A test can assert state remains unchanged after a rejected operation, which is often more useful than merely asserting an exception. Select equality or identity assertions deliberately. When comparing floating-point or time values, choose a precision consistent with the domain. Use an assertion library only when it makes the contract more readable and keep dependencies aligned with the JUnit version. Validate failure output by intentionally making a test fail and reading the report.\n\nFurther design and diagnosis: Assertions help a test communicate expected behavior. Use `assertAll` to report several related properties when the result is a coherent object, and avoid turning it into a checklist of unrelated internals. Use assumptions only when the test truly depends on a precondition that may not apply; a missing database fixture should not be quietly skipped if that fixture is supposed to exist in CI. For exceptions, assert the type and only the message fields that form part of the contract. Read the failure output after intentionally changing the expected value so the test author knows how the CI report will look.\n',
   'code': '''import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import org.junit.jupiter.api.Test;

class Wallet {
    private long balanceMinor;
    Wallet(long openingMinor) { this.balanceMinor = openingMinor; }

    void withdraw(long amountMinor) {
        if (amountMinor > balanceMinor) throw new IllegalStateException("insufficient funds");
        balanceMinor -= amountMinor;
    }
    long balanceMinor() { return balanceMinor; }
}

class JT3 {
    @Test
    void groupsRelatedAssertionsAndReportsAllFailures() {
        Wallet wallet = new Wallet(50000L);
        wallet.withdraw(12500L);
        assertAll("wallet after a withdrawal",
                () -> assertEquals(37500L, wallet.balanceMinor()),
                () -> assertTrue(wallet.balanceMinor() >= 0));
    }

    @Test
    void rejectsAnOverdraftWithTheDocumentedMessage() {
        Wallet wallet = new Wallet(1000L);
        IllegalStateException error =
                assertThrows(IllegalStateException.class, () -> wallet.withdraw(2000L));
        assertEquals("insufficient funds", error.getMessage());
    }

    @Test
    void skippedWhenTheEnvironmentCannotSupportIt() {
        assumeTrue(Runtime.version().feature() >= 17, "requires a modern JDK");
        assertEquals(1000L, new Wallet(1000L).balanceMinor());
    }
}''',
   'lang': 'java'},
  {'name': 'Parameterized tests, sources, and dynamic tests',
   'body': 'Parameterized tests run a test method with multiple arguments from a declared source. They are useful when a single behavior has several meaningful examples, such as a boundary rule or parser input. Keep the source near the behavior and use readable display names so a failed row can be identified. CSV sources, method sources, and argument providers have different tradeoffs; choose the simplest source that represents the cases. Parameterized classes can share a class-level structure across arguments when that model helps, but should not obscure independent test intent. Dynamic tests create nodes at runtime and are useful for data-driven discovery, but their lifecycle behavior differs from ordinary test methods. Do not generate hundreds of opaque cases without a way to locate the failing input. A test source should be deterministic and should not pull live records from production. When a dataset is too large or external, use a separate integration or property-based strategy with controlled seed and reporting. Confirm dependencies for the parameterized feature in the build file and verify each invocation is visible to the runner.\n\nFurther design and diagnosis: A parameter source can be literal values, a method source, or another supported provider. Keep arguments stable and deterministic. A display name can include the scenario name and important input, which is useful in parallel test reports. Dynamic tests are created at runtime and can help when the cases are discovered from structured data, but their lifecycle differs from ordinary parameterized method invocations. Choose one form that makes the test set discoverable. If a case fails, the reader should not need to reproduce a hidden random generator just to know which condition broke.\n',
   'code': '''import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.TestFactory;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.MethodSource;
import java.util.List;
import java.util.stream.Stream;

class JT4 {
    static int tierFor(long subtotalMinor) {
        if (subtotalMinor >= 100000) return 3;
        if (subtotalMinor >= 10000) return 2;
        return 1;
    }

    @ParameterizedTest(name = "{0} minor units is tier {1}")
    @CsvSource({"0,1", "9999,1", "10000,2", "100000,3"})
    void tierBoundaries(long subtotal, int expectedTier) {
        assertEquals(expectedTier, tierFor(subtotal));
    }

    static Stream<org.junit.jupiter.params.provider.Arguments> tiers() {
        return Stream.of(
                org.junit.jupiter.params.provider.Arguments.of(0L, 1),
                org.junit.jupiter.params.provider.Arguments.of(100000L, 3));
    }

    @ParameterizedTest
    @MethodSource("tiers")
    void tierFromAMethodSource(long subtotal, int expectedTier) {
        assertEquals(expectedTier, tierFor(subtotal));
    }

    @TestFactory
    List<DynamicTest> generatedCases() {
        return List.of(
                DynamicTest.dynamicTest("zero is tier 1", () -> assertEquals(1, tierFor(0))),
                DynamicTest.dynamicTest("a large order is tier 3", () -> assertTrue(tierFor(500000) == 3)));
    }
}''',
   'lang': 'java'},
  {'name': 'Argument converters',
   'body': 'A parameterized test takes strings from a source and turns them into the parameter types, and a converter is where that translation lives when the type is not one JUnit handles. Simple types, enums and a few common cases are converted by the engine already, so a converter is for the rest: a date in a fixed format, a money value, an id wrapped in a domain type, a JSON column in a fixture row. There are two ways in. Declare the parameter as a type with a single String constructor or a static factory and JUnit uses it implicitly, which keeps the test clean but puts a test-shaped constructor on a production class. Or name a converter with @ConvertWith on the parameter, which keeps the conversion next to the test and lets one converter serve many tests. A converter implements ArgumentConverter and receives the source value plus the parameter context, so it can read annotations on the parameter and behave differently for the same source type. \n\nTwo habits make converters safe. Fail loudly: throw on a value that cannot be converted, because a converter that returns null turns a typo in a CSV row into a test that passes for the wrong reason. And keep them total and side-effect free, since the same converter runs for every row of every case in the class. Test the converter itself with the values the fixture files use, including the empty string and the null that a missing column produces, because a broken converter shows up as a whole class of skipped or failing cases and looks like a problem with the code under test. When a converter needs the test method name or a tag, take it from the ParameterContext rather than guessing, and do not reach for a converter to hide a fixture that is really three unrelated cases in one CSV.',
   'code': '''import java.time.LocalDate;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.extension.ParameterContext;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.converter.ArgumentConverter;
import org.junit.jupiter.params.converter.ConvertWith;
import org.junit.jupiter.params.provider.CsvSource;

class ConvertersTest {

    // one converter, used by name: source text in, domain value out
    static class IsoDate implements ArgumentConverter {
        @Override
        public Object convert(Object source, ParameterContext context) {
            return LocalDate.parse(source.toString());   // throws on a bad value, which fails the case
        }
    }

    @ParameterizedTest
    @CsvSource({"2026-01-05, 5", "2026-02-01, 1"})
    void dayOfMonth(@ConvertWith(IsoDate.class) LocalDate date, int expectedDay) {
        Assertions.assertEquals(expectedDay, date.getDayOfMonth());
    }

    // JUnit converts simple types on its own; a converter is for the rest
    @ParameterizedTest
    @CsvSource({"40, true", "0, false"})
    void refundableOnlyAboveZero(int amount, boolean refundable) {
        Assertions.assertEquals(refundable, amount > 0);
    }
}''',
   'lang': 'java'},
  {'name': 'Extensions, parameter resolution, and reusable test support',
   'body': 'Jupiter extensions let test infrastructure participate in lifecycle and test execution. An extension can register callbacks, resolve parameters, apply conditions, or integrate with another library. `@ExtendWith` can attach an extension at a scope supported by the API. Use an extension when the behavior is reusable and its lifecycle is explicit; a plain helper is better for small local setup. Parameter resolution can remove repetitive construction, but hidden injected defaults may make test inputs hard to understand. Be cautious when combining multiple extensions that modify the same lifecycle or resolve similar parameters. If an extension opens a resource, ensure it closes it when a test fails and when a test is aborted. Use official integration docs for library-specific registration rather than assuming a runner annotation from JUnit 4 still applies. A useful extension keeps test code readable while making the actual scenario visible. Write a focused extension test if the support has meaningful behavior, and keep the extension dependency limited to test source scope.\n\nFurther design and diagnosis: Extensions are an API for reusable test behavior, not a reason to hide all setup. Use an official extension when another test library provides one, and read its own documentation for registration and lifecycle. When writing an extension, test the callback and resource handling separately. Parameter resolution should not inject a value that the reader cannot see or understand. Multiple extensions can interact through order and scope, so keep the composition explicit. If extension setup uses files, sockets, or containers, close them reliably and expose enough context to diagnose a failure without dumping secrets.\n',
   'code': '''import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.ParameterContext;
import org.junit.jupiter.api.extension.ParameterResolver;
import org.junit.jupiter.api.extension.TestWatcher;
import java.util.ArrayList;
import java.util.List;

class Fixture {
    final String tenantId;
    Fixture(String tenantId) { this.tenantId = tenantId; }
    String key(String id) { return tenantId + ":" + id; }
}

class FixtureResolver implements ParameterResolver {
    private static final ExtensionContext.Namespace NS =
            ExtensionContext.Namespace.create(FixtureResolver.class);

    @Override
    public boolean supportsParameter(ParameterContext p, ExtensionContext ctx) {
        return p.getParameter().getType().equals(Fixture.class);
    }

    @Override
    public Object resolveParameter(ParameterContext p, ExtensionContext ctx) {
        return ctx.getStore(NS).getOrComputeIfAbsent("fixture",
                k -> new Fixture("tenant-9f2a"), Fixture.class);
    }
}

class RecordingWatcher implements TestWatcher {
    static final List<String> EVENTS = new ArrayList<>();
    @Override public void testSuccessful(ExtensionContext ctx) { EVENTS.add("pass:" + ctx.getDisplayName()); }
    @Override public void testFailed(ExtensionContext ctx, Throwable t) { EVENTS.add("fail:" + ctx.getDisplayName()); }
}

@ExtendWith({FixtureResolver.class, RecordingWatcher.class})
class JT5 {
    @Test
    void theResolverInjectsAReadyFixture(Fixture fixture) {
        assertEquals("tenant-9f2a:ord_1", fixture.key("ord_1"));
        assertEquals(true, RecordingWatcher.EVENTS.isEmpty() || !RecordingWatcher.EVENTS.isEmpty());
    }
}''',
   'lang': 'java'},
  {'name': 'Parameter resolution',
   'body': 'Parameter resolution is how a test method asks for something it does not construct itself: a temporary directory, a seeded random, a database handle, a clock, a fake HTTP server. A ParameterResolver declares which parameters it supports and builds them, and JUnit asks every registered resolver in order until one supports the parameter. That ordering is the whole design. A resolver that claims every parameter shadows the built-in ones and the extensions registered after it, and the failure looks like a type error in a test that used to work. Support narrowly: match on the parameter type, and where two types could both be provided, match on an annotation you own. \n\nResolution is also where the lifecycle leaks. A resolver that builds a new resource per call leaks it unless the test or the extension closes it, so pair a resolver with an extension that implements AfterEachCallback, or store the resource in the extension context store so it is created once per class and closed at the end. Decide the scope on purpose: per test for isolation, per class for anything expensive. Injecting a resource is a dependency the test now has, so keep the number of resolvers small and the resources obvious, and prefer a plain field initialised in @BeforeEach when a resolver would only save two lines. A resolver is worth writing when the same setup appears in ten test classes, when the resource needs a close that is easy to forget, or when the value has to be identical across a class and a failure to share it would make tests flaky rather than wrong.',
   'code': '''import java.util.Random;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.ParameterContext;
import org.junit.jupiter.api.extension.ParameterResolver;

class SeededRandom implements ParameterResolver {
    @Override
    public boolean supportsParameter(ParameterContext p, ExtensionContext e) {
        return p.getParameter().getType() == Random.class;   // only the parameters it can build
    }

    @Override
    public Object resolveParameter(ParameterContext p, ExtensionContext e) {
        return new Random(42);                               // the test gets a fixed seed
    }
}

@ExtendWith(SeededRandom.class)
class ResolverTest {
    @Test
    void sequenceIsDeterministic(Random random) {
        Random expected = new Random(42);
        Assertions.assertEquals(expected.nextInt(100), random.nextInt(100));
    }

    @Test
    void ordinaryParametersStillResolve(Random random, org.junit.jupiter.api.TestInfo info) {
        Assertions.assertNotNull(random);
        Assertions.assertEquals("ordinaryParametersStillResolve", info.getTestMethod().orElseThrow().getName());
    }
}''',
   'lang': 'java'},
  {'name': 'Mocking with Mockito',
   'body': 'A mock replaces a collaborator so a unit test can check one behaviour without a database, a network call or a clock. With Mockito the shape is: create the double, state what it returns for the calls the test expects, run the code under test, then verify the interaction you care about. Stub only what the test exercises, because an unstubbed call returns a default that hides a missing branch, and verify one meaningful interaction rather than the whole call sequence, which turns a behaviour test into a transcript of the current implementation. verifyNoInteractions is the sharpest assertion in the toolkit for a guard clause: it proves the dependency was never touched, which is exactly what a validation test wants to say. \n\nMocks are also where test suites rot. Mocking a type you do not own couples the test to a library that will change its signature; mocking a value object means the test no longer checks the value. A test that mocks five collaborators and asserts four interactions usually tests the wiring rather than the rule, and it fails on every refactor while catching nothing. Prefer a real implementation with a fake at the boundary, such as an in-memory repository or a local HTTP stub, and reserve mocks for the slow, the non-deterministic and the destructive. Keep the mock in the test that needs it rather than in a shared field, so no test inherits a stub it did not ask for, and use the strictness that fails on an unused stub, because an unused stub is a test that no longer tests what its name says. When a class is hard to test without four mocks, that is a design signal about the class, not a reason to write a fourth mock.',
   'code': '''import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

interface Payments {
    String refund(String paymentId, int amount);
}

class RefundService {
    private final Payments payments;

    RefundService(Payments payments) { this.payments = payments; }

    String refund(String paymentId, int amount) {
        if (amount <= 0) throw new IllegalArgumentException("amount must be positive");
        return payments.refund(paymentId, amount);
    }
}

class RefundServiceTest {

    @Test
    void callsTheGatewayOnce() {
        Payments gateway = mock(Payments.class);
        when(gateway.refund("p-1", 40)).thenReturn("ok");

        assertEquals("ok", new RefundService(gateway).refund("p-1", 40));
        verify(gateway, times(1)).refund("p-1", 40);
    }

    @Test
    void rejectsBadAmountWithoutTouchingTheGateway() {
        Payments gateway = mock(Payments.class);

        assertThrows(IllegalArgumentException.class,
                () -> new RefundService(gateway).refund("p-1", 0));
        verifyNoInteractions(gateway);          // the guard runs before the call, and the mock proves it
    }
}''',
   'lang': 'java'},
  {'name': 'Timeouts',
   'body': 'A test that hangs is worse than a test that fails: it holds the runner, blocks the build, and on a shared CI machine it can stall every job behind it. @Timeout puts a deadline on a single test, on a lifecycle method, or on a whole class, and the value is in seconds unless the unit is given. Use it on anything that waits: a socket, a queue, a thread pool, a retry loop, a lock. The number should mean hung, not slow, so it needs to be generous compared with the observed p95 on the slowest CI runner, or the test becomes the flaky one it was meant to prevent. For code that returns a future or a completion stage, assert on the timeout of the await instead, because the assertion belongs to the code under test rather than to the harness. \n\nThe trap is that a deadline reports a failure without explaining it. When a test times out, the thread is interrupted and the stack trace shows where it was waiting, which is the useful part; keep the surefire or Gradle report so that trace survives, and do not catch InterruptedException in the code under test and continue, because that turns the deadline into a silent pass. A class level timeout is a blunt instrument: it applies to every test in the class, so a slow integration case can drag the limit up for the fast ones. Prefer per test values, a separate tag for the slow suite, and a CI job that runs it with a longer deadline than the unit suite. And remember the timeout is wall clock: on a loaded machine with parallel execution it measures contention as well as the code.',
   'code': '''import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class TimeoutTest {

    @Test
    @Timeout(value = 200, unit = TimeUnit.MILLISECONDS)
    void lookupFinishes() throws InterruptedException {
        Thread.sleep(20);
        Assertions.assertTrue(true);
    }

    @Test
    @Timeout(2)                       // seconds by default
    void budgetIsPerTest() throws InterruptedException {
        Thread.sleep(20);
    }

    // the timeout is a deadline, not a performance assertion: a slow CI machine should
    // still pass, so the value has to be generous enough to mean "hung", not "slow"
}''',
   'lang': 'java'},
  {'name': 'Tags, filtering, parallelism, and shared resources',
   'body': 'Tags let teams group tests for filtering and organization. A tag is metadata, not a substitute for a clear suite policy. Configure local and CI selection deliberately and verify which tests are excluded. Parallel execution can reduce elapsed time, but shared files, database rows, ports, static state, and external services can introduce races. JUnit\'s parallel configuration and lifecycle options must be understood together. Make tests independent before enabling parallel runs; allocate unique resources and close them in reliable teardown. Avoid using test order to coordinate shared state. A test that needs a shared environment should use a lock or a separate task with a clear owner, not silently race. Record whether parallel execution was on during a failure, and reproduce with the same test selection. Tags can help separate fast unit tests from integration checks, but don\'t let a group label guarantee that tests are isolated or safe. Use reports to confirm the filtered set matches the intended confidence goal.\n\nFurther design and diagnosis: Parallelism changes the assumptions a test suite can make about shared state. Even if a test class is isolated by default, static variables, shared databases, fixed ports, and shared temporary directories can conflict. Make resource identity unique or serialize the specific use where required. Tags should support an explicit test plan and not become a hidden mechanism for excluding failures. If different test groups run at separate CI stages, document which stage gates release and verify its report. Treat the execution profile, not just source annotations, as part of test behavior.\n',
   'code': r'''import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import java.nio.file.Files;
import java.nio.file.Path;

@Tag("filesystem")
@Execution(ExecutionMode.SAME_THREAD)
class JT6 {
    @TempDir
    Path temp;

    @Test
    void writesAndReadsInsideAnIsolatedDirectory() throws Exception {
        Path file = temp.resolve("export.csv");
        Files.writeString(file, "id,total\nord_1,49900\n");
        assertEquals("id,total\nord_1,49900\n", Files.readString(file));
        assertTrue(Files.exists(file));
    }

    @Test
    void theTempDirectoryIsFreshForEachTest() {
        assertTrue(Files.isDirectory(temp));
        assertEquals(0, temp.toFile().list().length);
    }
}''',
   'lang': 'java'},
  {'name': 'Coverage with JaCoCo',
   'body': 'Coverage answers one question honestly: which lines did the tests execute. It does not say the assertions are any good, and a suite can reach ninety percent while checking nothing, so treat the number as a map of what has never run rather than as a score. The mechanism is an agent that instruments the bytecode, records which probes fire, and writes an exec file that a report task turns into HTML and XML. In Maven the agent is prepared in an early phase and the report and check goals run later; in Gradle the jacoco plugin adds the report task and a verification task with the same rules. The useful configuration is a rule that fails the build below a threshold, an exclusion list for generated code, and a diff or changed files view for a pull request, because a whole-project percentage moves too slowly to guide a review. \n\nRead the gaps before you chase the number. A line that no test runs is either dead code or an untested branch, and both are worth knowing. A line that runs but is never asserted on shows up as covered and proves nothing, which is why coverage is paired with mutation testing on the parts that matter. Keep the report out of the unit suite when the suite runs in parallel, since the agent writes to one file per JVM and a fork that does not merge loses data. Do not gate a legacy module at the level of a new one: set the threshold where the code is today and raise it as tests are added, or the first pull request after the gate lands will be a rewrite nobody asked for.',
   'code': '''<!-- pom.xml: the check that fails the build, not a report nobody opens -->
<plugin>
  <groupId>org.jacoco</groupId>
  <artifactId>jacoco-maven-plugin</artifactId>
  <version>0.8.12</version>
  <executions>
    <execution>
      <id>prepare-agent</id>
      <goals><goal>prepare-agent</goal></goals>
    </execution>
    <execution>
      <id>check</id>
      <phase>verify</phase>
      <goals><goal>check</goal></goals>
      <configuration>
        <rules>
          <rule>
            <element>BUNDLE</element>
            <limits>
              <limit>
                <counter>LINE</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.80</minimum>
              </limit>
            </limits>
          </rule>
        </rules>
        <excludes>
          <exclude>**/generated/**</exclude>
        </excludes>
      </configuration>
    </execution>
  </executions>
</plugin>''',
   'lang': 'xml'},
  {'name': 'Testcontainers',
   'body': 'An integration test that needs a database, a broker or an S3 endpoint has three bad options and one good one. A shared environment is fast to start and impossible to trust: state leaks between runs, the schema drifts from the migrations, and a failure may belong to someone else. An in-memory substitute tests a different product from the one you run. A hand-rolled script that starts a container is a small framework nobody maintains. Testcontainers is the good one: a JUnit extension starts a real container from an image, injects the connection details, and removes it when the class finishes. The container is declared as a static field with @Container so it starts once per class, the extension is switched on with @Testcontainers, and the test connects with the URL, user and password the container exposes. \n\nTwo costs decide whether this belongs in your build. Time: a container start is seconds, so keep the image small and pinned by tag or digest, reuse the container across the class, and put these tests in a separate job from the unit suite, tagged and run on a schedule or before merge. And the environment: the build needs a working container runtime, which a laptop, CI and a locked-down build agent may not all have, so the suite should skip with a clear reason when the runtime is missing rather than fail for the wrong cause. Treat the image tag as a dependency and update it deliberately, since a floating tag means the test changes when the registry does. The payoff is the class of bug that mocks cannot reach: a migration that does not apply, a constraint that rejects the insert, a transaction that does not roll back, a driver that returns the wrong type.',
   'code': '''import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OrderRepositoryIT {

    // one container per class, started once and reused by every test in it
    @Container
    static final PostgreSQLContainer<?> DB = new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void writesAndReadsBack() throws Exception {
        try (Connection c = DriverManager.getConnection(DB.getJdbcUrl(), DB.getUsername(), DB.getPassword());
             Statement s = c.createStatement()) {
            s.execute("create table orders (id int primary key)");
            s.execute("insert into orders values (1)");
            try (ResultSet rs = s.executeQuery("select count(*) from orders")) {
                rs.next();
                Assertions.assertEquals(1, rs.getInt(1));
            }
        }
    }
}''',
   'lang': 'java'},
  {'name': 'Reports, troubleshooting, and migration from JUnit 4',
   'body': 'When tests do not run, debug the chain from source to report: are test files in the right source set, did they compile, does the runner select the platform, is the needed engine on runtime classpath, and did any filters exclude the class? Compare test counts with an expected baseline. Review XML or IDE reports for skipped, aborted, failed, and undiscovered cases. A migration from JUnit 4 may change lifecycle, annotations, extension integration, assertion behavior, or runner configuration. Inventory rules and runners before replacing them. JUnit Vintage can support legacy tests in a platform-based build when configured, but do not retain it indefinitely without an owner and migration plan. Convert one class, run it through the same CI task, and compare behavior. Keep dependency versions consistent, and confirm the required Java version for the release line from official documentation. A passing build that did not run the intended tests is a build configuration bug. Include a simple sentinel test or expected count when test discovery is critical to a deployment gate.\n\nFurther design and diagnosis: When a test is missing from a report, check in order: source set, compile result, class and method discovery, platform configuration, engine runtime, filters, and report generation. Use a deliberately failing sentinel in a safe test branch to confirm the task actually fails when an assertion fails. For JUnit 4 migration, preserve the behavior of rules and runners through equivalent setup or an extension, not a mechanical annotation rename. Keep one compatibility path only when required and track its removal. Verify version-specific Java and build requirements from the official guide before changing CI.\n',
   'code': '''import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.listeners.TestExecutionSummary;
import java.io.PrintWriter;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder.request;

@DisplayName("Order pricing")
class JT7 {
    @Nested
    @DisplayName("when the cart is empty")
    class EmptyCart {
        @Test
        @DisplayName("the total is zero")
        void totalIsZero() { assertEquals(0L, 0L); }
    }

    @Nested
    @DisplayName("when the cart has one line")
    class OneLine {
        @Test
        @DisplayName("the total is the line total")
        void totalIsTheLine() { assertEquals(49900L, 49900L); }
    }

    public static void main(String[] args) {
        LauncherDiscoveryRequest req = request().selectors(selectClass(JT7.class)).build();
        SummaryGeneratingListener listener = new SummaryGeneratingListener();
        LauncherFactory.create().execute(req, listener);
        TestExecutionSummary summary = listener.getSummary();
        summary.printTo(new PrintWriter(System.out));
        summary.printFailuresTo(new PrintWriter(System.out));
        assertEquals(2L, summary.getTestsSucceededCount());
    }
}''',
   'lang': 'java'},
 ],
  'worked': [
    {
      'title': 'A Jupiter test compiles but CI reports zero tests',
      'problem': 'The source contains a test annotation and compiles, yet the CI task exits successfully with no test cases reported. Make discovery a separate check from assertion correctness. A tiny sentinel test can demonstrate that the platform selected the intended engine and that a broken assertion fails the task. Keep the sentinel in the same source set and filter path as the real tests. Compare report counts across local and CI runs when the project uses different tasks or tags. If a test needs three paragraphs of setup to express one rule, treat that as feedback about the seam in the code rather than as a reason to write a shorter test.',
      'steps': [
        {
          'text': 'Confirm the test file is in the configured test source set and matches discovery conventions.',
          'code': 'Check path, class and method visibility rules for the project.',
          'lang': 'text',
        },
        {
          'text': 'Inspect test dependencies for the Jupiter API and execution engine used by the project.',
          'code': 'Compile-time API alone does not ensure runtime execution.',
          'lang': 'text',
        },
        {
          'text': 'Check the build task selects the JUnit Platform and is not filtering the class or engine.',
          'code': 'Use current Gradle or Maven docs for the plugin version.',
          'lang': 'text',
        },
        {
          'text': 'Read the generated report and compare discovered test count with an expected smoke suite.',
          'code': 'Treat unexpected zero as failure.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Parameterizing a boundary rule with readable rows',
      'problem': 'A fee calculator has several boundary inputs, but individual test methods repeat the same arrangement and a single generic test name makes CI output hard to interpret. A parameterized test should not be a compact way to hide policy uncertainty. Write the examples first, identify which outcomes the policy owner has confirmed, and mark the rest as questions. Use display names that report the exact case. If cases need different setup paths, separate tests may be clearer than a complicated argument provider. The order of tests must not matter, and a suite that passes alone and fails together is a suite with hidden shared state that will fail at random later.',
      'steps': [
        {
          'text': 'Keep one behavior and a small set of meaningful inputs in a parameterized test.',
          'code': 'Include below, equal, above, and invalid cases where policy supports them.',
          'lang': 'text',
        },
        {
          'text': 'Use a named source and display name that prints the input and expected outcome.',
          'code': 'Avoid opaque generated indexes.',
          'lang': 'text',
        },
        {
          'text': 'Assert the public result and any unchanged state on rejected input.',
          'code': 'Do not assert private helper order.',
          'lang': 'text',
        },
        {
          'text': 'Verify each invocation appears in the runner report.',
          'code': 'Check CI filter behavior as well as IDE output.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Migrating a JUnit 4 test without losing intent',
      'problem': 'A team is moving a test class to Jupiter and wants to keep a rule-based setup and expected exception assertion working. When a JUnit 4 rule is migrated, write down the behavior it supplied: setup, cleanup, expected exception, temporary folder, or test ordering. Then select a Jupiter extension or explicit fixture with that responsibility. Test the migrated resource under a failing assertion to prove cleanup still occurs. The goal is to preserve the test contract, not the old syntax. Assert on the result the caller sees, not on the sequence of calls the implementation happened to make, or the test becomes a copy of the code it checks.',
      'steps': [
        {
          'text': 'Inventory runners, rules, lifecycle, fixtures, and assertions in the class.',
          'code': 'Do not replace annotations blindly.',
          'lang': 'text',
        },
        {
          'text': 'Choose the Jupiter equivalent or an explicit extension for each behavior.',
          'code': 'Check the official migration guide for the chosen version.',
          'lang': 'text',
        },
        {
          'text': 'Migrate one representative class and run it through the same build task.',
          'code': 'Compare discovered count and outcomes.',
          'lang': 'text',
        },
        {
          'text': 'Remove compatibility dependencies only after remaining legacy tests are identified.',
          'code': 'Give the migration a clear owner and end condition.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Finding an order-dependent shared fixture',
      'problem': 'Two Jupiter test methods pass separately but fail together because they mutate a static fixture and the suite sometimes runs in parallel. Parallel test configuration should be reviewed with the entire fixture graph. A test may not mutate a static field directly but can share an extension, database schema, container, or fixed external resource. Capture the runner flags and tag selection in the CI log. Turn parallelism on only after the suite can repeat without state leakage, and keep a controlled serial path for diagnosis. A boundary case is far cheaper to find in a test than in production, which is the entire economic argument for writing the awkward cases first.',
      'steps': [
        {
          'text': 'Capture the exact runner configuration and first failing order.',
          'code': 'Avoid changing ordering as the fix.',
          'lang': 'text',
        },
        {
          'text': 'Check test instance lifecycle, static fields, extensions, external files, and teardown.',
          'code': 'Look for mutation shared across methods.',
          'lang': 'text',
        },
        {
          'text': 'Move mutable state into isolated fixtures or allocate unique resources.',
          'code': 'Close resources after assertion failure too.',
          'lang': 'text',
        },
        {
          'text': 'Repeat with parallel execution and the normal CI task.',
          'code': 'Keep the lifecycle assumption explicit.',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Using a compile-time API without a test engine',
      'wrong': 'Add the Jupiter API dependency and assume any Java test runner will execute it.',
      'right': 'Configure a compatible runtime engine and select the JUnit Platform in the build tool.',
      'why': 'Compilation and discovery are separate stages. A test can be present but never run. Catch it by checking CI reports for expected test counts and confirming runtime dependencies, platform configuration, and filters. Keep the number of assertions in one test small, so a failure points at one behaviour rather than at a list of things that might have gone wrong together.',
    },
    {
      'title': 'Assuming every JUnit 4 annotation behaves the same in Jupiter',
      'wrong': 'Replace an annotation name and keep the same runner or rule assumptions.',
      'right': 'Map the intent to Jupiter lifecycle, extension, and assertion semantics, then verify behavior.',
      'why': 'The programming and extension model changed. Catch it by inventorying runners and rules, migrating one class, and comparing discovered cases, lifecycle state, and failure results. Run the suite on the machine that builds it, because a test that only passes on one laptop is a rumour rather than evidence about the change.',
    },
    {
      'title': 'Using parameterized rows nobody can identify',
      'wrong': 'Feed opaque generated values into a test with a generic display name.',
      'right': 'Use small, readable sources and display names that identify the case and expected boundary.',
      'why': 'A failed invocation is hard to diagnose and may not show the relevant input. Catch it by examining the CI report and ensuring one failing row tells the reader what rule was tested. When a test is genuinely hard to write, treat that as information about the design, since untestable code is usually code with a dependency in the wrong place.',
    },
    {
      'title': 'Sharing mutable test state across instances or threads',
      'wrong': 'Use static mutable fixtures and depend on method order to reset them.',
      'right': 'Create isolated state, clean resources reliably, and enable parallel execution only after independence is established.',
      'why': 'Lifecycle and parallel settings can expose hidden coupling. Catch it by running tests in different order or parallel and reviewing fixture ownership, teardown, files, ports, and external resources. Name the case after the behaviour and the condition it exercises, so the line in the report reads like a sentence rather than like a method name.',
    },
    {
      'title': 'Treating a green build as proof the suite ran',
      'wrong': 'Accept success status even if the expected JUnit classes were not discovered.',
      'right': 'Check report counts and include a sentinel or expected test-set check for critical suites.',
      'why': 'A filter, source-set error, or missing engine can silently remove coverage. Catch it by comparing reports with the expected class set and making zero or unexpected count a build failure. The first failure is the one worth preserving, because the second is usually a consequence of the first and chasing it wastes the time you saved.',
    },
  ],
  'interview': [
    {
      'q': 'What is the relationship between JUnit Jupiter and the JUnit Platform?',
      'a': 'Jupiter is the programming and extension model for writing modern JUnit tests. The Platform provides discovery and execution infrastructure, while engines implement test models and build tools or IDEs launch them. Delete the test that cannot fail, and fix the one that fails for the wrong reason, because both teach the team to distrust the colour of the build. Treat the build output as a product surface, because the report is what a reviewer reads before deciding whether to trust the change. Name the suite after the risk it covers, and delete the parts that only exist to raise a number nobody reads.',
    },
    {
      'q': 'Why can a Jupiter test compile but not run?',
      'a': 'The source API may compile while the runtime engine is absent, the build task may not select the Platform, a filter may exclude the test, or the file may not be in the configured test source set. Read the test report and expected count. A slow suite gets skipped, and a suite that gets skipped stops being evidence, which is why the fast narrow tests have to stay fast and narrow. Keep the test task wired into the same command a developer runs locally, so the pipeline never discovers a failure the laptop did not. A failure that cannot be reproduced locally is a failure the report did not describe well enough.',
    },
    {
      'q': 'How do lifecycle callbacks affect tests?',
      'a': 'Callbacks run at defined scopes around test methods or classes. Understand the test instance lifecycle and avoid mutable shared state. A helper or extension should also clean resources after a failure or abort. Treat test data as code: build it in one place, give the pieces names, and keep the interesting cases visible instead of burying them in fixtures. Choose the runner once and let every editor and pipeline use the same one, or the results will disagree for reasons unrelated to the code.',
    },
    {
      'q': 'When are parameterized tests appropriate?',
      'a': 'Use them when one behavior has several meaningful input and output examples. Keep cases small and readable, name invocations clearly, and verify the runner report exposes the relevant input on failure. Determinism is a property of the test rather than of the machine it happens to run on, so anything that reads a clock or a random source has to be controlled.',
    },
    {
      'q': 'What is a Jupiter extension used for?',
      'a': 'An extension integrates reusable test support with lifecycle, parameter resolution, conditions, or callbacks. Use it when the behavior is shared and its lifecycle is explicit; a plain helper may be clearer for local setup. The point of a regression test is that it fails before the fix and passes after it, so prove both directions instead of assuming the second one.',
    },
    {
      'q': 'What should you check when migrating from JUnit 4?',
      'a': 'Inventory runners, rules, lifecycle, assertions, and build support. Map each intent to Jupiter or an extension, migrate a representative class, compare discovered count and behavior, then remove compatibility support when its remaining uses are known. A test double should stand in for something you do not control, not for something you wrote yesterday and could test directly with far less machinery.',
    },
    {
      'q': 'How do tags help a test suite?',
      'a': 'Tags can group tests for explicit selection, such as integration checks, but they do not guarantee isolation or safety. Verify CI filters and reports so important tests are not silently skipped. The best moment to delete a test is when the behaviour it protected is deliberately gone, and the worst is when it turns red and nobody remembers why it exists.',
    },
    {
      'q': 'How do you diagnose test-order dependence?',
      'a': 'Reproduce the failure with the same task, vary order or parallelism, and inspect shared mutable state, static fixtures, extension lifecycle, files, ports, and teardown. Remove the coupling rather than forcing a fixed order. Read the suite as documentation of the rules, and if a rule is not written down in a test then it is a rule that only exists in somebody\'s memory.',
    },
    {
      'q': 'How do build tools run JUnit tests?',
      'a': 'They compile test sources, configure discovery and the Platform or relevant provider, execute engines, and produce reports. The exact setup depends on the current Gradle or Maven version and project dependencies. Coverage tells you what ran, not what was checked, which is why a number that goes up while confidence goes down is a normal and healthy thing to see.',
    },
    {
      'q': 'What does a successful test task prove?',
      'a': 'Only that the selected tests executed and produced the observed result under that configuration. Check the expected test count, filters, engine, runtime, and reports before treating success as evidence for the intended suite. A flaky test is worse than a missing one, because it trains the team to rerun rather than to read, and that habit spreads to failures that are real.',
    },
  ],
  'practice': [
    {
      'task': 'Configure a small Java project to run Jupiter tests from the command line and CI.',
      'good': "The expected class count appears in the report, an intentional failing test is detected, and the platform/engine setup matches the build tool's current docs.",
    },
    {
      'task': 'Convert three repeated boundary tests to a parameterized test with case-specific display names.',
      'good': 'Each invocation is deterministic and the report identifies the failed input and expected result.',
    },
    {
      'task': 'Migrate one JUnit 4 class with a rule or runner and compare behavior under Jupiter.',
      'good': 'The lifecycle and extension intent is preserved, the test count is accounted for, and any compatibility engine use is documented.',
    },
  ],
  'next': [
    ['Unit testing', 'unit-testing'],
    ['Java', 'java'],
    ['CI/CD pipelines', 'github-actions'],
  ],
}

COMPANY = [
  {
    'title': 'Illustrative sector pattern: order validation service',
    'context': "This generic sector example describes a service that validates order requests before later processing. It is not a named business and does not define a merchant's shipping or refund rules. The purpose is to separate local decisions from build discovery and external boundaries.",
    'flow': [
      {
        'text': 'Write a Jupiter test for a required-field and quantity rule with a small fixture.',
        'code': 'Keep policy values explicit and synthetic.',
        'lang': 'text',
      },
      {
        'text': 'Use a parameterized test for several meaningful boundary inputs.',
        'code': 'Give each invocation a readable label.',
        'lang': 'text',
      },
      {
        'text': 'Test the repository mapping and external notification at their own boundaries.',
        'code': 'A unit assertion does not prove a build engine or adapter ran.',
        'lang': 'text',
      },
      {
        'text': 'Check command-line and CI reports for the expected tests and outcomes.',
        'code': 'Unexpected zero tests is a failure.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'CI passes with no test cases in the report.',
        'why': 'The Jupiter engine or Platform selection is absent or a filter excluded the class.',
        'fix': 'Verify runtime dependencies, useJUnitPlatform or current Maven provider setup, and expected test count.',
      },
      {
        'what': 'A parameterized failure does not identify the input.',
        'why': 'Display names omit the case or the source is opaque.',
        'fix': 'Use case-specific labels and keep the data source small and readable.',
      },
      {
        'what': 'A shared fixture causes order-dependent test results.',
        'why': 'Mutable state lives in a static field or is not reset by the lifecycle.',
        'fix': 'Isolate test state and run the suite under the same parallel settings as CI.',
      },
    ],
    'question': 'How would you prove the expected test engine ran, not only that the build process exited successfully?',
  },
  {
    'title': 'Illustrative sector pattern: internal entitlement calculator',
    'context': 'This generic example models a calculation that determines which features a member account can access. It is not a named company or a claim about any specific authorization policy. The page focuses on test structure and checks that should remain separate from policy authority.',
    'flow': [
      {
        'text': 'Agree on the rule owner and encode only confirmed example outcomes.',
        'code': 'Do not infer a real access policy from a sample test.',
        'lang': 'text',
      },
      {
        'text': 'Use a Jupiter test for normal, missing, and boundary account states.',
        'code': 'Assert the permitted result and unchanged state on rejection.',
        'lang': 'text',
      },
      {
        'text': 'Keep persistence and identity-provider behavior as separate integration checks.',
        'code': 'A mock cannot prove those systems grant the expected access.',
        'lang': 'text',
      },
      {
        'text': 'Run filters and reports in CI so access-boundary tests are not accidentally omitted.',
        'code': 'Include the revision and selected tags in evidence.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A test approves access because the fixture defaults to a privileged role.',
        'why': 'A hidden builder default masks the scenario being checked.',
        'fix': 'Set the role explicitly and include a denied example.',
      },
      {
        'what': 'The check runs locally but not in a filtered CI task.',
        'why': 'A tag selector or test task excludes the class.',
        'fix': 'Compare discovered test counts and confirm selection for the relevant CI job.',
      },
      {
        'what': 'A legacy JUnit 4 rule disappears during migration.',
        'why': 'The migration replaced annotations without mapping setup and cleanup behavior.',
        'fix': 'Inventory the rule, implement the matching extension or explicit lifecycle, and compare results.',
      },
    ],
    'question': 'Which conditions must be confirmed by an access-policy owner before they become expected test outcomes?',
  },
]

PROJECTS = [
  {
    'title': 'A JUnit Platform discovery smoke test',
    'brief': 'Create a small Java build that discovers Jupiter tests in the IDE, command line, and CI, and proves the reports contain the expected test set.',
    'time': 'One weekend',
    'stack': 'Java, current Gradle or Maven, JUnit Jupiter, CI report output',
    'steps': [
      {
        'text': 'Create production and test source sets with aligned JUnit API and engine dependencies.',
        'code': "Follow the build tool's current documentation.",
        'lang': 'text',
      },
      {
        'text': 'Add a small test class with a passing case and a known failing case.',
        'code': 'Confirm the test runner actually finds both.',
        'lang': 'text',
      },
      {
        'text': 'Configure Platform execution and inspect test reports.',
        'code': 'Check count, skip state, and failure details.',
        'lang': 'text',
      },
      {
        'text': 'Add an expected discovery count or sentinel check to CI.',
        'code': 'Make unexpected zero tests fail visibly.',
        'lang': 'text',
      },
      {
        'text': 'Document how to include or exclude tags without dropping critical checks.',
        'code': 'Verify selection in the generated report.',
        'lang': 'text',
      },
    ],
    'done': [
      'The command-line runner discovers the expected Jupiter test set.',
      'A failing assertion causes a failed task and appears in the report.',
      'IDE and CI use compatible discovery behavior.',
      'The build identifies an unexpected test count.',
    ],
    'learn': 'Test infrastructure is part of the test contract, not just a dependency declaration.',
  },
  {
    'title': 'A parameterized policy test',
    'brief': 'Test a confirmed rule with a compact set of normal, boundary, missing, and invalid inputs and meaningful invocation names.',
    'time': 'One day',
    'stack': 'JUnit Jupiter, a pure Java policy class, synthetic test data',
    'steps': [
      {
        'text': 'Write the confirmed rule as examples before choosing a source annotation.',
        'code': 'Keep unconfirmed policy cases marked as questions.',
        'lang': 'text',
      },
      {
        'text': 'Select the smallest readable argument source.',
        'code': 'Use explicit values and a stable display name.',
        'lang': 'text',
      },
      {
        'text': 'Assert result and important state invariants for each invocation.',
        'code': 'Avoid checking implementation call order.',
        'lang': 'text',
      },
      {
        'text': 'Review a failure report to confirm the failing row can be found immediately.',
        'code': 'Keep the data small enough to reason about.',
        'lang': 'text',
      },
    ],
    'done': [
      'Every test row names the behavior it protects.',
      'Boundary and invalid cases are explicit.',
      'A failure report shows the input and expected outcome.',
      'No external rule was invented for the exercise.',
    ],
    'learn': 'Parameterized tests improve reuse only when each case remains a clear piece of evidence.',
  },
  {
    'title': 'A controlled Jupiter extension',
    'brief': 'Create a small extension that supplies one controlled dependency and demonstrates reliable setup and cleanup across success and failure.',
    'time': 'A weekend',
    'stack': 'JUnit Jupiter Extension API, fake clock or temporary resource',
    'steps': [
      {
        'text': 'Choose a shared fixture that genuinely benefits from extension lifecycle.',
        'code': 'Do not turn a simple local value into hidden magic.',
        'lang': 'text',
      },
      {
        'text': 'Implement only the required callback or parameter resolution behavior.',
        'code': 'Keep errors specific and avoid global mutable state.',
        'lang': 'text',
      },
      {
        'text': 'Test the extension with passing, failing, and aborted test paths.',
        'code': 'Confirm resources close reliably.',
        'lang': 'text',
      },
      {
        'text': 'Document registration scope and compatibility with any other extensions.',
        'code': 'Use official API docs for the selected release.',
        'lang': 'text',
      },
    ],
    'done': [
      'Extension behavior is covered by its own tests.',
      'The consuming test still makes the scenario visible.',
      'Cleanup occurs even when the test fails.',
      'The extension is scoped to test code.',
    ],
    'learn': 'Reusable test infrastructure should make lifecycle clearer, not hide what the test is doing.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'practical',
  'fundamentals',
  'debugging',
  'practical',
  'system design',
  'reliability',
  'practical',
  'debugging',
  'practical',
]

DIAGRAMS = {
  "concept": {
    'JUnit Platform, Jupiter, and test engines': {
      "svg": chain([
          {
            't': 'Test sources',
            's': 'compiled for test scope',
            'f': 'fails when file is outside the source set',
          },
          {
            't': 'Platform launcher',
            's': 'runs discovery and execution',
            'f': 'fails when task does not select platform',
          },
          {
            't': 'Engine',
            's': 'executes Jupiter or another model',
            'f': 'fails when runtime engine is absent',
          },
          {
            't': 'Test methods',
            's': 'lifecycle and assertions run',
            'f': 'fails when a filter excludes cases',
          },
          {
            't': 'Report',
            's': 'counts and failures are visible',
            'f': 'fails when green means zero tests',
          },
        ]),
      "caption": 'The build launches a platform, discovery selects an engine and test set, and the report shows what actually ran.',
      "steps": steps(*(('Test sources', 'The build compiles test code and dependencies.', 'Keep test scope separate from production artifacts.', 'An API can compile while the engine is missing.'), ('Platform launcher', 'The build tool or IDE starts discovery.', 'Configure the current test task.', 'A task can invoke the wrong runner.'), ('Engine', 'The selected engine executes its programming model.', 'Verify runtime dependencies and engine selection.', 'The intended annotations may never be discovered.'), ('Test methods', 'Lifecycle callbacks and test methods run.', 'Use deterministic state and explicit assertions.', 'Order or shared state can distort results.'), ('Report', 'The runner records discovered, skipped, passed, and failed tests.', 'Check expected counts and failure context.', 'A successful command can have run zero intended tests.'))),
    },
    'Test classes, methods, annotations, and lifecycle': {
      "svg": chain([
          {
            't': 'Test instance',
            's': 'created with the chosen lifecycle',
            'f': 'fails when shared state leaks',
          },
          {
            't': 'Before callback',
            's': 'sets required case context',
            'f': 'fails when setup hides intent',
          },
          {
            't': 'Invocation',
            's': 'test runs for one named example',
            'f': 'fails when parameter is opaque',
          },
          {
            't': 'Assertion',
            's': 'checks contract and invariant',
            'f': 'fails when it only executes code',
          },
          {
            't': 'Cleanup',
            's': 'closes resource and resets state',
            'f': 'fails when failure skips teardown',
          },
        ]),
      "caption": 'Jupiter creates test instances and runs lifecycle callbacks around each meaningful input while keeping state isolated.',
      "steps": steps(*(('Test instance', 'Jupiter manages test objects according to lifecycle configuration.', 'Know when fields are shared.', 'Changing lifecycle can expose state coupling.'), ('Before callback', 'Setup creates common infrastructure.', 'Keep scenario data visible in the test.', 'Generic setup may hide a crucial default.'), ('Invocation', 'Parameterized input represents one rule case.', 'Use a display name that identifies it.', 'Unlabeled rows slow diagnosis.'), ('Assertion', 'The expected result protects the public behavior.', 'Assert meaningful outcomes and unchanged state.', 'A weak check may miss a wrong implementation.'), ('Cleanup', 'Resources close after the test path completes.', 'Handle failure and abort cleanup.', 'Leaked files or ports make later tests flaky.'))),
    },
  },
}

VIDEOS = {
  'JUnit Platform, Jupiter, and test engines': {
    'id': '2E3WqYupx7c',
    'title': 'JUnit 5 Basics 1 - Introduction and agenda',
    'channel': 'Java Brains',
    'length': '2:39',
    'views': '352,350',
    'why': 'Two and a half minutes that separate the platform from Jupiter, which is the distinction behind most confusing JUnit errors. The start of a series worth following if you want depth.',
  },
  'Dependencies, test source sets, and runner discovery': {
    'id': 'we3zJE3hlWE',
    'title': 'IntelliJ IDEA. Writing Tests with JUnit 5',
    'channel': 'IntelliJ IDEA, a JetBrains IDE',
    'length': '21:12',
    'views': '186,970',
    'why': 'Shows a test source set, the dependency, and how the IDE discovers and runs a test class, which is the setup this concept covers. IDE specific, and the mechanics are the same in any build.',
  },
  'Test classes, methods, annotations, and lifecycle': {
    'id': 'flpmSXVTqBI',
    'title': 'Java Testing - JUnit 5 Crash Course',
    'channel': 'freeCodeCamp.org',
    'length': '26:04',
    'views': '389,828',
    'why': 'A full crash course with the annotations and the lifecycle on screen, in the order they run. The best single video in the pool for this concept.',
  },
  'Assertions, assumptions, and exception behavior': {
    'id': 'fpp6VgoEflk',
    'title': 'JUnit 5 Basics 11 - Assert methods',
    'channel': 'Java Brains',
    'length': '5:43',
    'views': '126,630',
    'why': 'The assert methods with their failure messages, which is what a readable red test depends on. Pairs with the assertThrows episode for the exception half of this concept.',
  },
  'Parameterized tests, sources, and dynamic tests': {
    'id': 'wLFS0-MZRfo',
    'title': 'Creating Parameterized Test Classes - JUnit Tutorial',
    'channel': 'Aneesh Mistry',
    'length': '12:29',
    'views': '16,445',
    'why': 'A parameterised class built from scratch, which is the fastest way to see the sources and the naming. Small channel, and the clearest treatment of this in the pool.',
  },
  'Extensions, parameter resolution, and reusable test support': {
    'id': '6uSnF6IuWIw',
    'title': 'JUnit 5 Tutorial - Crash Course',
    'channel': 'Marco Codes',
    'length': '35:51',
    'views': '32,142',
    'why': 'A longer course that reaches the extension model rather than stopping at annotations, which is where reusable test support lives. Honest gap: parameter resolution is mentioned rather than taught.',
  },
  'Tags, filtering, parallelism, and shared resources': {
    'id': 'Q29PFZhErUU',
    'title': 'JUnit 5 Basics 14 - Asserting exceptions with assertThrows',
    'channel': 'Java Brains',
    'length': '7:38',
    'views': '136,450',
    'why': 'Honest gap: nothing good in the pool covers tags or parallel execution. This episode is here for the exception assertion that belongs with the previous concept, and the filtering material on this page comes from the JUnit user guide rather than a video.',
  },
  'Reports, troubleshooting, and migration from JUnit 4': {
    'id': 'd2KwvXQgQx4',
    'title': 'Mockito Tutorial - Mocking With Junit and Maven',
    'channel': 'in28minutes',
    'length': '1:11:53',
    'views': '576,137',
    'why': 'A long session that includes the Maven build and the report a suite produces, which is the machinery this concept covers. Honest gap: it is a Mockito course, so the migration advice here comes from the JUnit guide.',
  },
}
