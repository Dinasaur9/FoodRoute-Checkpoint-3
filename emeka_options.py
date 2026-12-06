"""
emeka_options.py - Distribution and volunteer menu options (options 6-10).
Owner: Emeka Sha

Each function takes an open connection, asks the user for its inputs with
the ui.ask_* helpers, and runs parameterized SQL through db.query / db.execute
/ db.transaction. See dina_options.search_inventory for a finished example.
"""

import db
import ui


def schedule_distribution(conn):
    """6. Schedule a distribution and pick items.

    SQL type: INSERT into Distribution (status 'Scheduled'), then INSERT into
              Includes for each item, inside one db.transaction().
              trg_IncludesCheckStock refuses items that are short or from
              another bank; trg_IncludesTakeStock subtracts the units.
    Inputs:   bank_id, recipient_id, date, method (Pickup / Delivery /
              Mobile Pantry), then repeated (inventory_id, quantity).
              Show that bank's in-stock items soonest-expiring first.
    """
    print("\n  Not built yet.\n")


def assign_volunteer(conn):
    """7. Assign a volunteer to a distribution.

    SQL type: INSERT INTO Staffs (volunteer_id, distribution_id, role, hours).
    Inputs:   distribution_id (Scheduled ones), volunteer_id,
              role (Driver / Coordinator / Loader), hours.
    """
    print("\n  Not built yet.\n")


def complete_or_cancel_distribution(conn):
    """8. Mark a distribution Completed, or cancel it.

    SQL type: UPDATE Distribution SET status = 'Completed' WHERE ... ; or
              DELETE its Includes rows (trg_IncludesReturnStock puts the
              units back), its Staffs rows, then the Distribution row,
              inside one db.transaction().
    Inputs:   distribution_id (Scheduled ones), action.
    """
    print("\n  Not built yet.\n")


def volunteer_rankings(conn):
    """9. Volunteer hour rankings.

    SQL type: CTE + DENSE_RANK() over SUM(hours) from Staffs.
    Inputs:   bank_id (optional, Enter = all banks).
    """
    print("\n  Not built yet.\n")


def food_bank_report(conn):
    """10. Food bank distribution report.

    SQL type: aggregate SELECT on the DistributionSummary view
              (COUNT, SUM(total_units), GROUP BY food bank / status).
    Inputs:   start date and end date.
    """
    print("\n  Not built yet.\n")
