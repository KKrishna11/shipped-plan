# -*- coding: utf-8 -*-
"""Deep page: On-prem servers."""

from diagrams import chain, steps

PAGE = {
 "title": "On-Prem Servers",
 "standfirst": "On premises, you are the availability zone. Every redundancy that a cloud gives you for free is a purchase order, a rack unit and a person with a torch at three in the morning. This page is the physical layer: power, disks, backups, monitoring and the failure modes that only exist when you can touch the machine.",
 "what": {
  "plain": "On-premises means the servers, storage, network and cooling are yours, in a room you control. You buy the redundancy you want: two power supplies, two switches, a RAID array, a UPS, a second site. You also own every failure that follows from those choices, from a failed disk to a dead battery to a firmware bug that reboots a machine at night. The trade is control and, often, cost at steady scale, against the fact that nobody else is coming to fix it.",
  "picture": "A database server reboots at 03:12 and comes back in ninety seconds. Nothing in the application logs explains it. The answer is in the baseboard management controller: a log entry showing a power supply failure, and a second entry showing the other supply taking over, then a third showing the UPS battery depleted during a twelve second mains dip. Three pieces of hardware, each individually redundant, that together were not.",
  "aside": "The most useful habit on premises is that every failure leaves a log somewhere below the operating system: the BMC, the RAID controller, the switch, the UPS. Application logs will tell you the machine went away; only the hardware logs will tell you why, and they are the first thing to collect before anyone reboots it again.",
 },
 "why": {
  "problem": "Some workloads cannot leave: a compliance regime that requires the data in a named room, a factory floor where the latency to a cloud region is the product, a company whose steady load makes owned hardware cheaper over five years. In those cases somebody has to run the physical layer, and the difference between a person who can and a person who cannot is a handful of specific skills.",
  "before": "Before cloud, every engineer learned this by necessity: racking, cabling, RAID, backups. The change came when most companies moved the default to a provider, so on-prem knowledge became specialised, and the people who still run it are often the only ones who know how the room is wired.",
  "aside": "The interview value of this topic is credibility in a certain kind of room. Indian enterprises, banks, telecom and manufacturing still run substantial on-prem estates, and being able to talk about RAID levels, UPS runtime and restore tests marks you as someone who has actually been responsible for a machine.",
 },
 "concepts": [
  {"name": "You are the availability zone",
   "body": "In a cloud, an availability zone is somebody else's problem with a documented failure model. On premises, the failure domains are yours to define: a server, a rack, a room, a building, a power feed. Each one needs an answer, and the answer is either redundancy or an accepted risk written down. The exercise is to draw the boundaries and ask what happens if everything inside one boundary goes away at once, then to check that the answer is not the same for two boundaries that are supposed to be independent. Two servers on the same PDU are one server for the purpose of a PDU failure.",
   "code": r"""# the failure domains, and what each one costs to survive
# server        dual PSU, hot spare disk            a purchase
# rack          second rack in another row          a purchase and cabling
# room          second room, replication            a project
# building      second site, async replication      a bigger project
# power feed    second utility feed or generator    a facilities project

# and the check that finds the shared thing nobody listed
# both "redundant" servers on the same PDU, or the same switch, or the same UPS""",
   "lang": "bash"},
  {"name": "Power, cooling and the things that reboot at night",
   "body": "A server has two power supplies for a reason: one feed can fail and the machine keeps running. That only holds if the two supplies are on different PDUs, and the PDUs are on different feeds, and one of them is backed by a UPS with enough runtime to ride out the gap before the generator starts. The failures are mundane and specific: a UPS battery that has never been tested holds for four seconds instead of four minutes, a PDU at 80 percent capacity trips a breaker when a new server is added, and a room at 35 degrees throttles every CPU in it. Cooling is part of availability, because a hot room is a slow room before it is a dead room.",
   "code": r"""# what to check before believing the redundancy
# 1. both PSUs on different PDUs, and each PDU on a different feed
# 2. UPS load, runtime and last battery test date
# 3. rack inlet temperature, and the delta across the rack
# 4. breaker capacity per PDU against the connected load

ipmitool sdr type "Power Supply"        # per-supply status
ipmitool sdr type Temperature | head    # inlet and CPU temperatures
apcaccess status | grep -E 'LOADPCT|TIMELEFT|BCHARGE|LASTSELFTEST'""",
   "lang": "bash"},
  {"name": "RAID: what each level survives",
   "body": "RAID protects against a disk failure, not against anything else. RAID 1 mirrors, so it survives one disk per mirror and costs half the capacity. RAID 5 stripes with one parity disk, so it survives one disk and costs one disk of capacity, but a rebuild after a failure reads every other disk and can take hours, during which a second failure loses the array. RAID 6 survives two failures and costs two disks, which is why it is the default for large spinning arrays. RAID 10 mirrors then stripes, survives one per mirror, rebuilds fast, and costs half. None of them is a backup: a controller bug, a deleted table or ransomware passes straight through.",
   "code": r"""# the levels, stated as what they survive and what they cost
# RAID 1   survives 1 disk per mirror    50% capacity    fast rebuild
# RAID 5   survives 1 disk               1 disk lost     slow rebuild, risky on large disks
# RAID 6   survives 2 disks              2 disks lost    slow rebuild, safer
# RAID 10  survives 1 disk per mirror    50% capacity    fastest rebuild

# and the two numbers that predict a rebuild going wrong
smartctl -a /dev/sda | grep -E 'Reallocated_Sector|Power_On_Hours|Media_Wearout'
# a disk with reallocated sectors is a disk that will fail during the rebuild of its neighbour""",
   "lang": "bash"},
  {"name": "Backups: 3-2-1 and the restore you have actually run",
   "body": "A backup that has never been restored is a hope. The rule that survives contact with reality is three copies, on two kinds of media, with one off site, and the number that matters is the restore time, not the backup time. On premises the specific risks are a backup job that has been failing silently for months, a tape library nobody has the software to read, and ransomware that encrypts the mounted backup volume along with the data. The test is a restore into a clean environment, timed, with a date in the calendar, and a person who owns the result.",
   "code": r"""# what a backup plan has to answer, in writing
# RPO: how much data may be lost        -> backup frequency
# RTO: how long a restore may take      -> restore test, timed
# 3-2-1: three copies, two media, one off site
# immutability: can the backup be deleted by the same credentials that encrypt the data?

# the check that catches a silently failing job
restic snapshots --last 5     # and the age of the newest one
# plus: a monthly restore into a scratch host, with the elapsed time recorded""",
   "lang": "bash"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Hardware that lies, and the logs below the OS",
   "body": "Disks and memory fail in ways the operating system does not report as errors. A disk with reallocated sectors keeps serving reads while its internal spare pool shrinks, and a DIMM with a correctable error rate keeps working until it does not. The layer that knows is below the OS: SMART on the disk, the RAID controller's event log, the baseboard management controller's sensor readings and the memory controller's error counters. On premises the discipline is to read those on a schedule, because they are the only warning before a failure that the application will experience as a sudden outage.",
   "code": r"""# the four sources that matter, and what each tells you
smartctl -a /dev/sda | grep -E 'Reallocated|Pending|Uncorrectable'
megacli -PDList -aALL | grep -E 'Firmware state|Media Error'
ipmitool sel list | tail -20              # BMC system event log, the reboot history
edac-util -v                              # correctable and uncorrectable ECC counts

# and the habit: a weekly report, because a trend is the warning and a single value is not""",
   "lang": "bash"},
  {"name": "Network on premises: switches, VLANs and the single uplink",
   "body": "The network in a server room is a handful of switches, and the failure that takes everything down is almost always a single one of them: one switch carrying both the storage and the application traffic, one uplink to the core, one transceiver. Redundancy means two switches, two NICs per host, and a bonding mode that actually fails over, which is worth testing because some modes need switch support and silently do nothing without it. VLANs separate traffic that should not share a broadcast domain, and they are also a security boundary only if the routing between them is controlled, which is a firewall rule and not a VLAN tag.",
   "code": r"""# the check that the bond is real
cat /proc/net/bonding/bond0 | grep -E 'Bonding Mode|MII Status|Slave Interface'
# Bonding Mode: IEEE 802.3ad      <- requires LACP on the switch, and fails over only with it

# and the switch side
show etherchannel summary        # are both links actually in the bundle
show interfaces status | grep -c connected""",
   "lang": "bash"},
 {"name": "Monitoring a machine you can touch",
   "body": "Cloud monitoring watches an API. On-premises monitoring watches hardware, and the signals are different: fan speeds, inlet temperature, PSU status, disk predictive failure, RAID state, UPS load and battery, and the BMC's own event log. The most valuable one is the reboot history, because a machine that reboots on its own is either losing power or has a firmware or memory fault, and the application sees only the outage. Everything here is available out of band through the BMC even when the OS is down, which is exactly when you need it.",
   "code": r"""# the out of band path, which works when the OS does not
ipmitool -I lanplus -H bmc-01 -U admin chassis status
ipmitool -I lanplus -H bmc-01 -U admin sel list | grep -i 'power supply'
ipmitool -I lanplus -H bmc-01 -U admin power status

# and the alert that would have caught the 3am reboot
# BMC SEL entry count change, or a chassis power event, page immediately""",
   "lang": "bash"},
 {"name": "Compliance, physical access and the audit trail",
   "body": "On premises usually exists because of a rule: data must stay in a named jurisdiction, in a room with a defined access list, with a log of who entered. That turns physical access into an engineering concern, because an audit will ask who could have touched the machine, and the answer has to be a list and a log rather than a shrug. The practical work is a badge list reviewed on a schedule, a camera and a door log that are retained for the period the rule requires, and a media destruction process for disks that leave the building, because a failed disk in a bin is a data breach with extra steps.",
   "code": r"""# what an auditor will ask for, so keep it where you can produce it
# 1. the access list, with dates added and removed
# 2. the door log for the period, exported and retained
# 3. the disk destruction record: serial, date, method, witness
# 4. the change log for anything done in the room

# and the failure that is easiest to prevent: a failed disk stored in a drawer for a year""",
   "lang": "bash"},
])

