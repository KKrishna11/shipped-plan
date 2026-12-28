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
C = []

C.append({
 "name": "You are the availability zone",
 "lang": "bash",
 "body": "On premises, every guarantee the cloud sells you as a service becomes a decision you make and a procedure you run. There is no managed failover, no automatic replacement of a dead host, no control plane that notices a disk has failed, and no other building to fail over to unless you built one. The first consequence is that redundancy has to be explicit at every layer: two power feeds from different sources, two switches with separate paths, storage that survives a disk, and at least two hosts if a single host dying is allowed to be an outage. The second is that the failure domains are physical: a rack shares a power strip and a top of rack switch, a room shares cooling, a building shares an internet entry, so the question is not whether you have redundancy but whether the redundant halves share anything. The third is that somebody has to be on site, or have a contract that puts someone there within an agreed time, because a disk swap is a pair of hands. Write down the failure domains, the recovery procedure for each, and the person who owns it, and treat that document as the real architecture. The mistake people make is copying a cloud design onto two servers in one rack and calling it highly available, when a single power strip takes both down.",
 "code": """# the inventory that makes failure domains visible, one row per host
# host      rack  pdu  switch  storage        role        owner
# db-1      R1    A    sw1     local raid10   postgres    data
# db-2      R2    B    sw2     local raid10   postgres    data
# app-1     R1    A    sw1     nfs-app        api         platform
# app-2     R2    B    sw2     nfs-app        api         platform

# what a host actually is, from the hardware up
sudo dmidecode -s system-manufacturer
sudo dmidecode -s system-product-name
sudo dmidecode -s system-serial-number
sudo lscpu | grep -E "Model name|Socket|Core|Thread"
free -h
lsblk -o NAME,SIZE,TYPE,MODEL,SERIAL

# the two things that decide whether a rack loss is survivable: power and network paths
ipmitool chassis power status
ip -br addr
ip route show default
sudo ethtool eth0 | grep -E "Speed|Duplex|Link detected"

# and the check nobody runs: is the second feed actually live
for psu in 1 2; do ipmitool sdr type "Power Supply" | sed -n "\${psu}p"; done""",
})

C.append({
 "name": "Power, cooling and the things that reboot at night",
 "lang": "bash",
 "body": "Power is the failure that takes everything at once, so it gets designed rather than hoped for. The minimum is a UPS that carries the load long enough to ride out a dip and shut down cleanly, a PDU with two feeds so each host has two power supplies on different circuits, and a generator if the outage can outlast the battery. The trap is that a UPS is only as good as its battery, and a battery that has never been tested is a battery that fails on the day, so the self test and the load test belong on a calendar. Cooling is the slower failure: a failed air conditioner does not stop a server, it raises the inlet temperature until the CPUs throttle and then the host shuts itself down to protect the hardware, so temperature is a monitored value with an alarm, not a comfort setting. Then the inrush problem, since everything restarting at once after an outage draws more current than the steady state, and a rack that trips the breaker on recovery is a known failure mode. Measure at the PDU, watch the inlet temperature per host, and test the transfer to battery deliberately rather than discovering it during a thunderstorm. The mistake people make is sizing the UPS for the current load and forgetting that it also has to carry the load while the generator starts, which is minutes rather than seconds.",
 "code": """# what the power path looks like, from the host and from the PDU
ipmitool sdr type "Power Supply" | head
ipmitool sensor | grep -Ei "PS[0-9]|Power" | head
sudo dmidecode -t 39 | grep -E "Name|Max Power|Status"

# the inlet temperature, which is what cooling actually controls
ipmitool sdr type Temperature | grep -Ei "inlet|ambient|exhaust"

# the UPS and the PDU, over SNMP, because the web UI is not a monitoring system
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$UPS_HOST" 1.3.6.1.2.1.33.1.2.4   # battery status
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$UPS_HOST" 1.3.6.1.2.1.33.1.3.3   # output load
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$PDU_HOST" 1.3.6.1.4.1.318.1.1.12.3.3  # current per outlet

# the test that proves the battery, run in a window with someone watching
sudo upsmon -c fsd          # simulated, on a test host only
upsc ups@localhost | grep -E "battery.charge|ups.load|battery.runtime"

# and the recovery problem: everything restarts at once, so stagger it
# BIOS: restore last power state, not "power on"
# boot order: network PXE first only where you mean it""",
})

