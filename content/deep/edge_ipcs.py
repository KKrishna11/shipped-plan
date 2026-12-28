# -*- coding: utf-8 -*-
"""Deep page: Edge IPCs."""

from diagrams import chain, steps

PAGE = {
 "title": "Edge IPCs",
 "standfirst": "Inter-process communication is the part of a system that lives on one machine and still costs you like a network. Two processes that cannot share memory must copy bytes, and the copy is the whole cost model: the API looks trivial, the latency and the deadlocks are not. This page is the mechanisms in order of cost, and the failures that only appear when both processes are on the same box.",
 "what": {
  "plain": "IPC is how processes on one machine exchange data: pipes, sockets, shared memory, message queues, signals and event file descriptors. Each is a different answer to the same two questions, which is who copies the bytes and who waits. A pipe and a socket copy through the kernel; shared memory copies nothing but needs explicit synchronisation; a message queue copies into a kernel buffer and lets the receiver be slow. Choosing between them is choosing a latency, a failure mode and a debugging experience.",
  "picture": "A trading gateway and its risk check run on the same host and talk over a TCP socket on loopback. Measured latency is 60 microseconds per message and the budget is 20. Nothing is wrong with the code. The bytes crossed the kernel twice, through a TCP stack, for two processes on the same machine. A Unix domain socket, or a shared ring buffer with a memory barrier, is the same conversation without most of that cost.",
  "aside": "The failures unique to one box are the ones worth knowing: a deadlock between two processes that both hold a lock and wait for the other, a reader that sees a half-written record because the write was not atomic, and a producer blocked forever because the consumer died and the queue is full. None of those exist across a network in the same form, and all of them are hard to reproduce once.",
 },
 "why": {
  "problem": "A single service cannot use a whole machine safely: one crash takes everything, one language cannot do every job, and one memory space cannot be isolated. Splitting a process into several is how edge and embedded systems get isolation and specialisation, and once there are several, they have to talk. The choice of how they talk decides the latency floor of the whole product.",
  "before": "Before containers and microservices, splitting a process was a deliberate act with a protocol and a shared header file. The change came with cheap processes and sidecars, where a component is a separate process by default, so IPC is now the common case rather than the exception, and the cost of a loopback socket is paid by systems that never chose it.",
  "aside": "The most useful number to know for your own system is the round trip latency between two processes on the same host, measured rather than assumed. On a normal Linux box a Unix socket round trip is tens of microseconds, a loopback TCP round trip is somewhat more, and a shared memory handoff is under a microsecond. Everything else in this page is a variation on that.",
 },
 "concepts": [
  {"name": "The copy is the cost model",
   "body": "Every IPC mechanism either copies bytes or shares a page. Pipes, sockets and message queues copy through the kernel, which means two context switches and a memcpy per message; shared memory copies nothing and instead requires both processes to agree on when the data is valid. That single distinction predicts latency, throughput and most of the bugs. The other cost is a wakeup: when a receiver is blocked, the sender must make the kernel wake it, which is a scheduler operation and often larger than the copy for small messages. So the design question is not which API is faster but how many messages and how many wakeups the design needs.",
   "code": r"""# the four numbers that decide an IPC design, measured not assumed
# message size          how much is copied per handoff
# messages per second   the copy cost multiplied
# wakeups per second    one scheduler operation each, often the real cost
# latency budget        what the product actually needs

# measured on one Linux host, two processes, 64 byte messages
# shared memory ring      0.4 us
# unix domain socket     12   us
# tcp loopback           38   us
# posix mq              22   us""",
   "lang": "bash"},
  {"name": "Pipes and FIFOs: the simplest thing",
   "body": "A pipe is a kernel buffer between two processes with a read end and a write end, and it is the right default when the flow is one direction and the reader keeps up. Writes below the pipe buffer size are atomic, which makes small records safe without any framing, and writes larger than that can interleave if there are several writers. A FIFO is the same thing with a name, so unrelated processes can open it. The failure mode is a full buffer: a write blocks until the reader drains it, so a producer with no reader stops forever, and a process that dies holding the read end takes the pipeline with it.",
   "code": r"""# a pipe with two processes, and the two things that bite
# PIPE_BUF is the atomic write size, 4096 by default on Linux
# writes <= PIPE_BUF are atomic; larger writes can interleave between writers

mkfifo /tmp/feed
producer > /tmp/feed &        # blocks when the buffer is full, forever, if the reader dies
consumer < /tmp/feed

# the check for a stalled pipeline
ss -x -p | grep feed           # or: lsof /tmp/feed, and watch the process state 'D' or 'S'""",
   "lang": "bash"},
  {"name": "Unix domain sockets: streams, datagrams and passing descriptors",
   "body": "A Unix domain socket is the workhorse of local IPC. It has the socket API, so the code looks like networking, but it skips the IP stack: no checksums, no routing, no port exhaustion, and a filesystem path as the address. Stream sockets give a reliable byte stream like TCP, datagram sockets preserve message boundaries and can drop under pressure, and both support passing file descriptors to another process, which is how a supervisor hands a listening socket to a worker without the worker ever opening a port. The costs are that the path is a file with permissions, so a stale socket file after a crash blocks the next start, and that the byte stream still needs framing because a read can return half a message.",
   "code": r"""# stream: reliable bytes, so the receiver must frame messages itself
sock, _ := net.Listen("unix", "/run/gw.sock")
# and the framing that everyone forgets: length prefix, then payload
binary.Write(conn, binary.BigEndian, uint32(len(msg))); conn.Write(msg)

# datagram: message boundaries preserved, and no connection to maintain
conn, _ := net.Dial("unixgram", "/run/gw.dgram")

# passing a listening socket to a worker, which is how graceful restarts work
fds := syscall.UnixRights(int(listener.(*net.TCPListener).File().Fd()))
syscall.Sendmsg(sockFd, []byte{0}, fds, nil, 0)""",
   "lang": "go"},
  {"name": "Shared memory: fastest, and the hardest",
   "body": "Shared memory maps the same physical pages into two processes, so a write by one is visible to the other with no copy and no syscall. That is the fastest mechanism available and it comes with every problem the kernel was solving for you: you must agree on layout, on alignment, on when a record is complete, and on what happens when one side dies mid-write. The tools are memory barriers, atomics and a published index. A single-producer single-consumer ring buffer with an atomic write index is the standard pattern, and it is correct only if the reader never observes the index before the data, which is what a release barrier guarantees.",
   "code": r"""# the contract: the index is published last, and read first
// producer
buf[idx & mask] = record
atomic.StoreUint64(&writeIdx, idx+1)   // release: data is visible before the index

// consumer
n := atomic.LoadUint64(&writeIdx)      // acquire: index is visible before the data
if n > readIdx { rec := buf[readIdx & mask]; readIdx++ }

# and the layout has to be fixed by a struct both sides compile against, with
# explicit padding and fixed-width types, because a layout mismatch is silent corruption""",
   "lang": "go"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Message queues: a broker inside the kernel",
   "body": "A POSIX or System V message queue is a kernel buffer with priorities, where the receiver can be slow and the sender does not block until the queue is full. It copies like a socket, but it decouples the two processes in time, which is exactly what you want at an edge device where a consumer may be doing something slow and must not stall the producer. The costs are a fixed maximum message size, a queue depth you have to choose, and a filesystem or kernel limit that bites under load. The failure that matters is a full queue with a blocking producer: if the consumer has died, the producer stops, and at an edge site nobody is watching.",
   "code": r"""# posix queue: named, priority ordered, and bounded
mq_open("/feed", O_CREAT|O_RDWR, 0600, &attr)   # attr.mq_maxmsg, attr.mq_msgsize
mq_send(q, msg, len, priority=1)

# the limit that bites at 3am
cat /proc/sys/fs/mqueue/msg_max       # 10 messages by default
cat /proc/sys/fs/mqueue/msgsize_max   # 8192 bytes

# so a burst of 40 messages fails with EAGAIN unless the limit is raised or the design batches""",
   "lang": "c"},
 {"name": "Signals, eventfd and waking without data",
   "body": "Sometimes a process does not need to send data, only to say that something happened. A signal interrupts the receiver, and its handler can do almost nothing safely, so the usual pattern is to write one byte to a self-pipe or increment an eventfd from the handler and do the work in the main loop. eventfd is the modern version: a counter the kernel wakes poll on, with no payload and very little cost. The classic bug is doing real work in a signal handler, which is unsafe because the handler can run in the middle of a malloc or a lock, and the crash looks random and unreproducible.",
   "code": r"""# the safe pattern: handler signals, main loop works
static int efd;
void on_signal(int sig) { uint64_t one = 1; write(efd, &one, 8); }   // async-signal-safe

// main loop
poll(&(struct pollfd){efd, POLLIN, 0}, 1, -1);
uint64_t n; read(efd, &n, 8);
do_the_actual_work();

# and what not to do inside a handler: malloc, printf, a mutex, anything that can block""",
   "lang": "c"},
 {"name": "Deadlock, priority inversion and lock discipline",
   "body": "Two processes on one box can deadlock exactly as threads can, and it is worse to diagnose because the stacks are in two places. The cause is almost always lock ordering: process A holds X and waits for Y while B holds Y and waits for X. The rules that prevent it are unglamorous and effective: a global order for locks, never take a lock while holding another without following that order, and use a timeout on every acquisition so a deadlock becomes a visible error rather than a hang. Priority inversion is the other one, where a low priority process holds a lock a high priority one needs, and the fix is priority inheritance, which most mutex implementations offer and few use.",
   "code": r"""# the deadlock, in two stacks
# proc A: futex_wait(&Y) while holding X
# proc B: futex_wait(&X) while holding Y

# the discipline
# 1. one global order: X before Y, always, in every process
# 2. every acquisition has a timeout
if (pthread_mutex_timedlock(&y, &deadline) != 0) { log_deadlock(); abort_or_recover(); }

# and the diagnostic when it happens anyway
gdb -p $(pgrep -f proc_a) -batch -ex 'thread apply all bt'""",
   "lang": "c"},
 {"name": "Measuring IPC on the box you have",
   "body": "The numbers that decide an IPC design are latency per round trip, throughput for the message size you actually send, and the tail rather than the mean, because a scheduling hiccup is invisible in an average. The measurement is a loop that sends a message and waits for a reply, with timestamps from a monotonic clock, run long enough to see the p99. Two mistakes make the measurement useless: timing with a wall clock that can jump, and measuring throughput with a receiver that is the bottleneck, which tells you about the receiver rather than the transport.",
   "code": r"""# round trip, monotonic clock, and the tail you care about
for (i = 0; i < N; i++) {
  clock_gettime(CLOCK_MONOTONIC, &t0);
  send(fd, msg, len, 0); recv(fd, buf, len, 0);
  clock_gettime(CLOCK_MONOTONIC, &t1);
  samples[i] = ns(t1) - ns(t0);
}
# report p50, p99, p99.9, and the max, because the max is what an operator feels
# and pin both processes to cores with taskset, or the scheduler dominates the result""",
   "lang": "c"},
])

