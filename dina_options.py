"""
dina_options.py - Donation and inventory menu options (options 1-5).
Owner: Dina Seoudi

Each function takes an open connection, asks the user for its inputs with
the ui.ask_* helpers, and runs parameterized SQL through db.query / db.execute
/ db.transaction. Option 1 is finished and shows the pattern to follow.
"""

import db
import ui

BANK_LIST_SQL = "SELECT bank_id, name FROM FoodBank ORDER BY bank_id"


def search_inventory(conn):
    """1. Search a food bank's inventory.

    SQL type: SELECT on the InventoryDetails view (FoodBank + FoodItem join).
    Inputs:   bank_id (required), category (optional),
              include empty records (yes/no).
    """
    bank_id = ui.ask_id(conn, "Food bank id", "FoodBank", "bank_id", BANK_LIST_SQL)

    _, rows = db.query(conn, "SELECT DISTINCT category FROM FoodItem ORDER BY category")
    print("Category (Enter = all categories):")
    category = ui.ask_choice("Category", [r[0] for r in rows], optional=True)

    show_empty = ui.confirm("Include records with 0 units left?")

    # Every user value goes in through a "?" placeholder.
    # "? IS NULL OR ..." makes the category filter optional.
    columns, rows = db.query(
        conn,
        """
        SELECT inventory_id AS id, food_item, category, quantity, unit,
               expiration_date, days_left, label, storage_location
        FROM InventoryDetails
        WHERE bank_id = ?
          AND (? IS NULL OR category = ?)
          AND (? OR quantity > 0)
        ORDER BY expiration_date
        """,
        (bank_id, category, category, int(show_empty)),
    )
    ui.print_table(columns, rows, "No inventory matches those filters.")


def expiring_items(conn):
    """2. Items expiring within N days.

    SQL type: SELECT with joins; the cutoff date is computed from a parameter.
    Inputs:   days (required), bank_id (optional).
    TODO:     query InventoryDetails WHERE quantity > 0 AND
              expiration_date <= date('now', 'localtime', '+' || ? || ' days').
    """
    print("\n  Not built yet.\n")


def record_donation(conn):
    """3. Record a new donation.

    SQL type: INSERT into Donation, then one INSERT into DonationItem per item,
              all inside one db.transaction() so it is all-or-nothing.
    Inputs:   donor_id, bank_id, donation_date, then repeated
              (item_id, quantity, expiration_date) until the user is done.
    """
    print("\n  Not built yet.\n")


def receive_donation(conn):
    """4. Mark a donation as Received.

    SQL type: UPDATE Donation SET status = 'Received' WHERE donation_id = ?
              which fires trg_DonationReceived and copies its items into
              Inventory. Show the new Inventory rows afterwards.
    Inputs:   donation_id (from a list of Pending donations).
    """
    print("\n  Not built yet.\n")


def donor_history(conn):
    """5. Donor history and totals.

    SQL type: aggregate SELECT (Donor JOIN Donation JOIN DonationItem
              JOIN FoodItem) with GROUP BY.
    Inputs:   donor_id, or Enter for a totals-per-donor ranking.
    """
    print("\n  Not built yet.\n")
