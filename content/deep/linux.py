# -*- coding: utf-8 -*-
"""Deep page: Linux."""
from diagrams import chain, steps

PAGE = {
 'title': 'Linux',
 'standfirst': 'The machine is not slow, the disk is not full and the service is not down. Here is how to find out which of those is true.',
 'what': {
  'plain': 'Linux is a process scheduler, a memory manager, a filesystem and a network stack behind one set of tools. Almost every production incident on a server is one of five questions: is the process running, is it using CPU, is it waiting on disk, is memory exhausted, or is the network path broken. Each has two or three commands that answer it in seconds, and the skill is knowing which command answers which question, and reading the output without guessing.',
  'picture': 'A service is "slow". Someone restarts it, it is fast for an hour, then slow again. Nobody looks at the disk, where a log file is growing and the filesystem is at ninety-eight percent, so every write is competing for the last few blocks. The restart cleared a page cache that was hiding the problem, and the cause was a log rotation that had never been configured.',
  'aside': 'The habit that makes you fast on a box: read before you change. uptime, df, free, ss and journalctl answer most of what an incident needs, and none of them modifies anything.',
 },
 'why': {
  'problem': 'Every service eventually runs on a machine, and the failure modes of that machine are not visible from the application. A container that is killed at random, a deploy that cannot write a file, a connection that hangs for exactly thirty seconds: the answer is in the kernel and the tools that read it, and without them you are changing things to see what happens.',
  'before': 'Before containers and managed platforms, an engineer knew their box: which logs, which user, which mount. That knowledge is now often missing while the same failures remain, which is why "restart it and see" has become the most common diagnostic technique on servers.',
  'aside': 'What you accept: the tools are terse, their output is dense, and some of them need practice to read. The reward is that you stop guessing, and a five-minute investigation replaces an hour of restarts.',
 },
 'concepts': [
  {'name': 'Processes, signals and what kill actually does',
   'body': 'Every process has a parent, a state, a priority and a set of open files, and the state is the interesting part: R is running, S is sleeping, D is uninterruptible sleep waiting on IO, Z is a zombie waiting to be reaped. A process in D state does not respond to SIGKILL, which is why "kill -9 does nothing" is almost always a disk problem. Signals are requests: SIGTERM asks the process to shut down cleanly, SIGKILL cannot be caught, and SIGHUP traditionally means reload. Graceful shutdown is the process handling SIGTERM and finishing its work before the timeout escalates.',
   'lang': 'bash',
   'code': """ps -eo pid,ppid,stat,pcpu,pmem,etime,comm --sort=-pcpu | head
# STAT D means waiting on IO: kill -9 will not help, look at the disk

kill -TERM 1234     # ask it to finish
sleep 30; kill -0 1234 2>/dev/null && kill -KILL 1234   # escalate, bounded

# A zombie is a child its parent has not reaped: look at the parent, not the zombie
ps -eo stat,pid,ppid,comm | awk '$1 ~ /Z/'"""},
  {'name': 'File permissions, ownership and umask',
   'body': 'Every file has an owner, a group, and three sets of permission bits for each: read, write, execute, shown in that order. A directory needs execute to be entered, which is why a directory can be readable and still unusable. The setuid and sticky bits are the two that surprise people: setuid on a binary runs it as the file owner, and the sticky bit on a shared directory stops users deleting each other\'s files. The umask decides what a new file gets by default, and it is the reason a script creating a key file ends up world-readable.',
   'lang': 'bash',
   'code': """ls -l /etc/shadow          # -rw-r----- root shadow
stat -c '%A %U:%G %n' /var/www

chmod 750 /srv/app          # owner rwx, group r-x, other nothing
chmod g+s /srv/shared       # new files inherit the group
chmod +t /tmp               # sticky: only the owner can delete

umask 027                   # new files 640, new dirs 750
# Set it before writing a secret, not after"""},
  {'name': 'systemd: units, restart policy and reading the journal',
   'body': 'systemd starts services, and a unit file describes how: what to run, as which user, what it depends on, and what to do when it exits. The restart policy is the part that decides whether a crash becomes an outage: Restart=always with a delay and a burst limit recovers from a crash and refuses to spin forever on a broken binary. The journal holds the service output, and the useful commands are the ones that filter by unit and by time rather than the ones that dump everything.',
   'lang': 'ini',
   'code': """[Unit]
Description=orders api
After=network-online.target

[Service]
User=app
ExecStart=/srv/app/orders --config /etc/orders.yaml
Restart=always
RestartSec=2
StartLimitBurst=5
StartLimitIntervalSec=60
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target"""},
  {'name': 'Disks, inodes and where the space went',
   'body': 'Two numbers matter and they are different: blocks used, which is what df reports, and inodes used, which is how many files exist. A filesystem can have free space and no inodes, and then no new file can be created while every write to an existing file succeeds. A deleted file that a process still holds open keeps its blocks until the process exits, which is why df shows a full disk and du cannot find the space. The routine is df first, then du with a depth limit, then lsof for deleted files still open.',
   'lang': 'bash',
   'code': """df -h; df -i                       # blocks and inodes, both can be full

du -xh --max-depth=1 /var | sort -h | tail
# a deleted file held open: space used, no path to find it
lsof +L1 2>/dev/null | head          # or: lsof | grep deleted

# and the log that grew: rotate it rather than delete it under a live process
logrotate -d /etc/logrotate.conf"""},
  {'name': 'Memory: page cache, swap and the OOM killer',
   'body': 'Linux uses free memory for the page cache, so "free" memory being low is normal and not a problem. What matters is available memory, swap in and out, and whether the kernel has started killing processes. The OOM killer chooses a victim by score and kills it, which in a container looks like a process that vanished with no application error. A process whose resident memory grows steadily is a leak; a process whose resident memory is large but stable is usually just doing its job.',
   'lang': 'bash',
   'code': """free -h            # look at available, not free
vmstat 1 5         # si/so nonzero: swapping, which is the real problem
dmesg -T | grep -i -E 'oom|killed process'
cat /proc/meminfo | grep -E 'MemAvailable|SwapTotal|Dirty'

# per process, sorted by resident set
ps -eo pid,rss,vsz,comm --sort=-rss | head"""},
  {'name': 'Networking: reading a socket and a packet',
   'body': 'Most "the network is down" incidents are a listener that is not listening, a firewall rule, or a DNS answer that is wrong. The first command is ss, which shows listening sockets and established connections with their queues: a large receive queue means the application is not reading fast enough. tcpdump answers whether packets arrive at all, which separates a network problem from an application one. dig answers whether the name resolves and to what, and that is where a surprising number of failures live.',
   'lang': 'bash',
   'code': """ss -lntp                       # who is listening, on which port
ss -tn state established '( sport = :5432 )' | head
# Recv-Q growing: the app is not reading. Send-Q growing: the peer is not.

dig +short api.internal @10.0.0.2
tcpdump -ni eth0 port 5432 -c 20   # did the packet arrive at all?"""},
  {'name': 'Logs: journald, syslog and rotation',
   'body': 'There are two log paths on a modern box: the journal, which captures unit output and kernel messages with structured metadata, and plain files under /var/log for anything that writes its own. Reading them is a matter of filtering by time and unit, because the useful question is always "what happened around 14:02". Rotation is what stops logs from becoming the disk incident: size and count limits, compression, and a policy for what happens if the writer holds the file open. journald has its own limits in journald.conf, and a box can lose logs to them silently.',
   'lang': 'bash',
   'code': """journalctl -u orders --since '14:00' --until '14:10' -o short-iso
journalctl -p err -b --no-pager | tail -40
journalctl --disk-usage; journalctl --vacuum-time=7d

# A log that must not fill the disk
/var/log/app/*.log {
  daily rotate 7 compress missingok notifempty copytruncate
}"""},
  {'name': 'Shell discipline: set -euo pipefail and the traps',
   'body': 'A shell script that ignores failures is a script that half-succeeds, and half-succeeded deploys are worse than failed ones. set -e stops on an error, set -u stops on an unset variable, and pipefail makes a failure anywhere in a pipeline count. A trap runs cleanup on exit, which is how a temporary directory or a lock file gets removed even when the script dies. The remaining discipline is quoting every variable, because an unquoted empty variable turns a command into something else entirely.',
   'lang': 'bash',
   'code': """#!/usr/bin/env bash
set -euo pipefail
IFS=$'\\n\\t'

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT INT TERM

for f in "${files[@]:-}"; do
  [[ -f $f ]] || { echo "missing: $f" >&2; exit 1; }
  cp -- "$f" "$tmp/"
done"""},
 ],
 'worked': [
  {'title': 'The service that could not be killed',
   'problem': 'A worker stops processing. The on-call engineer runs kill -9, the process stays, and the next attempt does the same. The service manager keeps it in "deactivating" and the box load average is climbing.',
   'steps': [
    {'text': 'Read the process state before killing anything again.',
     'code': """ps -o pid,stat,wchan,comm -p 8842
# STAT D, wchan: io_schedule"""},
    {'text': 'A D state means the process is blocked in the kernel on IO, where SIGKILL cannot reach it.',
     'code': """-- kill -9 is queued, not delivered, until the syscall returns"""},
    {'text': 'Look at the disk and the filesystem it is blocked on.',
     'code': """iostat -x 1 3
dmesg -T | tail -30      # IO errors, hung task messages"""},
    {'text': 'Fix the IO: a failing volume. Then the process exits on its own.',
     'code': """-- the pending SIGKILL is delivered as soon as the IO returns"""}],
   'final': 'A disk that was failing, found because the state was read instead of the signal being repeated. The rule: an unkillable process is an IO problem, not a process problem.'},
  {'title': 'The disk that was full with nothing on it',
   'problem': 'A deploy fails because the filesystem is full. du reports that /var is using two gigabytes on a forty-gigabyte disk. df says ninety-nine percent used. Both are right, and the missing space has no path.',
   'steps': [
    {'text': 'Check inodes as well as blocks: the second number people forget.',
     'code': """df -h /; df -i /"""},
    {'text': 'Find deleted files that a process still holds open.',
     'code': """lsof +L1 2>/dev/null | sort -k7 -n | tail"""},
    {'text': 'The largest entry is a log file deleted during an incident and still written by the app.',
     'code': """-- /var/log/app.log (deleted), 31 GB held by pid 2210"""},
    {'text': 'Truncate rather than delete, and configure rotation so it cannot recur.',
     'code': """truncate -s 0 /proc/2210/fd/3   # or restart the writer
logrotate -d /etc/logrotate.d/app"""}],
   'final': 'Space back without a reboot, and rotation configured. The lesson: df and du disagreeing means a deleted file still open, and the fix is at the file descriptor, not the path.'},
  {'title': 'The thirty-second hang that was DNS',
   'problem': 'An application calling a service by name takes exactly thirty seconds to fail, occasionally, and works on retry. No error appears in the application log until the timeout. The service it calls is healthy the whole time.',
   'steps': [
    {'text': 'Time the resolution separately from the connection.',
     'code': """time getent hosts api.internal
time dig +short api.internal"""},
    {'text': 'Resolution takes five seconds per attempt, and the resolver list has two servers.',
     'code': """cat /etc/resolv.conf      # two nameservers, one unreachable"""},
    {'text': 'The unreachable resolver is tried first and only times out after its own timeout.',
     'code': """-- options timeout:5 attempts:2 -> ten seconds before the good server"""},
    {'text': 'Remove the dead resolver and shorten the timeout, then confirm with a packet capture.',
     'code': """tcpdump -ni eth0 port 53 -c 10"""}],
   'final': 'A resolver entry removed, a five-second budget instead of thirty. The pattern to remember: a delay that is suspiciously round is a timeout, and a timeout on every call is a dependency that is not answering.'},
  {'title': 'The memory that was not a leak',
   'problem': 'A service is restarted nightly by a cron job because "memory keeps growing". Resident memory climbs to the container limit over a day, then the process is killed. The team assumes a leak and starts reading heap dumps.',
   'steps': [
    {'text': 'Check whether the growth is the process or the page cache.',
     'code': """free -h; cat /proc/meminfo | grep -E 'Cached|MemAvailable'"""},
    {'text': 'Look at the process over time, not once.',
     'code': """pidstat -r -p 1122 5 10   # RSS trend, and page faults"""},
    {'text': 'The growth is file-backed pages from reading a large index, which the kernel will reclaim under pressure.',
     'code': """-- RSS includes shared file pages; it is not all private memory"""},
    {'text': 'Set a container limit above the working set and remove the nightly restart.',
     'code': """-- and add an alert on OOM kills instead of a restart"""}],
   'final': 'No leak, a limit set too low, and a cron job that had been hiding the truth for months. The lesson: distinguish private memory from file-backed pages before believing in a leak.'},
 ],
 'mistakes': [
  {'title': 'Restarting before reading',
   'wrong': """systemctl restart app, then "it is fine now\"""",
   'right': """read uptime, df, free, ss and the journal first, then act""",
   'why': 'A restart destroys the evidence: the memory profile, the open sockets, the state of the process that was failing. You catch it by making the first five minutes of the runbook read-only, and by recording the output before any change.'},
  {'title': 'Using kill -9 as a first move',
   'wrong': """kill -9 on a process that has not been asked to stop""",
   'right': """SIGTERM, a bounded wait, then SIGKILL if it is still there""",
   'why': 'SIGKILL skips cleanup, leaves lock files, half-written files and unflushed buffers, and it cannot even reach a process stuck in IO. You catch it by noticing an unkillable process, which is the signal that the problem is below the process.'},
  {'title': 'Deleting a log file under a running process',
   'wrong': """rm /var/log/app.log when the disk is full""",
   'right': """truncate the file, or restart the writer, and configure rotation""",
   'why': 'The blocks stay allocated until the process closes the descriptor, so the disk stays full and the space is invisible to du. You catch it with df and du disagreeing, and with lsof for deleted files still open.'},
  {'title': 'Reading free memory instead of available memory',
   'wrong': """"free is 200 MB, we are out of memory\"""",
   'right': """read MemAvailable, swap activity, and the OOM log""",
   'why': 'The page cache uses free memory by design, so a low free number is healthy and acting on it leads to dropping caches and pointless restarts. You catch it by looking at available memory and by grepping the kernel log for OOM kills rather than watching a number.'},
  {'title': 'A shell script without set -euo pipefail',
   'wrong': """a deploy script that continues after a failed command""",
   'right': """set -euo pipefail, a trap for cleanup, and quoted variables""",
   'why': 'A script that ignores an error reports success for a half-applied change, which is the worst of both outcomes. You catch it by making the script fail on the first unexpected error in a dry run, and by checking the exit code of the whole script rather than reading its output.'},
 ],
 'interview': [
  {'q': 'A process is in D state and kill -9 does nothing. What is happening?',
   'a': 'D is uninterruptible sleep: the process is inside a kernel call, almost always waiting on IO. Signals are delivered when the process returns to user space, so SIGKILL is pending rather than ignored. The fix is at the IO layer: a failing disk, a hung NFS mount, a full device. Read dmesg and iostat rather than sending the signal again.'},
  {'q': 'How do you find what is using disk space?',
   'a': 'df first, to know which filesystem is full and whether it is blocks or inodes. Then du with a depth limit and one filesystem at a time, sorted. If df and du disagree, the space is held by a deleted file a process still has open, which lsof shows. Then check for large files a du walk would miss, and fix rotation so the same writer cannot fill it again.'},
  {'q': 'What is the difference between free memory and available memory?',
   'a': 'Free is memory used by nothing at all. Available is an estimate of what a new workload could get without swapping, which includes most of the page cache because the kernel can reclaim it. So a box with 200 MB free and 6 GB available is healthy. The signals that matter are swap in and out, and OOM kills in the kernel log.'},
  {'q': 'How does systemd decide to restart a service, and how do you stop it looping?',
   'a': 'Restart= with RestartSec= sets the policy and the delay, and StartLimitBurst with StartLimitIntervalSec caps how many starts are allowed in a window. Without the limit, a broken binary restarts forever and fills the journal. With it, the unit enters a failed state and stays there, which is a signal a human can act on. The journal then has the actual error from the last attempt.'},
  {'q': 'How would you find out why a connection to a service is failing?',
   'a': 'Resolve the name first with getent or dig, because DNS accounts for a lot of them. Then check the listener with ss, including whether the socket is bound to the address you expect. Then check the connection state and the queues with ss -tn. If nothing arrives, tcpdump on the interface tells you whether the packet reached the host, which separates a network or firewall problem from an application one.'},
  {'q': 'What does a file permission of 750 mean, and what does the sticky bit do?',
   'a': 'The owner has read, write and execute; the group has read and execute; everyone else has nothing. For a directory, execute means you can enter it and read means you can list it, so a directory can be traversable without being listable. The sticky bit on a shared directory means only the file owner, the directory owner or root can delete a file, which is how /tmp works.'},
  {'q': 'A container is being killed and the application log shows nothing. What do you check?',
   'a': 'The kernel log and the container exit code: an exit code of 137 is SIGKILL, which usually means the OOM killer or a memory limit. Check the cgroup memory limit against the actual working set, and distinguish private memory from file-backed pages. If it is not memory, check whether a liveness probe is failing and the runtime is restarting it, which also leaves no application error.'},
  {'q': 'How do you write a shell script that fails safely?',
   'a': 'set -euo pipefail, so an error, an unset variable or a failure inside a pipeline stops the script. A trap on EXIT for cleanup, so temporary files and locks are released on any path. Quote every variable, use arrays rather than word splitting, and check the exit status explicitly where the failure is expected. Then test the failure paths, not just the success path.'},
  {'q': 'Walk through diagnosing high load average with low CPU usage.',
   'a': 'Load average counts runnable and uninterruptible tasks, so a high load with idle CPU means tasks are blocked, usually on IO. Check iostat for disk latency and queue depth, check for processes in D state, check memory for swapping, and check whether a network filesystem is hanging. The CPU number is not the answer; the blocked tasks are.'},
  {'q': 'What would you check first on an unfamiliar box that is misbehaving?',
   'a': 'Five read-only commands: uptime for load and how long it has been up, df for blocks and inodes, free for available memory and swap, ss for listeners and queue growth, and journalctl -p err -b for what the machine has complained about since boot. That set answers most questions and modifies nothing, which matters because the first change destroys evidence.'},
 ],
 'practice': [
  {'task': 'A service on a box is slow every afternoon. Find the cause without restarting anything.',
   'good': 'Read the state first: uptime and load, iostat for disk latency, free for available memory and swap, ss for queue growth, and the journal around the time it starts. Then correlate with a cron job, a log rotation, a backup or a batch process that runs in the afternoon. Restarting removes the evidence, so it comes last, after the numbers are recorded.'},
  {'task': 'Write a systemd unit for a service that must survive a crash but not loop forever.',
   'good': 'A unit with the right User, ExecStart and After, Restart=always with RestartSec, and StartLimitBurst with StartLimitIntervalSec so a broken binary ends in a failed state rather than an infinite loop. NoNewPrivileges and a restricted filesystem view where possible, logs going to the journal, and a graceful SIGTERM handler in the application with a stop timeout that matches.'},
  {'task': 'A disk is at 100 percent and the app cannot write. Recover it in ten minutes without downtime.',
   'good': 'df for blocks and inodes, du with a depth limit to find the large directory, lsof for deleted files still held open by a process, and truncate rather than delete for a log under a live writer. Then the structural fix in the same change window: rotation with size and count limits, and an alert on filesystem usage above eighty percent so the next one is a warning rather than an incident.'},
 ],
 'next': [
  ['Fault tolerance', '/#/skill/fault-tolerance'],
  ['CI/CD', '/#/skill/ci-cd'],
  ['AWS EC2', '/#/skill/ec2'],
  ['AWS VPC', '/#/skill/vpc'],
 ],
}