PAGE["worked"] = [
 {"title": "The gateway and the risk check that froze together",
  "problem": "Two processes on one host, a gateway and a risk check, both stop responding at the same moment. Neither is using CPU, neither has crashed, and the only symptom is that requests stop and the watchdog restarts both after ninety seconds.",
  "steps": [
   {"text": "Read both stacks before restarting anything, because a restart destroys the only evidence.",
    "code": r"""gdb -p $(pgrep -f riskcheck) -batch -ex 'thread apply all bt' | head -20
# futex_wait <- lock_config <- apply_rules
gdb -p $(pgrep -f gateway) -batch -ex 'thread apply all bt' | head -20
# futex_wait <- lock_state <- publish_metrics""",
    "lang": "bash"},
   {"text": "Name the two locks and the order each process takes them.",
    "code": r"""# gateway:   lock_state then lock_config
# riskcheck: lock_config then lock_state      <- opposite order""",
    "lang": "bash"},
   {"text": "Confirm with a timed acquisition, which turns the hang into a log line.",
    "code": r"""if (pthread_mutex_timedlock(&config, &dl) != 0) { log("config lock timeout, holder=%d", holder); }
# the log names the holder and the wait graph, which is what you needed at 3am""",
    "lang": "c"},
   {"text": "Fix the order in both processes, and add the timeout everywhere so a future mistake is visible.",
    "code": r"""# documented order: state before config, in every process, enforced by a comment and a test
# and every acquisition has a 50ms timeout with a log on expiry""",
    "lang": "c"},
   {"text": "Verify with a fault injection that takes the locks in the wrong order on purpose.",
    "code": r"""# before: deadlock within 4 minutes of the wrong-order injection, both processes hung
# after:  timeout logged at 50ms, one process recovered, no hang""",
    "lang": "bash"}],
  "final": "Two processes took the same two locks in opposite orders, and the hang had no error to show. A documented order plus a timeout on every acquisition turned a silent deadlock into a log line, and the injection proves it stays that way."},
 {"title": "The socket that was slower than a pipe",
  "problem": "A metrics agent sends each sample to a collector over a Unix domain socket. At 40,000 samples a second the agent spends 70 percent of its CPU in system time and the collector falls behind, even though the payload is 48 bytes.",
  "steps": [
   {"text": "Read where the CPU goes, because system time in a loop like this is syscalls.",
    "code": r"""perf top -p $(pgrep agent)
# 41% sys_sendto  18% sys_recvfrom  12% copy_user_enhanced_fast_string""",
    "lang": "bash"},
   {"text": "Count the syscalls per second, which is the number the design is paying.",
    "code": r"""strace -c -f -p $(pgrep agent)
# sendto  40,112 calls in 1s     <- one syscall per sample, each with a wakeup""",
    "lang": "bash"},
   {"text": "Batch: one write per 100 samples, with a length prefix so the reader can frame.",
    "code": r"""# build 100 records into a buffer, then one writev or one write
batch := make([]byte, 0, 100*52)
for _, s := range samples[:100] { batch = append(batch, encode(s)...) }
conn.Write(batch)""",
    "lang": "go"},
   {"text": "Or move to shared memory if the latency floor matters more than the simplicity.",
    "code": r"""# a single producer ring buffer, 1MB, with an atomic write index
# the collector polls the index instead of blocking on a socket""",
    "lang": "go"},
   {"text": "Re-measure both the CPU and the throughput.",
    "code": r"""# before: 40,112 syscalls/s, 70% system time, collector lag 4s
# after batching: 401 syscalls/s, 9% system time, lag 0.1s
# after shared memory: 0 syscalls in the hot path, p99 latency 0.6us""",
    "lang": "bash"}],
  "final": "One syscall and one wakeup per 48 byte sample was the cost, not the copy. Batching by 100 cut system time from 70 to 9 percent, and a ring buffer removed the syscall from the hot path entirely."},
 {"title": "The reader that saw half a record",
  "problem": "A vision pipeline writes detections into shared memory and a control process reads them. Once every few hours the control process reads a bounding box with a timestamp from the previous frame and coordinates from the next, and a motor moves to the wrong place.",
  "steps": [
   {"text": "Confirm the corruption is a torn read rather than a logic error, by logging the record twice.",
    "code": r"""# the reader logged ts=1002 with coordinates from frame 1003
# so it read across two writes, which means the record was not atomic""",
    "lang": "bash"},
   {"text": "Read the write path, which publishes the index before the data.",
    "code": r"""shm->frames[idx] = rec;      // plain store
shm->write_idx = idx + 1;    // published with no barrier
# the compiler and the CPU are both free to reorder these""",
    "lang": "bash"},
   {"text": "Fix it with release and acquire, and make the record a fixed size with no pointers.",
    "code": r"""__atomic_store_n(&shm->write_idx, idx + 1, __ATOMIC_RELEASE);   // writer
uint64_t n = __atomic_load_n(&shm->write_idx, __ATOMIC_ACQUIRE); // reader""",
    "lang": "c"},
   {"text": "Add a sequence number per record, so a reader can detect a torn read even if the barrier is wrong.",
    "code": r"""# odd sequence while writing, even when complete; a reader that sees an odd value retries
# this is the seqlock pattern, and it makes the failure detectable rather than silent""",
    "lang": "c"},
   {"text": "Verify with a stress test that reads at maximum rate for an hour.",
    "code": r"""# before: 1 torn read per 2-6 hours
# after:  0 in 24 hours, and the seqlock counter shows retries rather than corruptions""",
    "lang": "bash"}],
  "final": "The writer published the index before the data, so a reader could see a frame that was half updated. Release and acquire ordering fixed the cause, and a seqlock sequence number makes any future tearing detectable rather than silent."},
 {"title": "The queue that stopped the producer forever",
  "problem": "An edge device runs a sensor reader and an uplink sender connected by a bounded queue. The uplink goes down for two hours because the site's link is flaky. The sensor reader blocks on a full queue, and the device stops collecting data entirely, which is worse than losing the uplink.",
  "steps": [
   {"text": "Read the queue state and the process state, because a blocked producer is not a crash.",
    "code": r"""ps -o pid,stat,wchan,cmd -p $(pgrep sensor)
# 812  S  mq_timedsend   sensor_reader      <- blocked in the send
mq_getattr(q, &attr);   # mq_curmsgs == mq_maxmsg""",
    "lang": "bash"},
   {"text": "Decide the policy explicitly: what should a sensor do when the uplink is gone.",
    "code": r"""# keep the newest N samples, drop the oldest, and count the drops
# because a stale sample is worth less than a fresh one, and a silent drop is worse than a counted one""",
    "lang": "bash"},
   {"text": "Make the queue non-blocking with a drop policy, so the producer never stops.",
    "code": r"""if (mq_send(q, msg, len, 0) == -1 && errno == EAGAIN) {
    mq_receive(q, oldest, sizeof oldest, NULL);   // drop the oldest
    mq_send(q, msg, len, 0);
    drops_total++;
}""",
    "lang": "c"},
   {"text": "Persist the samples that could not be sent, so the data survives the outage.",
    "code": r"""# a local ring file, capped, written before the queue, and drained by the uplink when it returns""",
    "lang": "bash"},
   {"text": "Verify by cutting the uplink for two hours.",
    "code": r"""# before: sensor stopped at minute 3, 0 samples collected for 117 minutes
# after:  100% of samples collected, 41% dropped from the queue but 100% on disk, uplink drained in 6 minutes""",
    "lang": "bash"}],
  "final": "A bounded queue with a blocking producer turned a two hour uplink outage into a two hour collection outage. A drop policy plus a local ring file kept the sensor running and the data recoverable."},
]

