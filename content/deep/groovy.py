# -*- coding: utf-8 -*-
"""Deep page: Groovy."""

from diagrams import chain, steps

PAGE = {
 "title": "Groovy",
 "standfirst": "Most people meet Groovy twice without noticing: once in a Gradle build file and once in a Jenkins pipeline. It is a JVM language that removes the ceremony from Java, and the same flexibility that makes those files readable is what makes a Groovy bug hard to find.",
 "what": {
  "plain": "Groovy is a language for the JVM that compiles to bytecode and interoperates with Java in both directions. It is dynamic by default, with optional type checking and static compilation, and it adds closures, builders, property access, string interpolation and a large standard library of collection methods. A .groovy file can be a script that runs as is, or a class like any other. Gradle and Jenkins both use it as their configuration and scripting language, which is where most developers actually use it.",
  "picture": "A build pipeline is a Jenkinsfile with twelve stages. A stage that retries a deployment stores a closure in a global variable so it can call it later, and the build fails with java.io.NotSerializableException on the third retry, in a pipeline that has worked for months. The fix is a @NonCPS method or a restructure, and the lesson is that Jenkins runs Groovy under rules the language does not tell you about.",
  "aside": "Groovy's selling point is that code reads like what it does: users.findAll { it.active }.collect { it.email }. The cost is that a typo becomes a runtime MissingMethodException instead of a compile error, unless you turn the compiler's checks on.",
 },
 "why": {
  "problem": "If you touch a JVM project built with Gradle, or any CI system built on Jenkins, you are reading and writing Groovy whether the job title says so or not. Being able to read a build file, add a task, write a pipeline stage, and explain why the pipeline failed on serialization is a practical skill that shows up in every DevOps interview.",
  "before": "Gradle chose Groovy in 2007 because a build file needs a real language with a short syntax, and Maven's XML could not express a conditional step without a plugin. Jenkins chose it for pipelines for the same reason. That decision is why a build script can contain a loop, and why a pipeline can contain a bug.",
  "aside": "The trade: you get expressive build and pipeline code with no compilation step, and you take on a language where many mistakes surface at run time, on the build server, in front of the team.",
 },
 "concepts": [
  {"name": "What Groovy is: a JVM language with optional types",
   "body": "Groovy compiles to the same bytecode Java does and runs on the same JVM, so a Groovy class can extend a Java class, implement a Java interface, and be called from Java without a wrapper. A .groovy file with statements at the top level is a script: the compiler wraps it in a class that extends groovy.lang.Script, generates a main method, and runs the statements. Types are optional. def declares a variable with no type, and the runtime dispatches on the actual value. That is what makes the syntax short: no getters and setters, no semicolons required, properties generated from fields, and a GString for interpolation. It also means a misspelled method is a MissingMethodException at run time rather than a compile error, which is the single most important thing to know before you write a thousand lines of it. The escape hatch is real and cheap: @CompileStatic turns on static compilation for a class or a method, and @TypeChecked does the checking without changing the generated code.",
   "code": r"""// a script: no class, no main, runs as is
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
//   Order.totl() is applicable for argument types: () values: []""",
   "lang": "groovy"},
  {"name": "Closures and the collection methods you will use daily",
   "body": "A closure is a block of code you can pass around: { it -> it * 2 } is a function with one parameter named it by default. Closures capture their surroundings, have a delegate you can change, and can be called like a method. They are the reason Groovy code is short, because the standard library is built around them: each for side effects, collect for a transform, findAll for a filter, find for the first match, inject for a fold, groupBy for a map of lists, sum, max, unique, and sort with a comparator closure. Every one of those returns a new collection rather than mutating the old one, which is what makes chains readable. Two details matter in production. Laziness is not automatic: collect builds the whole list, so on a large collection you want the stream or findResult form rather than a chain that materialises three intermediate lists. And mutating a collection inside each throws ConcurrentModificationException, so removal goes through removeAll or retainAll with a closure.",
   "code": r"""def orders = [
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
println greet('asha')                         // hello asha""",
   "lang": "groovy"},
  {"name": "Gradle build scripts are Groovy, and that explains the syntax",
   "body": "A build.gradle file is a Groovy script with a delegate set to a Project, which is why implementation 'com.foo:bar:1.0' works with no dots or parentheses: it is a method call with one String argument, and Groovy makes the parentheses optional. Once you see that, the file stops being magic. plugins { id 'java' } is a method call with a closure whose delegate is a PluginContainer. tasks.register('hello') { doLast { println 'hi' } } registers a task and configures it with a closure that runs later. Dependencies go in configurations: implementation is on the compile and runtime classpath, compileOnly is not shipped, testImplementation only for tests. Two habits keep a build maintainable: put versions in one place, either gradle/libs.versions.toml or an ext block, and keep logic out of the build file by moving it into buildSrc or an included build, where it is compiled, typed and testable.",
   "code": r"""// build.gradle: every line here is a Groovy method call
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
# Could not find method implementation() for arguments ... on object of type DefaultDependencyHandler""",
   "lang": "groovy"},
  {"name": "Strings, GStrings, and the equality that surprises Java developers",
   "body": "A single quoted string is a java.lang.String. A double quoted string with a dollar in it is a groovy.lang.GString, which holds the pieces and a reference to the values, and is converted to a String when it needs to be. That difference is invisible until it is not. Groovy's == is not Java's ==: it calls equals, and it handles the GString to String comparison, so \"a${1}\" == 'a1' is true and reads naturally. But the object is still a GString, so its hashCode is not the String's hashCode, which means a GString used as a Map key or added to a Set cannot be found by the equivalent String. The lookup returns null, no error is raised, and the bug looks like missing data. The fix is to call toString() or use .intern() at the boundary where the value becomes an identity, or to use single quotes when you do not need interpolation. The other trap is the dollar in a shell command inside a GString: escape it with a backslash, or the pipeline tries to interpolate a variable that does not exist and fails with a MissingPropertyException.",
   "code": r"""def n = 3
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
// groovy.lang.MissingPropertyException: No such property: HOME for class: groovy.lang.Binding""",
   "lang": "groovy"},
  {"name": "Optional typing: def, @TypeChecked, @CompileStatic",
   "body": "By default Groovy resolves method calls at run time, through the metaclass, which is what makes metaprogramming and builder syntax possible and what makes a typo a runtime failure. Two annotations change that per class or per method. @TypeChecked asks the compiler to check types and report errors at build time while still generating dynamic calls, so you get the errors without the performance change. @CompileStatic goes further and generates the same direct calls javac would, which is roughly the performance of Java and, importantly, disables metaprogramming for that class: an ExpandoMetaClass addition will not be seen. The practical pattern in a mixed codebase is to leave scripts and build files dynamic, because they depend on the DSL, and to put @CompileStatic on service and domain classes, where you want the compiler to catch mistakes and the hot loops to be fast. A four times difference in a loop over a hundred thousand rows is not unusual when you move from dynamic dispatch to static.",
   "code": r"""@Grab('org.codehaus.groovy:groovy-json:4.0.21')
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
new Pricing().metaClass.discount = { BigDecimal b -> b * 0.9 }""",
   "lang": "groovy"},
  {"name": "Testing with Spock: given, when, then, and where",
   "body": "Spock is a testing framework written in Groovy that runs on JUnit and reads like a specification. A test is a feature method with blocks: given sets up, when performs the action, then asserts, and where drives the same test over a table of inputs. Assertions are plain boolean expressions, with no assertThat wrapper, and a failure prints the value of every part of the expression, which is why a Spock failure tells you what was wrong instead of that something was. Mocks are first class: Mock() for a collaborator whose calls you assert, Stub() for one that only returns values, and an interaction written as 1 * service.charge(amount) inside then. Two habits make Spock tests worth having. Put the assertion in then rather than in a helper, because that is where the failure reporting is best. And use where blocks for input tables, so ten cases are one test with ten rows rather than ten methods nobody maintains.",
   "code": r"""class OrderServiceSpec extends Specification {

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
//        created""",
   "lang": "groovy"},
  {"name": "Jenkins pipelines are Groovy, with rules of their own",
   "body": "A Jenkinsfile is Groovy, but it runs inside Jenkins, under a transformation called CPS that makes the script resumable across restarts. That single fact explains the errors nobody expects. Values that cross a step must be serializable, so a closure stored in a global variable, an open stream, or a non serializable object fails with NotSerializableException in the middle of a build that used to work. Methods that must not be transformed are marked @NonCPS, which also means they cannot call pipeline steps. The sandbox blocks any method an administrator has not approved, which is why a pipeline that works locally fails on the server with Scripts not permitted. Declarative pipelines (pipeline { agent any; stages { ... } }) are stricter and safer than scripted ones, and most estates should use them, with the complicated parts in a shared library under vars/ and src/, which is compiled and testable. Anything that loops over a list and calls sh in a loop is also a design smell: it serialises work that could be parallel.",
   "code": r"""pipeline {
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
// Scripts not permitted to use method hudson.model.Run.getLog""",
   "lang": "groovy"},
  {"name": "Metaprogramming: adding methods at runtime",
   "body": "Groovy lets you add methods and properties to classes you do not own, at run time, through the metaclass. String.metaClass.shout = { -> toUpperCase() + '!' } makes shout available on every String in that JVM, which is useful in a test to fake a collaborator and dangerous in production because the change is global and invisible in any source file. ExpandoMetaClass handles per class changes, categories scope them to a block with use(Category) { }, and methodMissing and propertyMissing let an object answer calls it has no method for, which is how many DSLs and dynamic proxies work. The judgement is simple: metaprogramming is excellent for test doubles, DSL builders and adapters around a third party API, and terrible as a way to patch business logic, because the reader of the calling code has no way to find the implementation, the IDE cannot navigate to it, and @CompileStatic classes will not see it at all.",
   "code": r"""// add a method to every String in this JVM, for a test or a DSL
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
// MissingMethodException: No signature of method: java.lang.String.shout()""",
   "lang": "groovy"},
 ],
 "worked": [
  {"title": "The pipeline that failed on serialization after months",
   "problem": "A Jenkins pipeline has a retry wrapper that stores a closure in a script level variable so three stages can reuse it. It has worked since the pipeline was written. After a Jenkins upgrade it fails on the third retry with java.io.NotSerializableException, and the failing line is nowhere near the variable.",
   "steps": [
    {"text": "Read the stack trace to the end. The class it names is the thing that was being serialized, not the thing that failed.",
     "code": r"""java.io.NotSerializableException: groovy.lang.Closure
  at org.jboss.marshalling.river.RiverMarshaller.doWriteObject
  ...
  at com.cloudbees.groovy.cps.CpsFlowExecution""",
     "lang": "bash"},
    {"text": "Find where the closure crosses a step. Any variable that survives a sh or a checkpoint must be serializable.",
     "code": r"""// the cause: a closure held in a global, then a step that forces a savepoint
def deployStep = { env -> sh "deploy ${env}" }   // Closure, not serializable
node {
    retry(3) { deployStep('staging') }            // CPS persists state here
}""",
     "lang": "groovy"},
    {"text": "Move the logic into a @NonCPS method or a shared library step, so nothing non serializable lives across a step.",
     "code": r"""@NonCPS
String imageTag(String commit) { commit.take(7) }

node {
    def tag = imageTag(env.GIT_COMMIT)      // a String, safe to persist
    retry(3) { sh "docker push registry/app:${tag}" }
}""",
     "lang": "groovy"},
    {"text": "Move the reusable part into vars/ in a shared library, where it is a real class you can unit test.",
     "code": r"""// vars/deploy.groovy
def call(String env, String tag) {
    sh "deploy --env ${env} --tag ${tag}"
}
// Jenkinsfile: deploy('staging', tag)""",
     "lang": "groovy"},
    {"text": "Prove it: run the pipeline with a forced restart mid build, which is what CPS is for.",
     "code": r"""// before: NotSerializableException on retry 3, ~4% of builds
// after:  200 builds, 2 restarts mid pipeline, 0 serialization failures""",
     "lang": "bash"}],
   "final": "A serialization error traced to a closure held across a step, the logic moved somewhere serializable, and the fix proved by restarting a build mid flight."},
  {"title": "The map lookup that returned null for a key that existed",
   "problem": "A Groovy service builds a map keyed by a computed string, then looks values up by a String that comes from a request. About a third of lookups return null. Printing the keys shows the value is there, with what looks like the same text.",
   "steps": [
    {"text": "Print the class of the key and the class of the lookup, not the text.",
     "code": r"""def key = "user:${id}"          // GString
println key.getClass()          // class org.codehaus.groovy.runtime.GStringImpl
println 'user:7'.getClass()     // class java.lang.String""",
     "lang": "groovy"},
    {"text": "Show the failure in three lines, which makes the fix obvious to a reviewer.",
     "code": r"""def m = [(key): 'found']
assert m['user:7'] == null      // different hashCode
assert m[key.toString()] == 'found'""",
     "lang": "groovy"},
    {"text": "Normalise at the boundary: the map key is a String, always.",
     "code": r"""def cache = [:]
cache.put("user:${id}".toString(), user)      // explicit
// or use a typed key class, which @CompileStatic will also check
record CacheKey(String kind, long id) {}""",
     "lang": "groovy"},
    {"text": "Find the other places the same pattern exists, because it is never only one.",
     "code": r"""grep -rn '\[\s*"[^"]*\$' src/ | grep -v toString""",
     "lang": "bash"},
    {"text": "Add the test that pins the behaviour, using a GString as the key on purpose.",
     "code": r"""def "GString and String keys are different"() {
    given: def g = "user:${7}"
    expect: [(g): 1]['user:7'] == null
    and:    [(g.toString()): 1]['user:7'] == 1
}""",
     "lang": "groovy"}],
   "final": "A GString key found by printing the class rather than the text, the boundary made explicit, and a test that documents why."},
  {"title": "The Gradle build that got four times slower",
   "problem": "A build script processes a 200,000 line generated source file with a Groovy loop to rewrite package names. It took 20 seconds. After a Groovy upgrade it takes 80, and the team starts blaming the machine.",
   "steps": [
    {"text": "Measure the task alone with the Gradle profiler output, so the number is attributable.",
     "code": r"""./gradlew --profile rewriteSources
# Task :rewriteSources  78.4s   (was 19.8s)
# open build/reports/profile/profile-*.html""",
     "lang": "bash"},
    {"text": "Look for dynamic dispatch in the hot path, which is what changed when the Groovy version moved.",
     "code": r"""lines.each { line ->
    line.replaceAll('com\\.old', 'com.new')   // dynamic call per line, per iteration
}""",
     "lang": "groovy"},
    {"text": "Make the task statically compiled, which turns those calls into direct ones.",
     "code": r"""@CompileStatic
String rewrite(String text) {
    text.replaceAll('com\\.old', 'com.new')
}
// and compile the regex once, outside the loop
static final java.util.regex.Pattern OLD = ~/com\.old/""",
     "lang": "groovy"},
    {"text": "Move the logic out of build.gradle into buildSrc, where it is compiled once and can be tested.",
     "code": r"""buildSrc/src/main/groovy/RewriteSources.groovy
// build.gradle: tasks.register('rewriteSources', RewriteSources)""",
     "lang": "groovy"},
    {"text": "Verify with the same profiler run and a correctness check on the output.",
     "code": r"""// before: 78.4s | after: 16.2s
// diff -r build/generated build/generated.expected   -> no differences""",
     "lang": "bash"}],
   "final": "A slow task measured, the dynamic calls removed, and the logic moved where it is compiled once and testable."},
  {"title": "The Spock test that passed without testing anything",
   "problem": "A test suite is green and a production bug ships anyway. The failing case was covered by a test that mocks the class under test, asserts an interaction on the mock, and never checks the result. Nobody notices because green means done.",
   "steps": [
    {"text": "Read the test as a specification: what would have to change for it to fail?",
     "code": r"""def "creates an order"() {
    given: def repo = Mock(OrderRepository)
    when:  new OrderService(repo).create(items)
    then:  1 * repo.save(_)          // asserts a call, not the outcome
}""",
     "lang": "groovy"},
    {"text": "Replace the mock of the subject with a real instance and a stub for the collaborator.",
     "code": r"""def "creates an order with the right total"() {
    given: def repo = Stub(OrderRepository)
    and:   def service = new OrderService(repo)
    when:  def order = service.create([item(10.0G), item(5.5G)])
    then:  order.total == 15.5G
    and:   order.status == 'created'
}""",
     "lang": "groovy"},
    {"text": "Keep one interaction test, for the thing that is genuinely a side effect.",
     "code": r"""then: 1 * repo.save({ it.total == 15.5G })""",
     "lang": "groovy"},
    {"text": "Prove the test can fail: break the code on purpose and watch it go red.",
     "code": r"""// change 15.5G to 15.0G in the service
// before: suite still green
// after:  "creates an order with the right total" fails with
//         order.total == 15.5G
//                |      |
//                15.0   false""",
     "lang": "groovy"},
    {"text": "Add the rule to review: a test that only asserts interactions must name the side effect it protects.",
     "code": r"""// allowed: 1 * mailer.send({ it.to == customer.email })
// rejected: 1 * repo.save(_)  with no assertion on the argument""",
     "lang": "groovy"}],
   "final": "A green test that proved nothing replaced by one that asserts the outcome, and the suite shown to fail when the code is wrong."},
 ],
 "mistakes": [
  {"title": "Using a GString as a map key or a set element",
   "wrong": r"""def cache = [:]
cache["user:${id}"] = user
cache['user:7']                    // null""",
   "right": r"""cache["user:${id}".toString()] = user
cache['user:7']                    // found""",
   "why": "A double quoted string with interpolation is a GString, not a String, and its hashCode is not the String's, so a lookup with the equivalent String misses and returns null with no error. Groovy's == hides the difference, which is why the bug survives code review. You find it as data that is present but unreadable, or as a cache that never hits. Convert with toString() at the point where the value becomes an identity, or use a typed key class, and write one test with a GString key so the behaviour is documented."},
  {"title": "Writing a whole codebase with def and no type checking",
   "wrong": r"""def total(orders) {
    orders.collect { it.totl }.sum()     // typo, found in production
}""",
   "right": r"""@CompileStatic
BigDecimal total(List<Order> orders) {
    orders.collect { it.total }.sum()
}""",
   "why": "Dynamic dispatch turns every misspelled method and wrong argument into a runtime MissingMethodException on the code path that uses it, so a typo in an error branch ships and fails months later. It is also slower, because every call goes through the metaclass. You find it as a stack trace naming a method that does not exist in any file. Put @CompileStatic on services and domain classes, leave scripts and build files dynamic because they need the DSL, and let the compiler catch the class of bug you cannot test for."},
  {"title": "Holding a closure or an open resource across a Jenkins step",
   "wrong": r"""def work = { sh 'make' }
node { retry(3) { work() } }""",
   "right": r"""@NonCPS
String tag(String commit) { commit.take(7) }
node { retry(3) { sh 'make' } }""",
   "why": "Jenkins serialises the pipeline state around every step so a build can resume after a restart, and anything that is not serializable in scope breaks it. A closure, a stream, or a connection produces NotSerializableException in a build that has run for months, usually after an upgrade changes when the savepoint happens. You find it as a failure on the second or third retry, never the first. Keep only strings and primitives across steps, move logic into @NonCPS methods or shared library classes, and test by restarting a build mid flight."},
  {"title": "Loops that call sh in Jenkins instead of running in parallel",
   "wrong": r"""for (svc in ['api', 'web', 'worker']) {
    sh "docker build -t $svc ."          // three builds, one after another
}""",
   "right": r"""def builds = [:]
for (svc in ['api', 'web', 'worker']) {
    builds[svc] = { sh "docker build -t ${svc} ." }
}
parallel builds""",
   "why": "A sequential loop over independent work turns a five minute build into fifteen, and because it is inside a Groovy loop it also serialises the pipeline state more often, which is where serialization errors appear. The cost grows with the number of services, so the pipeline that was fine with three is unusable at twelve. You find it as build times that scale with service count while the machines are idle. Build a map of closures and hand it to parallel, keep the fan-out bounded with a shared library step if the agents are limited, and keep the per branch logic in a step."},
  {"title": "Assuming the Groovy version is whatever your machine has",
   "wrong": r"""// build.gradle with no wrapper, and a Jenkins agent with Groovy 2.5
tasks.register('report') { doLast { println new groovy.json.JsonSlurper().parseText(body) } }""",
   "right": r"""# gradle/wrapper/gradle-wrapper.properties pins Gradle, which pins Groovy
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10-bin.zip""",
   "why": "Groovy 2.5, 3 and 4 differ in ways that break real code: the parser, the behaviour of some operators, and which Java versions they support. A build script that runs locally on the IDE's Groovy fails on the CI agent's, or worse, behaves differently. You find it as a task that passes locally and fails in CI with a parse error or a different result. Pin the wrapper, commit gradle-wrapper.properties, run the wrapper everywhere including CI, and for Jenkins use the Groovy version bundled with the plugin rather than installing one."},
 ],
 "interview": [
  {"q": "What is Groovy, and why does it exist on the JVM?",
   "a": "Groovy is a JVM language that compiles to bytecode and interoperates with Java in both directions. It exists because Java is verbose for scripting and for configuration: closures, optional typing, property access and builders let a build file or a pipeline express logic in a fraction of the lines, while still running on the JVM with access to every Java library."},
  {"q": "How does a Groovy script run without a main method?",
   "a": "The compiler wraps top level statements in a generated class that extends groovy.lang.Script and gives it a main method, so a .groovy file with statements is a class with a run method. That is why a script can declare methods, use variables at top level, and be run with groovy file.groovy or compiled with groovyc like any other source."},
  {"q": "What is the difference between == in Java and in Groovy?",
   "a": "Java's == compares references for objects; Groovy's == calls equals and handles the GString to String case, so it compares content. That is convenient and it hides a real difference: a GString and an equal String are still different objects with different hash codes, so a GString used as a map key cannot be found with the equivalent String. Identity in Groovy is .is()."},
  {"q": "Why does a GString key break a map lookup?",
   "a": "Because the map hashes the key object, and a GString's hashCode is not the String's even when the text matches. The put and the get land in different buckets, so get returns null with no exception. Convert to a String at the boundary with toString(), or use a typed key, and add a test that puts with a GString and reads with a String so nobody reintroduces it."},
  {"q": "What does @CompileStatic change, and what does it cost?",
   "a": "It makes the compiler generate direct calls instead of going through the metaclass, which gives roughly Java performance and moves type errors from run time to build time. The cost is that metaprogramming stops working for that class: methods added through the metaclass are invisible, and some dynamic idioms do not compile. So it belongs on services and hot loops, not on build files or DSLs."},
  {"q": "Why do Jenkins pipelines fail with NotSerializableException?",
   "a": "Jenkins runs the pipeline under CPS so it can survive a controller restart, and it serialises the script state around steps. Anything in scope that is not serializable, a closure, a stream, a connection, breaks the save and the build fails, often on a retry rather than the first attempt. Keep only serializable values across steps and move logic into @NonCPS methods or shared library classes."},
  {"q": "How does a Gradle build script actually work?",
   "a": "It is a Groovy script whose delegate is a Project, so implementation 'group:artifact:version' is a method call with the parentheses omitted, and plugins { } is a method taking a closure whose delegate is the plugin container. Understanding that turns the file from magic into code: you can loop, conditionally configure, and extract logic into buildSrc where it is compiled and testable."},
  {"q": "What makes a Spock test better than a JUnit one?",
   "a": "The blocks: given, when, then and where read as a specification, assertions are plain expressions with no wrapper, and a failure prints the value of every part of the expression. Mocks are built in with interaction syntax, and where tables turn ten cases into one test with ten rows. The discipline it encourages, asserting outcomes rather than interactions, is the real benefit."},
  {"q": "When would you use metaprogramming, and when not?",
   "a": "For test doubles, DSL builders and adapters around a third party API, because it keeps the calling code clean and the change is scoped. Not for business logic, because the implementation is invisible to the reader, the IDE cannot navigate to it, and any @CompileStatic class will not see it, so the behaviour depends on which class the call comes from."},
  {"q": "Design a shared library for a Jenkins estate with 200 pipelines.",
   "a": "A repository with vars/ for the steps pipelines call, src/ for the real Groovy classes, and a test suite that runs the classes with Spock outside Jenkins. Steps take explicit parameters and return strings, never closures, so nothing non serializable crosses a step. Everything is versioned and pipelines pin a tag rather than a branch, so a change to the library does not silently change 200 pipelines. Anything that loops over services uses parallel with a bounded fan-out, and the library has one place that knows the registry and the credential ids."},
 ],
 "practice": [
  {"task": "Write a Gradle task that reads a CSV of versions and writes a properties file, then make it statically compiled and test it in buildSrc.",
   "good": "A task that runs with ./gradlew, the logic in a @CompileStatic class with a unit test, and a note on why the task body is thin. A good answer shows the build time before and after moving the logic out of build.gradle."},
  {"task": "Write a Jenkins declarative pipeline with three parallel stages and a shared library step, and prove it survives a controller restart.",
   "good": "A parallel map of closures, no closure held across a step, the reusable part in vars/, and a build restarted mid flight that resumes. A good answer names the serialization error it avoided and why the naive version fails."},
  {"task": "Take a Spock test that only asserts interactions and rewrite it to assert the outcome, then break the code to prove the test fails.",
   "good": "The rewritten test with a real subject and a stub collaborator, one interaction assertion kept for a genuine side effect, and the deliberate break that turns it red. A good answer explains which failure the original test could never have caught."},
 ],
 "next": [
  ("Groovy documentation, the language", "https://groovy-lang.org/documentation.html"),
  ("Groovy semantics, optional typing and static compilation", "https://groovy-lang.org/semantics.html"),
  ("Spock framework documentation", "https://spockframework.org/spock/docs/2.4/index.html"),
  ("Jenkins pipeline syntax reference", "https://www.jenkins.io/doc/book/pipeline/syntax/"),
 ],
}

