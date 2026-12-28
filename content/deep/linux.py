# -*- coding: utf-8 -*-
"""Deep page: Linux."""
PAGE = {'title': 'Linux',
 'standfirst': 'The machine is not slow, the disk is not full and the service is not down. Here is how to find out '
               'which of those is true.',
 'what': {'plain': 'Linux is a process scheduler, a memory manager, a filesystem and a network stack behind one set '
                   'of tools. Almost every production incident on a server is one of five questions: is the process '
                   'running, is it using CPU, is it waiting on disk, is memory exhausted, or is the network path '
                   'broken. Each has two or three commands that answer it in seconds, and the skill is knowing which '
                   'command answers which question, and reading the output without guessing.',
          'picture': 'A service is "slow". Someone restarts it, it is fast for an hour, then slow again. Nobody '
                     'looks at the disk, where a log file is growing and the filesystem is at ninety-eight percent, '
                     'so every write is competing for the last few blocks. The restart cleared a page cache that was '
                     'hiding the problem, and the cause was a log rotation that had never been configured.',
          'aside': 'The habit that makes you fast on a box: read before you change. uptime, df, free, ss and '
                   'journalctl answer most of what an incident needs, and none of them modifies anything.'},
 'why': {'problem': 'Every service eventually runs on a machine, and the failure modes of that machine are not '
                    'visible from the application. A container that is killed at random, a deploy that cannot write '
                    'a file, a connection that hangs for exactly thirty seconds: the answer is in the kernel and the '
                    'tools that read it, and without them you are changing things to see what happens.',
         'before': 'Before containers and managed platforms, an engineer knew their box: which logs, which user, '
                   'which mount. That knowledge is now often missing while the same failures remain, which is why '
                   '"restart it and see" has become the most common diagnostic technique on servers.',
         'aside': 'What you accept: the tools are terse, their output is dense, and some of them need practice to '
                  'read. The reward is that you stop guessing, and a five-minute investigation replaces an hour of '
                  'restarts.'},
 'concepts': [{'name': 'Processes, signals and what kill actually does',
               'body': 'Every process has a parent, a state, a priority and a set of open files, and the state '
                       'explains most of what looks like a hang. R is running, S is sleeping in an interruptible '
                       'wait, D is sleeping in an uninterruptible wait on IO, Z is a zombie waiting for its parent '
                       'to read its exit status, and T is stopped. kill does not kill: it sends a signal, and the '
                       'default TERM asks the process to shut down cleanly, which a program is free to ignore or to '
                       'handle slowly. KILL cannot be caught and cannot be ignored, so it ends the process without '
                       'letting it flush, which is why it is the second attempt and not the first. A process in D '
                       'ignores signals until the IO returns, so a KILL that appears to do nothing is usually a '
                       'stuck disk or a network filesystem, and the fix is the IO rather than more signals.',
               'code': '# the tree, the states and the parent\n'
                       'ps -eo pid,ppid,stat,wchan:24,cmd --sort=pid | head -20\n'
                       '# STAT  D  means uninterruptible sleep: it is waiting on IO, not on you\n'
                       '\n'
                       '# ask politely, then wait, then insist\n'
                       'kill -TERM 4242\n'
                       'for i in $(seq 1 10); do\n'
                       '  kill -0 4242 2>/dev/null || break        # gone\n'
                       '  sleep 1\n'
                       'done\n'
                       'kill -KILL 4242 2>/dev/null || true\n'
                       '\n'
                       '# what a zombie is waiting for: a parent that has not called wait()\n'
                       "ps -eo pid,ppid,stat,cmd | awk '$3 ~ /Z/ {print $1, $2}'\n"
                       '# a zombie disappears when its parent exits or reaps it, not when you kill it',
               'lang': 'bash'},
              {'name': 'File permissions, ownership and umask',
               'body': 'Every file has an owner, a group and three sets of permission bits: read, write, execute for '
                       'the user, the group and everyone else, shown as rwx. A directory is different from a file: '
                       'read lists the names, execute lets you traverse into it, and write lets you create or delete '
                       'entries, which is why a directory with write but no execute is a place where nothing works. '
                       'Two special bits catch people out. setuid on a binary runs it as the file owner, which is '
                       'how sudo and passwd work and why a setuid binary is a security review. The sticky bit on a '
                       "shared directory stops one user deleting another user's file. umask is a mask, not a "
                       'permission: the mode a program asks for minus the mask is what the file gets, which is why a '
                       'new file is 644 and not 777.',
               'code': '# symbolic is clearer than octal when you are changing one bit\n'
                       'chmod u+x deploy.sh\n'
                       'chmod g-w,o-rwx secrets.env\n'
                       'chown -R app:app /srv/app\n'
                       '\n'
                       '# what the mask does: 666 asked for, 022 masked, 644 created\n'
                       'umask                      # 0022\n'
                       "touch fresh.txt && stat -c '%a %n' fresh.txt      # 644 fresh.txt\n"
                       "(umask 077; touch private.txt) && stat -c '%a %n' private.txt   # 600\n"
                       '\n'
                       '# the special bits, and where they matter\n'
                       'find / -perm -4000 -type f 2>/dev/null | head   # setuid binaries: review these\n'
                       'chmod +t /srv/shared        # sticky: only the owner may delete their file',
               'lang': 'bash'},
              {'name': 'systemd: units, restart policy and reading the journal',
               'body': 'systemd starts services from unit files, and a unit says what to run, as which user, in what '
                       'order and with what restart behaviour. The parts that matter in an incident: ExecStart is '
                       'the command, Restart decides whether a crash is retried, and StartLimitBurst with '
                       'StartLimitIntervalSec decides when a crash loop stops being retried, which is the difference '
                       'between a service that recovers and a machine that spins. Type matters too: a simple service '
                       'is considered started immediately, so a service that binds a port three seconds later looks '
                       'healthy to systemd and unavailable to its clients, and Type=notify or a readiness check '
                       'fixes that. journalctl is the log and the timeline: -u for the unit, --since for the window, '
                       '-b for the current boot, and -p err for the level.',
               'code': '# /etc/systemd/system/api.service\n'
                       "cat >/etc/systemd/system/api.service <<'UNIT'\n"
                       '[Unit]\n'
                       'Description=Orders API\n'
                       'After=network-online.target\n'
                       '\n'
                       '[Service]\n'
                       'User=app\n'
                       'WorkingDirectory=/srv/app\n'
                       'ExecStart=/srv/app/bin/api\n'
                       'Restart=on-failure\n'
                       'RestartSec=2\n'
                       'StartLimitBurst=5\n'
                       'StartLimitIntervalSec=60\n'
                       '\n'
                       '[Install]\n'
                       'WantedBy=multi-user.target\n'
                       'UNIT\n'
                       '\n'
                       'systemctl daemon-reload\n'
                       'systemctl enable --now api\n'
                       'systemctl status api --no-pager\n'
                       "journalctl -u api --since '15 min ago' -p warning --no-pager",
               'lang': 'ini'},
              {'name': 'Disks, inodes and where the space went',
               'body': 'Two numbers matter and they are different: blocks, which df reports, and inodes, which is '
                       'the count of files a filesystem can hold. A disk can be full with a df that says 60 percent, '
                       'because the inodes are exhausted by a directory holding two million small session files, and '
                       'the error is No space left on device. A deleted file whose descriptor is still open by a '
                       'process keeps its blocks, so df shows full and du shows nothing: the fix is to find the '
                       'process, not to delete more files. Then the usual suspects, in order: logs, container '
                       'layers, old kernels, a database in a volume that filled, and a backup that wrote itself onto '
                       'the same disk. The method is to measure by directory, then by file, and to know which of the '
                       'three failures you have before deleting anything.',
               'code': 'df -h                     # blocks per filesystem\n'
                       'df -i                     # inodes: IUse% at 100 is a full disk in practice\n'
                       '\n'
                       '# deleted files held open by a process: df full, du empty\n'
                       "lsof +L1 2>/dev/null | awk 'NR==1 || $7 > 100000000'\n"
                       '\n'
                       '# where the space went, one level at a time\n'
                       'du -xh --max-depth=1 /var 2>/dev/null | sort -h | tail -10\n'
                       '\n'
                       '# the biggest files anywhere under a path\n'
                       "find /var -xdev -type f -size +100M -printf '%s %p\\n' 2>/dev/null | sort -n | tail\n"
                       '\n'
                       '# inodes: which directory holds millions of files\n'
                       "find /var -xdev -type d -printf '%p\\n' 2>/dev/null | while read -r d; do\n"
                       '  echo "$(ls -U "$d" 2>/dev/null | wc -l) $d"\n'
                       'done | sort -n | tail -5',
               'lang': 'bash'},
              {'name': 'Memory: page cache, swap and the OOM killer',
               'body': 'Linux uses free memory for the page cache, so low free memory is normal and not a problem; '
                       'what matters is available memory, which counts what can be reclaimed. A process that grows '
                       'without bound eventually triggers the OOM killer, which picks a victim by an adjusted score '
                       'and kills the whole process, not the allocation. The record is in the journal and in dmesg, '
                       'and it names the victim and the size, which is the difference between a leak and a limit. '
                       'Swap is not a failure: a little swap is a healthy way to move cold pages out, and a machine '
                       'that swaps constantly is a machine with a memory problem it has not admitted. For a '
                       'container the limit is a cgroup, and the OOM kill is reported against the cgroup rather than '
                       'against the host, which is why the same symptom has two different places to look.',
               'code': 'free -h                    # read the available column, not the free one\n'
                       'vmstat 1 5                 # si/so: swap in and out, sustained means pressure\n'
                       '\n'
                       '# who is using the memory, in a form you can sort\n'
                       'ps -eo pid,rss,pmem,comm --sort=-rss | head -10\n'
                       '\n'
                       '# the OOM kill, and who was chosen\n'
                       "journalctl -k --since '1 hour ago' | grep -i 'out of memory'\n"
                       "dmesg -T | grep -i 'killed process'\n"
                       '# oom-kill:constraint=CONSTRAINT_NONE,nodemask=(null) task=api,pid=4242,rss=1900000kB\n'
                       '\n'
                       '# a container limit is a cgroup, not the host\n'
                       'cat /sys/fs/cgroup/memory.max 2>/dev/null || cat /sys/fs/cgroup/memory/memory.limit_in_bytes',
               'lang': 'bash'},
              {'name': 'Networking: reading a socket and a packet',
               'body': 'Most network incidents are one of five things: nothing is listening on the port, something '
                       'is listening on the wrong address, a firewall drops the packet, DNS resolves to the wrong '
                       'place, or the route does not exist. Each has its own command. ss -ltnp shows listeners and '
                       'the process that owns them, which answers the first two. A connection refused means the '
                       'packet arrived and nothing was listening, while a timeout means it was dropped, and that '
                       'difference narrows the search immediately. dig and getent answer DNS, including the case '
                       'where the application uses a different resolver. tcpdump on both ends tells you whether the '
                       'packet left, which is the only way to tell a firewall from a routing problem without '
                       'guessing.',
               'code': 'ss -ltnp                      # listeners, with the owning process\n'
                       'ss -s                         # summary: sockets by state\n'
                       '\n'
                       '# refused vs timeout: the difference that narrows everything\n'
                       "timeout 3 bash -c '</dev/tcp/10.0.0.5/5432' && echo open || echo closed\n"
                       '\n'
                       '# DNS, from the resolver the app actually uses\n'
                       'getent hosts db.internal\n'
                       'dig +short db.internal @10.0.0.2\n'
                       '\n'
                       '# is the packet leaving, and is an answer coming back\n'
                       "tcpdump -ni any -c 20 'host 10.0.0.5 and port 5432'",
               'lang': 'bash'},
              {'name': 'Logs: journald, syslog and rotation',
               'body': 'There are two log paths on a modern box and a service usually lands in one of them. The '
                       'journal captures unit output, kernel messages and structured fields, and it is queried with '
                       'journalctl by unit, time, priority and boot. syslog is a file, usually /var/log/syslog or '
                       '/var/log/messages, and it is what rsyslog or syslog-ng writes. A service that logs to stdout '
                       'lands in the journal; one that logs to a file lands wherever its configuration says, and a '
                       'container logs to a file the runtime manages. Rotation is the part that fills disks: '
                       'logrotate with size and count limits for files, and SystemMaxUse for the journal. The habit '
                       'that pays is to read the log in the order it happened, across both paths, with a time '
                       'filter, rather than grepping one file and guessing about the rest.',
               'code': '# the journal: by unit, by time, by priority, by boot\n'
                       "journalctl -u api --since '2026-12-01 09:00' --until '2026-12-01 09:10' --no-pager\n"
                       'journalctl -k -b -1                     # kernel, previous boot\n'
                       'journalctl --disk-usage                 # how much it is holding\n'
                       '\n'
                       '# keep the journal bounded\n'
                       'journalctl --vacuum-time=14d\n'
                       '# /etc/systemd/journald.conf: SystemMaxUse=2G\n'
                       '\n'
                       '# files: rotate by size and keep a count\n'
                       "cat >/etc/logrotate.d/api <<'ROT'\n"
                       '/srv/app/logs/*.log {\n'
                       '  daily\n'
                       '  rotate 14\n'
                       '  compress\n'
                       '  missingok\n'
                       '  notifempty\n'
                       '  copytruncate\n'
                       '}\n'
                       'ROT\n'
                       'logrotate --debug /etc/logrotate.d/api',
               'lang': 'bash'},
              {'name': 'Shell discipline: set -euo pipefail and the traps',
               'body': 'A shell script that ignores failures is a script that half-succeeds, and a half-succeeded '
                       'deploy is worse than a failed one because nobody knows to retry. set -e exits on a failed '
                       'command, set -u errors on an unset variable, and set -o pipefail makes a pipeline fail when '
                       'any stage fails rather than only the last, which is the one that catches the curl that '
                       'failed before the grep that succeeded. Two caveats: -e has exceptions that surprise people, '
                       'such as a command in an if or a pipeline before pipefail, and a trap on EXIT is what '
                       'guarantees cleanup on every exit path including a signal. A script that writes to a '
                       'temporary directory without a trap leaves it behind on the failure, which is how a box fills '
                       'up after a bad week.',
               'code': '#!/usr/bin/env bash\n'
                       'set -euo pipefail\n'
                       "IFS=$'\\n\\t'\n"
                       '\n'
                       'TMP="$(mktemp -d)"\n'
                       'cleanup() {\n'
                       '  local code=$?\n'
                       '  rm -rf "$TMP"\n'
                       '  if [ "$code" -ne 0 ]; then\n'
                       '    echo "failed with $code" >&2\n'
                       '  fi\n'
                       '  exit "$code"\n'
                       '}\n'
                       'trap cleanup EXIT INT TERM\n'
                       '\n'
                       '# a failing command inside a pipeline now fails the pipeline\n'
                       'curl -fsS https://example.com/health | grep -q \'"ok":true\'\n'
                       '\n'
                       '# and a command whose failure is expected says so explicitly\n'
                       "if ! grep -q 'enabled' /etc/app.conf; then\n"
                       "  echo 'not enabled, skipping' >&2\n"
                       'fi\n'
                       '\n'
                       'echo "done" >"$TMP/result"\n'
                       'cat "$TMP/result\\"',
               'lang': 'bash'},
              {'name': 'Boot: firmware, initramfs, init, and where it stalls',
               'body': 'A Linux boot is a short sequence with a small number of places to stall: firmware picks a '
                       'device, the bootloader loads a kernel and an initramfs, the kernel mounts the real root and '
                       'hands off to init, and init starts units until the default target is reached. A hang before '
                       'any output is usually firmware or the bootloader. A hang after the kernel messages but '
                       'before the login prompt is usually the initramfs not finding the root device, which is what '
                       'a changed disk controller or a missing driver looks like, and the shell it drops you into is '
                       'the clue. A boot that reaches the target slowly is a unit waiting on a timeout, and '
                       'systemd-analyze blame names it. Reading the boot is a skill of knowing which of those four '
                       'stages you are in, because each has a different log.',
               'code': '# where did the time go\n'
                       'systemd-analyze\n'
                       'systemd-analyze blame | head -10\n'
                       'systemd-analyze critical-chain\n'
                       '\n'
                       '# what failed this boot, and what is still running\n'
                       'systemctl --failed\n'
                       'systemctl list-jobs                    # a job that never finishes is the hang\n'
                       '\n'
                       "# the previous boot's log, when the current one is fine\n"
                       'journalctl -b -1 -p err --no-pager\n'
                       '\n'
                       '# a unit that waited on a timeout is the usual slow boot\n'
                       "journalctl -b | grep -i 'timed out\\|timeout'",
               'lang': 'bash'},
              {'name': 'LVM and RAID: volumes you can grow',
               'body': 'A partition table is fixed at creation, so growing a filesystem on a partition means '
                       'downtime and a rescue boot. LVM inserts a layer that can grow: physical volumes are disks or '
                       'partitions, a volume group pools them, and logical volumes are carved out and can be '
                       'extended while mounted, with the filesystem grown online in most cases. RAID is a different '
                       'layer with a different purpose: it survives a disk failure, and it is not a backup, because '
                       'a bad write, a filesystem bug or a deleted file is replicated faithfully. The combination '
                       'that people actually run is RAID at the hardware or md level for redundancy, LVM on top for '
                       'flexibility, and a filesystem that can grow. The rule that keeps it safe is to check free '
                       'space in the volume group before the day you need it, because an lvextend that fails at 3am '
                       'is a worse night than a resize that was planned.',
               'code': '# the stack: disk -> PV -> VG -> LV -> filesystem\n'
                       'pvs; vgs; lvs\n'
                       'vgs --units g                     # VFree is the headroom you have\n'
                       '\n'
                       '# grow a logical volume and the filesystem, online\n'
                       'lvextend -L +20G /dev/vg0/data\n'
                       'resize2fs /dev/vg0/data           # ext4\n'
                       '# xfs_growfs /data                # xfs\n'
                       '\n'
                       '# md RAID: what state is it in\n'
                       'cat /proc/mdstat\n'
                       "mdadm --detail /dev/md0 | grep -E 'State|Active|Failed'\n"
                       '\n'
                       '# a degraded array is a warning, not an outage: replace the disk and let it rebuild\n'
                       'mdadm /dev/md0 --add /dev/sdd1',
               'lang': 'bash'},
              {'name': 'cron, systemd timers and the run that never happened',
               'body': 'A scheduled job fails silently in a way an interactive command never does, because it runs '
                       'with a different environment: no shell profile, a minimal PATH, a different working '
                       'directory and often a different user. That is why a script that works in your terminal fails '
                       'at 3am with command not found, and why every scheduled job should use absolute paths or set '
                       'its own PATH. cron is a five field expression per user, with output mailed somewhere nobody '
                       'reads; systemd timers are the modern equivalent, with a calendar expression, a dependency on '
                       'the service unit, logging in the journal and a Persistent=true that runs a missed job after '
                       'a reboot. Both need the same discipline: one lock so two runs cannot overlap, a log line '
                       'that says it started, and an alert when the run does not happen, because a job that silently '
                       'stops running is worse than one that fails loudly.',
               'code': '# cron: the environment is the trap, so set it explicitly\n'
                       '# 0 3 * * * /usr/bin/flock -n /tmp/report.lock /srv/app/bin/report.sh >>/var/log/report.log '
                       '2>&1\n'
                       'crontab -l\n'
                       '\n'
                       '# systemd timer: the same job with a log and a catch up\n'
                       "cat >/etc/systemd/system/report.timer <<'T'\n"
                       '[Unit]\n'
                       'Description=Nightly report\n'
                       '\n'
                       '[Timer]\n'
                       'OnCalendar=*-*-* 03:00:00\n'
                       'Persistent=true\n'
                       '\n'
                       '[Install]\n'
                       'WantedBy=timers.target\n'
                       'T\n'
                       'systemctl enable --now report.timer\n'
                       'systemctl list-timers --all\n'
                       'journalctl -u report.service --since yesterday',
               'lang': 'ini'},
              {'name': 'File descriptors, ulimits and too many open files',
               'body': 'Every open file, socket, pipe and epoll handle is a file descriptor, and every process has a '
                       'limit on how many it may hold. The limit is two numbers, soft and hard, and the soft one can '
                       'be raised up to the hard one by the process itself, which is why a service can start with a '
                       'low limit and fail under load rather than at boot. The default on many systems is 1024, '
                       'which a modern web server with thousands of connections exhausts quickly, and the error is '
                       'EMFILE, Too many open files, which arrives as a failed accept rather than as a clear '
                       'message. Raising it is two steps: the limit for the process, set in the unit file or '
                       'limits.conf, and the kernel-wide maximum in fs.file-max. A leak is the other cause, and the '
                       'count per process is how you tell a limit from a leak.',
               'code': '# the limits in force for a process, and for the system\n'
                       'cat /proc/4242/limits\n'
                       'ulimit -n                          # the soft limit in this shell\n'
                       'sysctl fs.file-max\n'
                       '\n'
                       '# how many descriptors, and what they are\n'
                       'ls /proc/4242/fd | wc -l\n'
                       "lsof -p 4242 | awk '{print $5}' | sort | uniq -c | sort -rn | head\n"
                       '\n'
                       '# raise it for a systemd service, which is where it belongs\n'
                       '# [Service]\n'
                       '# LimitNOFILE=65535\n'
                       '\n'
                       '# raise it for a login shell\n'
                       '# /etc/security/limits.conf:  app  soft  nofile  65535\n'
                       '#                             app  hard  nofile  65535',
               'lang': 'bash'},
              {'name': 'Namespaces and cgroups: what a container really is',
               'body': 'A container is not a lightweight virtual machine: it is a process (or a few) with two kernel '
                       'features applied. Namespaces decide what the process can see: its own process tree, network '
                       'stack, mount table, hostname and users. Cgroups decide what it can use: CPU shares, memory '
                       'limit, IO weight and a process count, which is where an OOM kill inside a container comes '
                       'from. That is why a container shares the host kernel, why a kernel panic takes every '
                       'container with it, and why ps inside a container shows two processes while the host sees the '
                       'same two among a thousand. Understanding the two features explains the symptoms people find '
                       'mysterious: a container that reports the host memory, a PID 1 that does not reap zombies, '
                       'and a memory limit that kills a process the host had plenty of room for.',
               'code': '# what a running container really is, from the host\n'
                       "PID=$(docker inspect -f '{{.State.Pid}}' api 2>/dev/null || echo 4242)\n"
                       '\n'
                       '# namespaces: what the process can see\n'
                       'ls -l /proc/$PID/ns\n'
                       '\n'
                       '# cgroups: what it may use\n'
                       'cat /sys/fs/cgroup/system.slice/docker-*.scope/memory.max 2>/dev/null\n'
                       'systemd-cgtop -m --iterations=1 2>/dev/null | head\n'
                       '\n'
                       "# the container's own view, which is the namespace at work\n"
                       'docker exec api ps -ef            # two processes\n'
                       "ps -ef | grep -c '[a]pi'          # the host sees them among everything else",
               'lang': 'bash'},
              {'name': 'SELinux and AppArmor: when permissions are not the problem',
               'body': 'When a file has the right owner and mode and the process still cannot open it, the next '
                       'layer is a mandatory access control system. SELinux labels every file and process with a '
                       'context and allows an action only if a policy permits it, so a web server with the right '
                       'Unix permissions can still be denied a file in the wrong context. AppArmor does the same '
                       'with per program path rules, and it is what Ubuntu ships by default. The tell is the denial '
                       'in the audit log or the kernel log, with the word denied and the context or profile named. '
                       'The wrong fix is setenforce 0, which turns the protection off for everything; the right one '
                       'is to relabel the file, move it to the directory the policy expects, or add a narrow rule. '
                       'Both systems fail closed, so a permission problem that survives chmod is usually one of '
                       'them.',
               'code': '# is it enforcing, and what is being denied\n'
                       'getenforce                                  # Enforcing, Permissive, Disabled\n'
                       'ausearch -m avc -ts recent 2>/dev/null | tail -20\n'
                       'journalctl -k | grep -i \'apparmor="DENIED"\'\n'
                       '\n'
                       '# SELinux: the context is part of the permission\n'
                       'ls -Z /srv/app/index.html\n'
                       '# -rw-r--r--. root root system_u:object_r:var_t:s0 /srv/app/index.html\n'
                       'restorecon -Rv /srv/app                     # put the expected labels back\n'
                       '\n'
                       '# AppArmor: which profile, and what it allows\n'
                       'aa-status | head\n'
                       'journalctl -k | grep -i denied | tail -5\n'
                       '\n'
                       '# never this, as a permanent fix\n'
                       '# setenforce 0',
               'lang': 'bash'},
              {'name': 'A troubleshooting method that works on any box',
               'body': 'The method matters more than the commands, because the commands are searchable and the order '
                       'is not. Start with what changed: a deploy, a config, a certificate, a disk, a traffic '
                       'pattern. Then narrow by layer, from the thing the user sees inward: is the process running, '
                       'is it listening, does it answer locally, does it answer from another host, does the '
                       'dependency answer, is the resource exhausted. Each question halves the space, and each has '
                       'one command that answers it. Write down what you checked and what you found, because the '
                       'incident review is the second reader and because the next person starts from your notes '
                       'rather than from the beginning. The two habits that separate a fast fix from a long night '
                       'are reading the actual error text instead of the summary, and changing one thing at a time.',
               'code': '# the first five commands on an unfamiliar box\n'
                       'uptime                                  # load, and how long it has been up\n'
                       'systemctl --failed                      # what the init system thinks is broken\n'
                       'df -h; df -i                            # space, blocks and inodes\n'
                       'free -h                                 # memory, and whether it is swapping\n'
                       'ss -ltnp                                # what is listening, and by whom\n'
                       '\n'
                       '# then the layer that failed, one question at a time\n'
                       'curl -fsS localhost:8080/health || echo "not answering locally"\n'
                       "journalctl -u api --since '10 min ago' -p err --no-pager\n"
                       'last -n 5                               # who rebooted it, and when',
               'lang': 'bash'}],
 'worked': [{'title': 'The service that could not be killed',
             'problem': 'A worker stops processing. The on-call engineer runs kill -9, the process stays, and the '
                        'next attempt does the same. The service manager keeps it in "deactivating" and the box load '
                        'average is climbing.',
             'steps': [{'text': 'Read the process state before killing anything again.',
                        'code': 'ps -o pid,stat,wchan,comm -p 8842\n# STAT D, wchan: io_schedule'},
                       {'text': 'A D state means the process is blocked in the kernel on IO, where SIGKILL cannot '
                                'reach it.',
                        'code': '-- kill -9 is queued, not delivered, until the syscall returns'},
                       {'text': 'Look at the disk and the filesystem it is blocked on.',
                        'code': 'iostat -x 1 3\ndmesg -T | tail -30      # IO errors, hung task messages'},
                       {'text': 'Fix the IO: a failing volume. Then the process exits on its own.',
                        'code': '-- the pending SIGKILL is delivered as soon as the IO returns'}],
             'final': 'A disk that was failing, found because the state was read instead of the signal being '
                      'repeated. The rule: an unkillable process is an IO problem, not a process problem.'},
            {'title': 'The disk that was full with nothing on it',
             'problem': 'A deploy fails because the filesystem is full. du reports that /var is using two gigabytes '
                        'on a forty-gigabyte disk. df says ninety-nine percent used. Both are right, and the missing '
                        'space has no path.',
             'steps': [{'text': 'Check inodes as well as blocks: the second number people forget.',
                        'code': 'df -h /; df -i /'},
                       {'text': 'Find deleted files that a process still holds open.',
                        'code': 'lsof +L1 2>/dev/null | sort -k7 -n | tail'},
                       {'text': 'The largest entry is a log file deleted during an incident and still written by the '
                                'app.',
                        'code': '-- /var/log/app.log (deleted), 31 GB held by pid 2210'},
                       {'text': 'Truncate rather than delete, and configure rotation so it cannot recur.',
                        'code': 'truncate -s 0 /proc/2210/fd/3   # or restart the writer\n'
                                'logrotate -d /etc/logrotate.d/app'}],
             'final': 'Space back without a reboot, and rotation configured. The lesson: df and du disagreeing means '
                      'a deleted file still open, and the fix is at the file descriptor, not the path.'},
            {'title': 'The thirty-second hang that was DNS',
             'problem': 'An application calling a service by name takes exactly thirty seconds to fail, '
                        'occasionally, and works on retry. No error appears in the application log until the '
                        'timeout. The service it calls is healthy the whole time.',
             'steps': [{'text': 'Time the resolution separately from the connection.',
                        'code': 'time getent hosts api.internal\ntime dig +short api.internal'},
                       {'text': 'Resolution takes five seconds per attempt, and the resolver list has two servers.',
                        'code': 'cat /etc/resolv.conf      # two nameservers, one unreachable'},
                       {'text': 'The unreachable resolver is tried first and only times out after its own timeout.',
                        'code': '-- options timeout:5 attempts:2 -> ten seconds before the good server'},
                       {'text': 'Remove the dead resolver and shorten the timeout, then confirm with a packet '
                                'capture.',
                        'code': 'tcpdump -ni eth0 port 53 -c 10'}],
             'final': 'A resolver entry removed, a five-second budget instead of thirty. The pattern to remember: a '
                      'delay that is suspiciously round is a timeout, and a timeout on every call is a dependency '
                      'that is not answering.'},
            {'title': 'The memory that was not a leak',
             'problem': 'A service is restarted nightly by a cron job because "memory keeps growing". Resident '
                        'memory climbs to the container limit over a day, then the process is killed. The team '
                        'assumes a leak and starts reading heap dumps.',
             'steps': [{'text': 'Check whether the growth is the process or the page cache.',
                        'code': "free -h; cat /proc/meminfo | grep -E 'Cached|MemAvailable'"},
                       {'text': 'Look at the process over time, not once.',
                        'code': 'pidstat -r -p 1122 5 10   # RSS trend, and page faults'},
                       {'text': 'The growth is file-backed pages from reading a large index, which the kernel will '
                                'reclaim under pressure.',
                        'code': '-- RSS includes shared file pages; it is not all private memory'},
                       {'text': 'Set a container limit above the working set and remove the nightly restart.',
                        'code': '-- and add an alert on OOM kills instead of a restart'}],
             'final': 'No leak, a limit set too low, and a cron job that had been hiding the truth for months. The '
                      'lesson: distinguish private memory from file-backed pages before believing in a leak.'}],
 'mistakes': [{'title': 'Reaching for kill -9 first',
               'wrong': 'kill -9 as the first attempt on a service that is slow to stop',
               'right': 'TERM, wait, then KILL, because the first one lets it flush and close',
               'why': 'SIGKILL ends the process without cleanup, so a write is half done and a lock is left behind. '
                      'You find it as a corrupt file or a stuck lock after a restart. If TERM does nothing, read the '
                      'state: a D state process is waiting on IO and no signal will help.'},
              {'title': 'Deleting files to fix a full disk',
               'wrong': 'rm a big log file while a process still holds it open',
               'right': 'truncate the file, or restart the writer, and check for deleted-but-open files first',
               'why': 'The blocks stay allocated until the last descriptor closes, so df does not move and the '
                      'deletion looks like it did nothing. You find it with lsof +L1. Truncate with : > file, and '
                      'fix the rotation that let it grow.'},
              {'title': 'Reading free memory as the memory left',
               'wrong': 'free is low, so the machine is out of memory',
               'right': 'read the available column, which counts reclaimable page cache',
               'why': 'Linux uses spare memory for cache, so a healthy machine shows almost no free memory and that '
                      'is correct. You find it in a panic restart of a healthy service. Look at available, swap in '
                      'and out, and the OOM records, not at the free column.'},
              {'title': 'Blaming the network before checking the listener',
               'wrong': 'the service is unreachable, so the firewall must be blocking it',
               'right': 'ss -ltnp first, then a local curl, then the network path',
               'why': 'Most unreachable services are not listening, or are listening on 127.0.0.1 instead of '
                      '0.0.0.0, and a firewall change makes that worse. You find it in one command. Refused means '
                      'the packet arrived and nothing listened; a timeout means it was dropped.'},
              {'title': 'A cron job that assumes your shell environment',
               'wrong': 'a cron line calling a script that works in your terminal',
               'right': 'absolute paths, an explicit PATH, a working directory, and output to a log',
               'why': 'cron runs with almost no environment, so a command that resolves in your shell fails with '
                      'command not found at 3am and nobody reads the mail. You find it when a report is missing. '
                      'Test the job with env -i to see what it really gets.'},
              {'title': 'set -e as the whole error strategy',
               'wrong': 'set -e at the top and no trap, so a failure leaves the temp dir behind',
               'right': 'set -euo pipefail plus a trap on EXIT that cleans up on every path',
               'why': 'The script stops but the partial state stays, and the next run fails for a different reason '
                      'than the first. You find it as a disk that fills over a week. Trap EXIT, clean up, and print '
                      'the failing command.'},
              {'title': 'Turning SELinux off to unblock a deploy',
               'wrong': 'setenforce 0 and moving on',
               'right': 'read the denial, then relabel the file or add a narrow rule',
               'why': 'The protection is now off for every service on the host, and the original problem is still '
                      'there for the next deploy. You find it in an audit. The denial names the context or the '
                      'profile, which is the information you needed.'},
              {'title': 'Raising a ulimit without finding the leak',
               'wrong': 'LimitNOFILE=200000 on a process that opens a socket per request and never closes it',
               'right': 'count the descriptors per type, fix the leak, then set a limit with headroom',
               'why': 'The limit moves the failure later and makes it bigger, and the process still runs out under '
                      'load. You find it as a service that dies at a predictable request count. lsof by type tells '
                      'you a limit from a leak in one command.'},
              {'title': 'Treating RAID as a backup',
               'wrong': 'the array is mirrored, so the data is safe',
               'right': 'RAID for availability, and a separate backup for a bad write or a delete',
               'why': 'A deletion, a bad migration or a filesystem bug is mirrored faithfully within a second, so '
                      'both disks have the same problem. You find it after the delete. Keep a backup that is not the '
                      'array, and restore it once to prove it works.'},
              {'title': 'Debugging a container as if it were a virtual machine',
               'wrong': 'checking the host memory and the host process list to explain a container OOM',
               'right': "the cgroup limit, the namespace, and the container's own view",
               'why': 'The container has its own memory limit and its own process namespace, so the host looks fine '
                      "while the container is killed. You find it in the cgroup's memory.events and in the container "
                      'log. Read the limit, not the host total.'},
              {'title': 'Changing three things at once during an incident',
               'wrong': 'restart the service, bump the pool, and change the timeout together',
               'right': 'one change, then measure, then the next one, with what you checked written down',
               'why': 'If it recovers you do not know which change did it, and if it fails you have three suspects '
                      'and no baseline. You find it in the review, where nobody can explain the fix. Change one '
                      'thing and write the timeline as you go.'}],
 'interview': [{'q': 'What does kill actually do, and when do you use -9?',
                'a': 'It sends a signal. TERM asks the process to shut down, and a program can catch it, flush and '
                     'exit; KILL cannot be caught and ends it without cleanup. I send TERM, wait a few seconds, then '
                     'KILL. If KILL appears to do nothing the process is in an uninterruptible wait on IO, and the '
                     'fix is the disk or the mount, not another signal.'},
               {'q': 'What does the D state mean?',
                'a': 'Uninterruptible sleep, almost always waiting on IO: a disk, an NFS mount, a hung block device. '
                     'It ignores signals until the IO returns, so it explains both a process that will not die and a '
                     'load average that climbs without CPU use. I look at wchan in ps and the IO latency, not at the '
                     'process.'},
               {'q': 'How do directory permissions differ from file permissions?',
                'a': 'Read on a directory lists names, execute lets you traverse and stat entries, and write lets '
                     'you create or delete entries. That is why a directory with write but no execute is unusable, '
                     'and why removing write stops deletes even when the file itself is writable. The sticky bit on '
                     "a shared directory stops one user deleting another's file."},
               {'q': 'What is umask?',
                'a': 'A mask subtracted from the mode a program requests, not a permission of its own. A file '
                     'created with 666 under a mask of 022 becomes 644, which is why new files are not world '
                     'writable. I set 077 inside a script that writes secrets, and leave the system default alone.'},
               {'q': 'A disk is full but du shows nothing. What is happening?',
                'a': 'Either a deleted file is still held open by a process, so its blocks are not freed, or the '
                     'inodes are exhausted rather than the blocks. df -i distinguishes the second, and lsof +L1 '
                     'finds the first. The fix is to truncate the file or restart the writer, and then fix the '
                     'rotation that let it grow.'},
               {'q': 'Why is low free memory not a problem?',
                'a': 'Linux uses spare memory as page cache, which it reclaims on demand, so the number to read is '
                     'available. A machine with almost no free memory and a large cache is healthy. I look at '
                     'available, at sustained swap in and out, and at the OOM killer records for evidence of real '
                     'pressure.'},
               {'q': 'How do you tell a refused connection from a timeout, and why does it matter?',
                'a': 'Refused means the packet reached the host and nothing was listening, so the problem is the '
                     'process or the bind address. A timeout means the packet was dropped, so the problem is a '
                     'firewall, a security group or a route. That one distinction decides whether I read ss or '
                     'tcpdump next.'},
               {'q': 'Why does a cron job fail when the same command works in a shell?',
                'a': 'cron runs with a minimal environment: no profile, a short PATH, a different working directory '
                     'and often a different user. A script that relies on either fails with command not found or a '
                     'missing file. I use absolute paths, set PATH in the script, and log the output, then test with '
                     'env -i to see what it really gets.'},
               {'q': 'What does set -euo pipefail give you, and where does it fall short?',
                'a': 'Exit on a failed command, error on an unset variable, and fail a pipeline when any stage fails '
                     'rather than only the last. It falls short on cleanup: a failure still leaves temp files and '
                     'partial state, so I add a trap on EXIT that removes them and prints the failing step. It also '
                     'does not catch a command whose failure is checked, which is intended.'},
               {'q': 'How do you raise a file descriptor limit properly?',
                'a': 'For a service, in the unit file with LimitNOFILE, because that is the process that needs it; '
                     'for a login shell, in limits.conf. Then check /proc/<pid>/limits to confirm the process '
                     'actually got it. If the process still runs out, count the descriptors by type, because that is '
                     'a leak rather than a limit.'},
               {'q': 'What is a container, in kernel terms?',
                'a': 'A process with namespaces deciding what it can see and cgroups deciding what it can use. That '
                     'is why it shares the host kernel, why a container OOM is a cgroup limit rather than a host '
                     'shortage, and why the process tree inside looks empty. A virtual machine virtualises hardware; '
                     'a container partitions the kernel.'},
               {'q': 'A file has the right permissions and the process still cannot read it. What next?',
                'a': 'Mandatory access control. SELinux labels files and processes with contexts and denies unless '
                     'policy allows, and AppArmor does the same with per program path rules. The denial is in the '
                     'audit log or the kernel log with the context named. I relabel or move the file to where the '
                     'policy expects it, and I never setenforce 0 as a fix.'},
               {'q': 'What is the difference between RAID and a backup?',
                'a': 'RAID survives a disk failure by keeping copies, and it replicates a bad write, a delete or a '
                     'corruption within a second. A backup is a point in time copy you can restore to, and it is the '
                     'only thing that helps after a mistake. I run RAID for availability and a separate backup for '
                     'recovery, and I restore the backup once to prove it.'},
               {'q': 'How do you debug a slow boot?',
                'a': 'systemd-analyze for the total, blame for the units that took the time, and critical-chain for '
                     'the path that set the total. A unit waiting on a timeout is the usual answer, and journalctl '
                     '-b shows the timeout. If the boot stalls before any output, it is firmware or the bootloader; '
                     'if it stalls before the login prompt, it is usually the initramfs not finding the root '
                     'device.'}],
 'practice': [{'task': 'A service on a box is slow every afternoon. Find the cause without restarting anything.',
               'good': 'Read the state first: uptime and load, iostat for disk latency, free for available memory '
                       'and swap, ss for queue growth, and the journal around the time it starts. Then correlate '
                       'with a cron job, a log rotation, a backup or a batch process that runs in the afternoon. '
                       'Restarting removes the evidence, so it comes last, after the numbers are recorded.'},
              {'task': 'Write a systemd unit for a service that must survive a crash but not loop forever.',
               'good': 'A unit with the right User, ExecStart and After, Restart=always with RestartSec, and '
                       'StartLimitBurst with StartLimitIntervalSec so a broken binary ends in a failed state rather '
                       'than an infinite loop. NoNewPrivileges and a restricted filesystem view where possible, logs '
                       'going to the journal, and a graceful SIGTERM handler in the application with a stop timeout '
                       'that matches.'},
              {'task': 'A disk is at 100 percent and the app cannot write. Recover it in ten minutes without '
                       'downtime.',
               'good': 'df for blocks and inodes, du with a depth limit to find the large directory, lsof for '
                       'deleted files still held open by a process, and truncate rather than delete for a log under '
                       'a live writer. Then the structural fix in the same change window: rotation with size and '
                       'count limits, and an alert on filesystem usage above eighty percent so the next one is a '
                       'warning rather than an incident.'}],
 'next': [['Fault tolerance', '/#/skill/fault-tolerance'],
          ['CI/CD', '/#/skill/ci-cd'],
          ['AWS EC2', '/#/skill/ec2'],
          ['AWS VPC', '/#/skill/vpc']]}