PAGE["worked"] = [
 {"title": "The machine that rebooted at 3am",
  "problem": "A database server reboots on its own every few weeks, always between 02:00 and 04:00. It comes back in under two minutes and the application barely notices, so it is treated as noise for three months. Then it reboots twice in one night and the replica promotion takes eleven minutes.",
  "steps": [
   {"text": "Read the out of band log, which survives the reboot and holds the actual cause.",
    "code": r"""ipmitool -I lanplus -H bmc-db-01 -U admin sel list | tail -20
# 03:12:04 Power Supply AC lost (PS2)
# 03:12:04 Power Supply AC restored (PS2)
# 03:12:16 Power Unit Power off/down""",
    "lang": "bash"},
   {"text": "Check the UPS, because the second supply surviving should have prevented the shutdown.",
    "code": r"""apcaccess status | grep -E 'STATUS|BCHARGE|TIMELEFT|LASTSELFTEST|NUMTRANSFERS'
# BCHARGE 41%  TIMELEFT 4.2 min  LASTSELFTEST 2024-11-02   <- two years ago""",
    "lang": "bash"},
   {"text": "Establish the sequence: mains dip, one PSU lost, UPS battery unable to carry the load, both supplies down.",
    "code": r"""# both PSUs were on the same PDU after a rack move, so one feed loss took both
# and the UPS battery had degraded to 41% capacity with a four minute runtime""",
    "lang": "bash"},
   {"text": "Fix the physical layout and the maintenance that was never scheduled.",
    "code": r"""# PSU1 -> PDU-A (feed 1), PSU2 -> PDU-B (feed 2, on UPS)
# quarterly UPS self test, annual battery replacement, and a runtime alarm below 10 minutes""",
    "lang": "bash"},
   {"text": "Verify with a scheduled mains test on one feed.",
    "code": r"""# pull feed 1 during a maintenance window: no reboot, both supplies logged a transfer
# and the UPS runtime alarm fires at the configured threshold""",
    "lang": "bash"}],
  "final": "Two power supplies on the same PDU were one supply, and a UPS that had never been tested could not carry the load. Separating the feeds, testing the battery and alarming on runtime removed the reboots, and the same failure now costs a logged transfer."},
 {"title": "The rebuild that finished the array off",
  "problem": "A RAID 5 array of eight 4TB disks loses one disk. The rebuild starts, and four hours in a second disk fails. The array is lost, and the restore takes fourteen hours because the backup was on a slow NAS.",
  "steps": [
   {"text": "Read the controller log, which recorded the disk's condition before the failure.",
    "code": r"""megacli -PDList -aALL | grep -E 'Slot|Media Error|Other Error|Predictive'
# slot 5: Media Error Count 214, Predictive Failure Yes    <- known for weeks""",
    "lang": "bash"},
   {"text": "Confirm the rebuild window, because a RAID 5 rebuild of 4TB disks reads every other disk for hours.",
    "code": r"""# rebuild rate 30%, 4TB disks: about 6 hours
# during which the array is one failure from total loss, and the disks are being read at full speed""",
    "lang": "bash"},
   {"text": "Check whether a hot spare existed, because without one the window starts immediately.",
    "code": r"""megacli -PDList -aALL | grep -c 'Hot Spare'    # 0""",
    "lang": "bash"},
   {"text": "Move to RAID 6 with a hot spare, and set the predictive failure alarm that was ignored.",
    "code": r"""# RAID 6 survives two failures, which covers a rebuild plus one
# hot spare starts the rebuild without waiting for a human
# and the alarm: any predictive failure or media error growth pages the on-call""",
    "lang": "bash"},
   {"text": "Verify by failing a disk deliberately and watching the rebuild start on its own.",
    "code": r"""# pull a disk in a maintenance window: rebuild starts within 60s on the hot spare
# and the array stays redundant throughout""",
    "lang": "bash"}],
  "final": "A disk that had been reporting media errors for weeks failed during the rebuild of its neighbour, and RAID 5 could not survive the second failure. RAID 6 plus a hot spare plus a predictive failure alarm makes the same event a routine replacement."},
 {"title": "The backup that had never been restored",
  "problem": "A file server is encrypted by ransomware on a Friday night. The team goes to the backups, finds three months of nightly jobs marked successful, and discovers on Sunday that the restore fails: the backup volume was mounted and encrypted too, and the catalog is on the same host.",
  "steps": [
   {"text": "Establish what actually exists, rather than what the job history says.",
    "code": r"""restic snapshots --last 3      # or: ls -l on the backup target from a clean host
# the newest snapshot is from Friday 22:00, and it is on the encrypted volume""",
    "lang": "bash"},
   {"text": "Check whether the backup is reachable with the credentials that were compromised.",
    "code": r"""# the backup target was mounted read-write on the file server
# so the same account that encrypted the data could delete the backups""",
    "lang": "bash"},
   {"text": "Find the off-site copy, which is the part of 3-2-1 that was never implemented.",
    "code": r"""# two copies, one medium, zero off site: the rule that was skipped was the one that mattered""",
    "lang": "bash"},
   {"text": "Rebuild the plan: immutable off-site storage, separate credentials, and a scheduled restore test.",
    "code": r"""# object storage with versioning and an object lock, written by a credential the file server does not have
# and a monthly restore of a random directory into a scratch host, timed, with the result recorded""",
    "lang": "bash"},
   {"text": "Verify the restore path end to end, timed, and repeat it monthly.",
    "code": r"""# restore of 240GB: 38 minutes, verified against a checksum list
# and the test is a calendar entry with a named owner, not a good intention""",
    "lang": "bash"}],
  "final": "The backups existed and were useless: on the same host, mounted writable, with no off-site copy. Immutable off-site storage with separate credentials plus a monthly timed restore turned a hope into a number."},
 {"title": "The switch that took the floor down",
  "problem": "One rack's servers lose network for eleven minutes during a working day. Both switches show green, the hosts show link up, and the application sees timeouts to the storage array. The switch logs are clean.",
  "steps": [
   {"text": "Read the topology rather than the logs, because a clean log with an outage means a path problem.",
    "code": r"""# storage traffic and application traffic share switch B
# switch A carries only application traffic, so a failure on B takes storage down for everyone""",
    "lang": "bash"},
   {"text": "Check the bond, because a bond that needs LACP and does not have it fails over silently.",
    "code": r"""cat /proc/net/bonding/bond0 | grep -E 'Bonding Mode|MII Status|Slave Interface'
# Bonding Mode: IEEE 802.3ad, MII Status: up, one slave down
# the switch port-channel had only one member, so the bond had nowhere to fail over to""",
    "lang": "bash"},
   {"text": "Confirm the single point: the storage array had one controller port per fabric.",
    "code": r"""# multipath -ll shows one active path and no standby, so a switch loss is an outage""",
    "lang": "bash"},
   {"text": "Fix both: a second path from the array, and a port-channel that actually contains both links.",
    "code": r"""# multipath -ll: two paths, one active and one standby, on different switches
# and the switch: both member ports in the channel group, verified with show etherchannel summary""",
    "lang": "bash"},
   {"text": "Verify by disabling one switch port in a maintenance window.",
    "code": r"""# before: 11 minutes of storage timeouts
# after:  no impact, path failover logged in 400ms, and the bond reports both slaves up""",
    "lang": "bash"}],
  "final": "A storage array with one path per fabric and a bond with one working member made a single switch a single point of failure. A second path and a correct port-channel turned the same event into a 400 millisecond failover."},
]