COMPANY = [
 {'title': 'The nightly restart that hid a leak for a year',
  'context': 'A service on four boxes is restarted by cron at 03:00 because memory climbs through the day. Everyone calls it a known leak. One night the restart fails and the service dies at 14:00 instead, on the busiest day of the quarter, and the first question is why nobody knew the limit was hours away.',
  'flow': [
   {'step': 'Memory climbs steadily and the restart resets it.',
    'code': """-- RSS 400MB at 04:00, 1.9GB at 02:00"""},
   {'step': 'The growth is file-backed pages from reading a large index, which the kernel can reclaim.',
    'code': """cat /proc/1122/status | grep -E 'VmRSS|RssFile'"""},
   {'step': 'The container limit was set below the working set, so reclaim turned into an OOM kill.',
    'code': """dmesg -T | grep -i 'killed process'"""},
   {'step': 'The limit went up, the restart went away, and an OOM alert replaced it.',
    'code': """-- alert on oom_kill count, not on RSS"""}],
  'failures': [
   {'what': 'A workaround was recorded as a diagnosis.',
    'why': '"Known leak, we restart nightly" closes the investigation, so the actual mechanism was never measured.',
    'fix': 'A restart that recurs on a schedule is a finding with an owner: measure the memory profile before accepting the workaround.'},
   {'what': 'Nobody noticed the safety margin was gone.',
    'why': 'The restart made the failure invisible, so the distance between normal and fatal was never measured.',
    'fix': 'Alert on the margin: memory available against the limit, and OOM kills, rather than on the restart succeeding.'},
   {'what': 'A container limit set from a guess.',
    'why': 'The limit was chosen when the service was smaller and never revisited against the actual working set.',
    'fix': 'Set limits from an observed working set under real traffic, with headroom, and revisit when the workload changes.'}],
  'question': 'Which of your routine jobs is hiding a failure rather than preventing one?'},
 {'title': 'The disk that filled at 3am and the file nobody could find',
  'context': 'A node fills its disk and the application starts returning 500s. The on-call engineer runs du, finds 4 GB of logs on a 40 GB disk, deletes the largest file, and the disk stays full. The next command shows the same usage. The incident lasts until a colleague who has seen it before restarts the application.',
  'flow': [
   {'step': 'df shows the filesystem full, du accounts for a tenth of it.',
    'code': """df -h /var; du -xh --max-depth=1 /var | sort -h | tail"""},
   {'step': 'A deleted log file is still held open by the application process.',
    'code': """lsof +L1 | grep deleted"""},
   {'step': 'Deleting it again does nothing: the descriptor is the thing that holds the blocks.',
    'code': """-- the space returns when the writer closes the file"""},
   {'step': 'Rotation with copytruncate, and an alert at eighty percent.',
    'code': """/var/log/app/*.log { daily rotate 7 compress copytruncate }"""}],
  'failures': [
   {'what': 'Deleting a file under a live writer.',
    'why': 'The name goes, the blocks stay until the last descriptor closes, so the fix appears not to work and the operator repeats it.',
    'fix': 'Truncate the file or restart the writer, and use copytruncate in rotation so the writer never holds a deleted inode.'},
   {'what': 'No alert before the filesystem was full.',
    'why': 'Disk usage was on a dashboard nobody watched, and the first signal was a write failure.',
    'fix': 'Alert on usage above eighty percent with a growth projection, and on inode usage separately.'},
   {'what': 'The fix was a restart.',
    'why': 'Restarting the writer releases the descriptor, which fixes the symptom and leaves the rotation bug in place for the next night.',
    'fix': 'Fix the rotation configuration in the same incident, and add the check to the runbook.'}],
  'question': 'What would tell you tonight that a disk is two days from full?'},
]