COMPANY = [
 {
  "title": "A bank's Jenkins estate running 400 Groovy pipelines",
  "context": "A bank builds and deploys 400 services from one Jenkins controller with 60 agents. Every pipeline is a Jenkinsfile in the service repo, most of them declarative, and the complicated parts live in a shared library versioned in git. The controller is not allowed to run work, credentials come from the credential store, and every deploy needs an approval step. This is the most common place Groovy is used at scale, and its failures are all about the pipeline runtime rather than the language.",
  "flow": [
   {"step": "The Jenkinsfile is declarative, with the logic pushed into the shared library",
    "code": r"""@Library('platform-ci@v3') _
pipeline {
    agent { label 'linux && docker' }
    stages {
        stage('Build') { steps { gradlew 'clean build' } }
        stage('Deploy') { when { branch 'main' } steps { deployStep(env: 'prod', approval: true) } }
    }
}"""},
   {"step": "The shared library holds compiled classes and thin steps",
    "code": r"""// vars/gradlew.groovy
def call(String args) { sh "./gradlew ${args} --no-daemon" }

// src/com/bank/ci/Image.groovy
@CompileStatic
class Image { static String tag(String sha) { "registry/${sha.take(7)}" } }"""},
   {"step": "Parallel fan-out for independent services, with a bound",
    "code": r"""def jobs = services.collectEntries { s -> [ (s): { buildService(s) } ] }
parallel jobs"""},
   {"step": "Nothing non serializable crosses a step, which is enforced in review",
    "code": r"""// allowed: String, int, List<String>
// rejected: closures, streams, File handles, custom objects without Serializable"""},
   {"step": "The library is tested outside Jenkins with Spock, so a change is not a production experiment",
    "code": r"""./gradlew test    # Spock specs over src/, no Jenkins required"""},
  ],
  "failures": [
   {"what": "Random builds fail with NotSerializableException after a controller upgrade, on retries rather than first attempts",
    "why": "A step kept a closure in a script level variable so three stages could reuse it, and the new controller version serialises state at a different point, so the closure was in scope when the savepoint happened.",
    "fix": "Nothing but strings, numbers and lists across a step, the logic moved into @NonCPS methods or library classes, and a pipeline that is restarted mid build as part of the library's own tests."},
   {"what": "A pipeline that passes on the developer's Jenkins fails on the shared controller with Scripts not permitted",
    "why": "The controller runs pipelines in a sandbox that only allows an approved list of methods, and the pipeline called something outside it. On a personal instance the sandbox is often looser or the method was already approved by someone else.",
    "fix": "Prefer declarative steps and the shared library, where the code runs outside the sandbox, and treat any sandbox approval as a change that needs review rather than a click."},
   {"what": "The controller slows down every week and builds queue for hours",
    "why": "Pipelines ran heavy work on the controller, and several stored large build outputs in script variables, so the controller's memory grew with build history and the queue backed up behind one busy executor.",
    "fix": "Build on agents only, keep the controller for scheduling, cap the build history, and move anything that needs more than a few seconds into a step on an agent."},
  ],
  "question": "A build fails only on retries, with an exception that names a class nobody wrote. What is the pipeline runtime doing at that moment, and how would you design a pipeline so it cannot happen?",
 },
 {
  "title": "A Gradle monorepo build for a platform team",
  "context": "A team maintains 30 Gradle modules in one repository: a few services, a shared library, and a build logic module in buildSrc. Builds run on CI on every pull request, the build cache is remote, and the whole build used to take 14 minutes. Groovy is the language of every build.gradle in the repo and of the plugins the team wrote themselves.",
  "flow": [
   {"step": "Versions in one place, so a dependency bump is one line",
    "code": r"""// gradle/libs.versions.toml
[versions]
guava = "33.2.1-jre"
[libraries]
guava = { module = "com.google.guava:guava", version.ref = "guava" }"""},
   {"step": "Build logic in buildSrc, written in Groovy with @CompileStatic",
    "code": r"""@CompileStatic
class VersionTask extends DefaultTask {
    @TaskAction void run() { println project.version }
}"""},
   {"step": "Configuration cache and build cache on, which is what removes the repeated work",
    "code": r"""org.gradle.caching=true
org.gradle.configuration-cache=true
org.gradle.parallel=true"""},
   {"step": "Only build what changed, using the task graph rather than a script that guesses",
    "code": r"""./gradlew :services:api:build --build-cache
# with configuration cache: second run 2.1s instead of 11s"""},
   {"step": "Keep the build honest with a check that fails on a deprecated API",
    "code": r"""./gradlew build --warning-mode=fail"""},
  ],
  "failures": [
   {"what": "CI builds take 14 minutes even when one line changed in one module",
    "why": "Every module depended on the shared library, and the shared library's build script recomputed a version string by reading git at configuration time, which invalidated the configuration cache on every run and forced a full reconfigure.",
    "fix": "Move the git read into a task input that is declared properly, so the cache is reused when nothing changed, and split the shared library so a change does not invalidate every consumer."},
   {"what": "A build works locally and fails in CI with a different Groovy error on the same file",
    "why": "The wrapper was committed but CI called a system Gradle, so the Groovy version differed between the laptop and the agent, and a syntax that Groovy 4 accepts was rejected by Groovy 3.",
    "fix": "Run ./gradlew everywhere, including CI, pin the wrapper version in gradle-wrapper.properties, and treat a direct gradle call in a script as a bug."},
   {"what": "A custom plugin written in Groovy slows the build by two minutes and nobody can say where",
    "why": "The plugin did its work in the configuration phase rather than in a task action, so it ran on every build for every module, including modules that did not use its output, and it used dynamic Groovy in a loop over thousands of files.",
    "fix": "Do work in task actions with declared inputs and outputs so it is cacheable and skipped when up to date, and add @CompileStatic to the plugin's hot path."},
  ],
  "question": "A build takes 14 minutes and one line changed. Walk me through how you would find where the time goes, and what you would fix first, in the order you would fix it.",
 },
]