PAGE["mistakes"] = [
 {"title": "One syscall and one wakeup per message",
  "wrong": "Send each small record with its own write on a socket, because the API is simple and the records are tiny.",
  "right": "Batch into one write per batch, with a length prefix so the reader can frame, or move the hot path to a ring buffer.",
  "why": "The copy of 48 bytes is nothing; the syscall and the scheduler wakeup dominate, so system time climbs until the process is doing bookkeeping rather than work. You catch it with strace -c, which shows the call count rather than the byte count."},
 {"title": "Publishing a shared memory index before the data",
  "wrong": "Write the record and then update the index, assuming the reader will see the same order the code has.",
  "right": "A release store for the index on the writer and an acquire load on the reader, plus a sequence number so a torn read is detectable.",
  "why": "The compiler and the CPU may reorder the two stores, so a reader can observe a frame that is half written, and the corruption appears rarely and moves with load. You catch it with a stress test that reads at maximum rate, and with a seqlock counter that makes a retry visible."},
 {"title": "Taking two locks in different orders in different processes",
  "wrong": "Each process takes the locks it needs in the order its own code finds convenient.",
  "right": "One documented global order, followed everywhere, with a timeout on every acquisition so a mistake surfaces as a log line instead of a hang.",
  "why": "Two processes holding one lock each and waiting for the other deadlock permanently, with no error and no CPU use, and the watchdog restarts them before anyone reads the stacks. You catch it by dumping both stacks before restarting anything, and by making the timeout part of the pattern."},
 {"title": "A blocking producer on a bounded queue",
  "wrong": "The producer blocks when the queue is full, so nothing is lost, and a slow consumer is treated as back pressure.",
  "right": "An explicit drop policy with a counter, plus persistence for the data that could not be sent, so the producer never stops producing.",
  "why": "When the consumer dies or the uplink goes down, a blocking producer stops the whole pipeline, which is usually worse than losing the oldest samples. You catch it by checking the process state and the queue attributes together: a blocked producer with a full queue is a design decision nobody made."},
 {"title": "Doing work inside a signal handler",
  "wrong": "The handler parses the message or takes a mutex, because that is where the signal arrives and it is convenient.",
  "right": "The handler writes one byte to an eventfd or a self-pipe, and the main loop does the work.",
  "why": "A handler can run in the middle of a malloc or a lock, so calling anything that allocates or blocks corrupts state in a way that looks random and never reproduces. You catch it by keeping every handler to async-signal-safe calls, and by an eventfd in the main loop."},
]

