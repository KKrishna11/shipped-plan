# -*- coding: utf-8 -*-
"""Deep page: fulfillment systems."""

from diagrams import chain, steps

PAGE = {
 'title': 'Fulfillment systems',
 'standfirst': 'Fulfillment is where software meets people walking. The system that runs a warehouse is judged by two numbers that pull against each other: how many orders leave per hour, and how often the parcel contains what the customer ordered. Almost every design decision on this page is a trade between those two.',
 'what': {
  'plain': 'A fulfillment system decides what to pick, tells a person or a robot where to go, confirms what was actually picked with a scan, turns it into a parcel with a label, hands it to a courier, and keeps the stock count honest while all of that happens. It is a workflow engine with a handheld device attached, and its hardest constraint is that the physical world does not roll back: a wrong item in a sealed box becomes a return, a refund and a support ticket.',
  'picture': 'A warehouse ships 8,000 orders a day with 40 pickers on two shifts. A wave of 200 orders is released every 20 minutes, each picker scans a tote and a bin, and a packer scans every item before it goes in the box. When the scanners go down for ten minutes, packing stops, because the scan is the only thing that proves the right item is in the parcel.',
  'aside': 'The vocabulary is logistics, but the engineering is the same as any workflow system: idempotent steps, a queue that can be paused, an audit trail per unit, and an exception path for the small share of orders that will not go to plan.',
 },
 'why': {
  'problem': 'An ecommerce business can survive a slow website. It cannot survive shipping the wrong item at 4 percent, because each one costs the item twice, the return shipping, the refund and the customer. Fulfillment is where a software bug becomes a physical mistake that someone has to walk back to a shelf to fix.',
  'before': 'Before warehouse systems, a picker worked from a printed list, wrote on it with a pen, and a supervisor reconciled it at the end of the shift. Stock accuracy came from a full physical count once a year, so the number in the system was a guess for the other 364 days. The software version replaces the paper with a scan, and the yearly count with a rolling one.',
  'aside': 'Interviewers rarely ask about warehouses directly, and then ask about exactly this in a system design round: design a fulfilment pipeline, or explain how you keep inventory accurate when the physical and digital worlds disagree. The answer is scans and cycle counts, not a bigger database.',
 },
 'concepts': [
  {'name': 'Receiving, putaway, picking, packing, dispatch',
   'body': 'The warehouse is five workflows, and each one has a document. Receiving checks what arrived against a purchase order and records what was actually delivered, including the short shipments. Putaway decides where it goes, which is a slotting decision, not a free choice by the person holding the box. Picking takes units from a bin for an order. Packing turns picked units into parcels. Dispatch hands parcels to a courier and records the manifest. Every step writes an event with a device, a user and a timestamp, because the only way to answer what happened to this unit three weeks later is that trail. The failure mode is a workflow with no document: stock that was received but never put away, and therefore cannot be picked, is invisible to the system while it sits on a pallet by the door. The audit trail is also the only thing that settles an argument with a courier, which is why every step writes an event rather than updating a status field.',
   'code': '''CREATE TABLE stock_movements (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  sku VARCHAR(64) NOT NULL,
  warehouse_id INT NOT NULL,
  bin_id INT NULL,
  qty INT NOT NULL,                          -- positive in, negative out
  reason ENUM('receipt','putaway','pick','pack','adjust','return','damage') NOT NULL,
  ref_type VARCHAR(32) NOT NULL,             -- 'po' | 'order' | 'count'
  ref_id VARCHAR(64) NOT NULL,
  device_id VARCHAR(32) NULL,
  user_id INT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  KEY idx_sku_bin (sku, warehouse_id, bin_id),
  KEY idx_ref (ref_type, ref_id)
) ENGINE=InnoDB;

-- current stock is the sum of movements, not a number somebody edited
SELECT sku, SUM(qty) AS on_hand FROM stock_movements
WHERE warehouse_id = ? AND bin_id = ? GROUP BY sku;''',
   'lang': 'sql'},
  {'name': 'Picking methods: discrete, batch, zone, wave',
   'body': 'Discrete picking is one order at a time: simple, accurate, slow. Batch picking takes several orders at once and sorts them at the end. Zone picking splits the warehouse so each picker owns an aisle and totes travel between zones. Wave picking releases a group of orders together, usually filtered by courier cut-off or route, so everything for the 4pm van is picked in one push. The choice is arithmetic, not taste: pick rate rises with the number of lines per trip and falls with the distance per line, so a warehouse with many single-line orders gains most from batching, and one with heavy items gains most from zoning. The failure mode is a wave released without enough packers to clear it, so picked totes fill the packing benches and the pickers stand idle waiting for space.',
   'code': '''-- a wave: orders that must leave on the same van, released together
INSERT INTO waves (id, warehouse_id, cut_off_at, status)
VALUES (UUID(), ?, ?, 'released');

-- work assigned per picker, ordered by the pick path, not by order id
SELECT t.tote_id, l.sku, l.qty, b.aisle, b.rack, b.level
FROM wave_totes t
JOIN order_lines l ON l.order_id = t.order_id
JOIN bins b ON b.sku = l.sku AND b.warehouse_id = ?
WHERE t.wave_id = ? AND t.picker_id = ?
ORDER BY b.aisle, b.rack, b.level;''',
   'lang': 'sql'},
  {'name': 'Barcode scans as the source of truth',
   'body': 'A scan is a claim by a device that a specific barcode was read at a specific time, and it is the only evidence the system has that the physical act happened. So the rule is that no unit moves without a scan: scan the bin, scan the item, scan the tote, scan the parcel. Three things follow. The scan must be validated against what was expected, so a wrong item is refused at the bench rather than discovered by the customer. The scan must be recorded even when it fails, because the failures are the interesting data. And the device must work offline for a while, because warehouse wifi drops and a picker cannot stop working, which means the device queues scans and syncs them later, which means every scan needs an id generated on the device so a re-sync cannot double count. The failure mode is the skipped scan: a picker who knows the shelf presses confirm without scanning, and the system records a pick that may or may not be the right item. A mismatch rate of exactly zero is not a good sign; it usually means the check is being bypassed rather than that the warehouse is perfect.',
   'code': '''-- a scan is an event with an id from the device, so a re-sync is harmless
CREATE TABLE scans (
  id CHAR(26) PRIMARY KEY,                   -- generated on the device
  device_id VARCHAR(32) NOT NULL,
  user_id INT NOT NULL,
  kind ENUM('bin','item','tote','parcel') NOT NULL,
  barcode VARCHAR(128) NOT NULL,
  expected VARCHAR(128) NULL,
  result ENUM('ok','mismatch','unknown') NOT NULL,
  scanned_at DATETIME(3) NOT NULL,
  synced_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  KEY idx_barcode (barcode)
) ENGINE=InnoDB;

-- a mismatch is a refusal, not a warning
if (barcode !== expected) {
  await scans.record({ kind: "item", barcode, expected, result: "mismatch" });
  return device.show("Wrong item: expected " + expected);   // do not accept the pick
}''',
   'lang': 'js'},
  {'name': 'Slotting and the pick path',
   'body': 'Slotting decides which bin holds which SKU, and it is the biggest win available in a warehouse for the price of a person with a trolley. Fast movers go to the golden zone near the packing benches, heavy items go low, small high-value items go where they can be counted, and items bought together go near each other. The pick path is the order in which bins are visited, and it should follow the physical layout, aisle by aisle, rather than the order the customer happened to add items. Get slotting right and a picker walks half as far for the same number of lines. The failure mode is a pick path sorted by order id or by SKU, which sends a picker up and down the same aisle three times, and a warehouse that measures pick rate in lines per hour and blames the pickers. Slotting is also seasonal: a festive SKU that suddenly accounts for a third of the volume belongs near the bench for six weeks, then back in the racks.',
   'code': '''-- slotting inputs: velocity, size, weight, and what is bought with what
SELECT s.sku, s.units_30d, p.weight_g, p.volume_cm3,
       b.aisle, b.rack, b.level, b.distance_from_pack_m
FROM skus s JOIN products p ON p.sku = s.sku
JOIN bins b ON b.sku = s.sku AND b.warehouse_id = ?
ORDER BY s.units_30d DESC;

-- the pick path: sort by the layout, and the walk shrinks
SELECT l.sku, b.aisle, b.rack, b.level
FROM order_lines l JOIN bins b ON b.sku = l.sku AND b.warehouse_id = ?
WHERE l.order_id = ?
ORDER BY b.aisle, b.rack, b.level;''',
   'lang': 'sql'},
  {'name': 'Packing, cartonisation and dimensional weight',
   'body': 'Packing is where shipping cost is decided, because most couriers bill the greater of actual weight and volumetric weight, which is length times width times height divided by a divisor such as 5000. A box twice the size of the contents can double the bill while weighing the same. Cartonisation is the rule that picks the box: it looks at the items, their dimensions and the protection they need, and chooses the smallest box that fits with padding. The failure mode is the default box, where every order ships in a medium carton because nobody wrote the rule, and the shipping line in the P&L grows quietly until someone compares it with the volume actually shipped. The rule is cheap to implement and pays on every parcel, which makes it one of the few changes in this domain you can prove in a week.',
   'code': '''-- volumetric weight is what the courier bills, in grams
SELECT sku, weight_g, LEAST(length_cm, width_cm) AS s1, GREATEST(length_cm, width_cm) AS s2
FROM products WHERE sku = ?;
-- volumetric_g = length * width * height / 5000 * 1000
-- billed_g = MAX(actual_g, volumetric_g) + packaging_g

-- choose the smallest carton that fits the picked items with padding
SELECT c.id, c.length_cm, c.width_cm, c.height_cm, c.max_weight_g
FROM cartons c
WHERE c.max_weight_g >= ? AND c.volume_cm3 >= ? * 1.15
ORDER BY c.volume_cm3 ASC LIMIT 1;''',
   'lang': 'sql'},
  {'name': 'Labels, manifests and courier handover',
   'body': 'A label is a contract with a courier: an AWB number, a service, a destination and a weight that must match the parcel. A manifest is the list of parcels handed over in one pickup, and it is what the courier scans against when something goes missing. Both must be generated after the parcel exists and before it leaves the building, and both must be idempotent, because a label reprinted with a new AWB for the same parcel creates two shipments in the courier system. The failure mode is printing labels when the order is allocated, before picking, so the weight is a guess, the manifest does not match the parcels, and a parcel with the wrong label goes to the wrong city.',
   'code': '''-- one label per parcel, created after packing, with the measured weight
CREATE TABLE parcels (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  shipment_id BIGINT UNSIGNED NOT NULL,
  awb VARCHAR(64) NULL,
  courier VARCHAR(32) NOT NULL,
  measured_weight_g INT NOT NULL,
  label_url VARCHAR(255) NULL,
  manifest_id BIGINT UNSIGNED NULL,
  UNIQUE KEY uniq_awb (awb),
  KEY idx_manifest (manifest_id)
) ENGINE=InnoDB;

-- idempotent label creation: the parcel id is the key with the courier
const label = await courier.createLabel({
  reference: parcel.id, weight_g: parcel.measured_weight_g, service, to: address,
}, { idempotencyKey: `label:${parcel.id}` });

-- the manifest is the list of parcels physically handed over
SELECT id, awb FROM parcels WHERE manifest_id = ? ORDER BY id;''',
   'lang': 'sql'},
  {'name': 'Cycle counting and inventory accuracy',
   'body': 'A yearly physical count tells you the truth once and then starts drifting immediately. Cycle counting counts a small set every day, chosen by ABC class and by how often the item moves, so a fast mover is counted monthly and a slow one quarterly, and the whole catalogue is covered without closing the warehouse. Every count produces a variance, and every variance needs a reason code: a pick error, a receiving error, a return not put away, or shrinkage. The count is an adjustment movement, not an edit of a number, so the audit trail survives. The failure mode is adjusting stock to match the count without asking why, which fixes the number and hides the process that broke it, and the same error recurs next month.',
   'code': '''-- what to count today: ABC class and days since last count
SELECT b.sku, b.bin_id, s.abc_class, b.last_counted_at
FROM bins b JOIN skus s ON s.sku = b.sku
WHERE b.warehouse_id = ?
  AND (b.last_counted_at IS NULL
       OR b.last_counted_at < NOW() - INTERVAL CASE s.abc_class WHEN 'A' THEN 30 WHEN 'B' THEN 90 ELSE 180 END DAY)
ORDER BY s.abc_class, b.last_counted_at LIMIT 50;

-- the count is an adjustment, with a reason, never an UPDATE of a total
INSERT INTO stock_movements (sku, warehouse_id, bin_id, qty, reason, ref_type, ref_id, user_id)
VALUES (?, ?, ?, ?, 'adjust', 'count', ?, ?);''',
   'lang': 'sql'},
  {'name': 'Labour planning and the pick rate you can hit',
   'body': 'Throughput is lines per hour times pickers times hours, and every term is measurable. The useful planning number is not the peak rate but the sustained rate including breaks, walking back for a missing item and the queue at packing. Plan backwards from the courier cut-off: the last parcel must be packed by 15:40, so picking must finish by 15:10, so the wave must be released by 14:30, so the orders must be allocated by 14:00. The failure mode is planning for the average day, because a sale, a courier delay or a sick shift turns the average into a missed cut-off, and a missed cut-off is a promise broken to every customer on that van.',
   'code': '''-- sustained rate, not peak: lines picked per shift, per picker
SELECT DATE(scanned_at) d, user_id,
       SUM(kind='item' AND result='ok') AS lines,
       TIMESTAMPDIFF(HOUR, MIN(scanned_at), MAX(scanned_at)) AS hours_on_floor
FROM scans
WHERE scanned_at > NOW() - INTERVAL 14 DAY AND kind='item' AND result='ok'
GROUP BY d, user_id
ORDER BY d DESC, lines DESC;

-- the plan, backwards from the cut-off
-- 15:40 pack done -> 15:10 pick done -> 14:30 wave released -> 14:00 allocated
-- lines needed / sustained lines per hour per picker = pickers needed''',
   'lang': 'sql'},
 ],
  'worked': [
   {'title': 'The 4 percent that turned out to be a shelf',
    'problem': 'Wrong-item complaints sit at 4 percent for a month. The pickers blame the system, the system shows every pick confirmed, and the manager wants a second check at packing. The scan log says every pick was scanned against the right barcode.',
    'steps': [
     {'text': 'Measure where the errors come from, by SKU and by bin, before changing anything.',
      'code': '''SELECT l.sku, b.bin_id, COUNT(*) AS wrong_items
FROM returns r JOIN order_lines l ON l.id = r.order_line_id
JOIN bins b ON b.sku = l.sku
WHERE r.reason = 'wrong_item' AND r.created_at > NOW() - INTERVAL 30 DAY
GROUP BY l.sku, b.bin_id ORDER BY wrong_items DESC LIMIT 10;''',
      'lang': 'sql'},
     {'text': 'Find the pattern: three SKUs that look identical share one shelf, and the bin label names the style, not the size.',
      'code': '''SELECT bin_id, GROUP_CONCAT(sku) AS skus FROM bins
GROUP BY bin_id HAVING COUNT(*) > 1;''',
      'lang': 'sql'},
     {'text': 'Fix the physical world first: one SKU per bin, size in the bin label, and the barcode on the item rather than on the shelf.',
      'code': '''// the system side of the same fix: refuse a pick whose barcode is not this line's SKU
if (scannedBarcode !== line.sku_barcode) {
  await scans.record({ kind: "item", barcode: scannedBarcode, expected: line.sku_barcode, result: "mismatch" });
  return device.show("Wrong item: " + line.sku);
}''',
      'lang': 'js'},
     {'text': 'Re-measure the same query after two weeks, which is the only proof that matters.',
      'code': '''SELECT ROUND(100 * SUM(reason='wrong_item') / COUNT(*), 2) AS pct
FROM returns WHERE created_at > NOW() - INTERVAL 14 DAY;
-- before: 4.1 percent of orders had a wrong item
-- after:  0.6 percent, and the rest are single-bin picking errors''',
      'lang': 'sql'}],
    'final': 'An error rate traced to a shelf rather than to people, fixed by changing the physical layout and the scan rule, and proved with the same query afterwards.'},
   {'title': 'The box that cost sixty rupees an order',
    'problem': 'Shipping cost per order is 40 percent above plan. Courier rates have not changed. Every order ships in the same medium carton because that is the only size at the packing station.',
    'steps': [
     {'text': 'Compare billed weight against actual weight for a week, which is where the difference hides.',
      'code': '''SELECT courier, ROUND(AVG(billed_weight_g)) billed, ROUND(AVG(measured_weight_g)) actual,
       ROUND(AVG(billed_weight_g) - AVG(measured_weight_g)) AS gap_g
FROM shipments WHERE dispatched_at > NOW() - INTERVAL 7 DAY GROUP BY courier;''',
      'lang': 'sql'},
     {'text': 'Compute volumetric weight for the carton in use and see the multiplier.',
      'code': '''-- 30 x 25 x 15 cm carton, divisor 5000
SELECT (30 * 25 * 15) / 5000.0 * 1000 AS volumetric_g;   -- 2250 g billed for a 300 g t-shirt''',
      'lang': 'sql'},
     {'text': 'Add cartonisation: choose the smallest carton that fits the picked items, and stock that size at the bench.',
      'code': '''SELECT c.id, c.volume_cm3 FROM cartons c
WHERE c.volume_cm3 >= ? * 1.15 AND c.max_weight_g >= ?
ORDER BY c.volume_cm3 ASC LIMIT 1;''',
      'lang': 'sql'},
     {'text': 'Measure cost per order again, and check the new box did not raise damage claims.',
      'code': '''-- before: billed 2250 g average, 62 rupees per order
-- after:  billed 900 g average, 41 rupees per order
-- damage claims: 0.2 percent before, 0.2 percent after''',
      'lang': 'bash'}],
    'final': 'A cost problem solved by a packing rule rather than a rate negotiation, with the damage rate checked so the saving is real.'},
   {'title': 'The wave that left forty orders stranded',
    'problem': 'Every day at 15:00 the packing benches fill with totes and stop. Forty orders miss the 16:00 van, pickers stand idle, and the supervisor releases another wave to keep them busy, which makes it worse.',
    'steps': [
     {'text': 'Measure the bottleneck rather than the symptom: picks completed per 10 minutes against packs completed.',
      'code': '''SELECT DATE_FORMAT(scanned_at, '%H:%i') slot,
       SUM(kind='item' AND result='ok') picks,
       SUM(kind='parcel' AND result='ok') packs
FROM scans WHERE scanned_at > NOW() - INTERVAL 1 DAY
GROUP BY slot ORDER BY slot DESC LIMIT 12;''',
      'lang': 'sql'},
     {'text': 'Confirm the queue: totes waiting for a pack station, and how long the oldest has waited.',
      'code': '''SELECT COUNT(*) AS totes_waiting, MAX(TIMESTAMPDIFF(MINUTE, picked_at, NOW())) AS oldest_min
FROM wave_totes WHERE status = 'picked' AND packed_at IS NULL;''',
      'lang': 'sql'},
     {'text': 'Gate wave release on pack capacity, so the queue cannot grow past what packing can clear.',
      'code': '''// release only what packing can finish before the cut-off
const capacity = await packStations.capacityBefore(cutOff);       // parcels
const waiting = await waveTotes.waiting();
const release = Math.max(0, capacity - waiting);
if (release < 50) { await scheduler.delay(10 * 60_000); return; }   // do not flood the benches''',
      'lang': 'js'},
     {'text': 'Prove it on the next cut-off: zero stranded orders, and idle pickers for a reason that is visible.',
      'code': '''-- before: 40 orders missed the van on 6 of 7 days
-- after:  0 missed, and the wave size follows pack capacity through the day''',
      'lang': 'bash'}],
    'final': 'A queue with a capacity gate instead of a schedule, so the bottleneck moves to where it can be seen rather than to the packing bench at 15:00.'},
   {'title': 'The parcel that was never on the manifest',
    'problem': 'A customer says the parcel never arrived. The courier says it was never handed over. The warehouse says it was packed and labelled. Nobody can prove anything, and the same argument happens twice a week.',
    'steps': [
     {'text': 'Look for the missing evidence: a label printed but no scan at handover.',
      'code': '''SELECT p.awb, p.label_url, p.manifest_id, s.dispatched_at
FROM parcels p JOIN shipments s ON s.id = p.shipment_id
WHERE p.manifest_id IS NULL AND s.dispatched_at IS NOT NULL;''',
      'lang': 'sql'},
     {'text': 'Make the manifest a scanned handover: every parcel scanned into the van, and a count the courier signs.',
      'code': '''UPDATE parcels SET manifest_id = ? WHERE awb = ? AND manifest_id IS NULL;
SELECT COUNT(*) AS parcels_on_manifest FROM parcels WHERE manifest_id = ?;''',
      'lang': 'sql'},
     {'text': 'Refuse to close a manifest while any parcel in the shipment is missing from it.',
      'code': '''const expected = await parcels.forManifest(manifestId);
const scanned = await scans.countManifest(manifestId);
if (scanned !== expected.length) throw new Error(`manifest mismatch: ${scanned}/${expected.length}`);''',
      'lang': 'js'},
     {'text': 'Check the weekly number of disputes, which should fall to the cases with real evidence gaps.',
      'code': '''SELECT COUNT(*) disputes FROM support_tickets
WHERE reason = 'not_received' AND created_at > NOW() - INTERVAL 7 DAY;''',
      'lang': 'sql'}],
    'final': 'A handover that produces evidence at the moment it happens, so a missing parcel is a fact with a timestamp rather than an argument.'}],
  'mistakes': [
   {'title': 'Trusting the stock number without counting',
    'wrong': '''-- the number in the system is treated as the truth, for a year''',
    'right': '''a rolling cycle count by ABC class, with a reason code on every variance''',
    'why': 'Physical stock drifts from the record every time something is picked wrongly, received short, returned or stolen, and the drift is invisible until a customer orders the last unit that does not exist. You find it as a spike in cancelled lines and as a picker who cannot find an item the system swears is in the bin. Count a small set every day, choose the set by velocity, and record the adjustment as a movement with a reason so the process that broke can be found.'},
   {'title': 'Letting a pick be confirmed without a scan',
    'wrong': '''// the confirm button accepts the pick because the picker knows the shelf''',
    'right': '''scan the bin and the item, and refuse the pick when the barcode does not match''',
    'why': 'The scan is the only evidence that the physical act matched the digital one, so without it a wrong pick is recorded as correct and the customer discovers it. You find it as wrong-item returns concentrated on a few bins, and as a scan log with picks that have no item scan. Make the scan a hard requirement at the device, record mismatches, and treat a mismatch rate of exactly zero as a sign the check is being bypassed.'},
   {'title': 'Printing labels before the parcel exists',
    'wrong': '''-- label created when the order is allocated, with a guessed weight''',
    'right': '''label created after packing, with the measured weight and the parcel id as the key''',
    'why': 'The label carries the weight and the service, both guesses until the parcel is packed, and a reprint creates a second AWB for the same parcel in the courier system. You find it as weight disputes, as duplicate shipments, and as a manifest that does not match what was handed over. Create the label after packing, key it on the parcel, and print a replacement only through a flow that reuses the same AWB.'},
   {'title': 'Optimising the pick rate before the slotting',
    'wrong': '''-- pushing pickers to hit 120 lines an hour on a layout with no logic''',
    'right': '''slot fast movers near packing, sort the pick path by the layout, then measure''',
    'why': 'Pick rate is mostly distance, and distance is decided by where the item sits and the order bins are visited, not by how fast anyone walks. You find it as a target that punishes people for a layout they did not choose, and as a warehouse hiring more pickers to cover a problem a trolley could fix. Fix the layout and the path first, then set a rate the current layout can actually sustain.'},
   {'title': 'No exception path for the item that is not there',
    'wrong': '''-- picker cannot find the item, so the tote stays in progress forever''',
    'right': '''a short-pick action that records the missing unit and moves the order on''',
    'why': 'Every warehouse has items that are missing, damaged or in the wrong bin, and without a way to record it the order blocks the wave, the tote occupies a bench, and the picker improvises. You find it as totes stuck in progress, as waves that never close, and as a supervisor cancelling orders by hand at the end of the day. Give the device a short-pick button that writes a movement and triggers the substitute, split or cancel decision.'}],
  'interview': [
   {'q': 'What are the five workflows in a warehouse, in order?',
    'a': 'Receiving against a purchase order, putaway into a bin, picking for an order, packing into a parcel, and dispatch with a manifest. Each one writes an event with device, user and time, because the audit trail is the only way to answer what happened to a unit later. The most common gap is putaway: stock that is received but never put away cannot be picked.'},
   {'q': 'How do you choose a picking method?',
    'a': 'By the arithmetic of distance per line and lines per trip. Many single-line orders favour batching; heavy or awkward items favour zoning; a hard courier cut-off favours waves. I would measure the current lines per hour, the walk distance per line and the number of lines per order, and pick the method the numbers point at rather than the one that sounds advanced.'},
   {'q': 'Why is a scan more valuable than a confirmation button?',
    'a': 'Because it is evidence about the physical world: a barcode that was read, at a time, by a device, against an expected value. A confirmation button is a claim by a person under time pressure. With scans I can refuse a wrong item at the bench, measure mismatch rates, and answer a dispute weeks later. Without them I have an opinion.'},
   {'q': 'How do you keep inventory accurate?',
    'a': 'Cycle counting: count a small set every day, chosen by velocity and ABC class, so the fast movers are counted often and the whole catalogue is covered without closing the warehouse. Every variance gets a reason code, and the correction is a movement with a reason rather than an edited total, so the audit trail survives and the process that broke can be fixed.'},
   {'q': 'What is volumetric weight and why does it matter?',
    'a': 'Couriers bill the greater of actual weight and volumetric weight, which is the carton volume divided by a divisor such as 5000. A box twice the size of the contents can double the bill while weighing the same, so cartonisation, choosing the smallest box that fits with padding, is a direct cost saving and not a cosmetic choice.'},
   {'q': 'How do you handle an item that is missing from its bin?',
    'a': 'A short-pick action on the device that writes a movement and moves the order on, with a decision about substituting, splitting or cancelling. Without it the tote blocks the wave and the picker improvises, which is how wrong items get shipped. The short-pick rate is also a useful signal about stock accuracy.'},
   {'q': 'What does a manifest do?',
    'a': 'It is the list of parcels handed to a courier in one pickup, and it is what both sides scan when something goes missing. The handover should be a scan per parcel, and the manifest should refuse to close while a parcel in the shipment is missing from it, so a lost parcel is a fact with a timestamp rather than an argument.'},
   {'q': 'How would you plan labour for a sale day?',
    'a': 'Backwards from the cut-off: last parcel packed by 15:40, picking done by 15:10, wave released by 14:30, orders allocated by 14:00. Then divide the lines by a sustained rate per picker per hour, which includes breaks and exceptions, and add a buffer for the sale uplift. Planning on the average day is how cut-offs get missed.'},
   {'q': 'What metrics would you put on a warehouse dashboard?',
    'a': 'Lines picked per paid hour, orders shipped against the plan, on-time dispatch against cut-off, wrong-item rate from returns, short-pick rate, scan mismatch rate, cycle count variance by reason, and the age of the oldest tote waiting to pack. Each maps to a decision: labour, layout, accuracy or capacity.'},
   {'q': 'How does a warehouse system talk to the rest of the business?',
    'a': 'Events in both directions, with idempotency: orders in as pick lists with a reference the warehouse can dedupe on, dispatches and tracking out as events keyed by AWB. A synchronous call to a warehouse inside a customer request is how a slow warehouse becomes a slow checkout, and a partner with no idempotency support needs a mapping table on your side.'}],
  'practice': [
   {'task': 'Design the schema for a warehouse that records every stock movement, then write the query for on-hand stock by bin and the query for what to count today.',
    'good': 'Movements with a reason and a reference, on-hand derived as a sum, and a count list chosen by ABC class and time since last count. A good answer explains why the total is never edited directly.'},
   {'task': 'Take a wrong-item complaint rate and find its cause with two queries, then write the rule that prevents it.',
    'good': 'The rate measured by SKU and bin, a physical cause identified, and a scan rule that refuses the pick. A good answer re-measures with the same query afterwards.'},
   {'task': 'Compute the shipping cost difference between one default carton and cartonisation for a week of orders.',
    'good': 'Billed versus actual weight, volumetric weight for the carton in use, the smallest fitting carton per order, and the saving with the damage rate checked. A good answer notices the divisor and the padding.'}],
  'next': [
   ('Shopify docs, fulfillment and fulfillment orders', 'https://shopify.dev/docs/api/admin-graphql/latest/objects/FulfillmentOrder'),
   ('GS1, barcode standards for retail and logistics', 'https://www.gs1.org/standards/barcodes'),
   ('DHL, volumetric weight explained', 'https://www.dhl.com/discover/en-global/ship-with-dhl/volumetric-weight'),
   ('Warehouse Science, slotting and pick path', 'https://www.warehousescience.com/'),
   ('Shiprocket API docs, manifests and labels', 'https://apidocs.shiprocket.in/'),
   ],
}

