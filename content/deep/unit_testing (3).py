from diagrams import chain, steps

PAGE = {
  'title': 'Unit Testing',
  'standfirst': 'Unit tests give fast, focused evidence about behavior. Learn how to choose a boundary, design clear cases, isolate unstable dependencies without losing realism, and make a test suite a useful change signal.',
  'what': {
    'plain': 'A unit test exercises a narrow piece of software and checks behavior under controlled conditions. A unit can be a function, class, module, or other small boundary; it is not universally one method. Teams use the term differently, so name both scope and resources when discussing a test. A strong test has a meaningful scenario, a clear expected result, and a failure message that helps someone find the cause. Tests should be quick and repeatable enough to run during ordinary development, while broader integration and end-to-end tests verify behavior that isolated checks cannot establish. A green test suite is evidence only for the scenarios and boundaries it actually covers. The test is evidence, and evidence is only worth having if the person reading the red build can act on it without asking the author what it meant.',
    'picture': 'A price calculator receives a cart, a shipping rule, and a tax service. A focused test can check how the calculator applies a discount for a small fixture, while replacing the unstable tax network with a controlled dependency if the purpose is the discount decision. Another test should exercise the real adapter or service boundary. Together, the tests protect behavior without making every unit test depend on a network, clock, database, or external account. The boundary is a design choice: isolate code that is not the behavior under test, but keep the real collaborators when their interaction is the behavior you need confidence in. A suite is a product whose users are the people on call, so its failure messages deserve the same care as any other user facing text in the system.',
    'aside': 'A test is a maintenance asset only if a developer can tell what behavior failed and why that failure matters. Write the failure message you would want to read at two in the morning, then write the assertion that produces it, because the message is what most readers will actually see.',
  },
  'why': {
    'problem': 'Without focused automated checks, routine changes can reintroduce defects and require slow manual verification. Unit tests make small decisions executable and can support safe refactoring when they describe behavior rather than private implementation details. The cheapest test to maintain is the one that names a single behaviour and fails for exactly one reason, and that is a design constraint rather than a style preference.',
    'before': 'A test suite is a portfolio. A narrow test can run quickly and pinpoint a rule, but it cannot prove that a database driver, deployed configuration, or remote service behaves as expected. Integration and end-to-end tests add that evidence at higher cost. The test pyramid is a useful heuristic, not a required ratio or a substitute for risk-based design. Prefer a test that describes a rule over a test that describes an implementation detail, because the rule outlives the detail and the detail changes every refactor.',
    'aside': 'Use the narrowest test that gives credible evidence for the risk, then add a broader check when a real boundary needs coverage. Every test carries a maintenance cost, and a suite that nobody trusts costs more than having no suite at all, because it teaches people to ignore red.',
  },
  'concepts': [
    {
      'name': 'Choose a unit and an observable contract',
      'body': r"""Start with the behavior and the smallest stable boundary that can express it. A unit can be a function, component, class, or a cohesive module; the useful boundary depends on language, architecture, and test cost. Describe inputs, state, outputs, and externally visible effects before opening the test framework. A test should fail when the contract is wrong, not when a private helper is renamed. Use a name that explains the scenario and expected behavior. For example, a fee calculator may have a rule for a free threshold and a different rule immediately below it. Keep the test close to the contract, but avoid making it dependent on exact line count or internal call order unless that order is itself a requirement. If the boundary crosses an adapter, decide whether a narrow unit check or an integration test is more honest. A small set of clear examples usually teaches the contract better than many repetitive cases. When a function does too much to test, treat that friction as design feedback and consider a seam or smaller responsibility.

Further design and diagnosis: Choose the boundary by asking which behavior can be named independently and which dependency makes the result unstable or unrelated. If a class is mostly orchestration, a test that exercises several real collaborators may be more informative than a fully mocked test, as long as it remains deterministic. Keep a narrow unit boundary for policy calculations, parsing, and state transitions. Do not shrink the unit so far that each test only proves a private helper returns what its own code already encoded. Use the public interface as the test surface when it expresses the contract.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.util.List;

class PriceCalculator {
    long totalMinor(List<Long> prices, int discountPercent) {
        long subtotal = prices.stream().mapToLong(Long::longValue).sum();
        return subtotal - (subtotal * discountPercent / 100);
    }
}

class UT0 {
    private final PriceCalculator calculator = new PriceCalculator();

    @Test
    void appliesPercentageDiscountToTheVisibleTotal() {
        long total = calculator.totalMinor(List.of(19900L, 49900L), 10);
        assertEquals(62820L, total, "10% off 698.00 should be 628.20");
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Arrange, act, assert and readable scenarios',
      'body': r"""Structure a test so the reader can see its setup, action, and observation. The arrangement should define only facts that matter, the action should be easy to locate, and the assertion should express the expected behavior. A short helper can improve readability when it names a meaningful domain fixture; a generic builder with dozens of hidden defaults can obscure the case. Keep each test focused on one reason to fail. If there are several outcomes, parameterize a shared rule only when each row remains clear and independently diagnosable. Use names that mention the condition and result rather than the implementation method. Avoid shared mutable test state that makes outcomes depend on execution order. Re-read a failing test as if you had not written it: can you understand what was wrong without opening production source? If not, simplify setup or add a domain-specific assertion. The purpose is not to mechanically enforce a three-line template, but to make cause and effect visible.

Further design and diagnosis: An arrange section should reveal the important scenario, not bury it under builders. Use a named fixture factory only when its name states a domain idea and its defaults are safe. A test that sets five unrelated fields may actually cover five behaviors at once. Split it or use a parameterized case with clear labels. When a failure occurs, an assertion that reports the scenario input and the expected value is often faster to fix than a screenshot or a large object dump. Keep one reason for failure visible in each test even when a shared setup helper is used.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class Cart {
    long totalMinor(long priceMinor, int quantity) {
        if (quantity < 1) throw new IllegalArgumentException("quantity must be at least 1");
        return priceMinor * quantity;
    }
}

class UT1 {
    private final Cart cart = new Cart();

    @Test
    void multipliesPriceByQuantity() {
        // arrange
        long priceMinor = 49900L;
        int quantity = 3;
        // act
        long total = cart.totalMinor(priceMinor, quantity);
        // assert
        assertEquals(149700L, total);
    }

    @Test
    void rejectsZeroQuantityWithAUsefulMessage() {
        IllegalArgumentException error =
                assertThrows(IllegalArgumentException.class, () -> cart.totalMinor(49900L, 0));
        assertEquals("quantity must be at least 1", error.getMessage());
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Isolation, seams, and test doubles',
      'body': r"""Isolation makes a test less dependent on unrelated systems, but a double can also make behavior less realistic. A stub returns a controlled value, a fake provides a lightweight working implementation, and a mock commonly records interactions for verification; names vary across communities, so state what the double does. Prefer a real in-memory collaborator when it is cheap and behaviorally faithful. Use a double when a dependency is slow, nondeterministic, costly, or outside the behavior under test. Avoid mocking every object in the same process; excessive mocks test a choreography of internal calls and can break during harmless refactoring. Place seams at meaningful boundaries such as time, network, storage, randomness, or a policy interface. Keep the production and test contract aligned by also testing a real adapter or contract fixture where needed. A test that returns a canned network response cannot verify serialization, authentication, or server compatibility. When an isolated unit passes but an end-to-end path fails, use the missing boundary evidence to add a suitable integration check rather than piling on more mocks.

Further design and diagnosis: A test double should stand at a boundary the test does not need to validate. If a fake implements a data store, ensure it obeys the same relevant contract as the production adapter; otherwise the unit test may encode a convenient but false behavior. A mock verification should correspond to an externally meaningful effect, such as one notification for a completed action, not every internal method call. If a test must specify many sequential calls to pass, consider that the production object may expose a better boundary or that a higher-level behavior test is more appropriate.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

interface ClockSource { Instant now(); }

class SessionExpiry {
    private final ClockSource clock;
    SessionExpiry(ClockSource clock) { this.clock = clock; }

    boolean isExpired(Instant issuedAt, long ttlSeconds) {
        return clock.now().isAfter(issuedAt.plusSeconds(ttlSeconds));
    }
}

class UT2 {
    // a fake, not a mock: a real implementation with a controlled value
    private static ClockSource fixedClock(String instant) {
        return () -> Instant.parse(instant);
    }

    @Test
    void expiresAfterTheTtlWithoutSleeping() {
        Instant issued = Instant.parse("2026-12-28T10:00:00Z");
        SessionExpiry atIssue = new SessionExpiry(fixedClock("2026-12-28T10:00:30Z"));
        SessionExpiry afterTtl = new SessionExpiry(fixedClock("2026-12-28T10:01:30Z"));

        assertEquals(false, atIssue.isExpired(issued, 60));
        assertEquals(true, afterTtl.isExpired(issued, 60));
    }

    @Test
    void theRealClockStillWorks() {
        SessionExpiry real = new SessionExpiry(Clock.systemUTC()::instant);
        assertEquals(false, real.isExpired(Instant.now(), 3600));
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Test data, fixtures, builders, and equivalence classes',
      'body': r"""Test data should make the rule under examination obvious. Begin with a small fixture that includes the required fields and one value that drives the behavior. Add boundary cases, invalid cases, and representative equivalence classes rather than a large random dataset that no one can interpret. A fixture helper is useful when it creates a meaningful domain object with visible overrides. Avoid global factories that silently generate today's date, random IDs, or hidden state. Use synthetic records for deterministic tests and do not copy production personal data into a test suite. For money, time, identifiers, and locale-sensitive text, use explicit values and state the precision or comparison. Use table-driven tests when a single rule has several well-defined inputs. Keep each row readable and ensure the failure output names the input. When coverage reveals a code branch with no test, ask whether the branch represents a distinct behavior or an accidental implementation detail. Data design is part of test design because a fixture communicates which distinctions matter.

Further design and diagnosis: Fixture values should explain why the result is expected. Use a date just before a cutoff, a quantity equal to the limit, or a string with the exact normalization issue being tested. Avoid random values unless the property being tested is statistical and the seed and failure output are controlled. Keep test records synthetic and minimal. If a builder has a default that changes the intended role, currency, zone, or status, make the override explicit in the test. A readable fixture is part of the test's documentation, not merely setup code.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class Order {
    final long priceMinor;
    final int quantity;
    Order(long priceMinor, int quantity) { this.priceMinor = priceMinor; this.quantity = quantity; }
    static Builder builder() { return new Builder(); }

    static final class Builder {
        private long priceMinor = 1000L;
        private int quantity = 1;
        Builder priceMinor(long value) { this.priceMinor = value; return this; }
        Builder quantity(int value) { this.quantity = value; return this; }
        Order build() { return new Order(priceMinor, quantity); }
    }
}

class UT3 {
    // one row per equivalence class, not per value
    @ParameterizedTest(name = "{0} x {1} -> {2}")
    @CsvSource({
            "0,     1, 0",
            "49900, 1, 49900",
            "49900, 3, 149700",
            "1,     1, 1",
    })
    void totalsEachEquivalenceClass(long priceMinor, int quantity, long expected) {
        Order order = Order.builder().priceMinor(priceMinor).quantity(quantity).build();
        assertEquals(expected, order.priceMinor * order.quantity);
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Assertions, exceptions, and useful failure messages',
      'body': r"""An assertion states what the test expects. Prefer one or a small coherent group of assertions that describe the result, rather than asserting every internal field without a reason. Check both positive and negative behavior when an authorization, validation, or safety boundary matters. For exceptions, test the specific expected failure and any message or state that is part of the contract; do not make the test depend on an incidental stack trace. A failure should show expected and actual values with enough context to diagnose the scenario. Custom assertion helpers can make domain comparisons easier, but they should preserve useful reporting. Beware assertions that are vacuous, such as a collection not being null when it may still be empty, or a mock having been called without checking the relevant argument. If a test passes after removing the behavior under test, the assertion is too weak. Test failures are a communication channel for future maintainers, so include scenario-specific names and avoid huge opaque object dumps. Use assertion library features that make actual behavior easy to see, not a long chain of brittle internal checks.

Further design and diagnosis: A failure assertion should identify the public promise that was broken. Check the result, relevant state transition, or contractually important side effect. For rejected operations, assert that state remains safe. Do not match a full exception message that includes runtime details unless the exact message is part of the user-facing contract. A custom matcher should say what comparison failed and show useful actual values. A test that asserts only that a list is non-null can pass when the list is empty or contains the wrong record; strengthen it to the smallest expected set that makes the behavior distinct.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class Money {
    static long add(long a, long b) { return Math.addExact(a, b); }
    static long parse(String text) { return Long.parseLong(text.replace(",", "")); }
}

class UT4 {
    @Test
    void reportsEveryBrokenFieldInOneFailure() {
        assertAll("order total",
                () -> assertEquals(199900L, Money.parse("199,900")),
                () -> assertEquals(1999L, Money.parse("1999")),
                () -> assertEquals(0L, Money.parse("0")));
    }

    @Test
    void overflowIsAnErrorRatherThanASilentWrap() {
        ArithmeticException error = assertThrows(ArithmeticException.class,
                () -> Money.add(Long.MAX_VALUE, 1L));
        assertEquals("long overflow", error.getMessage());
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Determinism: time, randomness, environment, and order',
      'body': r"""A deterministic test produces the same result when run again under the same code and inputs. Hidden dependencies on wall-clock time, randomness, filesystem order, locale, environment variables, thread timing, shared ports, and external networks are common causes of flaky failures. Replace or control them at a deliberate seam, use unique temporary resources, and clean up after the test. Do not fix a race by adding a sleep that merely makes one machine slower. If concurrency is the behavior under test, coordinate with explicit synchronization or test the contract with controlled scheduling. Make time-zone and locale assumptions explicit where they affect results. A test that only passes when it runs first indicates shared state or incomplete cleanup. An intermittent failure should be investigated as evidence, not muted by retries until it goes green. When an external service is required for integration confidence, isolate that layer and report its dependency clearly. Keep retries bounded and distinguish infrastructure availability from product behavior. Repeated deterministic runs can help locate nondeterminism, but they do not replace identifying the shared resource or timing assumption.

Further design and diagnosis: If time is the dependency, use a clock, scheduler, or time provider that can be fixed in a test. If randomness is part of the behavior, inject a seeded generator and record the seed on failure. If filesystem order matters, sort explicitly or test an order-independent result. For concurrency, use coordination points and explicit completion rather than sleeping an arbitrary interval. Tests should own their temporary files, rows, or ports and clean up even after a failure. When a test cannot be deterministic, explain which external system makes it so and isolate it from the fast unit suite.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Random;

class TokenFactory {
    private final Clock clock;
    private final Random random;
    TokenFactory(Clock clock, Random random) { this.clock = clock; this.random = random; }

    String next() {
        long millis = clock.millis();
        int suffix = random.nextInt(1000);
        return "tok_" + millis + "_" + suffix;
    }
}

class UT5 {
    private TokenFactory factoryAt(String instant) {
        Clock clock = Clock.fixed(Instant.parse(instant), ZoneOffset.UTC);
        return new TokenFactory(clock, new Random(42L)); // seeded, so the value is known
    }

    @Test
    void theSameInputsProduceTheSameToken() {
        String first = factoryAt("2026-12-28T10:00:00Z").next();
        String second = factoryAt("2026-12-28T10:00:00Z").next();
        assertEquals(first, second);
    }

    @Test
    void aDifferentInstantChangesTheToken() {
        String atTen = factoryAt("2026-12-28T10:00:00Z").next();
        String atEleven = factoryAt("2026-12-28T11:00:00Z").next();
        assertEquals(false, atTen.equals(atEleven));
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Coverage, mutation, and risk-based test adequacy',
      'body': r"""Code coverage measures which code executed under a test run; it does not tell whether assertions detect a wrong result. Branch coverage can expose unvisited decisions, but reaching every branch does not guarantee meaningful checks. Use coverage as a question prompt: which behavior has no credible test, and which code is expensive to exercise? Mutation testing can probe whether tests notice selected small changes, such as reversing a comparison, but a surviving mutation may be equivalent or outside scope. Do not set a target without knowing what the metric means and how it will influence behavior. Prioritize business rules, data transformations, permissions, money movement, and failure recovery by impact and likelihood. Pair a focused unit test with a broader contract check where the boundary can drift. Preserve tests for regressions that have actually occurred. A percentage can rise while confidence falls if the suite is full of low-value assertions. Discuss test adequacy in terms of risks, scenarios, and observable behavior rather than a magic count.

Further design and diagnosis: Coverage can show that a line or branch ran, but not that the chosen output was correct. A useful adequacy review samples high-risk behaviors and asks what wrong implementation could still pass. Mutation tools can help test the assertions, though equivalent mutations need judgment. Keep a trace from a reported production defect to a regression case if the defect could recur. Do not flood the suite with tests for every private branch if they duplicate an existing behavioral check. A smaller suite with strong assertions can provide better feedback than a larger suite that records only execution.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class TieredDiscount {
    // 10% above 1000 minor units, 0 at or below it
    int discountPercent(long subtotalMinor) {
        return subtotalMinor > 1000 ? 10 : 0;
    }
}

class UT6 {
    private final TieredDiscount discount = new TieredDiscount();

    // boundary values: just below, exactly at, just above the threshold
    @ParameterizedTest(name = "{0} -> {1}%")
    @CsvSource({"999,0", "1000,0", "1001,10", "0,0"})
    void discountChangesOnlyAboveTheThreshold(long subtotal, int expected) {
        assertEquals(expected, discount.discountPercent(subtotal));
    }

    @Test
    void theThresholdIsInclusiveAtTheLowerBound() {
        assertEquals(0, discount.discountPercent(1000));
        assertEquals(10, discount.discountPercent(1001));
    }
}""",
      'lang': 'java',
    },
    {
      'name': 'Suite design, CI feedback, and flaky-test triage',
      'body': r"""A test suite should help developers learn quickly without hiding gaps in system confidence. Keep the local fast path small, run broader tests in CI, and label expensive or environment-dependent checks so failures have clear owners. Parallel execution requires test isolation, unique resources, and no reliance on order. When CI fails, capture the exact revision, runtime, test, environment, and relevant logs before changing code. Separate a product defect from a test defect and an infrastructure failure; the resolution and evidence differ. A flaky test damages trust because a red result is no longer actionable. Find the nondeterministic dependency, make its behavior controllable, and add a repeatable regression test. Do not silently rerun until a pass and call the build green. When the suite becomes slow, inspect expensive setup, duplicated broad checks, serial bottlenecks, and flaky retries before moving every test to a different layer. A stable test suite is an operational product with ownership, health signals, and maintenance work.

Further design and diagnosis: When a test fails only in CI, preserve the first failing log and note the exact source revision, command, operating system, runtime, and parallel setting. Reproduce with one variable changed at a time. A red test may be a product bug, a test bug, or an infrastructure failure; a retry can help characterize the issue but should remain visible. If a retry passes, keep the original failure and investigate why. Assign an owner and a date to a quarantine only when the runner supports a visible quarantine state and the team has a plan to remove it.
""",
      'code': r"""import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.listeners.TestExecutionSummary;
import java.io.PrintWriter;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder.request;

class FastChecks {
    @Test
    @Tag("fast")
    void totalsAreExact() { assertEquals(4L, 2L + 2L); }

    @Test
    @Tag("slow")
    void slowCheck() { assertEquals(9L, 3L * 3L); }
}

class UT7 {
    public static void main(String[] args) {
        LauncherDiscoveryRequest onlyFast = request()
                .selectors(selectClass(FastChecks.class))
                .filters(org.junit.platform.launcher.TagFilter.includeTags("fast"))
                .build();
        Launcher launcher = LauncherFactory.create();
        SummaryGeneratingListener listener = new SummaryGeneratingListener();
        launcher.execute(onlyFast, listener);
        TestExecutionSummary summary = listener.getSummary();
        summary.printTo(new PrintWriter(System.out));
        assertEquals(1L, summary.getTestsSucceededCount());
    }
}""",
      'lang': 'java',
    },
  {"name": "Parameterised tests: one rule, many cases",
   "body": r"""A rule with boundaries turns into five tests that differ in one number, and the five copies drift: someone fixes the expectation in three of them. A parameterised test keeps one body and a table of cases, so every case runs the same assertion and the report names which row failed. The discipline is in the table. Name each case so the failure reads as a sentence, keep the columns to inputs and the expected value, and put the boundary rows next to each other so a reader can see the edges without scrolling. When a case needs a different arrangement, it is not a parameter, it is a second test, and merging it into the table hides the difference that made it worth testing.""",
   "code": r'''import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.assertj.core.api.Assertions.assertThat;

class TermDiscountTest {

    private final TermDiscount discount = new TermDiscount();

    @ParameterizedTest(name = "{0} months at {1}% base -> {2}%")
    @CsvSource({
        "0,   0,  0",
        "11, 10, 10",
        "12, 10, 15",
        "24, 10, 20",
    })
    void appliesTheDiscountForTheTerm(int months, int basePercent, int expectedPercent) {
        assertThat(discount.rateFor(months, basePercent)).isEqualTo(expectedPercent);
    }
}''',
   "lang": "java"},
  {"name": "Property-based testing: the cases you would not think to write",
   "body": r"""An example test says this input gives this output. A property test says something that must hold for every input, and lets the framework generate the inputs and shrink a failure to the smallest case that breaks it. That is how you find the empty string, the negative amount, the date in February and the unicode name that your table of six examples never contained. Properties that pay: an invariant (the total is never negative), a round trip (encode then decode gives the original), and an oracle (the fast path agrees with the slow reference). You still keep the example tests, because they document the business rules. The property tests are the net underneath them.""",
   "code": r'''import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.constraints.IntRange;
import static org.assertj.core.api.Assertions.assertThat;

class InvoiceTotalProperties {

    private final Invoice invoice = new Invoice();

    @Property
    void totalIsNeverNegative(
            @ForAll @IntRange(min = 0, max = 1_000_000) int paise,
            @ForAll @IntRange(min = 0, max = 100) int discountPercent) {
        assertThat(invoice.total(paise, discountPercent)).isGreaterThanOrEqualTo(0);
    }

    @Property
    void aDiscountNeverIncreasesTheTotal(
            @ForAll @IntRange(min = 0, max = 1_000_000) int paise,
            @ForAll @IntRange(min = 0, max = 100) int discountPercent) {
        assertThat(invoice.total(paise, discountPercent)).isLessThanOrEqualTo(paise);
    }
}''',
   "lang": "java"},
  {"name": "State or interaction: what the assertion should look at",
   "body": r"""A test can check what changed or what was called. Checking the outcome is the default, because it survives a refactor: if the refund moved the ledger, the test does not care whether the code used two calls or one. Checking the interaction is right when the call itself is the contract, which means a payment capture, an email sent, a message published, or a call that must happen exactly once. The mistake is verifying every collaborator on every test, which turns the test into a transcript of the current implementation and breaks on the next tidy-up. A useful rule: verify interactions at the boundary you cannot observe afterwards, and assert state everywhere else.""",
   "code": r'''import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class RefundTest {

    @Test
    void theRefundMovesTheBalance() {                    // state: the outcome is the contract
        InMemoryLedger ledger = new InMemoryLedger();
        new Refunds(ledger).refund("ord_1", 2500);

        assertThat(ledger.balance("ord_1")).isEqualTo(-2500);
        assertThat(ledger.entries()).hasSize(1);
    }

    @Test
    void theGatewayIsCapturedOnceWithTheAmount() {      // interaction: the call is the contract
        PaymentGateway gateway = Mockito.mock(PaymentGateway.class);
        when(gateway.capture("ord_1", 2500)).thenReturn(true);

        new Refunds(new InMemoryLedger(), gateway).refund("ord_1", 2500);

        verify(gateway, Mockito.times(1)).capture("ord_1", 2500);
    }
}''',
   "lang": "java"},
  {"name": "Testing code that finishes on another thread",
   "body": r"""Asynchronous code breaks the two habits a normal test relies on: the assertion runs before the work finishes, and the failure arrives as a timeout rather than a message. The fixes are specific. Await the thing you can await, so the test blocks on a result rather than sleeping. When there is no future to await, poll with a deadline and a short interval, and fail with the state you found rather than a bare timeout. Never use a fixed sleep, because it is both slower and less reliable than the poll. And make the concurrency deterministic where you can: inject the executor so the test can run it on the calling thread, which turns a race into an ordinary call.""",
   "code": r'''import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

class JobRunnerTest {

    @Test
    void theJobFinishesAndReportsItsResult() throws Exception {
        CompletableFuture<Result> future = new JobRunner().start("job_1");

        Result result = future.get(2, TimeUnit.SECONDS);   // await, never sleep

        assertThat(result.status()).isEqualTo("done");
    }

    @Test
    void theJobIsIndexedWithinTheBudget() {
        JobRunner runner = new JobRunner();
        runner.start("job_2");

        await().atMost(Duration.ofSeconds(5))
               .pollInterval(Duration.ofMillis(50))
               .untilAsserted(() -> assertThat(runner.isIndexed("job_2")).isTrue());
    }
}''',
   "lang": "java"},
  {"name": "Database tests: a real engine, a transaction, and the same migrations",
   "body": r"""A repository tested against an in-memory fake proves that the fake works. The test that earns its keep runs the real engine, applies the same migrations the deploy applies, and asserts on what the code can read back. Testcontainers gives you a throwaway instance per test run, so the engine version is pinned in code and nobody needs a local database. Two habits keep it fast and honest: wrap each test in a transaction that rolls back, so tests do not depend on order, and seed through the repository rather than with raw inserts, so the fixture cannot encode a state the code can never produce. The failure you are looking for is a schema drift or a constraint the fake never enforced.""",
   "code": r'''import java.sql.Connection;
import java.sql.DriverManager;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class OrderRepositoryTest {

    @Container
    static final PostgreSQLContainer<?> DB = new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void savesAndReadsBackAnOrder() throws Exception {
        try (Connection conn = DriverManager.getConnection(
                DB.getJdbcUrl(), DB.getUsername(), DB.getPassword())) {
            Migrations.apply(conn);                  // the same SQL the deploy runs
            OrderRepository repo = new OrderRepository(conn);

            repo.save(new Order("ord_1", 2500));

            assertThat(repo.find("ord_1")).isPresent()
                    .get().extracting(Order::totalPaise).isEqualTo(2500);
        }
    }
}''',
   "lang": "java"},
  {"name": "Stubbing HTTP without drift",
   "body": r"""A stubbed response is a copy of an API, and copies drift. The stub says the field is called amount, the API renames it, the test stays green and production breaks, which is the worst kind of green. Three habits reduce the drift. Put the stubbed body in a file that a schema check validates, so a missing required field fails the build. Keep one contract test against the real sandbox that runs on a schedule rather than on every commit, so the copy is compared to the original somewhere. And assert on the parsed result rather than the raw JSON, so the test states what the client needs instead of freezing the wire format.""",
   "code": r'''import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.client.WireMock.aResponse;
import static com.github.tomakehurst.wiremock.client.WireMock.get;
import static com.github.tomakehurst.wiremock.client.WireMock.urlEqualTo;
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class RatesClientTest {

    @Test
    void readsTheRateFromTheResponseBody() {
        WireMockServer server = new WireMockServer(0);
        server.start();
        try {
            server.stubFor(get(urlEqualTo("/rates/USD")).willReturn(aResponse()
                    .withHeader("Content-Type", "application/json")
                    .withBody("{\"base\":\"USD\",\"inr\":83.12}")));

            RatesClient client = new RatesClient("http://localhost:" + server.port());

            assertThat(client.rate("USD").inr()).isEqualTo(83.12);
        } finally {
            server.stop();
        }
    }
}''',
   "lang": "java"},
  {"name": "Characterisation tests: making legacy code safe to change",
   "body": r"""Legacy code has no tests and no obvious seam, so the first change is a guess. The way in is a characterisation test: you do not decide what the code should do, you record what it does now, and the test fails if your refactor changes it. Run the class against a realistic fixture, capture the output, and commit the captured output as the expectation. Then refactor, and read the diff when a capture changes, because a change is either a bug you introduced or a behaviour you meant to alter. The capture is not a specification and should not be treated as one; it is a safety net that lets you move, and the tests you write afterwards are the specification.""",
   "code": r'''import java.time.Month;
import org.junit.jupiter.api.Test;
import org.approvaltests.Approvals;

class LegacyStatementTest {

    @Test
    void theStatementForATypicalMonth() {
        LegacyStatement statement = new LegacyStatement(InMemoryAccounts.standardFixture());

        String rendered = statement.render("acc_1", Month.of(2026, 11));

        // the first run writes the received file; every later run compares against it
        Approvals.verify(rendered);
    }
}''',
   "lang": "java"},
  {"name": "Suite speed: the local loop, the slow set and the shards",
   "body": r"""A suite that takes twenty-five minutes stops being run, and a test nobody runs is documentation with a cost. The work is to separate the fast path from the slow set rather than to make every test fast: tag the tests that need a container, a browser or a network, exclude them from the local loop, and run them in CI on every push. Then parallelise, which only works if the tests are isolated, so unique database names, unique ports and no shared files. If CI is still slow, shard by test class across runners and keep the report merged, because a suite that fails in a shard is still one build.""",
   "code": r'''import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReportGenerationTest {

    @Test
    @Tag("slow")                     // excluded from the local loop, included in CI
    void generatesAYearOfStatements() {
        Report report = new ReportGenerator().forYear(2026);

        assertTrue(report.pages() > 0);
    }
}

// and in the build, the fast path excludes the tag while CI includes it:
// tasks.test { useJUnitPlatform { excludeTags("slow") } }
// tasks.register<Test>("integrationTest") { useJUnitPlatform { includeTags("slow") } }''',
   "lang": "java"},
  
  {"name": "One behaviour per test, and the assertion that proves it",
   "body": r"""A test should fail for one reason. That is not a rule about the number of assert statements, it is a rule about the reason: three assertions about one result are fine, and two unrelated behaviours in one test are not, because the first failure hides the second and the name has to lie about one of them. The practical check is the name. If it needs an and, it is two tests. The other check is the failure message: a reader who has never seen the code should be able to tell what broke from the assertion alone, which is why the assertion is on the observable result rather than on five internal fields that happen to be nearby.""",
   "code": r'''import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class PasswordResetTest {

    @Test
    void rejectsAnExpiredToken() {                       // one reason to fail
        ResetTokens tokens = new ResetTokens();
        String token = tokens.issue("u1", issuedAtSecondsAgo(7200));

        assertThat(tokens.redeem(token)).isEmpty();      // the outcome, not the internals
    }

    @Test
    void issuesATokenThatWorksOnce() {
        ResetTokens tokens = new ResetTokens();
        String token = tokens.issue("u1", issuedAtSecondsAgo(0));

        assertThat(tokens.redeem(token)).contains("u1");
        assertThat(tokens.redeem(token)).isEmpty();      // three assertions, one behaviour
    }

    private static long issuedAtSecondsAgo(int seconds) {
        return System.currentTimeMillis() / 1000 - seconds;
    }
}''',
   "lang": "java"},
  {"name": "Snapshot tests: useful, and easy to trust too much",
   "body": r"""A snapshot test records the output of something and fails when it changes, which is exactly right for a serialised payload, a rendered component tree or a generated file, where writing the expected value by hand would be worse than recording it. The danger is that the failure carries no reason: a snapshot diff says the output changed, not whether the change was the one you meant, so the reflex becomes to update the snapshot and move on, and the test stops testing anything. The habits that keep it honest are a small snapshot with a named purpose, a review of every diff as if it were code, and a comment next to the update command saying who may run it. For behaviour with a rule, an explicit assertion beats a snapshot every time.""",
   "code": r'''import org.junit.jupiter.api.Test;
import org.approvaltests.Approvals;

class InvoicePdfTest {

    @Test
    void theRenderedTotalsBlockForATypicalInvoice() {
        Invoice invoice = InvoiceFixture.standard();

        // one small, named snapshot: the block whose formatting is the contract
        String totals = invoice.renderTotalsBlock();

        Approvals.verify(totals);
        // a diff here is reviewed like code. If the change was intended, the
        // snapshot is updated in the same commit as the reason for it.
    }
}''',
   "lang": "java"},
  {"name": "Pyramid or trophy: where the tests should sit",
   "body": r"""The pyramid says many unit tests, fewer integration tests, very few end to end, and it is right about cost and speed. The trophy says the middle is where the value is for a typical web application, with integration tests over the API and the database carrying most of the confidence, because that is where the bugs people actually ship live. Both are heuristics about where a mistake is most likely and cheapest to catch. The useful answer in an interview is to name what your system's risk is: if the logic is in pure functions, the pyramid fits; if the logic is in SQL, queues and HTTP boundaries, the trophy fits, and the unit tests are for the parts with real branching.""",
   "code": r'''import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class OrderFlowTest {

    @Test                                  // unit: the pricing rule, no I/O
    void appliesTheVolumeDiscount() {
        assertThat(Pricing.rateFor(120)).isEqualTo(0.12);
    }

    @Test                                  // integration: the boundary where bugs ship
    @Tag("integration")
    void placingAnOrderWritesTheRowAndTheEvent() {
        TestDb db = TestDb.withMigrations();
        TestBroker broker = new TestBroker();

        new PlaceOrder(db, broker).handle(new PlaceOrderCommand("ord_1", 120));

        assertThat(db.count("orders")).isEqualTo(1);
        assertThat(broker.published()).containsExactly("order.placed:ord_1");
    }

    @Test                                  // end to end: one path, not every path
    @Tag("slow")
    void aCustomerCanPlaceAndCancelAnOrder() {
        assertThat(ApiClient.placeThenCancel("ord_2").status()).isEqualTo(200);
    }
}''',
   "lang": "java"},
  {"name": "Testing private methods, and the design question underneath",
   "body": r"""When a private method is hard to test, the test is usually telling you something about the design rather than about the test framework. Three legitimate responses, in order. Test it through the public behaviour that depends on it, which is what the method exists for. If it has real branching and no public path reaches it, move it to a small collaborator with its own public surface and test that, which is the refactor the test was asking for. And if a framework makes private access easy, treat that as a last resort for legacy code you cannot move yet, because a test that reaches inside freezes the internals and the next refactor breaks it. What never helps is making a method public only for a test, which widens the API to solve a test problem.""",
   "code": r'''import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

// before: the branching lives in a private method nothing can reach
class ReportWriterBefore {
    public String write(String raw) {
        return format(parse(raw));
    }
    private String format(java.util.List<String> rows) { /* branchy, untested */ return String.join("\n", rows); }
}

// after: the branchy part is a collaborator with a public surface and its own tests
interface RowFormatter {
    String format(java.util.List<String> rows);
}

class ReportWriter implements RowFormatter {
    private final RowParser parser;

    ReportWriter(RowParser parser) {
        this.parser = parser;
    }

    public String write(String raw) {
        return format(parser.parse(raw));
    }

    @Override
    public String format(java.util.List<String> rows) {
        return String.join("\n", rows);
    }
}

class RowFormatterTest {

    @Test
    void putsOneRowPerLine() {
        ReportWriter writer = new ReportWriter(new RowParser());

        assertThat(writer.format(java.util.List.of("a", "b"))).isEqualTo("a\nb");
    }
}''',
   "lang": "java"},],
  'worked': [
    {
      'title': 'Testing a price boundary with an explicit contract',
      'problem': 'A shipping rule is free at a configured limit, but a later refactor changed the comparison operator and customers near the boundary may pay the wrong amount. A boundary test should make the expected result independent of hidden defaults. If the currency, clock, role, or locale matters, include it in the scenario. Review how the test would fail if the comparison changed from less-than-or-equal to less-than. That thought experiment exposes whether the assertion distinguishes the boundary from nearby values. If a test needs three paragraphs of setup to express one rule, treat that as feedback about the seam in the code rather than as a reason to write a shorter test.',
      'steps': [
        {
          'text': 'Write the rule and clarify whether the exact limit qualifies.',
          'code': 'Ask the policy owner if wording is ambiguous.',
          'lang': 'text',
        },
        {
          'text': 'Create the smallest fixture below, at, and above the limit.',
          'code': 'Do not use random carts for a boundary rule.',
          'lang': 'text',
        },
        {
          'text': 'Call the public pricing boundary and assert the returned fee for each case.',
          'code': 'Assert outcomes, not private helper invocation counts.',
          'lang': 'text',
        },
        {
          'text': 'Keep the rule in a parameterized or table-driven test with readable row labels.',
          'code': 'Failure output should show the input and expected fee.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Controlling time without a sleep',
      'problem': 'A renewal test fails at midnight on some runners because it calls the host clock directly and compares a date boundary. A good parameter table keeps the case label, input, and expected value together. If the same fixture helper is used in several tests, include only common safe state there; keep meaningful differences at the call site. When a row fails, the report should reveal the precise input. If it does not, change the display name or the diagnostic output rather than asking a developer to rerun with a debugger. The order of tests must not matter, and a suite that passes alone and fails together is a suite with hidden shared state that will fail at random later.',
      'steps': [
        {
          'text': 'Find where current time enters the behavior under test.',
          'code': 'Search direct clock calls and date constructors.',
          'lang': 'text',
        },
        {
          'text': 'Introduce or use a small clock boundary at the service layer.',
          'code': 'Keep wall-clock access at the edge.',
          'lang': 'text',
        },
        {
          'text': 'Use a fixed instant around the relevant boundary and assert the result.',
          'code': 'Test before, at, and after the cutoff.',
          'lang': 'text',
        },
        {
          'text': 'Run the test under the production-relevant zone and one explicit alternate zone if the contract depends on it.',
          'code': 'Avoid sleeping or relying on runner locale.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Choosing a test double for a remote dependency',
      'problem': 'A unit test waits on a live rate service, so it becomes slow and flaky even though the calculation rule is local. After replacing a remote service with a stub, add a separate adapter check for request encoding, response parsing, timeout, and error mapping. The narrow unit test and boundary check answer different questions. A test double should not silently return a shape the real service never returns. Keep contract fixtures versioned and synthetic, and make a compatibility failure point to the adapter rather than the domain rule. Assert on the result the caller sees, not on the sequence of calls the implementation happened to make, or the test becomes a copy of the code it checks.',
      'steps': [
        {
          'text': 'Separate the policy calculation from the HTTP adapter.',
          'code': 'Define the input and returned rate contract.',
          'lang': 'text',
        },
        {
          'text': 'Use a stub or fake for the rate in the calculation unit test.',
          'code': 'Choose a double that matches the behavior needed by the scenario.',
          'lang': 'text',
        },
        {
          'text': 'Test the HTTP adapter separately with a controlled response or contract test.',
          'code': 'Check parsing, error mapping, and authentication at the right layer.',
          'lang': 'text',
        },
        {
          'text': 'Keep one integration check where the actual service boundary matters.',
          'code': 'Report external dependency status separately from unit results.',
          'lang': 'text',
        },
      ],
    },
    {
      'title': 'Investigating an intermittent parallel test',
      'problem': 'The same test passes alone but fails in the full CI suite because it shares a temporary file name and environment flag with another test. A flaky test is a symptom with a cause. Keep the first log, then rerun under a controlled change such as serial execution or a fixed seed. If the failure disappears, that narrows the search but does not prove the code is safe. Inspect shared data and resource cleanup. Add the root cause to the test setup or harness so a future change cannot recreate the same invisible dependency. A boundary case is far cheaper to find in a test than in production, which is the entire economic argument for writing the awkward cases first.',
      'steps': [
        {
          'text': 'Capture the first failure, full command, revision, and runner context.',
          'code': 'Do not immediately rerun until green.',
          'lang': 'text',
        },
        {
          'text': 'Run the pair in both orders and identify shared state or resource collision.',
          'code': 'Look for static state, global variables, fixed ports, and missing cleanup.',
          'lang': 'text',
        },
        {
          'text': 'Give each test isolated resources and make setup and teardown explicit.',
          'code': 'Use temporary directories or unique keys where appropriate.',
          'lang': 'text',
        },
        {
          'text': 'Repeat the suite under parallel execution and keep a regression test for the collision.',
          'code': 'Record any remaining external flake separately.',
          'lang': 'text',
        },
      ],
    },
  ],
  'mistakes': [
    {
      'title': 'Testing private implementation instead of a behavior',
      'wrong': 'Assert a helper was called twice even though only the final customer-visible result matters.',
      'right': 'Assert the public behavior and verify an interaction only when that interaction is part of the contract.',
      'why': 'The test couples to the current call structure, so a harmless refactor breaks it. Catch this by changing the implementation without changing behavior and asking whether the test should still pass. Keep interaction assertions for meaningful boundaries such as a required notification or a forbidden external write. Keep the number of assertions in one test small, so a failure points at one behaviour rather than at a list of things that might have gone wrong together.',
    },
    {
      'title': 'Mocking every collaborator',
      'wrong': 'Replace all objects, including simple in-memory rules, with stubs and assert a long call script.',
      'right': 'Keep cheap, faithful collaborators real and double only unstable or irrelevant boundaries.',
      'why': 'The test can pass while the real collaborators disagree or the production adapter is broken. Catch it by identifying exactly what each double does not test, then add one boundary integration or contract check where that confidence matters. Run the suite on the machine that builds it, because a test that only passes on one laptop is a rumour rather than evidence about the change.',
    },
    {
      'title': 'A test that only executes code',
      'wrong': 'Raise the coverage percentage without checking the resulting value or denial behavior.',
      'right': 'Assert a meaningful output, state change, exception, or interaction tied to a risk.',
      'why': 'Execution is not verification. A mutation that reverses a decision may still pass if the assertion is weak. Catch it by perturbing a small rule mentally or with mutation testing and checking that a relevant assertion fails. When a test is genuinely hard to write, treat that as information about the design, since untestable code is usually code with a dependency in the wrong place.',
    },
    {
      'title': 'Relying on real time and randomness',
      'wrong': 'Wait for a clock boundary or generate an unseeded value and hope the test behaves the same in CI.',
      'right': 'Inject time or randomness through a controllable seam and use explicit deterministic data.',
      'why': "The runner's time zone, scheduling, or random seed can change the result. Catch it by running repeatedly, varying order and zone where relevant, and tracing hidden reads of clock, locale, filesystem, and network. Name the case after the behaviour and the condition it exercises, so the line in the report reads like a sentence rather than like a method name.",
    },
    {
      'title': 'Rerunning flaky CI failures until they pass',
      'wrong': 'Retry a red test silently and treat one green retry as proof that the change is safe.',
      'right': 'Preserve the initial failure, classify its cause, and fix the nondeterminism or track the external dependency visibly.',
      'why': 'A retry can hide a real defect and teaches the team to ignore signals. Catch it by comparing the failing and passing environments and recording failure rate, revision, and resource state. A retry policy is not a substitute for test isolation. The first failure is the one worth preserving, because the second is usually a consequence of the first and chasing it wastes the time you saved.',
    },
  ],
  'interview': [
    {
      'q': 'What makes a unit test useful?',
      'a': 'It checks a clear behavior at a narrow boundary, has controlled inputs, and fails with a diagnosis when the contract changes. The word unit is context-dependent, so state its scope and external resources rather than arguing over a single universal definition. Delete the test that cannot fail, and fix the one that fails for the wrong reason, because both teach the team to distrust the colour of the build.',
    },
    {
      'q': 'Does a unit test have to exercise only one method?',
      'a': 'No. A unit can be a function, class, module, or small component. Choose a stable boundary that gives fast, understandable evidence, and use a broader integration test when collaboration across real components is the risk. A slow suite gets skipped, and a suite that gets skipped stops being evidence, which is why the fast narrow tests have to stay fast and narrow.',
    },
    {
      'q': 'When would you use a stub, fake, or mock?',
      'a': 'Use a stub to return controlled values, a fake for a lightweight working implementation, and a mock when an interaction itself matters. Communities use names differently, so say what the double does and what the test still cannot prove. Treat test data as code: build it in one place, give the pieces names, and keep the interesting cases visible instead of burying them in fixtures.',
    },
    {
      'q': 'How do you test a time-dependent rule?',
      'a': 'Inject a clock or time source at a seam, choose explicit instants around the boundary, and assert outcomes without sleeping. Make time zone assumptions explicit if they affect the behavior. Determinism is a property of the test rather than of the machine it happens to run on, so anything that reads a clock or a random source has to be controlled.',
    },
    {
      'q': 'How do you decide whether a test belongs at unit or integration level?',
      'a': 'Ask which boundary can fail and what evidence is required. Isolate logic that should be tested quickly, then exercise real adapters or collaborators in a focused integration test when their interaction, configuration, or compatibility matters. The point of a regression test is that it fails before the fix and passes after it, so prove both directions instead of assuming the second one.',
    },
    {
      'q': 'What does code coverage tell you?',
      'a': 'Coverage reports which code ran under the suite. It does not establish that assertions would catch a wrong result. Use it to find untested areas, then assess tests by important scenarios, boundary behavior, and risk. A test double should stand in for something you do not control, not for something you wrote yesterday and could test directly with far less machinery.',
    },
    {
      'q': 'How do you make test failures easy to diagnose?',
      'a': 'Name the scenario and expected behavior, keep setup explicit, use assertions that show expected versus actual values, and preserve the first failure context in CI. A test should communicate why the result matters. The best moment to delete a test is when the behaviour it protected is deliberately gone, and the worst is when it turns red and nobody remembers why it exists.',
    },
    {
      'q': 'How do you investigate a flaky test?',
      'a': 'Preserve the first failure, note revision and environment, vary order or parallelism, and inspect shared state, clock, random data, network, filesystem, and cleanup. Fix the cause or mark the external dependency clearly instead of retrying silently. Read the suite as documentation of the rules, and if a rule is not written down in a test then it is a rule that only exists in somebody\'s memory.',
    },
    {
      'q': 'Is the test pyramid a rule?',
      'a': 'No. It is a heuristic about balancing lower- and broader-scope checks. Use a portfolio that fits architecture, risk, feedback speed, and fidelity. A system with unusual boundaries may need a different shape. Coverage tells you what ran, not what was checked, which is why a number that goes up while confidence goes down is a normal and healthy thing to see.',
    },
    {
      'q': 'When is a test double harmful?',
      'a': 'It is harmful when it replaces behavior the test needs confidence in, mirrors implementation details, or makes the test pass despite an incompatible real collaborator. Double only what should be controlled, and cover the real boundary elsewhere. A flaky test is worse than a missing one, because it trains the team to rerun rather than to read, and that habit spreads to failures that are real.',
    },
  {"q": "You have the same rule to check at eight boundaries. How do you write that?",
   "a": r"""As one parameterised test with a table of cases, so every row runs the same assertion and the failure names the row that broke. The table holds the inputs and the expected value, the boundary rows sit next to each other, and each case has a readable name. If a case needs a different arrangement it becomes its own test, because folding it into the table hides the difference that made it worth writing."""},
  {"q": "What does a property test give you that example tests do not?",
   "a": r"""Coverage of inputs I would not think to write, plus shrinking: it reports the smallest input that breaks the property, which is usually the explanation. I use it for invariants (a total is never negative), round trips (encode then decode) and oracles (the fast path agrees with a slow reference). It does not replace example tests, which are how the business rules are documented."""},
  {"q": "When is it right to assert that a collaborator was called?",
   "a": r"""When the call is the observable contract and there is nothing else to look at afterwards: a payment capture, an email sent, a message published, or a call that must happen exactly once. Everywhere else I assert on state, because verifying every collaborator turns the test into a transcript of the current implementation and breaks on the next refactor that changes nothing."""},
  {"q": "How do you test code that finishes on another thread?",
   "a": r"""Await something real: the future, the latch, the queue. Where there is nothing to await, poll with a deadline and a short interval so a failure reports the state it found instead of a bare timeout. Never sleep, because it is slower and less reliable than the poll. Where the design allows it, inject the executor and run it on the calling thread in tests, which removes the race rather than hiding it."""},
  {"q": "How do you test a repository against a real database in CI?",
   "a": r"""A container per test run with the engine version pinned in code, the same migrations the deploy applies, and a transaction that rolls back so tests do not depend on order. Seed through the repository, not with raw inserts, so the fixture cannot encode a state the code cannot produce. That is what catches schema drift and the constraint an in-memory fake never enforced."""},
  {"q": "How do you stop a stubbed HTTP response from drifting away from the real API?",
   "a": r"""Three things: keep the stubbed body in a file that a schema check validates, so a missing field fails the build; keep one contract test against the real sandbox on a schedule, so the copy is compared to the original somewhere; and assert on the parsed result rather than the raw JSON, so the test states what the client needs rather than freezing the wire format."""},
  {"q": "A legacy class has no tests and you have to change it. Where do you start?",
   "a": r"""A characterisation test: record what the code does now against a realistic fixture, commit the captured output, and treat a change in the capture as either a bug I introduced or a behaviour I meant to alter. It is a net rather than a specification, so I do not try to make it pretty. Once the change is in and the capture is explained, the tests I add after that are the specification."""},
  {"q": "Your test suite takes twenty-five minutes and people have stopped running it. What do you do?",
   "a": r"""Separate the fast path from the slow set by tag: containers, browsers and network calls leave the local loop and run in CI on every push. Then parallelise, which needs isolation first: unique databases, unique ports, no shared files. If CI is still slow, shard by test class across runners and merge the report. The measure is the time from push to a trustworthy red or green."""},
  
  {"q": "Is it a problem to have three assertions in one test?",
   "a": r"""No, if they are about one behaviour. The rule is one reason to fail, not one line. Three assertions on the same result document it well, while two unrelated behaviours in one test hide the second failure behind the first and force the name to lie about one of them. The practical check is whether the name needs an and."""},
  {"q": "When is a snapshot test the right tool?",
   "a": r"""When the expected value would be worse to write by hand than to record: a serialised payload, a rendered tree, a generated file. What makes it honest is a small snapshot with a named purpose, every diff reviewed like code, and an update that happens in the same commit as the reason. For a behaviour with a rule, an explicit assertion is better, because a snapshot says something changed without saying whether that change was meant."""},
  {"q": "Pyramid or testing trophy?",
   "a": r"""It depends where the risk is. If the logic is in pure functions, the pyramid fits: many cheap unit tests, fewer integration, a couple end to end. If the logic is in SQL, queues and HTTP boundaries, the trophy fits: integration tests carry the confidence, and unit tests cover the parts with real branching. Both are heuristics about where mistakes are likely and cheap to catch, so I name the risk rather than the shape."""},
  {"q": "How do you test a private method?",
   "a": r"""Through the public behaviour that depends on it, which is why it exists. If it has real branching and no public path reaches it, that is a design signal: move it into a small collaborator with a public surface and test that. Reaching in with reflection is a last resort for legacy code I cannot move yet, because it freezes the internals. Making it public for the test only widens the API to solve a test problem."""},],
  'practice': [
    {
      'task': 'Write table-driven tests for a fee rule with below, equal, and above-boundary inputs.',
      'good': 'Each row names its input and outcome, and changing the boundary comparison causes a focused failure.',
    },
    {
      'task': 'Refactor a service to receive a clock and test its date rule without sleeping.',
      'good': 'The test is deterministic across repeated runs and makes the intended time zone assumption explicit.',
    },
    {
      'task': 'Take a flaky test and create a short root-cause note, then isolate its shared resource and rerun in parallel.',
      'good': 'The first failure is preserved, the nondeterministic dependency is named, and the regression test is stable without hidden retries.',
    },
  ],
  'next': [
    ['JUnit', 'junit'],
    ['Test driven development', 'tdd'],
    ['Clean architecture', 'clean-architecture'],
  ],
}

COMPANY = [
  {
    'title': 'Illustrative sector pattern: digital subscription service',
    'context': 'This generic example describes subscription lifecycle behavior, not a named company or a specific billing policy. A service stores plan status, renewal dates, and customer-requested changes. The examples focus on test boundaries and must not be used as a statement of real payment rules.',
    'flow': [
      {
        'text': 'Model a plan change as an explicit domain operation with a stable input.',
        'code': 'Current plan, requested change, effective date',
        'lang': 'text',
      },
      {
        'text': 'Test allowed state transitions with deterministic time and a small fixture.',
        'code': r"""Active -> pending change
Canceled -> reject or follow confirmed policy
""",
        'lang': 'text',
      },
      {
        'text': 'Keep payment provider and persistence adapters outside the rule unit test.',
        'code': 'Use a test double for the local decision; test adapters separately.',
        'lang': 'text',
      },
      {
        'text': 'Assert the saved state and relevant outward event at the boundary.',
        'code': 'Do not claim a charge succeeded from a local status alone.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A renewal decision changes at midnight on CI but not on a laptop.',
        'why': 'The rule reads the host clock or zone directly.',
        'fix': 'Inject a clock and test explicit instants and relevant zones.',
      },
      {
        'what': 'A unit test passes while the stored subscription has the wrong plan.',
        'why': 'A mock verifies a method call but the real repository mapping is untested.',
        'fix': 'Add a repository integration test using the actual mapping and a small controlled database.',
      },
      {
        'what': 'A retry creates two change events after a timeout.',
        'why': 'The operation lacks a stable idempotency boundary or the test ignores duplicate requests.',
        'fix': 'Use a stable operation identifier and test replay against the real persistence contract.',
      },
    ],
    'question': 'Which behavior is a domain rule and which part must be verified against the payment or storage adapter?',
  },
  {
    'title': 'Illustrative sector pattern: inventory reservation service',
    'context': 'This fictional sector pattern models a request to reserve stock for a fulfillment task. It is not a named company and does not define commercial availability policy. The focus is how a team tests quantity boundaries, concurrent requests, and adapter behavior.',
    'flow': [
      {
        'text': 'Define the reservation contract and the authoritative stock boundary.',
        'code': 'Requested quantity, current state, reservation result',
        'lang': 'text',
      },
      {
        'text': 'Test local quantity rules around zero, available amount, and an over-request.',
        'code': 'Use explicit values rather than random inventory fixtures.',
        'lang': 'text',
      },
      {
        'text': 'Exercise concurrency and database constraints at an integration boundary.',
        'code': 'A unit test with a stub cannot prove transaction behavior.',
        'lang': 'text',
      },
      {
        'text': 'Verify a retry or duplicate operation does not create conflicting reservations.',
        'code': 'Test idempotency at the service and storage seam.',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'The unit test approves two requests but production rejects one under concurrency.',
        'why': 'The isolated test never exercised the transaction boundary.',
        'fix': 'Add an integration test for concurrent requests against the chosen persistence behavior.',
      },
      {
        'what': 'A negative quantity is accepted in one path.',
        'why': 'Only the ordinary valid input was tested.',
        'fix': 'Add validation and boundary cases to the contract test and assert state is unchanged on rejection.',
      },
      {
        'what': 'A test passes only when another test ran first.',
        'why': 'A shared fixture or static store leaks state across cases.',
        'fix': 'Make fixtures isolated, reset state explicitly, and run the suite in parallel during diagnosis.',
      },
    ],
    'question': 'Which confidence comes from isolated domain tests, and which requires a real persistence or concurrency check?',
  },
]

PROJECTS = [
  {
    'title': 'A deterministic domain-rule test suite',
    'brief': 'Build a small set of focused unit tests for pricing or reservation rules with explicit fixtures, boundary cases, and a controllable time seam.',
    'time': 'One weekend',
    'stack': 'A language test runner, domain module, fake clock, synthetic fixtures',
    'steps': [
      {
        'text': 'Write a behavior contract with normal, boundary, and invalid cases.',
        'code': 'Do not include network setup in the rule test.',
        'lang': 'text',
      },
      {
        'text': 'Create readable fixtures with only relevant values.',
        'code': 'Avoid hidden defaults and production data.',
        'lang': 'text',
      },
      {
        'text': 'Inject time or randomness through a seam where the behavior uses it.',
        'code': 'Use fixed values and no sleeps.',
        'lang': 'text',
      },
      {
        'text': 'Add assertions that show expected and actual behavior.',
        'code': 'Test denials and unchanged state as well as success.',
        'lang': 'text',
      },
      {
        'text': 'Run in isolation and in suite order, then check for accidental coupling.',
        'code': 'Keep failure logs that identify the case.',
        'lang': 'text',
      },
    ],
    'done': [
      'Boundary and invalid inputs are covered.',
      'Test setup states the relevant facts explicitly.',
      'No uncontrolled clock, network, or random dependency remains.',
      'A wrong implementation causes a readable failure.',
    ],
    'learn': 'Small tests protect a rule only when they actually distinguish correct from incorrect behavior.',
  },
  {
    'title': 'A contract check for a remote adapter',
    'brief': 'Separate one decision from a remote adapter and test both with the appropriate evidence: a controlled unit test and a boundary contract test.',
    'time': 'One weekend',
    'stack': 'Application module, fake server or adapter fixture, CI runner',
    'steps': [
      {
        'text': 'Define the application-level request and response contract.',
        'code': 'State failures, timeout, and authentication expectations.',
        'lang': 'text',
      },
      {
        'text': 'Use a stub or fake to test the local decision independently.',
        'code': 'Keep the test fast and deterministic.',
        'lang': 'text',
      },
      {
        'text': 'Exercise serialization and error mapping at the adapter boundary.',
        'code': 'Use a controlled server response, not a live account.',
        'lang': 'text',
      },
      {
        'text': 'Run a small integration check when compatibility with the real service is required.',
        'code': 'Mark the external dependency and avoid sharing secrets.',
        'lang': 'text',
      },
    ],
    'done': [
      'The local rule has focused tests.',
      'The adapter contract checks real serialization and response handling.',
      'The suite distinguishes service unavailability from a product regression.',
      'No credential or personal data is stored in fixtures.',
    ],
    'learn': 'Isolation and fidelity are complementary. Name what each layer can and cannot establish.',
  },
  {
    'title': 'A test-suite health and failure report',
    'brief': 'Create a repeatable way to examine failure rate, duration, flaky behavior, and ownership for a small CI test suite.',
    'time': 'A few days',
    'stack': 'CI logs, test runner reports, simple analysis script, team-owned checklist',
    'steps': [
      {
        'text': 'Record revision, target, duration, status, and failure category for each run.',
        'code': 'Preserve first failure and retries separately.',
        'lang': 'text',
      },
      {
        'text': 'Find repeated failures and identify shared resources or hidden dependencies.',
        'code': 'Inspect order, clock, locale, network, and cleanup.',
        'lang': 'text',
      },
      {
        'text': 'Assign owners and convert one observed defect into a deterministic regression case.',
        'code': 'Avoid bulk retries as a substitute for diagnosis.',
        'lang': 'text',
      },
      {
        'text': 'Review trends with the team and separate product, test, and infrastructure failure.',
        'code': 'Use measures to improve feedback, not rank people.',
        'lang': 'text',
      },
    ],
    'done': [
      'The report preserves initial failure context.',
      'Failure categories have an owner and next step.',
      'A known flake has a reproducible root cause or an explicitly tracked external dependency.',
      'The report does not hide retries or identify individuals as performance scores.',
    ],
    'learn': 'A test suite is a system that needs maintenance and trustworthy signals.',
  },
]

INTERVIEW_KINDS = ['fundamentals', 'fundamentals', 'practical', 'debugging', 'system design', 'practical', 'reliability', 'practical', 'debugging', 'system design', 'practical', 'fundamentals', 'system design', 'debugging', 'practical', 'practical', 'practical', 'practical', 'fundamentals', 'practical', 'system design', 'system design']

DIAGRAMS = {
  "concept": {
    'Isolation, seams, and test doubles': {
      "svg": chain([
          {
            't': 'Behavior contract',
            's': 'input and expected outcome',
            'f': 'fails when the scenario is vague',
          },
          {
            't': 'Unit boundary',
            's': 'small code under test',
            'f': 'fails when hidden dependencies leak in',
          },
          {
            't': 'Controlled seam',
            's': 'time, network, or persistence boundary',
            'f': 'fails when every collaborator is mocked',
          },
          {
            't': 'Boundary check',
            's': 'real adapter or contract test',
            'f': 'fails when real compatibility is never checked',
          },
          {
            't': 'CI evidence',
            's': 'repeatable and diagnosable result',
            'f': 'fails when retries erase first failure',
          },
        ]),
      "caption": 'A unit test controls only the boundary it needs, while separate integration evidence checks the real adapter behavior.',
      "steps": steps(*(('Behavior contract', 'Define a result that matters to the caller.', 'Use explicit scenario data.', 'A broad test name can hide several reasons to fail.'), ('Unit boundary', 'Exercise the smallest useful behavior boundary.', 'Keep setup deterministic.', 'Testing a private detail makes refactoring noisy.'), ('Controlled seam', 'Replace unstable or irrelevant dependency behavior.', 'A fake may be more faithful than a mock.', 'Over-mocking allows a mismatch to remain hidden.'), ('Boundary check', 'Exercise serialization, persistence, or network contract separately.', 'Use a controlled real adapter where needed.', 'A stub cannot prove a real protocol works.'), ('CI evidence', 'Run the suite with repeatable setup and clear logs.', 'Capture revision, environment, and first failure.', 'A silent retry can conceal a real defect.'))),
    },
    'Coverage, mutation, and risk-based test adequacy': {
      "svg": chain([
          {
            't': 'Risk question',
            's': 'what could fail for a user?',
            'f': 'fails when a metric replaces purpose',
          },
          {
            't': 'Scenario',
            's': 'inputs and boundary behavior',
            'f': 'fails when key cases are omitted',
          },
          {
            't': 'Assertion',
            's': 'expected behavior is explicit',
            'f': 'fails when it only checks not-null',
          },
          {
            't': 'Mutation or regression',
            's': 'small defect should be noticed',
            'f': 'fails when no check detects change',
          },
          {
            't': 'Feedback loop',
            's': 'failure guides the next change',
            'f': 'fails when flaky results are ignored',
          },
        ]),
      "caption": 'Execution metrics prompt investigation, while assertions and reproducible runs establish whether the test detects a meaningful defect.',
      "steps": steps(*(('Risk question', 'Choose a behavior that has meaningful consequences.', 'Use impact and likelihood to prioritize.', "A high coverage number does not identify the user's risk."), ('Scenario', 'Create clear normal, edge, and failure inputs.', 'Name the boundary that drives the outcome.', 'Random or opaque fixtures make diagnosis slow.'), ('Assertion', 'Check the result or state promised by the contract.', 'Use meaningful expected and actual values.', 'Code may execute while the test proves nothing.'), ('Mutation or regression', 'Ask whether a small wrong change would make the test fail.', 'Keep regressions tied to observed defects.', 'A surviving mutation can reveal a weak or irrelevant assertion.'), ('Feedback loop', 'Use a repeatable failure to fix behavior or test setup.', 'Preserve first failure context.', 'Hidden retries train the team to ignore red signals.'))),
    },
  },
}

VIDEOS = {
  'Choose a unit and an observable contract': {
    'id': '3kzHmaeozDI',
    'title': 'What is Unit Testing? Why YOU Should Learn It',
    'channel': 'Andy Sterkowitz',
    'length': '10:43',
    'views': '333,622',
    'why': 'Ten minutes on what a unit test is and why the boundary matters, which is the decision this concept is about. Old enough that the tooling on screen has moved on, and the reasoning has not.',
  },
  'Arrange, act, assert and readable scenarios': {
    'id': 'aId-WLZnvkw',
    'title': 'How To Write Unit Tests (The Right Way)',
    'channel': 'Cody Engel',
    'length': '14:25',
    'views': '66,155',
    'why': 'Walks through writing tests with a clear structure per case and names the habits that make a suite readable. The closest thing in the pool to the arrange, act, assert discipline this concept teaches.',
  },
  'Isolation, seams, and test doubles': {
    'id': 'NPp2pvhGbkM',
    'title': 'Unit Tests and Test Doubles like Mocks, Stubs and Fakes',
    'channel': 'The Zeroth Mind',
    'length': '17:32',
    'views': '150,201',
    'why': 'The clearest explanation in the pool of the difference between a stub, a mock and a fake, which is the vocabulary that stops a test double becoming a copy of the implementation.',
  },
  'Test data, fixtures, builders, and equivalence classes': {
    'id': '6tNS--WetLI',
    'title': 'Python Tutorial: Unit Testing Your Code with the unittest Module',
    'channel': 'Corey Schafer',
    'length': '39:12',
    'views': '1,535,383',
    'why': 'Long and Python specific, and the most thorough demonstration in the pool of setUp, fixtures and per test isolation. Watch the fixture section for this concept and the rest for the shape of a suite.',
  },
  'Assertions, exceptions, and useful failure messages': {
    'id': 'fpp6VgoEflk',
    'title': 'JUnit 5 Basics 11 - Assert methods',
    'channel': 'Java Brains',
    'length': '5:43',
    'views': '126,630',
    'why': 'Five minutes on what an assertion actually checks and what its failure message says, which decides whether a red build is useful. JUnit specific, and the idea transfers.',
  },
  'Determinism: time, randomness, environment, and order': {
    'id': 'KzV0mTqBcZA',
    'title': 'Thoughts About Unit Testing',
    'channel': 'The PrimeTime',
    'length': '11:20',
    'views': '353,455',
    'why': 'A discussion rather than a tutorial, and it is here for the argument about which tests earn their maintenance cost. Honest gap: the pool has nothing good on freezing time or seeding randomness specifically.',
  },
  'Coverage, mutation, and risk-based test adequacy': {
    'id': 'djSbndoByr8',
    'title': 'Mutation testing is AWESOME',
    'channel': 'Matt Pocock',
    'length': '0:58',
    'views': '192,873',
    'why': 'Fifty eight seconds that show why coverage is a prompt rather than a measure: the tests pass until the code is mutated. Short enough to watch before the next argument about a coverage target.',
  },
  'Suite design, CI feedback, and flaky-test triage': {
    'id': 'YaXJeUkBe4Y',
    'title': '5 Types of Testing Software Every Developer Needs to Know!',
    'channel': 'Alex Hyett',
    'length': '6:23',
    'views': '244,223',
    'why': 'Places unit tests against integration and end to end tests in one picture, which is what a suite design decision needs. Honest gap: flaky test triage is not covered by anything good in the pool.',
  },
}