C.append({
 "name": "RAID: what each level survives",
 "lang": "bash",
 "body": "RAID is about surviving a disk failure, and it is not a backup, which are two different promises. RAID 0 stripes with no redundancy and a single failure loses everything. RAID 1 mirrors, so it survives a disk. RAID 5 stripes with one parity disk, survives one disk and rebuilds slowly, and a large array can fail a second disk during the rebuild, which is why it is a poor choice for large drives. RAID 6 survives two, at the cost of more parity and slower writes. RAID 10 mirrors then stripes, survives one disk per mirror pair, rebuilds fast, and costs half the raw capacity, which is why databases live there. The operational facts matter as much as the level: a rebuild is a long window of degraded performance and elevated risk, a hot spare turns that window into an automatic event rather than one that waits for a person, and a battery backed write cache is what makes write performance acceptable until the battery fails and the policy silently changes. Then the silent corruption that no RAID level catches, which is why a filesystem scrub and checksums matter on top. The mistake people make is counting RAID as a backup, then discovering that a controller failure, a firmware bug or a fat finger deletes the array just as thoroughly as a dead disk.",
 "code": """# what the array is, and whether it is healthy right now
cat /proc/mdstat
sudo mdadm --detail /dev/md0 | grep -E "State|Active|Working|Failed|Rebuild"

# hardware RAID, depending on the controller
sudo storcli /c0 show
sudo storcli /c0/vall show
sudo megacli -LDInfo -Lall -aALL | grep -E "State|Virtual Drive"

# the disks themselves: SMART is the only warning you get before a failure
for disk in /dev/sd?; do
  echo "== $disk"
  sudo smartctl -H "$disk" | grep -E "result|PASSED|FAILED"
  sudo smartctl -A "$disk" | grep -Ei "Reallocated|Pending|Uncorrectable|Temperature"
done

# the filesystem layer: checksums and scrubs catch what RAID cannot
sudo zpool status -x
sudo zpool scrub tank
sudo btrfs scrub start -B /mnt/data
sudo mdadm --action=check /dev/md0      # a read check, not a repair

# a hot spare, so a failure rebuilds without waiting for a person
sudo mdadm /dev/md0 --add /dev/sde
# and the rebuild that follows is when a second failure is most likely
watch -n5 'cat /proc/mdstat'""",
})

C.append({
 "name": "Backups: 3-2-1 and the restore you have actually run",
 "lang": "bash",
 "body": "The rule is three copies, on two kinds of media, with one off site, and the part that matters is the restore, because a backup nobody has restored is a hypothesis. Start from the two numbers: the recovery point objective, which is how much data you can lose, and the recovery time objective, which is how long you can be down. Those decide the frequency and the medium, not the other way round. Then the properties that survive an incident: an offsite copy that a compromised credential cannot reach, immutability or object lock on the offsite copy so ransomware cannot encrypt it, and encryption with a key that is not on the machine being backed up. Test the restore on a schedule, into a clean environment, and record how long it took, because that number is the RTO you actually have rather than the one in the document. Then the details that bite during a restore: the database needs a consistent snapshot rather than a copy of files mid-write, the backup needs to include the configuration and the keys and the runbooks, and the retention policy has to keep enough history to cover the time it takes to notice a corruption. The mistake people make is checking that the backup job exited zero every night and never once restoring it, so the first restore is during the incident.",
 "code": """# 3-2-1 with an offsite copy that the source cannot delete
# local: fast restores. offsite: object storage with immutability. keys: separate.

# a database backup that is consistent rather than a copy of files mid-write
pg_dump --format=custom --compress=9 --file=/backups/shop-$(date +%F).dump shop
pg_dumpall --roles-only --file=/backups/roles-$(date +%F).sql

# encrypted, deduplicated, incremental, and pruned
export RESTIC_REPOSITORY="s3:https://s3.ap-south-1.amazonaws.com/acme-backups/shop"
export RESTIC_PASSWORD_FILE=/etc/restic/password
restic backup /var/lib/postgresql /etc /opt/app --tag nightly
restic forget --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
restic check --read-data-subset=5%

# the offsite copy is immutable, so a compromised host cannot delete the history
aws s3api put-object-lock-configuration \\
  --bucket acme-backups \\
  --object-lock-configuration '{"ObjectLockEnabled":"Enabled","Rule":{"DefaultRetention":{"Mode":"COMPLIANCE","Days":35}}}'

# the restore, into a clean host, timed, because the RTO is a measurement
time restic restore latest --target /restore/shop --include /var/lib/postgresql
pg_restore --clean --no-owner -d shop_restore /restore/shop/var/lib/postgresql/shop.dump

# and the record that proves it worked
echo "$(date -Iseconds) restore drill: $(du -sh /restore/shop | cut -f1) in $(cat /tmp/rto_seconds)s" \\
  >> /var/log/restore-drills.log""",
})