PROJECTS = [
 {"title": "A Jenkins shared library with tested steps",
  "brief": "A library with three steps, a compiled class behind them, and a Spock test suite that runs without Jenkins. Pipelines that use it must be serializable safe and pinned to a tag.",
  "time": "A weekend",
  "stack": "Groovy, Jenkins, Gradle, Spock, git tags",
  "steps": [
   {"text": "Layout the library the way Jenkins expects: vars for steps, src for classes.",
    "code": r"""vars/buildImage.groovy
src/com/example/ci/Image.groovy
test/groovy/com/example/ci/ImageSpec.groovy"""},
   {"text": "Keep the step thin: build a String, call a class, call sh once.",
    "code": r"""def call(Map cfg) {
    def tag = Image.tag(cfg.commit)
    sh "docker build -t ${cfg.registry}/app:${tag} ."
    return tag                       // a String, safe to persist
}"""},
   {"text": "Make the class statically compiled and pure, so it is testable without a Jenkins.",
    "code": r"""@CompileStatic
class Image { static String tag(String sha) { "app:${sha.take(7)}" } }"""},
   {"text": "Test the class with Spock, and run the suite in CI on every push.",
    "code": r"""def "tag is seven characters"() { expect: Image.tag('abcdef1234567') == 'app:abcdef1' }"""},
   {"text": "Version it with tags, and pin the tag in every Jenkinsfile.",
    "code": r"""@Library('platform-ci@v3') _"""}],
  "done": ["The class tests run with ./gradlew test and no Jenkins.",
           "No step returns or holds a closure.",
           "Every pipeline pins a tag, so a library change cannot silently alter 200 pipelines.",
           "A build restarted mid flight resumes without a serialization error."],
  "learn": "That a shared library is a small software project with a test suite, and the discipline that makes it safe is the same discipline as any library: pure classes, thin wrappers, pinned versions."},
 {"title": "A Gradle plugin written in Groovy",
  "brief": "A plugin that generates a build info file with the version, commit and build time, as a proper task with declared inputs and outputs, cacheable, and tested with Gradle TestKit.",
  "time": "A weekend",
  "stack": "Groovy, Gradle, java-gradle-plugin, TestKit",
  "steps": [
   {"text": "Start from the plugin project template Gradle itself generates.",
    "code": r"""gradle init --type java-gradle-plugin --dsl groovy"""},
   {"text": "Write the task with inputs and outputs declared, so Gradle can cache and skip it.",
    "code": r"""@CompileStatic
abstract class BuildInfoTask extends DefaultTask {
    @Input abstract Property<String> getVersion()
    @Input abstract Property<String> getCommit()
    @OutputFile abstract RegularFileProperty getOutputFile()
    @TaskAction void run() { outputFile.get().asFile.text = "version=${version.get()}\ncommit=${commit.get()}" }
}"""},
   {"text": "Register the task from the plugin, not from the build script.",
    "code": r"""class BuildInfoPlugin implements Plugin<Project> {
    void apply(Project p) {
        p.tasks.register('buildInfo', BuildInfoTask) { t ->
            t.version.set(p.provider { p.version.toString() })
            t.outputFile.set(p.layout.buildDirectory.file('build-info.properties'))
        }
    }
}"""},
   {"text": "Test it with TestKit, which runs a real build in a temporary project.",
    "code": r"""def result = GradleRunner.create().withProjectDir(dir).withArguments('buildInfo').build()
assert new File(dir, 'build/build-info.properties').text.contains('version=')"""},
   {"text": "Prove it is cacheable: run twice and check the task reports UP-TO-DATE.",
    "code": r"""# second run: > Task :buildInfo UP-TO-DATE"""}],
  "done": ["The task reports UP-TO-DATE on a second run with no changes.",
           "TestKit tests pass and cover the missing input case.",
           "The plugin applies to a fresh project with one line in plugins {}.",
           "The build works with --configuration-cache."],
  "learn": "That Gradle plugins are ordinary software with inputs, outputs and tests, and that declaring them is what turns a build from unpredictable into cacheable."},
 {"title": "A Spock suite that catches real bugs",
  "brief": "Take a small Groovy service with a repository and a mailer, and write a Spock suite with data tables, stubs and one interaction test, then prove each test can fail.",
  "time": "A weekend",
  "stack": "Groovy, Spock, Gradle",
  "steps": [
   {"text": "Start with a failing test for the behaviour, not the implementation.",
    "code": r"""def "rejects an order with no lines"() {
    when: new OrderService(repo, mailer).submit(new Order(lines: []))
    then: thrown(IllegalArgumentException)
}"""},
   {"text": "Add a data table for the boundary cases, in one test.",
    "code": r"""def "validates totals"() {
    when: service.submit(new Order(total: total, lines: [line]))
    then: thrown(IllegalArgumentException)
    where: total << [0G, -1G, null]
}"""},
   {"text": "Use a stub for values and a mock only where a side effect matters.",
    "code": r"""given: def repo = Stub(OrderRepository); def mailer = Mock(Mailer)
then: 1 * mailer.send({ it.to == 'a@b.com' })
and:  order.status == 'created'"""},
   {"text": "Break the code on purpose and record which tests go red.",
    "code": r"""// remove the total check -> "validates totals" fails
// remove the mail call -> the interaction test fails
// a test that never fails is not a test"""},
   {"text": "Run the suite with coverage on, and check the branch nobody tested.",
    "code": r"""./gradlew test jacocoTestReport
# uncovered: the retry branch in submit()"""}],
  "done": ["Every test has been seen to fail at least once.",
           "The data table covers the boundary values in one test, not three.",
           "Only genuine side effects use interaction assertions.",
           "Coverage shows the error branches, not just the happy path."],
  "learn": "That a test suite is only as good as the failures it can produce, and Spock's block structure makes it cheap to write the case that would have caught the bug."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "debugging", "practical",
 "debugging", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What Groovy is: a JVM language with optional types": {
  "svg": chain([
   {"t": ".groovy source", "s": "a script or a class, with or without types", "f": "fails here: a syntax Groovy 4 accepts is rejected by a Gradle that ships Groovy 3"},
   {"t": "Groovy compiler", "s": "parses, optionally type checks, generates bytecode", "f": "fails here: a typo survives because nothing asked the compiler to check it"},
   {"t": "Bytecode", "s": "classes that extend Script, or plain classes like Java", "f": "fails here: a class file version newer than the JVM on the build agent"},
   {"t": "JVM", "s": "loads and runs it beside Java classes with no bridge", "f": "fails here: a Java dependency version clash, the same as any JVM project"},
   {"t": "Runtime dispatch", "s": "method calls go through the metaclass unless statically compiled", "f": "fails here: MissingMethodException on a path no test reached"},
   {"t": "The result", "s": "a build, a pipeline, or a service response", "f": "fails here: a GString key that silently returns null instead of throwing"},
  ]),
  "caption": "From source to a running call, and where optional typing leaves the door open.",
  "steps": steps(
   (".groovy source", "holds a script with top level statements or a class with typed members", "text handed to the compiler", "a construct from a newer Groovy version parses on your machine and fails on an agent running an older one, which is why the wrapper matters"),
   ("Groovy compiler", "parses, applies AST transforms, and checks types only when asked", "bytecode, plus errors if @TypeChecked is on", "without an annotation a misspelled method compiles cleanly and fails at run time on the one branch nobody tested"),
   ("Bytecode", "is the same class file format Java produces, so the JVM cannot tell them apart", "classes ready to load", "a class file version newer than the JVM on the agent produces UnsupportedClassVersionError before anything runs"),
   ("JVM", "loads Groovy and Java classes in one process, sharing types and libraries", "a running application or build", "a conflicting Java library version behaves exactly as it would in a Java project, which is why dependency insight is still your tool"),
   ("Runtime dispatch", "resolves each call through the metaclass, which is what metaprogramming hooks into", "a method invocation, possibly to a method added at run time", "a call to a method that does not exist throws MissingMethodException at the moment it runs, not when the file is compiled"),
   ("The result", "is a build, a deployed pipeline, or a response", "whatever the caller sees", "a GString used as an identity returns null from a map with no exception, which is the quietest failure in the language"),
  ),
 },
 "Jenkins pipelines are Groovy, with rules of their own": {
  "svg": chain([
   {"t": "Jenkinsfile", "s": "declarative or scripted Groovy, stored with the code", "f": "fails here: a sandbox rejection for a method nobody approved"},
   {"t": "CPS transform", "s": "rewrites the script so it can pause and resume", "f": "fails here: a closure or stream in scope cannot be serialized"},
   {"t": "Steps", "s": "sh, docker, checkout, each a call into the controller", "f": "fails here: a step inside a @NonCPS method is not allowed"},
   {"t": "Agents", "s": "run the actual work in a workspace", "f": "fails here: work runs on the controller and slows every build"},
   {"t": "Restart", "s": "the controller resumes a pipeline from the last savepoint", "f": "fails here: a variable that changed between savepoints is lost or duplicated"},
   {"t": "Result", "s": "a build status, artifacts and a deploy", "f": "fails here: a failure on retry 3 that passes on a rerun, which hides the bug"},
  ]),
  "caption": "Six stages of a pipeline execution, and the rule each one enforces.",
  "steps": steps(
   ("Jenkinsfile", "declares the pipeline, in the repo, next to the code it builds", "a script the controller compiles", "a method outside the sandbox is rejected at run time with Scripts not permitted, which a personal Jenkins may never show you"),
   ("CPS transform", "rewrites the script so execution can be suspended at a step and resumed after a restart", "a state machine the controller can serialise", "anything non serializable in scope at a savepoint throws NotSerializableException, usually on a retry rather than the first run"),
   ("Steps", "call back into the controller to run a command, allocate an agent or archive output", "side effects on an agent, and state on the controller", "a step called from inside @NonCPS fails, because the annotation turns off the transformation the step needs"),
   ("Agents", "provide the workspace, the tools and the isolation for the build", "build output and a workspace on the agent", "work on the controller consumes its executors and memory, and every pipeline queues behind it"),
   ("Restart", "resumes from the last savepoint, which is why pipelines survive a controller upgrade", "a resumed execution with the serialised variables", "a variable mutated between two savepoints can come back with a value you did not expect, which is why pipelines should be idempotent"),
   ("Result", "records success or failure, publishes artifacts, and triggers what comes next", "a build record", "a failure that only appears on retries is a serialization or idempotency bug, and rerunning until green hides it"),
  ),
 },
}}