PAGE["interview"] = [
 {"q": "What decides the latency of an IPC mechanism?",
  "a": "Whether it copies and how many times it wakes the receiver. Pipes, sockets and queues copy through the kernel and pay two context switches and a memcpy per message; shared memory copies nothing and instead needs explicit synchronisation. For small messages the wakeup usually costs more than the copy, which is why batching often beats switching mechanism."},
 {"q": "When would you use a Unix domain socket over a TCP socket on the same host?",
  "a": "Almost always, when both processes are on one machine. It skips the IP stack, has no port exhaustion, no checksums and no routing, and it can pass file descriptors between processes. TCP on loopback is the right choice only when the same code must work across hosts, or when you need the IP-level tooling you already know."},
 {"q": "What is the hard part of shared memory?",
  "a": "Synchronisation and lifetime. You must agree on layout, on alignment, on when a record is complete, and on what happens when one side dies mid-write. The standard pattern is a single-producer ring buffer with an atomic index published with a release store and read with an acquire load, plus a sequence number so a torn read is detectable rather than silent."},
 {"q": "How do two processes on one box deadlock?",
  "a": "By taking two locks in different orders: one holds X and waits for Y, the other holds Y and waits for X. Neither uses CPU, neither errors, and the system just stops. The fix is a documented global order plus a timeout on every acquisition, and the diagnosis is dumping both stacks before any restart destroys the evidence."},
 {"q": "What is priority inversion?",
  "a": "When a high priority process waits on a lock held by a low priority one, and a medium priority process keeps the low one from running, so the high priority work is delayed by something with no claim on the CPU. The fix is priority inheritance, where the holder temporarily takes the waiter's priority. It is a classic problem in real-time systems and it appears in any system with mixed priorities and shared locks."},
 {"q": "Why is a blocking producer on a bounded queue dangerous?",
  "a": "Because it converts a consumer failure into a producer failure, and at an edge site the producer is usually the thing collecting data nobody can recapture. A drop policy with a counter, plus local persistence, keeps the producer running and makes the loss visible and bounded rather than a total stop."},
 {"q": "How do you make a signal handler safe?",
  "a": "By doing almost nothing in it. Write one byte to an eventfd or a self-pipe and return; the main loop polls that descriptor and does the real work. Anything that allocates, locks or prints inside a handler can run in the middle of the same operation elsewhere and corrupt state, which produces crashes that never reproduce."},
 {"q": "How do you measure IPC properly?",
  "a": "With a monotonic clock, a round trip loop, and a report of p50, p99 and max rather than a mean, because the tail is what an operator feels. Pin both processes to cores so the scheduler does not dominate the result, and make sure the receiver is not the bottleneck when you are measuring throughput rather than latency."},
 {"q": "What is the difference between a pipe and a message queue?",
  "a": "A pipe is a byte stream with a buffer, one reader and one writer, and it blocks when full. A message queue keeps message boundaries and priorities, and can decouple the two processes in time, at the cost of a maximum message size and a queue depth you must choose. Both copy through the kernel; the difference is framing and whether the receiver can be slow."},
 {"q": "What would you check first when two local processes stop talking?",
  "a": "The state of both processes rather than the protocol: whether one is blocked on a lock, a full queue or a read, and what it is waiting on. Then the socket or FIFO file, which may be stale after a crash. Then the stacks, before restarting anything. Most of these failures are visible in ps and one stack dump, and invisible in logs because nothing errored."},
]