C.append({
 "name": "Hardware that lies, and the logs below the OS",
 "lang": "bash",
 "body": "A server can be wrong in ways the operating system never reports: a memory module that corrects errors until it cannot, a disk that reallocates sectors quietly, a CPU that throttles because a fan is failing, a power supply that drops under load. The evidence lives below the OS, in the baseboard management controller and in the device firmware logs, and the skill on premises is knowing where to look. ECC memory reports corrected and uncorrected errors through the kernel and through the BMC, and a rising corrected count is a replacement, not a curiosity. SMART attributes on a disk, especially reallocated sectors, pending sectors and the grown defect list, are the warning before the failure. The BMC's system event log records power events, thermal trips and hardware faults with timestamps that survive a reboot, which is the only place to find out why a host restarted at three in the morning. Firmware versions belong in the inventory, because a known bad firmware is a fleet wide risk and a silent one. Then the monitoring: the sensors from the BMC, the kernel messages, and the controller logs, collected on a schedule rather than during the incident. The mistake people make is diagnosing a random reboot from the application logs, when the BMC recorded a thermal shutdown an hour before the first error appeared.",
 "code": """# the BMC: the system event log survives a reboot and knows why the host went down
sudo ipmitool sel list | tail -40
sudo ipmitool sel elist | grep -Ei "critical|thermal|power|fault"
sudo ipmitool sdr type Temperature | grep -Ei "inlet|cpu|dimm"
sudo ipmitool sdr type Fan | head
sudo ipmitool chassis status

# memory: corrected errors are a warning, uncorrected ones are an incident
sudo dmesg -T | grep -Ei "edac|mce|corrected|uncorrected" | tail -20
sudo grep -c "" /sys/devices/system/edac/mc/mc*/ce_count 2>/dev/null
for f in /sys/devices/system/edac/mc/mc*/ce_count; do echo "$f: $(cat $f)"; done
for f in /sys/devices/system/edac/mc/mc*/ue_count; do echo "$f: $(cat $f)"; done

# disks: the attributes that predict a failure
for disk in /dev/sd?; do
  sudo smartctl -A "$disk" | awk -v d="$disk" '/Reallocated_Sector|Current_Pending|Offline_Uncorrectable|Grown/ {print d, $0}'
done

# firmware and BIOS, which belong in the inventory and on a review schedule
sudo dmidecode -t bios | grep -E "Vendor|Version|Release Date"
sudo storcli /c0 show | grep -Ei "Firmware|Version"

# the kernel's own record of a hardware fault
journalctl -k --since "1 day ago" | grep -Ei "hardware error|thermal|throttl|I/O error"
""",
})

C.append({
 "name": "Network on premises: switches, VLANs and the single cable",
 "lang": "bash",
 "body": "On premises the network is yours, which means the redundancy is a cabling and configuration decision rather than a checkbox. The single cable is the classic: two switches, two network cards, and both cards plugged into the same switch, so the redundancy exists in the host and not in the path. The fix is a bond or a team with one link on each switch, and the switches configured for it, with the mode chosen deliberately, because a balance mode that needs switch support will silently fall back to one link if the switch is not configured for it. VLANs separate traffic, and the important part is that the switch port configuration matches the host: a tagged VLAN on the host and an untagged port on the switch is a network that works for one host and not the next. Spanning tree protects against loops and also blocks a path, so a topology change takes seconds during which the network is unavailable, which is why the edge ports that face hosts get portfast or its equivalent. Then the out of band path, a management network and a serial console or a BMC, so a host that has lost its network can still be reached. The mistake people make is testing redundancy by unplugging a cable in a lab and never testing the failure of the switch itself, which is the failure the second path was for.",
 "code": """# what the host sees, and whether the bond is actually using both links
ip -br link show
cat /proc/net/bonding/bond0 | grep -E "Bonding Mode|MII Status|Slave Interface|Speed|Link Failure"
sudo ethtool eth0 | grep -E "Speed|Duplex|Link detected"
sudo ethtool -S eth0 | grep -Ei "error|drop|crc" | head

# the VLAN configuration has to match the switch port, tagged or untagged
ip -d link show eth0 | grep -i vlan
bridge vlan show

# the switch, over SNMP: port state, errors and the topology it believes in
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$SWITCH" 1.3.6.1.2.1.2.2.1.8 | grep -v "up(1)" | head
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$SWITCH" 1.3.6.1.2.1.2.2.1.14 | awk '$NF != 0'
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$SWITCH" 1.3.6.1.2.1.17.2.15   # STP port state

# the out of band path: reachable when the host is not
ipmitool -I lanplus -H "$BMC_IP" -U admin -P "$BMC_PASS" chassis status

# the test that proves the path, done in a window: fail one link and watch the bond
sudo ip link set eth0 down
cat /proc/net/bonding/bond0 | grep -E "MII Status|Slave Interface"
sudo ip link set eth0 up""",
})