PAGE["mistakes"] = [
 {"title": "Redundant hardware on a shared feed",
  "wrong": "Two power supplies, two servers, two of everything, all plugged into the same PDU because it is the nearest one.",
  "right": "Trace each redundancy claim to a separate failure domain: different PDU, different feed, different switch, and test it by pulling one.",
  "why": "Two supplies on one PDU are one supply, and the failure takes both at once, which is the opposite of what the purchase was for. You catch it by drawing the power path from each supply to the utility feed, and by pulling a feed in a maintenance window."},
 {"title": "Treating RAID as a backup",
  "wrong": "The array is redundant, so the data is safe, and there is no separate backup.",
  "right": "RAID survives a disk failure and nothing else: a deletion, a controller bug or ransomware passes straight through, so a separate, immutable, off-site copy is required.",
  "why": "Every RAID level replicates the mistake as faithfully as it replicates the data, and the recovery it offers is for exactly one failure mode. You catch it by asking what happens if a table is dropped, and by whether a restore has ever been run."},
 {"title": "A backup nobody has restored",
  "wrong": "The job reports success every night, so the backup is assumed to work, and the restore path has never been exercised.",
  "right": "A monthly restore into a clean host, timed, with the elapsed time and the verification recorded and owned by a person.",
  "why": "A backup can succeed and still be useless: on the same host, mounted writable, missing the catalog, or unreadable by the current software. You catch it only by restoring, and the number you get is your real RTO rather than your hoped-for one."},
 {"title": "Ignoring predictive hardware failures",
  "wrong": "The disk is still serving reads, so the media error count and the predictive failure flag are noise.",
  "right": "Any predictive failure or growing media error count pages the on-call, because the warning exists precisely to be acted on before a rebuild.",
  "why": "A failing disk that fails during a neighbour's rebuild turns a routine replacement into a lost array, which is the classic on-prem outage. You catch it with a weekly SMART and controller report, read as a trend rather than a single value."},
 {"title": "Assuming a bond fails over because it is configured",
  "wrong": "Two NICs in a bond, so a switch port failure is survivable.",
  "right": "Verify the bonding mode against the switch configuration, and disable a port in a maintenance window to see the failover actually happen.",
  "why": "802.3ad needs a matching port-channel on the switch, and with one member the bond has nothing to fail over to, which is invisible until the day it matters. You catch it by reading the bond and the switch together, and by testing the failure rather than trusting the diagram."},
]