PAGE["practice"] = [
 {"task": "Measure the round trip between two processes on your own machine with three mechanisms: a pipe, a Unix domain socket, and shared memory. Report p50, p99 and max for each.",
  "good": "You have three numbers from your own hardware rather than from a blog, and you can explain the gap between them with the copy and the wakeup. You also know which one your product's latency budget can afford."},
 {"task": "Write a two-process program with a shared ring buffer and break it on purpose: remove the release barrier and watch a reader see a torn record.",
  "good": "You can reproduce the corruption under load, explain why the barrier is what prevents it, and show a seqlock counter detecting it instead of a silent bad value. Restoring the barrier makes the counter show retries rather than corruptions."},
 {"task": "Create a deadlock between two processes with two locks in opposite orders, then diagnose it from stacks alone and fix it with an order and a timeout.",
  "good": "You found the two stacks and named the locks without restarting the processes, and the fix turns the hang into a logged timeout. The injection that creates the deadlock on purpose now produces a log line instead of a freeze."},
]

PAGE["next"] = [
 ["Linux IPC overview: pipes, FIFOs, shared memory and sockets", "https://tldp.org/LDP/tlk/ipc/ipc.html"],
 ["Linux man pages: unix(7) and mq_overview(7)", "https://man7.org/linux/man-pages/man7/unix.7.html"],
 ["Linux man pages: eventfd and signalfd", "https://man7.org/linux/man-pages/man2/eventfd.2.html"],
 ["LMAX Disruptor: a ring buffer design for low latency IPC", "https://lmax-exchange.github.io/disruptor/"],
]