PROJECTS = [
 {'title': 'A read-only incident triage script',
  'brief': 'Write a script that collects the five things you would check on an unfamiliar box, in one pass, without changing anything, and prints a short report.',
  'time': 'An evening',
  'stack': 'bash, coreutils, procps, iproute2',
  'steps': [
   {'text': 'Collect load, uptime, disk blocks and inodes, memory and swap.',
    'code': """uptime; df -h; df -i; free -h; vmstat 1 3"""},
   {'text': 'Collect the top processes by CPU and memory, and any in D state.',
    'code': """ps -eo pid,stat,pcpu,pmem,comm --sort=-pcpu | head -15"""},
   {'text': 'Collect listeners, established counts and recent kernel errors.',
    'code': """ss -s; ss -lntp | head -20; dmesg -T | tail -20"""},
   {'text': 'Print a report with timestamps and no remediation steps.',
    'code': """-- evidence first, decisions later"""}],
  'done': ['One command that produces the report.', 'Nothing in it writes to the system.', 'Timestamps on every section.', 'A habit of running it before any restart.'],
  'learn': 'The discipline is reading before acting, and a script makes the reading cheap enough to actually happen.'},
 {'title': 'A systemd unit that survives failure properly',
  'brief': 'Package a small service as a systemd unit with a restart policy, a burst limit, a dedicated user, and graceful shutdown, then break it on purpose and watch what systemd does.',
  'time': 'A few hours',
  'stack': 'systemd, a small service, journald',
  'steps': [
   {'text': 'Write the unit with User, ExecStart and a restart policy.',
    'code': """Restart=always; RestartSec=2; StartLimitBurst=5; StartLimitIntervalSec=60"""},
   {'text': 'Handle SIGTERM in the service and finish in-flight work.',
    'code': """trap 'shutdown()' TERM"""},
   {'text': 'Kill it repeatedly and confirm it ends in a failed state rather than looping.',
    'code': """systemctl status orders; journalctl -u orders -n 50"""},
   {'text': 'Confirm the journal has the real error from the last attempt.',
    'code': """journalctl -u orders --since '5 min ago' -o short-iso"""}],
  'done': ['A unit that restarts a crash and refuses to loop.', 'A graceful shutdown within the stop timeout.', 'Logs in the journal with useful context.', 'A deliberate break that ends in a failed state you can see.'],
  'learn': 'The restart policy is part of the reliability design, and a burst limit is what turns a loop into a signal.'},
 {'title': 'Find the space with df, du and lsof',
  'brief': 'On a test box, fill a filesystem three different ways: a large file, many small files to exhaust inodes, and a deleted file held open. Then find each one using only the standard tools.',
  'time': 'An hour',
  'stack': 'bash, df, du, lsof, truncate',
  'steps': [
   {'text': 'Fill blocks with a large file, then find it with du.',
    'code': """fallocate -l 2G /var/tmp/big; du -xh --max-depth=1 /var | sort -h | tail"""},
   {'text': 'Exhaust inodes with many small files, and read the second column of df.',
    'code': """df -i; seq 1 200000 | xargs -I{} touch /var/tmp/many/{}"""},
   {'text': 'Delete a large file that a process holds open, and watch df disagree with du.',
    'code': """lsof +L1; truncate -s 0 /proc/PID/fd/N"""},
   {'text': 'Write the three signatures into a note you would actually use.',
    'code': """-- blocks, inodes, deleted-but-open"""}],
  'done': ['All three fill patterns reproduced.', 'Each one diagnosed with a command, not a guess.', 'The df versus du signature understood.', 'A rotation rule that prevents the third one.'],
  'learn': 'A full disk has three different meanings, and the first command tells you which one you have.'},
]

