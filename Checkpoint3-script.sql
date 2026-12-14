-- ============================================================================
-- CSE 111 Fall 2026: Project Checkpoint 3 Script
-- Project Title: FoodRoute: Charity Food Distribution Management System
-- Team Members: Emeka Sha, Dina Seoudi
-- File: Checkpoint3-script.sql
-- ============================================================================
-- Changes since Checkpoint 2. Run this once against a copy of
-- Checkpoint2-dbase.sqlite3 to produce Checkpoint3-dbase.sqlite3:
--
--     sqlite3 Checkpoint3-dbase.sqlite3 < Checkpoint3-script.sql
--
-- 1. The views and trigger from Checkpoint 2 (Statements 24, 25 and 29) were
--    only in the script, not saved in the database file. They are created
--    here so the application can use them.
-- 2. InventoryDetails no longer uses a fixed date ('2026-12-01'). It computes
--    days_left from today's date and labels each row Expired / Use Soon / OK,
--    and it now exposes the ids, category and storage location the
--    application needs to filter on.
-- 3. trg_DonationReceived now fires only when the status actually changes to
--    'Received', so setting it twice cannot add the items twice.
-- 4. New triggers keep Inventory in step with distributions (use case step 7):
--    trg_IncludesCheckStock   blocks taking more than is on the shelf,
--    trg_IncludesTakeStock    subtracts the units when an item is added
--                             to a distribution,
--    trg_IncludesReturnStock  puts the units back when it is removed
--                             (for example when a distribution is cancelled).
-- 5. DistributionSummary now also shows the total units and the number of
--    volunteers for each distribution.
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- View: InventoryDetails
-- Each inventory record with its food bank and item names, how many days are
-- left before it expires, and a label used by the expiration alerts.
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS InventoryDetails;

CREATE VIEW InventoryDetails AS
SELECT I.inventory_id,
       I.bank_id,
       FB.name          AS food_bank,
       I.item_id,
       FI.name          AS food_item,
       FI.category,
       I.quantity,
       FI.unit,
       I.expiration_date,
       CAST(julianday(I.expiration_date) - julianday('now', 'localtime') AS INTEGER)
                        AS days_left,
       CASE
           WHEN I.expiration_date <  date('now', 'localtime')             THEN 'Expired'
           WHEN I.expiration_date <= date('now', 'localtime', '+14 days') THEN 'Use Soon'
           ELSE 'OK'
       END              AS label,
       I.storage_location,
       I.date_received
FROM Inventory I
JOIN FoodBank FB ON I.bank_id = FB.bank_id
JOIN FoodItem FI ON I.item_id = FI.item_id;

-- ----------------------------------------------------------------------------
-- View: DistributionSummary
-- Each distribution with its food bank, recipient, total units handed out
-- and number of volunteers staffing it.
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS DistributionSummary;

CREATE VIEW DistributionSummary AS
SELECT D.distribution_id,
       D.bank_id,
       FB.name AS food_bank,
       D.recipient_id,
       R.name  AS recipient,
       D.distribution_date,
       D.method,
       D.status,
       (SELECT COALESCE(SUM(X.quantity), 0)
          FROM Includes X WHERE X.distribution_id = D.distribution_id) AS total_units,
       (SELECT COUNT(*)
          FROM Staffs S WHERE S.distribution_id = D.distribution_id)   AS volunteers
FROM Distribution D
JOIN FoodBank  FB ON D.bank_id      = FB.bank_id
JOIN Recipient R  ON D.recipient_id = R.recipient_id;

-- ----------------------------------------------------------------------------
-- Trigger: trg_DonationReceived
-- When a donation changes to 'Received', copy its items into Inventory.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_DonationReceived;

CREATE TRIGGER trg_DonationReceived
AFTER UPDATE OF status ON Donation
WHEN NEW.status = 'Received' AND OLD.status <> 'Received'
BEGIN
    INSERT INTO Inventory (bank_id, item_id, quantity, expiration_date,
                           storage_location, date_received)
    SELECT NEW.bank_id, item_id, quantity, expiration_date,
           'Receiving Area', date('now', 'localtime')
    FROM DonationItem
    WHERE donation_id = NEW.donation_id;
END;

-- ----------------------------------------------------------------------------
-- Trigger: trg_IncludesCheckStock
-- Refuse to add an item to a distribution if the inventory record does not
-- have enough units, or belongs to a different food bank.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_IncludesCheckStock;

CREATE TRIGGER trg_IncludesCheckStock
BEFORE INSERT ON Includes
BEGIN
    SELECT RAISE(ABORT, 'Not enough units of that inventory item in stock')
    WHERE (SELECT quantity FROM Inventory
            WHERE inventory_id = NEW.inventory_id) < NEW.quantity;

    SELECT RAISE(ABORT, 'That inventory item belongs to a different food bank')
    WHERE (SELECT bank_id FROM Inventory
            WHERE inventory_id = NEW.inventory_id)
       <> (SELECT bank_id FROM Distribution
            WHERE distribution_id = NEW.distribution_id);
END;

-- ----------------------------------------------------------------------------
-- Trigger: trg_IncludesTakeStock
-- Subtract the distributed units from the inventory record.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_IncludesTakeStock;

CREATE TRIGGER trg_IncludesTakeStock
AFTER INSERT ON Includes
BEGIN
    UPDATE Inventory
    SET quantity = quantity - NEW.quantity
    WHERE inventory_id = NEW.inventory_id;
END;

-- ----------------------------------------------------------------------------
-- Trigger: trg_IncludesReturnStock
-- Put the units back when an item is removed from a distribution.
-- ----------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_IncludesReturnStock;

CREATE TRIGGER trg_IncludesReturnStock
AFTER DELETE ON Includes
BEGIN
    UPDATE Inventory
    SET quantity = quantity + OLD.quantity
    WHERE inventory_id = OLD.inventory_id;
END;