C.append({
 "name": "Monitoring a machine you can touch",
 "lang": "bash",
 "body": "On premises, monitoring has two layers and most outages are found by neither until it is too late. The first is the infrastructure layer: power, temperature, fan speed, disk health, RAID state and link status, all of which come from the BMC, the controller and the switch, and all of which predict a failure before it happens. The second is the service layer: is the thing running, is it serving, and is it slow. A monitoring system that only watches the service layer tells you a host died, not that it was about to. The practical setup is an agent on each host exporting node metrics, a collector polling the BMCs and switches over SNMP, and alerts on the handful of values that mean something: inlet temperature, PSU state, RAID degraded, a disk with pending sectors, a fan below threshold, a bond with one link. Then the alert routing, because at three in the morning the person who gets the page is not the person who can walk to the rack, so the runbook has to say who does. Keep the dashboard small enough to read and the alert list short enough that every alert has an action. The mistake people make is monitoring the values that are easy to collect rather than the ones that predict failure, so the dashboard is full of CPU graphs and the first sign of the failing disk is the array.",
 "code": """# what the host exports, and what the collector polls out of band
node_exporter --collector.textfile.directory=/var/lib/node_exporter/textfile

# the textfile collector is how you get RAID and SMART into the same place as CPU
cat > /usr/local/bin/hardware-metrics.sh <<'SH'
#!/bin/sh
OUT=/var/lib/node_exporter/textfile/hardware.prom
{
  echo "# HELP raid_degraded 1 when any array is not clean"
  echo "raid_degraded $(grep -c '\[.*_.*\]' /proc/mdstat 2>/dev/null || echo 0)"
  echo "# HELP smart_pending_sectors sectors waiting for reallocation"
  total=0
  for disk in /dev/sd?; do
    n=$(smartctl -A "$disk" 2>/dev/null | awk '/Current_Pending_Sector/ {print $10}')
    total=$((total + \${n:-0}))
  done
  echo "smart_pending_sectors $total"
} > "$OUT"
SH
chmod +x /usr/local/bin/hardware-metrics.sh

# the BMC and the switch, polled by the monitoring server over SNMP
snmp_exporter --config.file=/etc/snmp_exporter/snmp.yml
curl -s "http://mon:9116/snmp?target=$BMC_IP&module=ipmi" | grep -E "temperature|power_supply"

# the alerts that matter, short enough to act on
# inlet_temperature_celsius > 27 for 10m          -> cooling
# power_supply_status == 0                        -> hardware
# raid_degraded == 1                              -> array, paged
# smart_pending_sectors > 0                       -> disk, ticket today
# node_bonding_slave_up == 0 for 5m               -> network path
# up == 0 for 5m                                  -> host or scrape

# and the runbook entry that says who walks to the rack
grep -A3 "raid_degraded" /etc/alertmanager/runbooks/hardware.md""",
})