PAGE["interview"] = [
 {"q": "What does on-premises change about availability?",
  "a": "You define the failure domains instead of inheriting them. A server, a rack, a room, a building and a power feed are all yours to make redundant or to accept, and each one is a purchase rather than a configuration. The discipline is drawing the boundaries and checking that two things you call independent do not share a PDU, a switch or a UPS."},
 {"q": "What do the RAID levels actually survive?",
  "a": "RAID 1 and 10 survive one disk per mirror and cost half the capacity. RAID 5 survives one disk with one disk of parity, and its rebuild reads every other disk for hours, which is when a second failure loses the array. RAID 6 survives two failures and is the sensible default for large spinning disks. None of them survives a deletion, a controller bug or ransomware."},
 {"q": "What is 3-2-1 and why does the off-site copy matter most?",
  "a": "Three copies, on two kinds of media, with one off site. The off-site copy is the one that survives the failures the others do not: fire, flood, theft, and ransomware that encrypts everything reachable from the compromised host. Immutability matters as much as location, because a backup the compromised credentials can delete is not a backup."},
 {"q": "How do you know a machine rebooted, and why?",
  "a": "From the baseboard management controller's system event log, which survives the reboot and records power events, thermal events and hardware faults. The OS logs only show the boot. That log is the first thing to collect, and the reason not to reboot a machine before reading it is that the reboot may be the only evidence of the cause."},
 {"q": "What would you check on a UPS you inherited?",
  "a": "Load percentage, estimated runtime, battery charge, the date of the last self test, and the transfer count. A battery that has never been tested typically holds a fraction of its rated runtime, and a UPS at 80 percent load with a degraded battery provides seconds rather than minutes. Quarterly self tests and an alarm on runtime below the generator start time."},
 {"q": "Why does a RAID rebuild put the array at risk?",
  "a": "Because it reads every remaining disk at full speed for hours, which is the highest sustained load the array will ever see, and disks from the same batch tend to fail close together. During that window there is no redundancy, so a second failure loses everything. RAID 6 and a hot spare are the mitigations, plus acting on predictive failure warnings before the rebuild starts."},
 {"q": "How do you monitor hardware you can touch?",
  "a": "Out of band, through the BMC, because it works when the OS does not: power supply status, temperatures, fan speeds, and the system event log. In band, with SMART for disks, the RAID controller's event log, and ECC counters for memory. The valuable alert is a change rather than a threshold, because a predictive failure warning is only useful before the failure."},
 {"q": "What is the network single point of failure in most server rooms?",
  "a": "One switch carrying both storage and application traffic, or a bond that is configured but not actually redundant because the switch port-channel has one member. The check is to read the bond and the switch configuration together, then disable a port in a maintenance window and watch the failover rather than assuming it."},
 {"q": "What does compliance require physically?",
  "a": "A defined access list with dates, a retained door log, a record of who did what in the room, and a documented destruction process for media that leaves. The audit question is who could have touched this machine and can you prove it, so the badge list and the door log are engineering artifacts rather than facilities paperwork."},
 {"q": "When would you recommend on-premises over cloud?",
  "a": "When a rule requires the data in a named place, when steady load over several years is cheaper owned than rented, or when latency to a region is the product, as on a factory floor. The honest answer also includes the cost people forget: somebody has to be on call for hardware, and that somebody needs a spare disk, a spare PSU and the authority to spend money at three in the morning."},
]