VIDEOS = {
 'Receiving, putaway, picking, packing, dispatch': {
  'id': 'ZOL3uYZif6o', 'title': 'Processes of Warehousing | Warehouse Processes Explained | Warehouse Processes and Procedures', 'channel': '10 Min For Supply Chain',
  'length': '6:35', 'views': '148K',
  'why': 'Walks the five workflows in order with the document each one produces, which is the map to model before any schema. The most-watched clear overview of warehouse process I found.'},
 'Picking methods: discrete, batch, zone, wave': {
  'id': '9rV19hBveOg', 'title': 'Warehouse Picking Methods Explained | Discrete, Batch, Zone, Wave & Cluster Picking | Pros and Cons', 'channel': '10 Min For Supply Chain',
  'length': '6:57', 'views': '3.2K',
  'why': 'Names all five methods and compares them on the trade that matters, lines per trip against distance per line. Small channel for the topic, and the only video that covers every method in one pass.'},
 'Barcode scans as the source of truth': {
  'id': '0fyfSO-Yw-A', 'title': 'How to Implement a Barcode Inventory System in a Warehouse | Barcode Inventory Management Explained', 'channel': '10 Min For Supply Chain',
  'length': '8:55', 'views': '6.5K',
  'why': 'Goes from label types to what the scan does to the record, which is the chain this concept depends on. Mid-sized channel; the device-side validation rules are on this page.'},
 'Slotting and the pick path': {
  'id': 'Ugl2lHKHRHQ', 'title': 'Types of Warehouse Slotting Strategy – Improving Warehouse Productivity', 'channel': 'Palms Academy',
  'length': '8:30', 'views': '31K',
  'why': 'Explains slotting by velocity and affinity with the productivity effect stated, which is the cheapest win in a warehouse. The pick path sorting itself is a software decision, so the SQL on this page carries that half.'},
 'Packing, cartonisation and dimensional weight': {
  'id': 'LMLG-mv4zZ4', 'title': 'How to Pick the Right Size Box', 'channel': 'Shipping Things',
  'length': '3:28', 'views': '40K',
  'why': 'Three and a half minutes on box size against shipping cost, which is the commercial argument for cartonisation. It does not cover the volumetric divisor, so check your courier contract and use the formula on this page.'},
 'Labels, manifests and courier handover': {
  'id': 'NYi2-r_8jjI', 'title': 'Shiprocket: How to Ship Orders Easily (Complete Guide)', 'channel': 'Shiprocket',
  'length': '2:02', 'views': '42K',
  'why': 'A seller-side walkthrough of generating labels and a manifest, useful for seeing the artefacts and the order they are created in. It is a product demo rather than engineering, so the idempotency rules are on this page.'},
 'Cycle counting and inventory accuracy': {
  'id': 'zlE6OtZLDDc', 'title': 'Warehousing Cycle Count Tutorial: How To Quickly & Accurately Count Physical Inventory', 'channel': 'Racklify',
  'length': '9:05', 'views': '29K',
  'why': 'Shows a count being run and a variance being resolved, which is the part that decides whether accuracy improves. It stops at the count; the reason codes and adjustment movements are on this page.'},
 'Labour planning and the pick rate you can hit': {
  'id': 'IbJwmzCXwn0', 'title': 'Warehouse Labor Planning: Why You Need 13 Pickers, Not 8', 'channel': 'Ops, Worked Out',
  'length': '8:26', 'views': '25',
  'why': 'Works the labour arithmetic out loud, including the difference between the rate on a spreadsheet and the rate on the floor. Almost no audience at all, and it is the only video I found that does the sum rather than the pep talk.'},
}