INTERVIEW_KINDS = ["fundamentals", "practical", "fundamentals", "practical", "debugging",
                   "practical", "debugging", "system design", "debugging", "practical"]

DIAGRAMS = {"concept": {
  'Processes, signals and what kill actually does': {
   'svg': chain([
    {'t': 'A process runs', 's': 'with a parent and a state', 'f': 'fails here: a zombie blamed instead of its parent'},
    {'t': 'You ask it to stop', 's': 'SIGTERM, handle it', 'f': 'fails here: no handler, so work is cut off'},
    {'t': 'It finishes work', 's': 'within the stop timeout', 'f': 'fails here: a timeout shorter than the work'},
    {'t': 'You escalate', 's': 'SIGKILL, cannot be caught', 'f': 'fails here: a process in D state ignores it'},
    {'t': 'You check the parent', 's': 'reap what is left', 'f': 'fails here: an init that never reaps'},
   ]),
   'caption': 'Stopping a process properly, and the five places it goes wrong.',
   'steps': steps(
    ('A process runs', 'with a parent, a state and open files', 'something to inspect', 'a zombie is a child its parent has not reaped: the problem is the parent'),
    ('You ask it to stop', 'with SIGTERM', 'a chance to clean up', 'no handler means in-flight work is cut and locks are left behind'),
    ('It finishes work', 'within the stop timeout', 'a graceful exit', 'a stop timeout shorter than the work turns every deploy into a half-finished request'),
    ('You escalate', 'with SIGKILL after a bounded wait', 'a hard stop', 'a process in D state cannot receive it: that is an IO problem, not a process problem'),
    ('You check the parent', 'and reap the remains', 'a clean process table', 'an init that never reaps leaves zombies that look alarming and cost nothing')),
  },
  'Memory: page cache, swap and the OOM killer': {
   'svg': chain([
    {'t': 'Read available', 's': 'not free', 'f': 'fails here: dropping caches for a healthy number'},
    {'t': 'Cache is normal', 's': 'reclaimable file pages', 'f': 'fails here: counting cache as a leak'},
    {'t': 'Watch swap', 's': 'si and so nonzero', 'f': 'fails here: swapping treated as fine'},
    {'t': 'Find the working set', 's': 'private, not shared', 'f': 'fails here: RSS read as all private memory'},
    {'t': 'Read the OOM log', 's': 'who was killed and why', 'f': 'fails here: a vanished process with no error'},
   ]),
   'caption': 'How memory is actually spent, and the five misreadings that cause a wrong fix.',
   'steps': steps(
    ('Read available', 'an estimate of what a new workload can get', 'a real headroom number', 'free memory is low by design: acting on it leads to cache drops and pointless restarts'),
    ('Cache is normal', 'file pages the kernel can reclaim', 'memory that is doing work', 'treating cache as a leak produces restarts that hide the actual problem'),
    ('Watch swap', 'in and out, not the total', 'the sign of pressure', 'sustained swapping is the real emergency: it shows up as latency long before an OOM kill'),
    ('Find the working set', 'private memory under real traffic', 'a limit that fits', 'RSS includes shared file pages, so it overstates what the process needs'),
    ('Read the OOM log', 'the kernel names its victim', 'the actual cause', 'a process that vanished with no application error was killed: dmesg says so')),
  },
}}