C.append({
 "name": "Compliance, physical access and the audit trail",
 "lang": "bash",
 "body": "The physical layer is in scope for almost every compliance regime, and the evidence is the part that is usually missing: badge logs that prove who entered, a camera record, a visitor log, a destruction certificate for a disk, and a document that says who is allowed in the room. The controls are straightforward and the discipline is not. Access is granted per person, reviewed on a schedule, and revoked when someone leaves, which is the same joiner mover leaver process as the application, and it fails in the same way. Racks are locked, cages where the regime demands it, and the keys are controlled rather than shared. Media that leaves the building is either destroyed with a certificate or wiped to a documented standard, and the record of which serial number went where is the thing an auditor asks for. Then the systems side: console access logged, BMC credentials rotated and not the vendor default, out of band access going through a jump host, and the logs shipped off the machines so they survive the incident. Keep the evidence where the auditor can find it, with retention that matches the regime, because reconstructing a year of badge logs after the fact is not possible. The mistake people make is treating physical security as the facilities team's problem, when the auditor asks the engineering team for the access review and the destruction certificates.",
 "code": """# the evidence set, and where each piece comes from
# badge access log      facilities / access control system, exported quarterly
# visitor log           reception, signed, retained per policy
# rack keys             controlled issue log, one key per person
# disk destruction      certificate per serial number, from the vendor
# console access        jump host session logs, shipped off the host
# BMC credentials       rotated quarterly, in the vault, never the vendor default

# console and out of band access goes through a jump host that records sessions
ssh -J jump.example.com admin@db-1
sudo tlog-rec-session --shell /bin/bash     # session recording, stored centrally

# BMC credentials: rotated, not default, and audited for who used them
ipmitool -I lanplus -H "$BMC_IP" -U "$BMC_USER" -P "$BMC_PASS" user list
vault kv put secret/bmc/db-1 username=admin password="$(openssl rand -base64 24)"

# media destruction: the certificate is the artefact, per serial
# certificate: serial WD-WCC4N1234567, method NIST 800-88 purge, date, operator, witness
sudo hdparm --security-erase NULL /dev/sdX      # only where the drive supports it
sudo nvme sanitize /dev/nvme0 -a 2              # crypto erase, if self encrypting

# the access review, which is the same process as the application one
awk -F, '$3 == "active" {print $1, $2}' /exports/badge-access.csv | sort > /tmp/current.txt
comm -23 /tmp/current.txt <(sort /exports/staff-list.txt)   # access without employment

# and the retention that makes the audit possible
find /var/log/console -name "*.tlog" -mtime +365 -delete   # only if the regime allows it""",
})

C.append({
 "name": "Hardware lifecycle and refresh",
 "lang": "bash",
 "body": "Every server in the room has a date on it, and the date is the end of vendor support, not the day it stops working. A refresh plan starts from that date: the support contract end, the spare parts availability, the firmware that will no longer be released, and the operating system version that the hardware will no longer boot. Working backwards gives the window in which the replacement has to happen, and the window has to be long enough for a procurement, a build, a migration and a rollback. The practical plan has three parts. A capacity forecast, so the replacement is sized for the next three years rather than the last three. A migration path that does not require downtime, which usually means adding the new hosts to the cluster, moving the workload, then removing the old ones, rather than an in place rebuild. And a spares pool, because the failure rate rises as the fleet ages and a four hour vendor response is not a plan for a database host. Keep the whole fleet in one table with the support end date, the owner and the replacement quarter, and review it every quarter rather than discovering the end of support during an incident. The mistake people make is extending the life of the oldest hardware to save a purchase, then paying for it in failures, in unsupported firmware and in the engineer time that keeps it running.",
 "code": """# the fleet table, which is the whole plan in one place
# host   model            serial        purchased  support_end  replace_by  owner
# db-1   PowerEdge R650   ABC1234       2023-04    2028-04      2027-Q4     data
# db-2   PowerEdge R650   ABC1235       2023-04    2028-04      2027-Q4     data
# app-1  PowerEdge R640   XYZ9876       2021-09    2026-09      2026-Q2     platform

# what the host can tell you about itself, to keep the table honest
sudo dmidecode -s system-serial-number
sudo dmidecode -s system-product-name
sudo dmidecode -t bios | grep "Release Date"
sudo smartctl -i /dev/sda | grep -E "Model|Serial|Power_On_Hours"

# the end of support date, from the vendor's own API or a maintained export
curl -s "https://api.example.com/support/EQUIPMENT?serial=ABC1234" | jq '.end_of_support'

# the ageing signals that predict the refresh, from the fleet rather than one host
for host in $(cat /etc/fleet/hosts.txt); do
  ssh "$host" "echo -n \"\$HOSTNAME \"; sudo smartctl -i /dev/sda | awk '/Power_On_Hours/ {print \$10}'"
done | sort -k2 -n | tail -10

# the migration that avoids downtime: add, move, drain, remove
kubectl cordon app-3 && kubectl drain app-3 --ignore-daemonsets --delete-emptydir-data
pcs node standby db-2
# then remove the host from the cluster, decommission it, and record the date""",
})

