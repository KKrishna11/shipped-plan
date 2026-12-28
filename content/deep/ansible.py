# -*- coding: utf-8 -*-
"""Deep page: Ansible."""

from diagrams import chain, steps

PAGE = {
 "title": "Ansible",
 "standfirst": "Ansible configures machines over SSH, with no agent to install and no server to run. That is the whole design, and it decides everything: why it is easy to start, why it is slow at scale, and why the only property that really matters is whether a task is safe to run twice.",
 "what": {
  "plain": "Ansible reads an inventory of hosts, connects to them over SSH, copies a small Python program, runs a module, and removes it. A playbook is a list of plays, a play is a list of tasks against a group of hosts, and a task names a module with arguments. Modules are the vocabulary: copy a file, install a package, render a template, start a service, manage a user. Variables and facts fill in the values, handlers run at the end when something changed, and roles package all of it so it can be reused. Nothing is installed on the target except the Python it already had.",
  "picture": "A team of four manages 60 servers by hand: a wiki page of commands, a shared root password, and a habit of doing it carefully. Then one person is on leave and a certificate expires on all 60 at once. The rewrite is a playbook of eleven tasks that installs the package, renders the config from a template, restarts the service when the file changes, and does nothing when everything is already right. The value is not that it is faster. It is that the second run does nothing, and that is how you know the machine matches the description.",
  "aside": "The mental model that makes Ansible make sense: a playbook is a description of a state, not a list of commands. The moment a task says `shell:`, you have stopped describing a state and started running a script, and the second run is no longer free.",
 },
 "why": {
  "problem": "Servers drift. Someone edits a config by hand during an incident, a package gets upgraded on one machine and not another, and a year later nobody can say what is on any of them. Configuration management exists to make the machine's state describable, repeatable and reviewable. Ansible's contribution is that it needs nothing on the target, so it works on the machines you already have, including the network devices and the appliances that will never run an agent.",
  "before": "Before configuration management, the answer was a runbook and a careful operator, and the result was a fleet where every machine was a unique snowflake. The first generation of tools required an agent and a server, which was a real barrier for the machines nobody wanted to install anything on. Ansible traded speed and sophistication for reach: SSH, Python, and a YAML file, which is why it spread into places the agent-based tools never reached.",
  "aside": "In an interview, the question that separates people is about idempotency. Anyone can list the modules. The person who can explain why `shell:` breaks the model, and what to write instead, has actually run a playbook twice.",
 },
 "concepts": [
  {"name": "The agentless model: SSH, inventory, and a play that is just YAML",
   "body": "Ansible runs on your machine, reads an inventory, and for each host opens an SSH connection, transfers a module, executes it with the host's Python, and collects JSON back. There is no daemon, no certificate authority, no server to keep running. The trade is asymmetric: setup cost is almost zero, and so is the ability to do anything the host's Python cannot do. It also means the control machine's SSH access is the security boundary, and the inventory is the scope of everything: a typo in a host pattern is the difference between configuring one staging box and configuring production.",
   "code": r'''# inventory.ini
[web]
web1.example.com
web2.example.com

[db]
db1.example.com ansible_user=postgres

[all:vars]
ansible_python_interpreter=/usr/bin/python3

# the first playbook: describe a state, do not run a script
- hosts: web
  become: true
  tasks:
    - name: nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present''',
   "lang": "yaml"},
  {"name": "Inventory and patterns: which hosts a play actually reaches",
   "body": "The inventory is a list of hosts grouped by role, and it can be static (a file) or dynamic (a script or plugin that asks the cloud provider what exists). A play targets a pattern: a group, a host, a wildcard, or a combination with `:` and `&`. This is the most dangerous surface in Ansible, because a pattern that matches more than you meant applies a change to more than you meant, and the run reports success. The habits that prevent it: run `--list-hosts` before anything that changes a system, keep production in a separate inventory, and make the production run a deliberate second command rather than the default.",
   "code": r'''# what would this actually touch?
ansible-playbook site.yml --list-hosts
#   hosts (3): web1.example.com web2.example.com web3.example.com

# patterns
# hosts: web                 a group
# hosts: web:&staging        in web AND staging
# hosts: all:!db             everything except db
# hosts: web[0]              the first host in the group

# separate inventories, so production is never the default
ansible-playbook -i inventories/staging site.yml
ansible-playbook -i inventories/production site.yml --check --diff''',
   "lang": "yaml"},
  {"name": "Playbooks, tasks and modules: the vocabulary, and why shell is last",
   "body": "A module is a unit of state with arguments, and it knows how to check the current state before changing anything. `package` knows whether nginx is installed. `copy` knows whether the file's content and mode already match. `service` knows whether the unit is running and enabled. `shell` and `command` know nothing: they run and report an exit code, so they always report changed unless you tell them not to. That is why the discipline is to find the module, and to reach for `shell` only when no module exists, with `creates`, `changed_when` or `failed_when` added so the task still tells the truth about what it did.",
   "code": r'''- hosts: web
  become: true
  tasks:
    - name: the config is present, with the right mode
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
        validate: nginx -t -c %s

    - name: the service is running and enabled
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    # the exception, written so it still reports the truth
    - name: create the cache directory once
      ansible.builtin.shell: mkdir -p /var/cache/app
      args:
        creates: /var/cache/app''',
   "lang": "yaml"},
  {"name": "Idempotency: the contract that makes a second run safe",
   "body": "A task is idempotent when running it twice leaves the same state as running it once, and Ansible's modules are built to give you that for free. The value is not tidiness. It is that you can run the playbook on a schedule, on a machine you are unsure about, and after a failure, without reasoning about what happened last time. The three ways to break it are a `shell` task that appends, a `copy` with `force: no` masking a change, and a template that embeds a timestamp so the file is always different. The test is the one nobody runs: apply the playbook twice and check the second run reports `changed=0`.",
   "code": r'''# the test: the second run must change nothing
ansible-playbook site.yml    # changed=7
ansible-playbook site.yml    # changed=0     <- this is the property

# breaking it, three ways
# 1. appends on every run
- ansible.builtin.shell: echo "export PATH=/opt/bin:$PATH" >> /etc/profile
# 2. a timestamp in a template: always different, always restarts the service
# 3. a copy that only runs when the file is missing, so drift is never corrected''',
   "lang": "yaml"},
  {"name": "Variables, facts and precedence: why your variable is not the one you set",
   "body": "Ansible has about twenty places a variable can come from, and a fixed order of precedence between them. Facts are discovered about the host, group_vars and host_vars are per group and per host, play vars are in the play, extra vars on the command line win over everything. The practical consequence is that two people can set the same variable in different places and both be right about their own file, while the run uses a third value. The rules that keep it debuggable: group_vars and host_vars as the only place environment values live, no variables named like a module argument, and `-e` reserved for a deliberate override that you say out loud. When a value is wrong, print it: `ansible-inventory --host` and a debug task settle the argument faster than reading files.",
   "code": r'''# inventories/production/group_vars/web.yml
app_port: 8080
app_env: production

# the precedence that catches people, lowest to highest
# role defaults < inventory group_vars < inventory host_vars
# < play vars < task vars < extra vars (-e)

- hosts: web
  tasks:
    - name: what value are we actually using
      ansible.builtin.debug:
        var: app_port
    # ansible-inventory -i inventories/production --host web1.example.com''',
   "lang": "yaml"},
  {"name": "Templates and handlers: files that change, and the restart that follows",
   "body": "A template is a Jinja2 file rendered with the host's variables, and it is the main way configuration gets onto a machine. The handler is the other half: a task that runs once at the end of the play, only if something notified it. That is how a config change becomes a service restart without restarting the service on every run, which is the difference between a playbook you can run during business hours and one you cannot. The traps are a template with a timestamp or a random value in it, which notifies on every run, and a handler that fails, which stops the play after everything else has already been applied.",
   "code": r'''# templates/nginx.conf.j2
server {
    listen {{ app_port }};
    server_name {{ inventory_hostname }};
    # no timestamps in here: they make every run a change
}

- hosts: web
  become: true
  tasks:
    - name: the config is current
      ansible.builtin.template:
        src: nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      notify: reload nginx
  handlers:
    - name: reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded''',
   "lang": "yaml"},
  {"name": "Roles and collections: packaging a playbook you can reuse",
   "body": "A role is a directory with a fixed layout: tasks, handlers, templates, files, defaults, vars, meta. That layout is the whole idea, because it makes a role movable between projects and gives every role the same shape. Defaults are meant to be overridden and vars are meant not to be, which is the distinction people skip. Collections are the packaging above roles: a namespace and a name, versioned, installed from a registry, which is how third party modules arrive now instead of as a git checkout. The failure mode of both is the same: a role with fifty tasks and no defaults is a script with extra steps, and a collection pinned to nothing is a build that changes under you.",
   "code": r'''roles/nginx/
  tasks/main.yml
  handlers/main.yml
  templates/nginx.conf.j2
  defaults/main.yml      # meant to be overridden
  vars/main.yml          # meant not to be
  meta/main.yml

# requirements.yml: pin, or the playbook changes under you
collections:
  - name: community.general
    version: 9.1.0

# ansible-galaxy install -r requirements.yml''',
   "lang": "yaml"},
  {"name": "Vault and secrets: what encryption at rest does not protect",
   "body": "Ansible Vault encrypts a file or a single variable with a password, so a secret can live in the repository without being readable. It protects the secret at rest, in git and on disk, and it protects nothing else: the value is decrypted on the control machine and passed to the task, so a task that prints it, a `-v` run, a log, or a `debug` task puts it in plain text. The key management question is the real one: one password in a CI variable means everyone with CI access can decrypt everything, so most teams end up with a vault per environment, or an external secret manager with `lookup` rather than an encrypted file.",
   "code": r'''# encrypt a file, and a single value
ansible-vault encrypt inventories/production/group_vars/all/vault.yml
ansible-vault encrypt_string 'the-api-token' --name 'api_token'

# use it, without printing it
- name: deploy the config with the token
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/app/app.env
    mode: "0600"
  no_log: true            # keeps the task output out of the log

# and the limits, stated plainly:
# the vault password is the whole security boundary. one shared password
# in CI means every secret in the repository is one CI variable away.''',
   "lang": "yaml"},
  {"name": "Check mode is the proof of idempotency",
   "body": "A play is idempotent when a second run reports no changes, and the cheap way to see that before production is check mode: ansible-playbook --check --diff runs the modules that support it, prints what would change, and touches nothing. It is not a perfect rehearsal, because a module that does not support check mode reports skipped rather than predicted, and a task that depends on a previous task's effect will fail in the rehearsal. Use it on a canary host first, then on the group, and treat a check run that proposes changes on a host that should be converged as a bug in the play rather than a fact about the host.",
   "code": r'''# what would change, without changing it
ansible-playbook -i inventories/prod site.yml --check --diff --limit prod-web1

# what actually changed, on one host, with the reasons
ansible-playbook -i inventories/prod site.yml --diff --limit prod-web1
# TASK [nginx : install packages] ********************************
# changed: [prod-web1]
# TASK [nginx : deploy vhost] ************************************
# --- before: /etc/nginx/conf.d/site.conf
# +++ after: /etc/nginx/conf.d/site.conf
# -server_name old.example.com;
# +server_name new.example.com;
# TASK [nginx : reload nginx] ************************************
# changed: [prod-web1]

# the second run is the test: nothing should change
ansible-playbook -i inventories/prod site.yml --limit prod-web1
# PLAY RECAP ****************************************************
# prod-web1 : ok=7 changed=0 unreachable=0 failed=0''',
   "lang": "bash"},
  {"name": "register, changed_when and failed_when",
   "body": "A command module cannot know whether it changed anything, so it reports changed every time, which breaks the second-run test and makes a recap useless. Register the result, then say what changed and what failed in the play's own terms: changed_when on the output you can actually inspect, failed_when on the condition that means failure rather than the exit code. This is also how you keep a genuinely non-idempotent step honest, such as a migration that must run once, by making its guard explicit in the task rather than in a comment.",
   "code": r'''- name: check whether the migration has run
  ansible.builtin.command:
    cmd: psql -tAc "select count(*) from schema_migrations where version = '0042'"
  register: migration_check
  changed_when: false          # a read is never a change
  failed_when: migration_check.rc != 0

- name: apply migration 0042 once
  ansible.builtin.command:
    cmd: psql -f /srv/migrations/0042_orders_index.sql
  when: migration_check.stdout | trim == "0"
  register: migration
  changed_when: migration.rc == 0
  failed_when:
    - migration.rc != 0
    - "'already exists' not in migration.stderr"   # a re-run that lost the race is not a failure

# the recap now tells the truth: the read task never reports changed,
# and the migration reports changed only on the run that applied it.''',
   "lang": "yaml"},
  {"name": "Blocks, rescue and always: what happens when a task fails",
   "body": "By default a failed task stops that host and moves to the next, which leaves a half-configured machine and a recap that is easy to misread. Wrap a risky group in a block with a rescue that reports or reverts, and an always that runs the cleanup you would otherwise forget. Set any_errors_fatal only where a failure on one host makes the rest of the run pointless, such as a database migration step that every other host depends on. The goal is that a failed run leaves the host in a state you can name, not a state you have to discover.",
   "code": r'''- name: deploy the app
  block:
    - name: stop the service
      ansible.builtin.service: {name: orders, state: stopped}
    - name: sync the release
      ansible.builtin.synchronize:
        src: "releases/{{ version }}/"
        dest: /srv/orders/
    - name: start the service
      ansible.builtin.service: {name: orders, state: started}
  rescue:
    - name: put the previous release back
      ansible.builtin.file:
        src: "/srv/releases/{{ previous_version }}"
        dest: /srv/orders
        state: link
        force: true
    - name: start the previous release
      ansible.builtin.service: {name: orders, state: started}
    - name: fail the play, with the reason
      ansible.builtin.fail:
        msg: "deploy of {{ version }} failed, rolled back to {{ previous_version }}"
  always:
    - name: leave a note for the next run
      ansible.builtin.copy:
        content: "{{ version }} attempted at {{ ansible_date_time.iso8601 }}\n"
        dest: /srv/orders/.last-deploy''',
   "lang": "yaml"},
  {"name": "Rolling deploys: serial and max_fail_percentage",
   "body": "A play against sixty hosts restarts everything at once unless you say otherwise, and that is an outage you wrote. serial breaks the run into batches, max_fail_percentage stops it when a batch fails beyond a threshold, and together they turn a deploy into a canary followed by a rollout. Put the health check inside the batch, not after it, because a batch that passes the restart and fails the check has already taken a sixth of the fleet out. The number to defend in an interview is the batch size: small enough that a bad release costs a fraction of capacity, large enough that the deploy finishes inside the change window.",
   "code": r'''- hosts: prod-web
  serial: "25%"                 # four batches of fifteen hosts
  max_fail_percentage: 10       # stop the rollout after a bad batch
  any_errors_fatal: false
  tasks:
    - name: drain the host from the load balancer
      ansible.builtin.uri:
        url: "http://{{ inventory_hostname }}:8080/drain"
        method: POST
    - name: restart the service
      ansible.builtin.service: {name: orders, state: restarted}
    - name: wait for the health endpoint
      ansible.builtin.uri:
        url: "http://{{ inventory_hostname }}:8080/health"
        status_code: 200
      retries: 10
      delay: 3
      register: health
      until: health.status == 200
    - name: return the host to the load balancer
      ansible.builtin.uri:
        url: "http://{{ inventory_hostname }}:8080/undrain"
        method: POST

# a batch that fails the health check stops the run before the next batch starts.''',
   "lang": "yaml"},
  {"name": "Facts: what is gathered, and when to turn it off",
   "body": "The setup module runs at the start of every play and collects a large dictionary about the host, which is convenient and costs time on every host in every play. Turn gathering off for plays that do not read facts, gather once and cache them for a big inventory, and prefer explicit facts from your own system of record over inferred ones where the answer matters. A custom fact in /etc/ansible/facts.d is a cheap way to expose something the host knows about itself, such as which release is deployed, without inventing a lookup in the play.",
   "code": r'''# per play: do not pay for facts you will not read
- hosts: prod-web
  gather_facts: false
  tasks:
    - name: read the deployed release, which the host already knows
      ansible.builtin.slurp:
        src: /srv/orders/.release
      register: release_file

# a custom fact, available as ansible_local.orders.release
- name: drop a custom fact on the host
  ansible.builtin.copy:
    dest: /etc/ansible/facts.d/orders.fact
    content: |
      {"release": "2026.12.28", "tier": "web"}

# cache facts so a 500 host inventory is not gathered twice
# ansible.cfg
# [defaults]
# gathering = smart
# fact_caching = jsonfile
# fact_caching_connection = /var/cache/ansible/facts
# fact_caching_timeout = 3600''',
   "lang": "yaml"},
  {"name": "Limits and tags: running part of a play on purpose",
   "body": "A play big enough to be useful is too big to run whole every time, so two controls do the everyday work: --limit narrows the hosts, --tags narrows the tasks. Tag tasks by what they change rather than by when they were written, keep a small set of tags that people actually remember, and give the dangerous ones a name you cannot type by accident. Check what a limit selected before it runs, with --list-hosts, because a typo in a group name that matches nothing looks exactly like a successful run of zero hosts.",
   "code": r'''# what will this actually touch?
ansible-playbook -i inventories/prod site.yml --list-hosts --limit web
# hosts (60): prod-web1, prod-web2, prod-web3, and so on to prod-web60

# config only, on one batch, with the diff
ansible-playbook -i inventories/prod site.yml --tags config --limit 'prod-web[1:5]' --diff

# tags in the play, named for what they change
- name: deploy
  hosts: prod-web
  tasks:
    - name: template the vhost
      ansible.builtin.template: {src: site.conf.j2, dest: /etc/nginx/conf.d/site.conf}
      tags: [config, nginx]
    - name: restart nginx
      ansible.builtin.service: {name: nginx, state: restarted}
      tags: [restart]
    - name: run the destructive thing
      ansible.builtin.command: /usr/local/bin/reindex --all
      tags: [never, reindex]        # never runs unless asked for by name''',
   "lang": "bash"},
  {"name": "Making it fast: forks, pipelining and what to measure",
   "body": "Ansible is slow for three measurable reasons: too few forks so hosts wait their turn, one SSH connection per task instead of a persistent one, and facts gathered and thrown away on every play. Fix them in that order. Raise forks to what the control node can actually carry, enable pipelining and the SSH connection reuse settings, and cache facts. Measure with the profile callback and the task timings rather than guessing, because a play that spends its time in a shell task is not fixed by more forks.",
   "code": r'''# ansible.cfg: the three levers that matter most
[defaults]
forks = 50
gathering = smart
fact_caching = jsonfile
fact_caching_connection = /var/cache/ansible/facts
fact_caching_timeout = 3600

[ssh_connection]
pipelining = True
ssh_args = -o ControlMaster=auto -o ControlPersist=60s

# where the time actually went, before and after
ANSIBLE_CALLBACKS_ENABLED=profile_tasks ansible-playbook -i inventories/prod site.yml --limit web
# Tuesday 28 December 2026  09:14:02 +0530 (0:00:00.412)  0:01:12.884 *******
# ===============================================================================
# nginx : install packages --------------------------------------------- 41.20s
# nginx : deploy vhost -------------------------------------------------- 3.11s
# common : gather service facts ----------------------------------------- 0.84s''',
   "lang": "bash"},
  {"name": "Linting and a syntax check before the run",
   "body": "Two cheap checks catch most of the mistakes that reach production: --syntax-check parses the play and its includes without touching a host, and ansible-lint flags the patterns that are wrong regardless of context, such as a shell task where a module exists or a task with no name. Run both in CI on every change, along with a check-mode run against a disposable host, and treat a lint failure as a build failure. The habit that matters is that the play is tested like code rather than executed like a script and hoped over.",
   "code": r'''# in CI, before anything touches a host
ansible-playbook -i inventories/test site.yml --syntax-check
ansible-lint site.yml roles/nginx

# a lint finding worth fixing, in words:
# roles/nginx/tasks/main.yml:12: command-instead-of-module
#   Use ansible.builtin.service instead of `systemctl restart nginx`
# roles/nginx/tasks/main.yml:18: name[missing]
#   All tasks should be named

# and one rehearsal against a container or a scratch VM
ansible-playbook -i inventories/test site.yml --check --diff
# PLAY RECAP
# test-web1 : ok=9 changed=0 unreachable=0 failed=0 skipped=1''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The playbook that reloaded nginx every single night",
   "problem": "A nightly playbook reports changed=1 and reloads nginx on all 40 web servers, every run, even when nothing changed. The reload is brief, but it drops long lived connections and the support team has started asking why the site blips at 02:00.",
   "steps": [
    {"text": "Run it twice and look at what changed, because a handler firing every run means a task reported a change every run.",
     "code": r'''ansible-playbook site.yml     # changed=1  (reload nginx)
ansible-playbook site.yml     # changed=1  (reload nginx)   <- the bug''',
     "lang": "bash"},
    {"text": "Find the template that renders differently each time, which is almost always a timestamp or a random value.",
     "code": r'''# templates/nginx.conf.j2
# Generated by Ansible on {{ ansible_date_time.iso8601 }}   <- changes every run
# the content is otherwise identical''',
     "lang": "yaml"},
    {"text": "Remove the volatile line, or move the information to a comment that is not rendered.",
     "code": r'''# Generated by Ansible. Do not edit by hand.    (no timestamp)
# if you need provenance, put the commit sha in, which only changes when it should''',
     "lang": "yaml"},
    {"text": "Prove the fix with the double run, and make that the check that gates the playbook in CI.",
     "code": r'''ansible-playbook site.yml     # changed=1  (first run, real change)
ansible-playbook site.yml     # changed=0  <- the property''',
     "lang": "bash"}],
   "final": "A timestamp in a template found by running twice, the volatile line removed, and a double run added to CI so a handler that fires every time fails the pipeline."},
  {"title": "The shell task that appended the same line forty times",
   "problem": "A playbook adds an environment variable to /etc/profile. After a year the file has forty copies of the line, the file is 200 lines long, and a new engineer asks why. The task has always reported success.",
   "steps": [
    {"text": "Look at the task, which is a shell command that appends and therefore can never be idempotent.",
     "code": r'''- ansible.builtin.shell: echo "export PATH=/opt/bin:$PATH" >> /etc/profile''',
     "lang": "yaml"},
    {"text": "Replace it with the module that manages a line, which checks before it writes.",
     "code": r'''- name: PATH includes /opt/bin
  ansible.builtin.lineinfile:
    path: /etc/profile
    line: 'export PATH=/opt/bin:$PATH'
    state: present
    create: true''',
     "lang": "yaml"},
    {"text": "Clean up the duplicates that already exist, once, with the same module rather than a shell.",
     "code": r'''- name: remove the duplicates a shell task left behind
  ansible.builtin.replace:
    path: /etc/profile
    regexp: '^(export PATH=/opt/bin:\$PATH\n)+'
    replace: 'export PATH=/opt/bin:$PATH\n'
  # replace is not idempotent in general: it matches nothing on the second run,
  # which is exactly what "already correct" looks like''',
     "lang": "yaml"},
    {"text": "Add the double run to the role's test, so the next shell task that appends is caught before it ships.",
     "code": r'''ansible-playbook site.yml && ansible-playbook site.yml | grep -q 'changed=0' ''',
     "lang": "bash"}],
   "final": "An append replaced by lineinfile, the existing duplicates cleaned once, and a double run in the role's test that would have caught it on day one."},
  {"title": "The run that configured the wrong environment",
   "problem": "An engineer runs a playbook to fix a staging config. It applies to 60 production hosts instead of 4 staging hosts, because the inventory path defaulted to production. Nothing fails, and the change is only noticed when production starts behaving like staging.",
   "steps": [
    {"text": "Find out what the play actually targeted, which Ansible will tell you before it does anything.",
     "code": r'''ansible-playbook site.yml --list-hosts
# hosts (60): prod-web1, prod-web2, prod-web3, and so on to prod-web60''',
     "lang": "bash"},
    {"text": "Remove the default inventory, so there is no such thing as the implicit production run.",
     "code": r'''# ansible.cfg: no inventory = no run
[defaults]
inventory = ./inventories/CHANGE_ME   # fails loudly rather than guessing
host_key_checking = False''',
     "lang": "ini"},
    {"text": "Make the environment part of the command, with the inventory chosen explicitly and the host count checked.",
     "code": r'''ansible-playbook -i inventories/staging site.yml --list-hosts   # 4 hosts
ansible-playbook -i inventories/staging site.yml --check --diff''',
     "lang": "bash"},
    {"text": "Add a guard in the play itself, so a production change requires a deliberate extra variable.",
     "code": r'''- hosts: web
  vars:
    confirm_production: false
  pre_tasks:
    - name: refuse to touch production without confirmation
      ansible.builtin.fail:
        msg: "production run needs -e confirm_production=true"
      when: app_env == "production" and not confirm_production''',
     "lang": "yaml"},
    {"text": "Recover by running the staging configuration's real values against the affected hosts, which is a diff and a fix rather than a rollback.",
     "code": r'''ansible-playbook -i inventories/production site.yml --check --diff
# then apply the corrected variables to the 60 hosts, in batches
ansible-playbook -i inventories/production site.yml --limit 'prod-web[0:9]\'''',
     "lang": "bash"}],
   "final": "An implicit default inventory removed, the host count made part of the run, a confirmation guard on production, and a batch fix applied from a diff rather than a guess."},
  {"title": "The vault password that was in the CI settings",
   "problem": "A team stores its secrets in an Ansible vault. The vault password lives as a CI variable, shared by everyone with pipeline access. A contractor with read access to the CI project can decrypt every secret in the repository, and nobody has considered that a possibility.",
   "steps": [
    {"text": "Write down what the vault password actually protects, which is every encrypted file it opens.",
     "code": r'''ansible-vault view inventories/production/group_vars/all/vault.yml
# database password, api tokens, tls keys: everything in one file''',
     "lang": "bash"},
    {"text": "Split the vault per environment and per sensitivity, so one password is not the key to everything.",
     "code": r'''# inventories/staging/group_vars/all/vault.yml   -> staging password
# inventories/production/group_vars/all/vault.yml -> production password
ansible-playbook site.yml --vault-id production@prompt''',
     "lang": "bash"},
    {"text": "Move the highest value secrets out of the repository entirely, and read them at run time.",
     "code": r'''- name: read the database password from the secret manager
  ansible.builtin.set_fact:
    db_password: "{{ lookup('community.hashi_vault.vault_kv2_get', 'db/prod', engine_mount_point='kv')['secret']['password'] }}"
  no_log: true''',
     "lang": "yaml"},
    {"text": "Make sure the values cannot be printed, because a secret in a log is a leaked secret.",
     "code": r'''- name: deploy the env file
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/app/app.env
    mode: "0600"
  no_log: true''',
     "lang": "yaml"},
    {"text": "Rotate everything the shared password could reach, and record who has the new one.",
     "code": r'''# rotate: db passwords, api tokens, tls keys
# then: one vault password per environment, held by the people who need it,
# not by everyone with CI access''',
     "lang": "bash"}],
   "final": "A shared vault password split per environment, the most sensitive values moved to a secret manager read at run time, no_log on every task that touches them, and a rotation of everything the old password could open."},
 ],
 "mistakes": [
  {"title": "Using shell where a module exists",
   "wrong": r'''- ansible.builtin.shell: echo "export PATH=/opt/bin:$PATH" >> /etc/profile''',
   "right": r'''- ansible.builtin.lineinfile:
    path: /etc/profile
    line: 'export PATH=/opt/bin:$PATH\'''',
   "why": "A shell task cannot check the current state, so it reports changed every run and appends, edits or creates again. The playbook then cannot be run twice, which removes the property that makes configuration management worth having. You find it as a file with forty copies of a line, or a playbook whose second run still reports changed. If no module fits, use shell with creates, changed_when or failed_when so the task still tells the truth."},
  {"title": "Targeting all hosts without checking the pattern",
   "wrong": r'''hosts: all''',
   "right": r'''hosts: web:&staging     # and --list-hosts before you run it''',
   "why": "A host pattern decides the blast radius, and Ansible will happily apply a change to every host it can reach and report success. A default inventory path makes this worse, because the dangerous run is also the shortest command. You find it as a change on machines nobody intended to touch, discovered later. Keep production in a separate inventory, run --list-hosts before anything that mutates, and put a confirmation guard in the play for production."},
  {"title": "A shell task that always reports changed",
   "wrong": r'''- ansible.builtin.shell: systemctl restart app''',
   "right": r'''- ansible.builtin.service:
    name: app
    state: restarted
  # or, for a command with no module: changed_when: false''',
   "why": "Every shell task reports changed unless told otherwise, and a change notifies handlers, so a task that is really a no-op restarts a service on every run and takes the site down briefly each time. It also hides real changes in a wall of noise. You find it as a nightly reload, or as changed=1 on a run where nothing should have happened. Prefer the module, and where there is none, set changed_when from the command's own output."},
  {"title": "Printing a secret with a debug task",
   "wrong": r'''- ansible.builtin.debug:
    var: db_password''',
   "right": r'''- ansible.builtin.debug:
    msg: "password length {{ db_password | length }}"
  no_log: true''',
   "why": "A debug task, a verbose run, or a task that fails and dumps its arguments puts the decrypted value into the console and into whatever collects the output. Vault protects the secret at rest and does nothing once it is decrypted on the control machine. You find it as a secret in a CI log, which is a rotation and an incident rather than a fix. Never debug a secret's value, set no_log on the tasks that handle it, and treat any logged secret as leaked."},
  {"title": "Pinning nothing",
   "wrong": r'''# requirements.yml with a collection name and no version''',
   "right": r'''collections:
  - name: community.general
    version: 9.1.0''',
   "why": "A collection or a role installed without a version resolves to whatever is newest on the day it is installed, so the same playbook produces different behaviour in two environments and after an unrelated release. The failure appears as a module argument that no longer exists, in a run nobody changed. You find it as a playbook that works on one control machine and not another. Pin versions in requirements.yml, install from the lockfile, and upgrade deliberately."},
 ],
 "interview": [
  {"q": "How does Ansible work without an agent?",
   "a": "The control machine opens an SSH connection to each host, copies a small module written in Python, runs it with the host's own interpreter, and reads JSON back. Nothing is installed permanently and there is no server to keep running, so the setup cost is a working SSH key. The trade is that everything depends on SSH and on the host having a usable Python, and that a run is a sequence of round trips rather than a daemon doing work in parallel with its own state. That is why a hundred hosts is fine and a few thousand is slow."},
  {"q": "What does idempotent mean for an Ansible task, and why does it matter more than anything else?",
   "a": "Running the task twice leaves the same state as running it once. It matters because every operational use of a playbook depends on it: a scheduled run, a run after a failure, a run on a machine whose history you do not know. If tasks are idempotent, all of those are safe and the playbook describes a state. If they are not, each run is a script with side effects and you have to reason about what happened before. The test is trivial and almost nobody runs it: apply twice, and the second run should report changed=0."},
  {"q": "When is a shell task acceptable?",
   "a": "When no module expresses the state, which is rarer than people think. Then it is acceptable only with one of the guards: creates, so the task does not run if its output exists, changed_when, so the task reports the truth about whether it changed anything, or failed_when, so an exit code means what you say it means. Without those, the task always reports changed, notifies handlers, and cannot be run twice, which breaks the model for everything downstream of it."},
  {"q": "A variable has the wrong value. How do you find where it comes from?",
   "a": "Print it and print the inventory's view of the host, because the answer is a precedence question and not a search problem. `ansible-inventory --host` shows what the inventory resolves, and a debug task in the play shows what the play sees. Then the order: role defaults, then inventory group_vars, then host_vars, then play vars, then task vars, then extra vars. The usual cause is an extra var left in a wrapper script, or a value set in both group_vars and a role default where the person editing believed the other one won."},
  {"q": "What is a handler for, and what goes wrong with them?",
   "a": "A handler runs once at the end of a play, only if a task notified it, which is how a config change becomes a single service reload instead of one per task. What goes wrong is a template that changes on every run, so the handler fires every time and the service reloads nightly. The other failure is a handler that fails at the end, after every other task has already been applied, so the play ends red with the system in the new state and the service not restarted. That is why the config file is validated before it is installed, with the module's validate option."},
  {"q": "How do you structure playbooks for a fleet with several environments?",
   "a": "One repository, one set of roles, and an inventory per environment with group_vars and host_vars holding the differences. The roles contain no environment values, only defaults that the inventory overrides. Production is a separate inventory chosen explicitly on the command line, never a default, and a production run needs a deliberate confirmation. Dynamic inventories where the cloud is the source of truth, so the inventory cannot be stale. And one playbook per unit of change, so a run does one thing rather than reconciling the whole estate."},
  {"q": "How do you test an Ansible role?",
   "a": "Three levels. A lint pass, which catches the mechanical mistakes. An idempotency test, which applies the role twice and asserts the second run changes nothing. And a container test, where the role runs against a fresh image and then the assertions check the resulting state: the service is running, the port answers, the file has the right mode. Molecule does all three if the team wants a framework. What I do not accept as a test is a playbook that ran successfully once on a real machine, because that proves syntax and not behaviour."},
  {"q": "How do you manage secrets with Ansible?",
   "a": "Vault for things that must live in the repository, split per environment so one password does not open everything, and an external secret manager with a lookup for the values that should never be in git at all. Then the discipline around it: no_log on every task that touches a secret, no debug of a secret's value, and a vault password that is held by the people who need it rather than shared by everyone with CI access. And rotation: anything that has ever been printed in a log is leaked, and the fix is a rotation, not a deletion."},
  {"q": "Why is Ansible slow at scale, and what do you do about it?",
   "a": "Each task is an SSH round trip per host, and the Python start up on the host is part of the cost, so a play with forty tasks against a thousand hosts is forty thousand connections. The levers are forks to raise the parallelism, pipelining and control persist to cut the per task overhead, fact caching so facts are not gathered on every run, and the big one: fewer tasks. Roles that do one thing per task with a module are much faster than a role that shells out ten times. Above a few thousand hosts the honest answer is that a pull based system is a better fit than SSH from one control machine."},
  {"q": "Design the configuration management for 200 servers across three environments.",
   "a": "One repository with roles per service and an inventory per environment. Roles carry defaults only; the environments differ through group_vars. Production is explicit on the command line with a confirmation variable, and staging is the default for anyone experimenting. Dynamic inventory from the cloud provider, tagged by environment and role, so a host cannot be in two places. A base role for users, SSH, logging and the monitoring agent, applied to every host, then service roles on top. Every role has a lint pass, a double run idempotency check, and a container test that asserts the resulting state. Secrets in a vault per environment, the highest value ones in a secret manager. And a scheduled run in check mode that reports drift, so the fleet's divergence is a report rather than a surprise."},
  {"q": "How do you prove a playbook is idempotent?",
   "a": "Run it twice: the second run must report changed=0. Rehearse first with --check --diff on a canary host, and treat proposed changes on a converged host as a bug in the play. A command task needs changed_when, or it reports changed every time and the test means nothing."},
  {"q": "A shell task always reports changed. What do you do?",
   "a": "Register the result and set changed_when from the output you can inspect, and failed_when from the condition that means failure rather than the exit code. Better still, replace the shell task with a module that knows what changed."},
  {"q": "How do you deploy sixty hosts without an outage?",
   "a": "serial in batches, a health check inside each batch, and max_fail_percentage to stop the rollout when a batch fails. Drain the host before the restart and return it after the check passes, so a bad release costs a fraction of capacity."},
  {"q": "When do you set gather_facts to false?",
   "a": "When the play does not read facts, because gathering costs time on every host in every play. For large inventories, gather once with fact caching instead, and prefer explicit facts from your own system of record where the answer matters."},
  {"q": "Ansible is slow on a 200 host inventory. Where do you look?",
   "a": "Forks first, then pipelining with SSH connection reuse, then fact gathering and caching. Measure with the profile callback, because time spent in a long shell task is not a parallelism problem and more forks will not fix it."},
 ],
 "practice": [
  {"task": "Write a role that installs and configures a service, and prove it is idempotent.",
   "good": "A role with tasks, a template, a handler, and defaults that the inventory can override. A handler that reloads the service only when the config changed. And the proof: two consecutive runs where the second reports changed=0, captured as output, plus the run against a fresh container so the role is not relying on the machine's history."},
  {"task": "Take a shell-heavy playbook and replace every shell task that a module can express.",
   "good": "Each replacement named with the state it asserts, not the command it runs. The remaining shell tasks each carrying creates, changed_when or failed_when, with a comment saying why no module fits. And the double run before and after, showing changed counts dropping to zero."},
  {"task": "Split one shared vault into per-environment secrets and remove the highest value values from the repository entirely.",
   "good": "A vault per environment, each with its own password, and the most sensitive values read at run time from a secret manager with no_log on the tasks. A list of what was rotated and when. And a check in the role's tests that a task handling a secret has no_log set, so the next one is caught in review."},
 ],
 "next": [
  ["Ansible documentation: playbooks, roles and best practices", "https://docs.ansible.com/ansible/latest/playbook_guide/index.html"],
  ["Ansible documentation: inventory and patterns", "https://docs.ansible.com/ansible/latest/inventory_guide/intro_patterns.html"],
  ["Ansible documentation: using vault to encrypt content", "https://docs.ansible.com/ansible/latest/vault_guide/index.html"],
  ["Ansible Lint and Molecule: testing roles", "https://ansible.readthedocs.io/projects/molecule/"],
 ],
}
COMPANY = [{
 "title": "Sixty servers managed from a wiki page",
 "context": "A SaaS company with 60 VMs and four engineers keeps its server configuration in a wiki page of commands. A certificate expires on every machine at once, the fix takes a weekend of SSH sessions, and the post mortem asks for configuration management. The estate is on one cloud, Ubuntu everywhere, and nothing is containerised yet.",
 "flow": [
  {"step": "Start with a base role applied to every host, because users, SSH and logging are the drift that hurts first",
   "code": r'''- hosts: all
  become: true
  roles:
    - base          # users, sshd config, ntp, log shipping
    - monitoring    # the agent, with the host's tags as labels''',
   "lang": "yaml"},
  {"step": "Inventory from the cloud provider rather than a file, so a host cannot exist without being managed",
   "code": r'''# inventories/production/aws_ec2.yml
plugin: amazon.aws.aws_ec2
regions: [ap-south-1]
keyed_groups:
  - key: tags.Role
    prefix: role
  - key: tags.Env
    prefix: env''',
   "lang": "yaml"},
  {"step": "One role per service, with the config as a template and a handler that only reloads when it changed",
   "code": r'''- name: the app config is current
  ansible.builtin.template:
    src: app.env.j2
    dest: /etc/app/app.env
    mode: "0600"
  notify: restart app

- name: reload the app when the config changed
  ansible.builtin.service:
    name: app
    state: restarted''',
   "lang": "yaml"},
  {"step": "Prove idempotency before the role is allowed into production, because a playbook that cannot be run twice is a script",
   "code": r'''ansible-playbook -i inventories/production site.yml --limit 'role_web[0]'
ansible-playbook -i inventories/production site.yml --limit 'role_web[0]'   # changed=0''',
   "lang": "bash"},
  {"step": "Put the certificate renewal in the same system, so the thing that caused the incident is the thing that is automated",
   "code": r'''- name: certificates are current
  ansible.builtin.command:
    cmd: certbot renew --quiet
  changed_when: false          # renew reports nothing when there is nothing to do
  notify: reload nginx''',
   "lang": "yaml"},
 ],
 "failures": [
  {"what": "The nightly playbook reloaded nginx on all 60 hosts and the site blipped every night at 02:00",
   "why": "A template included a generation timestamp, so the file differed on every run, the task reported changed, and the handler reloaded nginx. Nobody connected the nightly blip to the playbook because the playbook reported success.",
   "fix": "The timestamp was removed, the double run became a required check in the pipeline (second run must report changed=0), and the template now includes the commit sha, which only changes when it should."},
  {"what": "An engineer fixed a staging setting and applied it to production",
   "why": "The playbook defaulted to the production inventory when no path was given, and the run reported success. The setting was valid in both environments, so nothing failed and the difference appeared days later as production behaving like staging.",
   "fix": "The default inventory was removed so a run without an explicit inventory fails, production runs require a confirmation variable, and --list-hosts is printed by the wrapper script before every apply."},
 ],
 "question": "What would you automate first in this estate, and what would you deliberately leave manual for now?",
}, {
 "title": "A network team that could not install agents",
 "context": "A media company's network team manages 300 switches and firewalls. The vendor platforms do not allow third party agents, and the team's change process is a spreadsheet and a series of console sessions. Ansible is chosen because it needs nothing on the target, and because there are network modules that speak the platforms' own APIs.",
 "flow": [
  {"step": "Use the network modules rather than SSH, because a switch is not a Linux host with Python",
   "code": r'''- hosts: switches
  gather_facts: false
  connection: network_cli
  tasks:
    - name: the management vlan is present
      cisco.ios.ios_vlan:
        vlan_id: 40
        name: mgmt''',
   "lang": "yaml"},
  {"step": "Keep a pre-change config backup in the same play, so every change has the config it replaced",
   "code": r'''- name: capture the running config before the change
  cisco.ios.ios_command:
    commands: show running-config
  register: before

- name: store it where the change record lives
  ansible.builtin.copy:
    content: "{{ before.stdout[0] }}"
    dest: "backups/{{ inventory_hostname }}/{{ lookup('pipe','date +%Y%m%dT%H%M') }}.cfg"
  delegate_to: localhost''',
   "lang": "yaml"},
  {"step": "Run in check mode first, every time, because a wrong VLAN on a switch is an outage with a physical dimension",
   "code": r'''ansible-playbook -i inventories/network site.yml --check --diff''',
   "lang": "bash"},
  {"step": "Roll out in batches defined by the topology, not by hostname order, so a failure cannot take out both sides of a link",
   "code": r'''ansible-playbook -i inventories/network site.yml --limit 'rack_a:&!uplink' --forks 5
# then the second half, only after the first is verified''',
   "lang": "bash"},
  {"step": "Make the change process produce the playbook run as its evidence, so the spreadsheet becomes the output rather than the record",
   "code": r'''# change record: the playbook, the --check diff, the run output, the backup path
# one artefact per change, generated by the run instead of typed afterwards''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "A VLAN change applied to 300 switches in one run, and a misconfigured uplink took a site offline",
   "why": "The play targeted a group that included both sides of every uplink, and it ran with the default forks against the whole group. The change itself was correct on the access switches and wrong on two uplinks, and the run had no batching and no check mode step.",
   "fix": "Rollouts are now batched by topology with an explicit limit, check mode and diff are mandatory before apply, and the uplink group is excluded from access layer changes by pattern rather than by memory."},
  {"what": "A configuration change was applied and the previous configuration was not recoverable",
   "why": "The team's process captured a backup by hand, and the person making the change was in a console session, not the playbook. The playbook had no backup step, so the change record was a spreadsheet row with no config attached.",
   "fix": "The backup is a task in the play, written to the change record's path with a timestamp, and the run fails if the backup task fails."},
 ],
 "question": "How would you decide which network changes are safe to automate and which still need a human in a console?",
}]
PROJECTS = [
 {"title": "A base role applied to every host, with an idempotency test",
  "brief": "Write the role every server gets: users, SSH hardening, time sync, log shipping. Prove it is safe to run twice and against a fresh container.",
  "time": "A weekend.",
  "stack": "Ansible, Docker or a VM, ansible-lint, Molecule if you want the framework.",
  "steps": [
   {"text": "Write the tasks as states, one module per fact, with no shell.",
    "code": r'''- name: the deploy user exists with the right key
  ansible.builtin.user:
    name: deploy
    groups: sudo
    shell: /bin/bash
- name: the sshd config is current
  ansible.builtin.template:
    src: sshd_config.j2
    dest: /etc/ssh/sshd_config
    mode: "0600"
    validate: /usr/sbin/sshd -t -f %s
  notify: reload sshd''',
    "lang": "yaml"},
   {"text": "Run it against a fresh container, which is the only way to know it does not depend on the host's history.",
    "code": r'''docker run -d --name base-test ubuntu:24.04 sleep infinity
ansible-playbook -i 'base-test,' -c docker playbook.yml''',
    "lang": "bash"},
   {"text": "Run it twice and assert the second run changes nothing.",
    "code": r'''ansible-playbook -i 'base-test,' -c docker playbook.yml | tail -3
# first run: changed=6, failed=0
# second run: changed=0, failed=0''',
    "lang": "bash"},
   {"text": "Assert the resulting state, not just the exit code: the user exists, sshd refuses passwords, the clock is synced.",
    "code": r'''- name: password auth is off
  ansible.builtin.command: sshd -T
  register: sshd
  changed_when: false
  failed_when: "'passwordauthentication no' not in sshd.stdout"''',
    "lang": "yaml"},
  ],
  "done": ["A role with no shell tasks", "A run against a fresh container", "A second run reporting changed=0",
           "Assertions on the resulting state", "ansible-lint clean"],
  "learn": "That a role which only works on a machine you have already configured is not a role, and that the second run is the test that proves it."},
 {"title": "Replace a shell-heavy playbook with modules",
  "brief": "Take a playbook full of shell commands, replace everything a module can express, and keep the rest honest with creates, changed_when and failed_when.",
  "time": "An evening.",
  "stack": "Ansible, a test VM, git.",
  "steps": [
   {"text": "Record the before: changed count per run, and the second run's output.",
    "code": r'''ansible-playbook site.yml | tail -2     # changed=23, failed=0
ansible-playbook site.yml | tail -2     # changed=23 again -> nothing is idempotent''',
    "lang": "bash"},
   {"text": "Replace appends and edits with lineinfile, blockinfile and template.",
    "code": r'''- ansible.builtin.lineinfile:
    path: /etc/sysctl.conf
    line: 'vm.swappiness=10\'''',
    "lang": "yaml"},
   {"text": "Replace service and package calls with their modules, and guard the rest.",
    "code": r'''- ansible.builtin.shell: /opt/app/install.sh
  args:
    creates: /opt/app/bin/app        # only runs when the output is absent''',
    "lang": "yaml"},
   {"text": "Re-run and compare, and put the double run in CI so it cannot regress.",
    "code": r'''ansible-playbook site.yml | tail -2     # changed=7
ansible-playbook site.yml | tail -2     # changed=0''',
    "lang": "bash"},
  ],
  "done": ["A before and after changed count", "Shell tasks replaced or guarded", "A second run reporting changed=0",
           "A CI job that fails when the second run changes anything"],
  "learn": "That idempotency is mostly a vocabulary problem: once you know the module, the shell command stops being tempting."},
 {"title": "Secrets split per environment, with nothing sensitive in git",
  "brief": "Take a repository with one vault and one shared password, split it per environment, and move the highest value secrets to a secret manager read at run time.",
  "time": "A weekend.",
  "stack": "Ansible Vault, a secret manager or a local Vault dev server, CI.",
  "steps": [
   {"text": "Inventory what is in the vault and classify it: config secrets, credentials, keys.",
    "code": r'''ansible-vault view inventories/production/group_vars/all/vault.yml | grep -c ':'
# 14 values: 6 tokens, 4 passwords, 4 keys''',
    "lang": "bash"},
   {"text": "Split by environment, so staging's password cannot open production.",
    "code": r'''# inventories/staging/group_vars/all/vault.yml   -> staging vault id
# inventories/production/group_vars/all/vault.yml -> production vault id
ansible-playbook site.yml --vault-id production@prompt''',
    "lang": "bash"},
   {"text": "Read the highest value values at run time, and keep them out of the repository.",
    "code": r'''- ansible.builtin.set_fact:
    db_password: "{{ lookup('community.hashi_vault.vault_kv2_get', 'db/prod')['secret']['password'] }}"
  no_log: true''',
    "lang": "yaml"},
   {"text": "Rotate everything the old shared password could reach, and record the rotation.",
    "code": r'''# rotate, update the store, note the date in the credential's description,
# and purge the old build logs that could contain the values''',
    "lang": "bash"},
  ],
  "done": ["An inventory of vault contents", "One vault per environment", "Sensitive values read at run time with no_log",
           "Rotation completed and recorded", "A test that fails a task handling a secret without no_log"],
  "learn": "That the vault password is the whole security boundary, so where it lives matters more than how strong the encryption is."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "practical", "debugging",
 "practical", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "The agentless model: SSH, inventory, and a play that is just YAML": {
  "svg": chain([
   {"t": "Inventory", "s": "the hosts, their groups, and the variables per group", "f": "fails here: a default inventory path means the dangerous run is the shortest command"},
   {"t": "Pattern", "s": "which hosts this play targets, resolved before anything runs", "f": "fails here: the pattern matches more than intended and the run reports success"},
   {"t": "Connection", "s": "SSH with the control machine's credentials", "f": "fails here: one shared key on the control machine is the whole security boundary"},
   {"t": "Module transfer", "s": "a small Python program copied to the host and run", "f": "fails here: the host has no usable Python, so every task fails for a reason unrelated to the task"},
   {"t": "Task", "s": "a module with arguments that checks state before changing it", "f": "fails here: a shell task cannot check state, so it changes something every run"},
   {"t": "Result", "s": "JSON back to the control machine, aggregated into a report", "f": "fails here: a failure on host 57 of 60 stops the play unless the strategy allows otherwise"},
  ]),
  "caption": "The path of one task across the SSH boundary, and where it goes wrong.",
  "steps": steps(
   ("Inventory", "names the hosts and the groups that carry the environment's variables", "a static file or a dynamic inventory from the cloud provider", "an implicit default inventory means the command that touches production is the one you type when you are in a hurry"),
   ("Pattern", "decides the blast radius of the play, before any task runs", "a host pattern resolved to a list", "a pattern that is broader than intended applies the change everywhere and reports success, so the mistake is only visible as a later behaviour change"),
   ("Connection", "carries every action over SSH from one control machine", "a session per host, with the control machine's key", "one shared key on the control machine means anyone who can run the playbook has root on the estate, which is the boundary rather than a detail"),
   ("Module transfer", "delivers the code that will do the work, without leaving an agent behind", "a temporary module on the host's filesystem", "a host without a usable Python fails every task with an error that says nothing about the actual change"),
   ("Task", "asserts a state and reports whether it had to change anything", "a module result with changed, failed and a diff", "a shell task has no notion of current state, so it reports changed on every run, notifies handlers, and cannot be applied twice safely"),
   ("Result", "comes back as structured data the play reacts to", "per host results, and a summary at the end", "a failure partway through a serial play leaves the fleet half configured, and without serial the whole group changes before anyone sees the first failure"),
  ),
 },
 "Idempotency: the contract that makes a second run safe": {
  "svg": chain([
   {"t": "Desired state", "s": "what the task says the machine should look like", "f": "fails here: the task describes a command, so there is no state to compare against"},
   {"t": "Current state", "s": "what the module reads from the host before doing anything", "f": "fails here: the check reads a path the task itself has not created yet"},
   {"t": "Decide", "s": "change, or report ok and do nothing", "f": "fails here: a template with a timestamp is always different, so the answer is always change"},
   {"t": "Apply", "s": "the smallest change that reaches the desired state", "f": "fails here: a task that appends instead of replacing accumulates on every run"},
   {"t": "Report", "s": "changed or ok, which is the evidence the run was safe", "f": "fails here: a shell task reports changed regardless, hiding the real changes in noise"},
   {"t": "Second run", "s": "changed=0, which is the property proved rather than assumed", "f": "fails here: nobody runs it twice, so the property is a belief"},
  ]),
  "caption": "How a module stays idempotent, and the six places that break it.",
  "steps": steps(
   ("Desired state", "is what the playbook declares, in terms of a resource rather than a command", "a module name and its arguments", "a task written as a command has no state to compare, so it can only run and report, which is how a playbook becomes a script"),
   ("Current state", "is read from the host by the module, before it changes anything", "a probe of the file, package, service or user", "a check that depends on something an earlier task creates makes the first run fail and the second succeed, which hides a real ordering bug"),
   ("Decide", "compares the two and does nothing when they already match", "changed, or ok", "a template with a timestamp or a random value never matches, so the task changes the file and notifies the handler on every single run"),
   ("Apply", "makes the smallest change that closes the gap", "the file written, the package installed, the service started", "an append through a shell task adds a line per run, and the file grows until someone reads it and finds forty copies"),
   ("Report", "tells the truth about whether anything changed, which is what handlers and CI depend on", "changed=0 or changed=n in the run summary", "a shell task reports changed every time, so the summary is noise, handlers fire unnecessarily, and a real change is impossible to spot"),
   ("Second run", "is the test that turns the property from a claim into evidence", "the same playbook applied twice, with changed=0 the second time", "without the double run in CI, an idempotency bug ships and is discovered as a nightly service reload nobody can explain"),
  ),
 },
}}