DIAGRAMS = {"concept": {
 'Receiving, putaway, picking, packing, dispatch': {
  'svg': chain([
   {"t": "Receiving", "s": "checks the delivery against the purchase order", "f": "fails here: short shipments are signed for as complete and the stock never exists"},
   {"t": "Putaway", "s": "assigns a bin and moves the units there", "f": "fails here: the pallet sits by the door, received but unpickable"},
   {"t": "Picking", "s": "walks the pick path, scans bin and item", "f": "fails here: a missing item has no short-pick path, so the tote blocks the wave"},
   {"t": "Packing", "s": "scans every item, chooses a carton, weighs the parcel", "f": "fails here: a wrong item is sealed because nobody scanned it"},
   {"t": "Dispatch", "s": "prints the label, scans the handover, closes the manifest", "f": "fails here: the parcel leaves without a scan and the courier never had it"},
  ]),
  'caption': "Five workflows, and the physical mistake each one is meant to catch.",
  'steps': steps(
   ("Receiving", "checks what arrived against the purchase order and records the difference", "a receipt document with quantities actually delivered", "the delivery is signed as complete, so the shortfall is discovered weeks later when the bin is empty"),
   ("Putaway", "decides the bin using the slotting rules and records the move", "stock movements that make the units pickable", "the pallet stays by the door because no bin was assigned, and the stock exists on paper only"),
   ("Picking", "gives the picker a path-ordered list and requires a scan of bin and item", "picked units in a tote, with a scan trail", "an item is missing from the bin and there is no short-pick action, so the tote sits in progress and the wave cannot close"),
   ("Packing", "scans each item against the order, picks the carton, weighs the parcel", "a sealed parcel with a measured weight", "the item scan is skipped because the picker is fast, and the wrong size goes out in a sealed box"),
   ("Dispatch", "prints the label from the parcel, scans each parcel into the manifest", "a manifest that matches what the courier took", "the parcel is loaded without a scan, and when it goes missing there is no evidence either way"),
  ),
 },
 'Cycle counting and inventory accuracy': {
  'svg': chain([
   {"t": "Pick a count list", "s": "ABC class and days since last count", "f": "fails here: the list is chosen by who is free, so fast movers are never counted"},
   {"t": "Count the bin", "s": "scan the bin, count the units", "f": "fails here: the count is typed from memory at the end of the shift"},
   {"t": "Compare and explain", "s": "variance against the system, with a reason code", "f": "fails here: the number is adjusted with no reason, so the cause is never found"},
   {"t": "Write an adjustment", "s": "a movement with a reason, not an edited total", "f": "fails here: someone edits the total directly and the audit trail is gone"},
   {"t": "Fix the process", "s": "the cause, not the count: a bin, a scan rule, a receiving check", "f": "fails here: the same variance returns next month because only the number was fixed"},
  ]),
  'caption': "The counting loop, and the step most warehouses skip.",
  'steps': steps(
   ("Pick a count list", "chooses which bins to count today by velocity and time since last count", "a list of bins and expected quantities", "the list is chosen by whoever is free, so the fast movers that drift most are counted least"),
   ("Count the bin", "scans the bin and records the physical quantity", "a counted quantity with a device and a user", "the count is entered from memory at the end of the shift, which makes it an estimate rather than a count"),
   ("Compare and explain", "compares the count to the system and requires a reason for the difference", "a variance with a reason code", "the difference is adjusted with no reason, so the pick error or receiving gap that caused it stays in place"),
   ("Write an adjustment", "records the correction as a movement so the history stays intact", "an adjustment movement referencing the count", "someone edits the stock total directly, and the next investigation has nothing to read"),
   ("Fix the process", "changes the bin, the scan rule or the receiving check that caused the drift", "a measurable drop in variance for that class", "only the number is fixed, so the same variance comes back next month and the count becomes a ritual"),
  ),
 },
}, "company": {
 'A 3PL running 20,000 orders a day': {
  'svg': chain([
   {"t": "Order intake", "s": "allocates stock, releases waves by cut-off", "f": "fails here: a wave is released without pack capacity and the benches fill"},
   {"t": "Picking", "s": "path-ordered lists, bin and item scans", "f": "fails here: a missing item has no short-pick path, so the wave stalls"},
   {"t": "Packing", "s": "item scan, cartonisation, measured weight", "f": "fails here: the default carton doubles the billed weight"},
   {"t": "Manifest", "s": "label per parcel, scan at handover", "f": "fails here: labels printed before packing, so weight and service are wrong"},
   {"t": "Accuracy loop", "s": "cycle counts by class, reason-coded adjustments", "f": "fails here: variances are adjusted silently and the same bins drift again"},
  ]),
  'caption': "The daily loop at a fulfilment centre, and where the throughput is actually lost.",
  'steps': steps(
   ("Order intake", "allocates stock and releases waves against the courier cut-off", "pick lists grouped by wave and sorted by pick path", "waves are released on a fixed 20 minute timer instead of on pack capacity, so picked totes queue at the benches"),
   ("Picking", "sends pickers along a path-ordered list and refuses a pick whose barcode does not match", "scanned units in a tote, with a full trail", "one missing item blocks a tote, the tote blocks a bench slot, and the wave cannot close until a supervisor intervenes"),
   ("Packing", "scans every item, chooses the smallest carton, weighs the parcel", "a sealed parcel with a measured weight", "the bench only stocks one carton size, so a 300 gram t-shirt is billed at 2250 grams volumetric"),
   ("Manifest", "creates the label from the packed parcel and scans each parcel at handover", "a manifest the courier signs", "labels are printed at allocation, so the weight is a guess and a reprint creates a second AWB"),
   ("Accuracy loop", "counts a slice of the warehouse daily and records every variance with a reason", "a drift number per SKU class", "variances are adjusted without a reason, so the pick error that caused them is never fixed and the count has to be repeated"),
  ),
 },
}}