PAGE["practice"] = [
 {"task": "Draw the failure domains for a machine you are responsible for: power path from each PSU to the feed, network path from each NIC to the switch, and the storage path from each controller. Mark every place where two supposedly independent paths meet.",
  "good": "You found at least one shared component, usually a PDU or a switch, and you can say what a failure of it would cost. The drawing is short enough that someone else could check it in five minutes."},
 {"task": "Run a restore of a real backup into a clean host, timed, and record what broke.",
  "good": "You have an actual RTO in minutes rather than a hope, and you found at least one thing that did not work: a missing credential, an old client version, a catalog on the wrong host. The test is now a calendar entry with a name against it."},
 {"task": "Test one redundancy claim by pulling it: a power feed, a switch port, or a disk. Do it in a maintenance window with a rollback.",
  "good": "The system survived the way the diagram said it would, or you found that it did not, which is the more valuable result. Either way you now know the failover time rather than assuming it."},
]

PAGE["next"] = [
 ["Ubuntu Server documentation: storage, networking and monitoring", "https://documentation.ubuntu.com/server/"],
 ["smartmontools: reading SMART attributes", "https://www.smartmontools.org/"],
 ["Backblaze drive stats: real failure rates by model", "https://www.backblaze.com/cloud-storage/resources/hard-drive-test-data"],
 ["NIST SP 800-34: contingency planning and restore testing", "https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final"],
]