C.append({
 "name": "Virtualisation and HA clusters",
 "lang": "bash",
 "body": "Virtualisation is what turns a rack of servers into a pool, and the high availability part is a specific mechanism rather than a general property. A cluster has a quorum, which is the majority of nodes that must agree for the cluster to be healthy, and a two node cluster needs a witness or a tiebreaker because otherwise a network partition leaves both halves believing they should run the workload. Live migration moves a running virtual machine between hosts with a pause measured in milliseconds, which is how you patch a hypervisor without downtime, and it depends on shared storage or on replicated storage being in sync. HA restart is the other mechanism: when a host fails, the cluster restarts its virtual machines somewhere else, which is minutes of downtime and an automatic event rather than a manual recovery. Fault tolerance, keeping two copies running in lockstep, exists and is expensive and rarely worth it. Then the shared storage question, because a cluster with local disks is not a cluster for the workloads that need to move, and a storage area network is another pair of switches and another failure domain. The mistake people make is building a two node cluster without a witness, then having a maintenance window on one node take the whole cluster down because quorum was lost.",
 "code": """# the cluster's view of itself: quorum, nodes and where the guests are
sudo pcs status
sudo pcs quorum status
sudo corosync-quorumtool -s

# the witness, which is what makes a two node cluster survivable
sudo pcs quorum device add model net host=qdevice.local algorithm=ffsplit

# the guests, and the host they run on
sudo virsh list --all
sudo virsh domstate db-1-vm
sudo virsh dominfo db-1-vm | grep -E "State|CPU|Max memory"

# live migration, which is how a hypervisor gets patched without an outage
sudo virsh migrate --live --verbose db-1-vm qemu+ssh://host-2/system
watch -n2 'sudo virsh domjobinfo db-1-vm'

# HA restart: the guest comes back somewhere else after a host failure
sudo pcs resource config
sudo pcs resource move db-1-vm host-2
sudo pcs resource clear db-1-vm

# shared storage, without which a migration is a copy
sudo multipath -ll
sudo pcs status --full | grep -A5 "Cluster Name"

# the check that catches a bad design before an incident
# one host down: does quorum hold, and do the guests restart
sudo pcs node standby host-1 && sudo pcs status && sudo pcs node unstandby host-1""",
})

C.append({
 "name": "Disaster recovery site",
 "lang": "bash",
 "body": "A disaster recovery site is a second place your service can run from, and the only thing that makes it real is a test that moved traffic to it. The three shapes are cold, where the hardware exists and nothing is running, warm, where the data is replicated and a small footprint is running, and hot, where the site is live and taking traffic. The choice is a cost against a recovery time, and the recovery time is measured from the moment someone declares a disaster to the moment the service answers. Replication decides the recovery point: synchronous gives no data loss and needs low latency, asynchronous gives minutes of loss and tolerates distance, and the decision is a business one. Then the parts that are always forgotten: DNS or global load balancing to move traffic, the certificates and secrets that exist only in the primary site, the third party callbacks and webhooks that point at the old address, and the people, because the team that has to run the failover may be the team affected by the disaster. Test it on a schedule with a real cutover, record the time, and fix what broke. The mistake people make is buying the second site and never failing over, so the first real use of the runbook is during the incident it was written for.",
 "code": """# the four things a failover actually needs, in order
# 1. data: replication, and its lag
psql "$PRIMARY" -c "SELECT client_addr, state, replay_lsn, pg_wal_lsn_diff(sent_lsn, replay_lsn) AS lag_bytes FROM pg_stat_replication;"

# 2. traffic: DNS or a global load balancer, with a TTL short enough to move
dig +short api.example.com
aws route53 change-resource-record-sets --hosted-zone-id "$ZONE" --change-batch file://failover.json

# 3. secrets and certificates: the ones that only exist in the primary
vault kv get -format=json secret/dr/checkout | jq '.data.data | keys'
openssl x509 -in /etc/ssl/api.pem -noout -enddate

# 4. the runbook, and the drill that proves it
cat /etc/runbooks/dr-failover.md | head -40

# the drill: a real cutover in a window, timed, with a rollback ready
date -Iseconds > /tmp/dr-start
terraform apply -var "active_region=ap-south-1" -auto-approve
for i in $(seq 1 60); do
  if curl -fsS https://api.example.com/healthz >/dev/null; then
    echo "answering after $(( $(date +%s) - $(date -d "$(cat /tmp/dr-start)" +%s) ))s"
    break
  fi
  sleep 5
done

# and the record, because an untested DR plan is a document
echo "$(date -Iseconds) failover drill: rto=seconds, data_loss=0, issues=3" >> /var/log/dr-drills.log""",
})