COMPANY = [
 {'title': 'A 3PL running 20,000 orders a day',
  'context': 'A third party logistics provider runs two fulfilment centres for forty client brands: 20,000 orders a day at peak, 120 pickers across two shifts, and a client portal that each brand uses to see its own stock and shipments. The engineering team is six people, the WMS is bought, and the custom code is the layer between client systems, the WMS and the couriers. Every incident is a queue, a scan or a manifest.',
  'flow': [
   {'step': 'Orders arrive from each client and are allocated against stock, with a wave released against the courier cut-off and the pack capacity.',
    'code': '''SELECT COUNT(*) INTO @capacity FROM pack_stations WHERE status='open';
INSERT INTO waves (id, warehouse_id, cut_off_at, status)
VALUES (UUID(), ?, ?, 'released');
-- release at most capacity - waiting totes, then wait for the next cycle''',
    'lang': 'sql'},
   {'step': 'Pick lists are path ordered, and the device refuses a pick whose barcode is not the expected SKU.',
    'code': '''SELECT l.sku, l.qty, b.aisle, b.rack, b.level
FROM wave_totes t JOIN order_lines l ON l.order_id=t.order_id
JOIN bins b ON b.sku=l.sku AND b.warehouse_id=?
WHERE t.wave_id=? AND t.picker_id=?
ORDER BY b.aisle, b.rack, b.level;''',
    'lang': 'sql'},
   {'step': 'Packing scans every item and asks for the smallest carton, then weighs the parcel before the label exists.',
    'code': '''SELECT id, volume_cm3 FROM cartons
WHERE volume_cm3 >= ? * 1.15 AND max_weight_g >= ? ORDER BY volume_cm3 ASC LIMIT 1;''',
    'lang': 'sql'},
   {'step': 'The label is created from the packed parcel with the parcel id as the courier idempotency key, and the manifest is closed by scanning.',
    'code': '''const label = await courier.createLabel({
  reference: parcel.id, weight_g: parcel.measuredWeightG, service, to: address,
}, { idempotencyKey: `label:${parcel.id}` });''',
    'lang': 'js'},
   {'step': 'Cycle counts run daily on a slice chosen by class, and every variance is an adjustment with a reason.',
    'code': '''INSERT INTO stock_movements (sku, warehouse_id, bin_id, qty, reason, ref_type, ref_id, user_id)
VALUES (?, ?, ?, ?, 'adjust', 'count', ?, ?);
-- and a weekly report of variance by reason, which is the actual product of the count''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'A client brand missed its 4pm cut-off for three days in a row',
    'why': 'Waves were released on a fixed timer regardless of how many totes were already waiting to pack, so picked totes filled every bench by 15:00 and pickers stood idle while the queue grew. The bottleneck was capacity, and the schedule ignored it.',
    'fix': 'Wave release is now gated on pack capacity minus totes waiting, checked every ten minutes. The missed cut-off count went to zero, and idle time became visible as a deliberate wait rather than a mystery.'},
   {'what': 'Wrong-item returns at 3.8 percent for one client, concentrated in three SKUs',
    'why': 'Three variants of the same product shared one bin, the bin label named the style but not the size, and the device allowed a pick to be confirmed without an item scan. Pickers picked the right style and the wrong size.',
    'fix': 'One SKU per bin, size on the label, and a hard item scan that refuses a barcode mismatch. The return rate fell to 0.6 percent in two weeks, measured by the same query against returns.'},
   {'what': 'Forty parcels a week billed at double the expected weight',
    'why': 'Every bench stocked only the medium carton, so a 300 gram t-shirt shipped in a box that billed 2250 grams volumetric, and nobody looked at billed against actual weight.',
    'fix': 'Cartonisation by item volume, two more carton sizes at each bench, and a weekly report of billed versus measured weight by client. Cost per parcel fell by about a third with no change in damage claims.'}],
  'question': 'If your pick rate dropped 15 percent overnight, which number would you look at first: the rate, the walk distance, or the queue at packing?'},
 {'title': 'A dark store for ten minute delivery',
  'context': 'A quick commerce operator runs 40 dark stores, each about 2,500 SKUs in 3,000 square feet, promising delivery in ten minutes. A picker receives an order on a handheld, walks the store, and hands the bag to a rider. There is no wave, no manifest and no packing bench: the store is the warehouse, the bag is the parcel, and the entire system has about four minutes of pick time to work with.',
  'flow': [
   {'step': 'Orders arrive continuously and are assigned to the nearest store with every line in stock, not to a wave.',
    'code': '''SELECT store_id, COUNT(*) AS missing
FROM order_lines l LEFT JOIN store_stock s ON s.store_id=? AND s.sku=l.sku AND s.available>0
WHERE l.order_id=? AND s.sku IS NULL GROUP BY store_id;
-- zero missing rows is the condition to accept the order at this store''',
    'lang': 'sql'},
   {'step': 'The pick list is ordered by the store layout, which is arranged by velocity rather than by category.',
    'code': '''SELECT l.sku, l.qty, p.aisle, p.shelf, p.position
FROM order_lines l JOIN store_positions p ON p.sku=l.sku AND p.store_id=?
WHERE l.order_id=? ORDER BY p.aisle, p.shelf, p.position;''',
    'lang': 'sql'},
   {'step': 'Every item is scanned into the bag, and a missing item is a substitution or a partial refund decided in seconds.',
    'code': '''-- the pick is a scan against the order line, not a checklist tick
INSERT INTO scans (id, device_id, user_id, kind, barcode, expected, result, scanned_at)
VALUES (?, ?, ?, 'item', ?, ?, ?, NOW(3));''',
    'lang': 'sql'},
   {'step': 'Stock is decremented at pick, not at order, and a nightly count reconciles the shelf against the system.',
    'code': '''UPDATE store_stock SET available = available - 1 WHERE store_id=? AND sku=? AND available > 0;
-- 0 rows affected means the shelf was already empty: mark unavailable and re-route the order''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Orders accepted and then cancelled five minutes later, at 4 percent of volume',
    'why': 'Stock was checked at the moment of ordering but decremented at pick, so two orders for the last unit were both accepted. The second picker found an empty shelf and the order had to be cancelled after the customer was told it was coming.',
    'fix': 'Decrement on pick with a conditional update, and reserve at accept for the lines that matter. The cancellation rate fell to under 1 percent, and the store now re-routes an order to the next store when a reservation fails.'},
   {'what': 'Pick times drifting from 3 to 6 minutes over a month',
    'why': 'New SKUs were slotted wherever there was space, so the fastest movers ended up at the back of the store. The layout was organised by category, which is how a customer shops, not by velocity, which is how a picker works.',
    'fix': 'Re-slotted by velocity with a weekly review of the top 200 SKUs, and the pick list sorted by physical position. Pick time came back under four minutes, and the store manager now sees walk distance per order.'},
   {'what': 'Stock accuracy at 92 percent, with popular items always wrong',
    'why': 'There was no cycle count at all. Stock was corrected only when a picker reported an empty shelf, which meant the system was always behind reality for exactly the items that mattered.',
    'fix': 'A daily count of the top 50 SKUs during the quiet hour, with a variance reason and an adjustment movement, plus a hard scan on every pick so a wrong item is caught at the shelf rather than by the customer.'}],
  'question': 'In a ten minute promise, which is more expensive: a stock-out you did not predict, or a pick that takes ninety seconds longer?'}]