COMPANY = [
 {"title": "A bank branch estate that standardised its server rooms",
  "context": "A bank running 40 branch server rooms, each with a small rack, a UPS and two servers, supporting a local application and a cache. Reboots and outages were frequent and always local, and the central team could not see any of it. The work was a standard build per room, out of band access, and a monitoring feed into one place.",
  "flow": [
   {"step": "Inventory what is actually in each room, because the builds had drifted for years.",
    "code": r"""# 40 rooms, 6 distinct server models, 3 UPS models, no consistent naming
# 11 rooms had both PSUs on the same PDU"""},
   {"step": "Write one standard build: two PSUs on separate feeds, a UPS with a tested battery, out of band access, and a labelled rack.",
    "code": r"""# PSU1 -> PDU-A (mains), PSU2 -> PDU-B (UPS), BMC on the management VLAN"""},
   {"step": "Get the BMC and the UPS onto a monitoring feed, so the room reports for itself.",
    "code": r"""# per room: power events, inlet temperature, UPS load and runtime, disk predictive failures"""},
   {"step": "Make the alerting physical: a room with a power event pages the local engineer, not the central team.",
    "code": r"""# and a monthly report of rooms with degraded redundancy, owned by the regional lead"""},
   {"step": "Verify with a power feed test in three rooms, then roll out.",
    "code": r"""# before: 3.1 outages per room per year, mean time to identify 4 hours
# after:  0.4 per room, mean time to identify 12 minutes"""},
  ],
  "failures": [
   {"what": "Both power supplies in 11 rooms were on the same PDU.",
    "why": "A single PDU failure took the room down, and because the UPS was on the same PDU it provided no protection at all.",
    "fix": "The standard build separates the supplies onto two feeds, with the UPS on the second, and a monthly report flags any room where both supplies report the same input."},
   {"what": "No room had out of band access, so every diagnosis needed someone on site.",
    "why": "A machine that would not boot could only be examined by driving to a branch, which is why mean time to identify was four hours.",
    "fix": "BMC on a management VLAN with a documented credential process, so the hardware log is readable from anywhere."},
   {"what": "UPS batteries had never been tested or replaced.",
    "why": "Runtime in a three year old battery was minutes rather than the thirty the room was designed for, so a mains dip outlasted it.",
    "fix": "A quarterly self test and an annual replacement cycle, with runtime below a threshold as an alert rather than a note."},
  ],
  "question": "Why not move the branch applications to a central datacentre? Because the local application needs to work when the branch link is down, which is a business requirement and not an infrastructure preference. Standardising the room is what makes 40 of them supportable."},
 {"title": "A manufacturer that learned to test its restores",
  "context": "A manufacturing company running its MES and historian on premises for latency and compliance reasons, with nightly backups to a NAS in the same room. A ransomware incident encrypted the servers and the NAS together, and the recovery took nine days because the only remaining copies were monthly tapes nobody had read since the software was upgraded.",
  "flow": [
   {"step": "Establish what was actually recoverable, not what the backup policy claimed.",
    "code": r"""# nightly to NAS (encrypted with the servers), monthly to tape (catalog lost in a server rebuild)
# recoverable: the last monthly tape, 27 days old, with an unreadable catalog"""},
   {"step": "Rebuild the backup design around the rule that was missing: one copy the production credentials cannot touch.",
    "code": r"""# immutable object storage in a second site, written by a separate account, object lock for 35 days"""},
   {"step": "Make the restore a scheduled operation with an owner and a timer.",
    "code": r"""# monthly: restore a random database into a scratch host, verify checksums, record minutes
# the target is RTO 4 hours, and the first measured restore was 6h40m"""},
   {"step": "Close the gap the first test found, which is always a dependency nobody listed.",
    "code": r"""# the restore needed a licence server that was also encrypted
# so the licence service is now part of the restore runbook and the test"""},
   {"step": "Verify with a full exercise twice a year, including the applications and the licence path.",
    "code": r"""# after: 3h55m to a working MES with data 15 minutes old, verified by the plant team"""},
  ],
  "failures": [
   {"what": "The backup target was mounted writable from the servers being backed up.",
    "why": "The same compromise that encrypted production encrypted the backups, so the incident removed both copies at once.",
    "fix": "Immutable object storage in a second site, written by a separate account with no delete permission, and object lock for 35 days."},
   {"what": "The tape catalog was lost with a server rebuild and nobody noticed for months.",
    "why": "The monthly jobs reported success because the writes worked, and the catalog is what makes a tape readable, so the backups were technically present and practically useless.",
    "fix": "A restore test every month, because a restore is the only check that exercises the catalog rather than the write path."},
   {"what": "The restore runbook omitted the licence server.",
    "why": "The applications restored correctly and would not start, which added five hours to an exercise that was supposed to prove a four hour RTO.",
    "fix": "The runbook and the test now include every dependency, and the plant team signs off that the system works rather than that the files exist."},
  ],
  "question": "Why keep it on premises after this? Because the historian writes at a rate and a latency the plant needs locally, and the compliance regime names the site. The incident changed the backup design and the testing discipline, not the location."},
]