COMPANY = [
 {"title": "A trading gateway that moved off loopback",
  "context": "A gateway and a risk check on the same host, talking over TCP on loopback because the code was written when they were on different machines. The risk check had grown into the hot path, and the round trip budget was 20 microseconds against a measured 60. The work was to keep the same interface and change only the transport.",
  "flow": [
   {"step": "Measure the current round trip and the budget, before changing anything.",
    "code": r"""# 64 byte request/response, 1,000,000 iterations, monotonic clock
# p50 38us, p99 61us, max 240us      budget: 20us"""},
   {"step": "Move to a Unix domain socket first, because it is a one line change and sets the floor.",
    "code": r"""net.Dial("unix", "/run/risk.sock")   # same protocol, no IP stack
# p50 12us, p99 21us, max 90us"""},
   {"step": "Then move the hot path to a shared ring buffer, keeping the socket for control messages.",
    "code": r"""# request ring and response ring, single producer each, atomic indexes with release/acquire
# the socket stays for configuration and health, which are not latency sensitive"""},
   {"step": "Add the check that a torn read or a missed wakeup cannot pass silently.",
    "code": r"""# a sequence number per slot, and a counter for reader retries and producer spins
# alarm if retries exceed 0.1% of messages"""},
   {"step": "Re-measure and record the numbers next to the design decision.",
    "code": r"""# tcp loopback   p50 38us
# unix socket    p50 12us
# ring buffer    p50 0.4us, p99 1.1us, max 8us (one scheduler hiccup)"""},
  ],
  "failures": [
   {"what": "The two processes shared a TCP connection on loopback because the code predated co-location.",
    "why": "Every request crossed the IP stack twice for two processes on the same host, which was 38 microseconds of a 20 microsecond budget.",
    "fix": "A Unix domain socket for the same protocol, then a shared ring buffer for the hot path, with the socket kept for control messages."},
   {"what": "The first ring buffer published the write index before the record.",
    "why": "A reader occasionally took a response that mixed two frames, which showed up as a wrong risk decision about once a day and was blamed on the model.",
    "fix": "Release and acquire ordering on the index, plus a sequence number per slot so a torn read is detected and retried rather than used."},
   {"what": "The risk check blocked on a lock held by a configuration reload.",
    "why": "A reload every ten minutes held the config lock for up to 40 milliseconds, which stalled the hot path and produced latency spikes nobody could attribute.",
    "fix": "The config is now published as an immutable snapshot with an atomic pointer swap, so readers never take a lock."},
  ],
  "question": "Why keep the socket at all once the ring buffer works? Because control messages, health checks and configuration changes do not need microsecond latency, and a socket gives you a request and a reply with no shared state to get wrong. The fast path is the exception, not the pattern."},
 {"title": "An edge vision device that stopped collecting",
  "context": "A vision device on a factory floor running a detector process and an uplink process, connected by a bounded message queue. The site's network went down for two hours during a shift, the uplink process blocked, the queue filled, and the detector stopped, so the shift's data was lost entirely even though the camera and the model were fine.",
  "flow": [
   {"step": "Read the state of both processes at the moment of the stall, rather than the logs.",
    "code": r"""ps -o pid,stat,wchan,cmd -p $(pgrep -f detector)
# 812 S mq_timedsend detector      <- blocked, not crashed
mq_getattr(q, &attr)               # mq_curmsgs == mq_maxmsg"""},
   {"step": "Decide the policy for a full queue, which is the decision nobody had made.",
    "code": r"""# keep the newest frames, drop the oldest, count the drops, and write every frame to disk first"""},
   {"step": "Make the producer non-blocking with an explicit drop, and persist before enqueue.",
    "code": r"""write(local_ring_fd, frame, len);            # durable first
if (mq_send(q, frame, len, 0) == -1 && errno == EAGAIN) { drop_oldest(q); drops_total++; }"""},
   {"step": "Give the uplink a drain path, so the backlog clears when the link returns.",
    "code": r"""# read the local ring from the last acknowledged offset, send, advance the offset
# bounded at 4GB, oldest overwritten, with a metric for overwritten bytes"""},
   {"step": "Verify with a two hour uplink cut and a full shift of frames.",
    "code": r"""# before: detector stopped at minute 3, 0 frames for 117 minutes
# after:  100% of frames on disk, 38% dropped from the queue, backlog drained in 6 minutes"""},
  ],
  "failures": [
   {"what": "The queue was bounded and the producer blocked when it filled.",
    "why": "A network outage became a collection outage, which was worse than the lost uplink, because the frames could not be recaptured and the camera kept producing them.",
    "fix": "A non-blocking producer with an explicit drop-oldest policy, a counted drop metric, and every frame persisted to a local ring file before it is queued."},
   {"what": "There was no local buffer, so the queue was the only storage.",
    "why": "A two hour outage exceeded the queue depth within three minutes, and the data that had already been dropped could not be recovered by any later action.",
    "fix": "A capped local ring file sized to a full shift, drained by the uplink from the last acknowledged offset."},
   {"what": "The health check reported the device as healthy because the detector process was alive.",
    "why": "A blocked producer looks alive, so the dashboard was green while nothing was being collected, and the shift ended before anyone looked.",
    "fix": "The health check now includes frames collected per minute, so a stall is a metric rather than a process state."},
  ],
  "question": "Why not just increase the queue depth? Because a queue sized for the worst outage is a queue that fills memory on a device that has little, and the failure returns the first time the outage is longer. Persistence plus a drop policy is bounded in memory and unbounded in time."},
]