C.append({
 "name": "Patching the OS",
 "lang": "bash",
 "body": "Patching on premises is a process problem before it is a command, because the hard part is the reboot and the order. Start from an inventory of what version each host runs, because a fleet where nobody knows the kernel versions has already lost. Then the policy: security patches within a defined window, everything else on a scheduled maintenance window, and a documented exception process, because an exception that is not written down is just an unpatched host. The mechanics matter: live patching covers the kernel for a subset of vulnerabilities without a reboot and does not replace the reboot for everything, userland patches usually need a service restart rather than a reboot, and a kernel patch needs a reboot into the new kernel and a check that it actually booted into it. Roll out in waves, one host of each role first, with a health check and a soak period, so a bad patch is one host rather than the fleet. Keep the rollback path, which for a kernel means keeping the previous one installed and knowing how to select it. Then the part people skip: verify after the reboot, because a host that came up without its second network link or with a service that failed to start is patched and broken. The mistake people make is patching everything at once in a single long window, so the first bad patch takes out the whole service and the rollback has to be done under pressure.",
 "code": """# the inventory first: what version is actually running, per host
for host in $(cat /etc/fleet/hosts.txt); do
  ssh "$host" "printf '%s ' \\"\$(hostname)\\"; uname -r; . /etc/os-release && echo \\"\$PRETTY_NAME\\""
done | sort

# the updates that are available, and which of them are security
sudo apt-get update -qq
sudo apt list --upgradable 2>/dev/null | grep -i security | head
sudo unattended-upgrade --dry-run --debug | grep -E "Packages that will be upgraded"

# live patching covers the kernel for a subset, and does not replace the reboot
sudo canonical-livepatch status --verbose
sudo needs-restarting -r || echo "reboot required"

# one host per role first, then soak, then the rest
HOSTS="app-1 db-1 cache-1"
for host in $HOSTS; do
  echo "== patching $host"
  ssh "$host" "sudo apt-get -y upgrade && sudo reboot" || true
  sleep 90
  ssh "$host" "uptime; systemctl --failed --no-pager" || echo "$host did not come back"
done

# the verification that people skip: did it boot the new kernel, and is it healthy
ssh app-1 "uname -r; systemctl --failed --no-pager; ip -br link show | wc -l"
ssh app-1 "curl -fsS localhost:3000/healthz && echo ok"

# the rollback path, which means the previous kernel is still installed
ssh app-1 "grep -E 'menuentry' /boot/grub/grub.cfg | head -3"
# and the record, so the next audit has an answer
echo "$(date -Iseconds) patched app-1 db-1 cache-1, kernel $(ssh app-1 uname -r)" >> /var/log/patching.log""",
})