VIDEOS = {
 "What Groovy is: a JVM language with optional types": {
  "id": "B98jc8hdu9g", "title": "Groovy Tutorial",
  "channel": "Derek Banas", "length": "1:07:23", "views": "312K",
  "why": "An hour covering the whole language in order, from strings and closures to classes and file IO, at 312K views the most watched Groovy overview. It is ten years old, and the syntax it teaches is still current.",
 },
 "Closures and the collection methods you will use daily": {
  "id": "ZrbJSby3j04", "title": "Groovy Beginner Tutorial 16 | Closures",
  "channel": "Automation Step by Step", "length": "14:04", "views": "30K",
  "why": "Fourteen minutes on closures with the delegate, the implicit it, and collect and findAll run live. Part of a numbered beginner series, so the surrounding episodes cover the rest of the syntax.",
 },
 "Gradle build scripts are Groovy, and that explains the syntax": {
  "id": "fHhf1xG0pIA", "title": "Introduction to Groovy and Gradle",
  "channel": "Dan Lew", "length": "34:37", "views": "34K",
  "why": "Half an hour that explains why a Gradle file looks the way it does: closures, delegates and the missing parentheses. It is eleven years old, so the Gradle version is dated, and the explanation of the syntax is not.",
 },
 "Strings, GStrings, and the equality that surprises Java developers": {
  "id": "xBX921KY5Aw", "title": "Groovy Beginner Tutorial 14 | Strings",
  "channel": "Automation Step by Step", "length": "22:45", "views": "26K",
  "why": "Twenty two minutes on single quotes, double quotes, interpolation and the GString type, which is the difference that causes the map key bug. It does not cover the hashCode consequence, which the diagram on this page does.",
 },
 "Optional typing: def, @TypeChecked, @CompileStatic": {
  "id": "lkI1dBclqzU", "title": "SE GEEK Episode 29: Groovy Performance, Compile Static and Static Type Checking",
  "channel": "Tucker Pelletier", "length": "8:29", "views": "1.2K",
  "why": "Eight minutes comparing dynamic dispatch with @CompileStatic and @TypeChecked, with the performance difference shown. A tiny channel at 1.2K views, and the only short video that treats the annotations as a design decision rather than a footnote.",
 },
 "Testing with Spock: given, when, then, and where": {
  "id": "aomDSzf-HoE", "title": "A Complete Overview of Spock And Groovy Programming Language",
  "channel": "Software Testing Help", "length": "7:25", "views": "13K",
  "why": "Seven minutes from a bare project to a Spock specification with blocks and a mock, which is the shortest complete introduction available. The conference talks on Spock are deeper and assume you already know the blocks.",
 },
 "Jenkins pipelines are Groovy, with rules of their own": {
  "id": "3g1DX_0VXyw", "title": "Jenkins Groovy Tutorial For Beginners | Jenkins Pipeline Tutorial | DevOps Training",
  "channel": "edureka!", "length": "16:25", "views": "114K",
  "why": "Sixteen minutes writing a pipeline in Groovy with the syntax explained, at 114K views the most watched introduction. It covers the syntax rather than the CPS rules, which is why this page pairs it with the serialization failure.",
 },
 "Metaprogramming: adding methods at runtime": {
  "id": "owahSzleoKc", "title": "How to dynamically add methods at runtime with Groovy",
  "channel": "Dan Vega", "length": "19:12", "views": "2.2K",
  "why": "Nineteen minutes on ExpandoMetaClass and methodMissing with working code, from a developer who uses it in real frameworks. 2.2K views, and the clearest explanation of when the metaclass is the right tool and when it is a trap.",
 },
}