VIDEOS = {
 "The agentless model: SSH, inventory, and a play that is just YAML": {
  "id": "EcnqJbxBcM0", "title": "Ansible Full Course | Ansible Tutorial For Beginners | Learn Ansible Step By Step",
  "channel": "Simplilearn", "length": "40:42", "views": "478,742",
  "why": "A single pass from install to a working playbook against real hosts, which is the fastest way to see the SSH model rather than read about it. The most watched course here, and it stays practical.",
 },
 "Inventory and patterns: which hosts a play actually reaches": {
  "id": "CMB5GCexb84", "title": "Ansible for Complete Beginners: Creating Your First Playbook",
  "channel": "Learn Linux TV", "length": "26:22", "views": "48,842",
  "why": "Builds an inventory and targets it, so the host pattern is shown as a thing you type and see resolved. Calm pacing, and it covers the failure mode of targeting a group you did not mean.",
 },
 "Playbooks, tasks and modules: the vocabulary, and why shell is last": {
  "id": "p9bda0-TIRc", "title": "Ansible Playbook Basics - FINALLY Explained Clearly!",
  "channel": "Alta3 Research", "length": "12:33", "views": "106,869",
  "why": "Explains the task and module structure in twelve minutes without a lab setup, which is the right length for the vocabulary. The most watched short explainer on this list.",
 },
 "Idempotency: the contract that makes a second run safe": {
  "id": "t6lFlOidug0", "title": "Ansible Idempotency Explained | Stop Duplicate Task Errors in 2026",
  "channel": "LearnITGuide Tutorials", "length": "6:22", "views": "193",
  "why": "Six minutes on exactly the property this concept is about, including why a shell task breaks it. A very small channel at under two hundred views, and it is the only short video I found that treats idempotency as the subject rather than a footnote.",
 },
 "Variables, facts and precedence: why your variable is not the one you set": {
  "id": "ZnOf-GSpxlA", "title": "Ansible Tutorial for Beginners | Commands -> Playbooks -> Roles -> Real Project",
  "channel": "Naveen Tech Hub", "length": "19:53", "views": "810",
  "why": "Walks from commands to a real project with variables and roles, which is where precedence problems actually appear. Under a thousand views, and the progression is what makes the variable scoping visible.",
 },
 "Templates and handlers: files that change, and the restart that follows": {
  "id": "fiOAwScNJ6I", "title": "What Are Handlers in Ansible? (Beginner-Friendly Demo + Use Cases)",
  "channel": "Alta3 Research", "length": "3:39", "views": "3,217",
  "why": "Three minutes on handlers with a demo, which is the mechanism that connects a config change to a service restart. Short enough to watch before writing your first notify.",
 },
 "Roles and collections: packaging a playbook you can reuse": {
  "id": "JFweg2dUvqM", "title": "Ansible 101 - Episode 6 - Ansible Vault and Roles",
  "channel": "Jeff Geerling", "length": "1:02:30", "views": "89,732",
  "why": "From the person whose Ansible book most of the ecosystem learned from, covering roles and vault in the same session, which is how they are used together in practice. An hour, and the role layout section is the part to keep.",
 },
 "Vault and secrets: what encryption at rest does not protect": {
  "id": "BBTadK3cAww", "title": "Ansible Vault Tutorial | How to use Ansible Vault in Playbook",
  "channel": "Roger Perkin", "length": "8:38", "views": "31,983",
  "why": "Eight minutes on encrypting files and single values, including using them in a playbook, which is the mechanics this concept needs. It does not cover the key management problem, which is the part to think about afterwards.",
 },
}
