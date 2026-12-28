# -*- coding: utf-8 -*-
"""Deep page: Fulfilment systems."""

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
     {
      'name': 'Receiving, putaway, picking, packing, dispatch',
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
      'lang': 'sql',
     },
     {
      'name': 'Picking methods: discrete, batch, zone, wave',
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
      'lang': 'sql',
     },
     {
      'name': 'Barcode scans as the source of truth',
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
      'lang': 'js',
     },
     {
      'name': 'Slotting and the pick path',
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
      'lang': 'sql',
     },
     {
      'name': 'Packing, cartonisation and dimensional weight',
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
      'lang': 'sql',
     },
     {
      'name': 'Labels, manifests and courier handover',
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
      'lang': 'sql',
     },
     {
      'name': 'Cycle counting and inventory accuracy',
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
      'lang': 'sql',
     },
     {
      'name': 'Labour planning and the pick rate you can hit',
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
      'lang': 'sql',
     },
     {
      'name': 'Multi-warehouse allocation: which building ships the order',
      'body': 'The moment there is more than one warehouse, every order needs an allocation decision, and the naive answer, the warehouse with the stock, is usually the wrong one. The decision is a cost function over five inputs: whether the stock is available and not already promised to another order, the distance and service level to the customer, the split cost of shipping from two places instead of one, the handling capacity at each site today, and the tax or customs consequences of shipping across a border. In practice it is a ranked candidate list rather than an optimisation: filter to warehouses with available stock inside the promised service level, score the remainder by landed cost plus a penalty for splitting, and pick the best, then write the allocation as a reservation so the stock cannot be sold twice. The failure that matters is deciding twice: an order allocated in the checkout path and again in the fulfilment job will allocate two different warehouses unless the first decision is persisted and respected.',
      'code': '''-- allocation candidates, scored, with the split penalty made explicit
WITH candidates AS (
  SELECT o.id AS order_id,
         w.id AS warehouse_id,
         SUM(s.available_qty) AS available,
         w.distance_km,
         w.service_days,
         w.pick_cost + (w.distance_km * 0.012) AS ship_cost
    FROM orders o
    JOIN stock_available s ON s.sku IN (SELECT sku FROM order_lines WHERE order_id = o.id)
    JOIN warehouses w ON w.id = s.warehouse_id
   WHERE s.available_qty > 0
   GROUP BY o.id, w.id, w.distance_km, w.service_days, w.pick_cost
)
SELECT order_id, warehouse_id, available, ship_cost,
       ship_cost + CASE WHEN available < (SELECT SUM(qty) FROM order_lines WHERE order_id = candidates.order_id)
                        THEN 4.50 ELSE 0 END AS score,   -- split penalty
       ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ship_cost, service_days) AS rank
  FROM candidates
 WHERE service_days <= (SELECT promised_days FROM orders WHERE id = candidates.order_id);

-- the winner becomes a reservation, so the next order cannot promise the same units
INSERT INTO stock_reservations (order_id, warehouse_id, sku, qty)
SELECT 4471, 2, 'SKU-1', 1;''',
      'lang': 'sql',
     },
     {
      'name': 'Oversell prevention: the reservation, not the stock count',
      'body': 'An oversell is not a counting error, it is a concurrency error: two orders read the same available quantity and both decide they can have it. The fix is to never sell from a number you read, but from a write that succeeds or fails atomically. That means a reservation row with a unique constraint or a conditional update, so the database decides the race rather than the application. `UPDATE stock SET reserved = reserved + 1 WHERE sku = \'SKU-1\' AND on_hand - reserved >= 1` is the whole mechanism: if it affects zero rows, there is nothing to sell, and the order takes the backorder or the cancellation path. Three supporting rules make it hold. Reservations expire, or a crashed checkout holds stock forever, so they carry a `expires_at` and a job releases them. The available number shown on the product page is advisory and may be stale, which is why the failure is a clean "out of stock" at checkout rather than a confirmation followed by an apology. And every release path, cancellation, payment failure and timeout, goes through the same table so the arithmetic has one owner.',
      'code': '''-- the reservation is the write that decides the race
BEGIN;

UPDATE stock
   SET reserved = reserved + 1
 WHERE sku = 'SKU-1'
   AND warehouse_id = 2
   AND on_hand - reserved >= 1;          -- zero rows affected means no stock, not an error

-- check ROW_COUNT() / cursor.rowcount here; if 0, roll back and take the backorder path

INSERT INTO stock_reservations (order_id, sku, warehouse_id, qty, expires_at)
VALUES (4471, 'SKU-1', 2, 1, NOW() + INTERVAL 15 MINUTE);

COMMIT;

-- and the release, which every failure path shares
UPDATE stock s
  JOIN stock_reservations r ON r.sku = s.sku AND r.warehouse_id = s.warehouse_id
   SET s.reserved = s.reserved - r.qty
 WHERE r.order_id = 4471 AND r.released_at IS NULL;

UPDATE stock_reservations SET released_at = NOW() WHERE order_id = 4471 AND released_at IS NULL;''',
      'lang': 'sql',
     },
     {
      'name': 'Carrier rate shopping: quoting and buying are different calls',
      'body': "Rate shopping asks several carriers what a shipment would cost, then buys one label from the winner, and the two calls are not the same operation. A quote is cheap and can be repeated: it takes the origin, the destination, the weight and dimensions, the service level and the declared value, and returns a price and a delivery promise per carrier service. A label purchase is a financial commitment with an id that must be idempotent, because a retried purchase is a second label and a real charge. Three rules follow. Cache quotes for a short window, since a checkout page that re-quotes on every keystroke is a rate-limited API and a slow page. Choose on landed cost and promise, not on price alone, because the cheapest service that misses the promised date costs more in support than it saves. And buy with an idempotency key derived from the shipment, then store the carrier's label id and tracking number against the shipment, so a reprint is a lookup rather than a repurchase.",
      'code': '''// one quote call, one purchase call, and the key that makes the purchase safe
async function quoteShipment(shipment) {
  const rates = await Promise.all(shipment.carriers.map((carrier) =>
    carrier.quote({
      from: shipment.originPostcode,
      to: shipment.destinationPostcode,
      weightKg: shipment.billableWeightKg,
      dimsCm: shipment.dims,
      service: shipment.serviceLevel,
    })
  ));
  return rates
    .filter((r) => r.deliveryDays <= shipment.promisedDays)
    .sort((a, b) => a.totalCost - b.totalCost);
}

async function buyLabel(shipment, rate) {
  const idempotencyKey = `label:${shipment.id}:${rate.carrier}:${rate.service}`;
  const label = await rate.carrier.buy({
    rateId: rate.id,
    idempotencyKey,                       // a retry returns the same label
    reference: shipment.orderId,
  });
  await db.shipments.update(shipment.id, {
    carrier: rate.carrier,
    service: rate.service,
    labelId: label.id,
    trackingNumber: label.trackingNumber,
    cost: label.cost,
  });
  return label;
}''',
      'lang': 'js',
     },
     {
      'name': 'Returns and RMA: the reverse pipeline is a second warehouse',
      'body': "A return is a receipt, a quality decision and a disposition, and treating it as a refund with a courier label attached is how the inventory stops matching reality. The flow: the customer requests a return against an order line, the system issues an RMA with a reason code and an authorised quantity, the parcel arrives and is received against that RMA, an inspection decides the grade, and the disposition decides where it goes: back to sellable stock, to refurbishment, to a liquidator, or to scrap. Each of those is a stock movement with a reason, which is what keeps the accounting honest. Three details that decide whether it works. The RMA limits what can come back, so a customer cannot return five when they bought two. The refund is triggered by the receipt and the inspection, not by the request, or the money leaves before the goods arrive. And the return window and reason code are business rules with money attached, so they belong in configuration with an audit trail rather than in a support agent's judgement.",
      'code': '''-- the return, from authorisation to disposition, as rows rather than statuses
INSERT INTO returns (rma_number, order_id, order_line_id, qty_authorised, reason_code, expires_at)
VALUES ('RMA-8842', 4471, 991, 1, 'damaged_on_arrival', NOW() + INTERVAL 14 DAY);

-- receiving: the goods come back against the RMA, not against the order
INSERT INTO returns_receipts (rma_number, qty_received, received_at, received_by)
VALUES ('RMA-8842', 1, NOW(), 'wh-2-receiving');

-- inspection and disposition, which is where the inventory actually moves
UPDATE returns
   SET grade = 'B', disposition = 'refurbish', inspected_at = NOW()
 WHERE rma_number = 'RMA-8842';

INSERT INTO stock_movements (sku, warehouse_id, bin_id, qty, reason, reference)
VALUES ('SKU-1', 2, NULL, 1, 'return', 'RMA-8842');

-- the refund follows the inspection, not the request
INSERT INTO refunds (order_id, amount, reason, reference)
SELECT order_id, 1299, 'return_received', 'RMA-8842' FROM returns WHERE rma_number = 'RMA-8842';''',
      'lang': 'sql',
     },
     {
      'name': 'Split shipments and backorders: one order, several parcels',
      'body': 'An order with three lines that live in two warehouses, one of them out of stock, has to become a plan rather than a status. The model is one order with several shipments, each with its own lines, its own label and its own tracking, and the order\'s status is derived from its shipments rather than set directly. That derivation is the part that goes wrong: an order marked shipped because one parcel left, while the second is on backorder, is a support ticket and a refund request. So the order status is a projection, computed from the shipments, and it has states for partially shipped and partially backordered. Backorders need their own record with a promise date and a queue position, because a customer will ask when, and "we do not know" is the answer that loses the sale. And the customer communication has to be per shipment, since two parcels arriving on different days with one tracking number is how a delivery looks lost.',
      'code': '''-- the order status is derived, never set by hand
CREATE VIEW order_status AS
SELECT o.id AS order_id,
       COUNT(s.id) AS shipments,
       SUM(s.qty) AS units_shipped,
       SUM(o2.qty) AS units_ordered,
       CASE
         WHEN SUM(s.qty) = SUM(o2.qty) THEN 'shipped'
         WHEN SUM(s.qty) > 0 THEN 'partially_shipped'
         WHEN EXISTS (SELECT 1 FROM backorders b WHERE b.order_id = o.id AND b.fulfilled_at IS NULL)
           THEN 'backordered'
         ELSE 'allocated'
       END AS status
  FROM orders o
  JOIN order_lines o2 ON o2.order_id = o.id
  LEFT JOIN shipment_lines s ON s.order_line_id = o2.id
 GROUP BY o.id;

-- a backorder carries a date and a position, because "when" is the question
INSERT INTO backorders (order_id, sku, qty, promised_date, queue_position)
VALUES (4471, 'SKU-9', 1, DATE_ADD(CURDATE(), INTERVAL 6 DAY),
        (SELECT COUNT(*) + 1 FROM backorders WHERE sku = 'SKU-9' AND fulfilled_at IS NULL));

-- and each shipment gets its own notification, not one for the order
INSERT INTO notifications (order_id, shipment_id, template, send_at)
VALUES (4471, 5521, 'shipment_dispatched', NOW());''',
      'lang': 'sql',
     },
     {
      'name': 'Tracking and notification: the events that stop the phone calls',
      'body': 'Most "where is my order" contacts are caused by a missing notification rather than a slow parcel, so the tracking pipeline is a product feature with a support cost attached. The mechanics: the carrier emits scan events, a webhook or a poll brings them in, they are normalised into your own event vocabulary because every carrier names things differently, and each event updates the shipment and may trigger a customer message. Three rules make it trustworthy. Events arrive out of order and duplicated, so the shipment\'s state is derived from the highest-priority event with a timestamp, not from the last webhook to land. The customer message is sent on a state change, not on every scan, or a parcel that passes six hubs sends six emails. And the exceptions are the valuable part: a delivery attempt that failed, a parcel held at customs, a scan gap longer than the service level, which is the point where a proactive message saves a call. That last one needs a job that looks for silence, because the carrier does not send an event for a parcel that stopped moving.',
      'code': '''// normalise every carrier into one vocabulary, then derive the state
const STATE_RANK = { created: 1, picked_up: 2, in_transit: 3, out_for_delivery: 4, delivered: 5 };

function applyScan(shipment, scan) {
  const normalised = {
    state: mapCarrierState(scan.carrierCode),   // 'OFD' and 'out-for-delivery' become one thing
    at: new Date(scan.timestamp),
    raw: scan,
  };
  const current = shipment.state || 'created';
  const isNewer = STATE_RANK[normalised.state] > STATE_RANK[current] && normalised.at >= shipment.lastScanAt;
  if (!isNewer) return { changed: false, shipment };          // out of order or duplicate

  return {
    changed: true,
    shipment: { ...shipment, state: normalised.state, lastScanAt: normalised.at },
    notify: normalised.state === 'out_for_delivery' || normalised.state === 'delivered',
  };
}

// the exception the carrier never tells you about: a scan gap
function staleShipments(shipments, now = Date.now()) {
  return shipments.filter((s) =>
    s.state === 'in_transit' && now - new Date(s.lastScanAt).getTime() > 72 * 3600 * 1000
  );
}''',
      'lang': 'js',
     },
     {
      'name': 'WMS and ERP integration: who owns which number',
      'body': 'The warehouse system and the ERP both believe they own inventory, and the integration is mostly about deciding which one is right. The split that works: the ERP owns the financial and planning view, the purchase order, the valuation and the demand forecast, while the WMS owns the physical truth, what is on which shelf and what moved today. Then the messages have one direction each. The ERP sends orders and expected receipts; the WMS sends confirmations and stock movements; and the reconciliation is a scheduled comparison of the two with an exception list, not an assumption that they agree. Three integration facts decide whether it survives. Messages are idempotent and carry a business key, so a retried receipt does not double the stock. The interfaces are asynchronous, because a WMS that is down must not stop order capture. And every message is stored with its payload and its result, because when the numbers disagree the only useful artefact is the exact message that caused it.',
      'code': '''-- the integration log is the debugging tool, not the afterthought
CREATE TABLE iface_messages (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  direction ENUM('erp_to_wms','wms_to_erp') NOT NULL,
  message_type VARCHAR(64) NOT NULL,        -- 'goods_receipt', 'order_confirm', 'stock_adjust'
  business_key VARCHAR(128) NOT NULL,       -- the idempotency key, from the source
  payload JSON NOT NULL,
  status ENUM('received','applied','rejected') NOT NULL,
  error TEXT NULL,
  received_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_business (direction, message_type, business_key)
);

-- a retried message is a no-op, not a second receipt
INSERT INTO iface_messages (direction, message_type, business_key, payload, status)
VALUES ('wms_to_erp', 'goods_receipt', 'GRN-7781', '{"sku":"SKU-1","qty":40}', 'received')
ON DUPLICATE KEY UPDATE id = id;

-- the reconciliation that finds the disagreement before finance does
SELECT w.sku, w.qty_on_hand AS wms, e.qty_on_hand AS erp, w.qty_on_hand - e.qty_on_hand AS delta
  FROM wms_stock w
  JOIN erp_stock e ON e.sku = w.sku AND e.warehouse_id = w.warehouse_id
 WHERE w.qty_on_hand <> e.qty_on_hand
 ORDER BY ABS(w.qty_on_hand - e.qty_on_hand) DESC;''',
      'lang': 'sql',
     },
     {
      'name': 'Cost per order: the number that decides the carrier contract',
      'body': 'Cost per order is the number the business argues about, and it is assembled from five parts that live in different systems: the pick and pack labour, the packaging, the carrier charge including surcharges, the payment fee, and the returns provision for that category. The reason to model it per order rather than per month is that averages hide the orders that lose money: a two-item order shipped in a big box across the country can cost more than it earns, and the monthly number never shows it. Dimensional weight is the usual culprit, since carriers bill the greater of actual and volumetric weight, so a light bulky item is charged as if it were heavy. The practical output is a table of orders with their cost components and a flag for the ones above a threshold, reviewed weekly, because that is the list that changes packaging, slotting and the carrier mix.',
      'code': '''-- cost per order, from the components that already exist
WITH labour AS (
  SELECT order_id, SUM(minutes) * 0.35 AS labour_cost       -- pick + pack, at a loaded rate
    FROM pick_scans GROUP BY order_id
), packaging AS (
  SELECT order_id, SUM(carton_cost + dunnage_cost) AS pack_cost
    FROM packing_records GROUP BY order_id
), shipping AS (
  SELECT order_id, SUM(carrier_cost + surcharge) AS ship_cost
    FROM shipments GROUP BY order_id
)
SELECT o.id AS order_id,
       o.revenue,
       COALESCE(l.labour_cost, 0) AS labour,
       COALESCE(p.pack_cost, 0) AS packaging,
       COALESCE(s.ship_cost, 0) AS shipping,
       o.payment_fee,
       o.revenue - (COALESCE(l.labour_cost,0) + COALESCE(p.pack_cost,0)
                    + COALESCE(s.ship_cost,0) + o.payment_fee) AS contribution,
       CASE WHEN o.revenue - (COALESCE(l.labour_cost,0) + COALESCE(p.pack_cost,0)
                    + COALESCE(s.ship_cost,0) + o.payment_fee) < 0 THEN 1 ELSE 0 END AS loss_making
  FROM orders o
  LEFT JOIN labour l ON l.order_id = o.id
  LEFT JOIN packaging p ON p.order_id = o.id
  LEFT JOIN shipping s ON s.order_id = o.id
 ORDER BY contribution ASC
 LIMIT 100;''',
      'lang': 'sql',
     },
    ],
    'worked': [
     {
      'title': 'The 4 percent that turned out to be a shelf',
      'problem': 'Wrong-item complaints sit at 4 percent for a month. The pickers blame the system, the system shows every pick confirmed, and the manager wants a second check at packing. The scan log says every pick was scanned against the right barcode.',
      'steps': [
       {
        'text': 'Measure where the errors come from, by SKU and by bin, before changing anything.',
        'code': '''SELECT l.sku, b.bin_id, COUNT(*) AS wrong_items
FROM returns r JOIN order_lines l ON l.id = r.order_line_id
JOIN bins b ON b.sku = l.sku
WHERE r.reason = 'wrong_item' AND r.created_at > NOW() - INTERVAL 30 DAY
GROUP BY l.sku, b.bin_id ORDER BY wrong_items DESC LIMIT 10;''',
        'lang': 'sql',
       },
       {
        'text': 'Find the pattern: three SKUs that look identical share one shelf, and the bin label names the style, not the size.',
        'code': '''SELECT bin_id, GROUP_CONCAT(sku) AS skus FROM bins
GROUP BY bin_id HAVING COUNT(*) > 1;''',
        'lang': 'sql',
       },
       {
        'text': 'Fix the physical world first: one SKU per bin, size in the bin label, and the barcode on the item rather than on the shelf.',
        'code': '''// the system side of the same fix: refuse a pick whose barcode is not this line's SKU
if (scannedBarcode !== line.sku_barcode) {
  await scans.record({ kind: "item", barcode: scannedBarcode, expected: line.sku_barcode, result: "mismatch" });
  return device.show("Wrong item: " + line.sku);
}''',
        'lang': 'js',
       },
       {
        'text': 'Re-measure the same query after two weeks, which is the only proof that matters.',
        'code': '''SELECT ROUND(100 * SUM(reason='wrong_item') / COUNT(*), 2) AS pct
FROM returns WHERE created_at > NOW() - INTERVAL 14 DAY;
-- before: 4.1 percent of orders had a wrong item
-- after:  0.6 percent, and the rest are single-bin picking errors''',
        'lang': 'sql',
       },
      ],
      'final': 'An error rate traced to a shelf rather than to people, fixed by changing the physical layout and the scan rule, and proved with the same query afterwards.',
     },
     {
      'title': 'The box that cost sixty rupees an order',
      'problem': 'Shipping cost per order is 40 percent above plan. Courier rates have not changed. Every order ships in the same medium carton because that is the only size at the packing station.',
      'steps': [
       {
        'text': 'Compare billed weight against actual weight for a week, which is where the difference hides.',
        'code': '''SELECT courier, ROUND(AVG(billed_weight_g)) billed, ROUND(AVG(measured_weight_g)) actual,
       ROUND(AVG(billed_weight_g) - AVG(measured_weight_g)) AS gap_g
FROM shipments WHERE dispatched_at > NOW() - INTERVAL 7 DAY GROUP BY courier;''',
        'lang': 'sql',
       },
       {
        'text': 'Compute volumetric weight for the carton in use and see the multiplier.',
        'code': '''-- 30 x 25 x 15 cm carton, divisor 5000
SELECT (30 * 25 * 15) / 5000.0 * 1000 AS volumetric_g;   -- 2250 g billed for a 300 g t-shirt''',
        'lang': 'sql',
       },
       {
        'text': 'Add cartonisation: choose the smallest carton that fits the picked items, and stock that size at the bench.',
        'code': '''SELECT c.id, c.volume_cm3 FROM cartons c
WHERE c.volume_cm3 >= ? * 1.15 AND c.max_weight_g >= ?
ORDER BY c.volume_cm3 ASC LIMIT 1;''',
        'lang': 'sql',
       },
       {
        'text': 'Measure cost per order again, and check the new box did not raise damage claims.',
        'code': '''-- before: billed 2250 g average, 62 rupees per order
-- after:  billed 900 g average, 41 rupees per order
-- damage claims: 0.2 percent before, 0.2 percent after''',
        'lang': 'bash',
       },
      ],
      'final': 'A cost problem solved by a packing rule rather than a rate negotiation, with the damage rate checked so the saving is real.',
     },
     {
      'title': 'The wave that left forty orders stranded',
      'problem': 'Every day at 15:00 the packing benches fill with totes and stop. Forty orders miss the 16:00 van, pickers stand idle, and the supervisor releases another wave to keep them busy, which makes it worse.',
      'steps': [
       {
        'text': 'Measure the bottleneck rather than the symptom: picks completed per 10 minutes against packs completed.',
        'code': '''SELECT DATE_FORMAT(scanned_at, '%H:%i') slot,
       SUM(kind='item' AND result='ok') picks,
       SUM(kind='parcel' AND result='ok') packs
FROM scans WHERE scanned_at > NOW() - INTERVAL 1 DAY
GROUP BY slot ORDER BY slot DESC LIMIT 12;''',
        'lang': 'sql',
       },
       {
        'text': 'Confirm the queue: totes waiting for a pack station, and how long the oldest has waited.',
        'code': '''SELECT COUNT(*) AS totes_waiting, MAX(TIMESTAMPDIFF(MINUTE, picked_at, NOW())) AS oldest_min
FROM wave_totes WHERE status = 'picked' AND packed_at IS NULL;''',
        'lang': 'sql',
       },
       {
        'text': 'Gate wave release on pack capacity, so the queue cannot grow past what packing can clear.',
        'code': '''// release only what packing can finish before the cut-off
const capacity = await packStations.capacityBefore(cutOff);       // parcels
const waiting = await waveTotes.waiting();
const release = Math.max(0, capacity - waiting);
if (release < 50) { await scheduler.delay(10 * 60_000); return; }   // do not flood the benches''',
        'lang': 'js',
       },
       {
        'text': 'Prove it on the next cut-off: zero stranded orders, and idle pickers for a reason that is visible.',
        'code': '''-- before: 40 orders missed the van on 6 of 7 days
-- after:  0 missed, and the wave size follows pack capacity through the day''',
        'lang': 'bash',
       },
      ],
      'final': 'A queue with a capacity gate instead of a schedule, so the bottleneck moves to where it can be seen rather than to the packing bench at 15:00.',
     },
     {
      'title': 'The parcel that was never on the manifest',
      'problem': 'A customer says the parcel never arrived. The courier says it was never handed over. The warehouse says it was packed and labelled. Nobody can prove anything, and the same argument happens twice a week.',
      'steps': [
       {
        'text': 'Look for the missing evidence: a label printed but no scan at handover.',
        'code': '''SELECT p.awb, p.label_url, p.manifest_id, s.dispatched_at
FROM parcels p JOIN shipments s ON s.id = p.shipment_id
WHERE p.manifest_id IS NULL AND s.dispatched_at IS NOT NULL;''',
        'lang': 'sql',
       },
       {
        'text': 'Make the manifest a scanned handover: every parcel scanned into the van, and a count the courier signs.',
        'code': '''UPDATE parcels SET manifest_id = ? WHERE awb = ? AND manifest_id IS NULL;
SELECT COUNT(*) AS parcels_on_manifest FROM parcels WHERE manifest_id = ?;''',
        'lang': 'sql',
       },
       {
        'text': 'Refuse to close a manifest while any parcel in the shipment is missing from it.',
        'code': '''const expected = await parcels.forManifest(manifestId);
const scanned = await scans.countManifest(manifestId);
if (scanned !== expected.length) throw new Error(`manifest mismatch: ${scanned}/${expected.length}`);''',
        'lang': 'js',
       },
       {
        'text': 'Check the weekly number of disputes, which should fall to the cases with real evidence gaps.',
        'code': '''SELECT COUNT(*) disputes FROM support_tickets
WHERE reason = 'not_received' AND created_at > NOW() - INTERVAL 7 DAY;''',
        'lang': 'sql',
       },
      ],
      'final': 'A handover that produces evidence at the moment it happens, so a missing parcel is a fact with a timestamp rather than an argument.',
     },
    ],
    'mistakes': [
     {
      'title': 'Trusting the stock number without counting',
      'wrong': '-- the number in the system is treated as the truth, for a year',
      'right': 'a rolling cycle count by ABC class, with a reason code on every variance',
      'why': 'Physical stock drifts from the record every time something is picked wrongly, received short, returned or stolen, and the drift is invisible until a customer orders the last unit that does not exist. You find it as a spike in cancelled lines and as a picker who cannot find an item the system swears is in the bin. Count a small set every day, choose the set by velocity, and record the adjustment as a movement with a reason so the process that broke can be found.',
     },
     {
      'title': 'Letting a pick be confirmed without a scan',
      'wrong': '// the confirm button accepts the pick because the picker knows the shelf',
      'right': 'scan the bin and the item, and refuse the pick when the barcode does not match',
      'why': 'The scan is the only evidence that the physical act matched the digital one, so without it a wrong pick is recorded as correct and the customer discovers it. You find it as wrong-item returns concentrated on a few bins, and as a scan log with picks that have no item scan. Make the scan a hard requirement at the device, record mismatches, and treat a mismatch rate of exactly zero as a sign the check is being bypassed.',
     },
     {
      'title': 'Printing labels before the parcel exists',
      'wrong': '-- label created when the order is allocated, with a guessed weight',
      'right': 'label created after packing, with the measured weight and the parcel id as the key',
      'why': 'The label carries the weight and the service, both guesses until the parcel is packed, and a reprint creates a second AWB for the same parcel in the courier system. You find it as weight disputes, as duplicate shipments, and as a manifest that does not match what was handed over. Create the label after packing, key it on the parcel, and print a replacement only through a flow that reuses the same AWB.',
     },
     {
      'title': 'Optimising the pick rate before the slotting',
      'wrong': '-- pushing pickers to hit 120 lines an hour on a layout with no logic',
      'right': 'slot fast movers near packing, sort the pick path by the layout, then measure',
      'why': 'Pick rate is mostly distance, and distance is decided by where the item sits and the order bins are visited, not by how fast anyone walks. You find it as a target that punishes people for a layout they did not choose, and as a warehouse hiring more pickers to cover a problem a trolley could fix. Fix the layout and the path first, then set a rate the current layout can actually sustain.',
     },
     {
      'title': 'No exception path for the item that is not there',
      'wrong': '-- picker cannot find the item, so the tote stays in progress forever',
      'right': 'a short-pick action that records the missing unit and moves the order on',
      'why': 'Every warehouse has items that are missing, damaged or in the wrong bin, and without a way to record it the order blocks the wave, the tote occupies a bench, and the picker improvises. You find it as totes stuck in progress, as waves that never close, and as a supervisor cancelling orders by hand at the end of the day. Give the device a short-pick button that writes a movement and triggers the substitute, split or cancel decision.',
     },
    ],
    'interview': [
     {
      'q': 'What are the five workflows in a warehouse, in order?',
      'a': 'Receiving against a purchase order, putaway into a bin, picking for an order, packing into a parcel, and dispatch with a manifest. Each one writes an event with device, user and time, because the audit trail is the only way to answer what happened to a unit later. The most common gap is putaway: stock that is received but never put away cannot be picked.',
     },
     {
      'q': 'How do you choose a picking method?',
      'a': 'By the arithmetic of distance per line and lines per trip. Many single-line orders favour batching; heavy or awkward items favour zoning; a hard courier cut-off favours waves. I would measure the current lines per hour, the walk distance per line and the number of lines per order, and pick the method the numbers point at rather than the one that sounds advanced.',
     },
     {
      'q': 'Why is a scan more valuable than a confirmation button?',
      'a': 'Because it is evidence about the physical world: a barcode that was read, at a time, by a device, against an expected value. A confirmation button is a claim by a person under time pressure. With scans I can refuse a wrong item at the bench, measure mismatch rates, and answer a dispute weeks later. Without them I have an opinion.',
     },
     {
      'q': 'How do you keep inventory accurate?',
      'a': 'Cycle counting: count a small set every day, chosen by velocity and ABC class, so the fast movers are counted often and the whole catalogue is covered without closing the warehouse. Every variance gets a reason code, and the correction is a movement with a reason rather than an edited total, so the audit trail survives and the process that broke can be fixed.',
     },
     {
      'q': 'What is volumetric weight and why does it matter?',
      'a': 'Couriers bill the greater of actual weight and volumetric weight, which is the carton volume divided by a divisor such as 5000. A box twice the size of the contents can double the bill while weighing the same, so cartonisation, choosing the smallest box that fits with padding, is a direct cost saving and not a cosmetic choice.',
     },
     {
      'q': 'How do you handle an item that is missing from its bin?',
      'a': 'A short-pick action on the device that writes a movement and moves the order on, with a decision about substituting, splitting or cancelling. Without it the tote blocks the wave and the picker improvises, which is how wrong items get shipped. The short-pick rate is also a useful signal about stock accuracy.',
     },
     {
      'q': 'What does a manifest do?',
      'a': 'It is the list of parcels handed to a courier in one pickup, and it is what both sides scan when something goes missing. The handover should be a scan per parcel, and the manifest should refuse to close while a parcel in the shipment is missing from it, so a lost parcel is a fact with a timestamp rather than an argument.',
     },
     {
      'q': 'How would you plan labour for a sale day?',
      'a': 'Backwards from the cut-off: last parcel packed by 15:40, picking done by 15:10, wave released by 14:30, orders allocated by 14:00. Then divide the lines by a sustained rate per picker per hour, which includes breaks and exceptions, and add a buffer for the sale uplift. Planning on the average day is how cut-offs get missed.',
     },
     {
      'q': 'What metrics would you put on a warehouse dashboard?',
      'a': 'Lines picked per paid hour, orders shipped against the plan, on-time dispatch against cut-off, wrong-item rate from returns, short-pick rate, scan mismatch rate, cycle count variance by reason, and the age of the oldest tote waiting to pack. Each maps to a decision: labour, layout, accuracy or capacity.',
     },
     {
      'q': 'How does a warehouse system talk to the rest of the business?',
      'a': 'Events in both directions, with idempotency: orders in as pick lists with a reference the warehouse can dedupe on, dispatches and tracking out as events keyed by AWB. A synchronous call to a warehouse inside a customer request is how a slow warehouse becomes a slow checkout, and a partner with no idempotency support needs a mapping table on your side.',
     },
     {
      'q': 'An order can be fulfilled from three warehouses. How do you choose?',
      'a': 'Filter to warehouses with available, unreserved stock inside the promised service level, then score the rest by landed cost plus an explicit penalty for splitting the order, and reserve the winner so the stock cannot be promised twice. The important part is that the decision is made once and persisted, because an allocation in checkout and a second one in the fulfilment job will disagree.',
     },
     {
      'q': 'Two customers buy the last unit at the same time. How do you prevent the oversell?',
      'a': 'Never sell from a number you read. Use a conditional update or a unique reservation row so the database decides the race: if the update affects zero rows, there is no stock. Then give reservations an expiry and release them on every failure path, so a crashed checkout does not hold stock forever.',
     },
     {
      'q': 'Why are quoting a rate and buying a label different operations?',
      'a': 'A quote is cheap and repeatable; a purchase is a financial commitment. The purchase needs an idempotency key derived from the shipment so a retry returns the same label instead of buying a second one, and the label id and tracking number are stored against the shipment so a reprint is a lookup.',
     },
     {
      'q': 'Walk me through a return from request to restock.',
      'a': 'An RMA with a reason code and an authorised quantity, a receipt against that RMA rather than against the order, an inspection that sets a grade, and a disposition that decides sellable, refurbish, liquidate or scrap. Each step is a stock movement with a reason, and the refund follows the inspection rather than the request.',
     },
     {
      'q': 'What goes wrong when one order ships in two parcels?',
      'a': 'The order status. If it is set by hand it will say shipped when only one parcel left. It should be derived from the shipments, with states for partially shipped and partially backordered, and the customer notification should be per shipment, because one tracking number for two parcels looks lost.',
     },
     {
      'q': 'How do you stop a tracking pipeline from sending six emails for one parcel?',
      'a': "Normalise every carrier's scans into one vocabulary, derive the shipment state from the highest-priority event with a timestamp rather than from the last webhook, and notify on a state change. Then add the exception the carrier never reports: a scan gap longer than the service level, which is the case where a proactive message saves a call.",
     },
     {
      'q': 'The WMS says 40 units and the ERP says 35. Who is right, and what do you do?',
      'a': 'The WMS owns physical truth and the ERP owns the financial view, so 40 is probably right and the ERP missed a receipt. The fix is a scheduled reconciliation with an exception list, plus an integration log with a business key per message so a retry is a no-op and the exact message that caused the gap can be replayed.',
     },
     {
      'q': 'How do you work out the cost of an order, and why not just use the monthly average?',
      'a': 'Labour, packaging, carrier charge with surcharges, payment fee and a returns provision, per order. The average hides the orders that lose money, and dimensional weight is usually why: a light bulky item is billed on volume. The useful artefact is a list of loss-making orders reviewed weekly, because that is what changes packaging and slotting.',
     },
    ],
    'practice': [
     {
      'task': 'Design the schema for a warehouse that records every stock movement, then write the query for on-hand stock by bin and the query for what to count today.',
      'good': 'Movements with a reason and a reference, on-hand derived as a sum, and a count list chosen by ABC class and time since last count. A good answer explains why the total is never edited directly.',
     },
     {
      'task': 'Take a wrong-item complaint rate and find its cause with two queries, then write the rule that prevents it.',
      'good': 'The rate measured by SKU and bin, a physical cause identified, and a scan rule that refuses the pick. A good answer re-measures with the same query afterwards.',
     },
     {
      'task': 'Compute the shipping cost difference between one default carton and cartonisation for a week of orders.',
      'good': 'Billed versus actual weight, volumetric weight for the carton in use, the smallest fitting carton per order, and the saving with the damage rate checked. A good answer notices the divisor and the padding.',
     },
    ],
    'next': [
     ('Shopify docs, fulfillment and fulfillment orders', 'https://shopify.dev/docs/api/admin-graphql/latest/objects/FulfillmentOrder'),
     ('GS1, barcode standards for retail and logistics', 'https://www.gs1.org/standards/barcodes'),
     ('DHL, volumetric weight explained', 'https://www.dhl.com/discover/en-global/ship-with-dhl/volumetric-weight'),
     ('Warehouse Science, slotting and pick path', 'https://www.warehousescience.com/'),
     ('Shiprocket API docs, manifests and labels', 'https://apidocs.shiprocket.in/'),
    ],
}
