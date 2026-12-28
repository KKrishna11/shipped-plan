# -*- coding: utf-8 -*-
"""Deep page: Jenkins."""

from diagrams import chain, steps

PAGE = {
 "title": "Jenkins",
 "standfirst": "Jenkins is a scheduler with a plugin ecosystem and a web form: it decides what runs, where it runs, and what it keeps. Everything people complain about, the plugins, the maintenance, the XML, follows from that design. Everything people still rely on follows from it too.",
 "what": {
  "plain": "A Jenkins controller holds the job definitions, schedules builds, and hands work to agents. A job is a trigger plus a script: a cron, a webhook or a manual click, and a sequence of shell steps or a pipeline. Modern Jenkins is configured with a Jenkinsfile in the repository, which describes stages, steps, and what to do after each one. Agents are machines or containers with labels, and a build runs in a workspace on the agent that matches its label. Plugins add almost everything else: source control, credentials, notifications, cloud agents, and the pipeline syntax itself.",
  "picture": "A team of nine runs Jenkins on a single VM in the office. Twelve jobs, all configured by clicking, all with the build steps typed into a text box that nobody can review. The person who set it up leaves. Six months later a Java upgrade breaks the build, the fix is a shell command in a web form, and the only way to know what changed is to read the job's config history and guess. The pipeline was never the problem. The configuration living outside the repository was.",
  "aside": "The mental model that keeps Jenkins sane: the controller is a scheduler and a database, the agents do the work, and the Jenkinsfile is the only thing that should describe a build. Anything configured by clicking is a thing you will not be able to review or restore.",
 },
 "why": {
  "problem": "A build has to run somewhere on every commit, and it has to run the same way for everyone. That means a machine that is not a developer's laptop, a definition that lives with the code, a record of what ran, and a way to run it for a branch, a tag or a past commit. Jenkins is the tool that has been doing that longest, which is why it is everywhere in companies older than GitHub Actions, and why so many job descriptions still name it.",
  "before": "Before a CI server, the build was a script a developer ran before pushing, which meant it passed on their machine and failed in production. The first CI servers gave that script a home and a trigger. Jenkins inherited that role and added a plugin for every system it needed to talk to, which is both the reason it survived and the reason it accumulates a plugin problem every few years.",
  "aside": "In an interview, do not describe the UI. Describe the Jenkinsfile, the agent model, and what happens when a build needs a secret. The plugin question is really a question about how you keep a shared build system maintainable.",
 },
 "concepts": [
  {"name": "The controller, the agents, and a job that is really a script",
   "body": "The controller is a web application with a database of jobs, builds and configuration. It schedules work and serves the UI, and it should not run builds, because a build that eats the controller's memory takes the whole CI system down with it. Agents are the machines that execute: a VM, a container, a Kubernetes pod, or the controller itself in a small setup. A job is a trigger and a script, and the script is the product. Everything else, the history, the console log, the artefact archive, is the record of having run it. Understanding the split explains the two classic failures: a controller that runs builds and falls over under load, and a job whose real definition is a shell command in a text box that no one can find later.",
   "code": r'''// the smallest honest pipeline: it says where it runs and what it does
pipeline {
  agent { label 'linux && docker' }        // not the controller
  stages {
    stage('Build') {
      steps {
        sh 'make build'
      }
    }
  }
}''',
   "lang": "groovy"},
  {"name": "The Jenkinsfile: a pipeline that lives with the code",
   "body": "A Jenkinsfile in the repository turns the build definition into something reviewable, versioned and restorable. Declarative pipeline is the structured form: a pipeline block with agent, stages, and post, which Jenkins can validate before running and which reads the same in every project. Scripted pipeline is Groovy with the same steps available, more flexible and easier to make unreadable. The rule that keeps a Jenkinsfile maintainable is that it describes what to do, not how: the shell script lives in the repository where it can be run locally, and the Jenkinsfile calls it. A Jenkinsfile with forty lines of inline shell is a build that cannot be tested without a Jenkins.",
   "code": r'''pipeline {
  agent { label 'linux' }
  options { timeout(time: 20, unit: 'MINUTES'); timestamps() }
  stages {
    stage('Test') {
      steps { sh './scripts/test.sh' }      // the logic lives in the repo
    }
    stage('Package') {
      when { branch 'main' }
      steps { sh './scripts/package.sh' }
    }
  }
  post {
    always  { junit 'build/test-results/*.xml' }
    failure { mail to: 'team@example.com', subject: "Failed: ${env.JOB_NAME}" }
  }
}''',
   "lang": "groovy"},
  {"name": "Agents and labels: where the build actually runs",
   "body": "A label is how a pipeline asks for a kind of machine: linux, docker, windows, gpu, or a team's own. The agent that matches takes the build, and the build runs in a workspace on that agent's disk. Two decisions follow. Static agents are long lived, so they are fast and they accumulate state: a stale checkout, a cached dependency, a leaked process, a full disk. Ephemeral agents, a container per build, are clean every time and slower to start, and they remove a whole class of bug where the build passes because of something left on the machine. Most teams end up with ephemeral agents for builds and a small set of labelled machines for the things that need hardware.",
   "code": r'''// an ephemeral agent: a container per build, nothing left behind
pipeline {
  agent { docker { image 'node:20'; args '-v /tmp:/tmp' } }
  stages {
    stage('Test') { steps { sh 'npm ci && npm test' } }
  }
}

// or a Kubernetes pod template, which is the same idea at scale
// podTemplate(yaml: readFile('ci/pod.yaml')) { node(POD_LABEL) { ... } }''',
   "lang": "groovy"},
  {"name": "Stages, steps and post: the shape of a pipeline",
   "body": "Stages are the units the UI shows and the units that fail: build, test, package, deploy. Steps are what happens inside one. Post blocks are what run after, and they are where most pipelines are actually wrong, because the cleanup, the report and the notification are the parts that get skipped when something fails early. The other structural decisions are `when`, which keeps a stage from running on every branch, `parallel`, which is the only way a slow test suite becomes acceptable, and `failFast`, which decides whether one broken shard stops the rest. A pipeline that only reports on success is a pipeline where a failure looks like a silence.",
   "code": r'''pipeline {
  agent none
  stages {
    stage('Test') {
      parallel {
        stage('unit')  { agent { label 'linux' } steps { sh './scripts/test-unit.sh' } }
        stage('lint')  { agent { label 'linux' } steps { sh './scripts/lint.sh' } }
      }
    }
    stage('Deploy staging') {
      when { branch 'main' }
      steps { sh './scripts/deploy.sh staging' }
    }
  }
  post {
    always  { archiveArtifacts artifacts: 'build/libs/*.jar', allowEmptyArchive: true }
    failure { sh './scripts/notify.sh failed' }
    success { sh './scripts/notify.sh passed' }
  }
}''',
   "lang": "groovy"},
  {"name": "Credentials: the secret is not a variable",
   "body": "Jenkins has a credential store, and a pipeline asks for a credential by id and gets it bound into the build for the duration of a block. That is the right shape: the value is never in the repository, never in the console log, and not present in the environment of steps outside the block. The limits matter as much as the feature. Masking works by matching the exact secret in the log, so a secret that is transformed, split, base64 encoded or embedded in a URL is printed in full. Credentials bound as environment variables are inherited by every child process, which means a build step that runs someone else's script can read them. And a credential is visible to anything that can configure a job, which is why the permission model is part of the secret's security, not a separate topic.",
   "code": r'''pipeline {
  agent { label 'linux' }
  stages {
    stage('Publish') {
      steps {
        withCredentials([
          usernamePassword(credentialsId: 'registry-push',
                           usernameVariable: 'REG_USER',
                           passwordVariable: 'REG_PASS'),
          string(credentialsId: 'slack-token', variable: 'SLACK')
        ]) {
          // bound only inside this block, masked in the log
          sh 'echo "$REG_PASS" | docker login -u "$REG_USER" --password-stdin registry.example.com'
        }
        // here, REG_PASS does not exist
      }
    }
  }
}

// the trap: masking is a string match, so anything transformed leaks
// sh 'echo "$REG_PASS" | base64'          <- prints the secret, encoded
// sh 'curl "https://user:$REG_PASS@host"' <- the secret is now in the log line''',
   "lang": "groovy"},
  {"name": "Shared libraries: reuse without copy and paste",
   "body": "A shared library is a git repository of Groovy that pipelines can load. `vars/` holds global steps, one file per step with a call method, so a pipeline can call `buildAndPush()` as if it were a built in. `src/` holds ordinary Groovy classes for the logic behind the steps. Declarative pipelines load it with a library directive and can pin a version, which is the part that matters: an unpinned library means a change to a shared step silently alters every pipeline in the company. The reason to have one is consistency, a standard build with the team's conventions baked in. The reason they go wrong is that the library becomes a second codebase with no tests, no owner and no version discipline, and every pipeline inherits its bugs at once.",
   "code": r'''// vars/buildAndPush.groovy  (in the shared library repository)
def call(Map cfg = [:]) {
  def image = cfg.image ?: "${env.JOB_NAME.toLowerCase()}:${env.GIT_COMMIT.take(7)}"
  docker.withRegistry('https://registry.example.com', 'registry-push') {
    def img = docker.build(image)
    img.push()
    if (cfg.tagLatest) { img.push('latest') }
  }
}

// Jenkinsfile: pinned to a tag, so a library change is a deliberate upgrade
@Library('ci-shared@v3.2.0') _

pipeline {
  agent { label 'linux' }
  stages {
    stage('Build and push') { steps { buildAndPush(image: 'checkout-api', tagLatest: true) } }
  }
}''',
   "lang": "groovy"},
  {"name": "Executors, the queue, and why the controller becomes the bottleneck",
   "body": "Each agent has executors, and each executor runs one build at a time. A build waits in the queue until an agent with a matching label has a free executor, which is why the queue is the first place to look when everything is slow: it tells you whether you are short of capacity, short of a specific label, or waiting on a lock. The controller has its own fixed costs and they are easy to exceed: every build keeps a log, an artefact and a workspace reference, and a job configured to keep everything fills the disk in a year. Retention, artefact archiving and workspace cleanup are not housekeeping. They are the difference between a CI system that runs for five years and one that is rebuilt because nobody can free space safely.",
   "code": r'''// retention and cleanup, which is the setting nobody revisits
options {
  buildDiscarder(logRotator(numToKeepStr: '30', artifactNumToKeepStr: '5'))
  timeout(time: 30, unit: 'MINUTES')
}
post {
  always {
    cleanWs()          // the workspace is disk, and disk runs out
  }
}

// the queue, from the controller's own API
// curl -s http://jenkins:8080/queue/api/json | jq '.items[] | {task: .task.name, why: .why}'
// "Waiting for next available executor on linux-docker" is a capacity answer,
// not a mystery: either add executors or stop running builds on the controller''',
   "lang": "groovy"},
  {"name": "Jenkins against modern CI: what it still wins, and what it costs",
   "body": "Jenkins wins on three things that hosted CI does not do well. It runs anywhere, including a network with no outbound access, which is why banks and factories still use it. It can drive anything, because there is a plugin or a shell for every system, including the ones with no API. And it keeps the build inside your infrastructure, which some compliance regimes require. It costs a maintenance budget: plugin upgrades, a controller to patch, a backup and restore story, and a Groovy library that becomes production code. Hosted CI wins on the opposite trade: nothing to maintain, tight integration with the repository, and a YAML format that most developers can read. The honest comparison is not features. It is who owns the maintenance, and whether the requirements that made Jenkins necessary still apply.",
   "code": r'''// the migration question, as a checklist rather than an opinion
// 1. does anything need to run with no outbound network?      -> Jenkins stays
// 2. is there a plugin driving a system with no API?          -> check for a runner
// 3. how many hours a month does the controller take?         -> that is the cost
// 4. how many pipelines are configured by clicking, not code? -> the real backlog

// the part that usually blocks a migration: UI configured jobs
// curl -s http://jenkins:8080/api/json?tree=jobs[name,_class] | jq '.jobs[] | select(._class|test("FreeStyle"))' | wc -l''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The build that passed on one agent and failed on another",
   "problem": "A pipeline passes on the linux-1 agent and fails on linux-2 with a dependency error. Same commit, same Jenkinsfile. Rerunning on linux-1 passes again, so the team assumes the second agent is broken.",
   "steps": [
    {"text": "Compare the workspaces, because a long lived agent keeps whatever the last build left.",
     "code": r'''# on linux-1
ls node_modules | wc -l        # 1,204  (from a build three weeks ago)
# on linux-2
ls node_modules | wc -l        # 0''',
     "lang": "bash"},
    {"text": "Check whether the build installs from the lockfile or trusts what is there, which is the actual bug.",
     "code": r'''# the pipeline step
sh 'npm test'                  # uses node_modules if present, installs if not
# on linux-1 the stale tree happens to contain the package the test needs''',
     "lang": "groovy"},
    {"text": "Make the install explicit and deterministic, so the machine stops mattering.",
     "code": r'''sh 'npm ci --prefer-offline'   // from the lockfile, wipes node_modules first
sh 'npm test' ''',
     "lang": "groovy"},
    {"text": "Move the build to an ephemeral agent, which removes the whole class of difference.",
     "code": r'''pipeline {
  agent { docker { image 'node:20' } }   // fresh filesystem per build
  stages { stage('Test') { steps { sh 'npm ci && npm test' } } }
}''',
     "lang": "groovy"},
    {"text": "Add the workspace cleanup to the post block, for the jobs that still run on static agents.",
     "code": r'''post { always { cleanWs() } }''',
     "lang": "groovy"}],
   "final": "A stale node_modules tree found on one agent, an install made deterministic from the lockfile, and ephemeral agents so the machine is no longer part of the build."},
  {"title": "The token that ended up in a build log",
   "problem": "A pipeline publishes to a registry and posts to Slack. A month later someone greps the build logs and finds the registry password in plain text, in a build that succeeded and nobody looked at.",
   "steps": [
    {"text": "Find the line, which is usually a transformation of a masked variable.",
     "code": r'''# the step
sh 'echo "$REG_PASS" | base64'      # masking matches the raw value only
# the log shows the base64 string, and base64 is not encryption''',
     "lang": "groovy"},
    {"text": "Check the scope of the binding, because a credential bound as an environment variable is inherited by everything.",
     "code": r'''environment { REG_PASS = credentials('registry-push') }   // whole pipeline
// every step, including third party scripts, can read it''',
     "lang": "groovy"},
    {"text": "Bind it inside the block that needs it, and pass it on stdin rather than on a command line.",
     "code": r'''withCredentials([usernamePassword(credentialsId: 'registry-push',
        usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
  sh 'echo "$REG_PASS" | docker login -u "$REG_USER" --password-stdin registry.example.com'
}''',
     "lang": "groovy"},
    {"text": "Rotate the credential, because a leaked secret is a leaked secret.",
     "code": r'''# rotate in the registry, update the credential in Jenkins, then
# purge the old build logs that contain it
# (builds keep their console output until retention deletes the build)''',
     "lang": "bash"},
    {"text": "Add the check that catches the next one: grep the log for the secret in the post block, before anyone reads it.",
     "code": r'''post {
  always {
    sh 'if grep -qF "$REG_PASS" "$LOG"; then exit 1; fi'
  }
}''',
     "lang": "groovy"}],
   "final": "A base64 transformation that defeated masking, a credential rebound to the block that uses it, a rotation, and a check that fails the build if the secret appears in its own log."},
  {"title": "The queue that never drained",
   "problem": "Builds sit in the queue for forty minutes. The team adds agents and the queue gets worse. The controller's response time degrades until the UI times out, and the on call engineer cannot even read the queue.",
   "steps": [
    {"text": "Read the queue and its reasons, which name the constraint in plain text.",
     "code": r'''curl -s http://jenkins:8080/queue/api/json | jq -r '.items[] | .why'
# "Waiting for next available executor on linux-docker"   x 34
# "Waiting for next available executor"                   x 6''',
     "lang": "bash"},
    {"text": "Check where the executors actually are, because the controller running builds is the usual surprise.",
     "code": r'''curl -s http://jenkins:8080/computer/api/json | jq -r '.computer[] | "\(.displayName) \(.numExecutors) \(.offline)"'
# Built-In Node 4 false      <- builds running on the controller
# linux-docker-1 2 false
# linux-docker-2 2 false''',
     "lang": "bash"},
    {"text": "Move builds off the controller and give the label real capacity, which fixes the queue and the UI at once.",
     "code": r'''# set the built-in node to 0 executors
# and add ephemeral agents on the label the pipelines ask for''',
     "lang": "bash"},
    {"text": "Check that the pipelines ask for a label that exists, because a typo queues forever and looks like capacity.",
     "code": r'''// agent { label 'linux-docker' }  vs the node's label 'docker-linux'
// a mismatch queues forever with no error''',
     "lang": "groovy"},
    {"text": "Cap the parallelism at the job level, so one matrix build cannot take every executor.",
     "code": r'''options { disableConcurrentBuilds() }
// or a throttle concurrent builds category, shared across the jobs that compete''',
     "lang": "groovy"}],
   "final": "A queue whose reasons named the constraint, builds moved off the controller, a label typo fixed, and concurrency capped so one job cannot starve the rest."},
  {"title": "The controller that died on a Sunday",
   "problem": "Jenkins stops responding. The disk is full. Nobody knows what is safe to delete, so the outage lasts a day and the fix is a new VM with the old configuration restored by hand.",
   "steps": [
    {"text": "Find what filled the disk, which is almost always builds, workspaces or artefacts.",
     "code": r'''du -sh /var/jenkins_home/jobs/* | sort -h | tail -5
du -sh /var/jenkins_home/workspace/* 2>/dev/null | sort -h | tail -5
du -sh /var/jenkins_home/plugins''',
     "lang": "bash"},
    {"text": "Set retention per job, which is the setting that prevents the next outage.",
     "code": r'''options {
  buildDiscarder(logRotator(numToKeepStr: '30', artifactNumToKeepStr: '5'))
}''',
     "lang": "groovy"},
    {"text": "Clean workspaces after every build, and stop archiving artefacts nobody downloads.",
     "code": r'''post { always { cleanWs() } }
// archive only what a deploy actually consumes''',
     "lang": "groovy"},
    {"text": "Back up the configuration in a way you have restored once, which is the only definition of a backup.",
     "code": r'''# jobs, credentials (encrypted), plugins list, and the Jenkinsfile repos
# a thin backup: config.xml, jobs/*/config.xml, plugins.txt, credentials.xml
# restore test: rebuild a VM from the backup and run one pipeline end to end''',
     "lang": "bash"},
    {"text": "Put a disk check on the controller, because the failure mode is a slow degradation then a hard stop.",
     "code": r'''# alert at 80 percent, and again at 90
df -h /var/jenkins_home | awk 'NR==2 {print $5}' ''',
     "lang": "bash"}],
   "final": "A disk filled by builds and workspaces, retention and cleanup set per job, a restore that has been tested once, and an alert before the next hard stop."},
 ],
 "mistakes": [
  {"title": "Running builds on the controller",
   "wrong": r'''agent any      // in a default install, that includes the controller''',
   "right": r'''agent { label 'linux-docker' }   // and set the built-in node to 0 executors''',
   "why": "A build that runs on the controller competes with the web UI and the scheduler for the same memory and CPU, so a heavy build makes Jenkins unresponsive exactly when people are trying to see why it is slow. It also lets a build write into the controller's home directory, which is the one place a build should never touch. You find it as a controller with high load and no obvious cause, or as a workspace under the Jenkins home. Set the built-in node to zero executors and label the agents."},
  {"title": "Configuring jobs by clicking",
   "wrong": r'''# the build steps live in a text box in the job configuration''',
   "right": r'''# a Jenkinsfile in the repository, reviewed like code''',
   "why": "A UI-configured job cannot be reviewed, diffed, restored from git, or reproduced in a second environment. Its history is a config history page nobody reads, and when the person who set it up leaves, the build definition leaves with them. You find it as a job whose only documentation is its own console output, or as a restore that takes a day. Put the definition in a Jenkinsfile, and treat any remaining freestyle job as technical debt with a name."},
  {"title": "Binding credentials to the whole pipeline",
   "wrong": r'''environment { TOKEN = credentials('deploy-token') }''',
   "right": r'''withCredentials([string(credentialsId: 'deploy-token', variable: 'TOKEN')]) { ... }''',
   "why": "A credential in the pipeline environment is inherited by every step, including third party scripts and any child process, so the scope of the secret is the whole build rather than the one command that needs it. Masking also only matches the raw string, so a transformed value prints in full. You find it by grepping a build log for a known secret. Bind inside the smallest block, pass secrets on stdin rather than argv, and rotate anything that ever appeared in a log."},
  {"title": "Loading a shared library without a version",
   "wrong": r'''@Library('ci-shared') _''',
   "right": r'''@Library('ci-shared@v3.2.0') _''',
   "why": "An unpinned library means the next commit to the library changes every pipeline in the company at once, including the ones nobody is watching. A broken shared step becomes a global outage, and the failure appears in pipelines whose authors did not change anything. You find it as a wave of failures with no code change to explain them. Pin a tag or a branch you control, and upgrade deliberately, the same way you would upgrade a dependency."},
  {"title": "Keeping every build and every workspace forever",
   "wrong": r'''# defaults: keep all builds, keep all artefacts, never clean the workspace''',
   "right": r'''options { buildDiscarder(logRotator(numToKeepStr: '30')) }
post { always { cleanWs() } }''',
   "why": "Every build keeps a log, an artefact and a workspace reference, and every workspace is disk on an agent. A pipeline that runs a hundred times a day fills a volume in months, and the failure is a hard stop on a Sunday with nobody sure what is safe to delete. You find it as a disk graph with a straight line up. Set retention per job, clean workspaces, and archive only what a deploy actually consumes."},
 ],
 "interview": [
  {"q": "What are the parts of Jenkins and which one runs your build?",
   "a": "A controller and a set of agents. The controller holds the job definitions, schedules builds, and serves the UI and the API. The agents execute: they are machines, containers or pods with labels, and a build runs in a workspace on the agent whose label matches. The controller should have zero executors, because a build running on it competes with the scheduler for memory and can take the whole CI system down. Understanding the split answers most operational questions: a slow queue is an agent problem, an unresponsive UI is a controller problem, and a build that behaves differently on two machines is a workspace problem."},
  {"q": "Why does the Jenkinsfile matter more than the job configuration?",
   "a": "Because it is the only version of the build that can be reviewed, diffed, restored and reproduced. A job configured by clicking has a history page nobody reads and no way to run it in a second environment. A Jenkinsfile lives with the code it builds, so a change to the build is reviewed with the change that needed it, and reverting the commit reverts the build. The practical rule is that the Jenkinsfile describes what to do and the scripts live in the repository: a Jenkinsfile full of inline shell cannot be tested without a Jenkins."},
  {"q": "How do you decide between static and ephemeral agents?",
   "a": "Ephemeral by default, because a fresh container per build removes an entire class of bug: a stale dependency, a leftover file, a leaked process, a workspace that quietly makes the build pass. The cost is startup time and the need for a registry and a clean image. Static agents stay for the cases that need something a container cannot give cheaply: hardware, a licensed tool, a large cache, a network position. The trap with static agents is that they are only identical on the day they are created, so anything that depends on them being identical will fail eventually, usually on one machine and not the others."},
  {"q": "A pipeline needs a registry password and a Slack token. How do you handle them?",
   "a": "As credentials in the Jenkins store, bound with withCredentials inside the smallest block that needs them, never as pipeline-wide environment variables. The password goes to docker login on stdin rather than on the command line, so it does not appear in the process list or the log line. I treat masking as a safety net rather than a guarantee, because it matches the raw string and anything transformed prints in full. And I keep the credential's scope tight, which means the permission to configure a job is part of the secret's security: anyone who can edit a pipeline can print any credential it can reach."},
  {"q": "What is a shared library for, and what goes wrong with it?",
   "a": "It is a git repository of Groovy that pipelines load, with vars/ holding global steps and src/ holding the classes behind them. It exists so a company has one standard build rather than forty variations, and so a change to the standard is one change. What goes wrong is that it becomes production code with no tests, no owner and no version discipline: an unpinned library means a commit to it changes every pipeline at once, and a broken step is a global outage. Pin a version, test the library itself, and treat an upgrade as a deliberate change."},
  {"q": "Builds are queuing for forty minutes. Walk me through the diagnosis.",
   "a": "Read the queue's reasons first, because Jenkins writes the constraint in plain text: waiting for an executor on a label, waiting for a lock, waiting for an upstream job. Then look at where the executors are, which often reveals builds running on the controller. Then check that the label the pipeline asks for actually exists on an online agent, because a typo queues forever and looks exactly like a capacity problem. Only then add capacity, and if I do, I check that one matrix job is not taking every executor."},
  {"q": "How do you keep a Jenkins controller healthy for years?",
   "a": "Three things: retention, workspace cleanup, and a restore that has been tested. Every build keeps a log and artefacts, every workspace is disk, and a busy pipeline fills a volume in months. So buildDiscarder per job, cleanWs in post, and archive only what a deploy consumes. Then a backup of the configuration, credentials and plugin list, restored once on a fresh machine so I know it works. And a disk alert at eighty percent, because the failure mode is a slow degradation and then a hard stop."},
  {"q": "How do you make a pipeline fast without making it fragile?",
   "a": "Parallelise the parts that are independent, which for most projects is the test suite, and keep the serial part honest: build once, then test the artefact rather than rebuilding it per stage. Cache what is expensive and deterministic, such as dependencies keyed on the lockfile, and do not cache what makes a build pass for the wrong reason. Put a timeout on every stage so a hung step fails instead of occupying an executor for an hour. And measure the stage durations, because a pipeline that takes forty minutes is usually one stage taking thirty."},
  {"q": "When would you not use Jenkins?",
   "a": "When the code is on GitHub or GitLab and nothing needs to run inside a private network, because hosted CI removes the maintenance entirely and the pipeline definition is closer to the code. When the team has no one who wants to own a controller, its plugins and its Groovy. And when the pipeline is simple enough that a YAML file with a few steps covers it. Jenkins earns its cost when something must run where hosted runners cannot reach, when a system with no API has to be driven, or when compliance requires the build to stay inside the estate."},
  {"q": "Design CI for a team of forty with a monorepo and a mix of Java, Node and Python.",
   "a": "One Jenkinsfile pattern, parameterised per service, with a shared library pinning the standard steps so forty pipelines are one standard plus configuration. Ephemeral agents per language, labelled by toolchain, so a Node build never waits behind a Java build and nothing is cached by accident. Path filtering so a change to one service builds that service and its dependents, not the whole repository. Parallel stages for test shards with a timeout per stage. Artefacts pushed to a registry once and deployed by digest, so what was tested is what ships. Retention and cleanup on every job, a controller with zero executors, and a backup restore tested once a quarter."},
 ],
 "practice": [
  {"task": "Convert a freestyle job into a Jenkinsfile, and make the pipeline runnable locally.",
   "good": "A Jenkinsfile that calls scripts in the repository rather than inlining them, so the same scripts run on a laptop. Stages that fail independently, a post block that publishes results and notifies on failure, and a timeout. And the proof: the same script run locally produces the same result as the build, which is the test that the definition left the UI."},
  {"task": "Take a pipeline that runs on a static agent and move it to an ephemeral container, with evidence the build is unchanged.",
   "good": "A pinned image, a deterministic dependency install from a lockfile, and no reliance on a path outside the workspace. The same commit built on both, with the same test results and the same artefact digest. And a cleanup step removed because the container makes it unnecessary, with a note saying why."},
  {"task": "Harden a pipeline's secret handling and prove it with a log scan.",
   "good": "Every credential bound inside the smallest block that uses it, secrets passed on stdin rather than argv, no credentials in pipeline-level environment variables. A post step that greps the build log for the secret and fails the build if it appears. And a rotation note for anything that was ever printed, because a leaked secret stays leaked."},
 ],
 "next": [
  ["Jenkins documentation: pipeline syntax, declarative directives and steps", "https://www.jenkins.io/doc/book/pipeline/syntax/"],
  ["Jenkins documentation: managing nodes, agents and labels", "https://www.jenkins.io/doc/book/managing/nodes/"],
  ["Jenkins documentation: using credentials in a pipeline", "https://www.jenkins.io/doc/book/using/using-credentials/"],
  ["Jenkins documentation: shared libraries", "https://www.jenkins.io/doc/book/pipeline/shared-libraries/"],
 ],
}
COMPANY = [{
 "title": "A bank's build estate that could not leave the network",
 "context": "A bank runs 260 Jenkins jobs across four teams. The build has to stay inside the estate because the artefact registry and the deployment targets are not reachable from the internet, so hosted CI is not an option. The controller was installed in 2019, most jobs are freestyle, and two people understand the pipeline library.",
 "flow": [
  {"step": "Inventory the jobs by type, because the migration order depends on which ones are configuration and which are code",
   "code": r'''curl -s http://jenkins:8080/api/json?tree=jobs[name,_class] \
  | jq -r '.jobs[] | ._class' | sort | uniq -c
# 181 hudson.model.FreeStyleProject
#  62 org.jenkinsci.plugins.workflow.job.WorkflowJob
#  17 hudson.model.MatrixProject''',
   "lang": "bash"},
  {"step": "Move builds off the controller and onto labelled ephemeral agents, which fixes both the queue and the UI timeouts",
   "code": r'''# built-in node: 0 executors
# agents: kubernetes pods labelled java17, node20, python311
pipeline { agent { label 'java17' } }''',
   "lang": "groovy"},
  {"step": "Put the standard build in a shared library and pin it, so the freestyle jobs become one pattern plus parameters",
   "code": r'''@Library('bank-ci@v5.1.0') _
pipeline {
  agent { label 'java17' }
  stages {
    stage('Build and test') { steps { standardJavaBuild(service: 'payments-api') } }
  }
}''',
   "lang": "groovy"},
  {"step": "Handle secrets through the credential store with tight bindings, because a bank's build logs are audited",
   "code": r'''withCredentials([usernamePassword(credentialsId: 'nexus-push',
    usernameVariable: 'U', passwordVariable: 'P')]) {
  sh 'printf "%s" "$P" | docker login -u "$U" --password-stdin nexus.internal'
}''',
   "lang": "groovy"},
  {"step": "Set retention and cleanup on every job, and a disk alert, because the previous controller died on a full volume",
   "code": r'''options { buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '5')) }
post { always { cleanWs() } }''',
   "lang": "groovy"},
 ],
 "failures": [
  {"what": "The controller became unresponsive every afternoon and the on call engineer could not open the UI to investigate",
   "why": "Twenty of the freestyle jobs ran on the built-in node, and a nightly report job had grown to use most of the controller's heap. The queue looked like a capacity problem, so the team added agents, which changed nothing because the work was not going to them.",
   "fix": "The built-in node was set to zero executors, the report job moved to an agent with its own label, and the controller's heap and disk were put on a monitor. Response time returned to normal the same day."},
  {"what": "A deployment pipeline failed for six hours because a shared library change broke every job at once",
   "why": "Pipelines loaded the library from the main branch with no version, so a commit that renamed a parameter broke all 62 pipeline jobs simultaneously, including the ones whose teams had changed nothing and had no idea the library existed.",
   "fix": "Every pipeline now pins a tag, the library has its own pipeline that runs a smoke test of each global step, and an upgrade is a deliberate change with a rollback tag."},
 ],
 "question": "In a bank where the build cannot leave the network, what would make you consider a hosted CI anyway, and what would have to be true?",
}, {
 "title": "A startup's Jenkins that outgrew its single VM",
 "context": "A 25 person startup runs Jenkins on one VM with the controller and builds on the same machine. Twelve services, about 200 builds a day, and a test suite that has grown to twenty minutes. The team is hiring and the build is now the thing that slows every merge.",
 "flow": [
  {"step": "Separate the controller from the builds before tuning anything, because the two compete for the same resources",
   "code": r'''# controller: 2 vCPU, 4 GB, zero executors, no builds
# agents: three ephemeral docker agents on the label linux-docker''',
   "lang": "bash"},
  {"step": "Parallelise the test suite by shard, with a timeout per shard so one hung test does not hold an executor",
   "code": r'''stage('Test') {
  parallel {
    stage('shard-1') { agent { label 'linux-docker' } steps { sh './scripts/test.sh 1 4' } }
    stage('shard-2') { agent { label 'linux-docker' } steps { sh './scripts/test.sh 2 4' } }
    stage('shard-3') { agent { label 'linux-docker' } steps { sh './scripts/test.sh 3 4' } }
    stage('shard-4') { agent { label 'linux-docker' } steps { sh './scripts/test.sh 4 4' } }
  }
  options { timeout(time: 12, unit: 'MINUTES') }
}''',
   "lang": "groovy"},
  {"step": "Build the artefact once and deploy that artefact, rather than rebuilding per environment",
   "code": r'''stage('Package') { steps { sh './scripts/package.sh' } }
stage('Deploy staging') {
  steps { sh './scripts/deploy.sh staging "$GIT_COMMIT"' }   // same digest
}''',
   "lang": "groovy"},
  {"step": "Cache dependencies keyed on the lockfile, and nothing else, so the cache cannot make a build pass for the wrong reason",
   "code": r'''// a mounted cache keyed by the lockfile hash, not the whole workspace
// cache miss is slow, cache hit is fast, and neither changes the result''',
   "lang": "groovy"},
  {"step": "Measure the stages before and after, because the point was merge latency, not the build alone",
   "code": r'''# before: 41 min median from push to green, 22 min of it one test stage
# after:  11 min median, 4 min of it the slowest shard''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "Adding agents made builds slower, not faster",
   "why": "The new agents had no dependency cache and the pipeline installed everything from scratch on each one, so the parallelism gained in the test stage was spent on four simultaneous installs. The controller was also still running builds, so the queue did not drain.",
   "fix": "A cache keyed on the lockfile, mounted per agent, plus zero executors on the controller. Median push to green fell from 41 minutes to 11."},
  {"what": "A green build shipped a broken artefact because the deploy stage rebuilt from source",
   "why": "The deploy stage ran its own build with a different base image tag, so what was tested and what was deployed were two different artefacts that happened to share a commit.",
   "fix": "One build stage that produces an artefact, an immutable tag, and every deploy referencing that tag by digest. The pipeline now fails if the digest it is deploying was not produced by the build stage."},
 ],
 "question": "What would you measure to decide whether this team should move off Jenkins entirely?",
}]
PROJECTS = [
 {"title": "A Jenkinsfile for a service, with the build logic in the repository",
  "brief": "Take a service whose build lives in a job configuration and move it to a Jenkinsfile that calls scripts you can run locally.",
  "time": "An evening.",
  "stack": "Jenkins, a small service, a container runtime, shell scripts.",
  "steps": [
   {"text": "Move the build steps into scripts in the repository, one per stage, runnable without Jenkins.",
    "code": r'''#!/usr/bin/env bash
set -euo pipefail
npm ci
npm run build
npm test -- --reporter=junit --outputFile=build/test-results/unit.xml''',
    "lang": "bash"},
   {"text": "Write the Jenkinsfile to call them, with an explicit agent label and a timeout.",
    "code": r'''pipeline {
  agent { label 'linux-docker' }
  options { timeout(time: 20, unit: 'MINUTES'); buildDiscarder(logRotator(numToKeepStr: '30')) }
  stages {
    stage('Test') { steps { sh './scripts/test.sh' } }
  }
}''',
    "lang": "groovy"},
   {"text": "Publish the test results and notify on failure, in post rather than as a step.",
    "code": r'''post {
  always  { junit 'build/test-results/*.xml'; cleanWs() }
  failure { sh './scripts/notify.sh failed' }
}''',
    "lang": "groovy"},
   {"text": "Prove it: run the same scripts locally and in the build, and compare the results.",
    "code": r'''./scripts/test.sh          # locally
# and the build console: same test count, same failures, same artefact''',
    "lang": "bash"},
  ],
  "done": ["Scripts that run without Jenkins", "A Jenkinsfile that only calls them", "Published test results and a failure notification",
           "A local run and a build producing the same result", "Retention and workspace cleanup set"],
  "learn": "That the value of pipeline as code is not the YAML or the Groovy, it is that the build can be run and debugged without the CI server."},
 {"title": "Ephemeral agents for a pipeline that trusts its machine",
  "brief": "Take a build that only passes on one agent and make it pass on any machine, by removing everything it inherits from the host.",
  "time": "A weekend.",
  "stack": "Jenkins, Docker, a service with dependencies.",
  "steps": [
   {"text": "Find what the build inherits: cached dependencies, files outside the workspace, tools on the host.",
    "code": r'''# the suspects: node_modules present before install, a ~/.m2 cache,
# /usr/local/bin tools, and an environment variable set on one agent''',
    "lang": "bash"},
   {"text": "Make the install deterministic, from the lockfile, with the cache wiped first.",
    "code": r'''npm ci --prefer-offline     # or: mvn -B -Dmaven.repo.local=/tmp/m2 dependency:go-offline''',
    "lang": "groovy"},
   {"text": "Move the build to a container agent with a pinned image.",
    "code": r'''agent { docker { image 'node:20.11-bookworm'; args '-u 1000:1000' } }''',
    "lang": "groovy"},
   {"text": "Build the same commit on the old and new agents and compare the artefact digest, not just the exit code.",
    "code": r'''sha256sum build/libs/app.jar      # both agents: identical digest''',
    "lang": "bash"},
  ],
  "done": ["A list of what the build inherited", "A deterministic install", "A pinned container agent",
           "The same artefact digest from both agents", "A note on which static agents remain and why"],
  "learn": "That a build which depends on its machine is a build with an unrecorded input, and the digest is the only proof that the input is gone."},
 {"title": "A secret leak check for a pipeline",
  "brief": "Audit a pipeline's secret handling, fix the bindings, and add a check that fails a build which prints its own secret.",
  "time": "An evening.",
  "stack": "Jenkins, the credential store, shell.",
  "steps": [
   {"text": "List every credential the pipeline can reach and where it is bound.",
    "code": r'''# pipeline-level environment, withCredentials blocks, and anything in a
# script that reads a file with a secret in it''',
    "lang": "bash"},
   {"text": "Move each binding into the smallest block that needs it, and pass the value on stdin.",
    "code": r'''withCredentials([string(credentialsId: 'api-token', variable: 'TOKEN')]) {
  sh 'curl -s -H @- https://api.example.com <<< "Authorization: Bearer $TOKEN"'
}''',
    "lang": "groovy"},
   {"text": "Add the post-build scan that fails when the secret appears in the console log.",
    "code": r'''post { always { sh './scripts/scan-log-for-secret.sh "$TOKEN"' } }''',
    "lang": "groovy"},
   {"text": "Rotate everything that was ever printed, and record the rotation in the credential's description.",
    "code": r'''# rotate in the upstream system, update the credential, note the date
# and purge the old build logs that contain the value''',
    "lang": "bash"},
  ],
  "done": ["An inventory of reachable credentials", "Every binding scoped to its block", "A log scan that fails the build",
           "Rotation of anything printed", "A retention setting that eventually deletes the old logs"],
  "learn": "That masking is a string match and not a guarantee, so the only reliable control is not printing the secret in the first place."},
]
INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "practical", "debugging", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "The controller, the agents, and a job that is really a script": {
  "svg": chain([
   {"t": "Trigger", "s": "a webhook, a cron, or a person clicking build", "f": "fails here: a cron on the controller and a webhook fire two builds for one commit"},
   {"t": "Queue", "s": "the build waits for an agent with a matching label and a free executor", "f": "fails here: the label does not exist, so it waits forever with no error"},
   {"t": "Agent", "s": "a machine or container that has the toolchain the label promises", "f": "fails here: the label promises a tool the image does not have"},
   {"t": "Workspace", "s": "a checkout and whatever the last build left behind", "f": "fails here: a stale dependency makes the build pass on one agent only"},
   {"t": "Steps", "s": "the scripts from the repository, run in order", "f": "fails here: the real logic is inline in the Jenkinsfile and cannot be run locally"},
   {"t": "Record", "s": "console log, test results, artefacts, and what is kept", "f": "fails here: keeping everything fills the controller's disk in a year"},
  ]),
  "caption": "The path a build takes, and the failure at each step that costs an afternoon.",
  "steps": steps(
   ("Trigger", "starts a build for a specific commit, once", "a build in the queue with the commit and the cause recorded", "a cron and a webhook on the same job produce two builds for one commit, and the second one deploys over the first"),
   ("Queue", "holds the build until capacity exists, and says why it is waiting", "a queue item whose reason names the constraint", "a label that no online agent carries queues forever and looks identical to being short of capacity, so people add machines that nothing will use"),
   ("Agent", "provides the toolchain the label promises, and nothing else", "an executor running the build in its own workspace", "a label like linux that means five different machines makes the build's environment undefined, and the failures are intermittent and unreproducible"),
   ("Workspace", "is a checkout plus whatever the previous build left", "the working directory the steps run in", "a dependency tree from three weeks ago makes the build pass on one agent and fail on another, which reads as a broken machine rather than a broken build"),
   ("Steps", "do the work, ideally by calling scripts that live with the code", "exit codes and output the pipeline reacts to", "forty lines of inline shell in a Jenkinsfile cannot be run without Jenkins, so debugging a build means pushing commits to see what happens"),
   ("Record", "keeps the log, the results and the artefacts for as long as they are useful", "console output, junit results, archived artefacts", "the default of keeping everything fills the volume, and the failure is a controller that stops responding on a Sunday with nobody sure what is safe to delete"),
  ),
 },
 "Stages, steps and post: the shape of a pipeline": {
  "svg": chain([
   {"t": "Build", "s": "compile and package once, producing an artefact", "f": "fails here: each stage rebuilds, so what was tested is not what ships"},
   {"t": "Test", "s": "shards in parallel, each with a timeout", "f": "fails here: one hung test holds an executor until the timeout nobody set"},
   {"t": "Gate", "s": "a when condition decides whether the stage runs at all", "f": "fails here: a deploy stage with no branch condition runs on every pull request"},
   {"t": "Deploy", "s": "the same artefact by digest, not a rebuild", "f": "fails here: a rebuild with a different base image ships something never tested"},
   {"t": "Post", "s": "reports, notifications and cleanup, whatever happened", "f": "fails here: no post block, so a failed build leaves no report and no alert"},
  ]),
  "caption": "Five parts of a pipeline, and the failure that makes a green build a lie.",
  "steps": steps(
   ("Build", "produces the artefact once, so every later stage works on the same bytes", "a versioned artefact with a digest", "rebuilding per stage means the artefact that was tested and the artefact that ships are two builds that share a commit, and nothing compares them"),
   ("Test", "runs the checks in parallel where they are independent, with a timeout per stage", "junit results and a pass or fail per shard", "a test that hangs without a timeout occupies an executor for as long as the pipeline timeout allows, and the queue grows while nobody knows why"),
   ("Gate", "decides whether a stage runs, by branch, tag or parameter", "a stage that is skipped with a reason rather than silently absent", "a deploy stage with no condition deploys every branch to staging, which is how a feature branch overwrites an environment someone is testing"),
   ("Deploy", "ships the artefact that was tested, identified by digest", "a deployment record naming the digest", "a deploy that rebuilds from source can ship a different base image, and the pipeline is green because the tests passed on the other artefact"),
   ("Post", "publishes the report, notifies the right person, and cleans up, on success and on failure", "test results, an alert, a cleaned workspace", "without a post block a failed build is a red mark nobody is told about, and the workspace it left behind is what makes the next build pass for the wrong reason"),
  ),
 },
}}

