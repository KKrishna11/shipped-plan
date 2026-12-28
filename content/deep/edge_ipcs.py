# -*- coding: utf-8 -*-
"""Deep page: Edge IPC."""

PAGE = {
    'title': 'Edge IPCs',
    'standfirst': 'Inter-process communication is the part of a system that lives on one machine and still costs you like a network. Two processes that cannot share memory must copy bytes, and the copy is the whole cost model: the API looks trivial, the latency and the deadlocks are not. This page is the mechanisms in order of cost, and the failures that only appear when both processes are on the same box.',
    'what': {
     'plain': 'IPC is how processes on one machine exchange data: pipes, sockets, shared memory, message queues, signals and event file descriptors. Each is a different answer to the same two questions, which is who copies the bytes and who waits. A pipe and a socket copy through the kernel; shared memory copies nothing but needs explicit synchronisation; a message queue copies into a kernel buffer and lets the receiver be slow. Choosing between them is choosing a latency, a failure mode and a debugging experience.',
     'picture': 'A trading gateway and its risk check run on the same host and talk over a TCP socket on loopback. Measured latency is 60 microseconds per message and the budget is 20. Nothing is wrong with the code. The bytes crossed the kernel twice, through a TCP stack, for two processes on the same machine. A Unix domain socket, or a shared ring buffer with a memory barrier, is the same conversation without most of that cost.',
     'aside': 'The failures unique to one box are the ones worth knowing: a deadlock between two processes that both hold a lock and wait for the other, a reader that sees a half-written record because the write was not atomic, and a producer blocked forever because the consumer died and the queue is full. None of those exist across a network in the same form, and all of them are hard to reproduce once.',
    },
    'why': {
     'problem': 'A single service cannot use a whole machine safely: one crash takes everything, one language cannot do every job, and one memory space cannot be isolated. Splitting a process into several is how edge and embedded systems get isolation and specialisation, and once there are several, they have to talk. The choice of how they talk decides the latency floor of the whole product.',
     'before': 'Before containers and microservices, splitting a process was a deliberate act with a protocol and a shared header file. The change came with cheap processes and sidecars, where a component is a separate process by default, so IPC is now the common case rather than the exception, and the cost of a loopback socket is paid by systems that never chose it.',
     'aside': 'The most useful number to know for your own system is the round trip latency between two processes on the same host, measured rather than assumed. On a normal Linux box a Unix socket round trip is tens of microseconds, a loopback TCP round trip is somewhat more, and a shared memory handoff is under a microsecond. Everything else in this page is a variation on that.',
    },
    'concepts': [
     {
      'name': 'The copy is the cost model',
      'body': 'Every IPC mechanism either copies bytes or shares a page. Pipes, sockets and message queues copy through the kernel, which means two context switches and a memcpy per message; shared memory copies nothing and instead requires both processes to agree on when the data is valid. That single distinction predicts latency, throughput and most of the bugs. The other cost is a wakeup: when a receiver is blocked, the sender must make the kernel wake it, which is a scheduler operation and often larger than the copy for small messages. Worked example: a 64-byte message over a Unix socket costs roughly a microsecond on a modern box, most of it the two syscalls and the wakeup rather than the 64 bytes copied; the same message through a shared memory ring with a busy-waiting reader costs tens of nanoseconds, and the same message with a futex wakeup lands in between. So the design question is not which API is faster but how many messages and how many wakeups the design needs, and batching a hundred small messages into one is usually a bigger win than changing the mechanism. The mistake is benchmarking bytes per second and then shipping a design that does one wakeup per byte.',
      'code': '''# the four numbers that decide an IPC design, measured not assumed
# message size          how much is copied per handoff
# messages per second   the copy cost multiplied
# wakeups per second    one scheduler operation each, often the real cost
# latency budget        what the product actually needs

# measured on one Linux host, two processes, 64 byte messages
# shared memory ring      0.4 us
# unix domain socket     12   us
# tcp loopback           38   us
# posix mq              22   us''',
      'lang': 'bash',
     },
     {
      'name': 'Pipes and FIFOs: the simplest thing',
      'body': 'A pipe is a kernel buffer between two processes with a read end and a write end, and it is the right default when the flow is one direction and the reader keeps up. Writes below the pipe buffer size are atomic, which makes small records safe without any framing, and writes larger than that can interleave if there are several writers. A FIFO is the same thing with a name, so unrelated processes can open it. Worked example: the pipe buffer is 64 KB by default on Linux, so a producer writing 4 KB records never interleaves, and a producer writing 1 MB records has to frame them or accept that a second writer can land in the middle. The failure mode is a full buffer: a write blocks until the reader drains it, so a producer with no reader stops forever, and a process that dies holding the read end takes the pipeline with it. The fixes are boring and worth knowing: open the read end before writing so a missing reader is an error rather than a hang, and handle SIGPIPE or the write returns EPIPE and kills the process by default.',
      'code': """# a pipe with two processes, and the two things that bite
# PIPE_BUF is the atomic write size, 4096 by default on Linux
# writes <= PIPE_BUF are atomic; larger writes can interleave between writers

mkfifo /tmp/feed
producer > /tmp/feed &        # blocks when the buffer is full, forever, if the reader dies
consumer < /tmp/feed

# the check for a stalled pipeline
ss -x -p | grep feed           # or: lsof /tmp/feed, and watch the process state 'D' or 'S'""",
      'lang': 'bash',
     },
     {
      'name': 'Unix domain sockets: streams, datagrams and passing descriptors',
      'body': 'A Unix domain socket is the workhorse of local IPC. It has the socket API, so the code looks like networking, but it skips the IP stack: no checksums, no routing, no port exhaustion, and a filesystem path as the address. Stream sockets give a reliable byte stream like TCP, datagram sockets preserve message boundaries and can drop under pressure, and both support passing file descriptors to another process, which is how a supervisor hands a listening socket to a worker without the worker ever opening a port. Worked example: a supervisor that creates the listening socket, binds it, and passes the descriptor to four workers lets it restart any worker without a connection refused, because the socket belongs to the supervisor and the kernel queues connections while a worker is gone. The costs are that the path is a file with permissions, so a stale socket file after a crash blocks the next start, and that the byte stream still needs framing because a read can return half a message. The mistake is a datagram socket assumed reliable: under load the kernel drops, and a protocol with no retransmission loses data silently.',
      'code': '''# stream: reliable bytes, so the receiver must frame messages itself
sock, _ := net.Listen("unix", "/run/gw.sock")
# and the framing that everyone forgets: length prefix, then payload
binary.Write(conn, binary.BigEndian, uint32(len(msg))); conn.Write(msg)

# datagram: message boundaries preserved, and no connection to maintain
conn, _ := net.Dial("unixgram", "/run/gw.dgram")

# passing a listening socket to a worker, which is how graceful restarts work
fds := syscall.UnixRights(int(listener.(*net.TCPListener).File().Fd()))
syscall.Sendmsg(sockFd, []byte{0}, fds, nil, 0)''',
      'lang': 'go',
     },
     {
      'name': 'Shared memory: fastest, and the hardest',
      'body': 'Shared memory maps the same physical pages into two processes, so a write by one is visible to the other with no copy and no syscall. That is the fastest mechanism available and it comes with every problem the kernel was solving for you: you must agree on layout, on alignment, on when a record is complete, and on what happens when one side dies mid-write. The tools are memory barriers, atomics and a published index. A single-producer single-consumer ring buffer with an atomic write index is the standard pattern, and it is correct only if the reader never observes the index before the data, which is what a release barrier guarantees. Worked example: the writer fills a slot, then stores the new write index with release semantics; the reader loads the index with acquire semantics, and only then reads the slot, so it can never see a half-written record on a weakly ordered CPU such as ARM, which is exactly where a design tested on x86 breaks. The mistakes are a plain variable as the index, which the compiler is free to reorder, and a multi-producer ring without a compare-and-swap, which loses records under contention.',
      'code': '''# the contract: the index is published last, and read first
// producer
buf[idx & mask] = record
atomic.StoreUint64(&writeIdx, idx+1)   // release: data is visible before the index

// consumer
n := atomic.LoadUint64(&writeIdx)      // acquire: index is visible before the data
if n > readIdx { rec := buf[readIdx & mask]; readIdx++ }

# and the layout has to be fixed by a struct both sides compile against, with
# explicit padding and fixed-width types, because a layout mismatch is silent corruption''',
      'lang': 'go',
     },
     {
      'name': 'Message queues: a broker inside the kernel',
      'body': 'A POSIX or System V message queue is a kernel buffer with priorities, where the receiver can be slow and the sender does not block until the queue is full. It copies like a socket, but it decouples the two processes in time, which is exactly what you want at an edge device where a consumer may be doing something slow and must not stall the producer. The costs are a fixed maximum message size, a queue depth you have to choose, and a filesystem or kernel limit that bites under load. Worked example: a queue with a 10-message depth and a producer that emits 100 events a second against a consumer that stalls for two seconds fills up and the producer blocks, so the depth has to cover the worst consumer stall or the producer needs a non-blocking send and a drop policy. The failure that matters is a full queue with a blocking producer: if the consumer has died, the producer stops, and at an edge site nobody is watching. The mistake is a queue used as durable storage, since it lives in the kernel and does not survive a reboot, which is why the design needs a disk-backed outbox behind it.',
      'code': '''# posix queue: named, priority ordered, and bounded
mq_open("/feed", O_CREAT|O_RDWR, 0600, &attr)   # attr.mq_maxmsg, attr.mq_msgsize
mq_send(q, msg, len, priority=1)

# the limit that bites at 3am
cat /proc/sys/fs/mqueue/msg_max       # 10 messages by default
cat /proc/sys/fs/mqueue/msgsize_max   # 8192 bytes

# so a burst of 40 messages fails with EAGAIN unless the limit is raised or the design batches''',
      'lang': 'c',
     },
     {
      'name': 'Signals, eventfd and waking without data',
      'body': 'Sometimes a process does not need to send data, only to say that something happened. A signal interrupts the receiver, and its handler can do almost nothing safely, so the usual pattern is to write one byte to a self-pipe or increment an eventfd from the handler and do the work in the main loop. eventfd is the modern version: a counter the kernel wakes poll on, with no payload and very little cost. Worked example: a handler that calls `write(efd, &one, 8)` is async-signal-safe, and the loop that polls the eventfd does the real work, so the wakeup costs one syscall and the handler holds no locks. The classic bug is doing real work in a signal handler, which is unsafe because the handler can run in the middle of a malloc or a lock, and the crash looks random and unreproducible. The related mistake is `signal()` instead of `sigaction()` without SA_RESTART, so a slow read returns EINTR and the code treats it as a fatal error.',
      'code': '''# the safe pattern: handler signals, main loop works
static int efd;
void on_signal(int sig) { uint64_t one = 1; write(efd, &one, 8); }   // async-signal-safe

// main loop
poll(&(struct pollfd){efd, POLLIN, 0}, 1, -1);
uint64_t n; read(efd, &n, 8);
do_the_actual_work();

# and what not to do inside a handler: malloc, printf, a mutex, anything that can block''',
      'lang': 'c',
     },
     {
      'name': 'Deadlock, priority inversion and lock discipline',
      'body': 'Two processes on one box can deadlock exactly as threads can, and it is worse to diagnose because the stacks are in two places. The cause is almost always lock ordering: process A holds X and waits for Y while B holds Y and waits for X. The rules that prevent it are unglamorous and effective: a global order for locks, never take a lock while holding another without following that order, and use a timeout on every acquisition so a deadlock becomes a visible error rather than a hang. Worked example: two shared memory structures with two mutexes, where the writer locks A then B and the reader locks B then A, deadlocks within seconds of the first concurrent access and both processes sit at zero CPU; a fixed order plus `pthread_mutex_timedlock` turns the same bug into a timeout with a log line naming the lock. Priority inversion is the other one, where a low priority process holds a lock a high priority one needs, and the fix is priority inheritance, which most mutex implementations offer and few use. The mistake is a lock held across a blocking write, which converts a slow consumer into a stalled producer with no timeout anywhere.',
      'code': """# the deadlock, in two stacks
# proc A: futex_wait(&Y) while holding X
# proc B: futex_wait(&X) while holding Y

# the discipline
# 1. one global order: X before Y, always, in every process
# 2. every acquisition has a timeout
if (pthread_mutex_timedlock(&y, &deadline) != 0) { log_deadlock(); abort_or_recover(); }

# and the diagnostic when it happens anyway
gdb -p $(pgrep -f proc_a) -batch -ex 'thread apply all bt'""",
      'lang': 'c',
     },
     {
      'name': 'Measuring IPC on the box you have',
      'body': 'The numbers that decide an IPC design are latency per round trip, throughput for the message size you actually send, and the tail rather than the mean, because a scheduling hiccup is invisible in an average. The measurement is a loop that sends a message and waits for a reply, with timestamps from a monotonic clock, run long enough to see the p99. Worked example: 100,000 round trips on a Unix socket show a p50 near a microsecond and a p99 ten times higher, and the p99 is what the request that times out in production experienced; a benchmark that reports only the mean hides the tail that the product cares about. Two mistakes make the measurement useless: timing with a wall clock that can jump, and measuring throughput with a receiver that is the bottleneck, which tells you about the receiver rather than the transport. The third, specific to this page, is measuring on a laptop with frequency scaling and then sizing a device with a slower core and a busy scheduler.',
      'code': '''# round trip, monotonic clock, and the tail you care about
for (i = 0; i < N; i++) {
  clock_gettime(CLOCK_MONOTONIC, &t0);
  send(fd, msg, len, 0); recv(fd, buf, len, 0);
  clock_gettime(CLOCK_MONOTONIC, &t1);
  samples[i] = ns(t1) - ns(t0);
}
# report p50, p99, p99.9, and the max, because the max is what an operator feels
# and pin both processes to cores with taskset, or the scheduler dominates the result''',
      'lang': 'c',
     },
     {
      'name': 'epoll and event loops: one thread, many descriptors',
      'body': 'epoll is the Linux way to wait on thousands of descriptors without asking about each one. You add descriptors to an interest list with `epoll_ctl`, then call `epoll_wait` once and get back only the ones that are ready, which is why the cost per call is proportional to the events that happened rather than to the number of descriptors being watched. The two modes matter. Level-triggered, the default, reports a descriptor as ready as long as data remains, so a partial read is fine and you will be told again; edge-triggered reports only the transition to ready, so you must drain the descriptor until it returns EAGAIN or you will never be told about the rest. The mistake that bites is a blocking descriptor in the set, which stalls the whole loop, and the related one is edge-triggered with a partial read. The event loop is the structure built on this: one thread, a set of callbacks, and the rule that no callback may block.',
      'code': '''// one loop, many descriptors, level-triggered so a partial read is safe
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/epoll.h>
#include <sys/socket.h>

int serve(int listen_fd, int (*handle)(int fd)) {
    int ep = epoll_create1(0);
    if (ep < 0) return -1;

    struct epoll_event ev;
    memset(&ev, 0, sizeof ev);
    ev.events = EPOLLIN;            // level-triggered: ready while data remains
    ev.data.fd = listen_fd;
    if (epoll_ctl(ep, EPOLL_CTL_ADD, listen_fd, &ev) < 0) return -1;

    struct epoll_event events[64];
    for (;;) {
        // one call, and the kernel returns only the ready descriptors
        int n = epoll_wait(ep, events, 64, -1);
        if (n < 0) return -1;
        for (int i = 0; i < n; i++) {
            int fd = events[i].data.fd;
            if (fd == listen_fd) {
                int client = accept(listen_fd, NULL, NULL);
                if (client < 0) continue;
                // a blocking descriptor here stalls the whole loop
                struct epoll_event cev;
                memset(&cev, 0, sizeof cev);
                cev.events = EPOLLIN;
                cev.data.fd = client;
                epoll_ctl(ep, EPOLL_CTL_ADD, client, &cev);
            } else {
                // level-triggered: a short read is fine, we will be told again
                if (handle(fd) <= 0) {
                    epoll_ctl(ep, EPOLL_CTL_DEL, fd, NULL);
                    close(fd);
                }
            }
        }
    }
}

// edge-triggered (EPOLLET) instead requires draining until EAGAIN:
//   while ((n = read(fd, buf, sizeof buf)) > 0) handle(buf, n);
//   if (n < 0 && errno != EAGAIN) close(fd);
// a partial read with EPOLLET never gets another notification for the rest.''',
      'lang': 'c',
     },
     {
      'name': 'Zero-copy and sendfile: the copy you can delete',
      'body': 'A normal file-to-socket send copies the data twice: disk to a kernel page cache buffer, then that buffer to a socket buffer, with the process copying in between. `sendfile` removes the second copy by telling the kernel to move pages from the file to the socket directly, so a static file server can serve at near line rate with a small buffer and no user-space memory per connection. The family is worth knowing: `sendfile` for file to socket, `splice` for moving pages between two pipes or a pipe and a socket, and `mmap` plus a write for the cases the others do not cover. What zero-copy does not remove is the syscall per chunk or the TCP/IP work, so it helps large payloads and does nothing for a 100-byte response. The mistake is using it where the data must be modified, since any transformation pulls the bytes back into user space and pays the copy you were trying to avoid.',
      'code': '''// sendfile: the kernel moves file pages to the socket, no user-space buffer
#define _POSIX_C_SOURCE 200809L
#include <fcntl.h>
#include <stdio.h>
#include <sys/sendfile.h>
#include <sys/stat.h>
#include <unistd.h>

int send_file(int out_fd, const char *path) {
    int in_fd = open(path, O_RDONLY);
    if (in_fd < 0) return -1;

    struct stat st;
    if (fstat(in_fd, &st) < 0) { close(in_fd); return -1; }

    off_t offset = 0;
    off_t remaining = st.st_size;
    while (remaining > 0) {
        // in_fd -> out_fd inside the kernel; returns bytes moved
        ssize_t sent = sendfile(out_fd, in_fd, &offset, (size_t) remaining);
        if (sent < 0) { close(in_fd); return -1; }
        if (sent == 0) break;
        remaining -= sent;
    }
    close(in_fd);
    return 0;
}

// what this removes: the read() into a user buffer and the write() back out,
// so a 10 MB file costs no 10 MB of process memory per connection.
//
// what it does not remove: one syscall per chunk, and the TCP/IP work itself.
//
// the mistake: using sendfile for a response you have to modify (gzip, a header
// injection, a template), which pulls the bytes back into user space and pays
// the copy you were avoiding. and using it for 100-byte responses, where the
// syscall dominates and there was nothing to save.''',
      'lang': 'c',
     },
     {
      'name': 'Shared memory cleanup and lifecycle',
      'body': "Shared memory outlives the process that created it, which is the whole point and the whole problem. A POSIX segment created with `shm_open` lives until `shm_unlink`, and a System V segment until `shmctl(IPC_RMID)`, so a crash between create and cleanup leaves a segment that the next start either reuses or trips over. The lifecycle that works: the creator unlinks immediately after mapping, so the name disappears and the memory is freed when the last mapping closes, which turns an orphan into an impossibility; every process maps by name, and a lock file or a PID in the header says who the owner is; and a startup check refuses to attach to a segment whose owner is dead rather than silently reading stale data. Sizing is the other half, because a segment sized for yesterday's load fails under today's. The mistakes are a segment with no version or size in its header, so a new binary reads an old layout as if it were the new one, and a cleanup path that only runs on a clean exit, which is exactly the path a crash does not take.",
      'code': '''// create, map, then unlink at once: the segment lives exactly as long as its
// mappings, so a crash cannot leave an orphan behind
#define _POSIX_C_SOURCE 200809L
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

#define SEG_SIZE (1u << 20)          // 1 MB

struct header {
    unsigned magic;                   // refuses a stale or foreign segment
    unsigned version;                 // refuses an old layout
    size_t   size;                    // refuses a smaller segment than expected
    pid_t    owner;
};

int *create_segment(const char *name, pid_t owner) {
    int fd = shm_open(name, O_CREAT | O_RDWR, 0600);
    if (fd < 0) return NULL;
    if (ftruncate(fd, SEG_SIZE) < 0) { close(fd); return NULL; }

    struct header *h = mmap(NULL, SEG_SIZE, PROT_READ | PROT_WRITE,
                            MAP_SHARED, fd, 0);
    if (h == MAP_FAILED) { close(fd); return NULL; }

    // unlink now: the name is gone, the memory survives while anyone maps it
    shm_unlink(name);

    h->magic = 0x5348474d;
    h->version = 2;
    h->size = SEG_SIZE;
    h->owner = owner;
    close(fd);                        // the mapping keeps the memory alive
    return (int *) (h + 1);
}

// the attach side must check what it finds rather than trust it
int attach_ok(const struct header *h) {
    return h->magic == 0x5348474d && h->version == 2 && h->size == SEG_SIZE;
}

// the mistakes: a header with no version or size, so a new binary reads an old
// layout; and cleanup that only runs on a clean exit, which a crash skips.
// System V equivalent: shmget + shmat, then shmctl(id, IPC_RMID, NULL) at once.''',
      'lang': 'c',
     },
     {
      'name': 'Abstract namespace sockets: a name with no file',
      'body': 'On Linux an `AF_UNIX` address can be abstract: if `sun_path[0]` is a null byte, the rest of the path is a name in a kernel namespace rather than a filesystem entry. Three consequences follow. There is no file to leave behind, so a crashed server does not block the next start with a stale socket, which removes the `unlink` before `bind` that every Unix socket program has. There are no filesystem permissions, so access is controlled by the network namespace the process is in rather than by mode bits, which is either convenient or a security surprise depending on who else shares the namespace. And the name is scoped to the namespace, so two containers can each bind the same abstract name without colliding, while two processes in the same namespace collide, which is a useful singleton guard. The address length must include the name and the leading null, and it is not null-terminated, which is the detail that makes a first attempt fail with EINVAL. The mistake is treating an abstract socket as a security boundary because it has no path: any process in the namespace can connect to it.',
      'code': r'''// an abstract AF_UNIX address: sun_path[0] = 0, no file on disk, no stale socket
#define _POSIX_C_SOURCE 200809L
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

int bind_abstract(const char *name) {
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if (fd < 0) return -1;

    struct sockaddr_un addr;
    memset(&addr, 0, sizeof addr);
    addr.sun_family = AF_UNIX;

    // the leading null byte is what makes it abstract; the name follows it
    addr.sun_path[0] = '\0';
    size_t n = strlen(name);
    if (n > sizeof addr.sun_path - 2) { close(fd); return -1; }
    memcpy(addr.sun_path + 1, name, n);

    // the length covers the null plus the name, and there is no terminator
    socklen_t len = (socklen_t) (offsetof(struct sockaddr_un, sun_path) + 1 + n);
    if (bind(fd, (struct sockaddr *) &addr, len) < 0) { close(fd); return -1; }
    if (listen(fd, 128) < 0) { close(fd); return -1; }
    return fd;                        // no unlink needed on exit, ever
}

// what it buys: no stale socket file after a crash, and a name scoped to the
// network namespace, so two containers can both bind "orders.sock".
// what it does not buy: permissions. any process in the namespace can connect,
// so an abstract socket is not a security boundary.
// the classic first failure: a length that omits the leading null (EINVAL) or
// a null-terminated name counted with strlen + 1.''',
      'lang': 'c',
     },
    ],
    'worked': [
     {
      'title': 'The gateway and the risk check that froze together',
      'problem': 'Two processes on one host, a gateway and a risk check, both stop responding at the same moment. Neither is using CPU, neither has crashed, and the only symptom is that requests stop and the watchdog restarts both after ninety seconds.',
      'steps': [
       {
        'text': 'Read both stacks before restarting anything, because a restart destroys the only evidence.',
        'code': '''gdb -p $(pgrep -f riskcheck) -batch -ex 'thread apply all bt' | head -20
# futex_wait <- lock_config <- apply_rules
gdb -p $(pgrep -f gateway) -batch -ex 'thread apply all bt' | head -20
# futex_wait <- lock_state <- publish_metrics''',
        'lang': 'bash',
       },
       {
        'text': 'Name the two locks and the order each process takes them.',
        'code': '''# gateway:   lock_state then lock_config
# riskcheck: lock_config then lock_state      <- opposite order''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm with a timed acquisition, which turns the hang into a log line.',
        'code': '''if (pthread_mutex_timedlock(&config, &dl) != 0) { log("config lock timeout, holder=%d", holder); }
# the log names the holder and the wait graph, which is what you needed at 3am''',
        'lang': 'c',
       },
       {
        'text': 'Fix the order in both processes, and add the timeout everywhere so a future mistake is visible.',
        'code': '''# documented order: state before config, in every process, enforced by a comment and a test
# and every acquisition has a 50ms timeout with a log on expiry''',
        'lang': 'c',
       },
       {
        'text': 'Verify with a fault injection that takes the locks in the wrong order on purpose.',
        'code': '''# before: deadlock within 4 minutes of the wrong-order injection, both processes hung
# after:  timeout logged at 50ms, one process recovered, no hang''',
        'lang': 'bash',
       },
      ],
      'final': 'Two processes took the same two locks in opposite orders, and the hang had no error to show. A documented order plus a timeout on every acquisition turned a silent deadlock into a log line, and the injection proves it stays that way.',
     },
     {
      'title': 'The socket that was slower than a pipe',
      'problem': 'A metrics agent sends each sample to a collector over a Unix domain socket. At 40,000 samples a second the agent spends 70 percent of its CPU in system time and the collector falls behind, even though the payload is 48 bytes.',
      'steps': [
       {
        'text': 'Read where the CPU goes, because system time in a loop like this is syscalls.',
        'code': '''perf top -p $(pgrep agent)
# 41% sys_sendto  18% sys_recvfrom  12% copy_user_enhanced_fast_string''',
        'lang': 'bash',
       },
       {
        'text': 'Count the syscalls per second, which is the number the design is paying.',
        'code': '''strace -c -f -p $(pgrep agent)
# sendto  40,112 calls in 1s     <- one syscall per sample, each with a wakeup''',
        'lang': 'bash',
       },
       {
        'text': 'Batch: one write per 100 samples, with a length prefix so the reader can frame.',
        'code': '''# build 100 records into a buffer, then one writev or one write
batch := make([]byte, 0, 100*52)
for _, s := range samples[:100] { batch = append(batch, encode(s)...) }
conn.Write(batch)''',
        'lang': 'go',
       },
       {
        'text': 'Or move to shared memory if the latency floor matters more than the simplicity.',
        'code': '''# a single producer ring buffer, 1MB, with an atomic write index
# the collector polls the index instead of blocking on a socket''',
        'lang': 'go',
       },
       {
        'text': 'Re-measure both the CPU and the throughput.',
        'code': '''# before: 40,112 syscalls/s, 70% system time, collector lag 4s
# after batching: 401 syscalls/s, 9% system time, lag 0.1s
# after shared memory: 0 syscalls in the hot path, p99 latency 0.6us''',
        'lang': 'bash',
       },
      ],
      'final': 'One syscall and one wakeup per 48 byte sample was the cost, not the copy. Batching by 100 cut system time from 70 to 9 percent, and a ring buffer removed the syscall from the hot path entirely.',
     },
     {
      'title': 'The reader that saw half a record',
      'problem': 'A vision pipeline writes detections into shared memory and a control process reads them. Once every few hours the control process reads a bounding box with a timestamp from the previous frame and coordinates from the next, and a motor moves to the wrong place.',
      'steps': [
       {
        'text': 'Confirm the corruption is a torn read rather than a logic error, by logging the record twice.',
        'code': '''# the reader logged ts=1002 with coordinates from frame 1003
# so it read across two writes, which means the record was not atomic''',
        'lang': 'bash',
       },
       {
        'text': 'Read the write path, which publishes the index before the data.',
        'code': '''shm->frames[idx] = rec;      // plain store
shm->write_idx = idx + 1;    // published with no barrier
# the compiler and the CPU are both free to reorder these''',
        'lang': 'bash',
       },
       {
        'text': 'Fix it with release and acquire, and make the record a fixed size with no pointers.',
        'code': '''__atomic_store_n(&shm->write_idx, idx + 1, __ATOMIC_RELEASE);   // writer
uint64_t n = __atomic_load_n(&shm->write_idx, __ATOMIC_ACQUIRE); // reader''',
        'lang': 'c',
       },
       {
        'text': 'Add a sequence number per record, so a reader can detect a torn read even if the barrier is wrong.',
        'code': '''# odd sequence while writing, even when complete; a reader that sees an odd value retries
# this is the seqlock pattern, and it makes the failure detectable rather than silent''',
        'lang': 'c',
       },
       {
        'text': 'Verify with a stress test that reads at maximum rate for an hour.',
        'code': '''# before: 1 torn read per 2-6 hours
# after:  0 in 24 hours, and the seqlock counter shows retries rather than corruptions''',
        'lang': 'bash',
       },
      ],
      'final': 'The writer published the index before the data, so a reader could see a frame that was half updated. Release and acquire ordering fixed the cause, and a seqlock sequence number makes any future tearing detectable rather than silent.',
     },
     {
      'title': 'The queue that stopped the producer forever',
      'problem': "An edge device runs a sensor reader and an uplink sender connected by a bounded queue. The uplink goes down for two hours because the site's link is flaky. The sensor reader blocks on a full queue, and the device stops collecting data entirely, which is worse than losing the uplink.",
      'steps': [
       {
        'text': 'Read the queue state and the process state, because a blocked producer is not a crash.',
        'code': '''ps -o pid,stat,wchan,cmd -p $(pgrep sensor)
# 812  S  mq_timedsend   sensor_reader      <- blocked in the send
mq_getattr(q, &attr);   # mq_curmsgs == mq_maxmsg''',
        'lang': 'bash',
       },
       {
        'text': 'Decide the policy explicitly: what should a sensor do when the uplink is gone.',
        'code': '''# keep the newest N samples, drop the oldest, and count the drops
# because a stale sample is worth less than a fresh one, and a silent drop is worse than a counted one''',
        'lang': 'bash',
       },
       {
        'text': 'Make the queue non-blocking with a drop policy, so the producer never stops.',
        'code': '''if (mq_send(q, msg, len, 0) == -1 && errno == EAGAIN) {
    mq_receive(q, oldest, sizeof oldest, NULL);   // drop the oldest
    mq_send(q, msg, len, 0);
    drops_total++;
}''',
        'lang': 'c',
       },
       {
        'text': 'Persist the samples that could not be sent, so the data survives the outage.',
        'code': '# a local ring file, capped, written before the queue, and drained by the uplink when it returns',
        'lang': 'bash',
       },
       {
        'text': 'Verify by cutting the uplink for two hours.',
        'code': '''# before: sensor stopped at minute 3, 0 samples collected for 117 minutes
# after:  100% of samples collected, 41% dropped from the queue but 100% on disk, uplink drained in 6 minutes''',
        'lang': 'bash',
       },
      ],
      'final': 'A bounded queue with a blocking producer turned a two hour uplink outage into a two hour collection outage. A drop policy plus a local ring file kept the sensor running and the data recoverable.',
     },
    ],
    'mistakes': [
     {
      'title': 'One syscall and one wakeup per message',
      'wrong': 'Send each small record with its own write on a socket, because the API is simple and the records are tiny.',
      'right': 'Batch into one write per batch, with a length prefix so the reader can frame, or move the hot path to a ring buffer.',
      'why': 'The copy of 48 bytes is nothing; the syscall and the scheduler wakeup dominate, so system time climbs until the process is doing bookkeeping rather than work. You catch it with strace -c, which shows the call count rather than the byte count.',
     },
     {
      'title': 'Publishing a shared memory index before the data',
      'wrong': 'Write the record and then update the index, assuming the reader will see the same order the code has.',
      'right': 'A release store for the index on the writer and an acquire load on the reader, plus a sequence number so a torn read is detectable.',
      'why': 'The compiler and the CPU may reorder the two stores, so a reader can observe a frame that is half written, and the corruption appears rarely and moves with load. You catch it with a stress test that reads at maximum rate, and with a seqlock counter that makes a retry visible.',
     },
     {
      'title': 'Taking two locks in different orders in different processes',
      'wrong': 'Each process takes the locks it needs in the order its own code finds convenient.',
      'right': 'One documented global order, followed everywhere, with a timeout on every acquisition so a mistake surfaces as a log line instead of a hang.',
      'why': 'Two processes holding one lock each and waiting for the other deadlock permanently, with no error and no CPU use, and the watchdog restarts them before anyone reads the stacks. You catch it by dumping both stacks before restarting anything, and by making the timeout part of the pattern.',
     },
     {
      'title': 'A blocking producer on a bounded queue',
      'wrong': 'The producer blocks when the queue is full, so nothing is lost, and a slow consumer is treated as back pressure.',
      'right': 'An explicit drop policy with a counter, plus persistence for the data that could not be sent, so the producer never stops producing.',
      'why': 'When the consumer dies or the uplink goes down, a blocking producer stops the whole pipeline, which is usually worse than losing the oldest samples. You catch it by checking the process state and the queue attributes together: a blocked producer with a full queue is a design decision nobody made.',
     },
     {
      'title': 'Doing work inside a signal handler',
      'wrong': 'The handler parses the message or takes a mutex, because that is where the signal arrives and it is convenient.',
      'right': 'The handler writes one byte to an eventfd or a self-pipe, and the main loop does the work.',
      'why': 'A handler can run in the middle of a malloc or a lock, so calling anything that allocates or blocks corrupts state in a way that looks random and never reproduces. You catch it by keeping every handler to async-signal-safe calls, and by an eventfd in the main loop.',
     },
    ],
    'interview': [
     {
      'q': 'What decides the latency of an IPC mechanism?',
      'a': 'Whether it copies and how many times it wakes the receiver. Pipes, sockets and queues copy through the kernel and pay two context switches and a memcpy per message; shared memory copies nothing and instead needs explicit synchronisation. For small messages the wakeup usually costs more than the copy, which is why batching often beats switching mechanism.',
     },
     {
      'q': 'When would you use a Unix domain socket over a TCP socket on the same host?',
      'a': 'Almost always, when both processes are on one machine. It skips the IP stack, has no port exhaustion, no checksums and no routing, and it can pass file descriptors between processes. TCP on loopback is the right choice only when the same code must work across hosts, or when you need the IP-level tooling you already know.',
     },
     {
      'q': 'What is the hard part of shared memory?',
      'a': 'Synchronisation and lifetime. You must agree on layout, on alignment, on when a record is complete, and on what happens when one side dies mid-write. The standard pattern is a single-producer ring buffer with an atomic index published with a release store and read with an acquire load, plus a sequence number so a torn read is detectable rather than silent.',
     },
     {
      'q': 'How do two processes on one box deadlock?',
      'a': 'By taking two locks in different orders: one holds X and waits for Y, the other holds Y and waits for X. Neither uses CPU, neither errors, and the system just stops. The fix is a documented global order plus a timeout on every acquisition, and the diagnosis is dumping both stacks before any restart destroys the evidence.',
     },
     {
      'q': 'What is priority inversion?',
      'a': "When a high priority process waits on a lock held by a low priority one, and a medium priority process keeps the low one from running, so the high priority work is delayed by something with no claim on the CPU. The fix is priority inheritance, where the holder temporarily takes the waiter's priority. It is a classic problem in real-time systems and it appears in any system with mixed priorities and shared locks.",
     },
     {
      'q': 'Why is a blocking producer on a bounded queue dangerous?',
      'a': 'Because it converts a consumer failure into a producer failure, and at an edge site the producer is usually the thing collecting data nobody can recapture. A drop policy with a counter, plus local persistence, keeps the producer running and makes the loss visible and bounded rather than a total stop.',
     },
     {
      'q': 'How do you make a signal handler safe?',
      'a': 'By doing almost nothing in it. Write one byte to an eventfd or a self-pipe and return; the main loop polls that descriptor and does the real work. Anything that allocates, locks or prints inside a handler can run in the middle of the same operation elsewhere and corrupt state, which produces crashes that never reproduce.',
     },
     {
      'q': 'How do you measure IPC properly?',
      'a': 'With a monotonic clock, a round trip loop, and a report of p50, p99 and max rather than a mean, because the tail is what an operator feels. Pin both processes to cores so the scheduler does not dominate the result, and make sure the receiver is not the bottleneck when you are measuring throughput rather than latency.',
     },
     {
      'q': 'What is the difference between a pipe and a message queue?',
      'a': 'A pipe is a byte stream with a buffer, one reader and one writer, and it blocks when full. A message queue keeps message boundaries and priorities, and can decouple the two processes in time, at the cost of a maximum message size and a queue depth you must choose. Both copy through the kernel; the difference is framing and whether the receiver can be slow.',
     },
     {
      'q': 'What would you check first when two local processes stop talking?',
      'a': 'The state of both processes rather than the protocol: whether one is blocked on a lock, a full queue or a read, and what it is waiting on. Then the socket or FIFO file, which may be stale after a crash. Then the stacks, before restarting anything. Most of these failures are visible in ps and one stack dump, and invisible in logs because nothing errored.',
     },
     {
      'q': 'Level-triggered or edge-triggered epoll, and what does the choice force in the code?',
      'a': 'Level-triggered reports a descriptor while data remains, so a partial read is safe and you are told again. Edge-triggered reports only the transition, so you must drain until EAGAIN or the rest of the data is never signalled. Either way no callback may block, because one blocking descriptor stalls the whole loop.',
     },
     {
      'q': 'What does sendfile actually remove, and when is it the wrong tool?',
      'a': 'It removes the copy through a user-space buffer, so the kernel moves file pages to the socket directly and a large response costs no process memory per connection. It does not remove the syscall per chunk or the TCP work, so it does nothing for small responses, and it is wrong whenever the bytes must be modified first, which pulls them back into user space.',
     },
     {
      'q': 'How do you stop shared memory leaking when the process crashes?',
      'a': 'Unlink the segment immediately after mapping it, so the name is gone and the memory lives exactly as long as its mappings. Put a magic, version and size in the header so an attach refuses a stale or foreign layout, and record the owner so a startup can detect a dead one instead of reading stale data.',
     },
     {
      'q': 'What is an abstract namespace socket, and what does it not give you?',
      'a': 'An AF_UNIX address whose first sun_path byte is null: the name lives in the kernel, so there is no file to leave behind and no stale socket after a crash, and the name is scoped to the network namespace. It gives no filesystem permissions, so any process in the namespace can connect, which means it is not a security boundary.',
     },
    ],
    'practice': [
     {
      'task': 'Measure the round trip between two processes on your own machine with three mechanisms: a pipe, a Unix domain socket, and shared memory. Report p50, p99 and max for each.',
      'good': "You have three numbers from your own hardware rather than from a blog, and you can explain the gap between them with the copy and the wakeup. You also know which one your product's latency budget can afford.",
     },
     {
      'task': 'Write a two-process program with a shared ring buffer and break it on purpose: remove the release barrier and watch a reader see a torn record.',
      'good': 'You can reproduce the corruption under load, explain why the barrier is what prevents it, and show a seqlock counter detecting it instead of a silent bad value. Restoring the barrier makes the counter show retries rather than corruptions.',
     },
     {
      'task': 'Create a deadlock between two processes with two locks in opposite orders, then diagnose it from stacks alone and fix it with an order and a timeout.',
      'good': 'You found the two stacks and named the locks without restarting the processes, and the fix turns the hang into a logged timeout. The injection that creates the deadlock on purpose now produces a log line instead of a freeze.',
     },
    ],
    'next': [
     [
      'Linux IPC overview: pipes, FIFOs, shared memory and sockets',
      'https://tldp.org/LDP/tlk/ipc/ipc.html',
     ],
     [
      'Linux man pages: unix(7) and mq_overview(7)',
      'https://man7.org/linux/man-pages/man7/unix.7.html',
     ],
     [
      'Linux man pages: eventfd and signalfd',
      'https://man7.org/linux/man-pages/man2/eventfd.2.html',
     ],
     [
      'LMAX Disruptor: a ring buffer design for low latency IPC',
      'https://lmax-exchange.github.io/disruptor/',
     ],
    ],
}
