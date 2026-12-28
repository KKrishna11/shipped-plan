# -*- coding: utf-8 -*-
"""Deep page: Groovy."""

PAGE = {
    'title': 'Groovy',
    'standfirst': 'Most people meet Groovy twice without noticing: once in a Gradle build file and once in a Jenkins pipeline. It is a JVM language that removes the ceremony from Java, and the same flexibility that makes those files readable is what makes a Groovy bug hard to find.',
    'what': {
     'plain': 'Groovy is a language for the JVM that compiles to bytecode and interoperates with Java in both directions. It is dynamic by default, with optional type checking and static compilation, and it adds closures, builders, property access, string interpolation and a large standard library of collection methods. A .groovy file can be a script that runs as is, or a class like any other. Gradle and Jenkins both use it as their configuration and scripting language, which is where most developers actually use it.',
     'picture': 'A build pipeline is a Jenkinsfile with twelve stages. A stage that retries a deployment stores a closure in a global variable so it can call it later, and the build fails with java.io.NotSerializableException on the third retry, in a pipeline that has worked for months. The fix is a @NonCPS method or a restructure, and the lesson is that Jenkins runs Groovy under rules the language does not tell you about.',
     'aside': "Groovy's selling point is that code reads like what it does: users.findAll { it.active }.collect { it.email }. The cost is that a typo becomes a runtime MissingMethodException instead of a compile error, unless you turn the compiler's checks on.",
    },
    'why': {
     'problem': 'If you touch a JVM project built with Gradle, or any CI system built on Jenkins, you are reading and writing Groovy whether the job title says so or not. Being able to read a build file, add a task, write a pipeline stage, and explain why the pipeline failed on serialization is a practical skill that shows up in every DevOps interview.',
     'before': "Gradle chose Groovy in 2007 because a build file needs a real language with a short syntax, and Maven's XML could not express a conditional step without a plugin. Jenkins chose it for pipelines for the same reason. That decision is why a build script can contain a loop, and why a pipeline can contain a bug.",
     'aside': 'The trade: you get expressive build and pipeline code with no compilation step, and you take on a language where many mistakes surface at run time, on the build server, in front of the team.',
    },
    'concepts': [
     {
      'name': 'What Groovy is: a JVM language with optional types',
      'body': 'Groovy compiles to the same bytecode Java does and runs on the same JVM, so a Groovy class can extend a Java class, implement a Java interface, and be called from Java without a wrapper. A .groovy file with statements at the top level is a script: the compiler wraps it in a class that extends groovy.lang.Script, generates a main method, and runs the statements. Types are optional. def declares a variable with no type, and the runtime dispatches on the actual value. That is what makes the syntax short: no getters and setters, no semicolons required, properties generated from fields, and a GString for interpolation. It also means a misspelled method is a MissingMethodException at run time rather than a compile error, which is the single most important thing to know before you write a thousand lines of it. The escape hatch is real and cheap: @CompileStatic turns on static compilation for a class or a method, and @TypeChecked does the checking without changing the generated code.',
      'code': '''// a script: no class, no main, runs as is
def users = [ [name: 'asha', active: true], [name: 'ravi', active: false] ]
println users.findAll { it.active }.collect { it.name.toUpperCase() }
// [ASHA]

// a class: property access generates getters and setters
class Order {
    Long id
    BigDecimal total
    String status = 'created'
}

def o = new Order(id: 7, total: 19.99)   // map constructor
println o.total                          // calls getTotal()

// typed, checked, and fast: the same file, one annotation
@CompileStatic
BigDecimal sum(List<Order> orders) {
    orders.inject(0G) { acc, o -> acc + o.total }
}

// the error that optional typing buys you
// groovy.lang.MissingMethodException: No signature of method:
//   Order.totl() is applicable for argument types: () values: []''',
      'lang': 'groovy',
     },
     {
      'name': 'Closures and the collection methods you will use daily',
      'body': 'A closure is a block of code you can pass around: { it -> it * 2 } is a function with one parameter named it by default. Closures capture their surroundings, have a delegate you can change, and can be called like a method. They are the reason Groovy code is short, because the standard library is built around them: each for side effects, collect for a transform, findAll for a filter, find for the first match, inject for a fold, groupBy for a map of lists, sum, max, unique, and sort with a comparator closure. Every one of those returns a new collection rather than mutating the old one, which is what makes chains readable. Two details matter in production. Laziness is not automatic: collect builds the whole list, so on a large collection you want the stream or findResult form rather than a chain that materialises three intermediate lists. And mutating a collection inside each throws ConcurrentModificationException, so removal goes through removeAll or retainAll with a closure.',
      'code': '''def orders = [
    [id: 1, total: 10.0, status: 'paid'],
    [id: 2, total: 25.5, status: 'paid'],
    [id: 3, total: 5.0,  status: 'failed'],
]

orders.findAll { it.status == 'paid' }
      .collect { it.total }
      .sum()                                  // 35.5

orders.groupBy { it.status }                  // [paid:[...], failed:[...]]
orders.max { it.total }.id                    // 2
orders.inject(0.0) { acc, o -> acc + o.total }

// removal while iterating is the one that throws
orders.each { if (it.status == 'failed') orders.remove(it) }
// java.util.ConcurrentModificationException
orders.removeAll { it.status == 'failed' }    // the safe form

// a closure with an explicit parameter and a default
def greet = { String name = 'there' -> "hello $name" }
println greet('asha')                         // hello asha''',
      'lang': 'groovy',
     },
     {
      'name': 'Gradle build scripts are Groovy, and that explains the syntax',
      'body': "A build.gradle file is a Groovy script with a delegate set to a Project, which is why implementation 'com.foo:bar:1.0' works with no dots or parentheses: it is a method call with one String argument, and Groovy makes the parentheses optional. Once you see that, the file stops being magic. plugins { id 'java' } is a method call with a closure whose delegate is a PluginContainer. tasks.register('hello') { doLast { println 'hi' } } registers a task and configures it with a closure that runs later. Dependencies go in configurations: implementation is on the compile and runtime classpath, compileOnly is not shipped, testImplementation only for tests. Two habits keep a build maintainable: put versions in one place, either gradle/libs.versions.toml or an ext block, and keep logic out of the build file by moving it into buildSrc or an included build, where it is compiled, typed and testable.",
      'code': '''// build.gradle: every line here is a Groovy method call
plugins {
    id 'java'
    id 'application'
}

group = 'com.example'
version = '1.4.0'

repositories { mavenCentral() }

dependencies {
    implementation 'com.google.guava:guava:33.2.1-jre'
    implementation platform('org.junit:junit-bom:5.10.2')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application { mainClass = 'com.example.Main' }

tasks.register('printVersion') {
    doLast { println "building ${project.version}" }
}

tasks.named('test') { useJUnitPlatform() }

# and the error when a configuration name is wrong
# Could not find method implementation() for arguments ... on object of type DefaultDependencyHandler''',
      'lang': 'groovy',
     },
     {
      'name': 'Strings, GStrings, and the equality that surprises Java developers',
      'body': 'A single quoted string is a java.lang.String. A double quoted string with a dollar in it is a groovy.lang.GString, which holds the pieces and a reference to the values, and is converted to a String when it needs to be. That difference is invisible until it is not. Groovy\'s == is not Java\'s ==: it calls equals, and it handles the GString to String comparison, so "a${1}" == \'a1\' is true and reads naturally. But the object is still a GString, so its hashCode is not the String\'s hashCode, which means a GString used as a Map key or added to a Set cannot be found by the equivalent String. The lookup returns null, no error is raised, and the bug looks like missing data. The fix is to call toString() or use .intern() at the boundary where the value becomes an identity, or to use single quotes when you do not need interpolation. The other trap is the dollar in a shell command inside a GString: escape it with a backslash, or the pipeline tries to interpolate a variable that does not exist and fails with a MissingPropertyException.',
      'code': r'''def n = 3
def g = "count: $n"          // GString
def s = 'count: 3'           // String

assert g == s                // true: Groovy compares content
assert g.getClass() != s.getClass()

def m = [:]
m[g] = 'value'
println m[s]                 // null: hashCode differs, the key is not found

m[g.toString()] = 'value'
println m['count: 3']        // value

// in a Jenkins pipeline, a dollar in a shell step is interpolation
sh "echo \$HOME"             // escaped: the shell expands it
sh "echo $HOME"              // Groovy expands it first: MissingPropertyException

// the exception that names this
// groovy.lang.MissingPropertyException: No such property: HOME for class: groovy.lang.Binding''',
      'lang': 'groovy',
     },
     {
      'name': 'Optional typing: def, @TypeChecked, @CompileStatic',
      'body': 'By default Groovy resolves method calls at run time, through the metaclass, which is what makes metaprogramming and builder syntax possible and what makes a typo a runtime failure. Two annotations change that per class or per method. @TypeChecked asks the compiler to check types and report errors at build time while still generating dynamic calls, so you get the errors without the performance change. @CompileStatic goes further and generates the same direct calls javac would, which is roughly the performance of Java and, importantly, disables metaprogramming for that class: an ExpandoMetaClass addition will not be seen. The practical pattern in a mixed codebase is to leave scripts and build files dynamic, because they depend on the DSL, and to put @CompileStatic on service and domain classes, where you want the compiler to catch mistakes and the hot loops to be fast. A four times difference in a loop over a hundred thousand rows is not unusual when you move from dynamic dispatch to static.',
      'code': '''@Grab('org.codehaus.groovy:groovy-json:4.0.21')
import groovy.transform.CompileStatic
import groovy.transform.TypeChecked

class Pricing {
    @TypeChecked
    BigDecimal quote(BigDecimal base, int qty) { base * qty }

    @CompileStatic
    BigDecimal total(List<BigDecimal> lines) {
        BigDecimal sum = 0G
        for (BigDecimal l : lines) { sum += l }   // direct calls, no metaclass
        sum
    }
}

// the error @TypeChecked gives you at compile time instead of run time
// Error: Cannot find matching method Pricing.quote(String, int)
// and the one @CompileStatic cannot help with: it is a runtime lookup by design
// this line throws MissingMethodException even though the class is static
new Pricing().metaClass.discount = { BigDecimal b -> b * 0.9 }''',
      'lang': 'groovy',
     },
     {
      'name': 'Testing with Spock: given, when, then, and where',
      'body': 'Spock is a testing framework written in Groovy that runs on JUnit and reads like a specification. A test is a feature method with blocks: given sets up, when performs the action, then asserts, and where drives the same test over a table of inputs. Assertions are plain boolean expressions, with no assertThat wrapper, and a failure prints the value of every part of the expression, which is why a Spock failure tells you what was wrong instead of that something was. Mocks are first class: Mock() for a collaborator whose calls you assert, Stub() for one that only returns values, and an interaction written as 1 * service.charge(amount) inside then. Two habits make Spock tests worth having. Put the assertion in then rather than in a helper, because that is where the failure reporting is best. And use where blocks for input tables, so ten cases are one test with ten rows rather than ten methods nobody maintains.',
      'code': '''class OrderServiceSpec extends Specification {

    def gateway = Mock(PaymentGateway)
    def service = new OrderService(gateway)

    def "charges once for a new order"() {
        given: "an order that has not been charged"
        def order = new Order(id: 7, total: 25.00G)

        when: "it is submitted"
        service.submit(order)

        then: "the gateway is called exactly once with the total"
        1 * gateway.charge(25.00G) >> new Receipt(ok: true)
        and: "the order is marked paid"
        order.status == 'paid'
    }

    def "rejects a total of #total"() {
        when:
        service.submit(new Order(total: total))

        then:
        thrown(IllegalArgumentException)

        where:
        total << [0G, -1G, null]
    }
}

// a failure, in the form that makes Spock worth it
// Condition not satisfied:
// order.status == 'paid'
//        |      |  |
//        |      false
//        created''',
      'lang': 'groovy',
     },
     {
      'name': 'Jenkins pipelines are Groovy, with rules of their own',
      'body': 'A Jenkinsfile is Groovy, but it runs inside Jenkins, under a transformation called CPS that makes the script resumable across restarts. That single fact explains the errors nobody expects. Values that cross a step must be serializable, so a closure stored in a global variable, an open stream, or a non serializable object fails with NotSerializableException in the middle of a build that used to work. Methods that must not be transformed are marked @NonCPS, which also means they cannot call pipeline steps. The sandbox blocks any method an administrator has not approved, which is why a pipeline that works locally fails on the server with Scripts not permitted. Declarative pipelines (pipeline { agent any; stages { ... } }) are stricter and safer than scripted ones, and most estates should use them, with the complicated parts in a shared library under vars/ and src/, which is compiled and testable. Anything that loops over a list and calls sh in a loop is also a design smell: it serialises work that could be parallel.',
      'code': '''pipeline {
    agent any
    options { timeout(time: 20, unit: 'MINUTES'); ansiColor('xterm') }
    environment { REGISTRY = 'registry.example.com' }

    stages {
        stage('Build') {
            steps { sh './gradlew clean build' }
        }
        stage('Deploy') {
            when { branch 'main' }
            steps {
                script {
                    def image = "REGISTRY/app:${env.GIT_COMMIT.take(7)}"
                    retry(3) { sh "docker push $image" }
                }
            }
        }
        stage('Verify') {
            steps { sh './scripts/smoke.sh' }
        }
    }
    post {
        failure { mail to: 'team@example.com', subject: "FAILED: ${env.JOB_NAME}" }
    }
}

// the two errors that define Jenkins Groovy
// java.io.NotSerializableException: groovy.lang.Closure
// Scripts not permitted to use method hudson.model.Run.getLog''',
      'lang': 'groovy',
     },
     {
      'name': 'Metaprogramming: adding methods at runtime',
      'body': "Groovy lets you add methods and properties to classes you do not own, at run time, through the metaclass. String.metaClass.shout = { -> toUpperCase() + '!' } makes shout available on every String in that JVM, which is useful in a test to fake a collaborator and dangerous in production because the change is global and invisible in any source file. ExpandoMetaClass handles per class changes, categories scope them to a block with use(Category) { }, and methodMissing and propertyMissing let an object answer calls it has no method for, which is how many DSLs and dynamic proxies work. The judgement is simple: metaprogramming is excellent for test doubles, DSL builders and adapters around a third party API, and terrible as a way to patch business logic, because the reader of the calling code has no way to find the implementation, the IDE cannot navigate to it, and @CompileStatic classes will not see it at all.",
      'code': '''// add a method to every String in this JVM, for a test or a DSL
String.metaClass.shout = { -> delegate.toUpperCase() + '!' }
assert 'hi'.shout() == 'HI!'

// scoped: only inside the block
class MoneyOps {
    static BigDecimal doubled(BigDecimal self) { self * 2 }
}
use(MoneyOps) { assert 5G.doubled() == 10G }

// methodMissing: the engine behind most Groovy DSLs
class Config {
    def values = [:]
    def methodMissing(String name, args) { values[name] = args[0] }
}
def c = new Config()
c.timeout = 30
c.retries 3
assert c.values.retries == 3

// and the reason not to do this in business code: nothing links the call to the method
// MissingMethodException: No signature of method: java.lang.String.shout()''',
      'lang': 'groovy',
     },
     {
      'name': 'Literals and ranges: the shorthand you read everywhere',
      'body': "Groovy's literal syntax is why Groovy code looks shorter than the Java it replaces, and the shorthands are worth knowing as a set because they show up in every Gradle file and every script. Lists and maps have literal syntax with no class name; a range is written with two dots and is a first-class object, not a loop construct, so it can be passed around, reversed or turned into a list; strings have five forms, and the difference between a single-quoted and a double-quoted one is interpolation. The one that catches people is a range used as a subscript: it selects a sublist, and a negative index counts from the end, which is convenient and easy to read past. Numbers are objects too, so an integer literal has methods. None of this is decoration: in a build script the difference between a single-quoted and a double-quoted string is whether a variable is expanded, and that changes what the build does.",
      'code': r"""// literals and ranges, all of them runnable in groovyConsole
def list = [3, 1, 2]                     // ArrayList, no new ArrayList<>()
def map  = [name: 'orders', port: 8080]  // LinkedHashMap, keys are strings
def range = 1..5                         // an IntRange object, not a loop
def exclusive = 1..<5                    // 1, 2, 3, 4

assert list.sort() == [1, 2, 3]
assert map.name == 'orders'              // dot access, no get()
assert range.size() == 5
assert range.toList() == [1, 2, 3, 4, 5]
assert (1..10).step(2).toList() == [1, 3, 5, 7, 9]

// a range as a subscript selects a sublist
assert list[0..1] == [1, 2]
assert list[-1] == 3                     // negative counts from the end

// strings: single quotes do NOT interpolate, double quotes do
def service = 'checkout'
assert 'service: ${service}'.contains('${service}')
assert "service: ${service}" == 'service: checkout'

// and the multi-line and slashy forms, which is what makes regex readable
def query = '''select *
                 from orders
                where id = ?'''
assert query.contains('from orders')

def path = ~/\/api\/v(\d+)\/orders/
assert ('/api/v2/orders' =~ path)

// numbers are objects, so a literal has methods
assert 255.toString(16) == 'ff'""",
      'lang': 'groovy',
     },
     {
      'name': 'Safe navigation and Elvis: two operators for null',
      'body': 'Groovy adds two null-handling operators and they solve different problems. The safe navigation operator `?.` short-circuits a whole chain: if the receiver is null the expression evaluates to null instead of throwing, which turns a ladder of null checks into one line. The Elvis operator `?:` supplies a default when the left side is false in the Groovy-truth sense, which is broader than null: it also catches an empty string, an empty list and zero. That difference matters, because `?:` on a numeric field silently replaces a legitimate 0 with the default, and the fix is to use `?.` with an explicit `== null` check when zero is a real value. The other thing to know is that `?.` does not throw on a missing property the way a direct access would in a map, which is convenient and hides a typo. Use `?.` for a chain you expect to be nullable, `?:` for a configuration default, and be explicit when zero or empty are meaningful.',
      'code': """// safe navigation vs Elvis, and where each one lies to you
class Order {
    Customer customer
    Integer quantity
}

class Customer {
    String name
    Address address
}

class Address {
    String city
}

def order = new Order(customer: new Customer(name: 'Asha'))

// ?. short-circuits the whole chain instead of throwing
assert order?.customer?.name == 'Asha'
assert order?.customer?.address?.city == null   // no NullPointerException
assert order?.missing?.thing == null            // a typo also reads as null

// ?: supplies a default when the left side is Groovy-false,
// which is broader than null: empty string, empty list and zero are false too
assert (order?.customer?.address?.city ?: 'unknown') == 'unknown'

def quantity = 0
assert (quantity ?: 10) == 10        // careful: a real 0 became 10
assert (quantity == null ? 10 : quantity) == 0   // explicit, when 0 is meaningful

// the safe index and the safe method call work the same way
def totals = [a: 100]
assert totals['b'] == null
assert totals?.b?.toInteger() == null

// and ?. on a method chain keeps the null through to the end
assert order?.customer?.name?.toUpperCase() == 'ASHA'""",
      'lang': 'groovy',
     },
     {
      'name': 'Groovy truth: what counts as false',
      'body': 'Groovy treats more things as false than Java does, and the rule is worth memorising because it is used deliberately everywhere: null, an empty string, an empty collection or map, an empty array, a zero number, a zero-length range, a matcher that does not match, and a false boolean are all false; everything else is true. That is what lets `if (list)` replace `if (list != null && !list.isEmpty())`, and it is why `if (map[key])` is a common way to test a present, non-empty value. The cost is ambiguity: `if (count)` reads as "count is set" but is actually "count is non-zero", so a count of 0 takes the else branch, which is a real bug when 0 is a valid result. The same rule drives `?:`, `findAll`, and the truthiness of a result object that implements `asBoolean()`. Write `if (count > 0)` when zero is meaningful, and rely on the shorthand only where empty and absent genuinely mean the same thing.',
      'code': '''// every one of these is false
assert !null
assert !''
assert ![]
assert ![:]
assert !new int[0]
assert !0
assert !0.0
assert !(1..0)          // an empty range
assert !false
assert !('abc' =~ /xyz/) // a matcher that found nothing

// and everything else is true, including a string with a space in it
assert '0'
assert ' '
assert [0]
assert [a: null]
assert 0.1

// the idiom it buys you
def items = []
if (!items) {
    println 'nothing to process'
}

// the bug it hides: count 0 is a valid answer, not an absent one
def count = 0
assert (count ? 'found' : 'none') == 'none'
assert (count != null ? 'found' : 'none') == 'found'

// a class can define its own truth, which is how a result wrapper stays honest
class Result {
    boolean ok
    String error
    boolean asBoolean() { ok }
}

assert !new Result(ok: false, error: 'timeout')
assert new Result(ok: true)''',
      'lang': 'groovy',
     },
     {
      'name': 'Traits: interfaces that carry an implementation',
      'body': "A trait is Groovy's answer to the problem Java solves with a default method and a lot of copy-paste: it is declared like an interface, it can hold implemented methods and fields, and a class can mix in several of them. That gives you reusable behaviour across unrelated classes without a common superclass, which is exactly what you want for cross-cutting things like an audit trail, a timestamp, a version field or a retry helper. The rules worth knowing: a class wins over a trait for a method they both define, and between two traits the last one listed wins, so conflicts are resolved by order rather than by a compile error; a trait's field is a real field on the implementing class, not a shared static. The trap is treating a trait as a substitute for a proper interface at an API boundary: a trait with state is an implementation detail, and code that consumes it becomes hard to mock. Use traits for behaviour you are mixing in, interfaces for contracts you are publishing.",
      'code': '''// a trait with state and behaviour, mixed into unrelated classes
trait Auditable {
    String createdBy
    Date createdAt

    void markCreated(String user) {
        this.createdBy = user
        this.createdAt = new Date()
    }

    String auditLine() {
        "${this.class.simpleName} created by ${createdBy} at ${createdAt}"
    }
}

trait Versioned {
    int version = 1

    void bump() { version++ }
}

class Invoice implements Auditable, Versioned {
    BigDecimal total
}

class Customer implements Auditable {
    String email
}

def invoice = new Invoice(total: 199.00)
invoice.markCreated('asha')
invoice.bump()
assert invoice.createdBy == 'asha'
assert invoice.version == 2
assert invoice.auditLine().startsWith('Invoice created by asha')

def customer = new Customer(email: 'a@example.com')
customer.markCreated('system')
assert customer.createdBy == 'system'

// a class's own method beats the trait's, and between two traits the last wins
trait Loud { String greet() { 'LOUD' } }
trait Quiet { String greet() { 'quiet' } }

class Greeter implements Loud, Quiet { }
class Own implements Loud { String greet() { 'own' } }

assert new Greeter().greet() == 'quiet'
assert new Own().greet() == 'own'

// a trait with state is an implementation detail: at an API boundary publish an
// interface instead, so the consumer is not coupled to the fields.''',
      'lang': 'groovy',
     },
     {
      'name': 'Scripting and GroovyShell: running code you did not compile',
      'body': "A Groovy script is a class with a `run()` method, which is why a `.groovy` file can be a build script, a Jenkins pipeline or a rule that an operator edits. `GroovyShell` is the API that runs such a script inside your process: you bind variables into a `Binding`, call `evaluate` or `parse`, and read results back out of the binding. That is how a rules engine, a templating layer or a test harness gives someone a small language without shipping a compiler. The serious caveats are security and cost. Untrusted script text is arbitrary code with your process's permissions, so anything that accepts a script from a user needs `SecureASTCustomizer` to whitelist imports and reject things like `System.exit`, or a separate process with no filesystem and no network. And every `evaluate` compiles, so cache a parsed `Script` when the same text runs repeatedly. The pattern that works in production: parse once, bind per invocation, and never hand a script a binding that holds a credential.",
      'code': """// running a script in-process: parse once, bind per call
import org.codehaus.groovy.control.CompilerConfiguration
import org.codehaus.groovy.control.customizers.SecureASTCustomizer

def config = new CompilerConfiguration()

// whitelist what a rule script may import, and refuse the rest
def secure = new SecureASTCustomizer()
secure.with {
    importsWhitelist = ['java.math.BigDecimal', 'java.time.LocalDate']
    staticImportsWhitelist = []
    methodDefinitionAllowed = false
    closuresAllowed = true
    // reject anything that touches the process or the filesystem
    expressionsBlacklist = []
    receiversBlacklist = ['java.lang.System', 'java.lang.Runtime', 'java.io.File']
}
config.addCompilationCustomizers(secure)

def shell = new GroovyShell(this.class.classLoader, new Binding(), config)

// parse once: the compilation cost is paid here, not on every call.
// a script assigns to a name, and the name lands in the binding, which is
// where the caller reads it back from.
def rule = shell.parse('''
    // a pricing rule an operator maintains
    discount = orderTotal > 500 ? new BigDecimal("0.10") : new BigDecimal("0.00")
''')

def evaluate = { BigDecimal orderTotal ->
    rule.binding = new Binding([orderTotal: orderTotal])
    rule.run()
    rule.binding.getVariable('discount')
}

assert evaluate(600) == 0.10
assert evaluate(100) == 0.00

// the security point: a script is arbitrary code with your process's rights.
// whitelist imports, or run it in a separate process with no network and no disk,
// and never bind a credential into it.""",
      'lang': 'groovy',
     },
    ],
    'worked': [
     {
      'title': 'The pipeline that failed on serialization after months',
      'problem': 'A Jenkins pipeline has a retry wrapper that stores a closure in a script level variable so three stages can reuse it. It has worked since the pipeline was written. After a Jenkins upgrade it fails on the third retry with java.io.NotSerializableException, and the failing line is nowhere near the variable.',
      'steps': [
       {
        'text': 'Read the stack trace to the end. The class it names is the thing that was being serialized, not the thing that failed.',
        'code': '''java.io.NotSerializableException: groovy.lang.Closure
  at org.jboss.marshalling.river.RiverMarshaller.doWriteObject
  ...
  at com.cloudbees.groovy.cps.CpsFlowExecution''',
        'lang': 'bash',
       },
       {
        'text': 'Find where the closure crosses a step. Any variable that survives a sh or a checkpoint must be serializable.',
        'code': '''// the cause: a closure held in a global, then a step that forces a savepoint
def deployStep = { env -> sh "deploy ${env}" }   // Closure, not serializable
node {
    retry(3) { deployStep('staging') }            // CPS persists state here
}''',
        'lang': 'groovy',
       },
       {
        'text': 'Move the logic into a @NonCPS method or a shared library step, so nothing non serializable lives across a step.',
        'code': '''@NonCPS
String imageTag(String commit) { commit.take(7) }

node {
    def tag = imageTag(env.GIT_COMMIT)      // a String, safe to persist
    retry(3) { sh "docker push registry/app:${tag}" }
}''',
        'lang': 'groovy',
       },
       {
        'text': 'Move the reusable part into vars/ in a shared library, where it is a real class you can unit test.',
        'code': '''// vars/deploy.groovy
def call(String env, String tag) {
    sh "deploy --env ${env} --tag ${tag}"
}
// Jenkinsfile: deploy('staging', tag)''',
        'lang': 'groovy',
       },
       {
        'text': 'Prove it: run the pipeline with a forced restart mid build, which is what CPS is for.',
        'code': '''// before: NotSerializableException on retry 3, ~4% of builds
// after:  200 builds, 2 restarts mid pipeline, 0 serialization failures''',
        'lang': 'bash',
       },
      ],
      'final': 'A serialization error traced to a closure held across a step, the logic moved somewhere serializable, and the fix proved by restarting a build mid flight.',
     },
     {
      'title': 'The map lookup that returned null for a key that existed',
      'problem': 'A Groovy service builds a map keyed by a computed string, then looks values up by a String that comes from a request. About a third of lookups return null. Printing the keys shows the value is there, with what looks like the same text.',
      'steps': [
       {
        'text': 'Print the class of the key and the class of the lookup, not the text.',
        'code': '''def key = "user:${id}"          // GString
println key.getClass()          // class org.codehaus.groovy.runtime.GStringImpl
println 'user:7'.getClass()     // class java.lang.String''',
        'lang': 'groovy',
       },
       {
        'text': 'Show the failure in three lines, which makes the fix obvious to a reviewer.',
        'code': """def m = [(key): 'found']
assert m['user:7'] == null      // different hashCode
assert m[key.toString()] == 'found'""",
        'lang': 'groovy',
       },
       {
        'text': 'Normalise at the boundary: the map key is a String, always.',
        'code': '''def cache = [:]
cache.put("user:${id}".toString(), user)      // explicit
// or use a typed key class, which @CompileStatic will also check
record CacheKey(String kind, long id) {}''',
        'lang': 'groovy',
       },
       {
        'text': 'Find the other places the same pattern exists, because it is never only one.',
        'code': 'grep -rn \'\\[\\s*"[^"]*\\$\' src/ | grep -v toString',
        'lang': 'bash',
       },
       {
        'text': 'Add the test that pins the behaviour, using a GString as the key on purpose.',
        'code': '''def "GString and String keys are different"() {
    given: def g = "user:${7}"
    expect: [(g): 1]['user:7'] == null
    and:    [(g.toString()): 1]['user:7'] == 1
}''',
        'lang': 'groovy',
       },
      ],
      'final': 'A GString key found by printing the class rather than the text, the boundary made explicit, and a test that documents why.',
     },
     {
      'title': 'The Gradle build that got four times slower',
      'problem': 'A build script processes a 200,000 line generated source file with a Groovy loop to rewrite package names. It took 20 seconds. After a Groovy upgrade it takes 80, and the team starts blaming the machine.',
      'steps': [
       {
        'text': 'Measure the task alone with the Gradle profiler output, so the number is attributable.',
        'code': '''./gradlew --profile rewriteSources
# Task :rewriteSources  78.4s   (was 19.8s)
# open build/reports/profile/profile-*.html''',
        'lang': 'bash',
       },
       {
        'text': 'Look for dynamic dispatch in the hot path, which is what changed when the Groovy version moved.',
        'code': r'''lines.each { line ->
    line.replaceAll('com\\.old', 'com.new')   // dynamic call per line, per iteration
}''',
        'lang': 'groovy',
       },
       {
        'text': 'Make the task statically compiled, which turns those calls into direct ones.',
        'code': r'''@CompileStatic
String rewrite(String text) {
    text.replaceAll('com\\.old', 'com.new')
}
// and compile the regex once, outside the loop
static final java.util.regex.Pattern OLD = ~/com\.old/''',
        'lang': 'groovy',
       },
       {
        'text': 'Move the logic out of build.gradle into buildSrc, where it is compiled once and can be tested.',
        'code': '''buildSrc/src/main/groovy/RewriteSources.groovy
// build.gradle: tasks.register('rewriteSources', RewriteSources)''',
        'lang': 'groovy',
       },
       {
        'text': 'Verify with the same profiler run and a correctness check on the output.',
        'code': '''// before: 78.4s | after: 16.2s
// diff -r build/generated build/generated.expected   -> no differences''',
        'lang': 'bash',
       },
      ],
      'final': 'A slow task measured, the dynamic calls removed, and the logic moved where it is compiled once and testable.',
     },
     {
      'title': 'The Spock test that passed without testing anything',
      'problem': 'A test suite is green and a production bug ships anyway. The failing case was covered by a test that mocks the class under test, asserts an interaction on the mock, and never checks the result. Nobody notices because green means done.',
      'steps': [
       {
        'text': 'Read the test as a specification: what would have to change for it to fail?',
        'code': '''def "creates an order"() {
    given: def repo = Mock(OrderRepository)
    when:  new OrderService(repo).create(items)
    then:  1 * repo.save(_)          // asserts a call, not the outcome
}''',
        'lang': 'groovy',
       },
       {
        'text': 'Replace the mock of the subject with a real instance and a stub for the collaborator.',
        'code': '''def "creates an order with the right total"() {
    given: def repo = Stub(OrderRepository)
    and:   def service = new OrderService(repo)
    when:  def order = service.create([item(10.0G), item(5.5G)])
    then:  order.total == 15.5G
    and:   order.status == 'created'
}''',
        'lang': 'groovy',
       },
       {
        'text': 'Keep one interaction test, for the thing that is genuinely a side effect.',
        'code': 'then: 1 * repo.save({ it.total == 15.5G })',
        'lang': 'groovy',
       },
       {
        'text': 'Prove the test can fail: break the code on purpose and watch it go red.',
        'code': '''// change 15.5G to 15.0G in the service
// before: suite still green
// after:  "creates an order with the right total" fails with
//         order.total == 15.5G
//                |      |
//                15.0   false''',
        'lang': 'groovy',
       },
       {
        'text': 'Add the rule to review: a test that only asserts interactions must name the side effect it protects.',
        'code': '''// allowed: 1 * mailer.send({ it.to == customer.email })
// rejected: 1 * repo.save(_)  with no assertion on the argument''',
        'lang': 'groovy',
       },
      ],
      'final': 'A green test that proved nothing replaced by one that asserts the outcome, and the suite shown to fail when the code is wrong.',
     },
    ],
    'mistakes': [
     {
      'title': 'Using a GString as a map key or a set element',
      'wrong': '''def cache = [:]
cache["user:${id}"] = user
cache['user:7']                    // null''',
      'right': '''cache["user:${id}".toString()] = user
cache['user:7']                    // found''',
      'why': "A double quoted string with interpolation is a GString, not a String, and its hashCode is not the String's, so a lookup with the equivalent String misses and returns null with no error. Groovy's == hides the difference, which is why the bug survives code review. You find it as data that is present but unreadable, or as a cache that never hits. Convert with toString() at the point where the value becomes an identity, or use a typed key class, and write one test with a GString key so the behaviour is documented.",
     },
     {
      'title': 'Writing a whole codebase with def and no type checking',
      'wrong': '''def total(orders) {
    orders.collect { it.totl }.sum()     // typo, found in production
}''',
      'right': '''@CompileStatic
BigDecimal total(List<Order> orders) {
    orders.collect { it.total }.sum()
}''',
      'why': 'Dynamic dispatch turns every misspelled method and wrong argument into a runtime MissingMethodException on the code path that uses it, so a typo in an error branch ships and fails months later. It is also slower, because every call goes through the metaclass. You find it as a stack trace naming a method that does not exist in any file. Put @CompileStatic on services and domain classes, leave scripts and build files dynamic because they need the DSL, and let the compiler catch the class of bug you cannot test for.',
     },
     {
      'title': 'Holding a closure or an open resource across a Jenkins step',
      'wrong': '''def work = { sh 'make' }
node { retry(3) { work() } }''',
      'right': '''@NonCPS
String tag(String commit) { commit.take(7) }
node { retry(3) { sh 'make' } }''',
      'why': 'Jenkins serialises the pipeline state around every step so a build can resume after a restart, and anything that is not serializable in scope breaks it. A closure, a stream, or a connection produces NotSerializableException in a build that has run for months, usually after an upgrade changes when the savepoint happens. You find it as a failure on the second or third retry, never the first. Keep only strings and primitives across steps, move logic into @NonCPS methods or shared library classes, and test by restarting a build mid flight.',
     },
     {
      'title': 'Loops that call sh in Jenkins instead of running in parallel',
      'wrong': '''for (svc in ['api', 'web', 'worker']) {
    sh "docker build -t $svc ."          // three builds, one after another
}''',
      'right': '''def builds = [:]
for (svc in ['api', 'web', 'worker']) {
    builds[svc] = { sh "docker build -t ${svc} ." }
}
parallel builds''',
      'why': 'A sequential loop over independent work turns a five minute build into fifteen, and because it is inside a Groovy loop it also serialises the pipeline state more often, which is where serialization errors appear. The cost grows with the number of services, so the pipeline that was fine with three is unusable at twelve. You find it as build times that scale with service count while the machines are idle. Build a map of closures and hand it to parallel, keep the fan-out bounded with a shared library step if the agents are limited, and keep the per branch logic in a step.',
     },
     {
      'title': 'Assuming the Groovy version is whatever your machine has',
      'wrong': '''// build.gradle with no wrapper, and a Jenkins agent with Groovy 2.5
tasks.register('report') { doLast { println new groovy.json.JsonSlurper().parseText(body) } }''',
      'right': r'''# gradle/wrapper/gradle-wrapper.properties pins Gradle, which pins Groovy
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10-bin.zip''',
      'why': "Groovy 2.5, 3 and 4 differ in ways that break real code: the parser, the behaviour of some operators, and which Java versions they support. A build script that runs locally on the IDE's Groovy fails on the CI agent's, or worse, behaves differently. You find it as a task that passes locally and fails in CI with a parse error or a different result. Pin the wrapper, commit gradle-wrapper.properties, run the wrapper everywhere including CI, and for Jenkins use the Groovy version bundled with the plugin rather than installing one.",
     },
    ],
    'interview': [
     {
      'q': 'What is Groovy, and why does it exist on the JVM?',
      'a': 'Groovy is a JVM language that compiles to bytecode and interoperates with Java in both directions. It exists because Java is verbose for scripting and for configuration: closures, optional typing, property access and builders let a build file or a pipeline express logic in a fraction of the lines, while still running on the JVM with access to every Java library.',
     },
     {
      'q': 'How does a Groovy script run without a main method?',
      'a': 'The compiler wraps top level statements in a generated class that extends groovy.lang.Script and gives it a main method, so a .groovy file with statements is a class with a run method. That is why a script can declare methods, use variables at top level, and be run with groovy file.groovy or compiled with groovyc like any other source.',
     },
     {
      'q': 'What is the difference between == in Java and in Groovy?',
      'a': "Java's == compares references for objects; Groovy's == calls equals and handles the GString to String case, so it compares content. That is convenient and it hides a real difference: a GString and an equal String are still different objects with different hash codes, so a GString used as a map key cannot be found with the equivalent String. Identity in Groovy is .is().",
     },
     {
      'q': 'Why does a GString key break a map lookup?',
      'a': "Because the map hashes the key object, and a GString's hashCode is not the String's even when the text matches. The put and the get land in different buckets, so get returns null with no exception. Convert to a String at the boundary with toString(), or use a typed key, and add a test that puts with a GString and reads with a String so nobody reintroduces it.",
     },
     {
      'q': 'What does @CompileStatic change, and what does it cost?',
      'a': 'It makes the compiler generate direct calls instead of going through the metaclass, which gives roughly Java performance and moves type errors from run time to build time. The cost is that metaprogramming stops working for that class: methods added through the metaclass are invisible, and some dynamic idioms do not compile. So it belongs on services and hot loops, not on build files or DSLs.',
     },
     {
      'q': 'Why do Jenkins pipelines fail with NotSerializableException?',
      'a': 'Jenkins runs the pipeline under CPS so it can survive a controller restart, and it serialises the script state around steps. Anything in scope that is not serializable, a closure, a stream, a connection, breaks the save and the build fails, often on a retry rather than the first attempt. Keep only serializable values across steps and move logic into @NonCPS methods or shared library classes.',
     },
     {
      'q': 'How does a Gradle build script actually work?',
      'a': "It is a Groovy script whose delegate is a Project, so implementation 'group:artifact:version' is a method call with the parentheses omitted, and plugins { } is a method taking a closure whose delegate is the plugin container. Understanding that turns the file from magic into code: you can loop, conditionally configure, and extract logic into buildSrc where it is compiled and testable.",
     },
     {
      'q': 'What makes a Spock test better than a JUnit one?',
      'a': 'The blocks: given, when, then and where read as a specification, assertions are plain expressions with no wrapper, and a failure prints the value of every part of the expression. Mocks are built in with interaction syntax, and where tables turn ten cases into one test with ten rows. The discipline it encourages, asserting outcomes rather than interactions, is the real benefit.',
     },
     {
      'q': 'When would you use metaprogramming, and when not?',
      'a': 'For test doubles, DSL builders and adapters around a third party API, because it keeps the calling code clean and the change is scoped. Not for business logic, because the implementation is invisible to the reader, the IDE cannot navigate to it, and any @CompileStatic class will not see it, so the behaviour depends on which class the call comes from.',
     },
     {
      'q': 'Design a shared library for a Jenkins estate with 200 pipelines.',
      'a': 'A repository with vars/ for the steps pipelines call, src/ for the real Groovy classes, and a test suite that runs the classes with Spock outside Jenkins. Steps take explicit parameters and return strings, never closures, so nothing non serializable crosses a step. Everything is versioned and pipelines pin a tag rather than a branch, so a change to the library does not silently change 200 pipelines. Anything that loops over services uses parallel with a bounded fan-out, and the library has one place that knows the registry and the credential ids.',
     },
     {
      'q': 'What is the difference between a single-quoted and a double-quoted string in Groovy, and why does it matter in a build script?',
      'a': 'Single quotes are a plain String with no interpolation, double quotes make a GString where ${} is expanded. In a Gradle script that decides whether a variable is substituted into a path or a version, so the quote style changes what the build does, not just how it looks.',
     },
     {
      'q': 'When would you not use the Elvis operator?',
      'a': 'When zero or an empty value is meaningful. ?: fires on anything Groovy-false, so a numeric field holding 0 silently becomes the default. Use an explicit null check there, and keep ?: for configuration defaults where empty and absent really are the same.',
     },
     {
      'q': 'What counts as false in Groovy?',
      'a': 'null, empty string, empty collection or map, empty array, zero, an empty range, a non-matching matcher, and false. Everything else is true. It buys the if (list) idiom and it hides the if (count) bug when 0 is a valid count.',
     },
     {
      'q': 'Trait or interface for shared behaviour?',
      'a': 'A trait when you are mixing in implementation and state across unrelated classes, since it can carry fields and methods. An interface at an API boundary, because a trait with state is an implementation detail and consumers become hard to mock. Class methods beat traits, and between two traits the last listed wins.',
     },
     {
      'q': 'How do you run user-supplied Groovy safely?',
      'a': 'Treat it as arbitrary code: restrict it with SecureASTCustomizer, whitelisting imports and blacklisting System, Runtime and File, or run it in a separate process with no filesystem or network. Parse once and cache the Script, bind fresh variables per invocation, and never put a credential in the binding.',
     },
    ],
    'practice': [
     {
      'task': 'Write a Gradle task that reads a CSV of versions and writes a properties file, then make it statically compiled and test it in buildSrc.',
      'good': 'A task that runs with ./gradlew, the logic in a @CompileStatic class with a unit test, and a note on why the task body is thin. A good answer shows the build time before and after moving the logic out of build.gradle.',
     },
     {
      'task': 'Write a Jenkins declarative pipeline with three parallel stages and a shared library step, and prove it survives a controller restart.',
      'good': 'A parallel map of closures, no closure held across a step, the reusable part in vars/, and a build restarted mid flight that resumes. A good answer names the serialization error it avoided and why the naive version fails.',
     },
     {
      'task': 'Take a Spock test that only asserts interactions and rewrite it to assert the outcome, then break the code to prove the test fails.',
      'good': 'The rewritten test with a real subject and a stub collaborator, one interaction assertion kept for a genuine side effect, and the deliberate break that turns it red. A good answer explains which failure the original test could never have caught.',
     },
    ],
    'next': [
     ('Groovy documentation, the language', 'https://groovy-lang.org/documentation.html'),
     ('Groovy semantics, optional typing and static compilation', 'https://groovy-lang.org/semantics.html'),
     ('Spock framework documentation', 'https://spockframework.org/spock/docs/2.4/index.html'),
     ('Jenkins pipeline syntax reference', 'https://www.jenkins.io/doc/book/pipeline/syntax/'),
    ],
}