PROJECTS = [
 {"title": "Draw and check the failure domains",
  "brief": "For one machine or one rack, trace every redundancy claim to a separate failure domain: power from each PSU to the feed, network from each NIC to the switch, storage from each controller to the array. Mark every place two paths meet.",
  "time": "An afternoon",
  "stack": "A diagram tool, access to the room, and the BMC and switch CLI",
  "steps": [
   {"text": "List every component with a redundancy claim and the thing it claims independence from.",
    "code": r"""# PSU1 -> PDU-A -> feed 1 ; PSU2 -> PDU-B -> UPS -> feed 1   <- not independent"""},
   {"text": "Read the device state to confirm the drawing rather than the intention.",
    "code": r"""ipmitool sdr type 'Power Supply'
cat /proc/net/bonding/bond0"""},
   {"text": "Mark every shared component, and rank by what its loss would cost.",
    "code": r"""# shared: PDU-A carries both the server and the storage shelf"""},
   {"text": "Fix the cheapest shared component, or write down the accepted risk with a name against it.",
    "code": r"""# accepted: one core switch, because the second is a capital request for next quarter"""},
  ],
  "done": ["A drawing that a colleague could check in five minutes",
           "Every shared component named, with the cost of its loss",
           "At least one claim that turned out to be false, fixed or accepted in writing",
           "The device output that confirms the drawing matches reality"],
  "learn": "Redundancy is a property of paths, not of parts, and the shared component is usually the one nobody drew."},
 {"title": "Restore a backup and time it",
  "brief": "Take a real backup of a real system and restore it into a clean host, timed, including every dependency the application needs to start. Record what broke.",
  "time": "An evening",
  "stack": "Whatever you back up with, plus a scratch host with nothing on it",
  "steps": [
   {"text": "Restore the data into a clean host, not the original.",
    "code": r"""restic restore latest --target /srv/restore"""},
   {"text": "Start the application and record every failure.",
    "code": r"""# missing credential, wrong version, licence server, DNS entry, certificate"""},
   {"text": "Time from the decision to a working system, not to files on disk.",
    "code": r"""# 2h10m to files, 3h40m to a working service: the second number is the RTO"""},
   {"text": "Write the runbook from what you actually did, and schedule the repeat.",
    "code": r"""# monthly, with a named owner, and the elapsed time recorded in the same table"""},
  ],
  "done": ["A measured restore time to a working system",
           "A list of dependencies nobody had written down",
           "A runbook derived from the real restore rather than from memory",
           "A calendar entry with an owner for the next one"],
  "learn": "A restore is the only test of a backup, and the number it produces is the only RTO you can defend."},
 {"title": "Test one redundancy claim by breaking it",
  "brief": "Pick a claim from your diagram, break it in a maintenance window with a rollback ready, and measure what the user sees and how long the failover took.",
  "time": "An evening",
  "stack": "Access to the hardware or its management, and a monitoring dashboard",
  "steps": [
   {"text": "Write the hypothesis and the rollback before touching anything.",
    "code": r"""# hypothesis: pulling feed 1 causes no reboot; rollback: restore feed 1 and confirm both PSUs"""},
   {"text": "Break it and watch the devices, not just the application.",
    "code": r"""ipmitool sel list | tail -5    # both supplies should log a transfer"""},
   {"text": "Measure the user-visible impact and the failover time.",
    "code": r"""# 0 errors, 400ms path failover, one logged transfer per supply"""},
   {"text": "Record the result against the claim, and either fix the gap or accept it.",
    "code": r"""# claim confirmed / claim false: bond had one member, now fixed"""},
  ],
  "done": ["One claim tested rather than assumed, with a rollback that was ready",
           "The failover time measured from the user's side",
           "The device logs that show what actually happened",
           "A corrected diagram, or a written accepted risk"],
  "learn": "A redundancy claim is a hypothesis until it is broken once, and the maintenance window is cheaper than the incident."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical",
]

DIAGRAMS = {"concept": {
 "You are the availability zone": {
  "svg": chain([
   {"t": "Server", "s": "one machine with two power supplies", "f": "fails here: two supplies on one PDU is one supply"},
   {"t": "Rack", "s": "several servers sharing power and network", "f": "fails here: a rack with one PDU loses everything in it"},
   {"t": "Room", "s": "racks, cooling and a single door", "f": "fails here: cooling failure takes the room before the servers fail"},
   {"t": "Building", "s": "power feed, generator, network entry", "f": "fails here: one utility feed is one failure domain for the whole site"},
   {"t": "Site", "s": "a second location with replication", "f": "fails here: async replication means minutes of data loss, not zero"},
   {"t": "Accepted risk", "s": "the failures you decided not to survive", "f": "fails here: an unwritten acceptance is a surprise during an audit or an outage"},
  ]),
  "caption": "The failure domains on premises, and what each one costs to survive.",
  "steps": steps(
   ("Server", "has redundant parts inside one chassis", "two power supplies, and mirrored disks", "two supplies plugged into the same PDU provide no protection, and the purchase looks like redundancy on the invoice"),
   ("Rack", "shares power distribution and network access", "PDUs, a top of rack switch, and cooling airflow", "one PDU or one switch carries every machine in the rack, so the rack is a single point of failure that the server-level redundancy cannot cover"),
   ("Room", "holds the racks, the cooling and the access control", "cooling capacity, and a door log", "a cooling failure raises inlet temperature and throttles every machine before it stops them, which presents as a performance incident rather than a hardware one"),
   ("Building", "provides the utility feed and the network entry", "mains power, and a fibre or leased line", "one feed and one entry point are the failure domains that generators and second carriers exist for, and both are facilities projects rather than IT ones"),
   ("Site", "is the domain a second location addresses", "replication, and a failover procedure", "asynchronous replication means a site loss costs the last few seconds of data, and the number is a decision that has to be written down"),
   ("Accepted risk", "is the failure you chose not to survive", "a sentence with a name and a date", "an unwritten acceptance becomes an argument during an incident, and the person who accepted it is usually not in the room"),
  ),
 },
 "RAID: what each level survives": {
  "svg": chain([
   {"t": "Disks", "s": "several drives in one array", "f": "fails here: disks from one batch tend to fail close together"},
   {"t": "Mirror or parity", "s": "redundancy is computed and stored", "f": "fails here: parity rebuilds are slow and the array is unprotected during one"},
   {"t": "One disk fails", "s": "the array keeps serving, degraded", "f": "fails here: degraded performance is the first symptom, and it is often ignored"},
   {"t": "Rebuild", "s": "every remaining disk is read at full speed", "f": "fails here: hours of maximum load is when the second failure happens"},
   {"t": "Second failure", "s": "the array is lost if there is no second redundancy", "f": "fails here: RAID 5 cannot survive this, and RAID 6 can"},
   {"t": "Restore", "s": "the data comes from a backup", "f": "fails here: the restore is where a missing or untested backup becomes an outage measured in days"},
  ]),
  "caption": "The path from one failed disk to a lost array, and the two points that decide it.",
  "steps": steps(
   ("Disks", "provide the raw capacity and the redundancy", "drives, and their individual health counters", "disks bought in the same batch wear at the same rate, so the second failure often arrives during the repair of the first"),
   ("Mirror or parity", "stores enough redundancy to survive a failure", "a copy, or parity computed across the stripe", "the level decides how many failures are survivable, and RAID 5 survives exactly one while its rebuild is running"),
   ("One disk fails", "leaves the array serving in a degraded state", "reads and writes, with no redundancy left", "performance drops and the array is one failure from loss, which is a state to fix rather than to observe"),
   ("Rebuild", "reconstructs the missing data onto a replacement", "reads from every other disk, at full speed, for hours", "this is the highest sustained load the array will ever see, and it is when a marginal disk fails"),
   ("Second failure", "takes the array if there is no second redundancy", "nothing, which is the problem", "RAID 6 and a hot spare are the mitigations, and a hot spare removes the hours spent waiting for a human to insert a disk"),
   ("Restore", "recovers the data from a backup", "the backup copy, and the time to write it back", "the restore is where an untested backup turns a disk failure into a multi-day outage, which is why the restore time is the number to know"),
  ),
 },
}}

VIDEOS = {
 "You are the availability zone": {
  "id": "-zwnwdOtt0o", "title": "Inside a Data Center Rack | Servers, Switches, Power & Cabling Explained",
  "channel": "NexLayer Tech", "length": "11:01", "views": "14.3K",
  "why": "Eleven minutes inside a real rack, showing the power feeds, the switches and the cabling that the failure domains are made of. It makes the diagram concrete, which is what you need before drawing your own."},
 "Power, cooling and the things that reboot at night": {
  "id": "o7egpgd1LLI", "title": "How Data Center Power Works | UPS, Generators, PDU & Redundancy",
  "channel": "NexLayer Tech", "length": "13:03", "views": "8.4K",
  "why": "Thirteen minutes on the power path from utility to PDU, including where the UPS and the generator sit and what each one actually covers. That path is what decides whether two power supplies are really two."},
 "RAID: what each level survives": {
  "id": "U-OCdTeZLac", "title": "What is RAID 0, 1, 5, & 10?",
  "channel": "PowerCert Animated Videos", "length": "5:04", "views": "3.2M",
  "why": "Five animated minutes on what each level survives and what it costs in capacity, which is the table this concept asks you to memorise. It stops before the rebuild risk, so read this page for that."},
 "Backups: 3-2-1 and the restore you have actually run": {
  "id": "rFO6NyLIP7M", "title": "Data Backup: The 3-2-1 Rule",
  "channel": "ExplainingComputers", "length": "6:15", "views": "162.1K",
  "why": "Six minutes on the rule and why each part of it exists, with the off-site copy treated as the point rather than an extra. It does not cover restore testing, which is the part this page insists on."},
 "Hardware that lies, and the logs below the OS": {
  "id": "qWAsXQvJVkU", "title": "What is BMC - Baseboard Management Controller",
  "channel": "Professor Linux", "length": "8:26", "views": "19.1K",
  "why": "Eight minutes on the controller that keeps working when the operating system does not, which is where the hardware logs live. It is the access path you need before you can read a predictive failure or a power event."},
 "Network on premises: switches, VLANs and the single uplink": {
  "id": "mJZesME40vk", "title": "IPMI, iDRAC and iLO Explained: Complete Bare Metal Server Management",
  "channel": "SysTelligence", "length": "7:14", "views": "941",
  "why": "Seven minutes on the management interfaces of bare metal servers, which is the out of band network you will build first. It does not cover switching or VLANs, so the network half of this concept comes from the page."},
 "Monitoring a machine you can touch": {
  "id": "vZkA0z9JRgw", "title": "Data Center Cooling - how are data centres cooled, cold aisle containment",
  "channel": "The Engineering Mindset", "length": "10:24", "views": "532.7K",
  "why": "Ten minutes on cooling and airflow, which is the environmental signal that shows up in inlet temperature before it shows up as a failure. Temperature is the hardware metric most often missing from a monitoring stack."},
 "Compliance, physical access and the audit trail": {
  "id": "FK2WCdK54rQ", "title": "In-band vs. Out-of-band Management",
  "channel": "Packet Pushers", "length": "1:04:05", "views": "1.7K",
  "why": "An hour on the two paths into a machine, which is the technical half of the access question an auditor asks. No video here covers physical access or media destruction, so treat this as the access model and the page as the policy."},
}