VIDEOS = {
 'Processes, signals and what kill actually does': {'id': 'TJzltwv7jJs', 'title': 'Linux processes, init, fork/exec, ps, kill, fg, bg, jobs', 'channel': 'Engineer Man', 'length': '13:47', 'views': '191,867 views', 'why': 'Covers the process lifecycle and the commands around it, including kill, in the order you meet them on a box. Process states are named but not dwelt on, so read the page text for D state.'},
 'File permissions, ownership and umask': {'id': 'LnKoncbQBsM', 'title': 'Linux File Permissions in 5 Minutes | MUST Know!', 'channel': 'Travis Media', 'length': '6:03', 'views': '285,139 views', 'why': 'The octal notation and the chmod forms in six minutes, which is the part people actually get wrong. Setuid and sticky bits are covered in the page text.'},
 'systemd: units, restart policy and reading the journal': {'id': 'N1vgvhiyq0E', 'title': 'systemd on Linux 1: Intro and Unit Files', 'channel': 'tutoriaLinux', 'length': '13:48', 'views': '197,185 views', 'why': 'Walks a unit file section by section and explains what systemd does with it, which makes the restart policy make sense rather than being copied.'},
 'Disks, inodes and where the space went': {'id': 'RzCrU6d20FA', 'title': 'Tracking disk space usage in Ubuntu Server', 'channel': 'David Dalton', 'length': '7:16', 'views': '3,828 views', 'why': 'A practical df and du walkthrough on a real box. Inodes and the deleted-but-open file are not covered here, and both are in the page text because they are the two failures this video will not prepare you for.'},
 'Memory: page cache, swap and the OOM killer': {'id': 'Cm3-6cOwICU', 'title': 'What Happens When Linux Runs Out of Memory?', 'channel': 'Nir Lichtman', 'length': '2:54', 'views': '65,461 views', 'why': 'A short, clear explanation of the OOM killer and why it picks the process it picks. Page cache and the free versus available distinction are in the page text.'},
 'Networking: reading a socket and a packet': {'id': 'REtsUziR4Gs', 'title': 'Netstat and SS Commands: Network Monitoring Tools for Beginners', 'channel': 'CodeLucky', 'length': '6:52', 'views': '1,192 views', 'why': 'Shows ss output field by field, which is the part worth knowing. tcpdump and DNS are not covered, and those are the two commands that separate a network problem from an application one.'},
 'Logs: journald, syslog and rotation': {'id': '0dG3vUYt7Uk', 'title': 'journalctl Basics: How to Easily Check Your Linux Logs', 'channel': 'Learn Linux TV', 'length': '19:34', 'views': '70,541 views', 'why': 'The filtering flags with real examples: by unit, by time, by priority. logrotate is a separate topic and is covered in the page text.'},
 'Shell discipline: set -euo pipefail and the traps': {'id': 's9DBQ585MvI', 'title': 'Understanding the Importance of set -o pipefail in Bash Scripts', 'channel': 'vlogize', 'length': '1:30', 'views': '193 views', 'why': 'A very small channel and a very narrow video: what pipefail changes and why it matters. It covers one of the three flags, so treat it as a demonstration and take the rest from the page text.'},
}