PROJECTS = [
 {"title": "Benchmark three IPC mechanisms on your own machine",
  "brief": "Write the same request and response over a pipe, a Unix domain socket and a shared ring buffer, and measure p50, p99 and max for a 64 byte message. Then explain the differences with the copy and the wakeup.",
  "time": "An evening",
  "stack": "C or Go, a monotonic clock, and taskset to pin the processes",
  "steps": [
   {"text": "Build one loop that sends a message and waits for a reply, for each mechanism.",
    "code": r"""clock_gettime(CLOCK_MONOTONIC, &t0); send(); recv(); clock_gettime(CLOCK_MONOTONIC, &t1);"""},
   {"text": "Run a million iterations and report percentiles, not a mean.",
    "code": r"""# p50, p99, p99.9, max, and the count of samples above 10x p50"""},
   {"text": "Pin both processes and repeat, to see how much of the tail is the scheduler.",
    "code": r"""taskset -c 2,3 ./bench_unix    # versus unpinned"""},
   {"text": "Write the explanation next to the numbers.",
    "code": r"""# pipe 15us, unix 12us, ring 0.4us: the ring removes the syscall and the wakeup"""},
  ],
  "done": ["Three measured distributions from your hardware, with percentiles and max",
           "An explanation of each gap in terms of copies and wakeups",
           "A pinned run showing how much of the tail is scheduling",
           "A statement of which mechanism your own latency budget can afford"],
  "learn": "The cost of IPC is dominated by syscalls and wakeups for small messages, and the only way to know your floor is to measure it on the machine you deploy to."},
 {"title": "Break a shared buffer and detect it",
  "brief": "Build a single-producer single-consumer ring buffer, then remove the release barrier and watch a reader take a torn record. Then add a sequence number so the tearing is detected instead of used.",
  "time": "An evening",
  "stack": "C or Go with atomics, two processes, and a stress loop",
  "steps": [
   {"text": "Build the correct version and verify it under load.",
    "code": r"""# 1M messages, zero retries, zero corruptions"""},
   {"text": "Replace the release store with a plain store and run again.",
    "code": r"""# corruptions appear within seconds at high rate, and only under load"""},
   {"text": "Add a per-slot sequence number and make the reader retry on an odd value.",
    "code": r"""# corruptions become retries, and the retry counter proves the barrier is missing"""},
   {"text": "Restore the barrier and confirm the counter drops to zero.",
    "code": r"""# retries 0 over 10 minutes at maximum rate"""},
  ],
  "done": ["A reproducible torn read caused only by the missing barrier",
           "A seqlock counter that turns corruption into a detected retry",
           "Before and after numbers for corruptions and retries",
           "A comment in the code explaining the ordering, so the next edit does not remove it"],
  "learn": "Memory ordering is invisible until it is wrong, and a sequence number is what turns an invisible bug into a measurable one."},
 {"title": "Create and diagnose a two-process deadlock",
  "brief": "Write two processes that take two locks in opposite orders, provoke the deadlock, and diagnose it from stacks alone. Then fix it with a documented order and a timeout, and prove the fix with the same provocation.",
  "time": "An evening",
  "stack": "Two processes, two shared locks (a file lock or a POSIX mutex in shared memory), and gdb",
  "steps": [
   {"text": "Provoke it deterministically by delaying one process between the two acquisitions.",
    "code": r"""# A: lock X, sleep 50ms, lock Y      B: lock Y, sleep 50ms, lock X"""},
   {"text": "Confirm both are blocked, with no CPU use and no error.",
    "code": r"""ps -o pid,stat,wchan -p $(pgrep -d, 'proc_a|proc_b')"""},
   {"text": "Dump both stacks and name the locks from the frames.",
    "code": r"""gdb -p <pid> -batch -ex 'thread apply all bt'"""},
   {"text": "Fix with a global order and a timeout, then re-run the provocation.",
    "code": r"""# both take X then Y; every acquisition has a 50ms timeout that logs the holder"""},
  ],
  "done": ["A deadlock you can reproduce on demand",
           "A diagnosis made from stacks, before any restart",
           "A fix that turns the hang into a logged timeout",
           "The same provocation now producing a log line rather than a freeze"],
  "learn": "A deadlock between processes is a lock-ordering bug, and the timeout is what makes it observable in production rather than a ninety second freeze nobody can explain."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "fundamentals",
 "practical", "debugging", "system design", "fundamentals",
 "debugging", "practical",
]

DIAGRAMS = {"concept": {
 "The copy is the cost model": {
  "svg": chain([
   {"t": "Producer", "s": "has bytes to hand to another process", "f": "fails here: batching is the only lever that changes the per-message cost"},
   {"t": "Copy into kernel", "s": "the bytes move from user space to a buffer", "f": "fails here: one memcpy per message, and it is the cheapest part"},
   {"t": "Wake the receiver", "s": "the kernel schedules the blocked process", "f": "fails here: a scheduler operation per message, usually the real cost"},
   {"t": "Context switch", "s": "the CPU changes process", "f": "fails here: two switches per round trip, and cache lines are lost each time"},
   {"t": "Copy out", "s": "the bytes move into the receiver", "f": "fails here: the second memcpy, and the receiver may not be scheduled yet"},
   {"t": "Receiver runs", "s": "processes the message", "f": "fails here: at high rates the receiver spends its time being woken rather than working"},
  ]),
  "caption": "What a message actually costs, and the one step that dominates it.",
  "steps": steps(
   ("Producer", "has data for another process on the same machine", "a buffer, and a destination", "the design lever is how many messages carry the same total bytes, because every per-message cost multiplies with the count"),
   ("Copy into kernel", "copies the bytes into a kernel buffer", "a memcpy of the message size", "for a 48 byte message the copy is a few nanoseconds, which is why optimising it is almost never the win"),
   ("Wake the receiver", "makes a blocked process runnable", "a scheduler operation, and a wakeup", "this is usually the dominant cost, and it is why one message per syscall is slow even when the payload is tiny"),
   ("Context switch", "switches the CPU between processes", "a switch, and the loss of warm caches", "two switches per round trip, and the cache effect makes the measured latency worse than the instruction count suggests"),
   ("Copy out", "moves the bytes into the receiver's buffer", "the second memcpy", "the receiver may not run immediately, so the sender's measured round trip includes a scheduling delay it cannot control"),
   ("Receiver runs", "processes the message and replies", "the work, and then the same path back", "at high rates the receiver spends most of its CPU on wakeups rather than work, which is the point where batching or shared memory wins"),
  ),
 },
 "Shared memory: fastest, and the hardest": {
  "svg": chain([
   {"t": "Map the region", "s": "both processes map the same pages", "f": "fails here: a different layout or alignment between the two is silent corruption"},
   {"t": "Write the record", "s": "the producer writes into the buffer", "f": "fails here: a reader may see a partially written record"},
   {"t": "Publish the index", "s": "the producer says the record is ready", "f": "fails here: without a release barrier the index can become visible before the data"},
   {"t": "Reader observes", "s": "the consumer loads the index and reads", "f": "fails here: without an acquire barrier it can read stale data after a new index"},
   {"t": "Detect tearing", "s": "a sequence number says whether the record is complete", "f": "fails here: with no sequence number a torn read is silent and becomes a wrong decision"},
   {"t": "Reclaim", "s": "the slot is reused once consumed", "f": "fails here: a dead consumer leaves the producer spinning or overwriting unread data"},
  ]),
  "caption": "The four steps of a shared buffer, and the ordering mistake in each.",
  "steps": steps(
   ("Map the region", "gives both processes the same physical pages", "a mapping, and an agreed layout", "a layout difference between two builds of the same struct produces corruption that looks like a hardware fault, so the layout is a compiled contract"),
   ("Write the record", "puts the data where the reader will look", "the record bytes, and a slot index", "the reader has no way to know the write finished unless something publishes that fact separately"),
   ("Publish the index", "announces that the record is complete", "an atomic store of the write index", "without a release barrier the store can be reordered before the data, so the reader sees an index for bytes that are not there yet"),
   ("Reader observes", "loads the index and reads the slot", "an atomic load, then the record", "without an acquire barrier the load of the data can be reordered before the index, so the reader acts on the previous record"),
   ("Detect tearing", "checks whether the record was complete when read", "a sequence number per slot", "with no sequence number the tearing is invisible, and the failure appears as an occasional wrong answer rather than a crash"),
   ("Reclaim", "reuses the slot after the reader is done", "a read index the producer respects", "a consumer that dies mid-record leaves the producer blocked or overwriting, which is why the producer needs a policy and a counter"),
  ),
 },
}}

VIDEOS = {
 "The copy is the cost model": {
  "id": "Y2mDwW2pMv4", "title": "IPC: To Share Memory Or To Send Messages",
  "channel": "Core Dumped", "length": "14:14", "views": "305.2K",
  "why": "Fourteen minutes on the one decision underneath every IPC mechanism: share the bytes or copy them, and who waits when. It is the mental model this whole page is built on, explained better than most textbooks manage."},
 "Pipes and FIFOs: the simplest thing": {
  "id": "HN2ZCko4GxA", "title": "Linux IPC Explained: How Programs Talk to Each Other",
  "channel": "Bit Byte Talks", "length": "13:24", "views": "27.5K",
  "why": "Thirteen minutes covering pipes first and then the rest, which is the right order because a pipe is the baseline every other mechanism is compared against. It shows the blocking behaviour that causes the deadlocks later in this page."},
 "Unix domain sockets: streams, datagrams and passing descriptors": {
  "id": "mpWd1KGl754", "title": "The Superpower of Unix Sockets",
  "channel": "Simon Racz", "length": "1:19:59", "views": "10.3K",
  "why": "An hour and twenty on what a Unix socket can do that a TCP socket cannot, including passing file descriptors between processes. Long, and the only video here that treats the mechanism as a tool rather than a definition."},
 "Shared memory: fastest, and the hardest": {
  "id": "ToV1ee6Jq0E", "title": "Shared Memory Explained: Inter-Process Communication for Beginners",
  "channel": "CodeLucky", "length": "6:50", "views": "3.4K",
  "why": "Seven minutes on what sharing pages means and why synchronisation becomes the application's problem. It is an introduction, so the memory-ordering detail comes from this page rather than the video."},
 "Message queues: a broker inside the kernel": {
  "id": "5osOHhBWKOQ", "title": "Greybeard Qualification (Linux Internals) part 1: Process Structure and IPC",
  "channel": "Google TechTalks", "length": "52:58", "views": "49.5K",
  "why": "A long technical talk on Linux process structure and the IPC facilities, which is where the queue limits and the kernel-side behaviour make sense. Dated, and still the most complete explanation of the mechanisms here."},
 "Signals, eventfd and waking without data": {
  "id": "BU9m45WWqjM", "title": "Linux Internals : Interprocess Communication",
  "channel": "DJ Ware", "length": "24:16", "views": "63.1K",
  "why": "Twenty four minutes on the signalling and notification side of IPC, including why a handler has to be so careful. It is the closest thing here to the eventfd pattern this concept describes."},
 "Deadlock, priority inversion and lock discipline": {
  "id": "qKy5GuBhYVs", "title": "Inter-Process Communication (IPC): Shared Memory vs Message Passing, Pipes",
  "channel": "CSUnboxed by Riman", "length": "8:13", "views": "8",
  "why": "A short OS lecture that frames IPC as a concurrency problem rather than an API tour, which is the right frame for deadlocks. Effectively a brand new channel with 8 views, so treat it as a summary and this page as the reference."},
 "Measuring IPC on the box you have": {
  "id": "1z-FNY3uCn0", "title": "TCP Socket vs Unix Domain Socket: Why localhost Is the Slow Way",
  "channel": "Awesome Linux", "length": "2:48", "views": "11",
  "why": "Three minutes on the latency difference between loopback TCP and a Unix socket, which is the comparison this concept asks you to measure yourself. A brand new channel with 11 views; the number it shows is the reason to run your own benchmark."},
}