VIDEOS = {
 "The controller, the agents, and a job that is really a script": {
  "id": "6YZvp2GwT0A", "title": "Learn Jenkins! Complete Jenkins Course - Zero to Hero",
  "channel": "DevOps Journey", "length": "1:08:28", "views": "1,374,865",
  "why": "An hour that goes from installing Jenkins to a pipeline with agents, which is the whole architecture in the order you meet it. The most watched video on this list, and the right first watch if you have never administered a controller.",
 },
 "The Jenkinsfile: a pipeline that lives with the code": {
  "id": "7KCS70sCoK0", "title": "Complete Jenkins Pipeline Tutorial | Jenkinsfile explained",
  "channel": "TechWorld with Nana", "length": "35:05", "views": "939,940",
  "why": "Explains the Jenkinsfile from the syntax up, with declarative and scripted side by side, which is the choice every pipeline author makes on day one. Clear enough to follow without a Jenkins open, which is unusual for this topic.",
 },
 "Agents and labels: where the build actually runs": {
  "id": "99DddJiH7lM", "title": "How to Create an Agent Node in Jenkins",
  "channel": "CloudbeesTV", "length": "23:57", "views": "119,214",
  "why": "The vendor walking through adding an agent and labelling it, which is the mechanism behind every queue mystery in this concept. Practical rather than conceptual, which is what you want when a build will not start.",
 },
 "Stages, steps and post: the shape of a pipeline": {
  "id": "f0Rbk1iVhnc", "title": "Jenkins CI/CD Pipeline Tutorial - Build Declarative Pipeline Step-by-Step",
  "channel": "CoachDevOps - Coach AK", "length": "23:13", "views": "63,617",
  "why": "Builds a declarative pipeline stage by stage, including the post block and a conditional stage, which are the parts that decide whether a pipeline reports failure at all. A small channel, and the pacing suits following along.",
 },
 "Credentials: the secret is not a variable": {
  "id": "lp1ZdJIUkQk", "title": "Securing Jenkins Credentials | Storing Jenkins Credentials efficiently using AWS",
  "channel": "Deekshith SN", "length": "36:44", "views": "6,021",
  "why": "The most substantial treatment here of credential storage and scoping, including backing the store with an external secret manager rather than Jenkins' own encryption. Small channel at six thousand views, and the only one that goes past the click-through demo.",
 },
 "Shared libraries: reuse without copy and paste": {
  "id": "BLQ0PDjgN8w", "title": "JENKINS SHARED LIBRARIES TUTORIAL | WHAT IS SHARED LIBRARY IN JENKINS| DEMO INCLUDED",
  "channel": "Abhishek.Veeramalla", "length": "24:58", "views": "67,368",
  "why": "A hands-on build of a shared library with vars and src, which is the structure that makes one standard build possible across many pipelines. Title in capitals, content practical, and it covers the pinning question that most tutorials skip.",
 },
 "Executors, the queue, and why the controller becomes the bottleneck": {
  "id": "NlySkhm_m-w", "title": "Running Jenkins Builds on Docker Based Worker Nodes | DevOps Full Course in 80+ Hours",
  "channel": "TechLink", "length": "14:13", "views": "50,805",
  "why": "Shows builds running on container worker nodes, which is the practical answer to both executor starvation and controller load. Part of a longer course, and it stands alone well enough to follow.",
 },
 "Jenkins against modern CI: what it still wins, and what it costs": {
  "id": "K3RqgDPCjYs", "title": "Day-20 | GitHub Actions | Actions vs Jenkins | 3 Projects with examples | Configure your own runner",
  "channel": "Abhishek.Veeramalla", "length": "22:18", "views": "299,913",
  "why": "Compares the two by building the same things in each, including a self-hosted runner, which is the honest version of the comparison: the question is who owns the machine. Long enough to see the trade rather than a feature table.",
 },
}