C.append({
 "name": "Inventory and the CMDB",
 "lang": "bash",
 "body": "The configuration management database is the answer to what do we have, where is it, who owns it and what depends on it, and on premises it decays faster than anywhere else because the hardware changes by hand. The minimum viable version is a table with the serial number, the asset tag, the rack and unit, the network ports, the owner, the support end date and the role, kept in version control rather than a spreadsheet on someone's laptop. The hard part is keeping it true, and there are two ways: discovery that reconciles reality against the record, and process that refuses to add a host without an entry. Discovery covers the network side well, since a scan finds what is answering and a switch tells you which port it is on, and it covers the hardware side partially, through the BMC and the hypervisor. What discovery cannot infer is ownership and criticality, which is exactly what an incident needs. Then the dependency part, because the useful question during an outage is what breaks if this host goes away, and that is a graph that has to be built from the service catalogue rather than from the rack diagram. The mistake people make is a CMDB that is complete and wrong, which is worse than no inventory because people trust it and stop checking.",
 "code": """# discovery: what is actually on the network, and on which switch port
sudo nmap -sn 10.20.0.0/24 -oG - | awk '/Up$/ {print $2}' | sort > /tmp/alive.txt
snmpwalk -v2c -c "$SNMP_COMMUNITY" "$SWITCH" 1.3.6.1.2.1.17.4.3.1.2 \\
  | awk '{print $NF, $1}' | sed 's/.*://' | head    # MAC to bridge port

# the record: one row per host, in version control, reconciled by a job
cat > inventory/hosts.csv <<'CSV'
host,serial,asset_tag,rack,unit,owner,role,support_end,switch_port
db-1,ABC1234,AST-1041,R1,20,data,postgres,2028-04-30,sw1:gi1/0/12
db-2,ABC1235,AST-1042,R2,20,data,postgres,2028-04-30,sw2:gi1/0/12
CSV

# the reconciliation that finds the drift, which is the only thing that keeps it true
for host in $(tail -n +2 inventory/hosts.csv | cut -d, -f1); do
  serial=$(ssh "$host" "sudo dmidecode -s system-serial-number" 2>/dev/null || echo "unreachable")
  recorded=$(awk -F, -v h="$host" '$1 == h {print $2}' inventory/hosts.csv)
  if [ "$serial" != "$recorded" ]; then
    echo "DRIFT $host recorded=$recorded actual=$serial"
  fi
done

# the dependency question during an outage: what uses this host
grep -rl "db-1" /etc/services/ /etc/ansible/host_vars/ 2>/dev/null | head

# and the report an auditor or a capacity review asks for
awk -F, 'NR > 1 {count[$6]++} END {for (o in count) print o, count[o]}' inventory/hosts.csv
awk -F, 'NR > 1 && $8 < "2027-01-01" {print $1, $8}' inventory/hosts.csv   # refresh soon""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "Counting RAID as a backup",
  "wrong": "The array survives a disk failure, so nobody keeps an offsite copy, and a controller failure or an accidental delete takes the data with it.",
  "right": "RAID for availability, backups for recovery: three copies, two media, one offsite and immutable, with a restore that has actually been run.",
  "why": "RAID protects against a disk dying. It does not protect against a controller, a firmware bug, a delete, a ransomware encryption or a fire in the room, which are the failures that lose the business.",
 },
 {
  "title": "A two node cluster with no witness",
  "wrong": "Two hypervisors form a cluster with no tiebreaker, and a network blip or a maintenance window on one node leaves the cluster without quorum and the guests down.",
  "right": "A witness or quorum device for any even numbered cluster, so a partition leaves one side with a majority and the other side stops rather than splitting.",
  "why": "Quorum is a majority, and two nodes have no majority when they cannot see each other. Without a witness, the safe behaviour is to stop, which is an outage either way.",
 },
 {
  "title": "A DR site that has never taken traffic",
  "wrong": "The second site replicates, the runbook exists, and the first real failover happens during the disaster, where the DNS record, the certificate and the webhook callbacks turn out to be missing.",
  "right": "A scheduled cutover with real traffic, timed against the RTO, with the gaps recorded and fixed before the next drill.",
  "why": "A recovery plan is a set of assumptions. Only a drill tests them, and the things that break are always the ones outside the data path: traffic, secrets, certificates and third parties.",
 },
])

PAGE["interview"].extend([
 {"q": "What does highly available mean for two servers in one rack?",
  "a": "Not much. A rack shares a power strip, a top of rack switch and cooling, so a single rack is one failure domain. Two hosts in it survive one host dying and nothing else. Real redundancy means separate power feeds, separate network paths and, if a site loss matters, a second site, with the failure domains written down."},
 {"q": "Which RAID level would you choose for a database and why?",
  "a": "RAID 10 for the write performance and the fast rebuild, accepting that half the raw capacity is the cost. RAID 5 rebuilds slowly and a large array can lose a second disk during the rebuild, which is the window where it matters most. Whichever level, a hot spare shortens the degraded window and the backup is still the recovery mechanism."},
 {"q": "How do you prove a backup is real?",
  "a": "Restore it into a clean environment on a schedule and time it. The RTO is the measured restore time, not the number in the document. The offsite copy should be immutable so a compromised host cannot delete it, the key should not live on the machine being backed up, and the backup has to include configuration, keys and runbooks."},
 {"q": "A host rebooted at 3am with nothing in the application log. Where do you look?",
  "a": "The baseboard management controller's system event log, which survives the reboot and records thermal trips, power events and hardware faults with timestamps. Then the kernel log for hardware errors and EDAC counts, and the SMART attributes on the disks. The OS log starts after the boot, so it cannot explain why the boot happened."},
 {"q": "How do you patch a fleet without a long outage?",
  "a": "Inventory first, then a policy with a security window and a maintenance window, then waves: one host per role, health check, soak, then the rest. Live patching covers some kernel issues without a reboot, userland needs a service restart, and a kernel patch needs a reboot plus a check that it booted the new kernel. Keep the previous kernel for rollback and verify after the reboot."},
])

INTERVIEW_KINDS.extend(["system design", "practical", "practical", "debugging", "practical"])