PROJECTS = [
 {'title': 'A warehouse flow you can audit',
  'brief': 'Build the five workflows with a movement ledger: receive against a purchase order, putaway to a bin, pick with scans, pack with cartonisation, dispatch with a manifest. Then break it deliberately: skip a scan, short-pick an item, print a label twice.',
  'time': '8 hours',
  'stack': 'Node 22, MySQL, a fake handheld API, a fake courier',
  'steps': [
   {'text': 'Start with the movement ledger, and make on-hand stock a sum rather than a column.',
    'code': '''CREATE TABLE stock_movements (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, sku VARCHAR(64) NOT NULL,
  warehouse_id INT NOT NULL, bin_id INT NULL, qty INT NOT NULL,
  reason ENUM('receipt','putaway','pick','adjust','return','damage') NOT NULL,
  ref_type VARCHAR(32) NOT NULL, ref_id VARCHAR(64) NOT NULL,
  device_id VARCHAR(32) NULL, user_id INT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3));''',
    'lang': 'sql'},
   {'text': 'Write the pick endpoint so it refuses a barcode mismatch and records the refusal.',
    'code': '''if (body.barcode !== line.sku_barcode) {
  await scans.record({ ...body, result: "mismatch" });
  return res.status(409).json({ code: "wrong_item", expected: line.sku });
}
await movements.pick({ sku: line.sku, qty: line.qty, ref: orderId });''',
    'lang': 'js'},
   {'text': 'Add the short-pick path, then run an order with a missing item and check the wave still closes.',
    'code': '''await movements.shortPick({ sku, qty: missing, ref: orderId, reason: "not_found" });
await orders.flagException(orderId, "short_pick");''',
    'lang': 'js'},
   {'text': 'Print a label twice and prove the second call returns the first AWB instead of creating a new one.',
    'code': '''curl -s -X POST localhost:3000/parcels/1/label; curl -s -X POST localhost:3000/parcels/1/label
# same awb both times, one shipment at the fake courier''',
    'lang': 'bash'}],
  'done': ['On-hand stock that can only change through a movement',
           'A pick that refuses a wrong barcode and records the refusal',
           'A short pick that does not block the wave',
           'One AWB from two label requests',
           'A manifest that refuses to close with a parcel missing']},
 {'title': 'Cartonisation and the shipping bill',
  'brief': 'Take a week of orders, compute the billed weight for a single default carton, then implement cartonisation and compute it again. Show the saving and check the damage rate did not move.',
  'time': '4 hours',
  'stack': 'MySQL, Node, a small carton table, real product dimensions',
  'steps': [
   {'text': 'Model cartons and product dimensions, and compute volumetric weight with the divisor your courier uses.',
    'code': '''-- volumetric_g = L * W * H / divisor * 1000, divisor 5000 for most air freight
SELECT p.sku, p.length_cm, p.width_cm, p.height_cm,
       (p.length_cm*p.width_cm*p.height_cm)/5000.0*1000 AS volumetric_g
FROM products p WHERE p.sku = ?;''',
    'lang': 'sql'},
   {'text': 'Compute the default carton bill for a week of real orders, and store it as the baseline.',
    'code': '''SELECT COUNT(*) orders, ROUND(AVG(2250)) avg_billed_g, ROUND(AVG(62)) avg_cost
FROM orders WHERE created_at BETWEEN ? AND ?;''',
    'lang': 'sql'},
   {'text': 'Implement the smallest fitting carton with 15 percent padding, then recompute.',
    'code': '''SELECT c.id, c.volume_cm3, c.max_weight_g FROM cartons c
WHERE c.volume_cm3 >= ? * 1.15 AND c.max_weight_g >= ?
ORDER BY c.volume_cm3 ASC LIMIT 1;''',
    'lang': 'sql'},
   {'text': 'Compare cost per order and damage rate side by side, because a saving that raises returns is not a saving.',
    'code': '''-- before: 2250 g average billed, 62 rupees
-- after:  900 g average billed, 41 rupees
-- damage claims: unchanged at 0.2 percent''',
    'lang': 'bash'}],
  'done': ['A carton table and a fitting rule with padding',
           'Billed weight computed for both strategies over the same orders',
           'Cost per order before and after, with the damage rate next to it',
           'A note on the courier divisor you used and where it came from']},
 {'title': 'A cycle count that fixes the process',
  'brief': 'Run a cycle count programme for a simulated warehouse: pick the day list by ABC class, count, record variances with reason codes, and produce the weekly report that says which process to fix.',
  'time': '5 hours',
  'stack': 'MySQL, Node, a seed script that plants a known drift',
  'steps': [
   {'text': 'Seed the warehouse with a known drift: pick errors on three bins, a receiving shortfall on two SKUs, and returns not put away.',
    'code': '''-- planted: bin A-12 is short by 4 units, B-03 has 2 extra, SKU X was received 10 short
INSERT INTO stock_movements (sku, warehouse_id, bin_id, qty, reason, ref_type, ref_id)
VALUES ('SKU-1', 1, 12, -4, 'adjust', 'seed', 'drift-1');''',
    'lang': 'sql'},
   {'text': 'Generate the count list by class and recency, and cap it so a shift can finish it.',
    'code': '''SELECT b.sku, b.bin_id FROM bins b JOIN skus s ON s.sku=b.sku
WHERE b.last_counted_at IS NULL OR b.last_counted_at < NOW() - INTERVAL
  CASE s.abc_class WHEN 'A' THEN 30 WHEN 'B' THEN 90 ELSE 180 END DAY
ORDER BY s.abc_class, b.last_counted_at LIMIT 50;''',
    'lang': 'sql'},
   {'text': 'Record counts and variances with reason codes, then find the planted cases in the report.',
    'code': '''SELECT reason, COUNT(*) variances, SUM(ABS(qty)) units
FROM stock_movements WHERE reason='adjust' AND created_at > NOW() - INTERVAL 7 DAY
GROUP BY reason;''',
    'lang': 'sql'},
   {'text': 'Write the weekly report: variance by reason, by bin and by picker, which is what turns a count into a fix.',
    'code': '''SELECT b.bin_id, COUNT(*) variances FROM stock_movements m
JOIN bins b ON b.bin_id=m.bin_id
WHERE m.reason='adjust' AND m.created_at > NOW() - INTERVAL 30 DAY
GROUP BY b.bin_id ORDER BY variances DESC LIMIT 10;''',
      'lang': 'sql'}],
  'done': ['A count list a shift can actually finish',
           'Every variance with a reason code, and an adjustment movement rather than an edited total',
           'The planted drift found, including which bins cause it',
           'A weekly report that names the process to fix, not just the number']}]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "fundamentals", "practical", "fundamentals",
 "debugging", "practical", "system design", "debugging", "practical"]
